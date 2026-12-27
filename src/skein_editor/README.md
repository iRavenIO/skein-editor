# src/skein_editor

The generator. It reads the language from the installed Skein core and writes the files of `grammars/`, `vim/` and `vscode/`.

| File | What it does |
|---|---|
| `language.py` | `language_spec()`: the keywords, sub-lines, signs and units, read from the core |
| `textmate.py` | the TextMate grammar |
| `vim.py` | the syntax, file type and settings for Vim |
| `themes.py` | the themes "Skein Light" and "Skein Dark": which token of the design colours which word and which part of the window |
| `pictures.py` | the two pictures of a flow for the page of the extension, made from the grammar and the themes |
| `windows.py` | the pictures of the window of an editor in both themes, for the review of the design |
| `tokenizer.py` | a small TextMate engine: it finds the scopes of each word, for the pictures and the tests |
| `vscode.py` | `package.json` and the language configuration for VS Code, and the page that is packed with the extension |
| `generate.py` | the command `skein-editor-generate` |
| `py.typed` | says that the package has types |

## Use

```console
uv run skein-editor-generate             # write what changed
uv run skein-editor-generate --check     # write nothing; exit 1 when a file is out of date
```

## Rules

- `language.py` holds no list of keywords. Two things are written there, because the core has no data for them: the word `FAILURES`, and that `REQUIRES` may stand beside the description of a flow. Tests check both with the core's parser.
- `textmate.py` and `vim.py` follow the same rules. Change both together.
- `themes.py` holds no colour value. The values come from `design/iraven/tokens/tokens.json` in the workspace, the folder that holds this repository. Where there is no such file, the committed themes stay as they are.
- `windows.py` holds no output of `skein run`. It reads `run-80.ansi`, a copy of the file that the core keeps in the workspace, `Core/tasks/pictures/design/after/run-80.ansi`. The first line of the copy names that file. `uv run skein-editor-generate --take-run` copies it again. Do not edit the copy.
- A new keyword of the core is coloured without a change here. A new value after a keyword needs a pattern in both files.

## Test

```console
uv run pytest tests/test_language.py tests/test_generate.py -q
```

## Not finished

`language.py` reads private names of the core (`_RETRY`, `_CAP`, `_COMPARE`, `_UNITS`, `_SIZE_UNITS`). When the core renames one, the generator stops with an error.

## The language server

`server/` is `skein lsp`: the Language Server Protocol over input and output, for editors. It is a command of the core, so a project that has `skein-editor` starts it with `uv run skein lsp`.

| Module | What it does |
|---|---|
| `wire`, `server` | the frames, the messages and the life of the server |
| `documents`, `positions` | the open texts; positions in UTF-16 units and in the characters of the core |
| `calls`, `checking`, `problems` | the core as programs of their own, and what `skein check` says |
| `context` | what stands at a position of a flow, also of one that is half written |
| `completion`, `help` | what is offered and what is explained there, and "go to" |

The server never loads a step itself. Each call of the core is a process that a newer call ends, with its children. It also ends itself when the server is gone.
