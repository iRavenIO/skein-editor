# Questions

Answers about skein-editor. The server answers below come from `skein lsp`, run by a small test client, not by an editor; `...` marks what was left out.

- [How do I get colours in VS Code or Cursor?](#how-do-i-get-colours-in-vs-code-or-cursor)
- [How do I get colours in Vim or Neovim?](#how-do-i-get-colours-in-vim-or-neovim)
- [Why has my flow no colours in Vim?](#why-has-my-flow-no-colours-in-vim)
- [How do I get completion and problems?](#how-do-i-get-completion-and-problems)
- [Does it work in Neovim, Helix or JetBrains editors?](#does-it-work-in-neovim-helix-or-jetbrains-editors)
- [Which problems does it show while I type?](#which-problems-does-it-show-while-i-type)
- [What can completion offer me?](#what-can-completion-offer-me)
- [Where is the Python of this line?](#where-is-the-python-of-this-line)
- [Why does it say that my file "is in no project"?](#why-does-it-say-that-my-file-is-in-no-project)
- [Why does it say that `skein list` took more than 10 seconds?](#why-does-it-say-that-skein-list-took-more-than-10-seconds)
- [Why does `skein lsp` not start?](#why-does-skein-lsp-not-start)
- [Is it safe to open any project?](#is-it-safe-to-open-any-project)
- [Can one editor window hold two projects?](#can-one-editor-window-hold-two-projects)

## How do I get colours in VS Code or Cursor?

Build the extension from a clone and install the file; it is not on the Marketplace.

```console
git clone https://github.com/iRavenIO/skein-editor
cd skein-editor
make vsix
code --install-extension vscode/skein-0.5.1.vsix     # or: cursor --install-extension …
```

It needs Node.js, and the first run needs the network.

More: [the extension](../vscode/README.md#install)

## How do I get colours in Vim or Neovim?

Copy three folders of the clone into the folder of your editor.

```console
mkdir -p ~/.vim                  # Neovim: ~/.config/nvim
cp -R vim/syntax vim/ftdetect vim/ftplugin ~/.vim/
```

More: [Vim and Neovim](../vim/README.md#use)

## Why has my flow no colours in Vim?

Check that Vim knows the file type and that `filetype plugin on` and `syntax on` are set.

```vim
:set filetype?
```

```text
  filetype=skein
```

An empty value means that the folders are not on the runtime path.

More: [Vim and Neovim](../vim/README.md#use)

## How do I get completion and problems?

Add the language server to the project; the VS Code extension then starts it with `uv run skein lsp`.

```console
uv add --dev skein-editor      # or: pip install skein-editor
```

The core is `skein-core`: `uv add skein-core` or `pip install skein-core`.

More: [the language server](../docs/language-server.md)

## Does it work in Neovim, Helix or JetBrains editors?

Neovim and Helix have a setup for the server, and JetBrains editors can load the colours as a TextMate bundle, but none of the three setups was tried in the editor. Helix has no colours for `.skein` files.

More: [Neovim and Helix](../docs/language-server.md)

## Which problems does it show while I type?

Those of `skein check`, before the file is saved. For the line `THEN gret {input.name}`:

```text
line 3 P002 no THEN step matches 'gret {input.name}'
Closest patterns: greet {name}; pick {value}
```

More: [what it does](../README.md#what-it-does)

## What can completion offer me?

The keywords, the sentences of your steps, scenario names, and inside `{` the names that the line can read.

```skein
FLOW: Greet

  THEN greet {input.name}
    AS [first]
  THEN greet {
```

At the end of the last line the server offers:

```text
first.greeting
input.name
```

More: [what it does](../README.md#what-it-does)

## Where is the Python of this line?

Use "go to definition" on the line; "help" on it shows the step's description, parameters and outputs.

For `THEN greet {input.name}` the server answers with the place of the step:

```text
.../steps/s.py, line 4
```

More: [what it does](../README.md#what-it-does)

## Why does it say that my file "is in no project"?

No folder above the file has a `skein.toml`; open the folder of the project, or make that file.

```text
Skein: a.skein is in no project: no folder above it has skein.toml. Only its colours and keywords work.
```

More: [faults](../README.md#faults)

## Why does it say that `skein list` took more than 10 seconds?

A step file does not come to an end when it is imported, for example a call that waits at the top of the module.

```text
Skein: `skein list` took more than 10 seconds in .../slow and was ended. A step file may not come to an end.
```

Move that work into the step.

More: [faults](../README.md#faults)

## Why does `skein lsp` not start?

`skein lsp` comes with the package `skein-editor`, so it must be installed in the project whose `skein` you run. Without it:

```text
$ skein lsp
skein: error: argument command: invalid choice: 'lsp' (choose from run, resume, ...)
  Only the words in the brackets have a meaning here.
  See what it takes: skein --help
```

From VS Code started from the Dock, `uv` may not be found: put its full path into the setting `skein.command`.

```json
"skein.command": ["/opt/homebrew/bin/uv", "run", "skein"]
```

More: [completion, help and problems](../vscode/README.md#completion-help-and-problems)

## Is it safe to open any project?

No: to list the steps the server imports the Python of the project. Open only projects that you trust; in a workspace that VS Code does not trust you get colours only.

More: [limits](../README.md#limits)

## Can one editor window hold two projects?

VS Code runs one server for each project of a workspace. Another editor that keeps one server checks every flow with the Python of one project: start one editor for each project there.

More: [the language server](../docs/language-server.md)
