"""Whole parties, with pretend phones in separate processes."""

import asyncio
import math
import sys
import threading
import time
import urllib.error
import urllib.request
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest
from aiohttp import ClientSession, WSMsgType

import wizlets
from wizlets import JobError, Party, demos, fake
from wizlets.party import _progress_text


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


@pytest.mark.parametrize(
    ("done", "total", "here", "elapsed", "expected"),
    [
        (137, 200, 4, 43.0, "137/200 pieces · 4 wizlets · about 20 s left"),
        (0, 200, 4, 1.0, "0/200 pieces · 4 wizlets"),
        (10, 200, 1, 10.0, "10/200 pieces · 1 wizlet · about 3 min left"),
        (10, 200, 0, 10.0, "10/200 pieces · 0 wizlets"),
        (200, 200, 4, 60.0, "200/200 pieces · 4 wizlets"),
    ],
)
def test_progress_text(done, total, here, elapsed, expected):
    assert _progress_text(done, total, here, elapsed) == expected


def test_a_terminal_gets_a_live_line(party, capsys, monkeypatch):
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    party.quiet = False
    party.invite()
    party.run(nap, range(30))
    output = capsys.readouterr().out
    assert "\r  0/30 pieces" in output
    assert output.endswith("\r  30/30 pieces · 1 wizlet\n")


def test_joined_and_left_lines_go_above_the_live_line(capsys):
    party = Party()
    party._progress = "  3/9 pieces · 1 wizlet"
    party._say("+ Osric joined (2 here)")
    blank = " " * len(party._progress)
    assert capsys.readouterr().out == (
        f"\r{blank}\r  + Osric joined (2 here)\n  3/9 pieces · 1 wizlet"
    )


def test_no_live_line_when_output_is_not_a_terminal(party, capsys):
    party.quiet = False
    party.invite()
    party.run(nap, range(30))
    output = capsys.readouterr().out
    assert "\r" not in output
    assert "30 pieces" not in output


@asynccontextmanager
async def phone(party, **who):
    """A join page, up to the point where the party has said welcome."""
    async with (
        ClientSession() as session,
        session.ws_connect(f"{party.join_url}/ws", params=who) as ws,
    ):
        yield ws, await ws.receive_json()


async def until_empty(party):
    async with asyncio.timeout(5):
        while party._wizlets:
            await asyncio.sleep(0.01)


def test_a_phone_that_comes_back_is_the_same_wizard(party):
    async def leave_and_return():
        async with phone(party) as (_, before):
            pass
        await until_empty(party)
        async with phone(party, token=before["token"]) as (_, after):
            assert after == before

    asyncio.run(leave_and_return())


def test_a_changed_name_is_remembered(party):
    async def rename_and_return():
        async with phone(party) as (_, before):
            [wizlet] = party._wizlets.values()
            wizlet.name = "Grandma"
        await until_empty(party)
        async with phone(party, token=before["token"]) as (_, after):
            assert after == before | {"name": "Grandma"}

    asyncio.run(rename_and_return())


def test_a_reload_takes_over_from_its_old_connection(party):
    async def reload():
        async with phone(party) as (old, before):
            async with phone(party, token=before["token"], mine=1) as (_, after):
                assert after == before
                goodbye = await old.receive(timeout=5)
                assert (goodbye.type, goodbye.data) == (WSMsgType.CLOSE, 4001)
                await old.close()
                await asyncio.sleep(0.1)  # the old connection's goodbye mustn't remove the new one
                assert [wizlet.name for wizlet in party._wizlets.values()] == [before["name"]]

    asyncio.run(reload())


def test_a_second_tab_is_a_new_wizard(party):
    async def two_tabs():
        async with phone(party) as (_, first):
            async with phone(party, token=first["token"]) as (_, second):
                assert second["name"] != first["name"]
                assert second["token"] != first["token"]
                assert len(party._wizlets) == 2

    asyncio.run(two_tabs())


def test_an_unknown_token_is_a_new_wizard(party):
    async def join():
        async with phone(party, token="from-another-party", mine=1) as (_, welcome):
            assert welcome["name"]
            assert welcome["token"] != "from-another-party"

    asyncio.run(join())


def test_nobody_gets_the_name_of_a_wizard_who_may_come_back(party, monkeypatch):
    monkeypatch.setattr("wizlets.names.FIRST", ["Isolde", "Osric"])
    monkeypatch.setattr("wizlets.names.LAST", ["Owlbeard"])

    async def join_three_times():
        names = []
        for _ in range(3):
            async with phone(party) as (_, welcome):
                names.append(welcome["name"])
            await until_empty(party)
        return names

    names = asyncio.run(join_three_times())
    assert sorted(names) == ["Isolde Owlbeard", "Osric Owlbeard", "Wizlet 3"]


@pytest.mark.parametrize("old_is_open", [False, True])
def test_a_reload_mid_piece_hands_the_piece_back(party, old_is_open):
    async def next_piece(ws):
        while (message := await ws.receive_json(timeout=5))["type"] != "piece":
            pass
        return message

    async def answer(ws, message):
        await ws.send_json(
            {"type": "result", "job": message["job"], "piece": message["piece"], "value": "2.0"}
        )

    async def reload_mid_piece():
        async with phone(party) as (old, before):
            await old.send_json({"type": "ready"})
            await answer(old, await next_piece(old))
            held = await next_piece(old)
            if not old_is_open:
                await old.close()
                await until_empty(party)
            async with phone(party, token=before["token"], mine=1) as (new, after):
                assert after == before
                await new.send_json({"type": "ready"})
                again = await next_piece(new)
                assert again["piece"] == held["piece"]
                await answer(new, again)
                while (await new.receive_json(timeout=5))["type"] != "finish":
                    pass
        return before["name"]

    results = []
    job = threading.Thread(target=lambda: results.extend(party.run(root, [4, 4])), daemon=True)
    job.start()
    name = asyncio.run(reload_mid_piece())
    job.join(timeout=5)
    assert results == [2, 2]
    assert party.last_report.pieces == {name: 2}


def test_a_reload_mid_job_keeps_its_piece_count(party):
    async def next_piece(ws):
        while (message := await ws.receive_json(timeout=5))["type"] != "piece":
            pass
        return message

    async def answer(ws, message, value="2.0"):
        await ws.send_json(
            {"type": "result", "job": message["job"], "piece": message["piece"], "value": value}
        )

    async def reload_mid_job():
        async with phone(party) as (old, before):
            await old.send_json({"type": "ready"})
            await answer(old, await next_piece(old))  # one piece done, count is 1
            held = await next_piece(old)  # busy with the second piece, not answered yet
            async with phone(party, token=before["token"], mine=1) as (new, after):
                assert after == before
                job = await new.receive_json(timeout=5)  # welcome is consumed by phone()
                assert job["type"] == "job"
                assert job["pieces"] == 1
                await new.send_json({"type": "ready"})
                again = await next_piece(new)
                assert again["piece"] == held["piece"]
                await answer(new, again)
                while (await new.receive_json(timeout=5))["type"] != "finish":
                    pass
        return before["name"], before["token"]

    async def check_next_job_starts_at_zero(token):
        async with phone(party, token=token, mine=1) as (ws, _):
            job = await ws.receive_json(timeout=5)
            assert job["type"] == "job"
            assert job["pieces"] == 0
            await ws.send_json({"type": "ready"})
            await answer(ws, await next_piece(ws), value="3.0")
            while (await ws.receive_json(timeout=5))["type"] != "finish":
                pass

    results = []
    job = threading.Thread(target=lambda: results.extend(party.run(root, [4, 4])), daemon=True)
    job.start()
    name, token = asyncio.run(reload_mid_job())
    job.join(timeout=5)
    assert results == [2, 2]
    assert party.last_report.pieces == {name: 2}

    results.clear()
    job = threading.Thread(target=lambda: results.extend(party.run(root, [9])), daemon=True)
    job.start()
    asyncio.run(check_next_job_starts_at_zero(token))
    job.join(timeout=5)
    assert results == [3]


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
    shell = SimpleNamespace(kernel=object(), execution_count=1)
    monkeypatch.setitem(sys.modules, "IPython", SimpleNamespace(get_ipython=lambda: shell))
    monkeypatch.setitem(sys.modules, "IPython.display", display)
    monkeypatch.setattr(wizlets, "_party", None)
    party = Party(host="127.0.0.1", open_dashboard=False)
    monkeypatch.setattr(wizlets, "Party", lambda: party)
    monkeypatch.setattr(party, "_serve", lambda up, problem: up.set())
    monkeypatch.setattr(party, "run", lambda function, items: list(map(function, items)))

    cast_root = wizlets.cast(root)
    for execution in (1, 2):
        shell.execution_count = execution
        for _ in range(3):
            assert cast_root([4]) == [2]
        assert len(images) == execution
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


def test_no_join_hint_shows_once_unless_quiet_or_joined(party, monkeypatch, capsys):
    from concurrent.futures import CancelledError

    from wizlets import party as party_module

    monkeypatch.setattr(party_module, "NO_JOIN_HINT_AFTER", 0.05)

    def wait_and_cancel(seconds):
        future = asyncio.run_coroutine_threadsafe(
            party._run(
                1,
                title="wait",
                name="root",
                source="def root(n): return n",
                packages=[],
                items=["0"],
                view={"kind": "grid"},
                stop_when=None,
            ),
            party._loop,
        )
        time.sleep(seconds)
        future.cancel()
        with pytest.raises(CancelledError):
            future.result(timeout=2)
        deadline = time.monotonic() + 1.0
        while party._job is not None and time.monotonic() < deadline:
            time.sleep(0.01)
        assert party._job is None

    party.quiet = False
    wait_and_cancel(0.35)
    assert capsys.readouterr().out.count(party_module.NO_JOIN_HINT) == 1

    party.quiet = True
    wait_and_cancel(0.25)
    assert capsys.readouterr().out == ""

    async def wait_with_unready_wizlet():
        async with ClientSession() as session, session.ws_connect(f"{party.join_url}/ws"):
            await asyncio.to_thread(wait_and_cancel, 0.25)

    party.quiet = False
    asyncio.run(wait_with_unready_wizlet())
    assert party_module.NO_JOIN_HINT not in capsys.readouterr().out
