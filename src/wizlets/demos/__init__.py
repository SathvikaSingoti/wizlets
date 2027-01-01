"""Ready-made jobs. Every file in this folder is a demo and is found automatically.

To add one, create a file with a demo(quick) function that returns a Demo.
quick=True means "small enough for a test", so aim for well under a second.
"""

from __future__ import annotations

import importlib
import pkgutil
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Demo:
    title: str
    """Shown on the dashboard while it runs."""
    function: Callable[[Any], Any]
    """Runs on the phones, once per item."""
    items: list[Any]
    view: dict[str, Any] = field(default_factory=lambda: {"kind": "grid"})
    """How the dashboard draws it: grid, hunt, image, heat or words."""
    stop_when: Callable[[Any], bool] | None = None
    """Finish early once a result makes this true."""
    packages: list[str] = field(default_factory=list)
    """Extra Pyodide packages to load, such as numpy."""
    wrap_up: Callable[[list[Any]], str] = lambda results: f"{len(results)} pieces done."
    """Turns all the results into a sentence for the terminal."""


def names() -> list[str]:
    return sorted(module.name for module in pkgutil.iter_modules(__path__))


def about(name: str) -> str:
    """The first line of the demo file's docstring."""
    return (_module(name).__doc__ or "").strip().splitlines()[0]


def load(name: str, quick: bool = False) -> Demo:
    return _module(name).demo(quick)


def _module(name: str) -> Any:
    return importlib.import_module(f"{__name__}.{name}")
