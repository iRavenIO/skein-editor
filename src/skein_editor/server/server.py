"""The life of the server and its messages (LSP 3.17)."""

from __future__ import annotations

import json
import sys
import threading
from collections.abc import Callable
from importlib.metadata import version
from pathlib import Path
from typing import IO, Any

from skein_editor.server import wire
from skein_editor.server.documents import Document, path_of

MESSAGE = 1000


def shown(text: str) -> str:
    """A text for a message of the editor: it may hold words of a step file or of an
    exception, so no link can come out of it, and it is not long."""
    text = text.replace("](", "] (")
    return text if len(text) <= MESSAGE else f"{text[: MESSAGE - 3]}..."


def note(text: str) -> None:
    """A note for the person who reads the log of the server: never to the output."""
    print(f"skein lsp: {text}", file=sys.stderr, flush=True)


class Request:
    """A request that is not answered yet. It is answered once."""

    def __init__(self, server: Server, identifier: int | str) -> None:
        self._server, self.id = server, identifier

    def _answer(self, **answer: Any) -> None:
        with self._server.lock:
            if self._server.pending.pop(self.id, None) is self:
                self._server.writer.send({"id": self.id, **answer})

    def reply(self, result: Any) -> None:
        self._answer(result=result)

    def fail(self, code: int, message: str) -> None:
        self._answer(error={"code": code, "message": message})


class Events:
    """What is done when a text or a file changes, and what can be asked. This one does
    nothing."""

    def requests(self) -> dict[str, Callable[[Any, Request], None]]:
        return {}

    def capabilities(self, params: Any) -> dict[str, Any]:
        """What the editor is told that the server can; `params` are those of `initialize`."""
        return {}

    def initialized(self) -> None:
        """The editor is ready: requests of the server can be sent to it now."""

    def opened(self, document: Document) -> None: ...

    def changed(self, document: Document) -> None: ...

    def saved(self, document: Document) -> None: ...

    def closed(self, document: Document) -> None: ...

    def files_changed(self, paths: list[Path]) -> None: ...

    def stop(self) -> None: ...


class Server:
    def __init__(self, out: IO[bytes], events: Callable[[Server], Events] | None = None) -> None:
        self.writer = wire.Writer(out)
        self.lock = threading.RLock()
        self.documents: dict[str, Document] = {}
        self.pending: dict[int | str, Request] = {}
        self._initialized = False
        self._shutdown = False
        self._exit: int | None = None
        # A handler of `requests` answers its request now or later.
        self.requests: dict[str, Callable[[Any, Request], None]] = {
            "initialize": self._initialize,
            "shutdown": self._shut_down,
        }
        self.notifications: dict[str, Callable[[Any], None]] = {
            "initialized": lambda params: self.events.initialized(),
            "textDocument/didOpen": self._opened,
            "textDocument/didChange": self._changed,
            "textDocument/didClose": self._closed,
            "textDocument/didSave": self._saved,
            "workspace/didChangeWatchedFiles": self._files_changed,
            "$/cancelRequest": self._cancel,
        }
        self.events = events(self) if events else Events()
        self.requests.update(self.events.requests())

    # The messages

    def serve(self, source: IO[bytes]) -> int:
        """Read until `exit` or the end of the input. The exit status."""
        try:
            while self._exit is None:
                body = wire.read(source)
                if body is None:
                    break
                self.handle(body)
        except wire.Broken as error:
            note(str(error))
            self._error(None, wire.PARSE_ERROR, str(error))
            return 1
        finally:
            self.events.stop()
        return 0 if self._shutdown else 1

    def _error(self, identifier: int | str | None, code: int, message: str) -> None:
        self.writer.send({"id": identifier, "error": {"code": code, "message": message}})

    def handle(self, body: bytes) -> None:
        try:
            message = json.loads(body.decode("utf-8"))
        except (ValueError, RecursionError) as error:
            self._error(None, wire.PARSE_ERROR, f"not JSON: {error}")
            return
        if not isinstance(message, dict):
            self._error(None, wire.INVALID_REQUEST, "a message must be one object")
            return
        method, identifier = message.get("method"), message.get("id")
        if method is None and ("result" in message or "error" in message):
            return  # an answer of the editor
        asked = "id" in message
        valid = isinstance(identifier, int | str) and not isinstance(identifier, bool)
        if not isinstance(method, str) or (asked and not valid):
            self._error(identifier if valid else None, wire.INVALID_REQUEST, "not a request")
            return
        with self.lock:
            if asked:
                self._request(method, identifier, message.get("params"))
            else:
                self._notification(method, message.get("params"))

    def _request(self, method: str, identifier: Any, params: Any) -> None:
        if not self._initialized and method != "initialize":
            self._error(identifier, wire.NOT_INITIALIZED, "initialize comes first")
            return
        if self._shutdown:
            self._error(identifier, wire.INVALID_REQUEST, "the server is shut down")
            return
        handler = self.requests.get(method)
        if handler is None:
            self._error(identifier, wire.METHOD_NOT_FOUND, f"no method {method}")
            return
        request = self.pending[identifier] = Request(self, identifier)
        try:
            handler(params, request)
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            request.fail(wire.INVALID_PARAMS, f"{type(error).__name__}: {error}")
        except Exception as error:
            note(f"{method}: {type(error).__name__}: {error}")
            request.fail(wire.INTERNAL_ERROR, f"{type(error).__name__}: {error}")

    def _notification(self, method: str, params: Any) -> None:
        if method == "exit":
            self._exit = 0
            return
        handler = self.notifications.get(method)
        if handler is None or not self._initialized or self._shutdown:
            return
        try:
            handler(params)
        except Exception as error:  # a notification has no answer
            note(f"{method}: {type(error).__name__}: {error}")

    def _initialize(self, params: Any, request: Request) -> None:
        if self._initialized:
            request.fail(wire.INVALID_REQUEST, "initialize was already sent")
            return
        can = self.events.capabilities(params or {})
        self._initialized = True
        sync = {"openClose": True, "change": 2, "save": {}}
        request.reply(
            {
                "capabilities": {"positionEncoding": "utf-16", "textDocumentSync": sync, **can},
                "serverInfo": {"name": "skein", "version": version("skein-editor")},
            }
        )

    def _shut_down(self, params: Any, request: Request) -> None:
        for waiting in list(self.pending.values()):
            if waiting is not request:  # its call ends with the server
                waiting.fail(wire.CANCELLED, "the server is shut down")
        request.reply(None)
        self._shutdown = True

    def _cancel(self, params: Any) -> None:
        request = self.pending.get(params["id"])
        if request is not None:
            request.fail(wire.CANCELLED, "cancelled")

    # The texts

    def _opened(self, params: Any) -> None:
        item = params["textDocument"]
        uri, text = item["uri"], item["text"]
        if not isinstance(uri, str) or not isinstance(text, str):
            raise TypeError("uri and text must be strings")
        document = Document(uri, path_of(uri), text, item.get("version"))
        self.documents[uri] = document
        self.events.opened(document)

    def _changed(self, params: Any) -> None:
        item = params["textDocument"]
        document = self.documents[item["uri"]]
        document.change(params["contentChanges"])
        document.version = item.get("version")
        self.events.changed(document)

    def _saved(self, params: Any) -> None:
        self.events.saved(self.documents[params["textDocument"]["uri"]])

    def _closed(self, params: Any) -> None:
        self.events.closed(self.documents.pop(params["textDocument"]["uri"]))

    def _files_changed(self, params: Any) -> None:
        paths = [path for c in params["changes"] if (path := path_of(c["uri"])) is not None]
        self.events.files_changed(paths)
