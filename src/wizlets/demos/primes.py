"""Hunt for prime numbers. Each phone searches a different stretch of numbers."""

from math import isqrt

from . import Demo


def find_primes(bounds):
    """Return the count and largest prime in [start, stop)."""
    start, stop = bounds
    count = int(start <= 2 < stop)
    largest = 2 if count else None
    first = max(3, start)
    if first % 2 == 0:
        first += 1
    for number in range(first, stop, 2):
        for divisor in range(3, isqrt(number) + 1, 2):
            if number % divisor == 0:
                break
        else:
            count += 1
            largest = number
    return count, largest


def summarize(results):
    count = sum(total for total, _ in results)
    if not count:
        return "No primes found."
    largest = max(prime for _, prime in results if prime is not None)
    return f"Found {count:,} primes. The largest was {largest:,}."


def demo(quick: bool = False) -> Demo:
    start, stop, step = (1, 101, 10) if quick else (100_000_000, 100_500_000, 5_000)
    return Demo(
        title="Hunting for prime numbers",
        function=find_primes,
        items=[(n, n + step) for n in range(start, stop, step)],
        wrap_up=summarize,
    )
