from wizlets import demos


def test_collatz_demo_finds_longest_chain():
    assert "collatz" in demos.names()
    demo = demos.load("collatz", quick=True)
    assert demo.items[0][0] == 1
    assert demo.items[-1][1] == 101
    assert all(left[1] == right[0] for left, right in zip(demo.items, demo.items[1:]))
    results = [demo.function(item) for item in demo.items]
    assert demo.wrap_up(results) == "Longest chain: 97 took 118 steps to reach 1."


def test_collatz_counts_steps_and_breaks_ties():
    demo = demos.load("collatz", quick=True)
    assert demo.function((1, 2)) == (1, 0)
    assert demo.function((3, 4)) == (3, 7)
    assert demo.function((18, 20)) == (18, 20)
    # Tuple results are lists after the JSON phone round-trip.
    assert demo.wrap_up([[19, 20], [18, 20]]) == "Longest chain: 18 took 20 steps to reach 1."


def test_collatz_full_range_is_partitioned_into_chunks():
    demo = demos.load("collatz")
    assert len(demo.items) == 50
    assert demo.items[0] == (1, 20_001)
    assert demo.items[-1] == (980_001, 1_000_001)
    assert all(left[1] == right[0] for left, right in zip(demo.items, demo.items[1:]))
