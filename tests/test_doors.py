from wizlets.demos import names
from wizlets.demos.doors import demo, play_doors, summarize


def test_doors_is_discovered():
    assert "doors" in names()


def test_play_doors_counts_every_game():
    stay_wins, switch_wins = play_doors((0, 300))
    assert stay_wins + switch_wins == 300
    assert (stay_wins, switch_wins) == play_doors((0, 300))


def test_doors_demo_summary():
    job = demo(quick=True)
    results = [job.function(item) for item in job.items]
    total = sum(stay + switch for stay, switch in results)
    stay_pct = sum(stay for stay, _ in results) * 100 / total
    switch_pct = sum(switch for _, switch in results) * 100 / total

    assert 25.0 <= stay_pct <= 42.0
    assert 58.0 <= switch_pct <= 75.0

    text = job.wrap_up(results)
    assert f"Played {total:,} games." in text
    assert "Staying won" in text
    assert "Switching won" in text
    assert summarize([]) == "No games played."
