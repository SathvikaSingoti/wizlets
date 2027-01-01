from wizlets.names import COLOURS, FIRST, LAST, pick_colour, pick_name

ALL_NAMES = {f"{first} {last}" for first in FIRST for last in LAST}


def test_names_are_never_repeated_while_some_are_free():
    taken = set()
    for _ in ALL_NAMES:
        name = pick_name(taken)
        assert name in ALL_NAMES
        assert name not in taken
        taken.add(name)


def test_the_last_free_name_is_found():
    last_one = f"{FIRST[0]} {LAST[0]}"
    assert pick_name(ALL_NAMES - {last_one}) == last_one


def test_numbered_names_once_every_name_is_taken():
    taken = set(ALL_NAMES)
    for _ in range(3):
        name = pick_name(taken)
        assert name == f"Wizlet {len(taken) + 1}"
        assert name not in taken
        taken.add(name)


def test_every_colour_is_used_before_any_repeats():
    in_use = []
    for _ in range(3):
        round_of_colours = []
        for _ in COLOURS:
            colour = pick_colour(in_use)
            in_use.append(colour)
            round_of_colours.append(colour)
        assert sorted(round_of_colours) == sorted(COLOURS)


def test_a_freed_colour_is_handed_out_next():
    freed = COLOURS[5]
    in_use = [colour for colour in COLOURS * 2 if colour != freed] + [freed]
    assert pick_colour(in_use) == freed
