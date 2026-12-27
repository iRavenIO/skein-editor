"""Shared by the tests: the fixtures, the grammar and the core's parser."""

from __future__ import annotations

from pathlib import Path

import pytest

from skein_editor.language import Spec, language_spec

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = sorted((ROOT / "tests" / "fixtures").glob("*.skein"))


@pytest.fixture(scope="session")
def spec() -> Spec:
    return language_spec()
