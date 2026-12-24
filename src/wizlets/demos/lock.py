"""Break an enchanted lock. Phones race through every five-letter word.

The lock only knows a scrambled version (a hash) of a random word this demo
makes up. It's a nice way to see why short passwords are a bad idea.
"""

from __future__ import annotations

import hashlib
import itertools
import random
import string

from . import Demo

LETTERS = string.ascii_lowercase
ROUNDS = 5


def scramble(word):
    """SHA-256, a few times over. Real password hashes repeat many thousands of times."""
    data = word.encode()
    for _ in range(ROUNDS):
        data = hashlib.sha256(data).digest()
    return data.hex()


def crack(clue):
    """Try every word that starts with these letters. Returns the word or None."""
    start, missing, target = clue
    for ending in itertools.product(LETTERS, repeat=missing):
        word = start + "".join(ending)
        if scramble(word) == target:
            return word
    return None


def demo(quick: bool = False) -> Demo:
    length = 3 if quick else 5
    secret = "".join(random.choices(LETTERS, k=length))
    target = scramble(secret)
    starts = ["".join(pair) for pair in itertools.product(LETTERS, repeat=2)]
    random.shuffle(starts)
    return Demo(
        title="Breaking an enchanted lock",
        function=crack,
        items=[(start, length - 2, target) for start in starts],
        view={"kind": "hunt"},
        stop_when=lambda word: word is not None,
        wrap_up=lambda results: f"The secret word was '{next(filter(None, results))}'.",
    )
