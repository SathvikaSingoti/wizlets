"""Decides which phone works on which piece.

This file knows nothing about networks, browsers or clocks. You tell it what
happened ("this wizlet joined", "this piece came back") along with the current
time, and it answers with what to do next. That keeps it easy to test and easy
to swap for a smarter one.

The rules:

* Wizlets pull work. A fast phone asks more often, so it naturally does more.
* Pieces that are done before the job starts never go out.
* When a wizlet leaves, its pieces go back to the front of the queue.
* When the queue is empty, idle wizlets double up on the slowest running piece.
  Whichever copy finishes first wins and the other is ignored.
* A piece that raises an error is retried, then the whole job fails loudly.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from statistics import median


@dataclass
class Outcome:
    """What happened when a result or an error came in."""

    accepted: bool = False
    job_failed: bool = False


@dataclass
class Scheduler:
    total: int
    max_attempts: int = 3
    max_copies: int = 2
    lease_seconds: float = 120.0
    min_straggle_seconds: float = 2.0
    done: set[int] = field(default_factory=set)

    pending: deque[int] = field(init=False)
    running: dict[int, dict[str, float]] = field(init=False, default_factory=dict)
    failures: dict[int, int] = field(init=False, default_factory=dict)
    durations: list[float] = field(init=False, default_factory=list)

    def __post_init__(self) -> None:
        self.pending = deque(piece for piece in range(self.total) if piece not in self.done)

    @property
    def finished(self) -> bool:
        return len(self.done) == self.total

    def next_piece(self, wizlet: str, now: float) -> int | None:
        """Pick a piece for an idle wizlet, or None if there is nothing useful to do."""
        self._reclaim_expired(now)
        if self.pending:
            piece = self.pending.popleft()
        else:
            piece = self._slowest_straggler(wizlet, now)
            if piece is None:
                return None
        self.running.setdefault(piece, {})[wizlet] = now
        return piece

    def complete(self, wizlet: str, piece: int, now: float) -> Outcome:
        """Record a result. Only the first copy of each piece is accepted."""
        started = self.running.get(piece, {}).get(wizlet)
        if started is None:
            return Outcome()
        self.durations.append(now - started)
        del self.running[piece]
        self.done.add(piece)
        return Outcome(accepted=True)

    def fail(self, wizlet: str, piece: int) -> Outcome:
        """Record that the user's function raised an error on this piece."""
        if not self._release(wizlet, piece):
            return Outcome()
        self.failures[piece] = self.failures.get(piece, 0) + 1
        return Outcome(accepted=True, job_failed=self.failures[piece] >= self.max_attempts)

    def leave(self, wizlet: str) -> list[int]:
        """A wizlet disconnected. Returns the pieces that went back in the queue."""
        held = [piece for piece, wizlets in self.running.items() if wizlet in wizlets]
        for piece in held:
            self._release(wizlet, piece)
        return [piece for piece in held if piece not in self.running]

    def _release(self, wizlet: str, piece: int) -> bool:
        wizlets = self.running.get(piece)
        if wizlets is None or wizlet not in wizlets:
            return False
        del wizlets[wizlet]
        if not wizlets:
            # Nobody else is on it, so it goes first in line.
            del self.running[piece]
            self.pending.appendleft(piece)
        return True

    def _reclaim_expired(self, now: float) -> None:
        for piece, wizlets in list(self.running.items()):
            for wizlet, started in list(wizlets.items()):
                if now - started > self.lease_seconds:
                    self._release(wizlet, piece)

    def _slowest_straggler(self, wizlet: str, now: float) -> int | None:
        typical = median(self.durations) if self.durations else 0.0
        threshold = max(self.min_straggle_seconds, 2 * typical)
        candidates = [
            (min(wizlets.values()), piece)
            for piece, wizlets in self.running.items()
            if wizlet not in wizlets
            and len(wizlets) < self.max_copies
            and now - min(wizlets.values()) >= threshold
        ]
        return min(candidates)[1] if candidates else None
