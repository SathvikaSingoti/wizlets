"""Find the longest Collatz chain. Phones race through chunks of starting numbers."""

from __future__ import annotations

from . import Demo


def longest(job):
    """Find the number in a half-open range that takes the most steps to reach 1."""
    start, stop = job
    best_number, best_steps = start, -1
    for number in range(start, stop):
        value = number
        steps = 0
        while value != 1:
            value = value // 2 if value % 2 == 0 else 3 * value + 1
            steps += 1
        if steps > best_steps:
            best_number, best_steps = number, steps
    return best_number, best_steps


def wrap_up(results):
    # Prefer the smaller starting number when two chains have equal length.
    number, steps = max(results, key=lambda result: (result[1], -result[0]))
    return f"Longest chain: {number} took {steps} steps to reach 1."


def demo(quick: bool = False) -> Demo:
    limit, size = (100, 20) if quick else (1_000_000, 20_000)
    return Demo(
        title="Finding the longest Collatz chain",
        function=longest,
        items=[(start, min(start + size, limit + 1)) for start in range(1, limit + 1, size)],
        wrap_up=wrap_up,
    )
