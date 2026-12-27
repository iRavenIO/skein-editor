"""What stands at a position of a flow: its lines, their levels and their keywords. It reads
the text only, so it works on a flow that is half written."""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass

from skein.language.lexer import DOC_FENCE

from skein_editor.language import Spec, language_spec
from skein_editor.server.positions import Text, units

OTHERWISE = "OTHERWISE"


@functools.cache
def spec() -> Spec:
    return language_spec()


@dataclass(frozen=True)
class Row:
    """A line. `keyword` is None when it starts with none. `quoted` lines belong to a doc
    block, its fences included."""

    text: str
    level: int
    keyword: str | None
    rest: str  # behind the keyword, without the spaces around it
    start: int  # the index of `rest` in `text`
    quoted: bool

    @property
    def said(self) -> bool:
        """Whether the line says something of the flow: not blank, no comment, no doc."""
        stripped = self.text.strip()
        return not (self.quoted or not stripped or stripped.startswith(("#", "|")))


def keyword_of(text: str) -> tuple[str | None, int]:
    """The keyword a line starts with, and where what follows it begins."""
    margin = len(text) - len(text.lstrip(" "))
    body = text[margin:]
    for word in spec().keywords:
        if body.startswith(word):
            after = body[len(word) :]
            if word.endswith(":") or not after or after[0] == " ":
                return word, len(text) - len(after.lstrip(" "))
    return None, margin


class Flow:
    """The lines of a text, as the protocol counts them."""

    def __init__(self, text: str) -> None:
        self.text = Text(text)
        self.rows: list[Row] = []
        inside = False
        for start, stop in zip(self.text.starts, self.text.stops, strict=True):
            line = text[start:stop]
            fence = line.strip() == DOC_FENCE if inside else line.strip().startswith(DOC_FENCE)
            word, at = keyword_of(line)
            margin = len(line) - len(line.lstrip(" "))
            row = Row(line, margin // 2, word, line[at:].rstrip(), at, inside or fence)
            self.rows.append(row)
            if fence:
                inside = not inside

    def parent(self, number: int, level: int) -> int | None:
        """The line that a line at this level and number stands under."""
        for at in range(number - 1, -1, -1):
            if self.rows[at].said and self.rows[at].level < level:
                return at
        return None

    def siblings(self, number: int, level: int) -> tuple[list[Row], list[Row]]:
        """The lines at this level under the same line, above and below this one."""
        above: list[Row] = []
        for row in reversed(self.rows[:number]):
            if row.said and row.level < level:
                break
            if row.said and row.level == level:
                above.append(row)
        below: list[Row] = []
        for row in self.rows[number + 1 :]:
            if row.said and row.level < level:
                break
            if row.said and row.level == level:
                below.append(row)
        return above[::-1], below

    def step_word(self, number: int) -> str | None:
        """The step keyword of a line; for AND and BUT the one that it repeats."""
        row = self.rows[number]
        if row.keyword not in ("AND", "BUT"):
            return row.keyword
        above, _ = self.siblings(number, row.level)
        for other in reversed(above):
            if other.keyword not in (None, "AND", "BUT"):
                return other.keyword
        return None

    def index(self, line: int, character: int) -> tuple[int, int]:
        """The line and the index in it of a position of the protocol."""
        line = min(max(line, 0), len(self.rows) - 1)
        return line, self.text.offset(line, character) - self.text.starts[line]

    def position(self, line: int, index: int) -> dict[str, int]:
        return {"line": line, "character": units(self.rows[line].text[:index])}

    def range(self, line: int, start: int, end: int) -> dict[str, dict[str, int]]:
        return {"start": self.position(line, start), "end": self.position(line, end)}


_SCENARIO = re.compile(r"^  SCENARIO( OUTLINE)?:(.*)$")


@dataclass(frozen=True)
class Scenario:
    name: str
    line: int
    outline: bool
    runs: tuple[str, ...]


def scenarios(flow: Flow) -> list[Scenario]:
    found: list[tuple[str, int, bool, list[str]]] = []
    for number, row in enumerate(flow.rows):
        if not row.said:
            continue
        if match := _SCENARIO.match(row.text):
            found.append((match[2].strip(), number, bool(match[1]), []))
        elif found and row.keyword == "RUN":
            found[-1][3].extend(name.strip() for name in re.findall(r"\[([^\]]*)\]", row.rest))
    return [Scenario(name, line, outline, tuple(runs)) for name, line, outline, runs in found]
