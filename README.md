<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/iRavenIO/skein-editor/main/docs/logo/skein-white.svg">
  <img src="https://raw.githubusercontent.com/iRavenIO/skein-editor/main/docs/logo/skein-ink.svg" alt="Skein" width="168">
</picture>

# skein-editor

Colours for the `.skein` files of [Skein](https://github.com/iRavenIO/Skein), a Python library that turns plain sentences into an AI workflow with models, tools and people in it. They work in VS Code, Cursor, Vim, Neovim and JetBrains editors. There is also a language server, `skein lsp`, with completion, help, problems and "go to".

```skein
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
```

```text
$ skein run flows/greet.skein --input guest=Mira
flows/greet.skein  1 scenario, 1 line

ok       line 4  pick {input.guest}                                        1.1 s

passed   1 line in 1.1 s
         returned value: "Mira"
         see it with: skein show 20261224-210419-3999
```

The flow needs Skein, a file `skein.toml`, which may be empty, and nothing else. [The page of the extension](https://github.com/iRavenIO/skein-editor/blob/main/vscode/README.md) shows it in colour.

## Install

The language server goes into the development group of your project:

```console
uv add --dev skein-editor
```

or `pip install skein-editor`. It needs Python 3.11 or later and `skein-core` 0.10 or later.

The colour files are in the repository, not in the Python package. Clone it for them:

```console
git clone https://github.com/iRavenIO/skein-editor
cd skein-editor
```

VS Code and Cursor (needs Node.js; the first run downloads the packaging tool):

```console
make vsix
code --install-extension vscode/skein-0.5.1.vsix     # or: cursor --install-extension …
```

Vim:

```console
mkdir -p ~/.vim
cp -R vim/syntax vim/ftdetect vim/ftplugin ~/.vim/
```

Neovim and plugin managers: [vim/README.md](https://github.com/iRavenIO/skein-editor/blob/main/vim/README.md). JetBrains editors: open Settings > Editor > TextMate Bundles, press `+` and choose the folder `vscode/`; this was not tried.

## Settings

| Where | Setting | Meaning | Default |
|---|---|---|---|
| `skein lsp` | `--stdio` | speak over input and output, which is the only way there is | on |
| VS Code | `skein.command` | the words of the command that runs Skein; the extension adds `lsp` | `["uv", "run", "skein"]` |

To switch on a theme of the extension, press `Cmd+K`, then `Cmd+T` (`Ctrl+K`, then `Ctrl+T` on Windows and Linux), and choose "Skein Light" or "Skein Dark". The setup of the server for Neovim and Helix is in [docs/language-server.md](https://github.com/iRavenIO/skein-editor/blob/main/docs/language-server.md).

## What it does

`skein lsp` is a language server:

| Feature | What you get |
|---|---|
| completion | the keywords that may stand on a line, the sentences of your steps, the names inside `{` and the scenarios behind `RUN` and `GO` |
| help | on a keyword, a sentence and a name in braces |
| problems | what `skein check` says, while you type |
| go to | the Python of a step, or a scenario |

The colours:

- The keywords at the start of a line (`FLOW:`, `SCENARIO:`, `GIVEN`, `WHEN`, `THEN`, `RUN`, `GO to`, `RETURN`, `FAIL`), those of the lines under a step (`AS`, `ON`, `RETRY`, `TIMEOUT`, `WITH`, `ONCE`, `REQUIRES`, `PER`), under a scenario title (`NEEDS`) and in `BACKGROUND:` (`SERVE`).
- Values such as `{ticket.text}`, and names such as `[answer]`.
- The binding in `WITH`, the tag in `REQUIRES` and the inputs in `NEEDS`, each in a colour of its kind.
- The values that a `RUN` or `GO` line gives after the name of the scenario.
- `OTHERWISE`, in most themes in another colour than the lines under a step.
- The name of a flow and of a scenario.
- Conditions, numbers, times and sizes in the lines that have them.
- Data tables, doc strings and comments.

A word in small letters is ordinary text, as it is in the language.

## Limits

- The server loads the code of the project to list its steps. Open only projects that you trust.
- One server uses the Python of one project. Start one editor for each project.
- The grammar reports no mistakes: a line in a wrong place is coloured like one in the right place.
- The extension is not on the VS Code Marketplace; `make vsix` builds it on your machine.
- The server was tried in VS Code on a Mac. The setups for Neovim and Helix, the built `.vsix`, Cursor and JetBrains editors were not tried.

## Faults

| Message or sign | What to do |
|---|---|
| `skein lsp` is not a command | add `skein-editor` to the project that you run `skein` in |
| "is in no project: no folder above it has skein.toml" | open the folder of the project, or make a `skein.toml`; colours and keywords work without it |
| "took more than 10 seconds … and was ended" | a step file does not come to an end when it is imported |
| "the core of … is too old for problems while you type" | `uv lock --upgrade-package skein-core`, then `uv sync` |
| VS Code says that completion and problems are off | add `skein-editor` to the project, or set `skein.command` to the full path of `uv` |

## Change it

In a clone:

```console
uv sync
make generate     # write the generated files
make check        # ruff, mypy, pytest
uv run skein-editor-generate --check     # exit 1 when a generated file is out of date
uv run skein-editor-generate --take-run  # copy the run in the pictures from a clone of Skein beside this one
```

The files for the editors are generated from the keywords of the installed Skein core, and a test fails when they are out of date. After a change of the language: `uv lock --upgrade-package skein-core`, `make generate`, `make check`.

- Do not edit a generated file. Change the generator and run `make generate`.
- Do not list a keyword by hand. Read it from the core ([exceptions](https://github.com/iRavenIO/skein-editor/blob/main/src/skein_editor/README.md#rules)).
- Colour a word only where the core reads it.

## What is in the repository

| Folder | What it holds |
|---|---|
| [src/skein_editor](https://github.com/iRavenIO/skein-editor/blob/main/src/skein_editor/README.md) | the generator and the language server |
| [grammars](https://github.com/iRavenIO/skein-editor/blob/main/grammars/README.md) | the TextMate grammar (generated) |
| [vim](https://github.com/iRavenIO/skein-editor/blob/main/vim/README.md) | the files for Vim and Neovim (generated) |
| [vscode](https://github.com/iRavenIO/skein-editor/blob/main/vscode/README.md) | the VS Code extension and its two themes |
| [tests](https://github.com/iRavenIO/skein-editor/blob/main/tests/README.md) | the tests and their fixtures |
| [docs](https://github.com/iRavenIO/skein-editor/blob/main/docs/README.md) | the language server in other editors, the decisions, the logo |

Short answers to common problems: [the questions of the wiki](https://github.com/iRavenIO/skein-editor/blob/main/wiki/Questions.md).

License: Apache-2.0.

The iRaven raven mark was drawn for iRaven. © iRaven. It is not covered by the Apache licence of the code.
