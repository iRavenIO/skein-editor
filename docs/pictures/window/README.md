# window

The window of an editor in Skein Light and Skein Dark. The files are generated: change `src/skein_editor/windows.py` or the themes, not the files.

| Files | What they show |
|---|---|
| `window-light.svg`, `window-dark.svg` | folders, tabs, a flow with the line of the cursor, a run in the terminal, the status bar and the lines between the parts |
| `commands-light.svg`, `commands-dark.svg` | the command list with the word `theme` typed |
| `states-light.svg`, `states-dark.svg` | selected text, found words, a row under the pointer, a row and a field with the focus, a field at rest, an error with its hint, a count beside the file, a marked line and suggestions |

## Use

```console
uv run skein-editor-generate                 # writes them again with the other generated files
uv run pytest tests/test_windows.py -q       # tests them
```

Open a file in a browser to see it. It loads nothing, so the letters are those of your computer.

## Rules

- Every colour comes from the built theme, by the name VS Code gives it.
- It is a drawing and not VS Code. `states` shows at once what an editor shows one after the other.
- The output in the terminal is read from `src/skein_editor/run-80.ansi`, a copy of `run-80.ansi` of the core. `uv run skein-editor-generate --take-run` takes the newest one from a clone of Skein in the folder `Core` beside this repository. A new picture in the core changes nothing here until then.
- The problem and the suggestions are those of `skein lsp`, which the extension runs in a trusted workspace. It gives problems for open flows only.

## Not finished

- The themes were not looked at in a running VS Code after the last change.
