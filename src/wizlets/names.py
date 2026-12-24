"""Every phone that joins becomes a wizard with a name and a colour."""

from __future__ import annotations

import random

FIRST = (
    "Barnaby Ottoline Meera Thaddeus Isolde Kabir Clementine Alaric Tara Bartleby "
    "Juniper Vikram Rosalind Osric Tabitha Leopold Anika Winifred Jasper Philippa"
).split()
LAST = (
    "Frostwick Moonbramble Candlewax Emberquill Thistledown Snowmantle Cobblehex Icefeather "
    "Pinewhistle Starkettle Cloakworth Owlbeard Winterbottom Inkwhisker Cinderhat Fogglesby"
).split()

# Bright, far apart from each other, and readable with dark text on top.
COLOURS = (
    "#ff7a59 #4cc9f0 #b388ff #5fd38a #ff8fc7 #6f9bff "
    "#ffa94d #3fd0c0 #e58cff #a5d64c #ff6b81 #8fb8ff"
).split()


def pick_name(taken: set[str]) -> str:
    free = [f"{first} {last}" for first in FIRST for last in LAST]
    free = [name for name in free if name not in taken]
    return random.choice(free) if free else f"Wizlet {len(taken) + 1}"


def pick_colour(in_use: list[str]) -> str:
    """The colour the fewest wizlets are wearing right now."""
    return min(COLOURS, key=in_use.count)
