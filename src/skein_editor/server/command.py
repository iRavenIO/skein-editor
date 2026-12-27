"""`skein lsp`, a command of the core (entry point group `skein.commands`)."""

from __future__ import annotations

import argparse
import os
import signal
import sys
from types import FrameType

from skein_editor.server.checking import Checker
from skein_editor.server.server import Server


def _ended(number: int, frame: FrameType | None) -> None:
    raise SystemExit(1)


class LspCommand:
    help = "speak the Language Server Protocol with an editor"

    def arguments(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument(
            "--stdio", action="store_true", help="over input and output: the only way there is"
        )

    def run(self, args: argparse.Namespace) -> int:
        """The frames keep the input and the output for themselves: whatever else prints goes
        to the error stream, and reads nothing."""
        sys.stdout.flush()
        source = os.fdopen(os.dup(0), "rb")
        out = os.fdopen(os.dup(1), "wb")
        nothing = os.open(os.devnull, os.O_RDONLY)
        os.dup2(nothing, 0)
        os.close(nothing)
        os.dup2(2, 1)
        sys.stdout = sys.stderr
        signal.signal(signal.SIGTERM, _ended)  # so that the calls are ended too
        return Server(out, Checker).serve(source)


command = LspCommand()
