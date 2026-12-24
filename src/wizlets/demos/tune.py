"""Brew the best neural network. Each phone trains one with different settings.

Trying many settings is a job people really do split across machines, because
every training run is independent.
"""

from __future__ import annotations

import math
import random

from . import Demo

NEURONS = (1, 2, 3, 4, 6, 8, 12)
SPEEDS = (0.003, 0.01, 0.03, 0.1, 0.3, 1.0, 3.0)


def train(settings):
    """Train a tiny network from scratch and return its accuracy on unseen points."""
    neurons, speed, rounds = settings
    dice = random.Random(7)  # the same data and starting point for everyone
    points = [moon(dice) for _ in range(400)]
    lessons, exam = points[:200], points[200:]
    weights = [[dice.gauss(0, 1) for _ in range(3)] for _ in range(neurons)]
    outputs = [dice.gauss(0, 1) for _ in range(neurons + 1)]

    def think(x, y):
        hidden = [math.tanh(a * x + b * y + c) for a, b, c in weights]
        total = sum(o * h for o, h in zip(outputs, hidden)) + outputs[-1]
        return hidden, 1 / (1 + math.exp(-max(-60, min(60, total))))

    for _ in range(rounds):
        dice.shuffle(lessons)
        for x, y, label in lessons:
            hidden, guess = think(x, y)
            error = guess - label
            for i, h in enumerate(hidden):
                blame = error * outputs[i] * (1 - h * h)
                outputs[i] -= speed * error * h
                weights[i][0] -= speed * blame * x
                weights[i][1] -= speed * blame * y
                weights[i][2] -= speed * blame
            outputs[-1] -= speed * error
    return sum((think(x, y)[1] > 0.5) == label for x, y, label in exam) / len(exam)


def moon(dice):
    """One point from two interlocking half circles, with some noise."""
    label = dice.random() < 0.5
    angle = dice.uniform(0, math.pi)
    x, y = math.cos(angle), math.sin(angle)
    if label:
        x, y = 1 - x, 0.5 - y
    return x + dice.gauss(0, 0.15), y + dice.gauss(0, 0.15), label


def demo(quick: bool = False) -> Demo:
    grid = [(neurons, speed) for neurons in NEURONS for speed in SPEEDS]

    def best(results: list[float]) -> str:
        score, (neurons, speed) = max(zip(results, grid), key=lambda pair: pair[0])
        return f"Best: {neurons} neurons at learning rate {speed}, {score:.1%} right."

    return Demo(
        title="Brewing a neural network",
        function=train,
        items=[(neurons, speed, 1 if quick else 200) for neurons, speed in grid],
        view={
            "kind": "heat",
            "rows": [str(neurons) for neurons in NEURONS],
            "columns": [str(speed) for speed in SPEEDS],
            "row_name": "Neurons",
            "column_name": "Learning rate",
        },
        wrap_up=best,
    )
