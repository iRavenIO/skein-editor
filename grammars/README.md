# grammars

The TextMate grammar for `.skein` files.

| File | What it is |
|---|---|
| `skein.tmLanguage.json` | the grammar, scope `source.skein` (generated) |

## Use

The VS Code extension holds a copy in `vscode/syntaxes/`. Another program that reads TextMate grammars in JSON can load this file.

| In a flow | Scope |
|---|---|
| `THEN`, `RUN`, `GO` … at the start of a line | `keyword.control.skein` |
| `AS`, `ON`, `RETRY` … at the start of a line | `keyword.other.subline.skein` |
| `OTHERWISE` at the start of a line | `keyword.control.otherwise.skein` |
| `FLOW:`, `SCENARIO:` … | `keyword.control.structure.skein`, and in it `entity.name.section.skein` |
| `{ticket.issue}` | `variable.other.reference.skein` |
| `input`, `config`, `each`, `run` and `last` at the start of a reference, and `failure` in an `OTHERWISE` line | `variable.language.namespace.skein` |
| `[name]`, `[condition]`, the name of a scenario | `entity.name.label.skein`, and in it `entity.name.function.label.skein` |
| `[binding]` in a `WITH` line | `entity.name.type.binding.skein` |
| `[tag]` in a `REQUIRES` line | `entity.name.tag.skein` |
| `{name}` in a `NEEDS` line | `variable.parameter.input.skein` |
| `"text"` after the name of the scenario in a `RUN` or `GO` line | `string.quoted.double.skein` |
| a doc string | `string.unquoted.docstring.skein` |
| a table row | `markup.table.skein` |
| a comment | `comment.line.number-sign.skein` |

Two rows have two scopes, because many themes have no colour for `entity.name.section` and `entity.name.label`. A theme or a tool may use either one; the inner one wins.

To give `OTHERWISE` a look of its own in VS Code, add this to your settings. In place of `fontStyle` you can give a colour with `foreground`:

```json
"editor.tokenColorCustomizations": {
  "textMateRules": [
    {"scope": "keyword.control.otherwise.skein", "settings": {"fontStyle": "bold underline"}}
  ]
}
```

## Rules

Do not edit the file. Change `src/skein_editor/textmate.py` and run `make generate`.

## Test

```console
uv run pytest tests/test_textmate.py -q
```

## Not finished

The grammar does not report mistakes. A line in a wrong place is coloured like a line in the right place.
