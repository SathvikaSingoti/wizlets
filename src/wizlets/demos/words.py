"""Find the most common words in a whole book. Each phone counts a few pages.

The book is The Adventures of Sherlock Holmes by Arthur Conan Doyle, which is in
the public domain. sherlock.txt is the text of Project Gutenberg's ebook 1661
(https://www.gutenberg.org/ebooks/1661) without their header and licence.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from . import Demo


def count(pages):
    """How often each word appears in one piece of the book."""
    counts = {}
    for word in re.findall(r"[a-z]+(?:'[a-z]+)*", pages.lower()):
        counts[word] = counts.get(word, 0) + 1
    return counts


def split(book: str, size: int) -> list[str]:
    """Cut the book into pieces of about the same size, but never inside a word."""
    pieces = []
    start = 0
    while start < len(book):
        end = start + size
        while end < len(book) and not book[end].isspace():
            end += 1
        pieces.append(book[start:end])
        start = end
    return pieces


def combine(results: list[dict[str, int]]) -> Counter[str]:
    total = Counter()
    for counts in results:
        total.update(counts)
    return total


def demo(quick: bool = False) -> Demo:
    book = Path(__file__).with_name("sherlock.txt").read_text(encoding="utf-8")
    if quick:
        book = book[:20_000]

    def top(results: list[dict[str, int]]) -> str:
        total = combine(results)
        words = ", ".join(f"{word} ({count:,})" for word, count in total.most_common(10))
        return f"{total.total():,} words, {len(total):,} different ones. The top 10: {words}."

    return Demo(
        title="Counting words with Sherlock Holmes",
        function=count,
        items=split(book, 5_000),
        view={"kind": "words"},
        wrap_up=top,
    )
