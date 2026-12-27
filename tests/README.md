# tests

| File | What it tests or holds |
|---|---|
| `test_language.py` | the spec holds every keyword of the core, also of an added kind |
| `test_generate.py` | the committed files are the generated ones; `--check` finds one that is not |
| `test_textmate.py` | the scopes of every kind of line, and texts that must stay plain |
| `test_vim.py` | the files load in Vim and Neovim and colour every character like the grammar |
| `test_vscode.py` | the JSON files and copies of the extension; `make vsix` |
| `test_themes.py` | the contrast of the words on the grounds they stand on, in both themes, with the few that stay low; a chosen thing can be seen; each colour is a token of the design; no state has a colour of a kind; orange is on the main button only; no other file has a colour value |
| `test_pictures.py` | the pictures of a flow are built again and compared; each word has the colour of the theme; the spaces and sizes are steps of the design |
| `test_windows.py` | the pictures of the window: every word and sign can be read where it stands, each state is shown, the colours come from the theme by name; the terminal shows the run of the core word for word |
| `test_design.py` | the logo and the icon are copied unchanged; every picture of a page has its words; the headings of a page are in order |
| `test_install_sources.py` | the core comes from GitHub, not from a folder |
| `test_lock_file.py` | `uv.lock` names public sources only |
| `conftest.py` | the paths and the spec that the tests share |
| `scopes.py` | writes the scopes of a flow as text: `uv run python -m tests.scopes tests/fixtures/route.skein` |
| `groups.vim` | writes the highlight group of every character to a file |
| `fixtures/constructs.skein` | every construct of the language, and texts that only look like one |
| `fixtures/support.skein` | a flow with every new form of Skein 0.7 |
| `fixtures/otherwise.skein` | the flow samples of the design of Skein 0.10, with `OTHERWISE` in every place it may stand |
| `fixtures/settled.skein` | a flow of the core's own tests with `OTHERWISE`, and the samples of the core's `docs/20-language.md` |
| `fixtures/route.skein` | a flow of the core's own tests |
| `fixtures/triage.skein` | an example of skein-steps |

## Use

```console
uv run pytest -q
SKEIN_EDITOR_NETWORK=1 uv run pytest tests/test_vscode.py -q     # also builds the .vsix file
```

## Rules

- A test reads no file outside this repository, with two exceptions: `test_themes.py` compares the themes with the tokens of the design, and `test_windows.py` compares the terminal with the run of the core. Those tests are skipped when the repository does not lie in the workspace.
- No test uses the network unless `SKEIN_EDITOR_NETWORK=1` is set.
- Every fixture is a flow that the core reads without a problem. A test checks this.
- `constructs.skein` holds every keyword except `OTHERWISE`, which is in `otherwise.skein`. Add a new one there.
- Fixtures are ASCII, because Vim counts bytes.

## Not finished

- No test starts VS Code. `src/skein_editor/tokenizer.py` stands in for its engine. On 24 December 2026 both gave the same scopes for the five fixtures; that comparison was made by hand.
- No test looks at a theme in a running editor. On 24 December 2026 both were looked at in VS Code for the web, by hand.
