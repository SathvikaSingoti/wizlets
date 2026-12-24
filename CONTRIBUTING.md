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

## Pick something

1. Find an [open issue](https://github.com/SathvikaSingoti/wizlets/issues) and comment that you'd like it. Wait to be assigned, so two people don't do the same work.
2. If you go quiet for five days, it opens up again. No hard feelings.
3. Got your own idea? Open an issue first so we can agree on it.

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

- One change per pull request, with a test if it changes behaviour.
- If it changes how something looks, add a screenshot.
- Using AI tools is fine. You should still be able to explain every line, because I'll ask.

I try to reply within a day.
