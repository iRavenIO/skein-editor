"""The Vim files hold every keyword, load without an error and colour like the grammar."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from skein_editor import pictures, vim
from skein_editor import textmate as tm
from skein_editor.language import Spec, language_spec
from skein_editor.tokenizer import Tokenizer
from tests.conftest import FIXTURES, ROOT

EDITORS = [
    pytest.param(
        command,
        id=command[0],
        marks=pytest.mark.skipif(
            shutil.which(command[0]) is None, reason=f"{command[0]} is not on PATH"
        ),
    )
    for command in (["vim", "-es"], ["nvim", "--headless"])
]

# The highlight group that stands for a scope of the grammar.
GROUPS = {
    tm.LINE: "Statement",
    tm.SUBLINE: "Keyword",
    tm.OTHERWISE: "Special",
    tm.SECTION: "Title",
    tm.LABEL: "Label",
    tm.REFERENCE: "Identifier",
    tm.NAMESPACE: "Special",
    tm.OPTIONAL: "Delimiter",
    tm.DOC: "String",
    tm.TABLE: "",
    tm.TAG: "Tag",
    tm.COMMENT: "Comment",
    tm.NUMBER: "Number",
    tm.UNIT: "Type",
    tm.CONSTANT: "Constant",
    tm.OPERATOR: "Operator",
    tm.QUOTED: "String",
    tm.BARE: "String",
    tm.BINDING: "Type",
    tm.INPUT: "Identifier",
    tm.ESCAPE: "SpecialChar",
    tm.BRACE_OPEN: "Delimiter",
    tm.BRACE_CLOSE: "Delimiter",
    tm.LABEL_OPEN: "Delimiter",
    tm.LABEL_CLOSE: "Delimiter",
    tm.VALUE_OPEN: "Delimiter",
    tm.VALUE_CLOSE: "Delimiter",
    tm.FENCE_OPEN: "String",
    tm.FENCE_CLOSE: "String",
    tm.CELL: "Delimiter",
    tm.HASH: "Comment",
}

# Lines that a person writes on the way to a right one.
UNFINISHED = """\
FLOW: f
  Text {a.b} [c]
  REQUIRES {a} [a] AND [b c] AND the [d] and [e]AND[f]
  @needs:gpu {a.b}
  More {a.b} [c]
  THENCE it goes
  BACKGROUND:
  THEN
  then THEN {a.b} {} {input} {open
    ON [level = poor
    ON [level=poor]
    ON it "is [a]" [the level = poor]
    RETRY 3 TIMES EVERY day
    TIMEOUT
    WITH WITH = 3
    WITH "a [b]" [ c ] AND [d e] {a.b} [f-g] [
    ONCE "of {a.b}" {a.b?} [c] {a.b
    ONCE
    REQUIRES
    REQUIRES one AND [a:b/c.d-e] AND  "x" [:a] and [b] AND
    NEEDS {a} "{b}" {a.b} {a?} {input} {inputs} {0} [c] {d
    NEEDS
    OTHERWISE
    OTHERWISE [a] "{a.b}" {failure} {failure.step} {failure.steps} {failure.step?} {failure.step.a}
    OTHERWISE {failure.reason}{failure.message} {xfailure.step} {{failure.step}} {failure.step
    OTHERWISE: {a}
    OTHERWISES {a}
    otherwise OTHERWISE {failure.step}
    SERVE the [model] {a}
    IN PARALLEL {0}
    ALLOW 3 FAILURES
  RUN [A] AND [B] AT MOST 3 TIMES
  RUN {a.b} "x [y]" [A] {a.b} "x [y] {z}" [B] {input} {input.c?} "open {a.b}
  GO "AT MOST 1 TIME" [A] AT MOST 2 TIMES {a.b} "AT MOST 1 TIME"
  GO AT MOST 3 TIMES {a} [A] "b"
  RETURN {a.b} AND more AS text
  GO to [A] AT MOST 1 TIME
  | {a.b} |

  | {a.b} | \\| |
  GIVEN {a.b}
  @a b @c
  PER [x] in {a.b} IN {a.b} IN
  SCENARIO:
  \"""
  {{a}} {{a} {{{a}}} {1} {a.1?}
  \""" no
"""


def run(editor: list[str], *commands: str, groups: Path | None = None) -> None:
    options = ["-u", "NONE", "-i", "NONE", "-n", "--cmd", "set nocompatible"]
    script = [part for command in (*commands, "qa!") for part in ("-c", command)]
    done = subprocess.run(
        [*editor, *options, *script],
        cwd=ROOT,
        env={**os.environ, "SKEIN_GROUPS": str(groups)},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert "Error" not in done.stderr and "E4" not in done.stderr, done.stderr


OPEN = ("set runtimepath^=vim", "filetype plugin on", "syntax on")


def test_every_keyword_is_in_the_syntax_file(spec: Spec) -> None:
    text = (ROOT / "vim" / "syntax" / "skein.vim").read_text(encoding="utf-8")
    for keyword in (*spec.keywords, *(w for words in spec.completions.values() for w in words)):
        assert re.search(rf"(?<![A-Z]){re.escape(keyword)}(?![A-Z])", text), keyword


def test_every_group_is_linked(spec: Spec) -> None:
    text = vim.syntax(spec)
    used = set(re.findall(r"^syntax (?:match|region) (\w+)", text, re.MULTILINE))
    used |= set(re.findall(r"matchgroup=(skein\w+)", text))
    plain = {"skeinLine", "skeinValueLine", "skeinFlow", "skeinTable", "skeinRow"}
    plain |= {"skeinCap", "skeinIgnored", "skeinCall", "skeinCallCap", "skeinFlowLine"}
    assert used - plain == set(vim.LINKS)


def test_every_link_is_a_standard_group() -> None:
    # `:help group-name`, and Title of `:help highlight-groups`: every colour scheme has them.
    standard = """Comment Constant String Character Number Boolean Float Identifier Function
        Statement Conditional Repeat Label Operator Keyword Exception PreProc Include Define Macro
        PreCondit Type StorageClass Structure Typedef Special SpecialChar Tag Delimiter
        SpecialComment Debug Title"""
    assert set(vim.LINKS.values()) <= set(standard.split())


def test_the_page_names_the_group_of_each_word(spec: Spec) -> None:
    page = (ROOT / "vim" / "README.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| (`.*`) \| `(\w+)` \|$", page, re.MULTILINE)
    named = {word: group for words, group in rows for word in re.findall(r"`([^`]+)`", words)}
    grammar = Tokenizer(json.loads(tm.grammar(spec)))
    for line, scopes in zip(
        pictures.FLOW.splitlines(), grammar.characters(pictures.FLOW), strict=False
    ):
        for word in named:
            if (at := line.find(word)) >= 0 and (scope := scopes[at + word.startswith(("{", "["))]):
                assert GROUPS[scope[-1]] == named[word], (word, line)
    assert len(named) == 17
    assert all(word in pictures.FLOW for word in named)


@pytest.mark.skipif(shutil.which("vim") is None, reason="vim is not on PATH")
def test_vim_loads_the_syntax_file() -> None:
    command = ["vim", "-Es", "-u", "NONE", "-c", "source vim/syntax/skein.vim", "-c", "q"]
    done = subprocess.run(command, cwd=ROOT, stdin=subprocess.DEVNULL, timeout=30)
    assert done.returncode == 0


@pytest.mark.parametrize("editor", EDITORS)
def test_the_file_type_and_its_settings(editor: list[str], tmp_path: Path) -> None:
    out = tmp_path / "out"
    values = "[&filetype, &commentstring, &shiftwidth, &softtabstop, &expandtab]"
    run(
        editor,
        *OPEN,
        f"edit {tmp_path / 'a.skein'}",
        f"call writefile([json_encode({values})], '{out}')",
    )
    assert json.loads(out.read_text()) == ["skein", "# %s", 2, 2, 1]


@pytest.mark.parametrize("name", [*(path.name for path in FIXTURES), "unfinished"])
@pytest.mark.parametrize("editor", EDITORS)
def test_vim_colours_like_the_grammar(
    editor: list[str], name: str, spec: Spec, tmp_path: Path
) -> None:
    path = ROOT / "tests" / "fixtures" / name
    if name == "unfinished":
        path = tmp_path / "unfinished.skein"
        path.write_text(UNFINISHED, encoding="utf-8")
    text = path.read_text(encoding="utf-8")
    assert text.isascii()  # Vim counts bytes
    out = tmp_path / "groups"
    run(editor, *OPEN, f"edit {path}", "source tests/groups.vim", groups=out)
    rows = [json.loads(row) for row in out.read_text().splitlines()]
    expected = Tokenizer(json.loads(tm.grammar(spec))).characters(text)
    for line, groups, scopes in zip(text.splitlines(), rows, expected, strict=False):
        in_vim = [vim.LINKS.get(group, "") for group in groups]
        in_grammar = [GROUPS[scope[-1]] if scope else "" for scope in scopes]
        visible = [i for i, character in enumerate(line) if character != " "]
        assert [(line[i], in_vim[i]) for i in visible] == [
            (line[i], in_grammar[i]) for i in visible
        ], line
    assert len(rows) == len(text.splitlines())


@pytest.mark.parametrize("editor", EDITORS)
def test_the_longer_keyword_of_an_added_kind_wins(editor: list[str], tmp_path: Path) -> None:
    spec = language_spec({"THEN": "task", "GO": "scenario", "GO DEEP": "loom"})
    (tmp_path / "skein.vim").write_text(vim.syntax(spec), encoding="utf-8")
    feature, out = tmp_path / "a.txt", tmp_path / "groups"
    feature.write_text("GO DEEP {a}\nGO DEEPER [a]\n", encoding="utf-8")
    script = f"source {tmp_path / 'skein.vim'}"
    run(editor, "syntax on", f"edit {feature}", script, "source tests/groups.vim", groups=out)
    rows = [json.loads(row) for row in out.read_text().splitlines()]
    assert [row.count("skeinKeyword") for row in rows] == [len("GO DEEP"), len("GO")]
