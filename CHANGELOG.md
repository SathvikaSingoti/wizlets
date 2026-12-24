# Changelog

What changed in each version. I update this when I make a release, so you don't need to edit it in your pull request.

## 0.1.0 (not released yet)

The first version.

- Phones join by scanning a QR code and run Python pieces in their browser through Pyodide. Nothing to install on the phone.
- The scheduler hands pieces to whichever phone is free, gives a phone's pieces back when it leaves, and sends a backup copy of pieces that run long.
- `@wizlets.cast` and `Party.run` for your own code, with `.local()` to try a function on the laptop first.
- A big-screen dashboard with wizards on a snowy hill, and four ways to draw a job: grid, hunt, image and heat.
- Three demos: `fractal`, `lock` and `tune`.
- `wizlets demo` and `wizlets bench`, and pretend phones (`--fake`) for testing without a real one.
- Tested on real Android phones over a phone hotspot.
