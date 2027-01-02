"""The party: a small web server that phones join and jobs run on."""

from __future__ import annotations

import asyncio
import io
import json
import logging
import math
import re
import secrets
import shutil
import socket
import sys
import threading
import time
import webbrowser
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any

import segno
from aiohttp import ClientSession, WSMsgType, web
from aiohttp.http_exceptions import BadHttpMessage

from . import runtime
from .names import pick_colour, pick_name
from .packing import pack
from .scheduler import Scheduler

PYODIDE_VERSION = "314.0.8"
PYODIDE_URL = f"https://cdn.jsdelivr.net/pyodide/v{PYODIDE_VERSION}/full/"
MAX_MESSAGE_BYTES = 16 * 1024 * 1024
REPLACED = 4001  # close code: this wizard came back on a newer connection
NO_JOIN_HINT_AFTER = 20.0
NO_JOIN_HINT = (
    "Still waiting for a phone. Check it is on the same Wi-Fi, "
    "try a hotspot, or run with --fake 4 to try without a phone."
)
WEB = resources.files("wizlets") / "web"
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".wasm": "application/wasm",
    ".json": "application/json",
    ".woff2": "font/woff2",
}


class JobError(RuntimeError):
    """Your function raised an error on a phone. The message has its traceback."""


def _not_garbage(record: logging.LogRecord) -> bool:
    # Phone browsers often try https:// first, then fall back to http://. The
    # failed try shows up here as an unreadable request. It's harmless, so skip it.
    return not (record.exc_info and isinstance(record.exc_info[1], BadHttpMessage))


logging.getLogger("aiohttp.server").addFilter(_not_garbage)


@dataclass(eq=False)
class Peer:
    """One open browser page. Messages are queued so a slow page can't block the rest."""

    ws: web.WebSocketResponse
    outbox: asyncio.Queue[str] = field(default_factory=asyncio.Queue)

    def send(self, **message: Any) -> None:
        self.outbox.put_nowait(json.dumps(message, separators=(",", ":")))

    async def pump(self) -> None:
        ws, outbox = self.ws, self.outbox  # a wizlet gets new ones when it comes back
        while True:
            await ws.send_str(await outbox.get())


@dataclass(eq=False)
class Wizlet(Peer):
    id: str = ""
    name: str = ""
    colour: str = ""
    ready: bool = False
    busy: bool = False
    pieces: int = 0

    def public(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "colour": self.colour,
            "ready": self.ready,
            "pieces": self.pieces,
        }


@dataclass(eq=False)
class Job:
    title: str
    name: str
    source: str
    packages: list[str]
    items: list[str]
    view: dict[str, Any]
    stop_when: Callable[[Any], bool] | None
    scheduler: Scheduler
    finished: asyncio.Future[None]
    id: str = field(default_factory=lambda: secrets.token_hex(4))
    started: float | None = None
    results: dict[int, Any] = field(default_factory=dict)
    shown: dict[int, str] = field(default_factory=dict)
    owners: dict[int, Wizlet] = field(default_factory=dict)

    def public(self) -> dict[str, Any]:
        return {"id": self.id, "title": self.title, "total": len(self.items), "view": self.view}


@dataclass
class Report:
    """How the last job went. pieces maps each wizlet's name to how many it finished."""

    seconds: float
    pieces: dict[str, int]


class Party:
    """Hosts the join page, the dashboard and the jobs."""

    def __init__(
        self,
        host: str = "0.0.0.0",
        port: int = 8765,
        public_url: str | None = None,
        open_dashboard: bool = True,
        quiet: bool = False,
    ) -> None:
        self.host = host
        self.port = port
        self.public_url = public_url.rstrip("/") if public_url else None
        self.open_dashboard = open_dashboard
        self.quiet = quiet
        self._qr_execution: int | None = None
        self._progress = ""  # the live line that's on screen now, if any
        self.last_report: Report | None = None

        self._join_key = secrets.token_urlsafe(6)
        self._host_key = secrets.token_urlsafe(16)
        self._wizlets: dict[str, Wizlet] = {}
        self._known: dict[str, Wizlet] = {}  # token -> wizlet, including the ones who left
        self._closing: set[asyncio.Task[bool]] = set()
        self._watchers: set[Peer] = set()
        self._job: Job | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._stop: asyncio.Event | None = None
        self._downloads: dict[str, asyncio.Lock] = {}

    # ---- the part you call from normal Python ----

    @property
    def join_url(self) -> str:
        address = "127.0.0.1" if self.host in ("127.0.0.1", "localhost") else _lan_address()
        return f"{self.public_url or f'http://{address}:{self.port}'}/j/{self._join_key}"

    @property
    def dashboard_url(self) -> str:
        return f"http://127.0.0.1:{self.port}/d/{self._host_key}"

    def start(self) -> Party:
        if self._thread:
            return self
        up = threading.Event()
        problem: list[BaseException] = []
        self._thread = threading.Thread(target=self._serve, args=(up, problem), daemon=True)
        self._thread.start()
        up.wait()
        if problem:
            self._thread = None
            raise problem[0]
        if not self.quiet:
            self._print_invite()
        if self.open_dashboard:
            webbrowser.open(self.dashboard_url)
        return self

    def stop(self) -> None:
        if self._thread and self._loop and self._stop:
            self._loop.call_soon_threadsafe(self._stop.set)
            self._thread.join(timeout=5)
            self._thread = None

    def __enter__(self) -> Party:
        return self.start()

    def __exit__(self, *_: object) -> None:
        self.stop()

    def run(
        self,
        function: Callable[[Any], Any],
        items: Iterable[Any],
        *,
        title: str | None = None,
        packages: Iterable[str] = (),
        view: dict[str, Any] | None = None,
        stop_when: Callable[[Any], bool] | None = None,
        min_wizlets: int = 1,
    ) -> list[Any]:
        """Run function(item) for every item, across every phone. Blocks until done.

        Results come back in the same order as the items. With stop_when, the job
        ends as soon as one result matches, and unfinished pieces are None.
        """
        source = pack(function)
        encoded = [runtime.encode(item) for item in items]
        if not encoded:
            return []
        self.start()
        work = self._run(
            min_wizlets,
            title=title or function.__name__,
            name=function.__name__,
            source=source,
            packages=list(packages),
            items=encoded,
            view=view or {"kind": "grid"},
            stop_when=stop_when,
        )
        waiting = asyncio.run_coroutine_threadsafe(work, self._loop)
        try:
            while True:
                try:
                    # Short waits, so Ctrl+C works on Windows too.
                    return waiting.result(timeout=0.2)
                except TimeoutError:
                    if waiting.done():
                        raise
        except KeyboardInterrupt:
            waiting.cancel()
            raise

    # ---- jobs ----

    async def _run(self, min_wizlets: int, **details: Any) -> list[Any]:
        if self._job:
            raise RuntimeError("This party is already running a job. Wait for it to finish.")
        total = len(details["items"])
        finished = asyncio.get_running_loop().create_future()
        job = self._job = Job(scheduler=Scheduler(total), finished=finished, **details)
        self._tell_watchers(type="job", job=job.public(), needs=min_wizlets)
        for wizlet in self._known.values():
            wizlet.busy = False
            wizlet.pieces = 0
        for wizlet in self._wizlets.values():
            self._send_job(wizlet)
        try:
            wait_started = time.monotonic()
            hinted = False
            while sum(wizlet.ready for wizlet in self._wizlets.values()) < min_wizlets:
                if (
                    not hinted
                    and not self._wizlets
                    and time.monotonic() - wait_started >= NO_JOIN_HINT_AFTER
                ):
                    self._say(NO_JOIN_HINT)
                    hinted = True
                await asyncio.sleep(0.1)
            job.started = time.monotonic()
            self._tell_watchers(type="go")
            while not finished.done():
                self._show_progress()
                self._hand_out_work()  # also wakes idle wizlets when a straggler appears
                await asyncio.wait([finished], timeout=0.5)
            finished.result()  # raises if the job failed
            seconds = time.monotonic() - job.started
            self.last_report = Report(seconds, _score(job))
            self._tell_watchers(type="finish", seconds=seconds)
            return [job.results.get(piece) for piece in range(total)]
        except Exception as error:
            self._tell_watchers(type="failed", error=str(error))
            raise
        finally:
            self._end_progress()
            self._job = None
            for wizlet in self._wizlets.values():
                wizlet.send(type="finish")

    def _send_job(self, wizlet: Wizlet) -> None:
        if job := self._job:
            wizlet.send(
                type="job",
                job=job.id,
                title=job.title,
                name=job.name,
                source=job.source,
                packages=job.packages,
                pieces=wizlet.pieces,
            )

    def _hand_out_work(self) -> None:
        job = self._job
        if not job or job.started is None or job.finished.done():
            return
        for wizlet in self._wizlets.values():
            if not wizlet.ready or wizlet.busy:
                continue
            piece = job.scheduler.next_piece(wizlet.id, time.monotonic())
            if piece is not None:
                wizlet.busy = True
                wizlet.send(type="piece", job=job.id, piece=piece, item=job.items[piece])
                self._tell_watchers(type="start", piece=piece, wizlet=wizlet.id)

    def _on_result(self, job: Job, wizlet: Wizlet, piece: int, text: str) -> None:
        value = runtime.decode(text)
        wizlet.busy = False
        if job.scheduler.complete(wizlet.id, piece, time.monotonic()).accepted:
            wizlet.pieces += 1
            job.results[piece] = value
            job.owners[piece] = wizlet
            if job.view["kind"] != "grid":  # the plain grid only needs to know who did it
                job.shown[piece] = text
            self._tell_watchers(
                type="done", piece=piece, wizlet=wizlet.id, value=job.shown.get(piece)
            )
            try:
                enough = job.scheduler.finished or (job.stop_when and job.stop_when(value))
            except Exception as error:  # stop_when is the user's code
                job.finished.set_exception(error)
                return
            if enough:
                job.finished.set_result(None)
        self._hand_out_work()

    def _on_error(self, job: Job, wizlet: Wizlet, piece: int, text: str) -> None:
        wizlet.busy = False
        if job.scheduler.fail(wizlet.id, piece).job_failed:
            job.finished.set_exception(JobError(text))
        self._hand_out_work()

    # ---- web pages and sockets ----

    def _serve(self, up: threading.Event, problem: list[BaseException]) -> None:
        async def main() -> None:
            self._loop = asyncio.get_running_loop()
            self._stop = asyncio.Event()
            app = web.Application()
            app.add_routes(
                [
                    web.get(f"/j/{self._join_key}", self._join_page),
                    web.get(f"/j/{self._join_key}/ws", self._wizlet_socket),
                    web.get(f"/d/{self._host_key}", self._dashboard_page),
                    web.get(f"/d/{self._host_key}/ws", self._watcher_socket),
                    web.get("/static/{name}", self._static),
                    web.get("/pyodide/{name}", self._pyodide),
                ]
            )
            runner = web.AppRunner(app, access_log=None)
            await runner.setup()
            try:
                await web.TCPSite(runner, self.host, self.port).start()
                self.port = runner.addresses[0][1]  # port 0 means "pick one for me"
                up.set()
                await self._stop.wait()
                for peer in [*self._wizlets.values(), *self._watchers]:
                    await peer.ws.close()
            finally:
                await runner.cleanup()

        try:
            asyncio.run(main())
        except BaseException as error:
            problem.append(error)
            up.set()

    async def _join_page(self, _: web.Request) -> web.Response:
        return _web_file("join.html")

    async def _dashboard_page(self, _: web.Request) -> web.Response:
        return _web_file("dashboard.html")

    async def _static(self, request: web.Request) -> web.Response:
        name = request.match_info["name"]
        if name == "runtime.py":
            path = resources.files("wizlets") / "runtime.py"
            return web.Response(text=path.read_text("utf-8"), headers={"Cache-Control": "no-store"})
        if not re.fullmatch(r"[a-z]+\.(js|css|woff2)", name) or not (WEB / name).is_file():
            raise web.HTTPNotFound()
        return _web_file(name)

    async def _pyodide(self, request: web.Request) -> web.StreamResponse:
        """Download Pyodide once, then share it over the local network.

        Twenty phones each pulling several MB from the internet would be slow, and
        this way phones on a hotspot with no data can still join.
        """
        name = request.match_info["name"]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", name):
            raise web.HTTPNotFound()
        path = Path.home() / ".cache" / "wizlets" / f"pyodide-{PYODIDE_VERSION}" / name
        async with self._downloads.setdefault(name, asyncio.Lock()):
            if not path.is_file():
                async with ClientSession() as session, session.get(PYODIDE_URL + name) as answer:
                    if answer.status != 200:
                        raise web.HTTPNotFound()
                    data = await answer.read()
                path.parent.mkdir(parents=True, exist_ok=True)
                partial = path.with_name(path.name + ".part")
                partial.write_bytes(data)
                partial.replace(path)
        kind = CONTENT_TYPES.get(path.suffix, "application/octet-stream")
        headers = {"Content-Type": kind, "Cache-Control": "public, max-age=31536000, immutable"}
        return web.FileResponse(path, headers=headers)

    async def _wizlet_socket(self, request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(heartbeat=8, max_msg_size=MAX_MESSAGE_BYTES)
        await ws.prepare(request)
        wizlet = self._join(ws, request.query.get("token", ""), "mine" in request.query)
        pump = asyncio.create_task(wizlet.pump())
        try:
            async for packet in ws:
                if wizlet.ws is not ws:
                    break  # replaced by a newer connection
                if packet.type is not WSMsgType.TEXT:
                    continue
                try:
                    self._on_message(wizlet, json.loads(packet.data))
                except (KeyError, TypeError, ValueError):
                    break  # not speaking our language, so show them the door
        finally:
            pump.cancel()
            if wizlet.ws is ws:
                self._leave(wizlet)
        return ws

    def _join(self, ws: web.WebSocketResponse, token: str, mine: bool) -> Wizlet:
        """Give a known token its wizard back, or make a new one.

        Tabs in one browser share a token, so if its wizard is still connected, only
        the tab it belongs to (mine) can take it over. Any other tab gets a new wizard.
        """
        wizlet = self._known.get(token)
        if wizlet and wizlet.id in self._wizlets:
            if mine:
                # The phone is back before we noticed that its old connection died.
                closing = asyncio.create_task(wizlet.ws.close(code=REPLACED))
                self._closing.add(closing)
                closing.add_done_callback(self._closing.discard)
                self._leave(wizlet)
            else:
                wizlet = None
        returning = wizlet is not None
        if wizlet:
            wizlet.ws, wizlet.outbox = ws, asyncio.Queue()
            wizlet.ready = wizlet.busy = False
        else:
            token = secrets.token_urlsafe(16)
            wizlet = self._known[token] = Wizlet(
                ws,
                id=secrets.token_hex(4),
                # Skip the names of wizlets who left too, because they may come back.
                name=pick_name({other.name for other in self._known.values()}),
                colour=pick_colour([other.colour for other in self._wizlets.values()]),
            )
        self._wizlets[wizlet.id] = wizlet
        wizlet.send(type="welcome", name=wizlet.name, colour=wizlet.colour, token=token)
        self._send_job(wizlet)
        self._tell_watchers(type="join", wizlet=wizlet.public())
        what = "is back" if returning else "joined"
        self._say(f"+ {wizlet.name} {what} ({len(self._wizlets)} here)")
        return wizlet

    def _leave(self, wizlet: Wizlet) -> None:
        del self._wizlets[wizlet.id]
        returned = self._job.scheduler.leave(wizlet.id) if self._job else []
        self._tell_watchers(type="leave", wizlet=wizlet.id, returned=returned)
        self._say(f"- {wizlet.name} left ({len(self._wizlets)} here)")
        self._hand_out_work()

    def _on_message(self, wizlet: Wizlet, message: dict[str, Any]) -> None:
        if message["type"] == "ready":
            if not wizlet.ready:
                self._say(f"{wizlet.name} is ready")
            wizlet.ready = True
            self._tell_watchers(type="ready", wizlet=wizlet.id)
            self._hand_out_work()
            return
        job = self._job
        if not job or message["job"] != job.id or job.finished.done():
            return  # an answer to a job that's already over
        if message["type"] == "result":
            self._on_result(job, wizlet, int(message["piece"]), message["value"])
        elif message["type"] == "error":
            self._on_error(job, wizlet, int(message["piece"]), str(message["error"]))

    async def _watcher_socket(self, request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(heartbeat=20)
        await ws.prepare(request)
        watcher = Peer(ws)
        watcher.send(**self._everything_so_far())
        self._watchers.add(watcher)
        pump = asyncio.create_task(watcher.pump())
        try:
            async for _ in ws:
                pass
        finally:
            pump.cancel()
            self._watchers.discard(watcher)
        return ws

    def _everything_so_far(self) -> dict[str, Any]:
        """Lets a dashboard opened (or refreshed) mid-job catch up."""
        job = self._job
        wizlets = {wizlet.id: wizlet.public() for wizlet in self._wizlets.values()}
        state: dict[str, Any] = {
            "type": "hello",
            "url": self.join_url,
            "qr": _qr_svg(self.join_url),
            "here": list(wizlets),
        }
        if job:
            wizlets |= {wizlet.id: wizlet.public() for wizlet in job.owners.values()}
            state["job"] = job.public()
            state["elapsed"] = time.monotonic() - job.started if job.started else None
            state["running"] = [[p, f] for p, on in job.scheduler.running.items() for f in on]
            state["done"] = [[p, wizlet.id, job.shown.get(p)] for p, wizlet in job.owners.items()]
        state["wizlets"] = list(wizlets.values())
        return state

    def _tell_watchers(self, **message: Any) -> None:
        for watcher in self._watchers:
            watcher.send(**message)

    # ---- terminal ----

    def _say(self, text: str) -> None:
        if self.quiet:
            return
        line = self._progress
        if line:  # wipe the live line, print above it, then put it back
            print(f"\r{' ' * len(line)}\r", end="")
        print(f"  {text}", flush=True)
        if line:
            print(line, end="", flush=True)

    def _show_progress(self, estimate: bool = True) -> None:
        """Draw or redraw the live line. Only a terminal can redraw, so skip pipes and files."""
        job = self._job
        if self.quiet or not job or job.started is None:
            return
        if not sys.stdout or not sys.stdout.isatty():
            return
        elapsed = time.monotonic() - job.started if estimate else None
        line = "  " + _progress_text(len(job.results), len(job.items), len(self._wizlets), elapsed)
        # A line that wraps can't be redrawn, so cut it to fit a narrow window.
        line = line[: shutil.get_terminal_size().columns - 1]
        # Spaces cover what's left of a longer line. No ANSI codes, for older Windows terminals.
        print(f"\r{line.ljust(len(self._progress))}\r{line}", end="", flush=True)
        self._progress = line

    def _end_progress(self) -> None:
        """Leave the final count on screen and move to a fresh line."""
        if self._progress:
            self._show_progress(estimate=False)
            print(flush=True)
            self._progress = ""

    def _print_invite(self) -> None:
        if not self._display_notebook_qr():
            self._print_terminal_qr()
        print(f"  Scan to join: {self.join_url}")
        print(f"  Dashboard:    {self.dashboard_url}\n", flush=True)

    def _display_notebook_qr(self) -> bool:
        if self.quiet or "IPython" not in sys.modules:
            return False
        from IPython import get_ipython

        shell = get_ipython()
        if getattr(shell, "kernel", None) is None:
            return False
        execution = getattr(shell, "execution_count", None)
        if execution is not None and execution == self._qr_execution:
            return True

        from IPython.display import Image, display

        image = io.BytesIO()
        segno.make(self.join_url, error="m").save(image, kind="png", scale=6)
        display(Image(data=image.getvalue()))
        self._qr_execution = execution
        return True

    def _print_terminal_qr(self) -> None:
        drawing = io.StringIO()
        segno.make(self.join_url, error="m").terminal(out=drawing, compact=True, border=2)
        try:
            print(drawing.getvalue())
        except UnicodeEncodeError:
            print("  (this terminal can't draw the QR code, scan it from the dashboard)")


def _score(job: Job) -> dict[str, int]:
    score: dict[str, int] = {}
    for wizlet in job.owners.values():
        score[wizlet.name] = score.get(wizlet.name, 0) + 1
    return dict(sorted(score.items(), key=lambda pair: -pair[1]))


def _progress_text(done: int, total: int, here: int, elapsed: float | None) -> str:
    """Like "137/200 pieces · 4 wizlets · about 20 s left"."""
    parts = [
        f"{done}/{total} {'piece' if total == 1 else 'pieces'}",
        f"{here} {'wizlet' if here == 1 else 'wizlets'}",
    ]
    # No guess until something is done, or while there's nobody to do the rest.
    if elapsed is not None and here and 0 < done < total:
        left = math.ceil(elapsed / done * (total - done))
        parts.append(f"about {left} s left" if left < 60 else f"about {round(left / 60)} min left")
    return " · ".join(parts)


def _web_file(name: str) -> web.Response:
    kind = CONTENT_TYPES["." + name.rsplit(".", 1)[1]]
    headers = {"Content-Type": kind, "Cache-Control": "no-store"}
    return web.Response(body=(WEB / name).read_bytes(), headers=headers)


def _qr_svg(url: str) -> str:
    return segno.make(url, error="m").svg_inline(border=0, dark="#141c44", omitsize=True)


def _lan_address() -> str:
    """This laptop's address on the network. No packets are actually sent."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("10.255.255.255", 1))
            return probe.getsockname()[0]
        except OSError:
            return "127.0.0.1"
