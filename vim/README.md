<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../docs/logo/skein-white.svg">
  <img src="../docs/logo/skein-ink.svg" alt="Skein" width="168">
</picture>

# Skein for Vim and Neovim

These files colour the words of a flow, a `.skein` file, in Vim and Neovim.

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

Your colour scheme gives the colours, because each kind of word is linked to a standard group:

| In the flow | Standard group |
|---|---|
| `FLOW:`, `SCENARIO:` | `Title` |
| `WHEN`, `GO`, `RETURN`, `FAIL` | `Statement` |
| `AS`, `ON`, `TIMEOUT` | `Keyword` |
| `Greet a guest`, `[guest]`, `[No guest]` | `Label` |
| `{guest.value}` | `Identifier` |
| `none`, `"nobody is there"` | `String` |
| `5` | `Number` |
| `# Say who is there, or stop.` | `Comment` |

## Files

| File | What it does |
|---|---|
| `syntax/skein.vim` | the colours (generated) |
| `ftdetect/skein.vim` | gives `*.skein` the file type `skein` (generated) |
| `ftplugin/skein.vim` | comments with `#`, and an indent of two spaces (generated) |

## Use

Run the commands in the root of this repository. Copy the three folders for Vim:

```console
mkdir -p ~/.vim
cp -R vim/syntax vim/ftdetect vim/ftplugin ~/.vim/
```

Or for Neovim:

```console
mkdir -p ~/.config/nvim
cp -R vim/syntax vim/ftdetect vim/ftplugin ~/.config/nvim/
```

With a plugin manager, use this folder as the runtime path. Write your own path to the clone:

```vim
" vim-plug
Plug '~/skein-editor', { 'rtp': 'vim' }
```

```lua
-- lazy.nvim
{ dir = "~/skein-editor/vim" }
```

Without a plugin manager, add this line before `filetype plugin on`:

```vim
set runtimepath^=~/skein-editor/vim
```

To change a colour, link its group in your own settings, for example `highlight link skeinName Special`. The line `OTHERWISE` has the group `skeinOtherwise`.

## Rules

Do not edit these files. Change `src/skein_editor/vim.py` and run `make generate`.

## Test

```console
uv run pytest tests/test_vim.py -q
```

The tests that start `vim` or `nvim` are skipped when the program is not on `PATH`.

## Not finished

- There is no indent script and no folding.
- The two plugin manager examples were not run.
