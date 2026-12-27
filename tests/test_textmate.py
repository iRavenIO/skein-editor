"""The TextMate grammar colours what the core reads, and leaves the rest alone."""

from __future__ import annotations

import json
from itertools import groupby
from pathlib import Path

import pytest
from skein.env.config import ProjectConfig
from skein.language.keywords import match_words
from skein.language.lexer import lex
from skein.language.marks import (
    read_call,
    read_needs,
    read_once,
    read_requires,
    read_serve,
    read_with,
)
from skein.language.parser import parse
from skein.language.references import find_references
from skein.model.binding import binding_text
from skein.model.feature import Location
from skein.registry import Registry

from skein_editor import textmate as tm
from skein_editor.language import Spec, language_spec
from skein_editor.tokenizer import Tokenizer
from tests.conftest import FIXTURES

KEYWORD_SCOPES = {tm.LINE, tm.SUBLINE, tm.OTHERWISE, tm.SECTION}


@pytest.fixture(scope="module")
def tokenizer(spec: Spec) -> Tokenizer:
    return Tokenizer(json.loads(tm.grammar(spec)))


def coloured(tokenizer: Tokenizer, text: str) -> list[tuple[str, str]]:
    """The coloured parts of a text, each with its innermost scope."""
    return [
        (token.text.strip(), token.scopes[-1])
        for token in tokenizer.tokens(text)
        if token.scopes and token.text.strip()
    ]


def words(tokenizer: Tokenizer, text: str) -> list[str]:
    return [part for part, scope in coloured(tokenizer, text) if scope in KEYWORD_SCOPES]


REF = [("{", tm.BRACE_OPEN), ("a.b", tm.REFERENCE), ("}", tm.BRACE_CLOSE)]


def label(name: str, scope: str = tm.LABEL) -> list[tuple[str, str]]:
    return [("[", tm.LABEL_OPEN), (name, scope), ("]", tm.LABEL_CLOSE)]


def needed(name: str) -> list[tuple[str, str]]:
    return [("{", tm.BRACE_OPEN), (name, tm.INPUT), ("}", tm.BRACE_CLOSE)]


def failure(field: str) -> list[tuple[str, str]]:
    return [
        ("{", tm.BRACE_OPEN),
        ("failure", tm.NAMESPACE),
        ("." + field, tm.REFERENCE),
        ("}", tm.BRACE_CLOSE),
    ]


def value(text: str) -> list[tuple[str, str]]:
    return [("{", tm.VALUE_OPEN), (text, tm.NUMBER), ("}", tm.VALUE_CLOSE)]


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("THEN write {a.b}", [("THEN", tm.LINE), *REF]),
        ("AND write {a.b}", [("AND", tm.LINE), *REF]),
        ("THEN", [("THEN", tm.LINE)]),
        ("RUN [Fix it]", [("RUN", tm.LINE), *label("Fix it")]),
        (
            "GO back to [Fix] AT MOST 3 TIMES",
            [("GO", tm.LINE), *label("Fix")]
            + [("AT MOST", tm.LINE), ("3", tm.NUMBER), ("TIMES", tm.LINE)],
        ),
        ("RETURN the {a.b}", [("RETURN", tm.LINE), *REF]),
        (
            "RETURN {a.b} AS [x] AND {a.b} AS [y]",
            [("RETURN", tm.LINE), *REF, ("AS", tm.LINE), *label("x"), ("AND", tm.LINE)]
            + [*REF, ("AS", tm.LINE), *label("y")],
        ),
        ('FAIL with "no {a.b}"', [("FAIL", tm.LINE), ('"no {a.b}"', tm.QUOTED)]),
        ("AS the [docs]", [("AS", tm.SUBLINE), *label("docs")]),
        (
            "RETRY 3 TIMES EVERY 10 s",
            [("RETRY", tm.SUBLINE), ("3", tm.NUMBER), ("TIMES EVERY", tm.SUBLINE)]
            + [("10", tm.NUMBER), ("s", tm.UNIT)],
        ),
        ("TIMEOUT 1.5min", [("TIMEOUT", tm.SUBLINE), ("1.5", tm.NUMBER), ("min", tm.UNIT)]),
        (
            'RUN "a [b] {c}" [Fix] of {a.b} as "x [y] {z}"',
            [("RUN", tm.LINE), *label("Fix"), *REF, ('"x [y] {z}"', tm.QUOTED)],
        ),
        (
            'GO to [Fix] with {a.b} because "no" AT MOST 3 TIMES',
            [("GO", tm.LINE), *label("Fix"), *REF, ('"no"', tm.QUOTED)]
            + [("AT MOST", tm.LINE), ("3", tm.NUMBER), ("TIMES", tm.LINE)],
        ),
        (
            "WITH the fast model [model_fast]",
            [("WITH", tm.SUBLINE), *label("model_fast", tm.BINDING)],
        ),
        (
            "WITH [writer] writes and [judge-2] checks",
            [("WITH", tm.SUBLINE), *label("writer", tm.BINDING), *label("judge-2", tm.BINDING)],
        ),
        ("ONCE", [("ONCE", tm.SUBLINE)]),
        ("ONCE for the ticket {a.b}", [("ONCE", tm.SUBLINE), *REF]),
        (
            "REQUIRES a card [gpu] AND much memory [size:large] AND [a/b.c-1]",
            [("REQUIRES", tm.SUBLINE), *label("gpu", tm.TAG), ("AND", tm.SUBLINE)]
            + [*label("size:large", tm.TAG), ("AND", tm.SUBLINE), *label("a/b.c-1", tm.TAG)],
        ),
        (
            "NEEDS {item} because {reason}",
            [("NEEDS", tm.SUBLINE), *needed("item"), *needed("reason")],
        ),
        ("SERVE the model [timestral]", [("SERVE", tm.SUBLINE), *label("timestral")]),
        (
            "PER one [x] IN {a.b}",
            [("PER", tm.SUBLINE), *label("x"), ("IN", tm.SUBLINE), *REF],
        ),
        ("IN BATCHES OF 20", [("IN BATCHES OF", tm.SUBLINE), ("20", tm.NUMBER)]),
        ("IN CHUNKS OF 64 MB", [("IN CHUNKS OF", tm.SUBLINE), ("64", tm.NUMBER), ("MB", tm.UNIT)]),
        ("IN PARALLEL", [("IN PARALLEL", tm.SUBLINE)]),
        ("IN PARALLEL {4}", [("IN PARALLEL", tm.SUBLINE), *value("4")]),
        ("SAMPLE 6", [("SAMPLE", tm.SUBLINE), ("6", tm.NUMBER)]),
        ("STOP ON FAILURE", [("STOP ON FAILURE", tm.SUBLINE)]),
        (
            "ALLOW {5%} FAILURES",
            [("ALLOW", tm.SUBLINE), *value("5%"), ("FAILURES", tm.SUBLINE)],
        ),
        (
            "AFTER [A] AND [B]",
            [("AFTER", tm.SUBLINE), *label("A"), ("AND", tm.SUBLINE), *label("B")],
        ),
        ("OTHERWISE the line is skipped", [("OTHERWISE", tm.OTHERWISE)]),
        ("OTHERWISE", [("OTHERWISE", tm.OTHERWISE)]),
        # The sentence of a step: references are read, also in quotes, and other marks are not.
        ('OTHERWISE [x] "{a.b}" AND more AS [y]', [("OTHERWISE", tm.OTHERWISE), *REF]),
        (
            "OTHERWISE {failure.step} {failure.reason} {failure.message}",
            [("OTHERWISE", tm.OTHERWISE)]
            + [*failure("step"), *failure("reason"), *failure("message")],
        ),
        ("SCENARIO: Fix it", [("SCENARIO:", tm.SECTION), ("Fix it", tm.LABEL)]),
        ("SCENARIO OUTLINE: A", [("SCENARIO OUTLINE:", tm.SECTION), ("A", tm.LABEL)]),
        ("BACKGROUND:", [("BACKGROUND:", tm.SECTION)]),
        ("FLOW: A {a.b} [c]", [("FLOW:", tm.SECTION), ("A {a.b} [c]", tm.LABEL)]),
        ("FLOW:", [("FLOW:", tm.SECTION)]),
        ("# THEN {a.b}", [("#", tm.HASH), ("THEN {a.b}", tm.COMMENT)]),
    ],
)
@pytest.mark.parametrize("indent", ["", "    "])
def test_a_line(
    tokenizer: Tokenizer, indent: str, line: str, expected: list[tuple[str, str]]
) -> None:
    assert coloured(tokenizer, indent + line) == expected


@pytest.mark.parametrize(
    ("condition", "expected"),
    [
        ("failed", [("failed", tm.CONSTANT)]),
        ("rejected", [("rejected", tm.LABEL)]),
        ("2", [("2", tm.NUMBER)]),
        ("!valid", [("!", tm.OPERATOR), ("valid", tm.LABEL)]),
        ("level = poor", [("level", tm.LABEL), ("=", tm.OPERATOR), ("poor", tm.BARE)]),
        ("sure != true", [("sure", tm.LABEL), ("!=", tm.OPERATOR), ("true", tm.CONSTANT)]),
        ("score <= -0.5", [("score", tm.LABEL), ("<=", tm.OPERATOR), ("-0.5", tm.NUMBER)]),
        (
            'text contains "a b"',
            [("text", tm.LABEL), ("contains", tm.OPERATOR), ('"a b"', tm.QUOTED)],
        ),
        # Not conditions: the core wants spaces around the sign and one word before it.
        ("level=poor", [("level=poor", tm.LABEL)]),
        ("the level = poor", [("the level = poor", tm.LABEL)]),
    ],
)
def test_a_condition(tokenizer: Tokenizer, condition: str, expected: list[tuple[str, str]]) -> None:
    found = coloured(tokenizer, f"  ON it is [{condition}]")
    assert found == [
        ("ON", tm.SUBLINE),
        ("[", tm.LABEL_OPEN),
        *expected,
        ("]", tm.LABEL_CLOSE),
    ]


@pytest.mark.parametrize(
    ("line", "keywords"),
    [
        ("then write", []),
        ("Then write", []),
        ("THENCE write", []),
        ("THEN: write", []),
        ("in PARALLEL", []),
        ("write THEN wait", []),
        ("THEN write AND wait AS [x] ON [y]", ["THEN"]),
        ("THEN allow {a.b} FAILURES AT MOST 3 TIMES", ["THEN"]),
        ("RUN [A] AND [B] AT MOST 3 TIMES", ["RUN"]),
        ("RETURN {a.b} AND more AS text", ["RETURN"]),
        ("GO to [A] AT MOST three TIMES", ["GO"]),
        ("RETRY 3 TIMES EVERY day", ["RETRY"]),
        ("ALLOW 3 FAILURES", ["ALLOW"]),
        ("AFTER [A] and [B]", ["AFTER"]),
        ("PER [x] in {a.b}", ["PER"]),
        ("REQUIRES [a] and [b]", ["REQUIRES"]),
        ("REQUIRES one AND two [b] AND more", ["REQUIRES"]),
        ("WITH [a] AND [b]", ["WITH"]),
        ("NEEDS {a} AND {b}", ["NEEDS"]),
        ("ONCE AND more", ["ONCE"]),
        ("needs {a}", []),
        ("REQUIRESX [a]", []),
        ("ON the FAILURES AND more [x]", ["ON"]),
        ("OTHERWISE it is done AND written ON time", ["OTHERWISE"]),
        ("Otherwise it is done", []),
        ("OTHERWISE: it is done", []),
        ("OTHERWISES it is done", []),
        ("THEN it is done OTHERWISE not", ["THEN"]),
        ("SCENARIO without a colon", []),
        ("IN BATCHES", []),
    ],
)
def test_a_word_in_the_text_is_not_a_keyword(
    tokenizer: Tokenizer, line: str, keywords: list[str]
) -> None:
    assert words(tokenizer, "  " + line) == keywords


@pytest.mark.parametrize(
    "line",
    [
        "THEN a [name] in a step",
        "THEN {} {input} {run?} {a b} {a..b} {open",
        'THEN is "quoted" # and no comment',
        "RUN with {a.b} and an open [name",
        "AS {a.b}",
        "IN BATCHES OF {a.b}",
        "IN PARALLEL {0}",
        # The form of WITH before 0.7, and marks that belong to another line.
        "WITH model = fast",
        "WITH {a.b} [two words]",
        "ONCE for [name]",
        'ONCE for "the {a.b}"',
        "REQUIRES {a.b} [two words]",
        "NEEDS {a.b} {a?} {input} [name]",
        "SERVE {a.b}",
    ],
)
def test_a_mark_that_the_core_does_not_read_is_text(tokenizer: Tokenizer, line: str) -> None:
    assert len(coloured(tokenizer, "  " + line)) == 1


@pytest.mark.parametrize("line", ["@needs:gpu", "@needs:gpu @b"])
def test_a_tag_line_has_no_colour(tokenizer: Tokenizer, line: str) -> None:
    # The core refuses it (S040): REQUIRES takes its place.
    assert coloured(tokenizer, "  " + line) == []


def test_an_open_bracket_does_not_reach_the_next_line(tokenizer: Tokenizer) -> None:
    found = coloured(tokenizer, "  ON [level = poor\n  RUN [A")
    assert found == [("ON", tm.SUBLINE), ("RUN", tm.LINE)]


def test_a_reserved_name_and_the_question_mark(tokenizer: Tokenizer) -> None:
    assert coloured(tokenizer, "of {input.repo?} and {inputs.a}") == [
        ("{", tm.BRACE_OPEN),
        ("input", tm.NAMESPACE),
        (".repo", tm.REFERENCE),
        ("?", tm.OPTIONAL),
        ("}", tm.BRACE_CLOSE),
        ("{", tm.BRACE_OPEN),
        ("inputs.a", tm.REFERENCE),
        ("}", tm.BRACE_CLOSE),
    ]


@pytest.mark.parametrize(
    "line",
    [
        # Elsewhere a line may have the name `failure`.
        "THEN {failure.step}",
        "ONCE for {failure.step}",
        # Not one of the three facts.
        "OTHERWISE {failure.steps}",
        "OTHERWISE {failure.step.name}",
        "OTHERWISE {failure}",
        "OTHERWISE {failures.step}",
    ],
)
def test_failure_is_a_name_like_any_other(tokenizer: Tokenizer, line: str) -> None:
    scopes = [scope for _, scope in coloured(tokenizer, line)]
    assert scopes[1:] == [tm.BRACE_OPEN, tm.REFERENCE, tm.BRACE_CLOSE]


# Names that the usual themes give a colour. `entity.name.section` and `entity.name.label` are not
# among them: VS Code's own light theme shows both as plain text.
COLOURED = (
    "comment",
    "constant.character",
    "constant.language",
    "constant.numeric",
    "entity.name.function",
    "entity.name.tag",
    "entity.name.type",
    "keyword.control",
    "keyword.other",
    "keyword.operator",
    "string",
    "variable",
)


def test_the_usual_themes_colour_every_kind_of_word(tokenizer: Tokenizer) -> None:
    plain = set()
    for path in FIXTURES:
        for token in tokenizer.tokens(path.read_text(encoding="utf-8")):
            # The signs around a word have its colour, or none. The text of a table is text.
            scopes = [scope for scope in token.scopes if not scope.startswith(("punct", "markup"))]
            if scopes and not any(scope.startswith(COLOURED) for scope in scopes):
                plain.add(token.scopes)
    assert plain == set()


@pytest.mark.parametrize(
    ("line", "part", "scope"),
    [
        ("FLOW: f", "FLOW:", "entity.name.section.skein"),
        ("BACKGROUND:", "BACKGROUND:", "entity.name.section.skein"),
        ("SCENARIO: Fix it", "SCENARIO:", "entity.name.section.skein"),
        ("SCENARIO: Fix it", "Fix it", "entity.name.label.skein"),
        ("AS the [docs]", "docs", "entity.name.label.skein"),
        ("ON [level = poor]", "level", "entity.name.label.skein"),
    ],
)
def test_a_name_that_other_tools_use_is_still_there(
    tokenizer: Tokenizer, line: str, part: str, scope: str
) -> None:
    [scopes] = [token.scopes for token in tokenizer.tokens(line) if token.text.strip() == part]
    assert scope in scopes


def test_a_title_has_a_scope_around_its_name(tokenizer: Tokenizer) -> None:
    # A theme can set the name of a flow or a scenario apart from the same name in brackets.
    text = "FLOW: No guest\n  GO to [No guest]\n  SCENARIO: No guest"
    found = [token.scopes for token in tokenizer.tokens(text) if token.text == "No guest"]
    name = tuple(tm.LABEL_SCOPES.split())
    assert found == [(tm.TITLE, *name), name, (tm.TITLE, *name)]


def test_otherwise_has_a_scope_of_its_own(spec: Spec, tokenizer: Tokenizer) -> None:
    scopes = {word: coloured(tokenizer, "  " + word)[0][1] for word in spec.keywords}
    assert [word for word in scopes if scopes[word] == tm.OTHERWISE] == ["OTHERWISE"]


@pytest.mark.parametrize(
    "above",
    [
        "FLOW: f\n  THEN x\n    ONCE {input.a}",
        "FLOW: f\n  RUN [s]\n    AS [r]",
        "FLOW: f\n  SCENARIO: s\n    THEN x\n    RETURN {input.a}",
    ],
    ids=["line", "run", "scenario"],
)
def test_otherwise_is_coloured_in_each_place_where_the_core_reads_it(
    tokenizer: Tokenizer, above: str
) -> None:
    text = f"{above}\n    OTHERWISE tell {{failure.reason}} of {{a.b}}"
    assert parse(text, Registry(ProjectConfig(), ".").keyword_table())[1] == []
    before = len(coloured(tokenizer, above))
    assert coloured(tokenizer, text)[before:] == [
        ("OTHERWISE", tm.OTHERWISE),
        ("{", tm.BRACE_OPEN),
        ("failure", tm.NAMESPACE),
        (".reason", tm.REFERENCE),
        ("}", tm.BRACE_CLOSE),
        ("{", tm.BRACE_OPEN),
        ("a.b", tm.REFERENCE),
        ("}", tm.BRACE_CLOSE),
    ]


def test_the_settings_under_otherwise(tokenizer: Tokenizer) -> None:
    text = """    OTHERWISE the mail is looked up
      WITH the mail archive [archive]
      RETRY 2 TIMES EVERY 1 min
      TIMEOUT 30s
    ON it is [failed]"""
    expected = ["OTHERWISE", "WITH", "RETRY", "TIMES EVERY", "TIMEOUT", "ON"]
    assert words(tokenizer, text) == expected
    assert ("archive", tm.BINDING) in coloured(tokenizer, text)
    assert ("30", tm.NUMBER) in coloured(tokenizer, text)


def test_a_doc_string(tokenizer: Tokenizer) -> None:
    text = '''  """
  THEN {a.b} {{c}} {"ok": 1} {2}
  # text
  not the end """
  """
  THEN x'''
    assert coloured(tokenizer, text) == [
        ('"""', tm.FENCE_OPEN),
        ("THEN", tm.DOC),
        *REF,
        ("{{c}}", tm.ESCAPE),
        ('{"ok": 1} {2}', tm.DOC),
        ("# text", tm.DOC),
        ('not the end """', tm.DOC),
        ('"""', tm.FENCE_CLOSE),
        ("THEN", tm.LINE),
    ]


def test_a_doc_string_that_starts_and_ends_on_one_line_stays_open(tokenizer: Tokenizer) -> None:
    # As in the core's lexer: only a line that is nothing but the fence closes it.
    assert words(tokenizer, '"""text"""\nTHEN x\n"""\nTHEN y') == ["THEN"]


def test_the_header_of_a_table_has_no_references(tokenizer: Tokenizer) -> None:
    found = coloured(tokenizer, "  | {a.b} |\n\n  # note\n  | {a.b} \\| |\n  THEN {a.b}")
    assert found == [
        ("|", tm.CELL),
        ("{a.b}", tm.TABLE),
        ("|", tm.CELL),
        ("#", tm.HASH),
        ("note", tm.COMMENT),
        ("|", tm.CELL),
        *REF,
        ("\\|", tm.ESCAPE),
        ("|", tm.CELL),
        ("THEN", tm.LINE),
        *REF,
    ]


@pytest.mark.parametrize("after", ["THEN x", "  | a |", "SCENARIO: A", '"""'])
def test_the_description_ends_at_the_first_line_that_is_read(
    tokenizer: Tokenizer, after: str
) -> None:
    text = "FLOW: f\n  the text {a.b}\n\n  THENCE [x]\n  "
    assert coloured(tokenizer, text) == [("FLOW:", tm.SECTION), ("f", tm.LABEL)]
    assert coloured(tokenizer, text + after)[2:] == coloured(tokenizer, after)


@pytest.mark.parametrize("between", ["REQUIRES the card [gpu]", "@needs:gpu", "# note"])
def test_the_description_goes_on(tokenizer: Tokenizer, between: str) -> None:
    found = coloured(tokenizer, f"FLOW: f\n  one {{a.b}}\n  {between}\n  two {{a.b}}\n  THEN x")
    expected = coloured(tokenizer, "  " + between)
    assert found == [
        ("FLOW:", tm.SECTION),
        ("f", tm.LABEL),
        *expected,
        ("THEN", tm.LINE),
    ]


def test_the_keyword_of_an_added_kind_is_coloured() -> None:
    spec = language_spec({"THEN": "task", "GO": "scenario", "GO DEEP": "loom"})
    tokenizer = Tokenizer(json.loads(tm.grammar(spec)))
    assert coloured(tokenizer, "GO DEEP into {a.b} [x]") == [("GO DEEP", tm.LINE), *REF]
    assert coloured(tokenizer, "GO DEEPER [x]") == [("GO", tm.LINE), *label("x")]


@pytest.mark.parametrize("path", FIXTURES, ids=lambda path: path.stem)
def test_the_grammar_agrees_with_the_core(tokenizer: Tokenizer, spec: Spec, path: Path) -> None:
    """Every line starts with the keyword that the core reads, and a step line holds the
    references that the core finds."""
    text = path.read_text(encoding="utf-8")
    scopes = tokenizer.characters(text)
    checked = 0
    for raw in lex(text)[0]:
        if raw.kind != "line":
            continue
        row = scopes[raw.location.line - 1][raw.location.column - 1 :]
        found = match_words(raw.text, spec.keywords)
        length = next((i for i, s in enumerate(row) if not KEYWORD_SCOPES & {*s}), len(row))
        assert raw.text[:length] == (found[0] if found else ""), raw
        if found and found[0] in (*spec.steps, "OTHERWISE"):
            inside = {i for (start, end), _ in find_references(raw.text) for i in range(start, end)}
            assert inside == {i for i, s in enumerate(row) if tm.REFERENCE in s}, raw
            checked += 1
    assert checked > 0


MARKED = ("RUN", "GO", "WITH", "ONCE", "REQUIRES", "NEEDS", "SERVE")


def marks_of_the_core(keyword: str, text: str) -> list[tuple[str, str]]:
    """What the core reads in a line, apart from the name of the scenario it calls, each part
    with its scope."""
    at = Location("f", 1)
    if keyword == "WITH":
        return [(f"[{name}]", tm.BINDING) for name in read_with(text, at).names]
    if keyword == "REQUIRES":
        return [(f"[{tag}]", tm.TAG) for tag in read_requires(text, at).tags]
    if keyword == "NEEDS":
        return [(f"{{{name}}}", tm.INPUT) for name in read_needs(text, at).names]
    if keyword == "SERVE":
        return [(f"[{read_serve(text, at).name}]", tm.LABEL)]
    if keyword == "ONCE":
        value = read_once(text, at).reference
        return [(binding_text(value), tm.REFERENCE)] if value else []
    call = read_call(text)
    assert call is not None
    return [
        (f'"{value}"', tm.QUOTED) if isinstance(value, str) else (binding_text(value), tm.REFERENCE)
        for value in call[0]
    ]


@pytest.mark.parametrize("path", FIXTURES, ids=lambda path: path.stem)
def test_the_marks_agree_with_the_core(tokenizer: Tokenizer, path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    scopes = tokenizer.characters(text)
    checked = 0
    for raw in lex(text)[0]:
        found = match_words(raw.text, MARKED) if raw.kind == "line" else None
        if found is None:
            continue
        keyword, rest = found
        known = {tm.BINDING, tm.TAG, tm.INPUT, tm.REFERENCE, tm.QUOTED}
        known |= {tm.LABEL} if keyword not in ("RUN", "GO") else set()
        row = scopes[raw.location.line - 1][raw.location.column - 1 :]
        found_scopes = [next(iter(known & {*scope}), "") for scope in row]
        runs = groupby(zip(raw.text, found_scopes, strict=True), lambda pair: pair[1])
        parts = [("".join(character for character, _ in run), scope) for scope, run in runs]
        assert [part for part in parts if part[1]] == marks_of_the_core(keyword, rest), raw
        checked += 1
    assert checked > 0


def test_every_rule_is_used(spec: Spec) -> None:
    grammar = json.loads(tm.grammar(spec))
    text = json.dumps(grammar)
    assert grammar["scopeName"] == "source.skein"
    for name in grammar["repository"]:
        assert f'"#{name}"' in text, name
