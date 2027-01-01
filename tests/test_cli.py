import pytest

from wizlets import cli


@pytest.mark.parametrize("flags", [[], ["--no-qr"]])
def test_demo_invite(flags, monkeypatch, capsys):
    def check_invite(party, demo, min_wizlets):
        output = capsys.readouterr().out
        links = f"  Scan to join: {party.join_url}\n  Dashboard:    {party.dashboard_url}\n\n"
        assert output.endswith(links)
        if "--no-qr" in flags:
            assert output == links
        else:
            assert "█" in output
        assert "<svg" in party._everything_so_far()["qr"]

    monkeypatch.setattr(cli, "_play", check_invite)
    args = ["demo", "fractal", "--host", "127.0.0.1", "--port", "0", "--no-browser", "--once"]
    assert cli.main(args + flags) == 0
