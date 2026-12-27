"""The two pictures of a flow for the page of the extension, one for each theme.

They are made from the grammar and the themes, so they show what an editor shows. A picture has
no font and no style sheet of its own, and it loads nothing.
"""

from __future__ import annotations

import json
from html import escape
from itertools import groupby

from skein_editor import themes
from skein_editor.tokenizer import Tokenizer

# It runs with nothing but Skein installed.
FLOW = """\
# Say who is there, or stop.
FLOW: Greet a guest

  WHEN pick {input.guest}
    AS [guest]
    TIMEOUT 5 s
    ON nobody is there [guest = none]
      GO and stop [No guest]
  RETURN {guest.value}

  SCENARIO: No guest
    FAIL because "nobody is there"
"""

# What a person hears who does not see the picture.
WORDS = (
    "The flow Greet a guest in colour, with numbered lines. The keywords and the names of the flow "
    "and its scenario are bold, the names in brackets are violet, the values are the colour of "
    "sand and the comment is pale."
)

SIZE = 14  # of the letters
LINE = 22  # from one line to the next
SPACE = 24  # around the card, and between its edge and the code
GAP = 16  # between the numbers and the code
RADIUS = 16
LETTER = 0.61 * SIZE  # the width of a letter in the widest of the usual fonts
CAPITAL = 10  # the height of a capital letter, so that the space above the code is that below it
FONT = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'DejaVu Sans Mono', monospace"


def path(kind: str) -> str:
    return f"vscode/images/flow-{kind}.svg"


def picture(theme: str, grammar: str) -> str:
    """The text of the picture, from the text of a theme and of the grammar."""
    colours = json.loads(theme)
    lines = FLOW.splitlines()
    rows: dict[int, list[tuple[tuple[str, str], str]]] = {}
    for token in Tokenizer(json.loads(grammar)).tokens(FLOW):
        row = rows.setdefault(token.line, [])
        text = token.text if row else token.text.lstrip()
        if text:
            row.append((themes.look(colours, token.scopes), text))
    numbers = round(2 * SPACE + len(str(len(lines))) * LETTER)  # where they end
    code = numbers + GAP
    width = round(code + max(map(len, lines)) * LETTER) + 2 * SPACE
    height = CAPITAL + (len(lines) - 1) * LINE + 4 * SPACE
    ground, card, pale = (
        colours["colors"][part]
        for part in ("panel.background", "editor.background", "editorLineNumber.foreground")
    )
    # `xml:space` keeps the space after a keyword, which some drawers drop at the start of a part.
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" aria-label="{escape(WORDS)}" '
        f'font-family="{FONT}" font-size="{SIZE}" xml:space="preserve">',
        f"  <title>{escape(WORDS)}</title>",
        f'  <rect width="{width}" height="{height}" rx="{RADIUS}" fill="{ground}"/>',
        f'  <rect x="{SPACE}" y="{SPACE}" width="{width - 2 * SPACE}" '
        f'height="{height - 2 * SPACE}" rx="{RADIUS}" fill="{card}"/>',
    ]
    for number, line in enumerate(lines, 1):
        y = 2 * SPACE + CAPITAL + (number - 1) * LINE
        out.append(f'  <text x="{numbers}" y="{y}" text-anchor="end" fill="{pale}">{number}</text>')
        if parts := rows.get(number):
            x = round(code + (len(line) - len(line.lstrip())) * LETTER, 1)
            out.append(f'  <text x="{x}" y="{y}">{_spans(parts)}</text>')
    return "\n".join([*out, "</svg>"]) + "\n"


def _spans(parts: list[tuple[tuple[str, str], str]]) -> str:
    """The parts of a line, those with the same look as one."""
    out = []
    for (colour, style), run in groupby(parts, key=lambda part: part[0]):
        text = escape("".join(text for _, text in run), quote=False)
        bold = ' font-weight="600"' if style == "bold" else ""
        out.append(f'<tspan fill="{colour}"{bold}>{text}</tspan>')
    return "".join(out)
