# The language server in Neovim and Helix

`skein lsp` is a language server. It gives completion, help, problems and "go to" in a `.skein` file. It speaks over its input and output, so every editor with a client for the Language Server Protocol can use it.

## Install it in your project

Nothing is on PyPI yet. Add it from GitHub to the development group of your project:

```console
uv add --dev "skein-editor @ git+https://github.com/iRavenIO/skein-editor"
uv run skein lsp --help
```

The server must run in the folder of the project, the one with `skein.toml`. To list the steps it loads the code of the project, so open only projects that you trust.

One server uses one Python: that of the project it was started in. A flow of a second project opened in the same server is checked with that Python too. Start one editor for each project.

## Neovim 0.11 or later

Copy the files for Vim first (see [vim/README.md](../vim/README.md)); they give the file type `skein` and the colours. Then add to `init.lua`:

```lua
vim.lsp.config("skein", {
  cmd = { "uv", "run", "skein", "lsp" },
  filetypes = { "skein" },
  root_markers = { "skein.toml" },
})
vim.lsp.enable("skein")
```

For completion while you type, add:

```lua
vim.api.nvim_create_autocmd("LspAttach", {
  callback = function(event)
    vim.lsp.completion.enable(true, event.data.client_id, event.buf, { autotrigger = true })
  end,
})
```

## Helix

Add to `~/.config/helix/languages.toml`:

```toml
[language-server.skein]
command = "uv"
args = ["run", "skein", "lsp"]

[[language]]
name = "skein"
scope = "source.skein"
file-types = ["skein"]
roots = ["skein.toml"]
comment-token = "#"
indent = { tab-width = 2, unit = "  " }
language-servers = ["skein"]
```

Start `hx` in the folder of the project. Helix has no colours for `.skein` files yet.

Neither setup was tried in the editor itself.
