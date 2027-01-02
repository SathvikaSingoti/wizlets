"""Tests for the wizlets command-line interface."""

import pytest

from wizlets import demos
from wizlets.cli import main


def test_demo_without_name_lists_available_demos(capsys):
    assert main(["demo"]) == 0

    output = capsys.readouterr().out

    for name in demos.names():
        assert name in output

    assert "Try: wizlets demo" in output


def test_unknown_demo_shows_helpful_error(capsys):
    with pytest.raises(SystemExit) as error:
        main(["demo", "unknown-demo"])

    assert error.value.code == 2

    output = capsys.readouterr().err
    assert "invalid choice" in output
    assert "unknown-demo" in output


def test_lock_demo_runs_with_fake_phones():
    result = main(
        [
            "demo",
            "lock",
            "--fake",
            "2",
            "--no-browser",
            "--once",
            "--port",
            "0",
        ]
    )

    assert result == 0
