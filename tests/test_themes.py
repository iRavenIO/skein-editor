"""The two themes: every word can be read, and every colour is one of the design."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest

from skein_editor import generate, themes
from skein_editor import textmate as tm
from skein_editor.tokenizer import Tokenizer
from tests.conftest import FIXTURES, ROOT

KINDS = ("light", "dark")
TOKENS = ROOT.parent / themes.TOKENS
COLOUR = re.compile(r"#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3,4})\b", re.IGNORECASE)
in_the_workspace = pytest.mark.skipif(
    not TOKENS.is_file(), reason="the design is in the workspace, and this repository stands alone"
)


def committed(kind: str) -> dict[str, Any]:
    value: dict[str, Any] = json.loads((ROOT / themes.path(kind)).read_text(encoding="utf-8"))
    return value


def luminance(colour: str) -> float:
    parts = [int(colour[start : start + 2], 16) / 255 for start in (1, 3, 5)]
    red, green, blue = (
        part / 12.92 if part <= 0.04045 else ((part + 0.055) / 1.055) ** 2.4 for part in parts
    )
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one: str, other: str) -> float:
    """As WCAG 2 computes it, from 1 to 21."""
    dark, light = sorted((luminance(one), luminance(other)))
    return (light + 0.05) / (dark + 0.05)


def test_the_contrast_is_the_one_of_wcag() -> None:
    assert contrast("#000000", "#ffffff") == pytest.approx(21)
    assert contrast("#777777", "#ffffff") == pytest.approx(4.48, abs=0.01)


def mixed(front: str, back: str) -> str:
    """The colour that is seen: `front`, which may let some of `back` through, on `back`."""
    alpha = int(front[7:9] or "ff", 16) / 255
    pairs = [(int(front[at : at + 2], 16), int(back[at : at + 2], 16)) for at in (1, 3, 5)]
    return "#" + "".join(
        f"{round(over * alpha + under * (1 - alpha)):02x}" for over, under in pairs
    )


def seen(colours: dict[str, str], *parts: str) -> str:
    """The ground that a person sees where parts of the window lie on each other, the lowest
    first. One that lets its ground through is mixed with it."""
    ground = colours[parts[0]]
    for part in parts[1:]:
        ground = mixed(colours[part], ground)
    return ground


def test_a_colour_is_mixed_with_its_ground() -> None:
    assert mixed("#ffffff", "#000000") == "#ffffff"
    assert mixed("#ffffff80", "#000000") == "#808080"
    assert mixed("#ff000033", "#ffffff") == "#ffcccc"


# What a word of a flow may stand on: the editor, and what the editor puts behind a word.
BEHIND_WORDS = [
    ("editor.background",),
    ("editor.background", "editor.lineHighlightBackground"),
    ("editor.background", "editor.selectionBackground"),
    ("editor.background", "editor.inactiveSelectionBackground"),
    ("editor.background", "editor.selectionHighlightBackground"),
    ("editor.background", "editor.lineHighlightBackground", "editor.wordHighlightBackground"),
    ("editor.background", "editor.findMatchHighlightBackground"),
    ("editor.background", "editor.lineHighlightBackground", "editor.findMatchHighlightBackground"),
    # Found and selected at once, in either order.
    ("editor.background", "editor.selectionBackground", "editor.findMatchHighlightBackground"),
    ("editor.background", "editor.findMatchHighlightBackground", "editor.selectionBackground"),
    ("editor.background", "searchEditor.findMatchBackground"),
    ("editor.background", "editor.lineHighlightBackground", "editor.findMatchBackground"),
    ("editor.background", "editor.selectionBackground", "editor.wordHighlightBackground"),
    ("editor.background", "editor.selectionBackground", "editor.rangeHighlightBackground"),
    ("editor.background", "editor.selectionBackground", "editor.findRangeHighlightBackground"),
    ("editor.background", "editor.lineHighlightBackground", "editor.rangeHighlightBackground"),
    ("editor.background", "editorBracketMatch.background"),
    ("editor.background", "editor.stackFrameHighlightBackground"),
    ("editor.background", "editor.focusedStackFrameHighlightBackground"),
    ("editor.background", "diffEditor.insertedLineBackground"),
    ("editor.background", "diffEditor.removedLineBackground"),
    (
        "editor.background",
        "diffEditor.insertedLineBackground",
        "diffEditor.insertedTextBackground",
    ),
    ("editor.background", "diffEditor.removedLineBackground", "diffEditor.removedTextBackground"),
    ("textCodeBlock.background",),
    ("peekViewEditor.background",),
    ("peekViewEditor.background", "peekViewEditor.matchHighlightBackground"),
]


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("behind", BEHIND_WORDS, ids=lambda parts: "+".join(parts))
def test_every_kind_of_word_can_be_read(kind: str, behind: tuple[str, ...]) -> None:
    theme = committed(kind)
    back = seen(theme["colors"], *behind)
    words = {rule["name"]: rule["settings"]["foreground"] for rule in theme["tokenColors"]}
    # A state is no word of a flow. It is tested on the plain editor.
    words = {
        name: colour
        for name, colour in words.items()
        if len(behind) == 1 or name not in ("Added", "Changed", "Mistakes and what was taken away")
    }
    # Text, comment, and the three voices: keyword, name, value.
    assert len(set(words.values())) >= 5
    low = {name: contrast(colour, back) for name, colour in words.items()}
    assert {name: found for name, found in low.items() if found < 4.5} == {}


# The words of the window, each with the ground it stands on, the lowest first.
PAIRS: list[tuple[str, ...]] = [
    ("activityBarBadge.foreground", "activityBarBadge.background"),
    ("activityErrorBadge.foreground", "activityErrorBadge.background"),
    ("activityWarningBadge.foreground", "activityWarningBadge.background"),
    ("badge.foreground", "badge.background"),
    ("banner.foreground", "banner.background"),
    ("breadcrumb.foreground", "breadcrumb.background"),
    ("button.foreground", "button.background"),
    ("button.foreground", "button.hoverBackground"),
    ("button.secondaryForeground", "editor.background", "button.secondaryBackground"),
    ("button.secondaryForeground", "sideBar.background", "button.secondaryHoverBackground"),
    ("commandCenter.foreground", "commandCenter.background"),
    (
        "debugView.exceptionLabelForeground",
        "sideBar.background",
        "debugView.exceptionLabelBackground",
    ),
    ("debugView.stateLabelForeground", "sideBar.background", "debugView.stateLabelBackground"),
    ("descriptionForeground", "editor.background"),
    ("descriptionForeground", "panel.background"),
    ("descriptionForeground", "quickInput.background"),
    ("descriptionForeground", "sideBar.background"),
    ("dropdown.foreground", "dropdown.background"),
    ("dropdown.foreground", "dropdown.listBackground"),
    ("editorGhostText.foreground", "editor.background", "editor.lineHighlightBackground"),
    ("editorHoverWidget.foreground", "editorHoverWidget.background"),
    ("editorHoverWidget.foreground", "editorHoverWidget.statusBarBackground"),
    ("editorHoverWidget.highlightForeground", "editorHoverWidget.background"),
    ("editorInlayHint.foreground", "editor.background", "editorInlayHint.background"),
    ("editorLineNumber.activeForeground", "editor.background", "editor.lineHighlightBackground"),
    ("editorSuggestWidget.foreground", "editorSuggestWidget.background"),
    *(
        (words, "editorSuggestWidget.background", "editorSuggestWidget.selectedBackground")
        for words in (
            "descriptionForeground",
            "editorSuggestWidget.focusHighlightForeground",
            "editorSuggestWidget.selectedForeground",
        )
    ),
    ("editorSuggestWidget.highlightForeground", "editorSuggestWidget.background"),
    ("editorSuggestWidgetStatus.foreground", "editorSuggestWidget.background"),
    ("editorWidget.foreground", "editorWidget.background"),
    ("errorForeground", "editor.background"),
    ("errorForeground", "panel.background"),
    ("errorForeground", "sideBar.background"),
    ("extensionBadge.remoteForeground", "extensionBadge.remoteBackground"),
    (
        "extensionButton.prominentForeground",
        "sideBar.background",
        "extensionButton.prominentBackground",
    ),
    *(
        (f"gitDecoration.{state}ResourceForeground", "sideBar.background", *over)
        for state in (
            "added",
            "conflicting",
            "deleted",
            "ignored",
            "modified",
            "renamed",
            "stageDeleted",
            "stageModified",
            "submodule",
            "untracked",
        )
        for over in ((), ("list.hoverBackground",), ("list.inactiveSelectionBackground",))
    ),
    ("input.foreground", "input.background"),
    ("input.placeholderForeground", "input.background"),
    ("inputOption.activeForeground", "inputOption.activeBackground"),
    ("inputValidation.errorForeground", "inputValidation.errorBackground"),
    ("inputValidation.infoForeground", "inputValidation.infoBackground"),
    ("inputValidation.warningForeground", "inputValidation.warningBackground"),
    ("keybindingLabel.foreground", "quickInput.background", "keybindingLabel.background"),
    ("list.activeSelectionForeground", "list.activeSelectionBackground"),
    ("list.focusHighlightForeground", "list.activeSelectionBackground"),
    ("list.highlightForeground", "sideBar.background", "list.filterMatchBackground"),
    ("list.highlightForeground", "sideBar.background"),
    (
        "list.highlightForeground",
        "list.inactiveSelectionBackground",
        "list.filterMatchBackground",
    ),
    *(
        (words, *behind, "peekViewResult.matchHighlightBackground")
        for words, *behind in (
            ("peekViewResult.lineForeground", "peekViewResult.background"),
            ("peekViewResult.selectionForeground", "peekViewResult.selectionBackground"),
        )
    ),
    ("list.focusForeground", "panel.background", "list.focusBackground"),
    ("list.focusForeground", "sideBar.background", "list.focusBackground"),
    *(
        (words, "panel.background", *over)
        for words in ("descriptionForeground", "errorForeground", "foreground")
        for over in ((), ("list.hoverBackground",), ("list.activeSelectionBackground",))
    ),
    ("descriptionForeground", "editorSuggestWidget.background", "list.hoverBackground"),
    (
        "editorSuggestWidget.highlightForeground",
        "editorSuggestWidget.background",
        "list.hoverBackground",
    ),
    (
        "editorSuggestWidget.selectedIconForeground",
        "editorSuggestWidget.background",
        "editorSuggestWidget.selectedBackground",
    ),
    ("list.hoverForeground", "panel.background", "list.hoverBackground"),
    ("list.hoverForeground", "quickInput.background", "list.hoverBackground"),
    ("list.hoverForeground", "sideBar.background", "list.hoverBackground"),
    ("list.inactiveSelectionForeground", "list.inactiveSelectionBackground"),
    ("menu.foreground", "menu.background"),
    ("menu.selectionForeground", "menu.background", "menu.selectionBackground"),
    ("menubar.selectionForeground", "menubar.selectionBackground"),
    ("notificationLink.foreground", "notifications.background"),
    ("notifications.foreground", "notifications.background"),
    ("panelTitle.activeForeground", "panel.background"),
    ("panelTitle.inactiveForeground", "panel.background"),
    ("peekViewResult.fileForeground", "peekViewResult.background"),
    ("peekViewResult.lineForeground", "peekViewResult.background"),
    ("peekViewResult.selectionForeground", "peekViewResult.selectionBackground"),
    ("peekViewTitleDescription.foreground", "peekViewTitle.background"),
    ("peekViewTitleLabel.foreground", "peekViewTitle.background"),
    ("pickerGroup.foreground", "quickInput.background"),
    ("quickInput.foreground", "quickInput.background"),
    ("quickInput.foreground", "quickInputTitle.background"),
    *(
        (words, "quickInput.background", "quickInputList.focusBackground", *over)
        for words, *over in (
            ("descriptionForeground",),
            ("keybindingLabel.foreground", "keybindingLabel.background"),
            ("quickInputList.focusForeground",),
            ("quickInputList.focusHighlightForeground",),
        )
    ),
    ("radio.activeForeground", "radio.activeBackground"),
    ("sideBar.foreground", "sideBar.background"),
    ("sideBarSectionHeader.foreground", "sideBarSectionHeader.background"),
    ("sideBarTitle.foreground", "sideBarTitle.background"),
    ("statusBar.debuggingForeground", "statusBar.debuggingBackground"),
    ("statusBar.foreground", "statusBar.background"),
    ("statusBar.noFolderForeground", "statusBar.noFolderBackground"),
    ("statusBarItem.errorForeground", "statusBarItem.errorBackground"),
    ("statusBarItem.hoverForeground", "statusBar.background", "statusBarItem.hoverBackground"),
    ("statusBarItem.offlineForeground", "statusBarItem.offlineBackground"),
    ("statusBarItem.remoteForeground", "statusBarItem.remoteBackground"),
    ("statusBarItem.warningForeground", "statusBarItem.warningBackground"),
    ("tab.activeForeground", "tab.activeBackground"),
    ("tab.hoverForeground", "tab.inactiveBackground", "tab.hoverBackground"),
    ("tab.inactiveForeground", "tab.inactiveBackground"),
    ("tab.unfocusedActiveForeground", "tab.unfocusedActiveBackground"),
    ("tab.unfocusedInactiveForeground", "tab.unfocusedInactiveBackground"),
    ("terminal.foreground", "terminal.background"),
    ("input.foreground", "input.background", "selection.background"),
    ("terminal.selectionForeground", "terminal.background", "terminal.selectionBackground"),
    ("terminal.selectionForeground", "terminal.inactiveSelectionBackground"),
    *(
        (f"terminal.ansi{bright}{name}", "terminal.background", *over)
        for over in ((), ("terminal.findMatchHighlightBackground",))
        for bright in ("", "Bright")
        for name in ("Black", "Red", "Green", "Yellow", "Blue", "Magenta", "Cyan", "White")
    ),
    ("textLink.foreground", "editor.background"),
    ("textLink.foreground", "sideBar.background"),
    ("textLink.foreground", "welcomePage.tileBackground"),
    ("textPreformat.foreground", "textPreformat.background"),
    ("titleBar.activeForeground", "titleBar.activeBackground"),
    ("titleBar.inactiveForeground", "titleBar.inactiveBackground"),
]

# Shapes that carry a meaning. The number of a line is one of them: it is a mark in the margin, and
# the one that matters, that of the current line, is a word above.
SHAPES: list[tuple[str, ...]] = [
    ("activityBar.foreground", "activityBar.activeBackground"),
    ("activityBar.foreground", "activityBar.background"),
    ("activityBar.inactiveForeground", "activityBar.background"),
    ("checkbox.border", "checkbox.background"),
    ("checkbox.foreground", "checkbox.background"),
    ("debugIcon.breakpointForeground", "editorGutter.background"),
    ("editor.findMatchBorder", "editor.background"),
    ("editor.findMatchBorder", "editor.background", "editor.lineHighlightBackground"),
    ("editor.findMatchBorder", "editor.findMatchBackground"),
    ("editor.findMatchHighlightBorder", "editor.background"),
    ("editor.findMatchHighlightBorder", "editor.background", "editor.findMatchHighlightBackground"),
    ("terminal.findMatchBorder", "terminal.background"),
    ("terminal.findMatchBorder", "terminal.findMatchBackground"),
    ("editorCursor.foreground", "editor.background", "editor.lineHighlightBackground"),
    ("editorCursor.foreground", "editor.background"),
    ("editorCursor.foreground", "editor.background", "editor.selectionBackground"),
    ("editorError.foreground", "editor.background"),
    ("editorGutter.addedBackground", "editorGutter.background"),
    ("editorGutter.deletedBackground", "editorGutter.background"),
    ("editorGutter.modifiedBackground", "editorGutter.background"),
    ("editorInfo.foreground", "editor.background"),
    ("editorLineNumber.foreground", "editor.background"),
    ("editorWarning.foreground", "editor.background"),
    *(
        (f"editor{state}.foreground", *behind)
        for state in ("Error", "Warning", "Info")
        for behind in (
            ("editor.background", "editor.lineHighlightBackground"),
            ("editor.background", "editor.selectionBackground"),
            ("panel.background",),
            ("panel.background", "list.activeSelectionBackground"),
        )
    ),
    # A field at rest has a soft line, as the design says (K41, fault 16 of the second review). The
    # line that tells which field takes the keys is the one of the focus.
    ("focusBorder", "editor.background"),
    ("focusBorder", "editorWidget.background"),
    ("focusBorder", "input.background"),
    ("focusBorder", "list.activeSelectionBackground"),
    ("focusBorder", "panel.background"),
    ("focusBorder", "quickInput.background"),
    ("focusBorder", "sideBar.background"),
    ("list.focusOutline", "sideBar.background", "list.focusBackground"),
    ("list.focusAndSelectionOutline", "list.activeSelectionBackground"),
    ("icon.foreground", "editor.background"),
    ("icon.foreground", "quickInput.background"),
    ("icon.foreground", "sideBar.background"),
    ("notificationsErrorIcon.foreground", "notifications.background"),
    ("notificationsInfoIcon.foreground", "notifications.background"),
    ("notificationsWarningIcon.foreground", "notifications.background"),
    ("panelTitle.activeBorder", "panel.background"),
    ("progressBar.background", "editor.background"),
    ("progressBar.background", "sideBar.background"),
    ("terminalCursor.foreground", "terminal.background"),
]


@pytest.mark.parametrize("kind", KINDS)
def test_the_window_can_be_read(kind: str) -> None:
    colours = committed(kind)["colors"]
    low = {}
    for pairs, least in ((PAIRS, 4.5), (SHAPES, 3.0)):
        for front, *behind in pairs:
            if (found := contrast(colours[front], seen(colours, *behind))) < least:
                low[front, *behind] = round(found, 2)
    assert low == {}


# A chosen thing, and what it lies on. The least is that of `chosen`
# on `side` in light, which the design review saw well.
CHOSEN = [
    ("editor.background", "editor.selectionBackground"),
    ("editorActionList.background", "editorActionList.focusBackground"),
    ("editorSuggestWidget.background", "editorSuggestWidget.selectedBackground"),
    ("input.background", "selection.background"),
    ("menu.background", "menu.selectionBackground"),
    ("panel.background", "list.activeSelectionBackground"),
    ("quickInput.background", "quickInputList.focusBackground"),
    ("sideBar.background", "list.activeSelectionBackground"),
    ("sideBar.background", "list.inactiveSelectionBackground"),
    ("terminal.background", "terminal.selectionBackground"),
]


@pytest.mark.parametrize("kind", KINDS)
def test_a_chosen_thing_can_be_seen(kind: str) -> None:
    colours = committed(kind)["colors"]
    steps = {
        parts: round(contrast(seen(colours, *parts), colours[parts[0]]), 2) for parts in CHOSEN
    }
    assert {parts: step for parts, step in steps.items() if step < 1.15} == {}


@pytest.mark.parametrize("kind", KINDS)
def test_a_found_word_can_be_seen_and_is_quieter_than_a_selection(kind: str) -> None:
    colours = committed(kind)["colors"]
    editor, line = "editor.background", "editor.lineHighlightBackground"
    for *behind, part in (
        (editor, "editor.findMatchHighlightBackground"),
        (editor, line, "editor.findMatchHighlightBackground"),
        (editor, "searchEditor.findMatchBackground"),
        ("peekViewEditor.background", "peekViewEditor.matchHighlightBackground"),
        ("peekViewResult.background", "peekViewResult.matchHighlightBackground"),
        ("terminal.background", "terminal.findMatchHighlightBackground"),
    ):
        back = seen(colours, *behind)
        found = contrast(mixed(colours[part], back), back)
        assert found > 1.1, part
        assert found < contrast(mixed(colours["editor.selectionBackground"], back), back), part


# The step from the editor to the ground of a found word. The design asks for 1.3 in dark. With
# `data-3` no strength reaches it: from 22 percent on a comment on the current line falls under 4.5.
# `line` at 94 percent with a selection of 42 percent reaches 1.31, but is refused: a found word
# inside a selection then looks almost like the selection, and in the terminal and the peek view
# found is stronger than selected.
STEP = {"light": 1.15, "dark": 1.14}


@pytest.mark.parametrize("kind", KINDS)
def test_the_ground_of_a_found_word_is_a_step_from_the_editor(kind: str) -> None:
    colours = committed(kind)["colors"]
    back = seen(colours, "editor.background", "editor.findMatchHighlightBackground")
    assert contrast(back, colours["editor.background"]) >= STEP[kind]


INSERTED, REMOVED = (f"diffEditor.{what}LineBackground" for what in ("inserted", "removed"))


@pytest.mark.parametrize("kind", KINDS)
def test_the_line_of_the_cursor_is_a_step_up(kind: str) -> None:
    """In dark each step up is lighter; in light it is darker than the white card. Equal words and
    a range have a line and no ground, so they cut no hole into that line or into a selection."""
    colours = committed(kind)["colors"]
    card = colours["editor.background"]
    for part in ("editor.lineHighlightBackground", "editor.selectionHighlightBackground"):
        band = seen(colours, "editor.background", part)
        assert (luminance(band) > luminance(card)) == (kind == "dark")
        assert contrast(band, card) > 1.05
    for part in ("findRangeHighlight", "rangeHighlight", "wordHighlight", "wordHighlightText"):
        assert colours[f"editor.{part}Background"].endswith("00")


LOW = {
    "light": {
        *(
            f"{words}, selected in a line that was {what}"
            for words in ("Comments", "Keywords", "Sections")
            for what in ("inserted", "removed")
        ),
    },
    "dark": {
        "Comments, selected on the line of the cursor",
        "Comments, selected in a line that was inserted",
        "Comments, selected in a line that was removed",
    },
}


@pytest.mark.parametrize("kind", KINDS)
def test_the_pairs_that_the_values_of_the_design_do_not_reach(kind: str) -> None:
    """A few cases stay under 4.5, because no name of the design has a value that does better.
    They are written down here so that no other one comes to them unseen. VS Code never shows the
    one on the line of the cursor: it leaves that line out while a text is selected."""
    theme = committed(kind)
    colours, low = theme["colors"], set()
    editor, selected = "editor.background", "editor.selectionBackground"
    for case, line in {
        "selected on the line of the cursor": (editor, "editor.lineHighlightBackground", selected),
        "selected and found": (editor, selected, "editor.findMatchHighlightBackground"),
        "selected in a line that was inserted": (editor, selected, INSERTED),
        "selected in a line that was removed": (editor, selected, REMOVED),
    }.items():
        for rule in theme["tokenColors"][:11]:
            if contrast(rule["settings"]["foreground"], seen(colours, *line)) < 4.5:
                low.add(f"{rule['name']}, {case}")
    assert low == LOW[kind]


def tokens(kind: str) -> dict[str, str]:
    """The values of the design, read here and not by the generator, as a theme writes them."""
    design = json.loads(TOKENS.read_text(encoding="utf-8"))
    names: dict[str, str] = dict(design["colour"]["skein"][kind])
    for name, value in names.items():
        if value.startswith("rgba"):
            red, green, blue, alpha = value.removeprefix("rgba(").removesuffix(")").split(",")
            ink = f"#{int(red):02x}{int(green):02x}{int(blue):02x}"
            names[name] = ink + f"{round(float(alpha) * 255):02x}"
    # Selected text: 44 percent in light and 28 percent in dark.
    names["selection"] = names["data-3"] + {"light": "70", "dark": "47"}[kind]
    kinds = {name: value[kind]["word"].lower() for name, value in design["kind"].items()}
    # A found word: 30 percent in light and 21 percent in dark.
    names["found"] = names["data-3"] + {"light": "4c", "dark": "36"}[kind]
    return names | kinds


@in_the_workspace
@pytest.mark.parametrize("kind", KINDS)
def test_every_colour_is_a_token_of_the_design(kind: str) -> None:
    names = tokens(kind)
    # `card` without any of it is a part that has no ground.
    known = {*names.values(), names["card"] + "00"}
    # The ground of a state is the state at 12 percent.
    known |= {names[state] + "1f" for state in ("good", "warn", "bad", "info")}
    theme = committed(kind)
    used = {*theme["colors"].values()}
    used |= {rule["settings"]["foreground"] for rule in theme["tokenColors"]}
    assert used <= known


# The part of the window, and the token that the design gives it.
PLACES = {
    "card": ["editor.background", "tab.activeBackground"],
    "side": ["activityBar.background", "sideBar.background"],
    "ground": [
        "editorGroupHeader.tabsBackground",
        "panel.background",
        "statusBar.background",
        "statusBar.debuggingBackground",
        "statusBar.noFolderBackground",
        "statusBarItem.remoteBackground",
        "tab.inactiveBackground",
        "titleBar.activeBackground",
    ],
    "raised": [
        "editorHoverWidget.background",
        "editorSuggestWidget.background",
        "editorWidget.background",
        "menu.background",
        "notifications.background",
        "quickInput.background",
    ],
    "field": ["checkbox.background", "dropdown.background", "input.background"],
    "line-strong": [
        "checkbox.border",
        "editorLineNumber.foreground",
    ],
    "chosen": [
        "activityBar.activeBackground",
        "activityBarBadge.background",
        "badge.background",
        "list.activeSelectionBackground",
        "list.inactiveSelectionBackground",
    ],
    "quiet": ["editor.selectionHighlightBackground"],
    "line": [
        "dropdown.border",
        "editorGroupHeader.tabsBorder",
        "input.border",
        "panel.border",
        "sideBar.border",
        "statusBar.border",
    ],
    "text-2": ["titleBar.activeForeground"],
    "selection": [
        "editor.selectionBackground",
        "selection.background",
        "terminal.selectionBackground",
    ],
    "text": [
        "activityBarBadge.foreground",
        "badge.foreground",
        "editor.foreground",
        "gitDecoration.addedResourceForeground",
        "gitDecoration.renamedResourceForeground",
        "gitDecoration.untrackedResourceForeground",
        "list.activeSelectionForeground",
        "list.inactiveSelectionForeground",
        "menu.selectionForeground",
        "quickInputList.focusForeground",
        "tab.activeForeground",
    ],
    "text-3": ["activityBar.inactiveForeground"],
    "accent": ["button.background"],
    "on-accent": ["button.foreground"],
    "mark": ["activityBar.foreground", "editorCursor.foreground", "progressBar.background"],
    "focus": [
        "editor.findMatchBorder",
        "focusBorder",
        "list.focusAndSelectionOutline",
        "list.focusOutline",
        "terminal.findMatchBorder",
    ],
    "bad": ["editorError.foreground", "gitDecoration.deletedResourceForeground"],
    "warn": ["editorWarning.foreground"],
    "good": ["editorGutter.addedBackground", "testing.iconPassed"],
    "found": [
        "editor.findMatchHighlightBackground",
        "peekViewEditor.matchHighlightBackground",
        "peekViewResult.matchHighlightBackground",
        "searchEditor.findMatchBackground",
        "terminal.findMatchHighlightBackground",
    ],
    "data-3": [
        "editor.findRangeHighlightBorder",
        "editor.rangeHighlightBorder",
        "editor.wordHighlightBorder",
        "editor.wordHighlightStrongBorder",
        "editor.wordHighlightTextBorder",
    ],
    "info": ["editorInfo.foreground", "gitDecoration.modifiedResourceForeground"],
}


@in_the_workspace
@pytest.mark.parametrize("kind", KINDS)
def test_every_part_has_the_token_of_the_design(kind: str) -> None:
    names, colours = tokens(kind), committed(kind)["colors"]
    line = {"light": "ground", "dark": "quiet"}[kind]
    assert colours["editor.lineHighlightBackground"] == names[line]
    wrong = {
        part: colours[part]
        for name, parts in PLACES.items()
        for part in parts
        if colours[part] != names[name]
    }
    assert wrong == {}


FLOATING = (
    "editorActionList.focusBackground",
    "editorSuggestWidget.selectedBackground",
    "menu.selectionBackground",
    "quickInputList.focusBackground",
)


@pytest.mark.parametrize("kind", KINDS)
def test_a_chosen_row_has_the_colour_of_the_family(kind: str) -> None:
    """In light it is the same in the side bar and in what floats. In dark that colour cannot be
    seen on `raised`, so there the row is a step up."""
    colours = committed(kind)["colors"]
    side = colours["list.activeSelectionBackground"]
    rows = {seen(colours, "quickInput.background", part) for part in FLOATING}
    assert len(rows) == 1
    assert (rows == {side}) == (kind == "light")
    assert min(contrast(row, colours["quickInput.background"]) for row in rows) > 1.3
    # A ground and no line, in every list that floats.
    for part in ("editorSuggestWidget.focusOutline", "menu.selectionBorder"):
        assert colours[part].endswith("00")


@pytest.mark.parametrize("kind", KINDS)
def test_the_focus_is_the_colour_of_a_link(kind: str) -> None:
    """One hue for the focus in both themes, and louder than the line of a field at rest."""
    colours = committed(kind)["colors"]
    assert colours["focusBorder"] == colours["textLink.foreground"]
    field = colours["input.background"]
    assert contrast(colours["focusBorder"], field) > 2 * contrast(colours["input.border"], field)


def test_a_part_has_one_token() -> None:
    parts = [part for found in themes.WINDOW.values() for part in found]
    assert sorted(parts) == sorted(set(parts))


def test_orange_fills_the_main_button_and_nothing_else() -> None:
    assert themes.WINDOW["accent"] == ("button.background",)
    assert themes.WINDOW["accent-hover"] == ("button.hoverBackground",)
    # A chosen thing is not orange either: of the places in the activity bar only the icon is.
    chosen = re.compile(r"selected|selection|chosen|active(?!ityBar)|badge", re.IGNORECASE)
    icons = {"modernActivityBarItem.activeForeground"}
    assert {part for part in themes.WINDOW["mark"] if chosen.search(part)} == icons


def test_a_state_colours_states_only() -> None:
    words = re.compile(
        r"error|warning|info|add|delet|remov|insert|modif|renam|untrack|submodule|conflict"
        r"|success|running|queued|passed|fail|cover|merge|ansi|charts|unexpected|noMatches"
        r"|offline|invalid|current|incoming|exception|stackFrame|valueChanged",
        re.IGNORECASE,
    )
    parts = [
        part
        for state in ("good", "warn", "bad", "info")
        for part in (*themes.WINDOW[state], *themes.WINDOW[f"{state}-ground"])
    ]
    assert [part for part in parts if not words.search(part)] == []


@in_the_workspace
@pytest.mark.parametrize("kind", KINDS)
def test_a_kind_colours_no_state(kind: str) -> None:
    """R7 of the design. The colours that a kind has, and that no other name has, stand only at
    parts that tell kinds of things apart: series, branches, values and the colours of a program."""
    design = json.loads(TOKENS.read_text(encoding="utf-8"))
    kinds = {
        value.lower() for both in design["kind"].values() for value in both[kind].values()
    } - set(design["colour"]["skein"][kind].values())
    parts = {part for part, value in committed(kind)["colors"].items() if value[:7] in kinds}
    apart = re.compile(r"charts\.|scmGraph\.|debugTokenExpression\.|terminal\.ansi")
    assert parts and {part for part in parts if not apart.match(part)} == set()


@in_the_workspace
@pytest.mark.parametrize("kind", KINDS)
def test_a_flow_looks_as_the_design_says(kind: str) -> None:
    """The table "Pictures of code and of a terminal" in `docs/design-use.md`."""
    names = tokens(kind)
    text = """FLOW: Review
  SCENARIO: Main
    THEN collect {input.mr_iid}
      AS [collect]
      WITH the model [fast]
      TIMEOUT 30 min
      # a note
      ON [level = poor]
        FAIL because "it is"
"""
    grammar = json.loads((ROOT / "grammars" / "skein.tmLanguage.json").read_text(encoding="utf-8"))
    theme = committed(kind)
    looks = [
        (token.text.strip(), themes.look(theme, token.scopes))
        for token in Tokenizer(grammar).tokens(text)
        if token.text.strip()
    ]
    expected = {
        (names["link"], "bold"): [
            "FLOW:",
            "SCENARIO:",
            "THEN",
            "AS",
            "WITH",
            "TIMEOUT",
            "ON",
            "FAIL",
        ],
        (names["text"], "bold"): ["Review", "Main"],
        (names["text"], ""): [*"{}[]=", "because", "the model"],
        (names["violet"], ""): ["input", ".mr_iid", "fast", "level"],
        (names["sand"], ""): ["poor", '"it is"', "30", "min"],
        (names["text-3"], ""): ["#", "a note"],
    }
    for look, parts in expected.items():
        for part in parts:
            assert {found for word, found in looks if word == part} == {look}, part
    # As a word of the sentence it is text, and as a name in brackets it is violet.
    assert [look for word, look in looks if word == "collect"] == [
        (names["text"], ""),
        (names["violet"], ""),
    ]


@pytest.mark.parametrize("kind", KINDS)
def test_the_colours_of_pairs_of_brackets_do_not_hide_those_of_the_theme(kind: str) -> None:
    # VS Code paints `{` and `[` by their depth, unless the theme gives every depth its text colour.
    colours = committed(kind)["colors"]
    depths = {colours[f"editorBracketHighlight.foreground{depth}"] for depth in range(1, 7)}
    assert depths == {colours["editor.foreground"]}


@pytest.mark.parametrize("kind", KINDS)
def test_a_flow_has_three_voices_and_a_quiet_margin(kind: str) -> None:
    """A string beside `FAIL` must not look like its keyword or like a good state."""
    theme = committed(kind)
    words = {rule["name"]: rule["settings"]["foreground"] for rule in theme["tokenColors"]}
    assert words["Texts"] == words["Numbers and constants"] == words["Units"]
    names = ("Keywords", "Names in brackets and variables", "Texts", "Comments", "Added")
    assert len({words[name] for name in names}) == len(names)
    colours = theme["colors"]
    number, card = colours["editorLineNumber.foreground"], colours["editor.background"]
    assert contrast(number, card) < contrast(words["Comments"], card)
    assert contrast(number, card) < contrast(colours["editorLineNumber.activeForeground"], card)


@pytest.mark.parametrize("path", FIXTURES, ids=lambda path: path.stem)
def test_the_two_themes_differ_in_colour_only(path: Path) -> None:
    grammar = json.loads((ROOT / "grammars" / "skein.tmLanguage.json").read_text(encoding="utf-8"))
    light, dark = (committed(kind) for kind in KINDS)
    for token in Tokenizer(grammar).tokens(path.read_text(encoding="utf-8")):
        assert themes.look(light, token.scopes)[1] == themes.look(dark, token.scopes)[1]
    rules = [[(r["name"], r["scope"]) for r in theme["tokenColors"]] for theme in (light, dark)]
    assert rules[0] == rules[1]
    assert light["colors"].keys() == dark["colors"].keys()


def test_the_inner_scope_and_the_longer_name_win() -> None:
    def rule(scope: str, **settings: str) -> dict[str, Any]:
        return {"scope": [scope], "settings": settings}

    theme = {
        "colors": {"editor.foreground": "text"},
        "tokenColors": [
            rule("keyword.operator", foreground="b", fontStyle=""),
            rule("keyword", foreground="a", fontStyle="bold"),
            rule("string", foreground="c"),
        ],
    }
    assert themes.look(theme, ()) == ("text", "")
    assert themes.look(theme, ("keyword.control.skein",)) == ("a", "bold")
    assert themes.look(theme, ("keyword.operator.skein",)) == ("b", "")
    assert themes.look(theme, ("keywords.skein",)) == ("text", "")
    assert themes.look(theme, ("keyword.control", "string.quoted")) == ("c", "bold")
    assert themes.look(theme, ("string.quoted", "punctuation")) == ("c", "")


def test_a_rule_may_ask_for_an_outer_scope() -> None:
    theme = {
        "colors": {"editor.foreground": "text"},
        "tokenColors": [
            {"scope": ["meta.title name"], "settings": {"foreground": "b"}},
            {"scope": ["name"], "settings": {"foreground": "a"}},
        ],
    }
    assert themes.look(theme, ("name.x",))[0] == "a"
    assert themes.look(theme, ("meta.title.x", "name.x"))[0] == "b"
    assert themes.look(theme, ("name.x", "meta.title.x"))[0] == "a"
    assert themes.look(theme, ("meta.title.x",))[0] == "text"


def test_the_extension_offers_the_themes_and_does_not_switch_them_on() -> None:
    package = json.loads((ROOT / "vscode" / "package.json").read_text(encoding="utf-8"))
    offered = {theme["label"]: theme for theme in package["contributes"]["themes"]}
    assert {label: theme["uiTheme"] for label, theme in offered.items()} == {
        "Skein Light": "vs",
        "Skein Dark": "vs-dark",
    }
    for kind, theme in zip(KINDS, offered.values(), strict=True):
        assert (ROOT / "vscode" / theme["path"]).resolve() == ROOT / themes.path(kind)
        assert committed(kind)["name"] == theme["label"]
        assert committed(kind)["type"] == kind
    assert "workbench.colorTheme" not in json.dumps(package)


def test_a_repository_that_stands_alone_keeps_its_themes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(themes, "TOKENS", Path("no/such/file.json"))
    for name, text in generate.files(tmp_path).items():
        assert text == (ROOT / name).read_bytes().decode("utf-8"), name


# Files that may have a colour value: the themes, what is made from them, and copies of the design.
WITH_COLOURS = (
    "vscode/themes/",
    "vscode/images/",
    "vscode/icon/",
    "docs/logo/",
    "docs/pictures/window/",
)


def test_no_other_file_has_a_colour_value() -> None:
    listed = ["git", "ls-files", "--cached", "--others", "--exclude-standard"]
    names = subprocess.run(listed, cwd=ROOT, capture_output=True, text=True, check=True, timeout=30)
    found = {}
    for name in names.stdout.splitlines():
        path = ROOT / name
        if name.startswith((*WITH_COLOURS, "tests/")) or name == "uv.lock" or not path.is_file():
            continue
        if values := COLOUR.findall(path.read_text(encoding="utf-8")):
            found[name] = values
    assert found == {}


def test_every_scope_of_the_grammar_has_a_colour() -> None:
    names = {v for k, v in vars(tm).items() if k.isupper() and isinstance(v, str) and "." in v}
    names = {scope for name in names for scope in name.split()}
    theme = committed("light")
    known = [scope.split()[-1] for rule in theme["tokenColors"] for scope in rule["scope"]]
    plain = {name for name in names if not any(themes.covers(scope, name) for scope in known)}
    # The text of a table is text, and the scope of a title only stands around a name.
    assert plain == {tm.TABLE, tm.TITLE}
