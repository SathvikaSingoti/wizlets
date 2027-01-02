# Wizlets

**Turn every phone in the room into one computer.** One big spell, a room full of tiny wizards.

Run a Python script, show a QR code, and everyone who scans it helps finish the job from their browser. Nobody installs anything.

![The dashboard: seven little wizards on a snowy hill, conjuring a fractal piece by piece](docs/images/fractal.jpg)

```python
import wizlets


@wizlets.cast
def slow_square(n):
    return sum(n for _ in range(n))


print(slow_square(range(2000)))
```

The last line prints a QR code. Every phone that scans it becomes a wizlet, which means it runs `slow_square` for you. You get the results back in order, like a normal list.

## Try it

You need Python 3.11 or newer.

```sh
git clone https://github.com/SathvikaSingoti/wizlets
cd wizlets
pip install -e .
wizlets demo fractal
```

Scan the code with a phone on the same Wi-Fi. No phone nearby? Use pretend ones:

```sh
wizlets demo fractal --fake 4
```

These demos come with it:

| Demo | What the phones do |
|---|---|
| `birthday` | fill rooms with random birthdays to see how soon two people share one |
| `doors` | play a game show millions of times to see if you should switch doors |
| `fractal` | conjure one big picture, tile by tile |
| `lock` | race to break a lock by guessing its five-letter word |
| `primes` | hunt for prime numbers, each in a different stretch |
| `tune` | each brew a small neural network with different settings |
| `words` | count the words in a Sherlock Holmes book, a few pages each |

## In a Jupyter notebook

Install Wizlets in the notebook kernel, then run this cell:

```python
import wizlets


@wizlets.cast
def square(n):
    return n * n


square(range(5))
```

The QR image appears once per cell run, even in a loop. Scan it with a phone on the same Wi-Fi. The cell waits for a phone and returns `[0, 1, 4, 9, 16]`. Run it again to reuse the same party and show the code again. Keep the notebook on your laptop so phones can reach it.

## What it's good at

Work that is **slow** and **splits into independent pieces**: rendering, simulations, brute-force searches, trying many model settings. A computer lab full of ordinary PCs works as well as a room full of phones, since all they need is a browser.

It's the wrong tool when pieces take a few milliseconds (sending them costs more than doing them), when pieces need to talk to each other, or when one fast laptop would do. Python in a browser is also several times slower than normal Python, so one phone won't beat your laptop. Ten might.

Here's the `tune` demo with pretend phones on one 12-thread laptop. This shows what Wizlets itself costs, not how fast phones are:

| | Seconds | Speedup |
|---|---|---|
| Plain Python loop | 6.6 | |
| 1 wizlet | 6.6 | 1.0x |
| 2 wizlets | 3.5 | 1.9x |
| 4 wizlets | 2.1 | 3.2x |
| 8 wizlets | 1.5 | 4.5x |

Measure your own with `wizlets bench tune`.

## How it works

1. **Your function becomes text.** Wizlets reads its source and brings along the imports, constants and helper functions it uses.
2. **Phones join.** The page they open loads [Pyodide](https://pyodide.org), which is Python compiled to WebAssembly. Your laptop downloads it once (13 MB) and shares it over the Wi-Fi.
3. **Phones ask for pieces.** Fast ones ask more often, so they do more.
4. **Phones leave.** Batteries die and people walk off. Only the hat stays behind. Their pieces go to someone else, and when the queue is empty, idle phones double up on the slowest pieces.

The interesting part is [`scheduler.py`](src/wizlets/scheduler.py). It's under 120 lines and has no networking in it.

## Using it in your own code

```python
import wizlets


@wizlets.cast(title="Rolling dice", packages=["numpy"], min_wizlets=3)
def average_roll(seed):
    import numpy as np

    return float(np.random.default_rng(seed).integers(1, 7, 1_000_000).mean())


averages = average_roll(range(500))
average_roll.local(1)  # run it on your laptop, to check it first
```

- Items and results can be anything JSON can hold, plus `bytes`. Tuples arrive as lists.
- `packages` can be anything [Pyodide ships](https://pyodide.org/en/stable/usage/packages-in-pyodide.html).
- `min_wizlets` waits for that many phones before starting.
- `stop_when=lambda result: ...` ends the job early once one result matches.
- `wizlets.host(port=9000)` changes the settings, if you call it before the first job.

## When phones can't connect

- **Windows asks about the firewall** the first time. Allow Python on private networks.
- **College and office Wi-Fi often stops devices from seeing each other.** Use a phone hotspot, or a tunnel such as cloudflared with `--public-url https://your-tunnel-address`.
- **Phones pause pages in the background**, so keep the page open and the screen on.

## Safety

- Your code runs inside the browser's sandbox on each phone. It can't read files, photos or messages.
- Only people with the link can join, but it's plain HTTP on your local network. Don't send anything private through it.
- A phone could send back a wrong answer on purpose, and Wizlets doesn't check yet. Use it with people you trust.

## Contributing

Adding a demo takes one file, and you don't need a phone to test it. Start with [CONTRIBUTING.md](CONTRIBUTING.md), pick an [`Easy` issue](https://github.com/SathvikaSingoti/wizlets/issues?q=is%3Aissue+is%3Aopen+label%3AEasy+no%3Aassignee), and ask anything in [Discussions](https://github.com/SathvikaSingoti/wizlets/discussions).

The [roadmap](ROADMAP.md) shows what's coming next.

## Credits

The idea of sharing work through a browser link comes from [Pando](https://arxiv.org/abs/1803.08426), a research project that does it for JavaScript. The fonts are [Grenze Gotisch](https://github.com/Omnibus-Type/Grenze-Gotisch) and [Bricolage Grotesque](https://github.com/ateliertriay/bricolage).

[MIT licensed](LICENSE).
