"""Whole parties, with pretend phones in separate processes."""

import asyncio
import math
import sys
import time
import urllib.error
import urllib.request
from types import SimpleNamespace

import pytest
from aiohttp import ClientSession

import wizlets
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


def test_the_terminal_says_when_a_phone_is_ready(party, capsys):
    party.quiet = False
    party.invite()
    party.run(root, [4])
    [name] = party.last_report.pieces
    assert capsys.readouterr().out.count(f"  {name} is ready\n") == 1


def test_a_repeated_ready_is_only_printed_once(party, capsys):
    async def say_ready_twice():
        async with ClientSession() as session, session.ws_connect(f"{party.join_url}/ws") as ws:
            name = (await ws.receive_json())["name"]
            await ws.send_json({"type": "ready"})
            await ws.send_json({"type": "ready"})
            await ws.send_str("goodbye")  # not JSON, so the party hangs up after reading both
            await ws.receive()
        return name

    party.quiet = False
    name = asyncio.run(say_ready_twice())
    assert capsys.readouterr().out.count(f"  {name} is ready\n") == 1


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


def test_cast_shows_the_same_qr_on_each_notebook_run(monkeypatch, capsys):
    images = []
    display = SimpleNamespace(Image=lambda data: data, display=images.append)
    shell = SimpleNamespace(kernel=object())
    monkeypatch.setitem(sys.modules, "IPython", SimpleNamespace(get_ipython=lambda: shell))
    monkeypatch.setitem(sys.modules, "IPython.display", display)
    monkeypatch.setattr(wizlets, "_party", None)
    party = Party(host="127.0.0.1", open_dashboard=False)
    monkeypatch.setattr(wizlets, "Party", lambda: party)
    monkeypatch.setattr(party, "_serve", lambda up, problem: up.set())
    monkeypatch.setattr(party, "run", lambda function, items: list(map(function, items)))

    for _ in range(2):
        assert wizlets.cast(root)([4]) == [2]
        assert images[-1].startswith(b"\x89PNG\r\n\x1a\n")
    assert len(images) == 2
    assert images[0] == images[1]
    assert party.join_url in capsys.readouterr().out


def test_terminal_invite_prints_the_qr_and_links(capsys):
    party = Party(host="127.0.0.1")
    party._print_invite()
    output = capsys.readouterr().out
    assert "█" in output
    assert party.join_url in output
    assert party.dashboard_url in output
