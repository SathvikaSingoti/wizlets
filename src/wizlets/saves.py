"""Keeps finished pieces on this laptop, so a job can carry on after a crash.

Every job has one file, with one line per finished piece. Its name is a hash of
the code, the packages and the items, so running the same job again finds the
file and a changed job never does.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any

from . import runtime

FORMAT = 1  # goes up when the lines in a file look different
KEEP_SECONDS = 30 * 24 * 60 * 60


def folder() -> Path:
    return Path.home() / ".cache" / "wizlets" / "jobs"


def path_for(pyodide: str, source: str, name: str, packages: list[str], items: list[str]) -> Path:
    """Where this job is saved. The same job always gets the same file.

    The title, view, min_wizlets and stop_when don't count, because they can't change
    an answer. Comments don't either, since pack() leaves them out. What this can't see
    is anything the function picks up while it runs, like a random number or the time.
    That's why resume is off unless you ask for it.
    """
    recipe = json.dumps([FORMAT, pyodide, source, name, sorted(packages), items])
    return folder() / f"{hashlib.sha256(recipe.encode()).hexdigest()}.jsonl"


def load(path: Path, total: int) -> dict[int, tuple[str, Any]]:
    """What an earlier run finished: {piece: (the text its phone sent, the result)}."""
    found: dict[int, tuple[str, Any]] = {}
    with contextlib.suppress(OSError):  # there is no file the first time
        with path.open("rb") as file:
            for line in file:
                try:
                    piece, text = json.loads(line)
                    result = runtime.decode(text)
                except (TypeError, ValueError):
                    continue  # empty, or cut short by the crash. That piece just runs again.
                if piece in range(total):
                    found[piece] = text, result
        os.utime(path)  # somebody still needs it, so keep it for another month
    _tidy()
    return found


def add(path: Path, piece: int, text: str) -> None:
    """Save one finished piece. The file is closed again right away, so a crash can't lose it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("ab") as file:
        # The line break comes first. If the last line was cut short, this one is still whole.
        file.write(b"\n" + json.dumps([piece, text]).encode())


def _tidy() -> None:
    """Remove saves nobody has used for a month, so the folder can't grow forever."""
    for path in folder().glob("*.jsonl"):
        with contextlib.suppress(OSError):  # another script got there first
            if time.time() - path.stat().st_mtime > KEEP_SECONDS:
                path.unlink()
