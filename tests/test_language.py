"""The spec holds what the core knows, and nothing the core does not read."""

from __future__ import annotations

from importlib.metadata import EntryPoint, entry_points

import pytest
from skein.env.config import ProjectConfig
from skein.language import keywords
from skein.language.lexer import DOC_FENCE
from skein.language.parser import (
    PER_SUBLINES,
    SCENARIO_END,
    SCENARIO_HEAD,
    SUBLINE_UNDER,
    parse,
)
from skein.language.references import RESERVED
from skein.planner import dataflow
from skein.registry import Registry, discover

from skein_editor.language import Spec, language_spec
from tests.conftest import FIXTURES

TABLE = Registry(ProjectConfig(), ".").keyword_table()


def problems(text: str) -> list[str]:
    return [problem.code for problem in parse(text, TABLE)[1]]


def test_every_keyword_of_the_core_is_in_the_spec(spec: Spec) -> None:
    core = {
        *TABLE,
        *keywords.CONTINUATIONS,
        *keywords.CONTROL_KEYWORDS,
        *keywords.STRUCTURE_KEYWORDS,
        *keywords.SOFT_KEYWORDS,
    }
    assert set(spec.keywords) == core
    assert core >= {"GIVEN", "WHEN", "THEN", "START", "WAIT", "WATCH", "AND", "BUT", "OTHERWISE"}


def test_every_sub_line_of_the_parser_is_in_the_spec(spec: Spec) -> None:
    signs = {DOC_FENCE, "|"}
    read = {*SUBLINE_UNDER, *PER_SUBLINES, *SCENARIO_END, *SCENARIO_HEAD} - signs
    assert read <= set(spec.sublines)
    assert spec.doc_fence in signs


def test_the_groups_do_not_overlap(spec: Spec) -> None:
    groups = (*spec.structure, *spec.steps, *spec.control, *spec.sublines)
    assert len(groups) == len(set(groups))


def test_otherwise_and_the_facts_of_a_failure_come_from_the_core(
    monkeypatch: pytest.MonkeyPatch, spec: Spec
) -> None:
    assert spec.sublines.count("OTHERWISE") == 1
    assert spec.failure == ("step", "reason", "message")
    others = tuple(word for word in keywords.SOFT_KEYWORDS if word != "OTHERWISE")
    monkeypatch.setattr(keywords, "SOFT_KEYWORDS", others)
    monkeypatch.setitem(dataflow.RUN_FACTS, "failure", ("step", "place"))
    changed = language_spec()
    assert "OTHERWISE" not in changed.keywords
    assert changed.failure == ("step", "place")


class LoomKind:
    keywords = ("LOOM", "GO DEEP")


def test_the_keyword_of_an_added_kind_is_in_the_spec(monkeypatch: pytest.MonkeyPatch) -> None:
    installed = list(entry_points(group="skein.kinds"))
    added = EntryPoint("loom", f"{__name__}:LoomKind", "skein.kinds")

    def kinds(*, group: str) -> list[EntryPoint]:
        return [*installed, added] if group == "skein.kinds" else []

    monkeypatch.setattr(discover, "entry_points", kinds)
    spec = language_spec()
    assert {"LOOM", "GO DEEP", "THEN"} <= set(spec.steps)
    assert spec.keywords.index("GO DEEP") < spec.keywords.index("GO")
    assert spec.longer("GO") == ("DEEP",)


def test_the_words_inside_a_line_come_from_the_core(spec: Spec) -> None:
    assert spec.completions == {
        "RETRY": ("TIMES EVERY",),
        "GO": ("AT MOST", "TIMES"),
        "RETURN": ("AS", "AND"),
        "PER": ("IN",),
        "AFTER": ("AND",),
        "ALLOW": ("FAILURES",),
        "REQUIRES": ("AND",),
    }
    assert spec.reserved == RESERVED
    assert spec.operators == ("<=", ">=", "!=", "contains", "=", "<", ">")
    assert spec.durations == ("ms", "s", "min", "h", "d")
    assert spec.sizes == ("B", "KB", "MB", "GB")


def test_the_core_reads_failures_after_allow(spec: Spec) -> None:
    # The core has no data for this word, so its parser is asked.
    outline = "FLOW: f\n  SCENARIO OUTLINE: s\n    THEN x {{r}}\n    PER [r] IN {{input.r}}\n{}"
    word = spec.completions["ALLOW"][0]
    assert problems(outline.format(f"      ALLOW {{3}} {word}\n")) == []
    assert problems(outline.format("      ALLOW {3} FAILED\n")) == ["S038"]


def test_the_core_reads_these_lines_in_a_description(spec: Spec) -> None:
    # The core has no data for this either.
    marks = {"REQUIRES": "[a]", "NEEDS": "{a}", "ONCE": "{a.b}", "SERVE": "[a]", "WITH": "[a]"}
    flow = "FLOW: f\n  one\n  {}\n  two\n  THEN x\n"
    lines = {word: problems(flow.format(f"{word} {mark}")) for word, mark in marks.items()}
    assert tuple(word for word, found in lines.items() if not found) == spec.in_description


@pytest.mark.parametrize("path", FIXTURES, ids=lambda path: path.stem)
def test_the_core_reads_every_fixture(path: object) -> None:
    from pathlib import Path

    assert isinstance(path, Path)
    assert problems(path.read_text(encoding="utf-8")) == []


def test_the_fixtures_hold_every_keyword(spec: Spec) -> None:
    lines = [line.strip() for path in FIXTURES for line in path.read_text().splitlines()]
    table = dict.fromkeys(spec.keywords, "")
    found = {match[0] for line in lines if (match := keywords.match_keyword(line, table))}
    assert found == set(spec.keywords)
