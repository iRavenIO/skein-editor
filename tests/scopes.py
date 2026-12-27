"""Write how the grammar colours a flow, as text: `uv run python -m tests.scopes FLOW…`.

One line for each part of the flow that has one colour: its line number, the part, its scopes
from the outer one to the inner one. A part without a scope is plain text.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from skein_editor.tokenizer import Tokenizer
from tests.conftest import ROOT


def scopes(text: str, grammar: str) -> str:
    out = []
    for token in Tokenizer(json.loads(grammar)).tokens(text):
        if part := token.text.strip():
            out.append(f"{token.line}\t{part}\t{' > '.join(token.scopes) or '(text)'}\n")
    return "".join(out)


if __name__ == "__main__":
    committed = (ROOT / "grammars" / "skein.tmLanguage.json").read_text(encoding="utf-8")
    for name in sys.argv[1:]:
        sys.stdout.write(scopes(Path(name).read_text(encoding="utf-8"), committed))
