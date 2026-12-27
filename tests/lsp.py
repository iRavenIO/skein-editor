"""An editor for the tests: it starts the server as a program and speaks to it in frames."""

from __future__ import annotations

import json
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

from skein_editor.server.wire import read

# `skein lsp` with shorter times, so that a test of an endless step does not take long.
PROGRAM = """
import functools, sys
from skein_editor.server import calls, checking
checking.Calls = functools.partial(calls.Calls, wait=0.05, limit={limit})
{extra}
from skein.cli import main
sys.exit(main(["lsp", "--stdio"]))
"""


def frame(body: bytes) -> bytes:
    return b"Content-Length: %d\r\n\r\n" % len(body) + body


def project(root: Path, steps: str) -> Path:
    for name in ("steps", "flows"):
        (root / name).mkdir(parents=True, exist_ok=True)
    (root / "skein.toml").write_text("")
    (root / "steps" / "s.py").write_text(steps, encoding="utf-8")
    return root


class Editor:
    def __init__(self, limit: float = 8, extra: str = "") -> None:
        self.process = subprocess.Popen(
            [sys.executable, "-P", "-c", PROGRAM.format(limit=limit, extra=extra)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        self.messages: queue.Queue[dict[str, Any] | None] = queue.Queue()
        self.seen: list[dict[str, Any]] = []
        self.left: list[dict[str, Any]] = []  # read, and not asked for yet
        self.number = 0
        threading.Thread(target=self._listen, daemon=True).start()

    def _listen(self) -> None:
        assert self.process.stdout is not None
        while (body := read(self.process.stdout)) is not None:
            self.messages.put(json.loads(body))
        self.messages.put(None)

    def write(self, data: bytes) -> None:
        assert self.process.stdin is not None
        self.process.stdin.write(data)
        self.process.stdin.flush()

    def send(self, **message: Any) -> None:
        self.write(frame(json.dumps({"jsonrpc": "2.0", **message}).encode()))

    def notify(self, method: str, **params: Any) -> None:
        self.send(method=method, params=params)

    def wait(self, wanted: Any, timeout: float = 30) -> dict[str, Any]:
        """The first message, not yet taken, that `wanted` accepts."""
        for number, kept in enumerate(self.left):
            if wanted(kept):
                return self.left.pop(number)
        end = time.monotonic() + timeout
        while True:
            message = self.messages.get(timeout=max(0.01, end - time.monotonic()))
            assert message is not None, f"the server ended; seen: {self.seen}"
            self.seen.append(message)
            if wanted(message):
                return message
            self.left.append(message)

    def request(self, method: str, params: Any = None) -> dict[str, Any]:
        self.number += 1
        number = self.number
        self.send(id=number, method=method, params=params)
        return self.wait(lambda m: m.get("id") == number)

    def start(self) -> Editor:
        self.request("initialize", {})
        self.notify("initialized")
        return self

    def open(self, path: Path, text: str) -> str:
        uri = path.as_uri()
        item = {"uri": uri, "languageId": "skein", "version": 1, "text": text}
        self.notify("textDocument/didOpen", textDocument=item)
        return uri

    def change(self, uri: str, text: str, version: int) -> None:
        self.notify(
            "textDocument/didChange",
            textDocument={"uri": uri, "version": version},
            contentChanges=[{"text": text}],
        )

    def problems(self, uri: str, version: int | None = None) -> list[dict[str, Any]]:
        def wanted(message: dict[str, Any]) -> bool:
            params = message.get("params", {})
            return (
                message.get("method") == "textDocument/publishDiagnostics"
                and params["uri"] == uri
                and (version is None or params.get("version") == version)
            )

        found: list[dict[str, Any]] = self.wait(wanted)["params"]["diagnostics"]
        return found

    def message(self) -> str:
        shown = self.wait(lambda m: m.get("method") == "window/showMessage")
        return str(shown["params"]["message"])

    def end(self) -> int:
        """`shutdown` and `exit`, as an editor ends; the exit status."""
        self.request("shutdown")
        self.notify("exit")
        return self.process.wait(20)

    def kill(self) -> None:
        if self.process.poll() is None:
            self.process.kill()
            self.process.wait()
