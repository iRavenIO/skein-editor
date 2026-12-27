"""The colour themes "Skein Light" and "Skein Dark" for VS Code.

No colour value stands here: each part of the window and each kind of word names a token of the
design, and the values come from its token file. `docs/design-use.md` of the workspace says what
a token is for. `palette` lists the names that may stand here.

The order of the window: the surfaces are steps of one family, a chosen thing is `chosen`, and
the accent fills the main button and nothing else.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

# The token file, from the folder that holds this repository.
TOKENS = Path("design/iraven/tokens/tokens.json")

LABELS = {"light": "Skein Light", "dark": "Skein Dark"}

STATES = ("good", "warn", "bad", "info")
STATE_GROUND = 0.12  # how much of a state its ground has; the rest is the surface
SELECTION = {"light": 0.44, "dark": 0.28}  # how much of `data-3` selected text has behind it
# The same for a found word, which is quieter. In dark it has 1.14 to the editor, not 1.3: with
# `data-3` no strength reaches that, a comment on the current line falls under 4.5 from 22 percent.
FOUND = {"light": 0.3, "dark": 0.21}

# The kinds of words: a name, its scopes, its token, and its style where it has one. VS Code knows
# no weight between plain and bold, so a word that is semibold in the design is bold here.
WORDS: tuple[tuple[str, tuple[str, ...], str, str | None], ...] = (
    ("Values and signs", ("punctuation", "meta.embedded"), "text", None),
    ("Comments", ("comment", "punctuation.definition.comment"), "text-3", None),
    ("Keywords", ("keyword", "storage"), "link", "bold"),
    ("Operators", ("keyword.operator",), "text", ""),
    (
        "Names in brackets and variables",
        (
            "entity.name",
            "entity.other",
            "support.class",
            "support.function",
            "support.type",
            "variable",
        ),
        "violet",
        None,
    ),
    ("Names of flows and scenarios", ("meta.title.skein entity.name",), "text", "bold"),
    ("Sections", ("entity.name.section", "markup.heading"), "link", "bold"),
    ("Names of fields", ("support.type.property-name",), "text", None),
    # A value is a value, whether text, number or time. Green beside `FAIL` would look like a state.
    ("Texts", ("string", "punctuation.definition.string"), "sand", None),
    ("Numbers and constants", ("constant", "support.constant"), "sand", None),
    ("Units", ("keyword.other.unit",), "sand", ""),
    ("Links", ("markup.underline.link",), "link", None),
    ("Bold", ("markup.bold",), "text", "bold"),
    ("Italic", ("markup.italic",), "text", "italic"),
    ("Added", ("markup.inserted",), "good", None),
    ("Changed", ("markup.changed",), "info", None),
    ("Mistakes and what was taken away", ("invalid", "markup.deleted"), "bad", None),
)

_SYMBOLS = """array boolean class color constant constructor enumerator enumeratorMember event field
    file folder function interface key keyword method module namespace null number object operator
    package property reference snippet string struct text typeParameter unit variable"""
_STEPS = """start pause stop disconnect restart stepOver stepInto stepOut stepBack continue
    breakpointDisabled breakpointUnverified"""
_RULER = """bracketMatch commonContent findMatch rangeHighlight selectionHighlight wordHighlight
    wordHighlightStrong wordHighlightText"""

# The parts of the window, by the token that colours them.
WINDOW: dict[str, tuple[str, ...]] = {
    # The editor, and the chosen tab that belongs to it.
    "card": (
        "breadcrumb.background",
        "editor.background",
        "editorGutter.background",
        "editorPane.background",
        "editorStickyScroll.background",
        "editorStickyScrollGutter.background",
        "modernEditorTab.activeActionBackground",
        "modernEditorTab.activeBackground",
        "modernEditorTab.activeHoverActionBackground",
        "modernEditorTab.activeHoverBackground",
        "modernEditorTab.selectedActionBackground",
        "multiDiffEditor.background",
        "scmGraph.historyItemHoverLabelForeground",
        "tab.activeBackground",
        "tab.activeBorder",
        "tab.selectedBackground",
        "tab.selectedBorderTop",
        "tab.unfocusedActiveBackground",
        "tab.unfocusedActiveBorderTop",
    ),
    # The frame around it. A border in this colour is no line: VS Code draws one if none is named.
    # The lines of the frame stand under `line`: row of tabs, side bar, panel and status bar.
    "ground": (
        "diffEditor.unchangedRegionBackground",
        "editorGroupHeader.connectedTabsBackground",
        "editorGroupHeader.noTabsBackground",
        "editorGroupHeader.tabsBackground",
        "editorHoverWidget.statusBarBackground",
        "editorStickyScrollHover.background",
        "modernUI.inactiveShellBackground",
        "modernUI.shellBackground",
        "multiDiffEditor.headerBackground",
        "panel.background",
        "panelSectionHeader.background",
        "panelStickyScroll.background",
        "peekViewEditor.background",
        "peekViewEditorGutter.background",
        "peekViewEditorStickyScroll.background",
        "peekViewEditorStickyScrollGutter.background",
        "peekViewResult.background",
        "peekViewTitle.background",
        "quickInputTitle.background",
        "statusBar.background",
        "statusBar.debuggingBackground",
        "statusBar.noFolderBackground",
        "statusBarItem.errorBackground",
        "statusBarItem.offlineBackground",
        "statusBarItem.remoteBackground",
        "statusBarItem.warningBackground",
        "tab.border",
        "tab.inactiveBackground",
        "tab.unfocusedInactiveBackground",
        "terminal.background",
        "terminalStickyScrollHover.background",
        "textBlockQuote.background",
        "textCodeBlock.background",
        "textPreformat.background",
        "titleBar.activeBackground",
        "titleBar.inactiveBackground",
        "walkThrough.embeddedEditorBackground",
        "welcomePage.tileBackground",
        "welcomePage.tileBorder",
    ),
    "side": (
        "activityBar.background",
        "activityBarTop.background",
        "modernActivityBar.background",
        "modernActivityBar.inactiveBackground",
        "modernSideBar.background",
        "sideBar.background",
        "sideBarSectionHeader.background",
        "sideBarStickyScroll.background",
        "sideBarTitle.background",
    ),
    # What floats.
    "raised": (
        "breadcrumbPicker.background",
        "debugToolBar.background",
        "dropdown.listBackground",
        "editorActionList.background",
        "editorHoverWidget.background",
        "editorMarkerNavigation.background",
        "editorSuggestWidget.background",
        "editorWidget.background",
        "inlineChat.background",
        "inputValidation.errorBackground",
        "inputValidation.infoBackground",
        "inputValidation.warningBackground",
        "listFilterWidget.background",
        "menu.background",
        "notificationCenterHeader.background",
        "notifications.background",
        "quickInput.background",
        "surface.background",
    ),
    "field": (
        "checkbox.background",
        "checkbox.disabled.background",
        "checkbox.selectBackground",
        "commandCenter.background",
        "dropdown.background",
        "input.background",
    ),
    # A chosen thing on the side bar, the panel or the editor.
    "chosen": (
        "actionBar.toggledBackground",
        "activityBar.activeBackground",
        "activityBar.activeBorder",
        "activityBarBadge.background",
        "activityBarTop.activeBackground",
        "activityBarTop.activeBorder",
        "activityErrorBadge.background",
        "activityWarningBadge.background",
        "badge.background",
        "banner.background",
        "chat.slashCommandBackground",
        "editor.findMatchBackground",
        "editor.inactiveSelectionBackground",
        "extensionBadge.remoteBackground",
        "inlineEdit.gutterIndicator.primaryBackground",
        "inlineEdit.gutterIndicator.primaryBorder",
        "inlineEdit.gutterIndicator.successfulBackground",
        "inlineEdit.gutterIndicator.successfulBorder",
        "inputOption.activeBackground",
        "inputOption.activeBorder",
        "list.activeSelectionBackground",
        "list.inactiveSelectionBackground",
        "menubar.selectionBackground",
        "modernActivityBar.activeBackground",
        "modernActivityBarItem.activeBackground",
        "modernTab.activeBackground",
        "notebook.selectedCellBackground",
        "panelTitleBadge.background",
        "peekViewResult.selectionBackground",
        "profileBadge.background",
        "radio.activeBackground",
        "radio.activeBorder",
        "scmGraph.historyItemHoverDefaultLabelBackground",
        "terminal.findMatchBackground",
        "terminal.inactiveSelectionBackground",
        "testing.coverCountBadgeBackground",
    ),
    "line": (
        "chart.guide",
        "chat.requestBorder",
        "chat.checkpointSeparator",
        "charts.lines",
        "commandCenter.activeBorder",
        "commandCenter.border",
        "commandCenter.inactiveBorder",
        "debugToolBar.border",
        "diffEditor.diagonalFill",
        "diffEditor.unchangedRegionShadow",
        # A field at rest. With the focus VS Code draws `focusBorder` around it.
        "dropdown.border",
        "editor.border",
        "editorGroup.border",
        "editorGroupHeader.tabsBorder",
        "editorHoverWidget.border",
        "editorIndentGuide.background1",
        "editorOverviewRuler.border",
        "editorRuler.foreground",
        "editorStickyScroll.border",
        "editorSuggestWidget.border",
        "editorWidget.border",
        "inlineChat.border",
        "input.border",
        "keybindingLabel.border",
        "keybindingLabel.bottomBorder",
        "listFilterWidget.outline",
        "menu.border",
        "menu.separatorBackground",
        "modernActivityBar.border",
        "modernPanel.border",
        "modernSideBar.border",
        "multiDiffEditor.border",
        "notebook.cellBorderColor",
        "notebook.cellToolbarSeparator",
        "notificationCenter.border",
        "notificationToast.border",
        "notifications.border",
        "panel.border",
        "panelInput.border",
        "panelSection.border",
        "panelSectionHeader.border",
        "pickerGroup.border",
        "radio.inactiveBorder",
        "scrollbar.shadow",
        "sideBar.border",
        "sideBarSectionHeader.border",
        "sideBarStickyScroll.border",
        "simpleFindWidget.sashBorder",
        "statusBar.border",
        "surface.border",
        "tab.lastPinnedBorder",
        "terminalOverviewRuler.border",
        "textBlockQuote.border",
        "textSeparator.foreground",
        "tree.indentGuidesStroke",
        "tree.tableColumnsBorder",
        "welcomePage.progress.background",
        "widget.border",
    ),
    "line-strong": (
        # Around each found word that is not the current one: its ground alone is hard to see.
        "editor.findMatchHighlightBorder",
        "chart.axis",
        "checkbox.border",
        "diffEditor.move.border",
        "editor.snippetFinalTabstopHighlightBorder",
        "editorBracketMatch.border",
        "editorIndentGuide.activeBackground1",
        "editorLineNumber.foreground",
        *(f"editorOverviewRuler.{name}Foreground" for name in _RULER.split()),
        "editorWhitespace.foreground",
        "mergeEditor.conflict.handled.minimapOverViewRuler",
        "mergeEditor.conflict.handledFocused.border",
        "mergeEditor.conflict.handledUnfocused.border",
        "minimap.findMatchHighlight",
        "minimap.selectionHighlight",
        "minimap.selectionOccurrenceHighlight",
        "notebookScrollbarSlider.activeBackground",
        "panelTitle.activeBorder",
        "peekView.border",
        "scrollbarSlider.activeBackground",
        "settings.modifiedItemIndicator",
        "tab.activeModifiedBorder",
        "tab.inactiveModifiedBorder",
        "tab.unfocusedActiveModifiedBorder",
        "tab.unfocusedInactiveModifiedBorder",
        "terminalCommandDecoration.defaultBackground",
        "terminalOverviewRuler.cursorForeground",
        "terminalOverviewRuler.findMatchForeground",
    ),
    "text": (
        "activityBarBadge.foreground",
        "activityErrorBadge.foreground",
        "activityWarningBadge.foreground",
        "badge.foreground",
        "banner.foreground",
        "breadcrumb.activeSelectionForeground",
        "breadcrumb.focusForeground",
        "button.secondaryForeground",
        "charts.foreground",
        "chat.slashCommandForeground",
        "chat.thinkingShimmer",
        "commandCenter.activeForeground",
        "debugIcon.breakpointCurrentStackframeForeground",
        "debugIcon.breakpointStackframeForeground",
        "debugView.exceptionLabelForeground",
        "debugView.stateLabelForeground",
        "dropdown.foreground",
        "editor.compositionBorder",
        "editor.foreground",
        "editorActionList.focusForeground",
        *(f"editorBracketHighlight.foreground{depth}" for depth in range(1, 7)),
        "editorHoverWidget.foreground",
        "editorLineNumber.activeForeground",
        "editorSuggestWidget.selectedForeground",
        "editorSuggestWidget.selectedIconForeground",
        "editorWidget.foreground",
        "extensionBadge.remoteForeground",
        "extensionButton.foreground",
        "extensionButton.prominentForeground",
        "foreground",
        # A new file. `good` has less than 4.5 to 1 on a chosen row in light, and a kind names no
        # state. The letter beside the name says what is new; the name is brighter than the others.
        "gitDecoration.addedResourceForeground",
        "gitDecoration.renamedResourceForeground",
        "gitDecoration.untrackedResourceForeground",
        "inlineEdit.gutterIndicator.primaryForeground",
        "inlineEdit.gutterIndicator.successfulForeground",
        "input.foreground",
        "inputOption.activeForeground",
        "inputValidation.errorForeground",
        "inputValidation.infoForeground",
        "inputValidation.warningForeground",
        "list.activeSelectionForeground",
        "list.activeSelectionIconForeground",
        "list.focusForeground",
        "list.inactiveSelectionForeground",
        "list.inactiveSelectionIconForeground",
        "menu.foreground",
        "menu.selectionForeground",
        "menubar.selectionForeground",
        "modernActivityBarItem.hoverForeground",
        "modernEditorTab.activeForeground",
        "modernEditorTab.hoverForeground",
        "modernTab.activeForeground",
        "modernTab.hoverForeground",
        "notificationCenterHeader.foreground",
        "notifications.foreground",
        "panelTitle.activeForeground",
        "panelTitleBadge.foreground",
        "peekViewResult.fileForeground",
        "peekViewResult.selectionForeground",
        "peekViewTitleLabel.foreground",
        "profileBadge.foreground",
        "quickInputList.focusForeground",
        "quickInputList.focusIconForeground",
        "radio.activeForeground",
        "scmGraph.historyItemHoverDefaultLabelForeground",
        "settings.headerForeground",
        "sideBarTitle.foreground",
        "statusBarItem.hoverForeground",
        "strongForeground",
        "surface.foreground",
        "tab.activeForeground",
        "tab.hoverForeground",
        "tab.selectedForeground",
        "tab.unfocusedActiveForeground",
        "tab.unfocusedHoverForeground",
        "terminal.ansiBrightWhite",
        "terminal.foreground",
        # A colour of the terminal cannot be read on every selection, so a selected word has none.
        "terminal.selectionForeground",
        "testing.coverCountBadgeForeground",
        "textPreformat.foreground",
        "walkthrough.stepTitle.foreground",
    ),
    "text-2": (
        "banner.iconForeground",
        "breadcrumb.foreground",
        "commandCenter.foreground",
        "debugTokenExpression.value",
        "descriptionForeground",
        "diffEditor.unchangedRegionForeground",
        "editor.inlineValuesForeground",
        "editorActionList.foreground",
        "editorInlayHint.foreground",
        "editorSuggestWidget.foreground",
        "keybindingLabel.foreground",
        # Only the ground says where the pointer is. The brighter word is that of the chosen row.
        "list.hoverForeground",
        "panelSectionHeader.foreground",
        "peekViewResult.lineForeground",
        "peekViewTitleDescription.foreground",
        "quickInput.foreground",
        "radio.inactiveForeground",
        "sideBar.foreground",
        "sideBarSectionHeader.foreground",
        "statusBar.debuggingForeground",
        "statusBar.foreground",
        "statusBar.noFolderForeground",
        "statusBarItem.prominentForeground",
        "statusBarItem.remoteForeground",
        *(f"symbolIcon.{name}Foreground" for name in _SYMBOLS.split()),
        "tab.inactiveForeground",
        "tab.unfocusedInactiveForeground",
        "terminal.ansiWhite",
        "titleBar.activeForeground",
    ),
    "text-3": (
        "activityBar.inactiveForeground",
        "activityBarTop.inactiveForeground",
        "checkbox.disabled.foreground",
        "commandCenter.inactiveForeground",
        *(f"debugIcon.{name}Foreground" for name in _STEPS.split()),
        "disabledForeground",
        "editor.foldPlaceholderForeground",
        "editorCodeLens.foreground",
        "editorGhostText.foreground",
        "editorHint.foreground",
        "editorLightBulb.foreground",
        "editorLightBulbAi.foreground",
        "editorLightBulbAutoFix.foreground",
        "editorSuggestWidgetStatus.foreground",
        "extensionIcon.preReleaseForeground",
        "extensionIcon.privateForeground",
        "extensionIcon.sponsorForeground",
        "extensionIcon.starForeground",
        "gitDecoration.ignoredResourceForeground",
        "icon.foreground",
        "input.placeholderForeground",
        "list.deemphasizedForeground",
        "mcpIcon.starForeground",
        "panelTitle.inactiveForeground",
        "terminal.ansiBlack",
        "terminal.ansiBrightBlack",
        "terminal.initialHintForeground",
        "testing.iconSkipped",
        "testing.iconUnset",
        "titleBar.inactiveForeground",
    ),
    "link": (
        "chat.editedFileForeground",
        "debugTokenExpression.type",
        "editorHoverWidget.highlightForeground",
        "editorLink.activeForeground",
        "editorSuggestWidget.focusHighlightForeground",
        "editorSuggestWidget.highlightForeground",
        "extensionIcon.verifiedForeground",
        "list.focusHighlightForeground",
        "list.highlightForeground",
        "notificationLink.foreground",
        "pickerGroup.foreground",
        "quickInputList.focusHighlightForeground",
        "terminal.ansiBrightCyan",
        "terminal.ansiCyan",
        "textLink.activeForeground",
        "textLink.foreground",
    ),
    # The one main action. No other part has the accent.
    "accent": ("button.background",),
    "accent-hover": ("button.hoverBackground",),
    "on-accent": ("button.foreground",),
    # The icon of the chosen place, the cursor, progress, and what a person ticks.
    "mark": (
        "activityBar.foreground",
        "activityBarTop.foreground",
        "chat.inputWorkingBorderColor1",
        "chat.inputWorkingBorderColor2",
        "chat.inputWorkingBorderColor3",
        "checkbox.foreground",
        "debugIcon.breakpointForeground",
        "editorCursor.foreground",
        "modernActivityBarItem.activeForeground",
        "progressBar.background",
        "terminalCursor.foreground",
        "welcomePage.progress.foreground",
    ),
    "focus": (
        "diffEditor.moveActive.border",
        # Where the search stands. The other found words have a quieter line.
        "editor.findMatchBorder",
        "focusBorder",
        "list.focusAndSelectionOutline",
        "list.focusOutline",
        "sash.hoverBorder",
        "tab.dragAndDropBorder",
        "terminal.findMatchBorder",
    ),
    "current": ("editor.lineHighlightBackground",),
    # A pressable thing that is not the main action, and text that is the same as the selected one.
    "quiet": (
        "button.secondaryBackground",
        "diffEditor.unchangedCodeBackground",
        "editor.foldBackground",
        "editor.inlineValuesBackground",
        "editor.selectionHighlightBackground",
        "editorInlayHint.background",
        "extensionButton.background",
        "extensionButton.prominentBackground",
        "merge.commonContentBackground",
        "minimapSlider.background",
        "statusBarItem.prominentBackground",
    ),
    "quiet-hover": (
        "button.secondaryHoverBackground",
        "extensionButton.hoverBackground",
        "extensionButton.prominentHoverBackground",
        "inputOption.hoverBackground",
        "merge.commonHeaderBackground",
        "minimapSlider.activeBackground",
        "minimapSlider.hoverBackground",
        "notebookScrollbarSlider.background",
        "notebookScrollbarSlider.hoverBackground",
        "scrollbarSlider.background",
        "scrollbarSlider.hoverBackground",
        "statusBarItem.activeBackground",
        "statusBarItem.compactHoverBackground",
        "statusBarItem.errorHoverBackground",
        "statusBarItem.hoverBackground",
        "statusBarItem.offlineHoverBackground",
        "statusBarItem.prominentHoverBackground",
        "statusBarItem.remoteHoverBackground",
        "statusBarItem.warningHoverBackground",
        "toolbar.activeBackground",
        "toolbar.hoverBackground",
    ),
    # A chosen row of what floats.
    "chosen-raised": (
        "editorActionList.focusBackground",
        "editorSuggestWidget.selectedBackground",
        "menu.selectionBackground",
        "quickInputList.focusBackground",
    ),
    "quiet-chosen": (
        "debugView.stateLabelBackground",
        "editorGroup.dropBackground",
        "list.dropBackground",
        "panelSection.dropBackground",
        "sideBar.dropBackground",
        "terminal.dropBackground",
    ),
    "selection": (
        "editor.selectionBackground",
        "selection.background",
        "terminal.selectionBackground",
    ),
    # A line shows these. A ground would add to the one they lie on: a chosen row, selected text or
    # the line of the cursor.
    "none": (
        "editor.findRangeHighlightBackground",
        "editor.rangeHighlightBackground",
        "editor.wordHighlightBackground",
        "editor.wordHighlightStrongBackground",
        "editor.wordHighlightTextBackground",
        "keybindingLabel.background",
        # The found letters in a list have the colour of a link, as in the command list.
        "list.filterMatchBackground",
        # A chosen row of what floats has a ground, and one shape is enough for one part.
        "editorSuggestWidget.focusOutline",
        "menu.selectionBorder",
    ),
    "data-3": (
        "editor.findRangeHighlightBorder",
        "editor.rangeHighlightBorder",
        "editor.wordHighlightBorder",
        "editor.wordHighlightStrongBorder",
        "editor.wordHighlightTextBorder",
    ),
    # A place in the text: a step down, so that every word on it keeps its contrast.
    "well": (
        "diffEditor.insertedTextBackground",
        "diffEditor.removedTextBackground",
        "editor.hoverHighlightBackground",
        "editor.linkedEditingBackground",
        "editor.snippetTabstopHighlightBackground",
        "editorBracketMatch.background",
        "notebook.symbolHighlightBackground",
        "terminal.hoverHighlightBackground",
    ),
    "hover": (
        "commandCenter.activeBackground",
        "list.focusBackground",
        "list.hoverBackground",
        "modernActivityBar.hoverBackground",
        "modernActivityBarItem.hoverBackground",
        "modernEditorTab.hoverActionBackground",
        "modernEditorTab.hoverBackground",
        "modernTab.hoverBackground",
        "notebook.cellStatusBarItemHoverBackground",
        "radio.inactiveHoverBackground",
        "settings.focusedRowBackground",
        "settings.rowHoverBackground",
        "tab.hoverBackground",
        "tab.unfocusedHoverBackground",
        "welcomePage.tileHoverBackground",
    ),
    # A found word: the colour of selected text, with less of it. To be found is a state of the
    # text, so it has not the ground of a kind.
    "found": (
        "editor.findMatchHighlightBackground",
        "peekViewEditor.matchHighlightBackground",
        "peekViewResult.matchHighlightBackground",
        "searchEditor.findMatchBackground",
        "terminal.findMatchHighlightBackground",
    ),
    "good": (
        "charts.green",
        "chat.linesAddedForeground",
        "editorGutter.addedBackground",
        "editorGutter.addedSecondaryBackground",
        "editorOverviewRuler.addedForeground",
        "editorOverviewRuler.currentContentForeground",
        "notebookEditorOverviewRuler.runningCellForeground",
        "notebookStatusSuccessIcon.foreground",
        "ports.iconRunningProcessForeground",
        "scmGraph.historyItemHoverAdditionsForeground",
        "terminal.ansiBrightGreen",
        "terminal.ansiGreen",
        "terminalCommandDecoration.successBackground",
        "testing.iconPassed",
    ),
    "warn": (
        "charts.yellow",
        "editorOverviewRuler.warningForeground",
        "editorWarning.foreground",
        "inputValidation.warningBorder",
        "list.invalidItemForeground",
        "list.warningForeground",
        "mergeEditor.conflict.unhandled.minimapOverViewRuler",
        "mergeEditor.conflict.unhandledFocused.border",
        "mergeEditor.conflict.unhandledUnfocused.border",
        "minimap.warningHighlight",
        "notificationsWarningIcon.foreground",
        "statusBarItem.warningForeground",
        "terminal.ansiBrightYellow",
        "terminal.ansiYellow",
        "testing.iconQueued",
    ),
    "bad": (
        "charts.red",
        "chat.linesRemovedForeground",
        "debugExceptionWidget.border",
        "debugTokenExpression.error",
        "editorBracketHighlight.unexpectedBracket.foreground",
        "editorError.foreground",
        "editorGutter.deletedBackground",
        "editorGutter.deletedSecondaryBackground",
        "editorOverviewRuler.deletedForeground",
        "editorOverviewRuler.errorForeground",
        "errorForeground",
        "gitDecoration.conflictingResourceForeground",
        "gitDecoration.deletedResourceForeground",
        "gitDecoration.stageDeletedResourceForeground",
        "inputValidation.errorBorder",
        "list.errorForeground",
        "listFilterWidget.noMatchesOutline",
        "minimap.errorHighlight",
        "notificationsErrorIcon.foreground",
        "scmGraph.historyItemHoverDeletionsForeground",
        "statusBarItem.errorForeground",
        "statusBarItem.offlineForeground",
        "terminal.ansiBrightRed",
        "terminal.ansiRed",
        "terminalCommandDecoration.errorBackground",
        "testing.iconErrored",
        "testing.iconFailed",
    ),
    "info": (
        "charts.blue",
        "debugView.valueChangedHighlight",
        "editorGutter.modifiedBackground",
        "editorGutter.modifiedSecondaryBackground",
        "editorInfo.foreground",
        "editorOverviewRuler.incomingContentForeground",
        "editorOverviewRuler.infoForeground",
        "editorOverviewRuler.modifiedForeground",
        "gitDecoration.modifiedResourceForeground",
        "gitDecoration.stageModifiedResourceForeground",
        "gitDecoration.submoduleResourceForeground",
        "inputValidation.infoBorder",
        "minimap.infoHighlight",
        "notificationsInfoIcon.foreground",
        "terminal.ansiBlue",
        "terminal.ansiBrightBlue",
    ),
    # The ground of a state: what was added, taken away, changed, or stopped at.
    "good-ground": (
        "diffEditor.insertedLineBackground",
        "merge.currentContentBackground",
        "merge.currentHeaderBackground",
        "mergeEditor.conflict.input1.background",
        "testing.coveredBackground",
        "testing.coveredGutterBackground",
    ),
    "warn-ground": (
        "editor.stackFrameHighlightBackground",
        "mergeEditor.conflictingLines.background",
    ),
    "bad-ground": (
        "debugExceptionWidget.background",
        "debugView.exceptionLabelBackground",
        "diffEditor.removedLineBackground",
        "mergeEditor.changeBase.background",
        "mergeEditor.changeBase.word.background",
        "testing.uncoveredBackground",
        "testing.uncoveredBranchBackground",
        "testing.uncoveredGutterBackground",
    ),
    "info-ground": (
        "editor.focusedStackFrameHighlightBackground",
        "merge.incomingContentBackground",
        "merge.incomingHeaderBackground",
        "mergeEditor.change.background",
        "mergeEditor.change.word.background",
        "mergeEditor.conflict.input2.background",
    ),
    # The kinds, where the parts of something have to be told apart.
    "violet": (
        "charts.purple",
        "debugTokenExpression.name",
        "scmGraph.foreground2",
        "scmGraph.historyItemRemoteRefColor",
        "terminal.ansiBrightMagenta",
        "terminal.ansiMagenta",
    ),
    "sand": (
        "charts.orange",
        "debugTokenExpression.boolean",
        "debugTokenExpression.number",
        "debugTokenExpression.string",
        "scmGraph.foreground3",
        "scmGraph.historyItemBaseRefColor",
    ),
    "sea": ("scmGraph.foreground4",),
    "rose": ("scmGraph.foreground5",),
    "data-1": ("chart.line", "scmGraph.foreground1", "scmGraph.historyItemRefColor"),
}


def path(kind: str) -> str:
    """The file of a theme in the repository. VS Code finds a theme by the end of its name."""
    return f"vscode/themes/skein-{kind}-color-theme.json"


def palette(design: Mapping[str, Any], kind: str) -> dict[str, str]:
    """Every name that a part or a word may have, with its value. `design` is the token file and
    `kind` is light or dark."""
    names = {name: _hex(value) for name, value in design["colour"]["skein"][kind].items()}
    names |= {name: _hex(value[kind]["word"]) for name, value in design["kind"].items()}
    alpha = f"{round(STATE_GROUND * 255):02x}"
    return names | {
        **{f"{state}-ground": names[state] + alpha for state in STATES},
        "selection": names["data-3"] + f"{round(SELECTION[kind] * 255):02x}",
        "found": names["data-3"] + f"{round(FOUND[kind] * 255):02x}",
        "none": names["card"] + "00",
        # In dark `chosen` and `raised` are nearly the same. In light `chosen` can be seen there, so
        # a chosen row looks the same in the side bar and in what floats.
        "chosen-raised": names["chosen" if kind == "light" else "quiet-chosen"],
        # The line of the cursor. On the white card `quiet` is a grey; `ground` has the colour of
        # the family. In dark `ground` would be a step down.
        "current": names["ground" if kind == "light" else "quiet"],
        # The ink of `quiet` takes too much from a green word on the light side bar, and `well`
        # cannot be seen on the dark one.
        "hover": names["well" if kind == "light" else "quiet"],
    }


def _hex(value: str) -> str:
    """A token as VS Code takes it: with two more digits where it lets its ground through."""
    if value.startswith("#"):
        return value.lower()
    *parts, alpha = re.findall(r"[\d.]+", value)
    return "#" + "".join(f"{int(part):02x}" for part in parts) + f"{round(float(alpha) * 255):02x}"


def theme(names: Mapping[str, str], kind: str) -> str:
    """The text of a theme. `names` is its palette, `kind` is light or dark."""
    colours = {part: names[name] for name, parts in WINDOW.items() for part in parts}
    value = {
        "$schema": "vscode://schemas/color-theme",
        "name": LABELS[kind],
        "type": kind,
        "colors": dict(sorted(colours.items())),
        "tokenColors": [
            {
                "name": name,
                "scope": list(scopes),
                "settings": {
                    "foreground": names[token],
                    **({} if style is None else {"fontStyle": style}),
                },
            }
            for name, scopes, token, style in WORDS
        ],
    }
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def look(theme: Mapping[str, Any], scopes: Sequence[str]) -> tuple[str, str]:
    """The colour and the style that a theme gives a word, as VS Code finds them: each scope
    from the outer to the inner one may change them, by the rule with the longest name. Of two
    with the same name, the one that also asks for an outer scope wins."""
    colour, style = theme["colors"]["editor.foreground"], ""
    for depth, scope in enumerate(scopes):
        for key in ("foreground", "fontStyle"):
            found = [
                ((len(name), len(outer)), rule["settings"][key])
                for rule in theme["tokenColors"]
                for *outer, name in map(str.split, rule["scope"])
                if key in rule["settings"] and covers(name, scope) and _in(outer, scopes[:depth])
            ]
            if found:
                value = max(found, key=lambda pair: pair[0])[1]
                colour, style = (value, style) if key == "foreground" else (colour, value)
    return colour, style


def _in(names: Sequence[str], scopes: Sequence[str]) -> bool:
    """Each name covers one of the scopes, in the same order."""
    left = iter(scopes)
    return all(any(covers(name, scope) for scope in left) for name in names)


def covers(name: str, scope: str) -> bool:
    """`keyword` covers `keyword.control`, and not `keywords`."""
    return scope == name or scope.startswith(name + ".")
