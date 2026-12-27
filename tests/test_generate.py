"""The committed files are the generated ones, and `--check` finds one that is not."""

from __future__ import annotations

from pathlib import Path

import pytest

from skein_editor import generate
from tests.conftest import ROOT


@pytest.mark.parametrize("name", sorted(generate.files()))
def test_the_committed_file_is_the_generated_one(name: str) -> None:
    text = (ROOT / name).read_bytes().decode("utf-8")
    assert text == generate.files()[name], "run: make generate"


def test_check_finds_a_changed_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "pyproject.toml").touch()
    root = ["--root", str(tmp_path)]
    assert generate.main([*root, "--check"]) == 1
    assert not (tmp_path / "grammars").exists()
    assert generate.main(root) == 0
    assert generate.main([*root, "--check"]) == 0
    changed = tmp_path / "vim" / "syntax" / "skein.vim"
    changed.write_text(changed.read_text() + "\n")
    capsys.readouterr()
    assert generate.main([*root, "--check"]) == 1
    assert capsys.readouterr().err.startswith("vim/syntax/skein.vim is out of date")


def test_a_folder_that_is_not_the_repository_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        generate.main(["--root", str(tmp_path)])
    assert list(tmp_path.iterdir()) == []
