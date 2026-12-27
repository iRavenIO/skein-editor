"""The core as a program of its own. For each kind of call and each project one runs at
a time: a newer one ends the older, with all its children. A step file that prints, never ends
or starts a child cannot reach the server. Only a child that makes a session
of its own (`start_new_session`) is not ended and lives on."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
from collections.abc import Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Any

# The interpreter that runs the server, so that the core is the one of the same installation.
# `-P`: a folder of the project cannot take the place of the package `skein`.
WAIT = 0.3
LIMIT = 10.0
TASKKILL = 5.0
# The call ends itself with its children when the server is gone, or a moment after its time:
# a server that is ended hard cannot end it.
_GUARDED = f"""
import os, signal, sys, threading, time
def watch(server, until):
    while os.getppid() == server and time.monotonic() < until:
        time.sleep(0.2)
    if sys.platform != "win32":
        os.killpg(0, signal.SIGKILL)
    os._exit(1)
watched = (os.getppid(), time.monotonic() + {LIMIT + 2})
threading.Thread(target=watch, args=watched, daemon=True).start()
from skein.cli import main
sys.exit(main())
"""
CORE = (sys.executable, "-P", "-c", _GUARDED)


class TooSlow(Exception):
    pass


@dataclass(frozen=True)
class Answer:
    status: int
    out: str
    err: str

    def json(self) -> Any:
        """The JSON at the end of the output, behind whatever a step file printed; None when
        there is none."""
        decoder = json.JSONDecoder()
        at = 0
        for line in self.out.splitlines(keepends=True):
            for start in (line.rfind("{"), line.rfind("[")):
                if start >= 0 and line[start:].rstrip() in ("{", "[", "[]", "{}"):
                    with suppress(ValueError, RecursionError):
                        found, end = decoder.raw_decode(self.out, at + start)
                        if not self.out[end:].strip():
                            return found
            at += len(line)
        return None


def _end(process: subprocess.Popen[bytes]) -> None:
    """End the process and every child of it. On Windows: the tree under the process."""
    if sys.platform == "win32":
        if process.poll() is None:
            command = ["taskkill", "/T", "/F", "/PID", str(process.pid)]
            try:
                subprocess.run(command, capture_output=True, timeout=TASKKILL)
            except (OSError, subprocess.TimeoutExpired):
                process.kill()  # the call at least, so that the wait for it ends
    else:
        with suppress(ProcessLookupError, PermissionError):
            os.killpg(process.pid, signal.SIGKILL)


def _read(file: IO[bytes]) -> str:
    file.seek(0)
    return file.read().decode("utf-8", "replace")


class Job:
    """One piece of work: it waits, then makes its calls one after the other."""

    def __init__(self, limit: float) -> None:
        self.limit = limit
        self.cancelled = threading.Event()
        self._lock = threading.Lock()
        self._process: subprocess.Popen[bytes] | None = None

    def cancel(self) -> None:
        with self._lock:
            self.cancelled.set()
            if self._process is not None:
                _end(self._process)

    def call(self, arguments: Sequence[str], root: Path, data: str = "") -> Answer | None:
        """`skein <arguments>` in the project; None when the job was cancelled. The files in
        place of pipes keep a child that lives on from holding up the answer."""
        with (
            tempfile.TemporaryFile() as given,
            tempfile.TemporaryFile() as out,
            tempfile.TemporaryFile() as err,
        ):
            given.write(data.encode("utf-8", "replace"))
            given.seek(0)
            with self._lock:
                if self.cancelled.is_set():
                    return None
                process = subprocess.Popen(
                    [*CORE, *arguments],
                    cwd=root,
                    stdin=given,
                    stdout=out,
                    stderr=err,
                    start_new_session=sys.platform != "win32",
                    creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
                )
                self._process = process
            try:
                process.wait(self.limit)
            except subprocess.TimeoutExpired:
                if not self.cancelled.is_set():
                    raise TooSlow from None
            finally:
                with self._lock:
                    _end(process)
                    self._process = None
                process.wait()
            if self.cancelled.is_set():
                return None
            return Answer(process.returncode, _read(out), _read(err))


class Calls:
    """The jobs: at most one for each key, such as a kind and a project."""

    def __init__(self, wait: float = WAIT, limit: float = LIMIT) -> None:
        self.wait, self.limit = wait, limit
        self._jobs: dict[object, tuple[Job, threading.Thread]] = {}
        self._lock = threading.Lock()

    def start(self, key: object, work: Callable[[Job], None], wait: float | None = None) -> Job:
        job = Job(self.limit)
        delay = self.wait if wait is None else wait

        def run() -> None:
            if not job.cancelled.wait(delay):
                work(job)

        thread = threading.Thread(target=run, daemon=True)
        with self._lock:
            if key in self._jobs:
                self._jobs[key][0].cancel()
            self._jobs[key] = job, thread
        thread.start()
        return job

    def stop(self) -> None:
        with self._lock:
            jobs = list(self._jobs.values())
            self._jobs.clear()
        for job, _ in jobs:
            job.cancel()
        for _, thread in jobs:
            thread.join(5)
