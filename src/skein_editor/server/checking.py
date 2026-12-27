"""The calls of the core for the texts that are open, and what is answered from them."""

from __future__ import annotations

import os
import time
import tomllib
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from skein_editor.server import completion, wire
from skein_editor.server import help as helping
from skein_editor.server.calls import Calls, Job, TooSlow
from skein_editor.server.documents import Document, path_of
from skein_editor.server.positions import Text
from skein_editor.server.problems import diagnostic
from skein_editor.server.server import Events, Request, Server, note, shown

PROJECT_FILE = "skein.toml"
FLOW = ".skein"
WATCHED = ("*.py", PROJECT_FILE, "uv.lock")
INFO, WARNING = 3, 2
STALE = 30.0  # seconds, without file watching


def project_of(path: Path, folders: Sequence[Path] = ()) -> Path | None:
    """The nearest folder above the file with a `skein.toml`, as the core finds it. With the
    folders of the editor, the search never goes above the one that holds the file."""
    above = list(path.parents)
    if folders:
        inside = [folder for folder in folders if path.is_relative_to(folder)]
        if not inside:
            return None
        deepest = max(inside, key=lambda folder: len(folder.parts))
        above = [parent for parent in above if parent.is_relative_to(deepest)]
    return next((p for p in above if (p / PROJECT_FILE).is_file()), None)


def flows_of(root: Path) -> Path:
    """The folder that `skein check` reads: `[skein] flows`, or `flows/`."""
    try:
        with (root / PROJECT_FILE).open("rb") as file:
            folder = tomllib.load(file).get("skein", {}).get("flows", "flows/")
        return Path(_same(root / folder))
    except (OSError, ValueError, TypeError, AttributeError):
        return Path(_same(root / "flows"))


def _same(path: Path) -> str:
    return os.path.normcase(os.path.realpath(path))


class Checker(Events):
    def __init__(self, server: Server, calls: Calls | None = None) -> None:
        self.server, self.lock = server, server.lock
        self.calls = calls or Calls()
        self.steps: dict[Path, list[dict[str, Any]]] = {}
        self._said: set[tuple[object, ...]] = set()
        self._asked: dict[object, Request] = {}
        self.snippets = False
        self.watches = False
        self.folders: list[Path] = []
        self.read_at: dict[Path, float] = {}

    def capabilities(self, params: Any) -> dict[str, Any]:
        opened = [f["uri"] for f in params.get("workspaceFolders") or []]
        opened = opened or [uri for uri in [params.get("rootUri")] if uri]
        self.folders = [path for uri in opened if (path := path_of(uri)) is not None]
        client = params.get("capabilities", {}).get("textDocument", {})
        item = client.get("completion", {}).get("completionItem", {})
        self.snippets = bool(item.get("snippetSupport"))
        workspace = params.get("capabilities", {}).get("workspace", {})
        self.watches = bool(workspace.get("didChangeWatchedFiles", {}).get("dynamicRegistration"))
        return {
            "completionProvider": {"triggerCharacters": [" ", "{", "["]},
            "hoverProvider": True,
            "definitionProvider": True,
        }

    def initialized(self) -> None:
        if not self.watches:
            return
        watchers = [{"globPattern": f"**/{name}"} for name in WATCHED]
        registration = {
            "id": "skein-files",
            "method": "workspace/didChangeWatchedFiles",
            "registerOptions": {"watchers": watchers},
        }
        self.server.writer.send(
            {
                "id": "skein-files",
                "method": "client/registerCapability",
                "params": {"registrations": [registration]},
            }
        )

    def requests(self) -> dict[str, Callable[[Any, Request], None]]:
        return {
            "textDocument/completion": self.complete,
            "textDocument/hover": self.hover,
            "textDocument/definition": self.definition,
        }

    def hover(self, params: Any, request: Request) -> None:
        document, root = self._at(params)
        steps = self.steps.get(root) if root is not None else None
        named = helping.name_at(document.text, params["position"])
        if named is None:
            request.reply(helping.hover(document.text, params["position"], steps or []))
        elif root is None or document.path is None:
            request.reply(None)
        else:
            name, where = named
            self.with_scope(
                "hover",
                root,
                document.path,
                where,
                request,
                lambda scope: helping.name_help(name, scope),
            )

    def definition(self, params: Any, request: Request) -> None:
        document, root = self._at(params)
        steps = self.steps.get(root) if root is not None else None
        position = params["position"]
        where = root or Path()
        found = helping.definition(document.text, position, steps or [], document.uri, where)
        request.reply(found)

    def _at(self, params: Any) -> tuple[Document, Path | None]:
        document = self.server.documents[params["textDocument"]["uri"]]
        return document, self._root(document)

    def with_scope(
        self,
        kind: str,
        root: Path,
        path: Path,
        where: completion.Braces,
        request: Request,
        answer: Callable[[Any], Any],
    ) -> None:
        """Reply with `answer` of what `skein scope` says there; None when it says nothing.
        A newer question of the same kind ends the older one."""
        key = (kind, root)
        if (older := self._asked.get(key)) is not None:
            older.reply(None)
        self._asked[key] = request

        def work(job: Job) -> None:
            arguments = ["scope", "--text", str(path), f"{where.line}:{where.column}"]
            try:
                found = self.ask(job, "scope", root, arguments, where.text)
                if isinstance(found, dict):
                    self.forget("scope", root)
                if not job.cancelled.is_set():
                    request.reply(answer(found) if isinstance(found, dict) else None)
            except Exception as error:  # nothing else would answer
                text = f"{type(error).__name__}: {error}"
                note(f"{kind}: {text}")
                request.fail(wire.INTERNAL_ERROR, text)

        self.calls.start(key, work, wait=0)

    def complete(self, params: Any, request: Request) -> None:
        document, root = self._at(params)
        stale = root is not None and time.monotonic() - self.read_at.get(root, 0.0) > STALE
        if root is not None and stale and not self.watches:
            self.read_steps(root)
        steps = self.steps.get(root) if root is not None else None
        found = completion.at(document.text, params["position"], steps or [], self.snippets)

        def answer(items: list[completion.Item]) -> dict[str, Any]:
            return {"isIncomplete": root is not None and steps is None, "items": items}

        if not isinstance(found, completion.Braces):
            request.reply(answer(found))
        elif root is None or document.path is None:
            request.reply(answer([]))
        else:
            self.with_scope(
                "completion",
                root,
                document.path,
                found,
                request,
                lambda scope: answer(completion.names(found, scope, self.snippets)),
            )

    def stop(self) -> None:
        self.calls.stop()

    def opened(self, document: Document) -> None:
        if (root := self._root(document)) is None:
            return
        if root not in self.steps:
            self.read_steps(root)
        self.check(root, document.uri)

    def changed(self, document: Document) -> None:
        if (root := self._root(document)) is not None:
            self.check(root, document.uri)

    def saved(self, document: Document) -> None:
        if not self.watches:  # nothing tells of a changed file: any save may be one
            path = document.path
            if path is not None and (root := project_of(path, self.folders)) is not None:
                self.read_steps(root)
        self.changed(document)

    def closed(self, document: Document) -> None:
        self._publish(document.uri, None, [])
        if (root := self._root(document)) is not None:
            self.check(root)

    def files_changed(self, paths: list[Path]) -> None:
        open_ = list(self.server.documents.values())
        for root in {root for d in open_ if (root := self._root(d))}:
            here = [p for p in paths if p.is_relative_to(root) and ".venv" not in p.parts]
            steps = any(p.suffix == ".py" or p.name in (PROJECT_FILE, "uv.lock") for p in here)
            if steps:
                self.read_steps(root)
            if steps or any(p.suffix == FLOW for p in here):
                self.check(root)

    def _root(self, document: Document) -> Path | None:
        """The project of a flow. A flow in no project is said once."""
        path = document.path
        if path is None or path.suffix != FLOW:
            return None
        root = project_of(path, self.folders)
        if root is None:
            self.say(
                ("no project", path.parent),
                INFO,
                f"Skein: {path.name} is in no project: no folder above it has skein.toml. "
                "Only its colours and keywords work.",
            )
        return root

    def say(self, once: tuple[object, ...], kind: int, message: str) -> None:
        with self.lock:
            if once not in self._said:
                self._said.add(once)
                self.server.writer.send(
                    {
                        "method": "window/showMessage",
                        "params": {"type": kind, "message": shown(message)},
                    }
                )

    def ask(self, job: Job, kind: str, root: Path, arguments: list[str], data: str = "") -> Any:
        """One call of the core and the JSON it printed; None when there is no answer to use."""
        try:
            answer = job.call([*arguments, "--root", str(root), "--json"], root, data)
        except TooSlow:
            self.say(
                (kind, root, "slow"),
                WARNING,
                f"Skein: `skein {arguments[0]}` took more than {job.limit:g} seconds in {root} "
                "and was ended. A step file may not come to an end.",
            )
            return None
        except OSError as error:
            self.say((kind, root, "start"), WARNING, f"Skein: the core cannot be started: {error}")
            return None
        if answer is None:
            return None
        found = answer.json()
        if found is None and "unrecognized arguments: --text" in answer.err:
            self.say(
                ("old core", root),
                WARNING,
                f"Skein: the core of {root} is too old for problems while you type. It needs "
                "Skein 0.10.0 or later: run "
                "`uv lock --upgrade-package skein-core`, then `uv sync`.",
            )
        elif found is None:
            lines = (answer.err.strip() or answer.out.strip()).splitlines()
            why = "\n".join(lines[-3:]) or f"exit status {answer.status}"
            note(answer.err)
            self.say((kind, root, why), WARNING, f"Skein: `skein {arguments[0]}` failed: {why}")
        return found

    def forget(self, kind: str, root: Path) -> None:
        """After a success the next failure of this kind is said again."""
        with self.lock:
            self._said = {key for key in self._said if key[:2] != (kind, root)}

    def read_steps(self, root: Path) -> None:
        self.read_at[root] = time.monotonic()

        def work(job: Job) -> None:
            found = self.ask(job, "steps", root, ["list", "steps"])
            if isinstance(found, list):
                self.forget("steps", root)
                with self.lock:
                    if not job.cancelled.is_set():
                        self.steps[root] = found

        self.calls.start(("steps", root), work, wait=0)

    def check(self, root: Path, changed: str | None = None) -> None:
        """Check the project with the text of `changed`, then with each other text that is not
        saved: a call takes one text. A call for the saved flows is made with any open text."""

        def work(job: Job) -> None:
            with self.lock:
                if job.cancelled.is_set():
                    return
                open_ = [
                    (d, Document(d.uri, d.path, d.text, d.version))
                    for d in self.server.documents.values()
                    if d.path is not None and self._root(d) == root
                ]
            open_.sort(key=lambda pair: pair[1].uri != changed)
            copies = [copy for _, copy in open_]
            flows = flows_of(root)

            def inside(copy: Document) -> bool:
                assert copy.path is not None
                return Path(_same(copy.path)).is_relative_to(flows)

            # A call checks the flows folder and the one flow of its text: a flow outside
            # the folder, or not saved, needs a call of its own.
            alone = copies[:1] + [c for c in copies[1:] if not inside(c) or not c.saved()]
            saved = [copy for copy in copies if copy not in alone]
            failed = False
            problems: set[str] = set()
            for number, first in enumerate(alone):
                assert first.path is not None
                found = self.ask(
                    job, "check", root, ["check", "--text", str(first.path)], first.text
                )
                of_call = [first, *(saved if not number else [])]
                with self.lock:
                    if job.cancelled.is_set():
                        return
                    if isinstance(found, dict):
                        self._report(root, found["problems"], of_call)
                        problems.update(problem["message"] for problem in found["problems"])
                        continue
                    failed = True  # what was said before may be wrong now
                    for document in of_call:
                        self._publish(document.uri, document.version, [])
            if not failed:
                self.forget("check", root)
                with self.lock:  # a problem that is gone is said again when it comes back
                    self._said = {
                        key
                        for key in self._said
                        if key[:2] != ("problem", root) or key[2] in problems
                    }

        self.calls.start(("check", root), work)

    def _report(
        self, root: Path, problems: list[dict[str, Any]], documents: list[Document]
    ) -> None:
        named: dict[str, list[dict[str, Any]]] = {}
        for problem in problems:
            file = problem["file"]
            if file is not None and file.endswith(FLOW):
                named.setdefault(_same(root / file), []).append(problem)
            elif problem["severity"] == "error":
                # Not in a flow, such as a step file that cannot be loaded: no line shows it.
                where = f"{file}: " if file else ""
                self.say(
                    ("problem", root, problem["message"]),
                    WARNING,
                    f"Skein: {where}{problem['message']} ({problem['code']})",
                )
        for document in documents:
            assert document.path is not None
            text = Text(document.text)
            found = named.get(_same(document.path), [])
            self._publish(document.uri, document.version, [diagnostic(p, text) for p in found])

    def _publish(self, uri: str, number: int | None, diagnostics: list[dict[str, Any]]) -> None:
        params: dict[str, Any] = {"uri": uri, "diagnostics": diagnostics}
        if number is not None:
            params["version"] = number
        self.server.writer.send({"method": "textDocument/publishDiagnostics", "params": params})
