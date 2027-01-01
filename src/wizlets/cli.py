"""The wizlets command."""

from __future__ import annotations

import argparse
import csv
import json
import time
from pathlib import Path

from . import JobError, Party, Report, __version__, demos, fake


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="wizlets", description="Turn every phone in the room into one computer."
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)

    show = commands.add_parser("demo", help="run a demo (leave out the name to see them all)")
    show.add_argument("name", nargs="?", choices=demos.names())
    show.add_argument("--wait-for", type=int, default=1, metavar="N", help="start with N wizlets")
    show.add_argument("--fake", type=int, default=0, metavar="N", help="add N pretend phones")
    show.add_argument("--slow", type=float, default=4.0, help="slow the pretend phones down")
    show.add_argument("--port", type=int, default=8765)
    show.add_argument("--host", default="0.0.0.0", help="127.0.0.1 keeps it on this laptop")
    show.add_argument("--public-url", help="your tunnel's address, if you use one")
    show.add_argument("--no-browser", action="store_true", help="don't open the dashboard")
    show.add_argument("--once", action="store_true", help="exit when the job is done")
    show.add_argument(
        "--save", type=_report_path, metavar="FILE", help="save the latest run as .json or .csv"
    )
    show.set_defaults(action=run_demo)

    bench = commands.add_parser("bench", help="measure the speedup with pretend phones")
    bench.add_argument("name", nargs="?", default="tune", choices=demos.names())
    bench.add_argument("--wizlets", default="1,2,4", help="how many to try, like 1,2,4")
    bench.set_defaults(action=run_bench)

    options = parser.parse_args(arguments)
    try:
        return options.action(options)
    except KeyboardInterrupt:
        print("\nBye, wizlets.")
        return 0


def _report_path(value: str) -> Path:
    path = Path(value)
    if path.suffix.lower() not in {".json", ".csv"}:
        raise argparse.ArgumentTypeError("file name must end in .json or .csv")
    return path


def _save_report(path: Path, demo: str, report: Report) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        if path.suffix.lower() == ".json":
            data = {"demo": demo, "seconds": report.seconds, "pieces": report.pieces}
            json.dump(data, stream, ensure_ascii=False, indent=2)
            return
        writer = csv.writer(stream)
        writer.writerow(["demo", "seconds", "wizlet", "pieces"])
        for name, pieces in report.pieces.items():
            writer.writerow([demo, report.seconds, name, pieces])


def run_demo(options: argparse.Namespace) -> int:
    if not options.name:
        for name in demos.names():
            print(f"  {name:<10} {demos.about(name)}")
        print("\nTry: wizlets demo fractal")
        return 0
    party = Party(
        host=options.host,
        port=options.port,
        public_url=options.public_url,
        open_dashboard=not options.no_browser,
    )
    try:
        party.start()
    except OSError as error:
        print(f"Couldn't start on port {options.port}: {error}\nTry another one with --port 9000")
        return 1
    helpers = []
    try:
        local = f"http://127.0.0.1:{party.port}/j/{party.join_url.rsplit('/', 1)[1]}"
        helpers = [fake.spawn(local, options.slow) for _ in range(options.fake)]
        while True:
            _play(party, demos.load(options.name), max(options.wait_for, options.fake))
            if options.save:
                try:
                    _save_report(options.save, options.name, party.last_report)
                except OSError as error:
                    print(f"Could not save {options.save}: {error}")
                    return 1
            if options.once:
                return 0
            input("\nPress Enter to go again, or Ctrl+C to stop. ")
    except JobError as error:
        print(f"\nThe demo failed on a phone:\n{error}")
        return 1
    finally:
        party.stop()
        for helper in helpers:
            helper.terminate()


def _play(party: Party, demo: demos.Demo, min_wizlets: int) -> None:
    results = party.run(
        demo.function,
        demo.items,
        title=demo.title,
        packages=demo.packages,
        view=demo.view,
        stop_when=demo.stop_when,
        min_wizlets=min_wizlets,
    )
    report = party.last_report
    print(f"\n{demo.wrap_up(results)}\nTook {report.seconds:.1f} seconds.\n")
    for name, pieces in report.pieces.items():
        print(f"  {name:<20} {pieces:>4} {'piece' if pieces == 1 else 'pieces'}")


def run_bench(options: argparse.Namespace) -> int:
    demo = demos.load(options.name)
    if demo.stop_when:
        print(f"{options.name} stops early when it gets lucky, so its times aren't comparable.")
        return 1
    print(f"{options.name}, {len(demo.items)} pieces. Pretend phones, so this measures")
    print("Wizlets's overhead and not how fast a real phone is.\n")
    began = time.perf_counter()
    for item in demo.items:
        demo.function(item)
    alone = time.perf_counter() - began
    print(f"  plain Python loop   {alone:6.1f} s")
    for count in map(int, options.wizlets.split(",")):
        with Party(host="127.0.0.1", port=0, open_dashboard=False, quiet=True) as party:
            helpers = [fake.spawn(party.join_url) for _ in range(count)]
            try:
                party.run(demo.function, demo.items, min_wizlets=count)
            finally:
                for helper in helpers:
                    helper.terminate()
        seconds = party.last_report.seconds
        label = f"{count} {'wizlet' if count == 1 else 'wizlets'}"
        print(f"  {label:<19} {seconds:6.1f} s   {alone / seconds:.1f}x")
    return 0
