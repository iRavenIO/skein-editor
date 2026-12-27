"""Pictures of the window of an editor in the two themes, for the review of the design.

Every colour is read from the built theme by the name VS Code gives it; no value stands here. It
is a drawing of the parts and not VS Code itself. `states` shows states at once that an editor
shows one after the other.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from html import escape
from pathlib import Path
from typing import Any

from skein_editor import themes
from skein_editor.tokenizer import Tokenizer

# What each picture shows, for a person who does not see it.
PICTURES = {
    "window": "The window of an editor with folders, a flow, and the result of its run in the "
    "terminal.",
    "commands": "The same window with the command list open. The word theme is typed, and six "
    "commands that have it are listed.",
    "states": "The window with its states: selected text, found words, a row under the pointer, a "
    "row and a field with the focus, an error, a marked line and suggestions.",
}

# A flow of the core's own tests, and what `skein run` says about it.
FLOW = """\
FLOW: Write to every customer

  GIVEN the orders of {input.file}
    AS [orders]
  WHEN the total of {orders.count} orders is made
    AS [total]
    ON the total is [large]
      GO and end it [Large order]
  RUN a letter for each customer [Write letters]
    AS [letters]
  RETURN {letters.results} AS [letters] AND {total.total} AS [total]

  SCENARIO OUTLINE: Write letters
    THEN the letter to {name} is written
      AS [letter]
    RETURN {letter.letter}

    PER [name] IN {orders.names}
      ALLOW {50%} FAILURES

  SCENARIO: Large order
    FAIL "more than 5 orders"
"""
# What `skein run` writes about it at 80 columns, from the folder that holds this repository. The
# core keeps the letters in one file, and the same letters with their codes for bold, dim and green
# in another. The repository keeps a copy of the second, so that a new run of the core changes
# nothing here until it is taken. The first line of the copy names where it is from.
RUN = Path("Core/tasks/pictures/design/after/run-80.ansi")
KEPT = Path("src/skein_editor/run-80.ansi")
ORIGIN = f"Copy of {RUN.as_posix()}. Take a new one: skein-editor-generate --take-run\n"
CODES = re.compile(r"\x1b\[\d+m")
ANSI = {"2": "terminal.ansiBrightBlack", "32": "terminal.ansiGreen"}

# The same flow with a wrong name, and what `skein check` says: the characters it marks, the
# message, the code and the hint. The language server gives the same for the open flow.
RIGHT, WRONG = "{total.total}", "{totals.total}"
ERROR = (11, 3, 70, "no line produces totals", "D001")
HINT = "Read an output of a line, named by AS or by the step name."
CURSOR = (5, 7)  # the line and the column, where nothing is typed
FOUND = "orders"
SELECTED = (8, "GO and end it [Large order]")
TYPED = (16, "{")  # the line of the cursor, and what stands before it
# What Skein offers there: each name that the line can read, and what it is.
SUGGESTED = (
    ("orders.count", "int, line 3"),
    ("orders.names", "list, line 3"),
    ("total.total", "int, line 5"),
    ("letter.letter", "str, line 14"),
    ("name", "the item of PER"),
    ("input.file", "an input of the flow"),
)

TREE = (
    ("flows", ("approve.skein", "greet.skein", "orders.skein", "parcel.skein", "tea.skein")),
    ("steps", ("first.py", "second.py", "shop.py")),
    ("post.py", None),
    ("skein.toml", None),
)
OPEN, POINTED, FOCUSED = "orders.skein", "greet.skein", "tea.skein"
PROBLEMS = {OPEN: 1}  # the count beside the name of a file
QUERY = "theme"
COMMANDS = (
    "Preferences: Color Theme",
    "Preferences: File Icon Theme",
    "Preferences: Product Icon Theme",
    "Preferences: Browse Color Themes in Marketplace",
    "Preferences: Toggle between Light/Dark Themes",
    "Developer: Generate Color Theme From Current Settings",
)

# Lines of 24 by 24, one stroke for all.
ICONS = {
    "files": "M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9zM14 3v6h6",
    "search": "M18 11a7 7 0 1 1-14 0a7 7 0 1 1 14 0M20.5 20.5L16 16",
    "branch": "M8.5 6a2.5 2.5 0 1 1-5 0a2.5 2.5 0 1 1 5 0"
    "M8.5 18a2.5 2.5 0 1 1-5 0a2.5 2.5 0 1 1 5 0"
    "M20.5 9a2.5 2.5 0 1 1-5 0a2.5 2.5 0 1 1 5 0M6 8.5v7M18 11.5c0 4-7 2-10.5 4.5",
    "parts": "M4 4h6v6H4zM4 14h6v6H4zM14 14h6v6h-6zM14 4h6v6h-6z",
    "open": "M6 9l6 6l6-6",
    "error": "M21 12a9 9 0 1 1-18 0a9 9 0 1 1 18 0M9 9l6 6M15 9l-6 6",
    "name": "M4 7V4h3M17 4h3v3M20 17v3h-3M7 20H4v-3M8 12h8",
    "close": "M6 6l12 12M18 6L6 18",
}

TEXT, SMALL = 13, 12  # the two sizes of letters
LETTER = 0.6 * TEXT  # the width of a letter of code; each word is set to it in every font
LINE = 20  # from one line of code to the next
ROW = 24  # of a list
BAR = 36  # the row of tabs, and the heads beside and below it
FIELD = 28  # a field, and a row of the command list
TITLE, STATUS = 32, 24
EDGE = 32  # the ground around the window
WIDTH = 1120
SIDE, EDITOR = 48, 272  # where the side bar and the editor begin
CODE = EDITOR + 56
TOP = TITLE + BAR + 8  # the first line of code
PANEL = TOP + LINE * len(FLOW.splitlines()) + 8
SANS = "Inter, system-ui, -apple-system, 'Segoe UI', sans-serif"
MONO = "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"


def path(name: str, kind: str) -> str:
    return f"docs/pictures/window/{name}-{kind}.svg"


def run(root: Path) -> str:
    """The output of the run with its codes, as the repository keeps it."""
    return (root / KEPT).read_text(encoding="utf-8").partition("\n")[2]


def take_run(root: Path) -> None:
    """Copy the run from the core, which lies beside the repository."""
    file = root.parent / RUN
    text = file.read_text(encoding="utf-8")
    if CODES.sub("", text) != file.with_suffix(".txt").read_text(encoding="utf-8"):
        raise ValueError(f"{file} and the .txt beside it differ; make the pictures of Core again")
    (root / KEPT).write_text(ORIGIN + text, encoding="utf-8", newline="\n")


def picture(name: str, theme: str, grammar: str, run: str) -> str:
    """The text of a picture, from the text of a theme, of the grammar and of the run."""
    drawing = _Drawing(json.loads(theme), json.loads(grammar))
    states = name == "states"
    rows = 3 * ROW if states else LINE * (len(run.splitlines()) + 1)
    height = PANEL + BAR + rows + 16 + STATUS
    _frame(drawing, height, states)
    if states:
        _states(drawing)
        _problems(drawing)
    else:
        line, column = CURSOR
        drawing.box(EDITOR, _line(line), WIDTH - EDITOR, LINE, "editor.lineHighlightBackground")
        drawing.letters(FLOW, line)
        drawing.cursor(line, column)
        _terminal(drawing, run)
    if name == "commands":
        _commands(drawing)
    return drawing.svg(height, PICTURES[name])


class _Drawing:
    """Shapes and words, each with the name of its colour in the theme. The window begins at 0."""

    def __init__(self, theme: dict[str, Any], grammar: dict[str, Any]) -> None:
        self.theme, self.grammar = theme, grammar
        self.colours: dict[str, str] = theme["colors"]
        self.out: list[str] = []

    def box(
        self,
        x: float,
        y: float,
        width: float,
        height: float,
        part: str,
        line: str = "",
        rx: int = 0,
    ) -> None:
        """A ground. `line` is the part that colours the line of 1 px on its inner edge."""
        self._rect(x, y, width, height, f'fill="{self.colours[part]}"', rx)
        if line:
            self.edge(x, y, width, height, line, rx)

    def edge(self, x: float, y: float, width: float, height: float, part: str, rx: int = 0) -> None:
        look = f'fill="none" stroke="{self.colours[part]}"'
        self._rect(x + 0.5, y + 0.5, width - 1, height - 1, look, rx)

    def _rect(self, x: float, y: float, width: float, height: float, look: str, rx: int) -> None:
        corner = f' rx="{rx}"' if rx else ""
        size = f'width="{_n(width)}" height="{_n(height)}"'
        self.out.append(f'<rect x="{_n(x)}" y="{_n(y)}" {size}{corner} {look}/>')

    def words(
        self,
        x: float,
        middle: float,
        *parts: tuple[str, str],
        size: int = TEXT,
        bold: bool = False,
        anchor: str = "",
        width: float = 0,
    ) -> None:
        """A line of the window: each part is its colour and its words. Two spaces at the start of a
        part stand for a gap of 8."""
        gap = ' dx="8"'
        look = f' font-size="{size}"' if size != TEXT else ""
        look += ' font-weight="600"' if bold else ""
        look += f' text-anchor="{anchor}"' if anchor else ""
        look += f' textLength="{_n(width)}"' if width else ""
        inner = "".join(
            f'<tspan fill="{self.colours[part]}"{gap if text[:2] == "  " else ""}>'
            f"{escape(text.removeprefix('  '), quote=False)}</tspan>"
            for part, text in parts
        )
        y = middle + round(0.36 * size)
        self.out.append(f'<text x="{_n(x)}" y="{_n(y)}"{look}>{inner}</text>')

    def code(self, x: float, middle: float, text: str, colour: str, bold: bool = False) -> None:
        """Letters of one width. Each word has its own place, so no font moves it."""
        weight = ' font-weight="600"' if bold else ""
        for word in re.finditer(r"\S+", text):
            left, width = x + word.start() * LETTER, len(word[0]) * LETTER
            self.out.append(
                f'<text class="code" x="{_n(left)}" y="{_n(middle + 5)}" textLength="{_n(width)}" '
                f'fill="{colour}"{weight} font-family="{MONO}">'
                f"{escape(word[0], quote=False)}</text>"
            )

    def icon(self, name: str, x: float, middle: float, part: str, size: int = 16) -> None:
        self.out.append(
            f'<path transform="translate({_n(x)} {_n(middle - size / 2)}) scale({size / 24:.4g})" '
            f'd="{ICONS[name]}" fill="none" stroke="{self.colours[part]}" stroke-width="2" '
            'stroke-linecap="round" stroke-linejoin="round"/>'
        )

    def wave(self, x: float, y: float, width: float, part: str) -> None:
        steps = "".join(f"l2 {-2 if step % 2 else 2}" for step in range(round(width / 2)))
        self.out.append(
            f'<path d="M{_n(x)} {_n(y)}{steps}" fill="none" stroke="{self.colours[part]}"/>'
        )

    def cursor(self, line: int, column: int) -> None:
        x = CODE + (column - 1) * LETTER
        self.box(x, _line(line) + 1, 2, LINE - 2, "editorCursor.foreground")

    def letters(self, text: str, current: int) -> None:
        """The words of a flow with the numbers of its lines."""
        for number in range(1, len(text.splitlines()) + 1):
            on = "activeForeground" if number == current else "foreground"
            digits = f"{number:2}"
            at = CODE - 16 - len(digits) * LETTER
            colour = self.colours[f"editorLineNumber.{on}"]
            self.code(at, _line(number) + LINE / 2, digits, colour)
        line = column = 0
        for token in Tokenizer(self.grammar).tokens(text):
            line, column = token.line, column if token.line == line else 0
            colour, style = themes.look(self.theme, token.scopes)
            x, middle = CODE + column * LETTER, _line(line) + LINE / 2
            self.code(x, middle, token.text, colour, style == "bold")
            column += len(token.text)

    def svg(self, height: int, words: str) -> str:
        ground, line = self.colours["panel.background"], self.colours["widget.border"]
        full, tall = WIDTH + 2 * EDGE, height + 2 * EDGE
        # `xml:space` keeps the spaces between the parts of a line.
        return "\n".join(
            [
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-EDGE} {-EDGE} {full} {tall}" '
                f'width="{full}" height="{tall}" role="img" aria-label="{escape(words)}" '
                f'font-family="{SANS}" font-size="{TEXT}" xml:space="preserve">',
                f"<title>{escape(words)}</title>",
                f'<clipPath id="window"><rect width="{WIDTH}" height="{height}" rx="10"/>'
                "</clipPath>",
                f'<rect x="{-EDGE}" y="{-EDGE}" width="{full}" height="{tall}" fill="{ground}"/>',
                '<g clip-path="url(#window)">',
                *self.out,
                "</g>",
                f'<rect x="-0.5" y="-0.5" width="{WIDTH + 1}" height="{height + 1}" rx="10.5" '
                f'fill="none" stroke="{line}"/>',
                "</svg>\n",
            ]
        )


def _n(value: float) -> str:
    return f"{round(value, 2):g}"


def _line(number: int) -> int:
    """The upper edge of a line of code."""
    return TOP + (number - 1) * LINE


def _frame(drawing: _Drawing, height: int, states: bool) -> None:
    """The bars and the grounds of the window, and the lines between them."""
    bottom = height - STATUS
    body = bottom - TITLE
    drawing.box(0, 0, WIDTH, TITLE, "titleBar.activeBackground")
    title = ("titleBar.activeForeground", f"{OPEN} · shop")
    drawing.words(WIDTH / 2, TITLE / 2, title, size=SMALL, anchor="middle")

    drawing.box(0, TITLE, SIDE, body, "activityBar.background")
    drawing.box(0, TITLE, SIDE, SIDE, "activityBar.activeBackground")
    for place, icon in enumerate(("files", "search", "branch", "parts")):
        part = "activityBar.foreground" if place == 0 else "activityBar.inactiveForeground"
        drawing.icon(icon, (SIDE - 18) / 2, TITLE + SIDE * place + SIDE / 2, part, 18)

    drawing.box(SIDE, TITLE, EDITOR - SIDE, body, "sideBar.background")
    drawing.box(EDITOR - 1, TITLE, 1, body, "sideBar.border")
    head = ("sideBarTitle.foreground", "Explorer")
    drawing.words(SIDE + 16, TITLE + BAR / 2, head, size=SMALL, bold=True)
    _files(drawing, states)

    drawing.box(EDITOR, TITLE, WIDTH - EDITOR, BAR, "editorGroupHeader.tabsBackground")
    drawing.box(EDITOR, TITLE + BAR - 1, WIDTH - EDITOR, 1, "editorGroupHeader.tabsBorder")
    for place, name in enumerate((OPEN, "shop.py", "skein.toml")):
        # The chosen tab goes over the line, so that it belongs to the editor below.
        on = "tab.active" if place == 0 else "tab.inactive"
        x = EDITOR + 120 * place
        drawing.box(x, TITLE, 120, BAR if place == 0 else BAR - 1, f"{on}Background")
        drawing.words(x + 16, TITLE + BAR / 2, (f"{on}Foreground", name), bold=place == 0)

    drawing.box(EDITOR, TITLE + BAR, WIDTH - EDITOR, PANEL - TITLE - BAR, "editor.background")
    drawing.box(EDITOR, PANEL, WIDTH - EDITOR, bottom - PANEL, "panel.background")
    drawing.box(EDITOR, PANEL, WIDTH - EDITOR, 1, "panel.border")
    for x, width, name in ((EDITOR + 16, 53, "Problems"), (EDITOR + 104, 50, "Terminal")):
        on = "active" if (name == "Problems") == states else "inactive"
        words = (f"panelTitle.{on}Foreground", name)
        middle = PANEL + BAR / 2
        drawing.words(x, middle, words, size=SMALL, bold=on == "active", width=width)
        if on == "active":
            drawing.box(x, middle + 11, width, 1, "panelTitle.activeBorder")

    drawing.box(0, bottom, WIDTH, STATUS, "statusBar.background")
    drawing.box(0, bottom, WIDTH, 1, "statusBar.border")
    line, column = CURSOR
    if states:
        line, mark = TYPED
        column = FLOW.splitlines()[line - 1].index(mark) + len(mark) + 1
    counts = "1 error" if states else "No problems"
    for x, said, anchor in (
        (16, "main", ""),
        (64, counts, ""),
        (WIDTH - 64, f"Ln {line}, Col {column}", "end"),
        (WIDTH - 16, "Skein", "end"),
    ):
        words = ("statusBar.foreground", said)
        drawing.words(x, bottom + STATUS / 2, words, size=SMALL, anchor=anchor)


def _files(drawing: _Drawing, states: bool) -> None:
    """The folders and files. While a person types in the editor, the list has not the focus."""
    y, width = TITLE + BAR, EDITOR - SIDE - 1
    for name, inside in _rows():
        part, x = "sideBar.foreground", SIDE + (48 if inside else 32)
        chosen = "active" if states else "inactive"
        if name == OPEN:
            part = f"list.{chosen}SelectionForeground"
            drawing.box(SIDE, y, width, ROW, f"list.{chosen}SelectionBackground")
        elif states and name == POINTED:
            part = "list.hoverForeground"
            drawing.box(SIDE, y, width, ROW, "list.hoverBackground")
        elif states and name == FOCUSED:
            part = "list.focusForeground"
            drawing.box(SIDE, y, width, ROW, "list.focusBackground", "list.focusOutline")
        if "." not in name:
            drawing.icon("open", SIDE + 14, y + ROW / 2, "icon.foreground", 12)
        drawing.words(x, y + ROW / 2, (part, name), bold=name == OPEN)
        if states and name in PROBLEMS:
            # On a row that is not chosen, VS Code gives the count the colour of the error.
            colour = part if name == OPEN else "list.errorForeground"
            count = (colour, str(PROBLEMS[name]))
            drawing.words(EDITOR - 16, y + ROW / 2, count, anchor="end")
        y += ROW


def _rows() -> Iterator[tuple[str, bool]]:
    for name, files in TREE:
        yield name, False
        yield from ((file, True) for file in files or ())


def _terminal(drawing: _Drawing, run: str) -> None:
    x, middle = EDITOR + 16, PANEL + BAR + LINE / 2
    plain = drawing.colours["terminal.foreground"]
    drawing.code(x, middle, "$ skein run flows/orders.skein --input file=data/orders.txt", plain)
    for row, line in enumerate(run.splitlines(), 1):
        colour, bold, column = plain, False, 0
        for code, text in re.findall(r"\x1b\[(\d+)m|([^\x1b]+)", line):
            if code == "0":
                colour, bold = plain, False
            elif code == "1":
                bold = True
            elif code:
                colour = drawing.colours[ANSI[code]]
            else:
                drawing.code(x + column * LETTER, middle + row * LINE, text, colour, bold)
                column += len(text)


def _commands(drawing: _Drawing) -> None:
    """The command list, from under the title bar to the edge between two lines of code."""
    width, y = 560, TITLE + 4
    x = (WIDTH - width) / 2
    height = 8 + FIELD + 8 + FIELD * len(COMMANDS) + 8
    drawing.box(x, y, width, height, "quickInput.background", "widget.border", 8)
    drawing.box(x + 8, y + 8, width - 16, FIELD, "input.background", "focusBorder", 4)
    drawing.words(x + 16, y + 8 + FIELD / 2, ("input.foreground", f"> {QUERY}"))
    y += 8 + FIELD + 8
    for place, name in enumerate(COMMANDS):
        part, match = "quickInput.foreground", "list.highlightForeground"
        if place == 0:
            part, match = (
                "quickInputList.focusForeground",
                "quickInputList.focusHighlightForeground",
            )
            drawing.box(x + 8, y, width - 16, FIELD, "quickInputList.focusBackground", rx=4)
        start = name.lower().index(QUERY)
        end = start + len(QUERY)
        parts = ((part, name[:start]), (match, name[start:end]), (part, name[end:]))
        drawing.words(x + 16, y + FIELD / 2, *parts, bold=place == 0)
        y += FIELD


def _states(drawing: _Drawing) -> None:
    """The editor with a selection, found words, a marked line, suggestions and the search."""
    text = FLOW.replace(RIGHT, WRONG)
    lines = text.splitlines()
    number, typed = TYPED

    def behind(line: int, start: int, end: int, part: str, edge: str = "") -> None:
        x, y = CODE + start * LETTER, _line(line)
        drawing.box(x, y, (end - start) * LETTER, LINE, part, edge)

    right = WIDTH - EDITOR
    drawing.box(EDITOR, _line(number), right, LINE, "editor.lineHighlightBackground")
    line, words = SELECTED
    start = lines[line - 1].index(words)
    behind(line, start, start + len(words), "editor.selectionBackground")
    found = [
        (at, match.start())
        for at, row in enumerate(lines, 1)
        for match in re.finditer(FOUND, row, re.IGNORECASE)
    ]
    for place, (at, start) in enumerate(found):
        # The first one is where the search stands.
        part = "editor.findMatchHighlightBackground" if place else "editor.findMatchBackground"
        edge = "editor.findMatchHighlightBorder" if place else "editor.findMatchBorder"
        behind(at, start, start + len(FOUND), part, edge)
    drawing.letters(text, number)
    line, start, end, *_ = ERROR
    left, width = CODE + (start - 1) * LETTER, (end - start) * LETTER
    drawing.wave(left, _line(line) + LINE - 3, width, "editorError.foreground")

    column = lines[number - 1].index(typed) + len(typed)
    drawing.cursor(number, column + 1)
    x, y = CODE + column * LETTER, _line(number + 1)
    size = (320, LINE * len(SUGGESTED))
    drawing.box(x, y, *size, "editorSuggestWidget.background", "editorSuggestWidget.border")
    for place, (word, detail) in enumerate(SUGGESTED):
        part, icon = "editorSuggestWidget.foreground", "symbolIcon.textForeground"
        if place == 0:
            part = "editorSuggestWidget.selectedForeground"
            icon = "editorSuggestWidget.selectedIconForeground"
            drawing.box(x, y, size[0], LINE, "editorSuggestWidget.selectedBackground")
        middle = y + LINE / 2
        drawing.icon("name", x + 8, middle, icon, 14)
        drawing.code(x + 30, middle, word, drawing.colours[part])
        # The editor says what a name is beside the chosen one only.
        if place == 0:
            drawing.words(x + size[0] - 8, middle, (part, detail), size=SMALL, anchor="end")
        y += LINE

    x, y, width = WIDTH - 16 - 352, TOP, 352
    drawing.box(
        x, y, width, 8 + FIELD + 8 + FIELD + 8, "editorWidget.background", "widget.border", 8
    )
    drawing.box(x + 8, y + 8, 232, FIELD, "input.background", "focusBorder", 4)
    middle = y + 8 + FIELD / 2
    drawing.words(x + 16, middle, ("input.foreground", FOUND))
    drawing.words(x + 256, middle, ("editorWidget.foreground", f"1 of {len(found)}"), size=SMALL)
    drawing.icon("close", x + width - 8 - 16, middle, "icon.foreground")
    drawing.box(x + 8, y + 8 + FIELD + 8, 232, FIELD, "input.background", "input.border", 4)
    drawing.words(x + 16, middle + FIELD + 8, ("input.placeholderForeground", "Replace"))


def _problems(drawing: _Drawing) -> None:
    """The tab Problems: the open flow, and under it what is wrong there with its hint."""
    middle = PANEL + BAR + ROW / 2
    line, column, _, message, code = ERROR
    x = EDITOR + 16
    drawing.icon("open", x, middle, "icon.foreground", 12)
    where = (("foreground", OPEN), ("descriptionForeground", "  flows"))
    drawing.words(x + 16, middle, *where)
    middle += ROW
    drawing.icon("error", x + 16, middle, "editorError.foreground")
    place = ("descriptionForeground", f"  skein({code})  Ln {line}, Col {column}")
    drawing.words(x + 40, middle, ("foreground", message), place)
    drawing.words(x + 40, middle + ROW, ("foreground", HINT))
