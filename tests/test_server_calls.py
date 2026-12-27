"""The calls of the core and the problems, with real projects and hostile step files."""

from __future__ import annotations

import os
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from skein_editor.server.calls import Answer, Calls, Job
from tests.lsp import Editor, project

STEPS = '''from skein import Result, then


@then("say {x}", outputs={"n": int})
def say(ctx, x):
    """Say."""
    return Result(0)
'''
GOOD = "FLOW: F\n  THEN say a\n"
BAD = "FLOW: F\n  THEN no such step\n"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    return project(tmp_path / "project", STEPS)


@pytest.fixture
def editors() -> Iterator[list[Editor]]:
    made: list[Editor] = []
    yield made
    for editor in made:
        editor.kill()


@pytest.fixture
def editor(editors: list[Editor]) -> Editor:
    editors.append(Editor())
    return editors[-1].start()


def test_problems_before_the_file_is_saved(root: Path, editor: Editor) -> None:
    flow = root / "flows/f.skein"
    flow.write_text(GOOD)
    uri = editor.open(flow, GOOD)
    assert editor.problems(uri, 1) == []
    editor.change(uri, "FLOW: F\r\n  THEN no \U0001f600 step\r\n", 2)
    (problem,) = editor.problems(uri, 2)
    assert (problem["source"], problem["severity"], problem["code"]) == ("skein", 1, "P002")
    assert "\n" in problem["message"], "the hint is on a new line"
    start, end = problem["range"]["start"], problem["range"]["end"]
    assert (start["line"], start["character"]) == (1, 2)
    assert (end["line"], end["character"]) == (1, len("  THEN no xx step"))
    editor.notify("textDocument/didClose", textDocument={"uri": uri})
    assert editor.problems(uri) == []
    assert flow.read_text() == GOOD
    assert editor.end() == 0


def test_each_open_text_gets_its_problems(root: Path, editor: Editor) -> None:
    for name in ("a", "b", "c"):
        (root / f"flows/{name}.skein").write_text(BAD if name == "c" else GOOD)
    a = editor.open(root / "flows/a.skein", BAD)
    b = editor.open(root / "flows/b.skein", BAD)
    c = editor.open(root / "flows/c.skein", BAD)
    for uri in (a, b, c):
        assert [p["code"] for p in editor.problems(uri)] == ["P002"]
    editor.change(a, GOOD, 2)
    assert editor.problems(a, 2) == []
    assert editor.end() == 0


def test_a_step_file_that_prints_and_one_that_raises(tmp_path: Path, editor: Editor) -> None:
    loud = project(tmp_path / "loud", 'print("{")\nprint("[1]", end="")\n' + STEPS)
    uri = editor.open(loud / "flows/new.skein", GOOD)
    assert editor.problems(uri) == []
    broken = project(tmp_path / "broken", "raise RuntimeError('boom')\n")
    uri = editor.open(broken / "flows/f.skein", GOOD)
    message = editor.message()
    assert "boom" in message
    assert [p["code"] for p in editor.problems(uri)] == ["P002"]
    assert editor.end() == 0


def test_a_step_file_that_changes(root: Path, editor: Editor) -> None:
    uri = editor.open(root / "flows/f.skein", BAD)
    assert [p["code"] for p in editor.problems(uri)] == ["P002"]
    step = root / "steps/n.py"
    step.write_text(STEPS.replace("say {x}", "no such step").replace("ctx, x", "ctx"))
    editor.notify("workspace/didChangeWatchedFiles", changes=[{"uri": step.as_uri(), "type": 1}])
    assert editor.problems(uri) == []
    assert editor.end() == 0


def test_no_project(tmp_path: Path, editor: Editor) -> None:
    uri = editor.open(tmp_path / "alone.skein", BAD)
    assert "no project" in editor.message()
    editor.change(uri, GOOD, 2)
    assert editor.request("shutdown")["result"] is None
    assert [m for m in editor.seen if "method" in m] == [editor.seen[1]]


def test_a_name_with_a_space_and_other_letters(tmp_path: Path, editor: Editor) -> None:
    root = project(tmp_path / "my pr\u00f6ject \u4e16", STEPS)
    uri = editor.open(root / "flows/a fl\u00f6w \U0001f600.skein", BAD)
    assert [p["code"] for p in editor.problems(uri)] == ["P002"]
    assert editor.end() == 0


def test_a_large_text(root: Path, editor: Editor) -> None:
    text = "FLOW: F\n" + "  THEN no such step\n" * 3000
    uri = editor.open(root / "flows/large.skein", text)
    assert len(editor.problems(uri)) == 3000
    assert editor.end() == 0


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def gone(pids: list[int]) -> bool:
    end = time.monotonic() + 10
    while any(map(alive, pids)) and time.monotonic() < end:
        time.sleep(0.05)
    return not any(map(alive, pids))


# Each import adds its process id and that of a child that it leaves behind, then never ends.
ENDLESS = """import os, subprocess, sys
from pathlib import Path

child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
with (Path(__file__).parents[1] / "pids").open("a") as file:
    file.write(f"{os.getpid()} {child.pid} ")
while True:
    pass
"""


def pids(root: Path) -> list[int]:
    file = root / "pids"
    return [int(pid) for pid in file.read_text().split()] if file.exists() else []


@pytest.mark.skipif(os.name != "posix", reason="process groups")
def test_a_step_file_that_never_ends(tmp_path: Path, editors: list[Editor]) -> None:
    root = project(tmp_path / "endless", ENDLESS)
    editors.append(Editor(limit=2))
    editor = editors[-1].start()
    editor.open(root / "flows/f.skein", GOOD)
    assert "more than 2 seconds" in editor.message()
    assert editor.end() == 0
    assert pids(root)
    assert gone(pids(root))


@pytest.mark.skipif(os.name != "posix", reason="process groups")
def test_a_newer_call_and_the_end_of_the_server(tmp_path: Path, editors: list[Editor]) -> None:
    root = project(tmp_path / "endless", ENDLESS)
    editors.append(Editor(limit=60))
    editor = editors[-1].start()
    uri = editor.open(root / "flows/f.skein", GOOD)

    def wait_for(number: int) -> None:
        end = time.monotonic() + 30
        while len(pids(root)) < number:
            assert time.monotonic() < end
            time.sleep(0.05)

    wait_for(4)  # the list of steps and the check
    first = pids(root)
    editor.change(uri, BAD, 2)
    wait_for(6)
    end = time.monotonic() + 10
    while sum(map(alive, first)) > 2 and time.monotonic() < end:
        time.sleep(0.05)
    assert sum(map(alive, first)) == 2, "the older check is gone, the list of steps is not"
    assert editor.end() == 0
    assert gone(pids(root))


def test_the_calls_of_one_kind() -> None:
    done: list[int] = []
    calls = Calls(wait=0.2)

    def work(number: int) -> Callable[[Job], None]:
        return lambda job: done.append(number)

    for number in range(5):
        calls.start("check", work(number))
    calls.start("steps", lambda job: done.append(9), wait=0)
    time.sleep(1)
    calls.stop()
    assert sorted(done) == [4, 9]


def test_the_scope_of_a_text(root: Path) -> None:
    answer = Job(20).call(
        ["scope", "--text", "flows/new.skein", "4", "--json"],
        root,
        "FLOW: F\n  THEN say a\n    AS [first]\n  THEN say b\n",
    )
    assert answer is not None
    assert [name["name"] for name in answer.json()["names"]] == ["first"]


def test_the_json_behind_what_was_printed() -> None:
    def found(out: str) -> object:
        return Answer(0, out, "").json()

    assert found('noise {\n[\n{\n  "ok": true\n}\n') == {"ok": True}
    assert found("hello[]\n") == []
    assert found('[\n  {\n    "a": []\n  }\n]\n') == [{"a": []}]
    assert found("[1][\n  2\n]\n") == [2]
    assert found("nothing") is None
