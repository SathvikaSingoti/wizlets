"""Jobs that carry on after a crash. Saved in tmp_path, never in your real home folder."""

import asyncio
import contextlib
import errno
import io
import os
import subprocess
import sys
import threading
import time

import pytest
from aiohttp import ClientSession

from wizlets import Party, fake, runtime, saves
from wizlets.packing import pack
from wizlets.party import PYODIDE_VERSION, Wizlet

SCRIPT = """
LIMIT = 10


def helper(n):
    return n + LIMIT


def spell(n):
    return helper(n) * 2
"""

# The packages come from a set, because its order changes from one process to the next.
WHERE = """
from wizlets import demos, runtime, saves
from wizlets.packing import pack

demo = demos.load("fractal", quick=True)
packages = list({"numpy", "scipy", "pandas", "sympy"})
items = [runtime.encode(item) for item in demo.items]
print(saves.path_for("1.0", pack(demo.function), "paint", packages, items).name)
"""


@pytest.fixture(autouse=True)
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(saves, "folder", lambda: tmp_path / "jobs")
    return tmp_path / "jobs"


@pytest.fixture
def sent(monkeypatch):
    """The number of every piece that goes out to a phone."""
    pieces = []
    send = Wizlet.send

    def spy(self, **message):
        if message["type"] == "piece":
            pieces.append(message["piece"])
        send(self, **message)

    monkeypatch.setattr(Wizlet, "send", spy)
    return pieces


def square(n):
    return n * n


@contextlib.contextmanager
def new_party(quiet=True):
    with Party(host="127.0.0.1", port=0, open_dashboard=False, quiet=quiet) as party:
        alarm = threading.Timer(60, party.stop)  # fail, rather than wait for a phone forever
        alarm.daemon = True
        alarm.start()
        try:
            yield party
        finally:
            alarm.cancel()


def start_script(*job, quiet=True, **options):
    """What a restart looks like: a new party with a new phone, then the same job."""
    with new_party(quiet) as party:
        phone = fake.spawn(party.join_url)
        try:
            return party.run(*job, **options)
        finally:
            phone.terminate()
            phone.wait()


def save(items, results):
    """Leave behind what an earlier run of square() would have saved."""
    items = [runtime.encode(item) for item in items]
    path = saves.path_for(PYODIDE_VERSION, pack(square), "square", [], items)
    for piece, result in results.items():
        saves.add(path, piece, runtime.encode(result))


def saved_as(tmp_path, script=SCRIPT, packages=("numpy",), items=("1", "2")):
    """The file a job from this script would get."""
    file = tmp_path / f"script{len(list(tmp_path.iterdir()))}.py"
    file.write_text(script)
    names = {}
    exec(compile(script, file, "exec"), names)
    return saves.path_for("1.0", pack(names["spell"]), "spell", packages, items)


def test_after_a_crash_only_the_missing_pieces_are_sent(sent, capsys):
    def crash(result):
        if result == 49:
            raise RuntimeError("out of battery")

    with pytest.raises(RuntimeError, match="battery"):
        start_script(square, range(20), stop_when=crash, resume=True)
    assert sent == list(range(8))
    sent.clear()
    looks = {"title": "A better title", "view": {"kind": "hunt"}}  # still the same job
    results = start_script(square, range(20), **looks, resume=True, quiet=False)
    assert results == [n * n for n in range(20)]
    assert sent == list(range(8, 20))
    assert "8 of 20 pieces" in capsys.readouterr().out


def test_a_changed_job_starts_fresh(sent):
    start_script(square, range(5), resume=True)
    start_script(square, range(6), resume=True)
    assert sent == [*range(5), *range(6)]


@pytest.mark.parametrize(
    ("before", "after"),
    [("* 2", "* 3"), ("n + LIMIT", "n - LIMIT"), ("LIMIT = 10", "LIMIT = 11")],
    ids=["function", "helper", "constant"],
)
def test_editing_the_code_makes_a_new_job(tmp_path, before, after):
    assert saved_as(tmp_path, SCRIPT.replace(before, after)) != saved_as(tmp_path)


def test_other_packages_or_items_make_a_new_job(tmp_path):
    assert saved_as(tmp_path, packages=["scipy"]) != saved_as(tmp_path)
    assert saved_as(tmp_path, items=["1", "3"]) != saved_as(tmp_path)
    assert saved_as(tmp_path, items=["2", "1"]) != saved_as(tmp_path)


def test_a_comment_does_not_make_a_new_job(tmp_path):
    tidied = SCRIPT.replace("return n + LIMIT", "# Not too much.\n    return n+LIMIT")
    assert saved_as(tmp_path, tidied) == saved_as(tmp_path)


def test_every_process_finds_the_same_file():
    command = [sys.executable, "-c", WHERE]
    seeds = [os.environ | {"PYTHONHASHSEED": seed} for seed in "123"]
    assert len({subprocess.check_output(command, env=seed) for seed in seeds}) == 1


def test_a_line_the_crash_cut_short_is_skipped(folder):
    path = folder / "job.jsonl"
    saves.add(path, 0, "10")
    saves.add(path, 1, "11")
    path.write_bytes(path.read_bytes()[:-3])
    assert saves.load(path, 3) == {0: ("10", 10)}
    saves.add(path, 2, "12")
    assert saves.load(path, 3) == {0: ("10", 10), 2: ("12", 12)}


def test_lines_that_make_no_sense_are_skipped(folder):
    path = folder / "job.jsonl"
    for piece, text in [(-1, "1"), (3, "1"), (0, "oops"), (1, '{"__bytes__":"a"}'), (2, "5")]:
        saves.add(path, piece, text)
    assert saves.load(path, 3) == {2: ("5", 5)}


@pytest.mark.parametrize(
    ("saved", "options"),
    [({0: 0, 1: 1, 2: 4}, {}), ({1: 1}, {"stop_when": lambda n: n == 1})],
    ids=["everything", "the answer"],
)
def test_no_phone_is_needed_when_the_saved_pieces_are_enough(saved, options):
    save(range(3), saved)
    with new_party() as party:
        results = party.run(square, range(3), **options, resume=True)
    assert results == [saved.get(piece) for piece in range(3)]
    assert party.last_report.pieces == {}


def test_nothing_is_saved_or_read_unless_you_ask(folder):
    start_script(square, range(3))
    assert not folder.exists()
    save(range(3), {0: 99})
    assert start_script(square, range(3)) == [0, 1, 4]


def test_a_full_disk_does_not_stop_the_job(monkeypatch, capsys):
    tried = []
    add = saves.add

    def fill_up(path, piece, text):
        tried.append(piece)
        if piece == 2:
            raise OSError(errno.ENOSPC, "No space left on device")
        add(path, piece, text)

    monkeypatch.setattr(saves, "add", fill_up)
    results = start_script(square, range(9), resume=True, quiet=False)
    assert results == [n * n for n in range(9)]
    assert tried == [0, 1, 2]
    assert capsys.readouterr().out.count("No space left on device") == 1


def test_a_reason_the_terminal_cannot_print_does_not_stop_the_job(monkeypatch):
    def fail(path, piece, text):
        raise OSError(errno.ENOSPC, "No space left on device", "घर")

    terminal = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")  # a pipe on Windows, say
    monkeypatch.setattr(sys, "stdout", terminal)
    monkeypatch.setattr(saves, "add", fail)
    assert start_script(square, range(3), resume=True, quiet=False) == [0, 1, 4]
    assert b"No space left on device" in terminal.buffer.getvalue()


def test_saves_nobody_used_for_a_month_are_removed(folder):
    for name, days in (("old", 31), ("older", 40), ("recent", 29)):
        saves.add(folder / f"{name}.jsonl", 0, "1")
        then = time.time() - days * 24 * 60 * 60
        os.utime(folder / f"{name}.jsonl", (then, then))
    assert saves.load(folder / "old.jsonl", 1)  # in use again, so this one stays
    assert {path.stem for path in folder.iterdir()} == {"old", "recent"}


def test_dashboards_show_saved_pieces_as_nobodys():
    save(range(3), {0: 0, 1: 1})

    async def watch(party):
        async with ClientSession() as session:
            early = await session.ws_connect(f"{party.dashboard_url}/ws")
            await early.receive_json()
            job = asyncio.create_task(
                asyncio.to_thread(party.run, square, range(3), view={"kind": "hunt"}, resume=True)
            )
            at_the_start = (await early.receive_json())["saved"]
            late = await session.ws_connect(f"{party.dashboard_url}/ws")
            after_a_refresh = (await late.receive_json())["done"]
            phone = asyncio.create_task(fake.join(party.join_url))
            await job
            phone.cancel()
            return at_the_start, after_a_refresh

    with new_party() as party:
        at_the_start, after_a_refresh = asyncio.run(watch(party))
    assert at_the_start == after_a_refresh == [[0, None, "0"], [1, None, "1"]]
