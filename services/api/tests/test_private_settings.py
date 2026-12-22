"""Private settings test. No real client is read or written."""
import importlib.util
from pathlib import Path
import sys

import pytest


def test_private_prompt_is_atomic_and_does_not_print(tmp_path, monkeypatch, capsys):
    scripts = Path(__file__).resolve().parents[3] / "scripts"
    monkeypatch.syspath_prepend(str(scripts))
    spec = importlib.util.spec_from_file_location("local_cli", scripts / "m01.py")
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    (tmp_path / ".local/tls").mkdir(parents=True)
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    values = iter(["sampleID", "synthetic-private-value"] * 2 + ["invalid id"])
    monkeypatch.setattr("getpass.getpass", lambda _: next(values))
    for provider in ("github", "google"):
        cli.save_provider(provider)
    with pytest.raises(SystemExit):
        cli.save_provider("google")
    settings = cli.private_providers()
    assert set(settings) == cli.PROVIDER_KEYS
    assert settings["QV_GOOGLE_CLIENT_SECRET"] == settings["QV_GITHUB_CLIENT_SECRET"]
    assert "synthetic-private" not in capsys.readouterr().out
