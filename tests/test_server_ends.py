"""What the server leaves behind, and what it asks the editor to watch (LS6)."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from tests.lsp import Editor, project

FOREVER = """import os
import pathlib

pathlib.Path(__file__).with_name("pid").write_text(str(os.getpid()))
while True:
    pass
"""


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


@pytest.mark.skipif(os.name == "nt", reason="signals a process to see that it is there")
def test_a_call_does_not_live_on_when_the_server_is_ended_hard(tmp_path: Path) -> None:
    root = project(tmp_path / "p", FOREVER)
    path = root / "flows" / "f.skein"
    path.write_text("FLOW: f\n")
    note = root / "steps" / "pid"
    editor = Editor(limit=60)
    try:
        editor.start()
        editor.open(path, "FLOW: f\n")
        end = time.monotonic() + 20
        while not (note.is_file() and note.read_text()):
            assert time.monotonic() < end, "the core was not started"
            time.sleep(0.05)
        editor.process.kill()
        editor.process.wait()
        pid = int(note.read_text())
        end = time.monotonic() + 5
        while alive(pid):
            assert time.monotonic() < end, "the call of the core lives on"
            time.sleep(0.05)
    finally:
        editor.kill()
        if note.is_file() and note.read_text() and alive(int(note.read_text())):
            os.kill(int(note.read_text()), 9)


def test_the_editor_is_asked_to_watch_the_files_of_the_project(tmp_path: Path) -> None:
    editor = Editor()
    try:
        can = {"workspace": {"didChangeWatchedFiles": {"dynamicRegistration": True}}}
        editor.request("initialize", {"capabilities": can})
        editor.notify("initialized")
        asked = editor.wait(lambda m: m.get("method") == "client/registerCapability")
        (registration,) = asked["params"]["registrations"]
        assert registration["method"] == "workspace/didChangeWatchedFiles"
        watchers = registration["registerOptions"]["watchers"]
        assert [w["globPattern"] for w in watchers] == ["**/*.py", "**/skein.toml", "**/uv.lock"]
        editor.send(id=asked["id"], result=None)
        assert editor.end() == 0
    finally:
        editor.kill()


def test_an_editor_that_cannot_watch_is_not_asked() -> None:
    editor = Editor()
    try:
        editor.start()
        assert editor.end() == 0
        assert not [m for m in editor.seen if m.get("method") == "client/registerCapability"]
    finally:
        editor.kill()
