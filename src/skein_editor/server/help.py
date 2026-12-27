"""Help on a keyword, a sentence and a name in braces, and go to (D101)."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from contextlib import suppress
from pathlib import Path
from typing import Any

from skein.sdk.patterns import compile_pattern

from skein_editor.server import completion
from skein_editor.server.context import OTHERWISE, Flow, Row, scenarios

# One sentence for each keyword of the language.
KEYWORDS = {
    "FLOW:": "FLOW: names the flow that this file holds.",
    "BACKGROUND:": "BACKGROUND: holds what is true for every scenario, such as watched events.",
    "SCENARIO:": "SCENARIO: names a list of lines that RUN and GO can start.",
    "SCENARIO OUTLINE:": "SCENARIO OUTLINE: is a scenario that runs once for each item of PER.",
    "START": "START is the first line of a flow and says when it starts.",
    "GIVEN": "GIVEN reads or sets up what the flow works with.",
    "WHEN": "WHEN works something out, such as a decision or a text.",
    "THEN": "THEN does something that has an effect.",
    "WAIT": "WAIT stops the run until something happens or a time is over.",
    "WATCH": "WATCH, under BACKGROUND, looks at what happens in the run.",
    "AND": "AND repeats the step keyword of the line above.",
    "BUT": "BUT repeats the step keyword of the line above.",
    "RUN": "RUN runs a scenario and comes back with what it returns.",
    "GO": "GO jumps to a scenario and does not come back.",
    "RETURN": "RETURN ends the scenario and gives a value back.",
    "FAIL": "FAIL ends the run as failed, with a reason.",
    "AS": "AS gives the line a name, so that later lines can read its outputs.",
    "ON": "ON says where the flow goes when its condition is true.",
    "RETRY": "RETRY runs a line again when it fails.",
    "TIMEOUT": "TIMEOUT ends a line that takes longer than the time.",
    "WITH": "WITH chooses which binding of a driver the line uses.",
    "PER": "PER says over which list a SCENARIO OUTLINE runs, one item at a time.",
    "IN BATCHES OF": "IN BATCHES OF gives the outline that many items at a time.",
    "IN CHUNKS OF": "IN CHUNKS OF gives the outline parts of a file of about that size.",
    "IN PARALLEL": "IN PARALLEL runs items or scenarios at the same time.",
    "AFTER": "AFTER runs a scenario when the named scenarios are done.",
    "SAMPLE": "SAMPLE runs only that many items of the list.",
    "STOP ON FAILURE": "STOP ON FAILURE starts no new item once one has failed.",
    "ALLOW": "ALLOW lets that many items fail before the outline fails.",
    "ONCE": "ONCE does the effect of a line one time for a key, also across runs.",
    "NEEDS": "NEEDS names the values that a scenario takes from the line that calls it.",
    "REQUIRES": "REQUIRES limits the line to executors that offer these tags.",
    "SERVE": "SERVE names a service that runs beside the flow.",
    "OTHERWISE": "OTHERWISE says what is done when the line fails.",
}
KINDS = {
    "START": ("start",),
    "WAIT": ("wait",),
    "WATCH": ("watch",),
    OTHERWISE: ("otherwise", "task"),
}
_PUNCTUATION = re.compile(r"([!-/:-@\[-`{-~])")
_NAME = re.compile(r"\{([\w.]+)\??\}")
Steps = Sequence[Mapping[str, Any]]


def escaped(value: object) -> str:
    """A text of a step as Markdown that shows it as it is, on one line: no link, image, tag
    or block can come out of it."""
    return _PUNCTUATION.sub(r"\\\1", " ".join(str(value).split()))


def _markdown(text: str) -> dict[str, Any]:
    return {"contents": {"kind": "markdown", "value": text}}


def _place(text: str, position: Mapping[str, int]) -> tuple[Flow, int, int, Row] | None:
    """The line at a position; None in a comment."""
    flow = Flow(text)
    number, index = flow.index(position["line"], position["character"])
    row = flow.rows[number]
    if row.text.lstrip().startswith("#") and not row.quoted:
        return None
    return flow, number, index, row


def name_at(text: str, position: Mapping[str, int]) -> tuple[str, completion.Braces] | None:
    """The name in braces at a position, and what `skein scope` needs for it."""
    if (place := _place(text, position)) is None:
        return None
    flow, number, index, row = place
    for found in _NAME.finditer(row.text):
        if found.start() <= index <= found.end():
            where = completion.braces(flow, number, found.start(1))
            return (found[1], where) if where is not None else None
    return None


def name_help(name: str, scope: Mapping[str, Any]) -> dict[str, Any] | None:
    """Where a name comes from, and its type."""
    head, _, output = name.partition(".")
    for found in scope.get("names", []):
        if found["name"] == head and output in found["outputs"]:
            sometimes = "" if found["always"] else ", not on every path"
            return _markdown(
                f"Output {escaped(output)} \\({escaped(found['outputs'][output])}\\) of the "
                f"line {found['line']}{sometimes}."
            )
    for variable in scope.get("loop_variables", []):
        if variable["name"] == head:
            return _markdown("The item of PER, or a field of it.")
    if name in scope.get("needs", []):
        return _markdown("An input of the scenario, from its NEEDS line.")
    if head == "input" and output in scope.get("inputs", []):
        return _markdown("An input of the flow.")
    for key in scope.get("config", []):
        if head == "config" and key["name"] == output:
            return _markdown(f"A value of the config \\({escaped(key['type'])}\\).")
    return None


def _sentence(flow: Flow, number: int, index: int) -> tuple[str, str] | None:
    """The step keyword and the whole sentence at a position, over its lines."""
    row = flow.rows[number]
    if row.keyword is None:
        above = flow.parent(number, row.level)
        if above is None or not row.said:
            return None
        number = above
    elif index < row.start:
        return None
    word = flow.step_word(number)
    if word not in completion.SENTENCES:
        return None
    first = flow.rows[number]
    parts = [first.rest]
    for more in flow.rows[number + 1 :]:
        if not more.said:
            continue
        if more.level != first.level + 1 or more.keyword is not None:
            break
        parts.append(more.text.strip())
    return word, " ".join(parts)


def step_at(flow: Flow, number: int, index: int, steps: Steps) -> Mapping[str, Any] | None:
    """The step of the sentence at a position: one of its keyword first, then the one with
    the most words of its own."""
    if (found := _sentence(flow, number, index)) is None:
        return None
    word, sentence = found
    fitting: list[tuple[bool, int, int, Mapping[str, Any]]] = []
    for order, step in enumerate(steps):
        if step.get("kind") not in KINDS.get(word, ("task",)):
            continue
        with suppress(ValueError):
            if compile_pattern(step["pattern"]).match(sentence) is not None:
                fixed = len(completion.PARAM.sub(" ", step["pattern"]).split())
                fitting.append((completion.fits(word, step), fixed, -order, step))
    return max(fitting, key=lambda entry: entry[:3])[3] if fitting else None


def step_help(step: Mapping[str, Any]) -> str:
    said = [f"**{escaped(step['pattern'])}**"]
    if step.get("description"):
        said.append(escaped(step["description"]))
    params = []
    for param in step.get("params", []):
        line = f"- {escaped(param['name'])} \\({escaped(param['type'])}\\)"
        if param.get("description"):
            line += f": {escaped(param['description'])}"
        if param.get("rules"):
            line += f" \\[{escaped(param['rules'])}\\]"
        params.append(line)
    rules = step.get("output_rules", {})
    outputs = [
        f"- {escaped(name)} \\({escaped(type_)}\\)"
        + (f" \\[{escaped(rules[name])}\\]" if rules.get(name) else "")
        for name, type_ in step.get("outputs", {}).items()
    ]
    drivers = [
        f"- {escaped(name)}: {escaped(', '.join(methods))}"
        + (", optional" if name in step.get("optional_drivers", []) else "")
        for name, methods in step.get("drivers", {}).items()
    ]
    for title, lines in (("Parameters", params), ("Outputs", outputs), ("Drivers", drivers)):
        if lines:
            said.append(f"{title}\n\n" + "\n".join(lines))
    return "\n\n".join(said)


def hover(text: str, position: Mapping[str, int], steps: Steps) -> dict[str, Any] | None:
    """The help on a keyword or a sentence. Names in braces need `name_at`."""
    if (place := _place(text, position)) is None:
        return None
    flow, number, index, row = place
    if row.quoted:
        return None
    word = row.keyword
    margin = len(row.text) - len(row.text.lstrip(" "))
    if word is not None and margin <= index <= margin + len(word):
        return _markdown(KEYWORDS[word]) if word in KEYWORDS else None
    step = step_at(flow, number, index, steps)
    return _markdown(step_help(step)) if step is not None else None


def _at_line(uri: str, line: int) -> dict[str, Any]:
    point = {"line": line, "character": 0}
    return {"uri": uri, "range": {"start": point, "end": point}}


def definition(
    text: str, position: Mapping[str, int], steps: Steps, uri: str, root: Path
) -> dict[str, Any] | None:
    """The step of a sentence in Python, or the scenario that RUN and GO name."""
    if (place := _place(text, position)) is None:
        return None
    flow, number, index, row = place
    if row.quoted:
        return None
    if row.keyword in ("RUN", "GO"):
        names = re.findall(r"\[([^\]]*)\]", row.rest)
        for scenario in scenarios(flow):
            if names and scenario.name == names[0].strip():
                return _at_line(uri, scenario.line)
        return None
    step = step_at(flow, number, index, steps)
    if step is None or not step.get("file"):
        return None
    source = root / step["file"]  # the core names a file of the project from its folder
    if not source.is_file():
        return None
    return _at_line(source.absolute().as_uri(), max(int(step.get("line") or 1) - 1, 0))
