"""`skein-editor-generate`: write the generated files, or check that they are up to date."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from skein_editor import pictures, textmate, themes, vim, vscode, windows
from skein_editor.language import language_spec

ROOT = Path(__file__).resolve().parents[2]


def files(root: Path = ROOT) -> dict[str, str]:
    """The path of every generated file in the repository, and its text."""
    spec = language_spec()
    grammar = textmate.grammar(spec)
    colours = _themes(root)
    return {
        "grammars/skein.tmLanguage.json": grammar,
        "vim/syntax/skein.vim": vim.syntax(spec),
        "vim/ftdetect/skein.vim": vim.ftdetect(),
        "vim/ftplugin/skein.vim": vim.ftplugin(),
        "vscode/package.json": vscode.package(),
        "vscode/language-configuration.json": vscode.language_configuration(spec.doc_fence),
        "vscode/syntaxes/skein.tmLanguage.json": grammar,
        **{themes.path(kind): text for kind, text in colours.items()},
        **{pictures.path(kind): pictures.picture(text, grammar) for kind, text in colours.items()},
        **_windows(root, colours, grammar),
    }


def _windows(root: Path, colours: dict[str, str], grammar: str) -> dict[str, str]:
    """The pictures of the window, with the run that the repository keeps."""
    run = windows.run(root if (root / windows.KEPT).is_file() else ROOT)
    return {
        windows.path(name, kind): windows.picture(name, text, grammar, run)
        for name in windows.PICTURES
        for kind, text in colours.items()
    }


def _themes(root: Path) -> dict[str, str]:
    """The themes from the tokens of the design, in the folder that holds the repository. A
    repository that stands alone has no design beside it and keeps the themes it has."""
    for place in (root, ROOT):
        tokens = place.parent / themes.TOKENS
        if tokens.is_file():
            design = json.loads(tokens.read_text(encoding="utf-8"))
            return {k: themes.theme(themes.palette(design, k), k) for k in themes.LABELS}
    kept = root if (root / themes.path("light")).is_file() else ROOT
    return {kind: (kept / themes.path(kind)).read_text("utf-8") for kind in themes.LABELS}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="skein-editor-generate", description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check", action="store_true", help="write nothing; exit 1 when a file is out of date"
    )
    mode.add_argument(
        "--take-run",
        action="store_true",
        help="first copy the run in the pictures from the core beside the repository",
    )
    parser.add_argument(
        "--root", type=Path, default=ROOT, help="the repository (default: the one of this file)"
    )
    args = parser.parse_args(argv)
    root: Path = args.root
    if not (root / "pyproject.toml").is_file():
        parser.error(f"{root} is not the skein-editor repository; give it with --root")
    if args.take_run:
        if not (root.parent / windows.RUN).is_file():
            parser.error(f"there is no {windows.RUN.as_posix()} beside {root}")
        (root / windows.KEPT).parent.mkdir(parents=True, exist_ok=True)
        windows.take_run(root)
    stale = {name: text for name, text in files(root).items() if _read(root / name) != text}
    for name, text in stale.items():
        if args.check:
            print(f"{name} is out of date; run skein-editor-generate", file=sys.stderr)
        else:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
            print(f"wrote {name}")
    return 1 if args.check and stale else 0


def _read(path: Path) -> str | None:
    return path.read_bytes().decode("utf-8") if path.is_file() else None
