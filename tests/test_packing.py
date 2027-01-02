import itertools as it
import json
import math
import os.path
import threading
from math import sqrt

import pytest

from wizlets import PackingError, runtime
from wizlets.packing import pack

LIMIT = 4
SECRET = b"\x00\xff"
LOCK = threading.Lock()
NAN_VAL = float("nan")
INF_VAL = float("inf")
BOUNDS = (float("-inf"), [float("nan"), {"limit": float("inf")}])


def helper(n):
    return n + LIMIT


helper_alias = helper


def everything(n, extra=LIMIT):
    first = next(it.count(helper(n)))
    return [first + extra, sqrt(first * first), os.path.basename("a/b"), SECRET]


def even(n):
    return True if n == 0 else odd(n - 1)


def odd(n):
    return False if n == 0 else even(n - 1)


def uses_lock(n):
    with LOCK:
        return n


def misspelled(n):
    return nmu  # noqa: F821


def inner_loop(rows):
    return [[helper(n) for n in row] for row in rows]


def travel(function, item):
    """Send a function through text and back, the way a phone receives it."""
    sent = json.loads(json.dumps(pack(function)))
    worked, text = runtime.call(runtime.load(sent, function.__name__), runtime.encode(item))
    assert worked, text
    return runtime.decode(text)


def test_brings_along_imports_constants_and_helpers():
    assert travel(everything, 3) == [11, 7.0, "b", SECRET]


def test_functions_that_call_each_other():
    assert travel(even, 10) is True


def test_names_used_inside_comprehensions():
    assert travel(inner_loop, [[1], [2, 3]]) == [[5], [6, 7]]


@pytest.mark.parametrize(
    ("function", "message"),
    [(uses_lock, "LOCK"), (misspelled, "nmu"), (lambda n: n, "lambda")],
)
def test_explains_what_cannot_travel(function, message):
    with pytest.raises(PackingError, match=message):
        pack(function)


def test_closures_are_explained():
    outside = 3

    def nested(n):
        return n + outside

    with pytest.raises(PackingError, match="outside"):
        pack(nested)


def uses_non_finite(n):
    return [
        math.isnan(NAN_VAL),
        math.isinf(INF_VAL) and INF_VAL > 0,
        BOUNDS[0] == float("-inf"),
        math.isnan(BOUNDS[1][0]),
        BOUNDS[1][1]["limit"] == float("inf"),
        n,
    ]


def uses_alias(n):
    return helper_alias(n)


def test_errors_come_back_as_tracebacks():
    worked, text = runtime.call(lambda n: 1 / n, "0")
    assert not worked
    assert "ZeroDivisionError" in text


def test_non_finite_float_constants():
    assert travel(uses_non_finite, 5) == [True, True, True, True, True, 5]


def test_aliased_helper_functions():
    assert travel(uses_alias, 3) == 7
