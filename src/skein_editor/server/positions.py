"""Positions. The protocol counts lines from 0 and, in a line, UTF-16 units. The core counts
lines and characters from 1, and ends a line as `str.splitlines` does. Both go through the
offset in the text, so they agree on every text."""

from __future__ import annotations

import re
from bisect import bisect_right

_ENDS = re.compile(r"\r\n|\r|\n")


def units(text: str) -> int:
    """The length in UTF-16 units."""
    return len(text) + sum(1 for letter in text if letter > "\uffff")


class Text:
    """A text with the starts of its lines."""

    def __init__(self, text: str) -> None:
        self.text = text
        ends = [match.span() for match in _ENDS.finditer(text)]
        self.starts = [0, *(end for _, end in ends)]
        self.stops = [*(start for start, _ in ends), len(text)]
        self.core = [0]
        self.core_stops = []
        for line, bare in zip(text.splitlines(keepends=True), text.splitlines(), strict=True):
            self.core_stops.append(self.core[-1] + len(bare))
            self.core.append(self.core[-1] + len(line))

    def offset(self, line: int, character: int) -> int:
        """The offset of a position of the protocol. A character behind the end of its line is
        the end of the line, and a line behind the last one is the end of the text."""
        if line < 0 or character < 0:
            raise ValueError("a position cannot be negative")
        if line >= len(self.starts):
            return len(self.text)
        at, stop, left = self.starts[line], self.stops[line], character
        while at < stop:
            left -= units(self.text[at])
            if left < 0:
                break
            at += 1
        return at

    def position(self, offset: int) -> dict[str, int]:
        line = bisect_right(self.starts, offset) - 1
        offset = min(offset, self.stops[line])
        return {"line": line, "character": units(self.text[self.starts[line] : offset])}

    def of_core(self, line: int, column: int) -> dict[str, int]:
        """The position of the protocol for a line and column of the core."""
        if line > len(self.core) - 1:
            return self.position(len(self.text))
        start, end = self.core[max(line, 1) - 1], self.core_stops[max(line, 1) - 1]
        return self.position(min(start + max(column, 1) - 1, end))

    def to_core(self, line: int, character: int) -> tuple[int, int]:
        """The line and column of the core for a position of the protocol."""
        offset = self.offset(line, character)
        found = bisect_right(self.core, offset) - 1
        if offset == len(self.text) and offset and self.text[-1].splitlines() != [""]:
            found -= 1  # the end of a last line that has no line end
        return found + 1, offset - self.core[found] + 1
