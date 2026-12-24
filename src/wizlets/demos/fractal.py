"""Conjure a frozen fractal. Each phone paints tiles of one big picture."""

from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

from . import Demo

CENTRE = (-0.743643, 0.131825)  # a spiral on the edge of the Mandelbrot set
SPAN = 0.0085  # how much of the complex plane fits across the picture


def paint(tile):
    """Colour every pixel in one tile. Returns raw RGB bytes."""
    x0, y0, width, height, full_width, full_height, limit = tile
    step = SPAN / full_width
    pixels = bytearray()
    for row in range(y0, y0 + height):
        imaginary = CENTRE[1] + (row - full_height / 2) * step
        for column in range(x0, x0 + width):
            c = complex(CENTRE[0] + (column - full_width / 2) * step, imaginary)
            z = 0j
            for count in range(limit):
                z = z * z + c
                if z.real * z.real + z.imag * z.imag > 64:
                    pixels += colour(count + 1 - math.log2(math.log2(abs(z))))
                    break
            else:
                pixels += b"\x0c\x11\x2c"  # never escaped, so it's inside the set
    return bytes(pixels)


def colour(steps):
    """Blend smoothly from night to ice to candlelight, then back again."""
    stops = ((20, 28, 68), (62, 92, 214), (178, 226, 255), (255, 221, 140))
    place = (math.log(max(steps, 1)) * 2.6) % 6
    if place > 3:
        place = 6 - place
    index = min(int(place), 2)
    mix = place - index
    return bytes(round(a + (b - a) * mix) for a, b in zip(stops[index], stops[index + 1]))


def demo(quick: bool = False) -> Demo:
    width, height, size, limit = (96, 64, 32, 60) if quick else (1280, 640, 64, 500)
    tiles = [
        (x, y, size, size, width, height, limit)
        for y in range(0, height, size)
        for x in range(0, width, size)
    ]
    # Start in the middle and spiral out. It looks better than going row by row.
    tiles.sort(key=lambda t: math.dist((t[0] + size / 2, t[1] + size / 2), (width / 2, height / 2)))

    def save(results: list[bytes]) -> str:
        if quick:
            return "Painted."
        path = Path("wizlets-fractal.png")
        path.write_bytes(_png(width, height, tiles, results))
        return f"Saved the picture to {path}"

    return Demo(
        title="Conjuring a frozen fractal",
        function=paint,
        items=tiles,
        view={
            "kind": "image",
            "width": width,
            "height": height,
            "tiles": [tile[:4] for tile in tiles],
        },
        wrap_up=save,
    )


def _png(width: int, height: int, tiles: list[tuple], results: list[bytes]) -> bytes:
    """Stitch the tiles together and write a PNG without needing an image library."""
    picture = bytearray(width * height * 3)
    for (x, y, wide, tall, *_), pixels in zip(tiles, results, strict=True):
        for row in range(tall):
            start = ((y + row) * width + x) * 3
            picture[start : start + wide * 3] = pixels[row * wide * 3 : (row + 1) * wide * 3]
    rows = b"".join(b"\0" + picture[i : i + width * 3] for i in range(0, len(picture), width * 3))

    def chunk(kind: bytes, data: bytes) -> bytes:
        checksum = zlib.crc32(kind + data)
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", checksum)

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    image = chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")
    return b"\x89PNG\r\n\x1a\n" + image
