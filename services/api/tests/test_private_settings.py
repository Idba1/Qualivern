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


def test_service_dispatcher_and_build_use_one_private_key(tmp_path, monkeypatch):
    from contextlib import nullcontext
    from uuid import uuid4
    from app import pipeline

    scripts = Path(__file__).resolve().parents[3] / "scripts"
    monkeypatch.syspath_prepend(str(scripts))
    import m01 as cli

    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setattr(cli.cluster, "STATE", tmp_path / ".local/postgres")
    cli.cluster.STATE.mkdir(parents=True)
    for name in (".local/tls/localhost.key", "apps/web/dist/index.html"):
        stub = tmp_path / name
        stub.parent.mkdir(parents=True)
        stub.touch()
    monkeypatch.setattr(cli.cluster, "running", lambda: True)
    monkeypatch.setattr(cli.cluster, "connect", nullcontext)
    monkeypatch.setattr(cli.cluster, "identify", lambda _: None)
    monkeypatch.setattr(cli, "environment", lambda _: {})
    monkeypatch.setattr(cli.subprocess, "check_output", lambda *args, **kwargs: "fixture-python")
    captured = {}
    monkeypatch.setattr(cli, "run", lambda env, program, *args:
                        captured.update({program: env["QV_SIGNING_KEY"].encode()}))
    monkeypatch.setattr(pipeline, "issue", lambda project, key: captured.update({project: key}))

    def command(*args):
        monkeypatch.setattr(sys, "argv", ["m01.py", *args])
        cli.main()

    with pytest.raises(SystemExit, match="Start the local API first"):
        command("worker")
    command("serve")
    initial = captured["uvicorn"]
    project = uuid4()
    command("build-event", str(project))
    command("worker")
    command("serve")
    assert len(initial) >= 32
    assert captured == {"uvicorn": initial, "app.automation": initial, project: initial}
    (cli.cluster.STATE / "m01-signing.key").write_text("broken", encoding="ascii")
    with pytest.raises(SystemExit, match="signing key"):
        command("serve")
