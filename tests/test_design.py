"""The design: its files are copied unchanged, and the pages use them as it says."""

from __future__ import annotations

import hashlib
import re
from itertools import pairwise
from pathlib import Path

import pytest

from skein_editor import pictures
from tests.conftest import ROOT

# The SHA-256 of each file in the design, `design/iraven/`.
COPIES = {
    "docs/logo/skein-ink.svg": "6302ff295dc537a161a6198c22f0027fcbbaf45666ce5cbd3a788e5410e3f644",
    "docs/logo/skein-white.svg": "9738800e6fee06120d1aadff1bdc89f7635964e6c5f6879139b79d5260f8e41e",
    "vscode/icon/skein-web.svg": "167b2225f8b98b594d360832e8789c424e72a522fde300faea1f1038aa6b242d",
    "vscode/icon/skein-web-512.png": (
        "64f9105caa985a8b911b0ee1fe09b93e27945f563de00b8cbf9d8bda148f6d65"
    ),
}


@pytest.mark.parametrize("name", COPIES)
def test_a_file_of_the_design_is_copied_unchanged(name: str) -> None:
    assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == COPIES[name]


READMES = sorted(
    path
    for path in ROOT.rglob("README.md")
    if not any(part.startswith((".", "node_modules")) for part in path.relative_to(ROOT).parts)
)


PAGES = [ROOT / name for name in ("README.md", "vscode/README.md", "vim/README.md")]


# `README.md` is also the page on PyPI, which finds a picture only by a full address.
RAW = "https://raw.githubusercontent.com/iRavenIO/skein-editor/main/"


@pytest.mark.parametrize("path", PAGES, ids=lambda path: str(path.relative_to(ROOT)))
def test_a_page_begins_with_the_logo(path: Path) -> None:
    up = "../" * (len(path.relative_to(ROOT).parts) - 1) or RAW
    assert path.read_text(encoding="utf-8").startswith(
        "<picture>\n"
        '  <source media="(prefers-color-scheme: dark)" '
        f'srcset="{up}docs/logo/skein-white.svg">\n'
        f'  <img src="{up}docs/logo/skein-ink.svg" alt="Skein" width="168">\n'
        "</picture>\n\n"
    )


@pytest.mark.parametrize("path", PAGES, ids=lambda path: str(path.relative_to(ROOT)))
def test_a_page_says_what_it_is_and_then_shows_the_flow(path: Path) -> None:
    after = path.read_text(encoding="utf-8").split("</picture>\n\n", 1)[1]
    title, sentence, flow = after.split("\n\n", 2)
    assert title.startswith("# ") and sentence.endswith(".") and "\n" not in sentence
    assert flow.startswith(f"```skein\n{pictures.FLOW}```\n")


@pytest.mark.parametrize("path", READMES, ids=lambda path: str(path.relative_to(ROOT)))
def test_every_picture_of_a_page_has_its_words_and_is_there(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    images = re.findall(r"<img [^>]*>", text)
    assert all(re.search(r' alt="[^"]+"', image) for image in images)
    assert text.count("<picture>") == text.count("(prefers-color-scheme: dark)") == len(images)
    for name in re.findall(r'(?:src|srcset)="([^"]+)"', text):
        assert (path.parent / name.removeprefix(RAW)).is_file(), name


@pytest.mark.parametrize("path", READMES, ids=lambda path: str(path.relative_to(ROOT)))
def test_the_headings_of_a_page_are_in_order(path: Path) -> None:
    text = re.sub(r"```.*?```", "", path.read_text(encoding="utf-8"), flags=re.DOTALL)
    levels = [len(mark) for mark in re.findall(r"^(#+) ", text, re.MULTILINE)]
    assert levels[0] == 1 and levels.count(1) == 1
    assert all(after <= before + 1 for before, after in pairwise(levels))
