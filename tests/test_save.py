import csv
import json

import pytest

from wizlets import Report, cli


def test_save_reports(tmp_path):
    report = Report(1.25, {"Renée, Jr": 3, "Mo": 1})
    data = tmp_path / "stats.json"
    cli._save_report(data, "lock", report)
    assert json.loads(data.read_text(encoding="utf-8")) == {
        "demo": "lock",
        "seconds": 1.25,
        "pieces": report.pieces,
    }
    table = tmp_path / "stats.csv"
    cli._save_report(table, "lock", report)
    with table.open(encoding="utf-8", newline="") as stream:
        assert list(csv.reader(stream)) == [
            ["demo", "seconds", "wizlet", "pieces"],
            ["lock", "1.25", "Renée, Jr", "3"],
            ["lock", "1.25", "Mo", "1"],
        ]


def test_invalid_suffix_before_start(monkeypatch, capsys):
    monkeypatch.setattr(cli, "Party", lambda **kw: pytest.fail("unexpected party"))
    with pytest.raises(SystemExit) as error:
        cli.main(["demo", "lock", "--save", "stats.txt"])
    assert error.value.code == 2
    assert ".json or .csv" in capsys.readouterr().err
