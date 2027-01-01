"""Turn every phone in the room into one computer. One big spell, many tiny wizards.

    import wizlets

    @wizlets.cast
    def square(n):
        return n * n

    square(range(100))

That last line shows a QR code and runs on every phone that scans it.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Iterable
from typing import Any

from .packing import PackingError
from .party import JobError, Party, Report

__version__ = "0.1.0"
__all__ = ["JobError", "PackingError", "Party", "Report", "cast", "host"]

_party: Party | None = None


def host(**options: Any) -> Party:
    """Start the shared party, or return the one already running."""
    global _party
    if _party is None:
        _party = Party(**options).start()
    elif options:
        raise RuntimeError("The party already started. Call wizlets.host(...) before any job.")
    else:
        # Rerunning a cell clears its output, but the same party is still listening.
        _party._display_notebook_qr()
    return _party


def cast(function: Callable | None = None, **options: Any) -> Callable:
    """Make a function run across every phone at the party.

    Call the decorated function with a list of items to get a list of results.
    The original stays available as .local, for trying things on your laptop.
    Options are the same as Party.run().
    """
    if function is None:
        return functools.partial(cast, **options)

    @functools.wraps(function)
    def everywhere(items: Iterable[Any]) -> list[Any]:
        return host().run(function, items, **options)

    everywhere.local = function
    return everywhere
