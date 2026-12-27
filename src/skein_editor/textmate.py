"""The TextMate grammar.

A rule for a line begins at the keyword and ends at the end of the line, so a mark is
coloured only in a line where the core reads it. Every rule that opens a bracket first looks
for the closing one on the same line, so an open bracket never spills over the next lines.
"""

from __future__ import annotations

import json
import re
from typing import Any

from skein_editor.language import OTHERWISE as OTHERWISE_WORD
from skein_editor.language import Spec

Rule = dict[str, Any]

LINE = "keyword.control.skein"
SUBLINE = "keyword.other.subline.skein"
# Most themes give `keyword.control` another colour than `keyword.other`, so the line stands out
# among the sub-lines without a rule of its own.
OTHERWISE = "keyword.control.otherwise.skein"
SECTION = "entity.name.section.skein"
LABEL = "entity.name.function.label.skein"
# Two scopes for one part, the outer one first. Many themes, those of VS Code among them, have no
# colour for `entity.name.section` and `entity.name.label`, which other tools may already use.
# So each keeps its place and gets a neighbour that every theme knows. A theme takes the inner
# one that it knows: its own colour for a section stays, and a name looks like a function.
SECTION_SCOPES = f"keyword.control.structure.skein {SECTION}"
LABEL_SCOPES = f"entity.name.label.skein {LABEL}"
# Around the name that a flow or a scenario has in its title. It has no colour of its own in the
# usual themes; it lets a theme set the title apart from the same name in brackets.
TITLE = "meta.title.skein"
TITLE_SCOPES = f"{TITLE} {LABEL_SCOPES}"
REFERENCE = "variable.other.reference.skein"
NAMESPACE = "variable.language.namespace.skein"
OPTIONAL = "punctuation.definition.optional.skein"
DOC = "string.unquoted.docstring.skein"
TABLE = "markup.table.skein"
TAG = "entity.name.tag.skein"
COMMENT = "comment.line.number-sign.skein"
NUMBER = "constant.numeric.skein"
UNIT = "keyword.other.unit.skein"
CONSTANT = "constant.language.skein"
OPERATOR = "keyword.operator.skein"
QUOTED = "string.quoted.double.skein"
BARE = "string.unquoted.value.skein"
INPUT = "variable.parameter.input.skein"
BINDING = "entity.name.type.binding.skein"
ESCAPE = "constant.character.escape.skein"
BRACE_OPEN = "punctuation.definition.reference.begin.skein"
BRACE_CLOSE = "punctuation.definition.reference.end.skein"
LABEL_OPEN = "punctuation.definition.label.begin.skein"
LABEL_CLOSE = "punctuation.definition.label.end.skein"
VALUE_OPEN = "punctuation.definition.value.begin.skein"
VALUE_CLOSE = "punctuation.definition.value.end.skein"
FENCE_OPEN = "punctuation.definition.string.begin.skein"
FENCE_CLOSE = "punctuation.definition.string.end.skein"
CELL = "punctuation.separator.table.skein"
HASH = "punctuation.definition.comment.skein"


def grammar(spec: Spec) -> str:
    """The text of `skein.tmLanguage.json`."""
    repository = _repository(spec)
    order = [name for name in repository if name not in _INNER]
    result = {
        "name": "Skein",
        "scopeName": "source.skein",
        "fileTypes": ["skein"],
        "patterns": _use(*order),
        "repository": repository,
    }
    return json.dumps(result, indent=2, ensure_ascii=False) + "\n"


# Rules that other rules include; the rest are the kinds of lines, in the order they are tried.
_INNER = ("doc-reference", "label", "condition", "ignored-quotes", "call", "call-with-cap")


def _repository(spec: Spec) -> dict[str, Rule]:
    fence = re.escape(spec.doc_fence)
    number = r"\d*[1-9]\d*"
    duration = rf"(\d+(?:\.\d+)?)\s*({_any(spec.durations)})"
    end = r"\s*$"
    words = spec.completions
    at_most, times = words["GO"]
    named, joined = words["RETURN"]
    fixed = {
        "RETRY": (rf"(\d+) ({_any(words['RETRY'])}) {duration}", (NUMBER, SUBLINE, NUMBER, UNIT)),
        "TIMEOUT": (duration, (NUMBER, UNIT)),
        "IN BATCHES OF": (f"({number})", (NUMBER,)),
        "IN CHUNKS OF": (rf"({number}) ?({_any(spec.sizes)})", (NUMBER, UNIT)),
        "IN PARALLEL": (rf"(\{{)({number})(\}})", (VALUE_OPEN, NUMBER, VALUE_CLOSE)),
        "SAMPLE": (f"({number})", (NUMBER,)),
        "ALLOW": (
            rf"(\{{)(\d+(?:\.\d+)?%|\d+)(\}}) ({_any(words['ALLOW'])})",
            (VALUE_OPEN, NUMBER, VALUE_CLOSE, SUBLINE),
        ),
    }
    cap = _match(rf"\b({at_most}) (\d+) ({times}?)(?!\w)", LINE, NUMBER, LINE)
    marks: dict[str, list[Rule]] = {
        "RUN": _use("ignored-quotes", "call"),
        "GO": [*_use("ignored-quotes", "call-with-cap"), cap],
        "RETURN": [
            *_use("ignored-quotes", "reference", "label"),
            _match(rf"(?<=\}}) +({named})(?= +\[)", LINE),
            _match(rf"(?<=\]) +({joined})(?= +\{{)", LINE),
        ],
        "FAIL": [{"name": QUOTED, "match": '"[^"]*"'}],
        "AS": _use("ignored-quotes", "label"),
        "ON": _use("ignored-quotes", "condition"),
        "WITH": [*_use("ignored-quotes"), _name(BINDING, r"[\w-]+")],
        "ONCE": _use("ignored-quotes", "reference"),
        "REQUIRES": [
            *_use("ignored-quotes"),
            _name(TAG, r"[A-Za-z0-9_][A-Za-z0-9_:.\-/]*"),
            _match(
                rf"(?<=\])\s*({_any(words['REQUIRES'])})(?=(?: [^\[]*)?\[[^\]]+\])",
                SUBLINE,
            ),
        ],
        # The core reads these also between quotes.
        "NEEDS": [
            {
                "name": INPUT,
                **_match(
                    rf"(\{{)(?!(?:{_any(spec.reserved)})\}})[A-Za-z0-9_]+(\}})",
                    BRACE_OPEN,
                    BRACE_CLOSE,
                ),
            }
        ],
        "SERVE": _use("ignored-quotes", "label"),
        "PER": [
            *_use("ignored-quotes", "reference", "label"),
            _match(rf"(?<= )({_any(words['PER'])})(?= .*\{{)", SUBLINE),
        ],
        "AFTER": [
            *_use("label"),
            _match(rf"(?<=\]) ({_any(words['AFTER'])})(?= \[)", SUBLINE),
        ],
        # The sentence of a step, which may also read the facts of the failure.
        OTHERWISE_WORD: [
            {
                "name": REFERENCE,
                **_match(
                    rf"(\{{)(failure)\.(?:{_any(spec.failure)})(\}})",
                    BRACE_OPEN,
                    NAMESPACE,
                    BRACE_CLOSE,
                ),
            },
            *_use("reference"),
        ],
    }

    rules: dict[str, Rule] = {
        "comment": {"name": COMMENT, **_match(r"^\s*(#).*$", HASH)},
        "doc-string": {
            "name": DOC,
            "begin": rf"^\s*({fence}).*$",
            "beginCaptures": _captures(FENCE_OPEN),
            "end": rf"^\s*({fence}){end}",
            "endCaptures": _captures(FENCE_CLOSE),
            "patterns": [
                {"name": ESCAPE, "match": r"\{\{[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)*\??\}\}"},
                *_use("doc-reference"),
            ],
        },
        # The first row is the header, where the core reads no references. The rows after it
        # start at the start of a line, so only they match the inner rule with `^`.
        "table": {
            "name": TABLE,
            "begin": r"^\s*(\|)",
            "beginCaptures": _captures(CELL),
            "end": r"^(?!\s*(?:\||#|$))",
            "patterns": [
                *_use("comment"),
                {
                    "begin": r"^\s*(\|)",
                    "beginCaptures": _captures(CELL),
                    "end": "$",
                    "patterns": [*_cells(), *_use("reference")],
                },
                *_cells(),
            ],
        },
        # Under FLOW: stands its description, which is plain text up to the first keyword that
        # may not stand beside it.
        "flow": {
            "begin": rf"{_start(spec, 'FLOW:')}\s*(.*?){end}",
            "beginCaptures": _captures(SECTION_SCOPES, TITLE_SCOPES),
            "end": rf"^(?=\s*(?:{_line_start(spec)}))",
            "patterns": _use("comment", *(_subline(word) for word in spec.in_description)),
        },
        "scenario": _match(
            rf"^\s*({_any(_scenarios(spec))})\s*(.*?){end}",
            SECTION_SCOPES,
            TITLE_SCOPES,
        ),
        "structure": _plain(spec, [k for k in spec.structure if k != "FLOW:"], SECTION_SCOPES),
        "step": {**_plain(spec, spec.steps, LINE), "patterns": _use("reference")},
    }
    for keyword in spec.control:
        name = "line-" + keyword.lower()
        rules[name] = {**_plain(spec, [keyword], LINE), "patterns": marks.get(keyword, [])}
    for keyword in spec.sublines:
        name = _subline(keyword)
        if keyword in fixed:
            pattern, scopes = fixed[keyword]
            rules[name] = _match(rf"^\s*({keyword}) +{pattern}{end}", SUBLINE, *scopes)
        elif keyword in marks:
            scope = OTHERWISE if keyword == OTHERWISE_WORD else SUBLINE
            rules[name] = {**_plain(spec, [keyword], scope), "patterns": marks[keyword]}
    # A sub-line that takes nothing, or whose value the core does not read.
    rules["subline"] = _plain(spec, spec.sublines, SUBLINE)
    # Also the lines that continue the sentence of a step.
    rules["reference"] = _reference(spec, "[A-Za-z0-9_]+")
    rules["doc-reference"] = _reference(spec, "[A-Za-z_][A-Za-z0-9_]*")
    rules["label"] = _bracket([])
    rules["condition"] = _bracket(_condition(spec))
    # The core skips a quoted text when it looks for marks.
    rules["ignored-quotes"] = {"match": '"[^"]*"'}
    # From the name of a scenario on, a reference or a quoted text is a value for its NEEDS.
    values = [{"name": QUOTED, "match": '"[^"]*"'}, *_use("reference", "label")]
    for name, patterns in (("call", values), ("call-with-cap", [*values, cap])):
        rules[name] = {"begin": r"(?=\[[^\]]+\])", "end": "$", "patterns": patterns}
    return rules


def _reference(spec: Spec, first: str) -> Rule:
    reserved = _any(spec.reserved)
    return {
        "name": REFERENCE,
        **_match(
            rf"(\{{)(?!(?:{reserved})\??\}})(?:({reserved})(?=\.)|{first})"
            r"(?:\.[A-Za-z0-9_]+)*(\?)?(\})",
            BRACE_OPEN,
            NAMESPACE,
            OPTIONAL,
            BRACE_CLOSE,
        ),
    }


def _bracket(patterns: list[Rule]) -> Rule:
    return {
        "name": LABEL_SCOPES,
        "begin": r"(\[)(?=[^\]]+\])",
        "beginCaptures": _captures(LABEL_OPEN),
        "end": r"(\])",
        "endCaptures": _captures(LABEL_CLOSE),
        "patterns": patterns,
    }


def _name(scope: str, pattern: str) -> Rule:
    """A name in brackets that is coloured only when the core takes it."""
    return {"name": scope, **_match(rf"(\[)\s*{pattern}\s*(\])", LABEL_OPEN, LABEL_CLOSE)}


def _condition(spec: Spec) -> list[Rule]:
    operators = "|".join(re.escape(sign) for sign in spec.operators)
    start, stop = r"(?<=\[)\s*", r"(?=\s*\])"
    return [
        _match(rf"{start}(failed){stop}", CONSTANT),
        _match(rf"{start}(\d+){stop}", NUMBER),
        _match(rf"{start}(!)(?=\w+\s*\])", OPERATOR),
        _match(
            rf"{start}\w+ ({operators}) "
            rf'\s*(?:(true|false)|(-?\d+(?:\.\d+)?)|("[^\]]*")|([^\]]*[^\]\s])){stop}',
            OPERATOR,
            CONSTANT,
            NUMBER,
            QUOTED,
            BARE,
        ),
    ]


def _cells() -> list[Rule]:
    return [{"name": ESCAPE, "match": r"\\\|"}, {"name": CELL, "match": r"\|"}]


def _scenarios(spec: Spec) -> list[str]:
    return [word for word in spec.structure if word.startswith("SCENARIO")]


def _subline(keyword: str) -> str:
    return "subline-" + keyword.lower().replace(" ", "-")


def _plain(spec: Spec, words: tuple[str, ...] | list[str], scope: str) -> Rule:
    """A line whose keyword is coloured and whose text is not."""
    choices = "|".join(_word(spec, word) for word in sorted(words, key=len, reverse=True))
    return {"begin": rf"^\s*({choices})", "beginCaptures": _captures(scope), "end": "$"}


def _start(spec: Spec, word: str) -> str:
    return rf"^\s*({_word(spec, word)})"


def _word(spec: Spec, word: str) -> str:
    """The keyword where the core reads it: a space, a colon or the end of the line follows,
    and it is not the start of a longer keyword."""
    if word.endswith(":"):
        return re.escape(word).replace(r"\ ", " ")
    longer = "".join(rf"(?! {rest}(?: |\s*$))" for rest in spec.longer(word))
    return rf"{word}{longer}(?= |\s*$)"


def _line_start(spec: Spec) -> str:
    """What ends the description of a flow."""
    words = [_word(spec, k) for k in spec.keywords if k not in spec.in_description]
    return "|".join([*words, re.escape(spec.doc_fence), r"\|"])


def _any(words: tuple[str, ...] | list[str]) -> str:
    return "|".join(words)


def _match(pattern: str, *scopes: str) -> Rule:
    return {"match": pattern, "captures": _captures(*scopes)}


def _captures(*scopes: str) -> Rule:
    return {str(number): {"name": scope} for number, scope in enumerate(scopes, 1)}


def _use(*names: str) -> list[Rule]:
    return [{"include": "#" + name} for name in names]
