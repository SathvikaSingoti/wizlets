"""Turns a normal Python function into text that can run on someone else's phone.

Phones may run a different Python version than your laptop, so bytecode and
pickles are out. Source code works everywhere. We follow every global name the
function uses and bring it along: imports, constants and helper functions.
"""

from __future__ import annotations

import ast
import builtins
import dis
import inspect
import math
import os
import textwrap
import types
from collections.abc import Callable, Iterator

from . import runtime

_STDLIB = os.path.dirname(os.path.abspath(os.__file__))


class PackingError(ValueError):
    """The function can't be sent to a phone. The message says why."""


def pack(function: Callable) -> str:
    """Return self-contained source code for a function and everything it needs."""
    parts: dict[str, str] = {}
    _add_function(function, parts)
    return "from __future__ import annotations\n" + "\n\n".join(parts.values()) + "\n"


def _add_function(function: Callable, parts: dict[str, str]) -> None:
    name = getattr(function, "__name__", "")
    if not isinstance(function, types.FunctionType) or not name.isidentifier():
        raise PackingError("wizlets needs a normal function made with 'def', not a lambda")
    if function.__closure__:
        outside = ", ".join(function.__code__.co_freevars)
        raise PackingError(
            f"{name}() uses {outside} from the function around it. "
            "Pass it in as part of each item instead."
        )
    definition = _clean_definition(function)
    parts[name] = ""  # hold a place, so functions that call each other can't loop forever
    for used in [*_names_in_defaults(definition), *_global_names(function.__code__)]:
        if used in parts:
            continue
        if used in function.__globals__:
            _add_value(name, used, function.__globals__[used], parts)
        elif not hasattr(builtins, used):
            raise PackingError(f"{name}() uses '{used}', which isn't defined anywhere")
    del parts[name]
    parts[name] = ast.unparse(definition)  # last, because defaults like n=SIZE need SIZE first


def _add_value(owner: str, name: str, value: object, parts: dict[str, str]) -> None:
    if isinstance(value, types.ModuleType):
        parts[name] = f"import {value.__name__} as {name}"
        return
    if isinstance(value, types.FunctionType) and _is_yours(value):
        if value.__name__ != name:
            if value.__name__ not in parts:
                _add_function(value, parts)
            parts[name] = f"{name} = {value.__name__}"
        else:
            _add_function(value, parts)
        return
    module = getattr(value, "__module__", None)
    if callable(value) and module and not _is_yours(value):
        parts[name] = f"from {module} import {value.__name__} as {name}"
        return
    try:
        runtime.encode(value)
    except (TypeError, ValueError):
        raise PackingError(
            f"{owner}() uses '{name}' ({type(value).__name__}), which can't be sent to a phone. "
            "Create it inside the function instead."
        ) from None
    parts[name] = f"{name} = {_literal(value)}"


def _literal(value: object) -> str:
    """Format a validated constant as valid Python source, handling nan and inf."""
    if isinstance(value, float):
        if math.isnan(value):
            return "float('nan')"
        if math.isinf(value):
            return "float('inf')" if value > 0 else "float('-inf')"
        return repr(value)
    if isinstance(value, list):
        return "[" + ", ".join(_literal(item) for item in value) + "]"
    if isinstance(value, tuple):
        suffix = "," if len(value) == 1 else ""
        return "(" + ", ".join(_literal(item) for item in value) + suffix + ")"
    if isinstance(value, dict):
        items = ", ".join(f"{_literal(k)}: {_literal(v)}" for k, v in value.items())
        return "{" + items + "}"
    return repr(value)


def _is_yours(thing: Callable) -> bool:
    """Code from your own files travels as source. Library code gets imported."""
    try:
        path = os.path.abspath(inspect.getsourcefile(thing) or "")
    except TypeError:
        return False  # written in C, so it must come from a library
    return "site-packages" not in path and not path.startswith(_STDLIB)


def _clean_definition(function: Callable) -> ast.FunctionDef:
    try:
        source = textwrap.dedent(inspect.getsource(function))
    except (OSError, TypeError):
        raise PackingError(
            f"Can't read the source of {function.__name__}(). "
            "Put it in a .py file rather than typing it into the Python prompt."
        ) from None
    definition = ast.parse(source).body[0]
    if isinstance(definition, ast.AsyncFunctionDef):
        raise PackingError(f"{function.__name__}() is async. wizlets needs a normal function.")
    if not isinstance(definition, ast.FunctionDef):
        raise PackingError("wizlets needs a normal function made with 'def', not a lambda")
    definition.decorator_list = []
    return definition


def _names_in_defaults(definition: ast.FunctionDef) -> Iterator[str]:
    for default in [*definition.args.defaults, *definition.args.kw_defaults]:
        if default is not None:
            yield from (node.id for node in ast.walk(default) if isinstance(node, ast.Name))


def _global_names(code: types.CodeType) -> Iterator[str]:
    seen = set()
    for instruction in dis.get_instructions(code):
        if instruction.opname in ("LOAD_GLOBAL", "LOAD_NAME") and instruction.argval not in seen:
            seen.add(instruction.argval)
            yield instruction.argval
    for constant in code.co_consts:
        if isinstance(constant, types.CodeType):
            yield from _global_names(constant)
