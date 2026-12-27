"""What `skein check --json` says, as the diagnostics of the protocol."""

from __future__ import annotations

from typing import Any

from skein_editor.server.positions import Text

ERROR, WARNING = 1, 2


def diagnostic(problem: dict[str, Any], text: Text) -> dict[str, Any]:
    line, column = problem["line"] or 1, problem["column"] or 1
    start = text.of_core(line, column)
    end = text.of_core(problem["end_line"] or line, problem["end_column"] or column)
    message = problem["message"]
    if problem["hint"]:
        message = f"{message}\n{problem['hint']}"
    return {
        "range": {"start": start, "end": end},
        "severity": ERROR if problem["severity"] == "error" else WARNING,
        "code": problem["code"],
        "source": "skein",
        "message": message,
    }
