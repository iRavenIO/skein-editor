# Changelog

The first public tag of this repository is `0.5.0`. The tags of older versions are in the private repository where the work began.

## 0.5.0 (24 December 2026)

The generator needs Skein 0.10, whose package is called `skein-core`.

### Added

- `skein lsp`, a language server: it takes the texts of an editor over the Language Server Protocol. (LS2)
- The server shows what `skein check` says while you type, before the file is saved. It needs a core with `skein check --text`. (LS3)
- Completion: the keywords that may stand on a line, the sentences of your steps, the names inside `{` and the scenarios behind `RUN` and `GO`. (LS4)
- Help on a keyword, a sentence and a name in braces, and "go to" for steps and scenarios. (LS5)
- The VS Code extension starts the server in a trusted workspace. It has the setting `skein.command`. It needs VS Code 1.82. (LS6)
- The extension has the icon of Skein, and keywords for the search. (E4.2)
- Two colour themes, "Skein Light" and "Skein Dark". The extension offers them and does not switch them on. Every surface is a step of one green family, and only the main button is orange. Every word of a flow has a contrast of at least 4.5 to 1 on the editor, also when it is selected or found. A chosen row, selected text and the line of the cursor can be seen in both themes, and one quiet line parts the panel, the side bar, the tabs and the status bar. The focus has the colour of a link, and a field at rest has a soft line. A found word has a quieter ground of the same colour as selected text, and the current one has a line. (E4.4, E5.2, E6.1, E6.2, E6.5, E7.1, E9.1)
- In these themes a flow has three voices: keywords in green, names in violet, and values (texts, numbers, times) in the colour of sand. (E5.2, E6.3)
- The page of the extension shows a flow in both themes and says how to switch them on. The flow has a duration, `TIMEOUT 5 s`. (E4.5, E5.3, E6.4)
- The logo of Skein on the pages of the repository, of the extension and of the files for Vim, for light and for dark. (E4.6)

### Changed

- `FLOW:`, `SCENARIO:` and `BACKGROUND:`, and the names in `[…]` and of a scenario, have a colour in every usual theme. Each has a second scope beside the old one: `keyword.control.structure.skein` around `entity.name.section.skein`, and `entity.name.function.label.skein` in `entity.name.label.skein`. No scope went away. (E4.3)
- A rule of your own for `entity.name.label.skein` that sets a colour must now name `entity.name.function.label.skein`, because the inner scope wins. (E4.3)
- `OTHERWISE` and the facts of a failure are read from the core, like every other keyword. The generated files stay the same. (ER1)
- The name after `FLOW:` is coloured like the name of a scenario, in the grammar and in Vim. Both names stand in the new scope `meta.title.skein`. No scope went away. (E5.1)
- In "Skein Light" and "Skein Dark" a word of a flow that is both selected and found can now be read, and a found word in dark is a little easier to see.

## 0.4.0

The generator needs Skein 0.9. Skein itself reads `OTHERWISE` from 0.10 on.

### Added

- The line `OTHERWISE` is coloured under a line and at the end of a scenario. It has a scope and a Vim group of its own, `keyword.control.otherwise.skein` and `skeinOtherwise`, so that a theme can set it apart. (E3.1)
- In that line, `{failure.step}`, `{failure.reason}` and `{failure.message}` are coloured, with `failure` like `input` and `run`. (E3.1)

### Changed

- `last`, as in `{last.started}`, has the colour of the other reserved names. (E3.1)

## 0.3.0

Needs Skein 0.7.

### Added

- `ONCE`, `NEEDS`, `REQUIRES` and `SERVE` have the colour of a keyword. (E2.1)
- Scopes for the marks of Skein 0.7: a `[binding]` in `WITH`, a `[tag]` in `REQUIRES`, an input `{name}` in `NEEDS`. (E2.1)
- In `RUN` and `GO`, the values after the name of the scenario are coloured: a text in quotes and a `{reference}`. (E2.1)

### Changed

- `@needs:gpu` and the values of `WITH model = model_fast` have no colour any more, because the core refuses them. (E2.1)
- In Vim, the groups `skeinSetting`, `skeinSettingSign` and `skeinTags` are gone. `skeinTag` is now the tag in `REQUIRES`. (E2.1)

## 0.2.0

Needs Skein 0.6.

### Changed

- The first keyword of a file is `FLOW:`. `FEATURE:` has no colour any more, because the core refuses it.

## 0.1.1

### Fixed

- `FEATURE:` and `SCENARIO:` stand out in Vim and Neovim. Their group was `Structure`, which the default colours of Neovim show as plain text. It is `Title` now.

## 0.1.0

The first version. It is not published: build it from this repository.

### Added

- `skein-editor-generate`: writes the highlighting files from the keywords of the installed Skein core. `--check` finds a file that is out of date. (E1.2, E1.3)
- `grammars/skein.tmLanguage.json`: a TextMate grammar for `.skein` files. (E1.3)
- `vim/`: syntax, file type and settings for Vim and Neovim. (E1.4)
- `vscode/`: a VS Code extension, built with `make vsix`. (E1.5)
