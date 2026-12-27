"""The pictures of a flow are the flow of the page, in the colours of the themes."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pytest
from skein.env.config import ProjectConfig
from skein.language.parser import parse
from skein.registry import Registry

from skein_editor import generate, pictures, themes
from skein_editor.tokenizer import Tokenizer
from tests.conftest import ROOT

SVG = "{http://www.w3.org/2000/svg}"


def picture(kind: str) -> ET.Element:
    return ET.parse(ROOT / pictures.path(kind)).getroot()


def theme(kind: str) -> dict[str, Any]:
    value: dict[str, Any] = json.loads((ROOT / themes.path(kind)).read_text(encoding="utf-8"))
    return value


@pytest.mark.parametrize("kind", themes.LABELS)
def test_a_picture_is_up_to_date(kind: str) -> None:
    grammar = (ROOT / "grammars" / "skein.tmLanguage.json").read_text(encoding="utf-8")
    made = pictures.picture(json.dumps(theme(kind)), grammar)
    assert (ROOT / pictures.path(kind)).read_text(encoding="utf-8") == made
    assert generate.files()[pictures.path(kind)] == made


@pytest.mark.parametrize("kind", themes.LABELS)
def test_a_picture_shows_every_word_in_its_colour(kind: str) -> None:
    grammar = json.loads((ROOT / "grammars" / "skein.tmLanguage.json").read_text(encoding="utf-8"))
    lines = [
        line for line in picture(kind).findall(f"{SVG}text") if line.get("text-anchor") is None
    ]
    flow = [line for line in pictures.FLOW.splitlines() if line]
    assert ["".join(line.itertext()) for line in lines] == [line.strip() for line in flow]
    shown = [
        (character, part.get("fill"), part.get("font-weight", ""))
        for line in lines
        for part in line
        for character in part.text or ""
        if character != " "
    ]
    expected = [
        (character, *themes.look(theme(kind), token.scopes))
        for token in Tokenizer(grammar).tokens(pictures.FLOW)
        for character in token.text
        if character != " "
    ]
    weights = {"bold": "600", "": ""}  # semibold, as in the design
    assert shown == [(character, fill, weights[style]) for character, fill, style in expected]


@pytest.mark.parametrize("kind", themes.LABELS)
def test_a_picture_has_only_colours_of_its_theme(kind: str) -> None:
    text = (ROOT / pictures.path(kind)).read_text(encoding="utf-8")
    used = set(re.findall(r"#[0-9a-fA-F]{3,8}\b", text))
    assert used <= set(re.findall(r"#[0-9a-fA-F]{3,8}\b", json.dumps(theme(kind))))


@pytest.mark.parametrize("kind", themes.LABELS)
def test_the_code_stands_on_a_card_on_the_ground(kind: str) -> None:
    root, colours = picture(kind), theme(kind)["colors"]
    ground, card = root.findall(f"{SVG}rect")
    assert ground.get("fill") == colours["panel.background"]
    assert card.get("fill") == colours["editor.background"]
    assert "stroke" not in ground.attrib and "stroke" not in card.attrib
    assert card.get("rx") == "16"
    width, height = (float(root.get(name, "")) for name in ("width", "height"))
    left, top = (float(card.get(name, "")) for name in ("x", "y"))
    assert left == top and left in (24, 32)
    assert float(card.get("width", "")) == width - 2 * left
    assert float(card.get("height", "")) == height - 2 * top
    # The first and the last line of code have the same space to the edge of the card.
    rows = [float(line.get("y", "")) for line in root.findall(f"{SVG}text")]
    above, below = min(rows) - pictures.SIZE - top, height - top - max(rows)
    assert 16 <= below <= 32 and abs(above - below) <= 4


@pytest.mark.parametrize("kind", themes.LABELS)
def test_the_lines_are_numbered(kind: str) -> None:
    numbers = [t for t in picture(kind).findall(f"{SVG}text") if t.get("text-anchor") == "end"]
    assert [t.text for t in numbers] == [str(n + 1) for n in range(len(pictures.FLOW.splitlines()))]
    assert len({t.get("x") for t in numbers}) == 1
    assert {t.get("fill") for t in numbers} == {
        theme(kind)["colors"]["editorLineNumber.foreground"]
    }


@pytest.mark.parametrize("kind", themes.LABELS)
def test_no_drawer_drops_the_space_after_a_keyword(kind: str) -> None:
    root = picture(kind)
    assert root.get("{http://www.w3.org/XML/1998/namespace}space") == "preserve"
    lines = ["".join(line.itertext()) for line in root.findall(f"{SVG}text")]
    assert "FLOW: Greet a guest" in lines and "WHEN pick {input.guest}" in lines


@pytest.mark.parametrize("kind", themes.LABELS)
def test_no_word_is_small(kind: str) -> None:
    sizes = {float(part.get("font-size", "14")) for part in picture(kind).iter()}
    assert min(sizes) >= 12 and len(sizes) <= 3


@pytest.mark.parametrize("kind", themes.LABELS)
def test_a_picture_has_its_words_and_loads_nothing(kind: str) -> None:
    root = picture(kind)
    title = root.find(f"{SVG}title")
    assert title is not None and title.text == pictures.WORDS
    assert (root.get("role"), root.get("aria-label")) == ("img", pictures.WORDS)
    text = (ROOT / pictures.path(kind)).read_text(encoding="utf-8")
    assert "href" not in text and "url(" not in text and "<style" not in text


def test_the_flow_of_the_picture_shows_every_voice() -> None:
    """A picture without a text in quotes or a duration says nothing about how a value looks."""
    grammar = json.loads((ROOT / "grammars" / "skein.tmLanguage.json").read_text(encoding="utf-8"))
    seen = " ".join(
        scope for token in Tokenizer(grammar).tokens(pictures.FLOW) for scope in token.scopes
    )
    for scope in (
        "comment.",
        "keyword.control.",
        "meta.title.",
        "variable.",
        "string.",
        "constant.numeric.",
        "keyword.other.unit.",
    ):
        assert scope in seen, scope


def test_the_core_reads_the_flow_of_the_picture() -> None:
    table = Registry(ProjectConfig(), ".").keyword_table()
    assert parse(pictures.FLOW, table)[1] == []


def test_the_flow_of_the_picture_passes_the_check(tmp_path: Path) -> None:
    (tmp_path / "skein.toml").write_text("", encoding="utf-8")
    (tmp_path / "greet.skein").write_text(pictures.FLOW, encoding="utf-8")
    command = [str(Path(sys.executable).with_name("skein")), "check", "greet.skein"]
    done = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stdout + done.stderr


def test_the_page_shows_the_picture_in_its_own_size_and_with_its_words() -> None:
    text = (ROOT / "vscode" / "README.md").read_text(encoding="utf-8")
    assert f'alt="{pictures.WORDS}"' in text
    widths = re.findall(r'flow-light\.svg" alt="[^"]*" width="(\d+)"', text)
    assert widths == [picture("light").get("width")]
