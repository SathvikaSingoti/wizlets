"""Pretend phones, so you can work on Wizlets with nothing but a laptop.

A fake wizlet speaks the same protocol as the join page and runs the same
runtime.py, just in normal Python instead of a browser. That makes it a lot
faster than a real phone, so use slow= when you want to see things happen.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
import time

from aiohttp import ClientSession

from . import runtime


async def join(url: str, slow: float = 1.0, quit_after: int | None = None) -> None:
    """Join a party and work until it ends, or vanish in the middle of a piece."""
    function = None
    problem = None
    accepted = 0
    async with ClientSession() as session, session.ws_connect(f"{url}/ws") as ws:
        await ws.send_json({"type": "ready"})
        async for packet in ws:
            message = json.loads(packet.data)
            if message["type"] == "job":
                try:
                    function, problem = runtime.load(message["source"], message["name"]), None
                except Exception as error:
                    problem = repr(error)
            elif message["type"] == "piece":
                accepted += 1
                if quit_after is not None and accepted > quit_after:
                    return
                began = time.perf_counter()
                # In a thread, so we keep answering the server's "still there?" pings.
                worked, text = (
                    (False, problem)
                    if problem
                    else await asyncio.to_thread(runtime.call, function, message["item"])
                )
                await asyncio.sleep((time.perf_counter() - began) * (slow - 1))
                await ws.send_json(
                    {
                        "type": "result" if worked else "error",
                        "job": message["job"],
                        "piece": message["piece"],
                        "value" if worked else "error": text,
                    }
                )


def spawn(url: str, slow: float = 1.0, quit_after: int | None = None) -> subprocess.Popen:
    """Start a fake wizlet in its own process, so each one gets its own CPU core."""
    command = [sys.executable, "-m", "wizlets.fake", url, "--slow", str(slow)]
    if quit_after is not None:
        command += ["--quit-after", str(quit_after)]
    return subprocess.Popen(command)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("url", help="the join link")
    parser.add_argument("--slow", type=float, default=1.0, help="how many times slower to be")
    parser.add_argument("--quit-after", type=int, help="disappear after this many pieces")
    options = parser.parse_args()
    try:
        asyncio.run(join(options.url, max(1.0, options.slow), options.quit_after))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
