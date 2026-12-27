"""The texts that the editor has open, and their changes."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from urllib.request import url2pathname

from skein_editor.server.positions import Text


def path_of(uri: str) -> Path | None:
    """The file of a `file:` URI; None for any other, such as a text that has no file."""
    parts = urlsplit(uri)
    if parts.scheme != "file":
        return None
    host = f"//{parts.netloc}" if parts.netloc not in ("", "localhost") else ""
    path = url2pathname(host + parts.path)
    return Path(path) if path and "\0" not in path else None


@dataclass
class Document:
    uri: str
    path: Path | None
    text: str
    version: int | None = None

    def change(self, changes: Sequence[Any]) -> None:
        """Apply the changes of one message, in their order: all of them or none."""
        text = self.text
        for change in changes:
            new = change["text"]
            if not isinstance(new, str):
                raise TypeError("the text of a change must be a string")
            where = change.get("range")
            if where is None:
                text = new
                continue
            old = Text(text)
            start = old.offset(where["start"]["line"], where["start"]["character"])
            end = old.offset(where["end"]["line"], where["end"]["character"])
            start, end = sorted((start, end))
            text = text[:start] + new + text[end:]
        self.text = text

    def saved(self) -> bool:
        """Whether the file holds this text."""
        if self.path is None:
            return False
        try:
            held = self.path.read_bytes().decode("utf-8")
        except (OSError, UnicodeError):
            return False
        return held.splitlines() == self.text.splitlines()
