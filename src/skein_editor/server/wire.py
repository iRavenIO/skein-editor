"""The frames of the protocol: `Content-Length`, an empty line, one JSON object."""

from __future__ import annotations

import json
import threading
from typing import IO, Any

LIMIT = 32 * 1024 * 1024
_HEADER = 8 * 1024

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603
NOT_INITIALIZED = -32002
CANCELLED = -32800


class Broken(Exception):
    """The input cannot be read on: the next frame cannot be found."""


def read(source: IO[bytes], limit: int = LIMIT) -> bytes | None:
    """The body of the next frame; None at the end of the input, also inside a frame."""
    length: int | None = None
    total = 0
    while True:
        line = source.readline(_HEADER)
        total += len(line)
        if total >= _HEADER:
            raise Broken("a header is too long")
        if not line.endswith(b"\n"):
            return None
        line = line.strip()
        if not line:
            break
        name, separator, value = line.partition(b":")
        if not separator:
            raise Broken("a header line has no colon")
        if name.strip().lower() == b"content-length":
            value = value.strip()
            if not value.isdigit() or len(value) > 18:
                raise Broken("Content-Length is not a number")
            length = int(value)
    if length is None:
        raise Broken("a message has no Content-Length")
    if length > limit:
        raise Broken(f"a message of {length} bytes is longer than {limit}")
    body = source.read(length)
    return body if len(body) == length else None


class Writer:
    """Writes one frame at a time, from any thread. Writing to an editor that is gone does
    nothing."""

    def __init__(self, out: IO[bytes]) -> None:
        self._out = out
        self._lock = threading.Lock()

    def send(self, message: dict[str, Any]) -> None:
        body = json.dumps({"jsonrpc": "2.0", **message}).encode("ascii")
        with self._lock:
            try:
                self._out.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
                self._out.flush()
            except (OSError, ValueError):
                pass
