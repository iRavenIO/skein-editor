"""Completion (D101): keywords at the start of a line, the sentences of the steps behind a
step keyword, names inside `{`, and scenarios behind `RUN` and `GO`."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from skein_editor.server.context import OTHERWISE, Flow, Row, Scenario, scenarios, spec

KEYWORD, VALUE, SNIPPET, REFERENCE, FUNCTION = 14, 12, 15, 18, 3
PARAM = re.compile(r"\{([A-Za-z_]\w*)(?::[a-z]+)?\}")
_FIELD = re.compile(r"\$\{\d+:((?:\\.|[^\\}])*)\}")
Item = dict[str, Any]

# What a keyword puts in: a text that the core can read, with a field where something is meant.
SHAPES = {
    "FLOW:": "FLOW: ${1:name}",
    "SCENARIO:": "SCENARIO: ${1:name}",
    "SCENARIO OUTLINE:": "SCENARIO OUTLINE: ${1:name}\n  PER [${2:item}] IN {${3:input.items}}",
    "RUN": "RUN [${1:scenario}]",
    "GO": "GO to [${1:scenario}]",
    "RETURN": "RETURN {${1:input.name}}",
    "FAIL": 'FAIL "${1:reason}"',
    "AS": "AS [${1:name}]",
    "ON": "ON [${1:failed}]\n  GO to [${2:scenario}]",
    "RETRY": "RETRY ${1:3} TIMES EVERY ${2:10 s}",
    "TIMEOUT": "TIMEOUT ${1:30 s}",
    "WITH": "WITH [${1:binding}]",
    "PER": "PER [${1:item}] IN {${2:input.items}}",
    "ONCE": "ONCE for {${1:input.id}}",
    "REQUIRES": "REQUIRES [${1:tag}]",
    "NEEDS": "NEEDS {${1:item}}",
    "SERVE": "SERVE [${1:name}]",
    "OTHERWISE": "OTHERWISE ${1:the line is skipped}",
    "AFTER": "AFTER [${1:scenario}]",
    "IN BATCHES OF": "IN BATCHES OF ${1:10}",
    "IN CHUNKS OF": "IN CHUNKS OF ${1:64 MB}",
    "SAMPLE": "SAMPLE ${1:10}",
    "ALLOW": "ALLOW {${1:3}} FAILURES",
}
SENTENCES = ("START", "GIVEN", "WHEN", "THEN", "WAIT", "WATCH", OTHERWISE)
TASK = ("GIVEN", "WHEN", "THEN")
ENDS = ("PER", "IN PARALLEL", "AFTER")
HEAD = ("NEEDS", "ONCE", "REQUIRES")
PER_LINES = (
    "IN BATCHES OF",
    "IN CHUNKS OF",
    "IN PARALLEL",
    "SAMPLE",
    "STOP ON FAILURE",
    "ALLOW",
)


@dataclass(frozen=True)
class Braces:
    """A position inside `{`: the names need `skein scope`. `text` is the flow with the
    reference there closed, so that the core reads it; `line` and `column` are of the core."""

    flow: Flow
    number: int
    start: int
    end: int
    close: str
    text: str
    line: int
    column: int


def _plain(snippet: str) -> str:
    return re.sub(r"\\([\\$}])", r"\1", _FIELD.sub(r"\1", snippet))


def _escaped(text: str) -> str:
    return re.sub(r"([\\$}])", r"\\\1", text)


def item(
    flow: Flow,
    number: int,
    start: int,
    end: int,
    label: str,
    new: str,
    kind: int,
    snippets: bool,
    detail: str = "",
    order: int = 0,
) -> Item:
    found: Item = {
        "label": label,
        "kind": kind,
        "filterText": label,
        "sortText": f"{order:03}",
        "textEdit": {"range": flow.range(number, start, end), "newText": new},
    }
    if snippets:
        found["insertTextFormat"] = 2
    else:
        found["textEdit"]["newText"] = _plain(new)
    if detail:
        found["detail"] = detail
    return found


def at(
    text: str,
    position: Mapping[str, int],
    steps: Sequence[Mapping[str, Any]],
    snippets: bool,
) -> list[Item] | Braces:
    """The completions at a position of the protocol, or what is needed to find them."""
    flow = Flow(text)
    number, index = flow.index(position["line"], position["character"])
    row = flow.rows[number]
    before = row.text[:index]
    comment = before.lstrip().startswith("#") and not row.quoted
    if comment:
        return []
    inside = braces(flow, number, index)
    if inside is not None:
        return inside
    if row.quoted or "\t" in before:
        return []
    word = row.keyword
    spaced = word is not None and len(before) - len(before.lstrip(" ")) + len(word) < row.start
    if word in (*SENTENCES, "AND", "BUT") and spaced and index >= row.start:
        return _sentences(flow, number, index, steps, snippets)
    if word in ("RUN", "GO") and index > row.text.index(word) + len(word):
        return _targets(flow, number, index, snippets)
    return _keywords(flow, number, index, snippets)


def braces(flow: Flow, number: int, index: int) -> Braces | None:
    row = flow.rows[number]
    before, after = row.text[:index], row.text[index:]
    opened = re.search(r"(?<![{\\])\{([\w.]*\??)$", before)
    if opened is None or row.keyword in ("NEEDS", "IN PARALLEL", "ALLOW"):
        return None
    start = opened.start(1)
    rest = re.match(r"[\w.]*\??", after)
    end = index + (rest.end() if rest else 0)
    close = "" if row.text[end:].startswith("}") else "}"
    behind = row.text[end:] if close else row.text[end + 1 :]
    line = f"{row.text[:start]}run.id}}{behind}"
    whole, offset = flow.text.text, flow.text.starts[number]
    text = whole[:offset] + line + whole[flow.text.stops[number] :]
    position = flow.position(number, start - 1)
    core = flow.text.to_core(number, position["character"])
    return Braces(flow, number, start, end, close, text, *core)


def names(where: Braces, scope: Mapping[str, Any], snippets: bool = True) -> list[Item]:
    """Only what `skein scope` says for this line."""
    found: list[tuple[str, str]] = []
    for name in scope.get("names", []):
        mark = "" if name["always"] else "?"
        for output, type_ in name["outputs"].items():
            found.append((f"{name['name']}.{output}{mark}", f"{type_}, line {name['line']}"))
    for variable in scope.get("loop_variables", []):
        found.append((variable["name"], "the item of PER"))
        for field in variable.get("fields") or []:
            found.append((f"{variable['name']}.{field}", "a field of the item"))
    found += [(name, "an input of the scenario") for name in scope.get("needs", [])]
    found += [(f"input.{name}", "an input of the flow") for name in scope.get("inputs", [])]
    found += [(f"config.{c['name']}", c["type"]) for c in scope.get("config", [])]
    once: dict[str, str] = {}
    for label, detail in found:
        once.setdefault(label, detail)
    return [
        item(
            where.flow,
            where.number,
            where.start,
            where.end,
            label,
            _escaped(label) + _escaped(where.close),
            REFERENCE,
            snippets,
            detail,
            order,
        )
        for order, (label, detail) in enumerate(once.items())
    ]


def fits(line_word: str, step: Mapping[str, Any]) -> bool:
    """Whether a step is offered behind this keyword. Under OTHERWISE stand also the steps of
    GIVEN, WHEN and THEN."""
    of = str(step["keyword"]).upper()
    return of == line_word or (line_word == OTHERWISE and of in TASK)


def _snippet(pattern: str) -> str:
    """The sentence of a step with a field for each parameter."""
    parts = PARAM.split(pattern)
    return "".join(
        f"${{{(at + 1) // 2}:{part}}}" if at % 2 else _escaped(part)
        for at, part in enumerate(parts)
    )


def _sentences(
    flow: Flow,
    number: int,
    index: int,
    steps: Sequence[Mapping[str, Any]],
    snippets: bool,
) -> list[Item]:
    row = flow.rows[number]
    word = flow.step_word(number)
    if word not in SENTENCES or index < row.start:
        return []
    end = max(index, len(row.text.rstrip()))
    patterns: dict[str, Mapping[str, Any]] = {}
    for step in steps:
        if fits(word, step):
            patterns.setdefault(PARAM.sub(r"{\1}", step["pattern"]), step)
    return [
        item(
            flow,
            number,
            row.start,
            end,
            label,
            _snippet(step["pattern"]),
            FUNCTION,
            snippets,
            str(step.get("description", "")),
            order,
        )
        for order, (label, step) in enumerate(sorted(patterns.items()))
    ]


def _reaching(found: list[Scenario], goal: str) -> set[str]:
    """The scenarios that come to `goal` through RUN, itself among them."""
    reached = {goal}
    while True:
        more = {s.name for s in found if set(s.runs) & reached} - reached
        if not more:
            return reached
        reached |= more


def _targets(flow: Flow, number: int, index: int, snippets: bool) -> list[Item]:
    """The scenarios that the core accepts behind RUN or GO."""
    row = flow.rows[number]
    before, after = row.text[:index], row.text[index:]
    found = scenarios(flow)
    own = next((s.name for s in reversed(found) if s.line <= number), None)
    if row.keyword == "RUN":
        out = _reaching(found, own) if own else set()
    else:
        capped = "AT MOST" in row.text
        out = {s.name for s in found if s.outline} | (set() if capped else {own or ""})
    targets = list(dict.fromkeys(s.name for s in found if s.name and s.name not in out))
    opened = re.search(r"\[([^\]]*)$", before)
    if opened is not None:
        start = opened.start(1)
        closed = re.match(r"[^\[\]{}]*\]", after)
        end = index + (closed.end() - 1 if closed else 0)
        close = "" if closed else "]"
        lead = ""
    elif "[" in row.text or after.strip():
        return []
    else:
        start = end = index
        close = "]"
        said = before[before.index(row.keyword or "") + len(row.keyword or "") :].lstrip()
        to = row.keyword == "GO" and (said == "to" or said.startswith("to "))
        name = said[2:].lstrip() if to else said
        begun = [t for t in targets if name and t.lower().startswith(name.lower())]
        if begun:  # the start of a name is typed: the name takes its place
            targets, start = begun, index - len(name)
            lead = "to [" if row.keyword == "GO" and not to else "["
        else:  # the words of the line, if any, stay
            lead = "" if before.endswith(" ") else " "
            lead += "to [" if row.keyword == "GO" and not said else "["
    return [
        item(
            flow,
            number,
            start,
            end,
            name,
            lead + _escaped(name) + close,
            VALUE,
            snippets,
            order=order,
        )
        | {"filterText": name if opened or start < index else lead + name}
        for order, name in enumerate(targets)
    ]


def _keywords(flow: Flow, number: int, index: int, snippets: bool) -> list[Item]:
    row = flow.rows[number]
    before = row.text[:index]
    margin = len(before) - len(before.lstrip(" "))
    typed = before[margin:]
    if margin % 2 or row.text[index:].strip() or not re.fullmatch(r"[A-Za-z ]*", typed):
        return []
    words = [w for w in _allowed(flow, number, margin // 2) if w.startswith(typed.upper())]
    end = len(row.text)
    result = []
    for order, word in enumerate(words):
        new = SHAPES.get(word, word if word.endswith(":") else word + " ")
        if word in ("BACKGROUND:", "STOP ON FAILURE"):
            new = word
        if word == "IN PARALLEL":
            under = flow.parent(number, margin // 2)
            per = under is not None and flow.rows[under].keyword == "PER"
            new = "IN PARALLEL {${1:4}}" if per else word
        result.append(item(flow, number, margin, end, word, new, KEYWORD, snippets, order=order))
    return result


def _allowed(flow: Flow, number: int, level: int) -> list[str]:
    """The keywords that may stand on a line at this level, as the parser of the core and the
    checks of its kinds say."""
    if level == 0:
        return [] if any(r.said and r.level == 0 for r in flow.rows[:number]) else ["FLOW:"]
    at = flow.parent(number, level)
    if at is None or flow.rows[at].level != level - 1:
        return []
    above, below = flow.siblings(number, level)
    said = [r.keyword for r in above]
    later = [r.keyword for r in below]
    parent = flow.rows[at].keyword
    if parent == "FLOW:":
        return _of_flow(said, later)
    if parent == "BACKGROUND:":
        handler = "ON" not in said + later
        step = ["AND", "BUT"] if "WATCH" in said else []
        return ["WATCH", *(["ON"] if handler else []), "SERVE", *step]
    if parent in ("SCENARIO:", "SCENARIO OUTLINE:"):
        return _of_scenario(flow, at, said, later, outline=parent == "SCENARIO OUTLINE:")
    if parent == "PER":
        return [w for w in PER_LINES if w not in said + later]
    if parent == "ON":
        return [] if above or below else ["GO"]
    return _of_line(flow, at, said, later)


def _continuations(said: Iterable[str | None]) -> list[str]:
    """AND and BUT stand below a step line, with no control line between."""
    for word in reversed(list(said)):
        if word in spec().control:
            return []
        if word in spec().steps and word not in ("AND", "BUT"):
            return ["AND", "BUT"]
    return []


def _of_flow(said: list[str | None], later: list[str | None]) -> list[str]:
    scenario = ("SCENARIO:", "SCENARIO OUTLINE:")
    body = (*spec().steps, *spec().control)
    found: list[str] = []
    started = any(w in body or w in scenario or w == "BACKGROUND:" for w in said)
    if not started and "REQUIRES" not in said + later:
        found.append("REQUIRES")
    if not started and "BACKGROUND:" not in later:
        found.append("BACKGROUND:")
    if not any(w in body for w in later):
        found += scenario
    if any(w in scenario for w in said):
        return [w for w in found if w in scenario]
    if "BACKGROUND:" in later:
        return found
    if not any(w in body for w in said):
        found.append("START")
    found += ["GIVEN", "WHEN", "THEN", "WAIT", "RUN", "GO", "FAIL"]
    if not any(w in body for w in later):
        found.append("RETURN")
    return found + _continuations(said)


def _of_scenario(
    flow: Flow, at: int, said: list[str | None], later: list[str | None], outline: bool
) -> list[str]:
    found: list[str] = []
    ended = any(w in ENDS for w in said)
    heading = all(w in HEAD for w in said)
    if heading:
        found += [w for w in HEAD if w not in said + later]
    last = all(w in ENDS for w in later)
    if not ended:
        # The first line of the flow: no scenario and no root line stands above.
        body = (*spec().steps, *spec().control, "SCENARIO:", "SCENARIO OUTLINE:")
        first = not any(r.said and r.level == 1 and r.keyword in body for r in flow.rows[:at])
        if first and not said:
            found.append("START")
        found += ["GIVEN", "WHEN", "THEN", "WAIT", "RUN", "GO", "FAIL"]
        if all(w in (*ENDS, "OTHERWISE") for w in later):
            found.append("RETURN")
        found += _continuations(said)
        if last and any(w not in HEAD for w in said) and "OTHERWISE" not in said:
            found.append("OTHERWISE")
    if last:
        found += [w for w in ("AFTER", "IN PARALLEL") if w not in said + later]
    if outline and not later and "PER" not in said:
        found.append("PER")
    return found


def _of_line(flow: Flow, at: int, said: list[str | None], later: list[str | None]) -> list[str]:
    """The sub-lines under a step line, a RUN line or an OTHERWISE line."""
    row: Row = flow.rows[at]
    word = flow.step_word(at)
    if word == OTHERWISE:
        held = ["WITH", "RETRY", "TIMEOUT"]
    elif word == "RUN":
        held = ["AS", "ON", "OTHERWISE"]
    elif word in spec().steps and row.keyword is not None:
        held = ["AS", "ON", "WITH", "REQUIRES"]
        if word in (*TASK, "WAIT"):
            held += ["RETRY", "TIMEOUT", "OTHERWISE"]
        if word in TASK:
            held.append("ONCE")
    else:
        return []
    if "OTHERWISE" in said:
        return ["ON"]
    if "ON" in said or any(w != "ON" for w in later):
        held = [w for w in held if w != "OTHERWISE"]
    return [w for w in held if w in ("ON", "WITH") or w not in said + later]
