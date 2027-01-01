"""Birthday paradox: how many people until two share a birthday?"""

import random

from . import Demo


def check_room(job):
    seed, people, tries = job
    rng = random.Random(seed)
    matches = 0
    for _ in range(tries):
        birthdays = []
        for _ in range(people):
            day = rng.randint(1, 365)
            if day in birthdays:
                matches = matches + 1
                break
            birthdays.append(day)
    return matches


def demo(quick=False):
    tries = 1000 if quick else 10000
    sizes = [10, 20, 23, 30, 50]
    items = []
    seed = 0
    for people in sizes:
        for _ in range(4):
            items.append((seed, people, tries))
            seed = seed + 1

    def wrap_up(results):
        lines = []
        over_half = None
        for index, people in enumerate(sizes):
            total = sum(results[index * 4 : (index + 1) * 4])
            percent = total * 100 / (tries * 4)
            lines.append(
                str(people) + " people: " + str(round(percent, 1)) + "% chance of a shared birthday"
            )
            if percent > 50 and over_half is None:
                over_half = people
        lines.append("It takes " + str(over_half) + " people to pass a 50% chance.")
        return "\n".join(lines)

    return Demo(
        title="Birthday paradox",
        function=check_room,
        items=items,
        wrap_up=wrap_up,
    )
