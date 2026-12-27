"""The JSON files of the VS Code extension."""

from __future__ import annotations

import json
import re

from skein_editor import __version__, themes


def extension_version(version: str = __version__) -> str:
    """VS Code takes three numbers only: `0.1.0.dev0` is `0.1.0`."""
    found = re.match(r"\d+\.\d+\.\d+", version)
    if found is None:
        raise ValueError(f"{version!r} does not start with three numbers")
    return found[0]


def package() -> str:
    """`package.json`."""
    return _json(
        {
            "name": "skein",
            "displayName": "Skein",
            "description": "Completion, help, problems and colours for Skein flows (.skein)",
            "keywords": ["skein", "flow", "workflow", "pipeline", "syntax highlighting"],
            "icon": "icon/skein-web-512.png",
            "version": extension_version(),
            "publisher": "iravenio",
            "license": "Apache-2.0",
            "engines": {"vscode": "^1.82.0"},
            "categories": ["Programming Languages", "Themes"],
            "main": "./dist/extension.js",
            "activationEvents": ["onLanguage:skein"],
            "capabilities": {
                "untrustedWorkspaces": {
                    "supported": "limited",
                    "description": "In a workspace that is not trusted there are colours only. "
                    "Completion and problems load the code of the project.",
                },
                "virtualWorkspaces": False,
            },
            "scripts": {"build": "node build.js"},
            "dependencies": {"vscode-languageclient": "9.0.1"},
            "devDependencies": {"esbuild": "0.28.2"},
            "contributes": {
                "languages": [
                    {
                        "id": "skein",
                        "aliases": ["Skein"],
                        "extensions": [".skein"],
                        "configuration": "./language-configuration.json",
                    }
                ],
                "grammars": [
                    {
                        "language": "skein",
                        "scopeName": "source.skein",
                        "path": "./syntaxes/skein.tmLanguage.json",
                    }
                ],
                # Offered, not switched on: there is no setting for the theme below.
                "themes": [
                    {
                        "label": label,
                        "uiTheme": {"light": "vs", "dark": "vs-dark"}[kind],
                        "path": "./" + themes.path(kind).removeprefix("vscode/"),
                    }
                    for kind, label in themes.LABELS.items()
                ],
                "configuration": {
                    "title": "Skein",
                    "properties": {
                        "skein.command": {
                            "type": "array",
                            "items": {"type": "string"},
                            "default": ["uv", "run", "skein"],
                            "scope": "machine",
                            "description": "The words of the command that runs Skein in the "
                            "project. The extension adds lsp. No shell is used.",
                        }
                    },
                },
                "configurationDefaults": {
                    "[skein]": {"editor.tabSize": 2, "editor.insertSpaces": True}
                },
            },
        }
    )


def language_configuration(fence: str) -> str:
    """`language-configuration.json`."""
    pairs = [["{", "}"], ["[", "]"]]
    return _json(
        {
            "comments": {"lineComment": "#"},
            "brackets": pairs,
            "autoClosingPairs": [
                *({"open": start, "close": end} for start, end in pairs),
                {"open": '"', "close": '"', "notIn": ["string", "comment"]},
                {"open": fence, "close": fence, "notIn": ["string", "comment"]},
            ],
            "surroundingPairs": [*pairs, ['"', '"']],
        }
    )


def packed_page(readme: str) -> str:
    """The page that goes into the `.vsix`: `vscode/README.md` with the words of a picture in
    its place, and without the logo, which VS Code shows as the icon. VS Code takes no SVG
    there, and finds a picture only by an address on the web."""
    page = re.sub(r"\A<picture>.*?</picture>\n\n", "", readme, flags=re.DOTALL)
    return re.sub(r'<picture>.*?alt="([^"]*)".*?</picture>', r"\1", page, flags=re.DOTALL)


def _json(value: object) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"
