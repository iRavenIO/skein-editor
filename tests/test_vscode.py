"""The VS Code extension: its JSON files, and the package when the network may be used."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import zipfile
from typing import Any

import pytest

import skein_editor
from skein_editor import pictures
from skein_editor.vscode import extension_version, packed_page
from tests.conftest import ROOT

VSCODE = ROOT / "vscode"


def read(name: str) -> dict[str, Any]:
    value: dict[str, Any] = json.loads((VSCODE / name).read_text(encoding="utf-8"))
    return value


def test_the_package_names_files_that_exist() -> None:
    package = read("package.json")
    assert (package["publisher"], package["name"]) == ("iravenio", "skein")
    assert package["license"] == "Apache-2.0"
    language = package["contributes"]["languages"][0]
    grammar = package["contributes"]["grammars"][0]
    assert language["id"] == grammar["language"] == "skein"
    assert language["extensions"] == [".skein"]
    assert (VSCODE / language["configuration"]).is_file()
    assert read(grammar["path"])["scopeName"] == grammar["scopeName"]


def test_the_icon_is_a_png_that_vs_code_takes() -> None:
    data = (VSCODE / read("package.json")["icon"]).read_bytes()
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    width, height = (int.from_bytes(data[start : start + 4]) for start in (16, 20))
    assert width == height >= 128


def test_a_search_finds_the_extension() -> None:
    package = read("package.json")
    assert {"skein", "flow", "pipeline"} <= set(package["keywords"])
    assert len(package["keywords"]) <= 30  # the most that VS Code takes


def test_the_version_is_the_one_of_the_python_package() -> None:
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert f'version = "{skein_editor.__version__}"' in pyproject
    version = read("package.json")["version"]
    assert skein_editor.__version__.startswith(version)
    assert re.fullmatch(r"\d+\.\d+\.\d+", version)
    assert extension_version("1.2.3") == extension_version("1.2.3.dev4") == "1.2.3"
    with pytest.raises(ValueError):
        extension_version("1.2")


def test_the_language_configuration() -> None:
    configuration = read("language-configuration.json")
    assert configuration["comments"] == {"lineComment": "#"}
    assert configuration["brackets"] == [["{", "}"], ["[", "]"]]
    pairs = {pair["open"]: pair["close"] for pair in configuration["autoClosingPairs"]}
    assert pairs == {"{": "}", "[": "]", '"': '"', '"""': '"""'}


def test_the_copies_are_the_same() -> None:
    grammar = "skein.tmLanguage.json"
    copy = (VSCODE / "syntaxes" / grammar).read_bytes()
    assert copy == (ROOT / "grammars" / grammar).read_bytes()
    assert (VSCODE / "LICENSE").read_bytes() == (ROOT / "LICENSE").read_bytes()


def test_the_flow_of_the_page_is_the_flow_of_its_picture() -> None:
    page = (VSCODE / "README.md").read_text(encoding="utf-8")
    assert re.findall(r"```skein\n(.*?)```", page, re.DOTALL)[0] == pictures.FLOW
    assert f'alt="{pictures.WORDS}"' in page
    for label in ("Skein Light", "Skein Dark"):
        assert label in page


def test_the_packed_page_has_no_picture_and_no_link_into_the_repository() -> None:
    # VS Code takes no SVG in the page of an extension, and the extension names no repository.
    page = (VSCODE / "README.md").read_text(encoding="utf-8")
    packed = packed_page(page)
    assert packed.startswith("# Skein")
    assert packed.count(pictures.WORDS) == 1
    assert "<picture>" in page and "<" not in re.sub(r"```.*?```|`[^`]*`", "", packed, flags=re.S)
    assert "\n\n\n" not in packed
    assert all(link.startswith("https://") for link in re.findall(r"\]\(([^)]+)\)", packed))
    kept = [line for line in page.split("</picture>\n")[1].splitlines() if line][:3]
    assert all(line in packed for line in kept)


@pytest.mark.skipif(
    os.environ.get("SKEIN_EDITOR_NETWORK") != "1",
    reason="npx downloads vsce; set SKEIN_EDITOR_NETWORK=1 to run it",
)
@pytest.mark.skipif(shutil.which("npx") is None, reason="npx (Node.js) is not on PATH")
def test_make_vsix_builds_a_file() -> None:
    path = VSCODE / f"skein-{extension_version()}.vsix"
    path.unlink(missing_ok=True)
    done = subprocess.run(["make", "vsix"], cwd=ROOT, capture_output=True, text=True, timeout=90)
    assert done.returncode == 0, done.stdout + done.stderr
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        [page] = [name for name in names if name.lower().endswith(".md")]
        text = archive.read(page).decode("utf-8")
    assert {
        "extension/package.json",
        "extension/language-configuration.json",
        "extension/syntaxes/skein.tmLanguage.json",
        "extension/themes/skein-light-color-theme.json",
        "extension/themes/skein-dark-color-theme.json",
        "extension/icon/skein-web-512.png",
    } <= names
    assert not [name for name in names if name.endswith(".svg")]
    assert text == packed_page((VSCODE / "README.md").read_text(encoding="utf-8"))
