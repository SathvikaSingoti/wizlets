"""Should you switch doors? Play the Monty Hall problem on every phone."""

import random

from . import Demo


def play_doors(job):
    """Play a batch of Monty Hall games and return (stay_wins, switch_wins)."""
    seed, games = job
    rng = random.Random(seed)
    stay_wins = 0
    switch_wins = 0
    for _ in range(games):
        # Hide the prize behind one of three doors (0, 1, or 2) and pick a door.
        prize = rng.randrange(3)
        pick = rng.randrange(3)

        # The host always opens a different door that does not hide the prize.
        host_choices = [door for door in (0, 1, 2) if door != pick and door != prize]
        opened = rng.choice(host_choices)

        # Switching moves to the only door that was neither picked nor opened.
        switched = next(door for door in (0, 1, 2) if door != pick and door != opened)

        if pick == prize:
            stay_wins += 1
        if switched == prize:
            switch_wins += 1
    return (stay_wins, switch_wins)


def summarize(results):
    """Turn (stay_wins, switch_wins) pairs into a readable percentage summary."""
    stay_wins = sum(pair[0] for pair in results)
    switch_wins = sum(pair[1] for pair in results)
    total = stay_wins + switch_wins
    if total == 0:
        return "No games played."
    stay_pct = stay_wins * 100 / total
    switch_pct = switch_wins * 100 / total
    return (
        f"Played {total:,} games. "
        f"Staying won {stay_wins:,} times ({stay_pct:.1f}%). "
        f"Switching won {switch_wins:,} times ({switch_pct:.1f}%)."
    )


def demo(quick=False):
    games = 500 if quick else 100_000
    pieces = 4 if quick else 40
    return Demo(
        title="Should you switch doors? (Monty Hall)",
        function=play_doors,
        items=[(seed, games) for seed in range(pieces)],
        wrap_up=summarize,
    )
