# Contributing to Wizlets

Glad you're here. This works on one laptop, no phone needed.

## Set up

```sh
git clone https://github.com/YOUR-NAME/wizlets
cd wizlets
python -m venv .venv
source .venv/bin/activate      # on Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest
wizlets demo fractal --fake 4
```

If the tests pass and tiles start appearing, you're ready.

## Claim an issue

1. Find an [open issue](https://github.com/SathvikaSingoti/wizlets/issues) with no one assigned. If it's your first time here, start with one labelled `Easy`.
2. Comment that you'd like it, and say in a line how you'd go about it. Wait until I assign you before you start, so two people don't do the same work.
3. Take one issue at a time. Once your pull request is merged, pick the next one.
4. If there's no pull request or update after **five days**, I'll open the issue up for someone else. No hard feelings, and you can always ask for it back. If you need more time, just say so in the issue.
5. Got your own idea? Open an issue first so we can agree on it before you build it.

Stuck, or not sure what an issue means? Ask in the issue itself, or in [Discussions](https://github.com/SathvikaSingoti/wizlets/discussions).

### What the labels mean

| Label | Roughly |
|---|---|
| `Easy` | A few hours. One or two files, and the issue says where to look. |
| `Medium` | A day or two. You'll need to read a couple of files first. |
| `Hard` | Touches the scheduler or how phones and the laptop talk. Talk it through in the issue first. |
| `good first issue` | A good place to start if you're new to open source. |

### KWoC and SWoC

- **KWoC** counts your merged pull requests by itself. Open them from the GitHub account you registered with, and don't change your username during the program.
- **SWoC** scores by difficulty: Easy +20, Medium +30, Hard +40. I add `SWoC27` and the level to your pull request when I merge it, so you don't need to ask.

## Add a demo

This is the best first contribution. Create `src/wizlets/demos/yourdemo.py`:

```python
"""Estimate pi by throwing darts. This line shows up in `wizlets demo`."""

import random

from . import Demo


def throw(job):
    seed, darts = job
    dice = random.Random(seed)
    return sum(dice.random() ** 2 + dice.random() ** 2 < 1 for _ in range(darts))


def demo(quick=False):
    darts = 1_000 if quick else 1_000_000
    pieces = 200
    return Demo(
        title="Throwing darts at pi",
        function=throw,
        items=[(seed, darts) for seed in range(pieces)],
        wrap_up=lambda hits: f"Pi is about {4 * sum(hits) / (darts * pieces):.5f}",
    )
```

It's found automatically and tested by `test_every_demo_runs`. Aim for pieces that take 0.05 to 0.5 seconds on a laptop, since phones are several times slower.

`view` picks how the dashboard draws it: `grid` (the default), `hunt`, `image` or `heat`. The existing demos show how each one works.

## Where things are

| File | What it does |
|---|---|
| `scheduler.py` | decides who works on what |
| `party.py` | the web server, connections and jobs |
| `packing.py` | turns your function into text |
| `runtime.py` | runs on each phone |
| `fake.py` | pretend phones |
| `web/join.*`, `web/worker.js` | the page phones see |
| `web/dashboard.*` | the big screen |

## Before you open a pull request

```sh
ruff format .
ruff check .
pytest
```

- Work on a branch in your fork, not on `main`.
- One change per pull request, with a test if it changes behaviour.
- Write `Closes #12` (your issue's number) in the description, so the issue closes when it's merged.
- If it changes how something looks, add a screenshot or a short screen recording.
- Fill in the pull request template. It's short.

## How review works

I usually reply within two days. If it's been three and you haven't heard from me, ping me in the pull request.

I'll leave comments on specific lines. Push your fixes to the same branch and the pull request updates by itself, so there's no need to open a new one. Most pull requests take a round or two, and that's normal. When it's ready, I squash-merge it, so your commits can be as messy as you like.

## Using AI tools

That's fine. Read and run everything you send, and be ready to explain it in review. Pull requests that clearly weren't read or tested get closed, and you're welcome to try again.

## Be kind

Everyone here follows the [code of conduct](CODE_OF_CONDUCT.md).
