"""Completion (LS4): every offered completion, put into the flow, gives a flow the core reads."""

from __future__ import annotations

import re
import time
from typing import Any

import pytest
from skein.language.parser import parse

from skein_editor.language import language_spec
from skein_editor.server import completion
from skein_editor.server.positions import Text
from tests.lsp import Editor, project

KEYWORDS = language_spec().keywords

STEPS: list[dict[str, Any]] = [
    {"keyword": "Given", "pattern": "the list {path:file}", "outputs": {}},
    {"keyword": "When", "pattern": "{name} is read", "outputs": {}},
    {"keyword": "Then", "pattern": r"the price is $ {value:int} }\ done", "outputs": {}},
    {"keyword": "Wait", "pattern": "we wait for {path}", "outputs": {}},
    {"keyword": "Start", "pattern": "every {interval:duration}", "outputs": {}},
    {"keyword": "Otherwise", "pattern": "the line is skipped", "outputs": {}},
    {"keyword": "Watch", "pattern": "every step is noted", "outputs": {}},
]

# The cursor is at `|`. Each flow is complete but for the line with the cursor.
FLOWS = {
    "start of a flow": "|\n",
    "after the flow line": "FLOW: f\n  |\n  SCENARIO: a\n    GIVEN x is read\n",
    "in the middle": "FLOW: f\n\n  SCENARIO: a\n    GIVEN x is read\n    |\n    THEN x is read\n",
    "under background": "FLOW: f\n  BACKGROUND:\n    |\n  SCENARIO: a\n    GIVEN x is read\n",
    "under a then line": "FLOW: f\n  SCENARIO: a\n    THEN x is read\n      |\n",
    "under a given line": "FLOW: f\n  SCENARIO: a\n    GIVEN x is read\n      |\n",
    "under a run line": "FLOW: f\n  SCENARIO: a\n    RUN [b]\n      |\n  SCENARIO: b\n",
    "under otherwise": "FLOW: f\n  SCENARIO: a\n    THEN x\n      OTHERWISE y\n        |\n",
    "under per": "FLOW: f\n  SCENARIO OUTLINE: a\n    THEN x\n    PER [i] IN {input.i}\n      |\n",
    "half a keyword": "FLOW: f\n  SCENARIO: a\n    WH|\n",
    "crlf and letters": "FLOW: é\r\n  SCENARIO: a\r\n    GIVEN é is read\r\n    TH|\r\n",
    "a sentence": "FLOW: f\n  SCENARIO: a\n    GIVEN |\n",
    "half a sentence": "FLOW: f\n  SCENARIO: a\n    GIVEN the li|\n    THEN x\n",
    "letters before": "FLOW: f\n  SCENARIO: a\n    WHEN é 𝕏 |\n",
    "after and": "FLOW: f\n  SCENARIO: a\n    THEN x\n    AND |\n",
    "otherwise": "FLOW: f\n  SCENARIO: a\n    THEN x\n      OTHERWISE |\n",
    "start": "FLOW: f\n  START |\n  GIVEN x\n",
    "run": "FLOW: f\n  SCENARIO: a\n    RUN |\n  SCENARIO: b\n",
    "run in brackets": "FLOW: f\n  SCENARIO: a\n    RUN all [|\n  SCENARIO: b c\n",
    "go": "FLOW: f\n  SCENARIO: a\n    GO |\n  SCENARIO: b\n",
    "go to": "FLOW: f\n  SCENARIO: a\n    GO to [|]\n  SCENARIO: b\n",
}


def cursor(flow: str) -> tuple[str, dict[str, int]]:
    text = flow.replace("|", "", 1)
    return text, Text(text).position(flow.index("|"))


def plain(snippet: str) -> str:
    """The text of a snippet with the default of every field."""
    filled: str = re.sub(r"\$\{\d+:((?:\\.|[^\\}])*)\}", r"\1", snippet)
    return str(re.sub(r"\\([\\$}])", r"\1", filled))


def apply(text: str, item: dict[str, Any]) -> str:
    edit = item["textEdit"]
    where = Text(text)
    start = where.offset(edit["range"]["start"]["line"], edit["range"]["start"]["character"])
    end = where.offset(edit["range"]["end"]["line"], edit["range"]["end"]["character"])
    new = edit["newText"]
    if item.get("insertTextFormat") == 2:
        new = plain(new)
    line = text[where.starts[edit["range"]["start"]["line"]] : start]
    margin = line[: len(line) - len(line.lstrip(" "))]
    return str(text[:start] + new.replace("\n", "\n" + margin) + text[end:])


def items(flow: str, snippets: bool = True) -> list[dict[str, Any]]:
    text, position = cursor(flow)
    found = completion.at(text, position, STEPS, snippets)
    assert isinstance(found, list)
    return found


def labels(flow: str) -> list[str]:
    return [item["label"] for item in items(flow)]


def read(text: str) -> list[str]:
    _, problems = parse(text, table(), "f.skein")
    return [f"{p.code} {p.message}" for p in problems]


def table() -> dict[str, str]:
    from skein.env.config import ProjectConfig
    from skein.registry import Registry

    return Registry(ProjectConfig(), ".").keyword_table()


@pytest.mark.parametrize("snippets", [True, False])
@pytest.mark.parametrize("name", FLOWS)
def test_every_completion_is_read_by_the_core(name: str, snippets: bool) -> None:
    text, _ = cursor(FLOWS[name])
    offered = items(FLOWS[name], snippets)
    assert offered, name
    for item in offered:
        assert read(apply(text, item)) == [], f"{name}: {item['label']}: {apply(text, item)!r}"


def test_the_keywords_that_may_stand_there() -> None:
    start = labels(FLOWS["start of a flow"])
    assert start == ["FLOW:"]
    top = labels(FLOWS["after the flow line"])
    assert {"BACKGROUND:", "SCENARIO:", "GIVEN", "START", "REQUIRES"} <= set(top)
    assert not {"AS", "WATCH", "PER", "FLOW:", "AND"} & set(top)
    assert set(labels(FLOWS["under background"])) == {"WATCH", "ON", "SERVE"}
    then = set(labels(FLOWS["under a then line"]))
    assert {"AS", "ON", "RETRY", "ONCE", "OTHERWISE", "WITH"} <= then
    # The core takes ONCE under every task line, and under no other.
    assert "ONCE" in labels(FLOWS["under a given line"])
    assert "ONCE" not in labels("FLOW: f\n  SCENARIO: a\n    WAIT x\n      |\n")
    assert set(labels(FLOWS["under a run line"])) == {"AS", "ON", "OTHERWISE"}
    assert "RETURN" not in labels(FLOWS["in the middle"])
    assert labels(FLOWS["half a keyword"]) == ["WHEN"]


def test_nothing_in_a_comment_a_doc_block_or_at_a_wrong_indent() -> None:
    for flow in (
        "FLOW: f\n  # GIVEN |\n",
        'FLOW: f\n  GIVEN x\n    """\n    |\n    """\n',
        "FLOW: f\n   |\n",
        "FLOW: f\n  GIVEN x\n      |\n",
        "FLOW: f\n  GO [a]\n    |\n",
    ):
        assert items(flow) == [], flow


def test_the_sentences_that_fit() -> None:
    assert labels(FLOWS["a sentence"]) == ["the list {path}"]
    assert labels(FLOWS["after and"]) == [r"the price is $ {value} }\ done"]
    assert "the line is skipped" in labels(FLOWS["otherwise"])
    assert "the line is skipped" not in labels("FLOW: f\n  THEN |\n")
    (item,) = items(FLOWS["half a sentence"])
    assert item["textEdit"]["newText"] == "the list ${1:path}"
    assert apply(cursor(FLOWS["half a sentence"])[0], item).splitlines()[2] == (
        "    GIVEN the list path"
    )
    (item,) = items(FLOWS["after and"])
    assert item["textEdit"]["newText"] == r"the price is \$ ${1:value} \}\\ done"


def test_the_scenarios_of_run_and_go() -> None:
    flow = (
        "FLOW: f\n  SCENARIO: a\n    RUN [b]\n  SCENARIO: b\n    RUN [|]\n  SCENARIO OUTLINE: c\n"
    )
    assert labels(flow) == ["c"]
    assert labels(flow.replace("RUN [|]", "GO to [|]")) == ["a"]


NAMES = {
    "names": [{"name": "pages", "line": 3, "outputs": {"text": "str"}, "always": False}],
    "loop_variables": [{"name": "item", "fields": ["id"]}],
    "inputs": ["help"],
    "config": [{"name": "channel", "type": "str"}],
    "needs": ["ticket"],
}


@pytest.mark.parametrize(
    "line",
    ["GIVEN x {|", "GIVEN x {pa|}", "GIVEN x {|} é", "RETURN {|", "GIVEN {in|put.x} é"],
)
def test_the_names_in_braces(line: str) -> None:
    text, position = cursor(f"FLOW: é\r\n  SCENARIO: a\r\n    {line}\r\n")
    found = completion.at(text, position, STEPS, True)
    assert isinstance(found, completion.Braces)
    offered = completion.names(found, NAMES)
    assert [item["label"] for item in offered] == [
        "pages.text?", "item", "item.id", "ticket", "input.help", "config.channel",
    ]  # fmt: skip
    for item in offered:
        after = apply(text, item)
        assert read(after) == [], after
        assert "}}" not in after and "??" not in after and "{" + item["label"] + "}" in after


def test_the_server_completes(tmp_path: Any) -> None:
    root = project(
        tmp_path / "p é",
        "from skein import given, when\n\n\n@given('the pages {path}', outputs={\"text\": str})\n"
        "def pages(ctx, path: str):\n    return {'text': path}\n",
    )
    text = "FLOW: f\n  GIVEN the pages a\n    AS [pages]\n  GIVEN the pages {}\n"
    path = root / "flows" / "f.skein"
    path.write_text(text, encoding="utf-8")
    editor = Editor()
    try:
        capabilities = {
            "textDocument": {"completion": {"completionItem": {"snippetSupport": True}}}
        }
        answer = editor.request("initialize", {"capabilities": capabilities})
        assert "{" in answer["result"]["capabilities"]["completionProvider"]["triggerCharacters"]
        editor.notify("initialized")
        uri = editor.open(path, text)
        editor.problems(uri)
        at = {"textDocument": {"uri": uri}, "position": {"line": 1, "character": 8}}
        for _ in range(100):
            result = editor.request("textDocument/completion", at)["result"]
            if not result["isIncomplete"]:
                break
            time.sleep(0.1)
        assert "the pages {path}" in [item["label"] for item in result["items"]]
        at["position"] = {"line": 3, "character": 19}
        result = editor.request("textDocument/completion", at)["result"]
        assert [item["label"] for item in result["items"]] == ["pages.text"]
        assert editor.end() == 0
    finally:
        editor.kill()
