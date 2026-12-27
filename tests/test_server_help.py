"""Help and go to (LS5)."""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

from skein_editor.language import language_spec
from skein_editor.server import help as helping
from skein_editor.server.context import Flow
from skein_editor.server.positions import Text
from tests.lsp import Editor, project

HOSTILE = "[run](command:x) ![i](http://e/i.png) <img src=x> www.e.com\n\n    code\n&lt; `tick`"
STEP: dict[str, Any] = {
    "keyword": "Then",
    "kind": "task",
    "pattern": "the mail {to} is sent",
    "description": HOSTILE,
    "params": [{"name": "to", "type": "str", "description": "who *gets* it", "rules": "required"}],
    "outputs": {"id": "str"},
    "output_rules": {},
    "drivers": {"post": ["send"]},
    "optional_drivers": [],
    "file": "",
    "line": 4,
}


def markdown(value: Any) -> str:
    return str(value["contents"]["value"])


def hover(flow: str, steps: list[dict[str, Any]] | None = None) -> Any:
    text = flow.replace("|", "", 1)
    return helping.hover(text, Text(text).position(flow.index("|")), steps or [STEP])


def test_every_keyword_has_its_sentence() -> None:
    assert set(helping.KEYWORDS) == set(language_spec().keywords)
    for word, said in helping.KEYWORDS.items():
        assert said.endswith(".") and said.count(". ") == 0, word


def test_the_help_of_a_keyword() -> None:
    for flow in ("FLOW: f\n  TH|EN x\n", "FLOW: f\n  THEN x\n    ONC|E for {a}\n"):
        word = "THEN" if "TH|" in flow else "ONCE"
        assert helping.KEYWORDS[word].split()[0] in markdown(hover(flow))
    assert hover("FLOW: f\n  # TH|EN\n") is None


def test_the_help_of_a_sentence_says_what_the_step_does() -> None:
    for flow in (
        "FLOW: f\n  THEN the ma|il a is sent\n",
        "FLOW: f\n  THEN x\n  AND the mail a\n    is se|nt\n",
    ):
        said = markdown(hover(flow))
        for wanted in ("the mail", "to", "required", "id", "post", "send"):
            assert wanted in said, wanted
    assert hover("FLOW: f\n  THEN no s|uch\n") is None


def test_nothing_of_a_step_is_a_link_an_image_or_a_tag() -> None:
    said = markdown(hover("FLOW: f\n  THEN the ma|il a is sent\n"))
    for sign in "[]()<`!":  # each one stands only behind a backslash
        assert not re.search(rf"(?<!\\){re.escape(sign)}", said.partition("Parameters")[0]), sign
    assert "www.e.com" not in said
    assert "\\<img" in said and "\\[run\\]" in said
    assert not any(line.startswith("    ") for line in said.splitlines())


def test_go_to_the_step_and_the_scenario(tmp_path: Path) -> None:
    source = tmp_path / "s é.py"
    source.write_text("\n" * 9)
    step = {**STEP, "file": str(source)}
    text = "FLOW: f\n  THEN the mail a is sent\n  RUN it [b c]\n  SCENARIO: b c\n"
    found = helping.definition(
        text, {"line": 1, "character": 12}, [step], "file:///f.skein", tmp_path
    )
    assert found == {
        "uri": source.as_uri(),
        "range": {"start": {"line": 3, "character": 0}, "end": {"line": 3, "character": 0}},
    }
    found = helping.definition(
        text, {"line": 2, "character": 12}, [step], "file:///f.skein", tmp_path
    )
    assert found is not None and found["uri"] == "file:///f.skein"
    assert found["range"]["start"]["line"] == 3
    gone = {**STEP, "file": str(tmp_path / "gone.py")}
    assert helping.definition(text, {"line": 1, "character": 12}, [gone], "u", tmp_path) is None
    assert Flow(text).rows[3].keyword == "SCENARIO:"


def test_the_server_helps_and_goes_to(tmp_path: Path) -> None:
    root = project(
        tmp_path / "p",
        "from skein import given\n\n\n@given('the pages {path}', outputs={\"text\": str})\n"
        "def pages(ctx, path: str):\n    '''Read the pages.'''\n    return {'text': path}\n",
    )
    text = "FLOW: f\n  GIVEN the pages a\n    AS [pages]\n  GIVEN the pages {pages.text}\n"
    path = root / "flows" / "f.skein"
    path.write_text(text, encoding="utf-8")
    editor = Editor()
    try:
        answer = editor.request("initialize", {})
        capabilities = answer["result"]["capabilities"]
        assert capabilities["hoverProvider"] and capabilities["definitionProvider"]
        editor.notify("initialized")
        uri = editor.open(path, text)
        editor.problems(uri)
        at = {"textDocument": {"uri": uri}, "position": {"line": 1, "character": 12}}
        for _ in range(100):
            if (result := editor.request("textDocument/hover", at)["result"]) is not None:
                break
            time.sleep(0.1)
        assert "Read the pages" in markdown(result)
        where = editor.request("textDocument/definition", at)["result"]
        assert where["uri"] == (root / "steps" / "s.py").as_uri()
        at["position"] = {"line": 3, "character": 22}
        said = markdown(editor.request("textDocument/hover", at)["result"])
        assert "line 2" in said and "str" in said
        assert editor.end() == 0
    finally:
        editor.kill()
