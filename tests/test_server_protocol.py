"""The protocol of `skein lsp`: frames, the life of the server, texts and positions."""

from __future__ import annotations

import io
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from skein_editor.server import wire
from skein_editor.server.documents import Document, path_of
from skein_editor.server.positions import Text
from skein_editor.server.server import Request, Server
from tests.lsp import Editor, frame

# A letter outside the basic plane is 2 units for the protocol and 1 character for the core.
TEXT = "a\tb\U0001f600c\r\nsecond \U00010400\U00010400x\nthird\rlast"


def test_positions_in_utf16_units() -> None:
    text = Text(TEXT)
    c = TEXT.index("c")
    assert text.position(c) == {"line": 0, "character": 5}
    assert text.offset(0, 5) == c
    assert text.offset(0, 4) == c - 1, "the middle of a pair is before its letter"
    x = TEXT.index("x")
    assert text.to_core(1, 11) == (2, x - TEXT.index("second") + 1)
    assert text.of_core(2, x - TEXT.index("second") + 1) == {"line": 1, "character": 11}
    assert text.position(TEXT.index("third")) == {"line": 2, "character": 0}
    assert text.position(TEXT.index("last")) == {"line": 3, "character": 0}


def test_positions_behind_the_end() -> None:
    text = Text(TEXT)
    assert text.offset(0, 99) == TEXT.index("\r\n")
    assert text.offset(9, 0) == len(TEXT)
    assert text.of_core(1, 99) == {"line": 0, "character": 6}
    assert text.of_core(99, 1) == {"line": 3, "character": 4}
    assert text.to_core(3, 99) == (4, 5)
    assert Text("a\n").to_core(1, 0) == (2, 1)
    assert Text("").to_core(0, 0) == (1, 1)
    with pytest.raises(ValueError):
        text.offset(-1, 0)


def test_a_line_of_the_core_that_the_protocol_does_not_end() -> None:
    text = Text("one\u2028two\nthree")
    assert text.of_core(2, 1) == {"line": 0, "character": 4}
    assert text.of_core(3, 1) == {"line": 1, "character": 0}
    assert text.to_core(1, 2) == (3, 3)


def change(start: tuple[int, int], end: tuple[int, int], new: str) -> dict[str, Any]:
    first, last = ({"line": line, "character": at} for line, at in (start, end))
    return {"range": {"start": first, "end": last}, "text": new}


def test_part_and_full_changes() -> None:
    document = Document("file:///f.skein", None, TEXT)
    document.change([change((0, 3), (0, 5), "Z"), change((1, 0), (1, 6), "2nd")])
    assert document.text == "a\tbZc\r\n2nd \U00010400\U00010400x\nthird\rlast"
    document.change([{"text": "new"}, change((0, 3), (0, 3), "!")])
    assert document.text == "new!"
    with pytest.raises(KeyError):
        document.change([{"text": "lost"}, {}])
    assert document.text == "new!"


def test_the_file_of_a_uri(tmp_path: Path) -> None:
    path = tmp_path / "a flow \u00e9\u4e16.skein"
    assert path_of(path.as_uri()) == path
    assert path_of("untitled:Untitled-1") is None


def test_frames() -> None:
    assert wire.read(io.BytesIO(frame(b"{}"))) == b"{}"
    for cut in (b"", b"Content-Len", b"Content-Length: 9\r\n\r\n{}", b"Content-Length: 2\r\n"):
        assert wire.read(io.BytesIO(cut)) is None
    for broken in (
        b"Content-Type: x\r\n\r\n{}",
        b"Content-Length: many\r\n\r\n",
        b"Content-Length: -1\r\n\r\n",
        b"nonsense\r\n\r\n",
        b"X: " + b"y" * 20000,
        b"Content-Length: %d\r\n\r\n" % (wire.LIMIT + 1),
    ):
        with pytest.raises(wire.Broken):
            wire.read(io.BytesIO(broken))


class Memory:
    def __init__(self) -> None:
        self.out = io.BytesIO()
        self.server = Server(self.out)
        self.read = 0

    def send(self, **message: Any) -> list[dict[str, Any]]:
        self.server.handle(json.dumps(message).encode())
        return self.answers()

    def answers(self) -> list[dict[str, Any]]:
        self.out.seek(self.read)
        found = []
        while (body := wire.read(self.out)) is not None:
            found.append(json.loads(body))
        self.read = self.out.tell()
        return found

    def code(self, **message: Any) -> int:
        (answer,) = self.send(**message)
        return int(answer["error"]["code"])


@pytest.fixture
def memory() -> Memory:
    return Memory()


def test_before_initialize(memory: Memory) -> None:
    assert memory.code(id=1, method="shutdown") == wire.NOT_INITIALIZED
    opened = {"textDocument": {"uri": "file:///f.skein", "text": ""}}
    assert memory.send(method="textDocument/didOpen", params=opened) == []
    assert memory.server.documents == {}


def test_the_errors(memory: Memory) -> None:
    (answer,) = memory.send(id=1, method="initialize", params={})
    sync = answer["result"]["capabilities"]["textDocumentSync"]
    assert (sync["openClose"], sync["change"]) == (True, 2)

    def fails(params: Any, request: Request) -> None:
        raise RuntimeError("no")

    def reads(params: Any, request: Request) -> None:
        request.reply(params["x"])

    memory.server.requests.update(fails=fails, reads=reads, never=lambda params, request: None)
    for body, code in (
        (b"{", wire.PARSE_ERROR),
        (b"\xff", wire.PARSE_ERROR),
        (b"[" * 100000, wire.PARSE_ERROR),
        (b"[]", wire.INVALID_REQUEST),
        (b'{"id": 2}', wire.INVALID_REQUEST),
        (b'{"id": {}, "method": "reads"}', wire.INVALID_REQUEST),
    ):
        memory.server.handle(body)
        (answer,) = memory.answers()
        assert answer["error"]["code"] == code, body[:20]
    assert memory.code(id=3, method="no/such") == wire.METHOD_NOT_FOUND
    assert memory.code(id=4, method="reads", params={}) == wire.INVALID_PARAMS
    assert memory.code(id=5, method="reads") == wire.INVALID_PARAMS
    assert memory.code(id=6, method="fails") == wire.INTERNAL_ERROR
    assert memory.send(id=7, method="never") == []
    assert memory.code(method="$/cancelRequest", params={"id": 7}) == wire.CANCELLED
    assert memory.send(method="$/cancelRequest", params={"id": 7}) == []
    assert memory.send(method="no/such/notification") == []
    assert memory.send(method="textDocument/didChange", params={}) == []
    assert memory.send(id=8, result=None) == []


def test_after_shutdown(memory: Memory) -> None:
    memory.send(id=1, method="initialize")
    assert memory.send(id=2, method="shutdown")[0]["result"] is None
    assert memory.code(id=3, method="initialize") == wire.INVALID_REQUEST


@pytest.fixture
def editor() -> Iterator[Editor]:
    editor = Editor()
    yield editor
    editor.kill()


def test_the_program_ends_with_0_after_shutdown(editor: Editor) -> None:
    assert editor.start().end() == 0


def test_the_program_ends_with_1_without_shutdown(editor: Editor) -> None:
    editor.start().notify("exit")
    assert editor.process.wait(20) == 1


def test_a_message_cut_in_the_middle(editor: Editor) -> None:
    editor.start().write(b"Content-Length: 100\r\n\r\n{")
    assert editor.process.stdin is not None
    editor.process.stdin.close()
    assert editor.process.wait(20) == 1


def test_a_message_that_is_too_long(editor: Editor) -> None:
    editor.start().write(b"Content-Length: 999999999999\r\n\r\n")
    assert editor.wait(lambda m: "error" in m)["error"]["code"] == wire.PARSE_ERROR
    assert editor.process.wait(20) == 1


def test_nothing_but_frames_reaches_the_output() -> None:
    editor = Editor(
        extra="""
import os
from skein_editor.server import server
before = server.Server._initialize
def loud(self, params, request):
    print("stray")
    os.write(1, b"raw")
    os.system("echo of a child")
    before(self, params, request)
server.Server._initialize = loud
"""
    )
    try:
        assert editor.start().end() == 0
    finally:
        editor.kill()
