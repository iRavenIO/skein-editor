"""Faults of the language server that were found and fixed."""

from __future__ import annotations

import io
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from skein.language.lexer import DOC_FENCE

from skein_editor.server import calls, checking, completion, wire
from skein_editor.server.calls import Job
from skein_editor.server.context import Flow
from skein_editor.server.documents import Document
from skein_editor.server.server import Request
from tests.lsp import Editor, project

ROOT = Path(__file__).resolve().parents[1]
STEPS = '''from skein import Result, then


@then("say {x}", outputs={"n": int})
def say(ctx, x):
    """Say."""
    return Result(0)
'''
GOOD = "FLOW: F\n  THEN say a\n"
BAD = "FLOW: F\n  THEN no such step\n"


def codes(found: list[dict[str, Any]]) -> list[str]:
    return [problem["code"] for problem in found]


def test_a_saved_flow_outside_the_flows_folder_keeps_its_problems(tmp_path: Path) -> None:
    root = project(tmp_path / "p", STEPS)
    outside, inside = root / "other" / "o.skein", root / "flows" / "f.skein"
    outside.parent.mkdir()
    outside.write_text(BAD)
    inside.write_text(GOOD)
    editor = Editor()
    try:
        editor.start()
        first = editor.open(outside, BAD)
        assert codes(editor.problems(first)) == ["P002"]
        second = editor.open(inside, GOOD)
        assert editor.problems(second) == []
        assert codes(editor.problems(first)) == ["P002"]
    finally:
        editor.kill()


def test_no_answer_clears_the_old_lines_and_is_said_again(tmp_path: Path) -> None:
    root = project(tmp_path / "p", STEPS)
    path = root / "flows" / "f.skein"
    path.write_text(BAD)
    toml, steps = root / "skein.toml", root / "steps" / "s.py"
    editor = Editor()
    try:
        editor.start()
        uri = editor.open(path, BAD)
        assert codes(editor.problems(uri)) == ["P002"]
        for number in (2, 4):
            toml.write_text("")
            steps.write_text("import os\nos._exit(3)\n")
            editor.change(uri, BAD + "# a\n", number)
            if not editor_said(editor):
                pytest.fail("no message")
            assert editor.problems(uri, number) == []
            steps.write_text(STEPS)
            editor.change(uri, BAD, number + 1)
            assert codes(editor.problems(uri, number + 1)) == ["P002"]
    finally:
        editor.kill()


def editor_said(editor: Editor) -> bool:
    return bool(editor.message())


class Fake:
    """A server that keeps what it would send."""

    def __init__(self) -> None:
        import threading

        self.lock = threading.RLock()
        self.sent: list[dict[str, Any]] = []
        self.writer = self
        self.documents: dict[str, Document] = {}
        self.pending: dict[int, Request] = {}

    def send(self, message: dict[str, Any]) -> None:
        self.sent.append(message)


def test_a_message_has_no_link_and_is_not_long() -> None:
    server = Fake()
    checking.Checker(server).say(("x",), 2, "[go](command:x) " + "a" * 9000)  # type: ignore[arg-type]
    said = server.sent[0]["params"]["message"]
    assert "](" not in said and len(said) <= 1000


def test_a_core_without_text_is_named_once_with_what_to_do(tmp_path: Path) -> None:
    server = Fake()
    checker = checking.Checker(server)  # type: ignore[arg-type]

    class Old:
        limit = 1.0

        def call(self, *args: Any) -> Any:
            from skein_editor.server.calls import Answer

            return Answer(2, "", "skein: error: unrecognized arguments: --text\n")

    for _ in range(2):
        assert checker.ask(Old(), "check", tmp_path, ["check", "--text", "f"]) is None  # type: ignore[arg-type]
    (message,) = server.sent
    assert "0.10.0" in message["params"]["message"]
    assert "uv lock --upgrade-package skein" in message["params"]["message"]


def test_the_search_for_the_project_stops_at_the_folders_of_the_editor(tmp_path: Path) -> None:
    (tmp_path / "skein.toml").write_text("")
    inner = tmp_path / "work" / "a" / "f.skein"
    inner.parent.mkdir(parents=True)
    assert checking.project_of(inner) == tmp_path
    assert checking.project_of(inner, [tmp_path / "work"]) is None
    assert checking.project_of(inner, [tmp_path]) == tmp_path
    assert checking.project_of(inner, [tmp_path / "elsewhere"]) is None


def test_without_watching_a_saved_file_reads_the_steps_again(tmp_path: Path) -> None:
    root = project(tmp_path / "p", STEPS)
    path = root / "flows" / "f.skein"
    path.write_text(GOOD)
    editor = Editor()
    try:
        editor.start()
        uri = editor.open(path, GOOD)
        editor.problems(uri)
        step = root / "steps" / "s.py"
        step.write_text(STEPS.replace("say {x}", "shout {x}"))
        editor.notify("textDocument/didSave", textDocument={"uri": uri})
        at = {"textDocument": {"uri": uri}, "position": {"line": 1, "character": 7}}
        end = time.monotonic() + 30
        while True:
            items = editor.request("textDocument/completion", at)["result"]["items"]
            if "shout {x}" in [item["label"] for item in items]:
                break
            assert time.monotonic() < end, items
            time.sleep(0.2)
    finally:
        editor.kill()


def test_a_length_of_thousands_of_digits_is_a_protocol_error() -> None:
    source = io.BytesIO(b"Content-Length: " + b"9" * 5000 + b"\r\n\r\n")
    with pytest.raises(wire.Broken):
        wire.read(source)


def test_the_settings_of_a_task_line_are_offered_under_given_and_when() -> None:
    for word in ("GIVEN", "WHEN"):
        text = f"FLOW: f\n  SCENARIO: a\n    {word} x\n      "
        found = completion.at(text, {"line": 3, "character": 6}, [], True)
        assert isinstance(found, list)
        assert {"RETRY", "TIMEOUT", "OTHERWISE"} <= {item["label"] for item in found}


def test_start_is_offered_in_the_first_scenario_behind_the_background() -> None:
    text = "FLOW: f\n  BACKGROUND:\n    WATCH x\n  SCENARIO: a\n    "
    found = completion.at(text, {"line": 4, "character": 4}, [], True)
    assert isinstance(found, list)
    assert "START" in [item["label"] for item in found]


def test_what_is_typed_behind_run_is_replaced() -> None:
    for line, result in (
        ("RUN bui", "RUN [build]"),
        ("GO to bui", "GO to [build]"),
        ("RUN the work", "RUN the work [build]"),
    ):
        text = f"FLOW: f\n  SCENARIO: a\n    {line}\n  SCENARIO: build\n"
        position = {"line": 2, "character": 4 + len(line)}
        found = completion.at(text, position, [], False)
        assert isinstance(found, list)
        edit = found[0]["textEdit"]
        start = edit["range"]["start"]["character"] - 4
        assert line[:start] + edit["newText"] == result


def _flows() -> list[Path]:
    examples = [p for name in ("Core", "Core-LS") for p in ROOT.parent.glob(f"{name}/examples")]
    found = [
        p for folder in examples[:1] for p in folder.rglob("*.skein") if ".venv" not in p.parts
    ]
    return sorted([*(ROOT / "tests" / "fixtures").glob("*.skein"), *found])


@pytest.mark.parametrize("path", _flows(), ids=lambda p: p.name)
def test_the_keyword_of_every_line_is_offered_there(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    missing = []
    for number, row in enumerate(Flow(text).rows[: len(lines)]):
        if not row.said or row.keyword is None or row.text.strip().startswith(DOC_FENCE):
            continue
        margin = len(row.text) - len(row.text.lstrip(" "))
        blank = "\n".join([*lines[:number], " " * margin, *lines[number + 1 :]])
        found = completion.at(blank, {"line": number, "character": margin}, [], True)
        assert isinstance(found, list)
        if row.keyword not in [item["label"] for item in found]:
            missing.append(f"{number + 1}: {row.text.strip()}")
    assert missing == []


class Now:
    """Calls that are made at once."""

    def start(self, key: object, work: Callable[[Job], None], wait: float | None = None) -> None:
        work(Job(1))


def test_a_problem_outside_the_flows_is_said_again_when_it_comes_back(tmp_path: Path) -> None:
    root = project(tmp_path / "p", STEPS)
    path = root / "flows" / "f.skein"
    path.write_text(GOOD)
    server = Fake()
    server.documents = {"u": Document("u", path, GOOD, 1)}
    checker = checking.Checker(server, Now())  # type: ignore[arg-type]
    fault = {"file": None, "severity": "error", "message": "no steps", "code": "P001"}
    answers = [[fault], [fault], [], [fault]]
    checker.ask = lambda *_: {"problems": answers.pop(0)}  # type: ignore[method-assign]
    for _ in range(4):
        checker.check(root)
    said = [m for m in server.sent if m.get("method") == "window/showMessage"]
    assert len(said) == 2


def test_an_answer_that_cannot_be_made_is_an_error(tmp_path: Path) -> None:
    server = Fake()
    checker = checking.Checker(server, Now())  # type: ignore[arg-type]
    checker.ask = lambda *_: {}  # type: ignore[method-assign]
    request = server.pending[7] = Request(server, 7)  # type: ignore[arg-type]
    where: Any = SimpleNamespace(line=1, column=1, text="")
    checker.with_scope("hover", tmp_path, tmp_path / "f.skein", where, request, lambda s: s["no"])
    assert [(m["id"], m["error"]["code"]) for m in server.sent] == [(7, wire.INTERNAL_ERROR)]


def test_a_request_that_waits_is_answered_at_the_shutdown() -> None:
    silent = "from skein_editor.server import checking\nchecking.Checker.hover = lambda *_: None"
    editor = Editor(extra=silent)
    try:
        editor.start()
        editor.send(id=99, method="textDocument/hover", params={})
        editor.request("shutdown")
        assert "error" in editor.wait(lambda m: m.get("id") == 99, timeout=5)
    finally:
        editor.kill()


def test_taskkill_has_a_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    killed: list[bool] = []

    class Process:
        pid = 1

        def poll(self) -> None:
            return None

        def kill(self) -> None:
            killed.append(True)

    def run(command: list[str], **settings: Any) -> None:
        raise subprocess.TimeoutExpired(command, settings["timeout"])

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(subprocess, "run", run)
    calls._end(Process())  # type: ignore[arg-type]
    assert killed == [True]
