"""A small TextMate engine for the pictures and the tests: enough of the rules to colour a flow.

It works as the editors do: one line at a time; at each position the leftmost match wins, and
of two at the same place the end of the open rule, then the rule that is listed first.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache
from typing import Any

Rule = dict[str, Any]
Scopes = tuple[str, ...]


@dataclass(frozen=True)
class Token:
    line: int  # from 1
    text: str
    scopes: Scopes


@cache
def _compiled(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern)


class Tokenizer:
    def __init__(self, grammar: Rule) -> None:
        self.repository: dict[str, Rule] = grammar["repository"]
        self.root: Rule = {"patterns": grammar["patterns"]}

    def characters(self, text: str) -> list[list[Scopes]]:
        """The scopes of every character, line by line."""
        stack = [self.root]
        return [self._line(line, stack) for line in text.split("\n")]

    def tokens(self, text: str) -> list[Token]:
        """The runs of characters with the same scopes."""
        found: list[Token] = []
        lines = text.split("\n")
        for number, (line, scopes) in enumerate(zip(lines, self.characters(text), strict=True), 1):
            start = 0
            for end in range(1, len(line) + 1):
                if end == len(line) or scopes[end] != scopes[start]:
                    found.append(Token(number, line[start:end], scopes[start]))
                    start = end
        return found

    def _line(self, line: str, stack: list[Rule]) -> list[Scopes]:
        scopes: list[Scopes] = [()] * len(line)
        position = 0
        for _ in range(10 * len(line) + 10):
            open_scopes = tuple(name for rule in stack for name in _names(rule))
            rule, match = self._next(line, position, stack[-1])
            stop = match.start() if match else len(line)
            _paint(scopes, position, stop, open_scopes)
            if match is None:
                return scopes
            assert rule is not None
            position = match.end()
            if rule is stack[-1]:
                captures = rule.get("endCaptures", {})
                stack.pop()
            elif "begin" in rule:
                captures = rule.get("beginCaptures", {})
                stack.append(rule)
                open_scopes += _names(rule)
            else:
                captures = rule.get("captures", {})
                open_scopes += _names(rule)
            _paint(scopes, match.start(), match.end(), open_scopes)
            for group, capture in captures.items():
                start, end = match.span(int(group))
                if start >= 0:
                    _paint(scopes, start, end, (*open_scopes, *_names(capture)))
        raise AssertionError(f"the grammar does not get to the end of {line!r}")

    def _next(
        self, line: str, position: int, top: Rule
    ) -> tuple[Rule | None, re.Match[str] | None]:
        best: tuple[Rule | None, re.Match[str] | None] = (None, None)
        candidates = [(top, top["end"])] if "end" in top else []
        candidates += [(r, r.get("match") or r["begin"]) for r in self._rules(top)]
        for rule, pattern in candidates:
            match = _compiled(pattern).search(line, position)
            if match and (best[1] is None or match.start() < best[1].start()):
                best = (rule, match)
        return best

    def _rules(self, rule: Rule) -> list[Rule]:
        return [
            self.repository[r["include"].removeprefix("#")] if "include" in r else r
            for r in rule.get("patterns", [])
        ]


def _names(rule: Rule) -> Scopes:
    """A name may hold several scopes, with a space between them, the outer one first."""
    return tuple(rule.get("name", "").split())


def _paint(scopes: list[Scopes], start: int, end: int, value: Scopes) -> None:
    scopes[start:end] = [value] * (end - start)
