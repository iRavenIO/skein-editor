<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../docs/logo/skein-white.svg">
  <img src="../docs/logo/skein-ink.svg" alt="Skein" width="168">
</picture>

# Skein for VS Code

This extension colours the words of a flow, a `.skein` file, in VS Code and Cursor.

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

With the themes of this extension, the flow looks like this in the editor:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/flow-dark.svg">
  <img src="images/flow-light.svg" alt="The flow Greet a guest in colour, with numbered lines. The keywords and the names of the flow and its scenario are bold, the names in brackets are violet, the values are the colour of sand and the comment is pale." width="445">
</picture>

The colours work with every theme. The extension also closes brackets and doc strings, comments lines with `#` and indents with two spaces.

## Completion, help and problems

In a trusted workspace the extension runs `uv run skein lsp` in the folder of your project. You get completion, help on a word, the problems of `skein check` while you type, and "go to" for steps and scenarios.

Nothing is on PyPI yet. In your project, add the language server from GitHub:

```console
uv add --dev "skein-editor @ git+https://github.com/iRavenIO/skein-editor"
```

- The setting `skein.command` replaces `uv run skein`. It is a list of words, for example `["/opt/venv/bin/skein"]`. It is read from your own settings, not from those of a workspace. No shell is used.
- In a workspace that is not trusted there are colours only, because the server loads the code of the project.
- If the server does not start, a message says what to do and offers "Try again". It is also tried again when `uv.lock` or `pyproject.toml` changes. A server that ends is restarted at most 3 times in 3 minutes.
- Each project of a workspace has its own server, so each uses its own Python.
- `uv` may not be found when the app is started from the Dock, which does not read the path of your shell. Put the full path into `skein.command`, for example `["/opt/homebrew/bin/uv", "run", "skein"]`.
- Cursor has workspace trust off by default, so there the server starts in every folder and loads its code. To turn trust on, set `"security.workspace.trust.enabled": true`.
- Problems while you type need Skein from main, 25 December 2026 or later: `uv lock --upgrade-package skein`, then `uv sync`.

## Switch the themes on

The extension brings two themes, **Skein Light** and **Skein Dark**. Your own theme stays until you choose one of them:

1. Press `Cmd+K`, then `Cmd+T`. On Windows and Linux: `Ctrl+K`, then `Ctrl+T`.
2. Type `Skein`, choose a theme with the arrow keys and press `Enter`.

To follow the light and dark setting of your system, add this to your settings:

```json
"window.autoDetectColorScheme": true,
"workbench.preferredLightColorTheme": "Skein Light",
"workbench.preferredDarkColorTheme": "Skein Dark"
```

## Install

The extension is not published. Build it in the root of the repository. This needs Node.js, and the first run needs the network:

```console
make vsix
code --install-extension vscode/skein-0.5.0.vsix
```

For Cursor, use `cursor --install-extension` with the same file.

## Files

| File | What it is |
|---|---|
| `extension.js` | starts the language server |
| `build.js` | puts `extension.js` and what it needs into `dist/extension.js` |
| `package-lock.json` | the exact versions of the packages |
| `THIRD_PARTY_LICENSES.txt` | the licences of what is in `dist/extension.js` (written by `build.js`) |
| `package.json` | the extension: its name, its icon and what it offers (generated) |
| `language-configuration.json` | comments, brackets and closing pairs (generated) |
| `syntaxes/skein.tmLanguage.json` | a copy of the grammar (generated) |
| `themes/` | the themes "Skein Light" and "Skein Dark" (generated) |
| `images/` | the pictures of this page, made from the themes and the grammar (generated) |
| `icon/` | the icon, copied unchanged from the design: the PNG that VS Code shows, and its drawing |
| `.vscodeignore` | the files that stay out of the package |
| `LICENSE` | Apache-2.0, a copy of the one in the root |

## Rules

- Do not edit the generated files. Change `src/skein_editor/` and run `make generate`.
- The version is the first three numbers of the Python package's version.
- The package holds this page with words in place of its pictures: VS Code takes no SVG in the page of an extension.

## Test

```console
uv run pytest tests/test_vscode.py tests/test_themes.py tests/test_pictures.py -q
SKEIN_EDITOR_NETWORK=1 uv run pytest tests/test_vscode.py -q     # also builds the .vsix file
```

## Not finished

- The extension and its themes were seen in VS Code for the web (24 December 2026), loaded from the folder. The built `.vsix` was not installed in the desktop VS Code or in Cursor.
