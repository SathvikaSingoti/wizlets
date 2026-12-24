"""Whole parties, with pretend phones in separate processes."""

import math
import time
import urllib.error
import urllib.request

import pytest

from wizlets import JobError, Party, demos, fake


@pytest.fixture
def party():
    helpers = []
    with Party(host="127.0.0.1", port=0, open_dashboard=False, quiet=True) as party:
        party.invite = lambda **how: helpers.append(fake.spawn(party.join_url, **how))
        yield party
    for helper in helpers:
        helper.terminate()
        helper.wait()


def root(n):
    return math.sqrt(n)


def nap(n):
    time.sleep(0.05)
    return n


def divide(n):
    return 1 / n


def test_results_come_back_in_order(party):
    party.invite()
    party.invite()
    assert party.run(root, range(50), min_wizlets=2) == [math.sqrt(n) for n in range(50)]
    assert sum(party.last_report.pieces.values()) == 50


def test_the_job_survives_wizlets_vanishing_mid_piece(party):
    party.invite(quit_after=3)
    party.invite(quit_after=5)
    party.invite()
    assert party.run(nap, range(40), min_wizlets=3) == list(range(40))


def test_one_party_can_run_several_jobs(party):
    party.invite()
    assert party.run(root, [4]) == [2]
    assert party.run(nap, [7]) == [7]


def test_errors_on_a_phone_reach_you(party):
    party.invite()
    with pytest.raises(JobError, match="ZeroDivisionError"):
        party.run(divide, [1, 0, 2])


def test_stopping_early(party):
    party.invite()
    results = party.run(nap, range(1000), stop_when=lambda n: n == 5)
    assert results[5] == 5
    assert results[999] is None


def test_nothing_to_do(party):
    assert party.run(root, []) == []


@pytest.mark.parametrize("name", demos.names())
def test_every_demo_runs(party, name):
    party.invite()
    party.invite()
    demo = demos.load(name, quick=True)
    results = party.run(
        demo.function, demo.items, view=demo.view, stop_when=demo.stop_when, min_wizlets=2
    )
    assert demo.wrap_up(results)
    assert demos.about(name)


def test_you_need_the_link_to_get_in(party):
    base = f"http://127.0.0.1:{party.port}"
    with urllib.request.urlopen(party.join_url) as page:
        assert b"wizlet" in page.read()
    for path in ("/", "/j/wrong", "/d/wrong", "/static/..%2fparty.py", "/pyodide/..%2f..%2fx"):
        with pytest.raises(urllib.error.HTTPError, match="404"):
            urllib.request.urlopen(base + path)
