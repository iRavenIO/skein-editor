<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/skein-white.svg">
  <img src="docs/logo/skein-ink.svg" alt="Skein" width="168">
</picture>

# skein-editor

Colours for the flows of [Skein](https://github.com/iRavenIO/Skein), the `.skein` files, in VS Code, Cursor, Vim, Neovim and JetBrains editors. And a language server, `skein lsp`, with completion, help, problems and "go to".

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

The flow needs Skein, a file `skein.toml`, which may be empty, and nothing else. [The page of the extension](vscode/README.md) shows it in colour.

The files for the editors are generated from the keywords of the installed Skein core. A test fails when they are out of date.

## What is in it

| Folder | What it holds |
|---|---|
| [src/skein_editor](src/skein_editor/README.md) | the generator |
| [grammars](grammars/README.md) | the TextMate grammar (generated) |
| [vim](vim/README.md) | the files for Vim and Neovim (generated) |
| [vscode](vscode/README.md) | the VS Code extension, with the themes "Skein Light" and "Skein Dark" (generated, but for its page and its icon) |
| [tests](tests/README.md) | the tests and their fixtures |
| [docs](docs/README.md) | what was decided, and why; the logo |

## Use it

VS Code (needs Node.js; the first run downloads the packaging tool):

```console
make vsix
code --install-extension vscode/skein-0.5.0.vsix
```

To switch on a theme of the extension, press `Cmd+K`, then `Cmd+T` (`Ctrl+K`, then `Ctrl+T` on Windows and Linux), and choose "Skein Light" or "Skein Dark".

Vim, by copying three folders:

```console
mkdir -p ~/.vim
cp -R vim/syntax vim/ftdetect vim/ftplugin ~/.vim/
```

Neovim, and plugin managers: see [vim/README.md](vim/README.md).

Cursor: `cursor --install-extension vscode/skein-0.5.0.vsix`.

JetBrains editors: run `make generate`, then open Settings > Editor > TextMate Bundles, press `+` and choose the folder `vscode/`. It was not tried.

## The language server

Nothing is on PyPI yet. In your project, add the language server from GitHub:

```console
uv add --dev "skein-editor @ git+https://github.com/iRavenIO/skein-editor"
```

The VS Code extension starts it by itself ([its page](vscode/README.md)). For Neovim and Helix see [docs/language-server.md](docs/language-server.md).

## What is coloured

- The keywords at the start of a line (`FLOW:`, `SCENARIO:`, `GIVEN`, `WHEN`, `THEN`, `RUN`, `GO to`, `RETURN`, `FAIL`) and those of the lines under a step (`AS`, `ON`, `RETRY`, `TIMEOUT`, `WITH`, `ONCE`, `REQUIRES`, `PER`), under a scenario title (`NEEDS`) and in `BACKGROUND:` (`SERVE`).
- Values such as `{ticket.text}`, and names such as `[answer]`.
- The binding in `WITH the fast model [model_fast]`, the tag in `REQUIRES a graphics card [gpu]` and the inputs in `NEEDS {item} because {reason}`, each in a colour of its kind.
- The values that a `RUN` or `GO` line gives after the name of the scenario: `GO to [Escalate] with {ticket} because "the label was not clear"`.
- `OTHERWISE`, the line that says what is done instead, in most themes in another colour than the lines under a step and at the end of a scenario. Its sentence is coloured like that of a step, with `{failure.step}`, `{failure.reason}` and `{failure.message}`. Skein reads this line from 0.10 on.
- The name of a flow and of a scenario.
- Conditions, numbers, times and sizes in the lines that have them.
- Data tables, doc strings and comments.

A word in small letters is ordinary text, as it is in the language. The forms that Skein 0.7 refuses, `@needs:gpu` and `WITH model = model_fast`, have no colour for their values.

## Change it

```console
uv sync
make generate     # write the generated files
make check        # ruff, mypy, pytest
uv run skein-editor-generate --check     # exit 1 when a generated file is out of date
uv run skein-editor-generate --take-run  # take the newest run for the pictures from the core
```

After a change of the language in the core: `uv lock --upgrade-package skein`, `make generate`, `make check`.

## Rules

- Do not edit a generated file. Change the generator and run `make generate`.
- Do not list a keyword by hand. Read it from the core. The exceptions are in [src/skein_editor](src/skein_editor/README.md#rules).
- Colour a word only where the core reads it.
- A colour value stands in the built themes and in the pictures made from them, and nowhere else. The values come from the design in the workspace.
- Nothing is published. The `.vsix` file is built on your machine.

## Not finished

- The extension with the language server was tried in VS Code on a Mac on 25 December 2026. The setups for Neovim and Helix were not tried.
- Nothing is on PyPI, and the extension is not published.
- The extension was seen in VS Code for the web (Insiders, 24 December 2026), loaded from its folder: the language is offered, and a flow has the right colours in both themes. The values that changed after that (stage 6) were seen in drawings made from the theme files, not in VS Code. The built `.vsix`, Cursor and the JetBrains editors were not tried. See [tests/README.md](tests/README.md) for what was.

License: Apache-2.0.
