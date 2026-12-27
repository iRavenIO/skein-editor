"""What the grammars know about the language, read from the installed Skein core.

No keyword is listed here by hand, with two exceptions. `FAILURES` and the place of `REQUIRES`
under `FLOW:` the core keeps only inside its functions; `tests/test_language.py` checks them
against the core's parser.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from skein.env.config import ProjectConfig
from skein.language import keywords, lexer, parser, references
from skein.planner import dataflow
from skein.registry import Registry

OTHERWISE = "OTHERWISE"  # its line has a colour and marks of its own


@dataclass(frozen=True)
class Spec:
    """The words and signs of the flow language."""

    structure: tuple[str, ...]  # FLOW:, SCENARIO:, ...
    steps: tuple[str, ...]  # the keywords of the kinds, and AND and BUT
    control: tuple[str, ...]  # RUN, GO, RETURN, FAIL
    sublines: tuple[str, ...]  # AS, ON, RETRY, ...
    completions: dict[str, tuple[str, ...]]  # the words inside a line, by its keyword
    in_description: tuple[str, ...]  # sub-lines under FLOW:, with the description around them
    reserved: tuple[str, ...]  # input, config, each, run, last
    failure: tuple[str, ...]  # what an OTHERWISE line reads as {failure.…}
    operators: tuple[str, ...]  # of a condition, the longer one first
    durations: tuple[str, ...]  # ms, s, ...
    sizes: tuple[str, ...]  # B, KB, ...
    doc_fence: str

    @property
    def keywords(self) -> tuple[str, ...]:
        """Every keyword that can start a line, the longest first: the longest one wins."""
        every = {*self.structure, *self.steps, *self.control, *self.sublines}
        return tuple(sorted(every, key=lambda word: (-len(word), word)))

    def longer(self, keyword: str) -> tuple[str, ...]:
        """What follows `keyword` in the keywords that begin with it, as DEEP in GO DEEP."""
        start = keyword + " "
        return tuple(k.removeprefix(start) for k in self.keywords if k.startswith(start))


def language_spec(table: keywords.KeywordTable | None = None) -> Spec:
    """The language of the installed core. `table` replaces the keyword table of its kinds."""
    if table is None:
        table = Registry(ProjectConfig(), ".").keyword_table()
    steps = tuple(word for word in table if word not in keywords.CONTROL_KEYWORDS)
    return Spec(
        structure=keywords.STRUCTURE_KEYWORDS,
        steps=(*steps, *keywords.CONTINUATIONS),
        control=keywords.CONTROL_KEYWORDS,
        sublines=keywords.SOFT_KEYWORDS,
        completions={
            "RETRY": _capitals(parser._RETRY.pattern),
            "GO": _capitals(keywords._CAP.pattern),
            "RETURN": _capitals(keywords.NAMED_RETURN)[1:],
            "PER": _capitals(keywords.SHAPES["PER"])[1:],
            "AFTER": _capitals(keywords.SHAPES["AFTER"])[1:],
            "ALLOW": ("FAILURES",),
            "REQUIRES": _capitals(keywords.SHAPES["REQUIRES"])[1:],
        },
        in_description=("REQUIRES",),
        reserved=references.RESERVED,
        failure=dataflow.RUN_FACTS["failure"],
        operators=_alternatives(keywords._COMPARE.pattern),
        durations=tuple(keywords._UNITS),
        sizes=tuple(keywords._SIZE_UNITS),
        doc_fence=lexer.DOC_FENCE,
    )


def _capitals(text: str) -> tuple[str, ...]:
    """The runs of words in capitals, each once: `(\\d+) TIMES EVERY (.+)` has TIMES EVERY."""
    return tuple(dict.fromkeys(re.findall(r"[A-Z]{2,}(?: [A-Z]{2,})*", text)))


def _alternatives(pattern: str) -> tuple[str, ...]:
    """The choices of the first group with a `|` in it."""
    found = re.search(r"\(([^()]*\|[^()]*)\)", pattern)
    if found is None:
        raise ValueError(f"no choices in the core's pattern {pattern!r}")
    return tuple(found[1].split("|"))
