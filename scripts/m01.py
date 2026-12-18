"""Local M01 operations. Pass credentials to the one child process that needs them."""

import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys

import database as cluster


ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "services/api"


def environment(target, *, migration=False):
    db = f"qualivern_{target}"
    if db not in cluster.DATABASES:
        raise ValueError("Unexpected target")
    role = db + ("_migrator" if migration else "_runtime")
    secret = json.loads(cluster.KEYS.read_text(encoding="utf-8"))[role]
    env = os.environ.copy()
    variable = "MIGRATION_DATABASE_URL" if migration else "DATABASE_URL"
    env[variable] = f"postgresql+psycopg://{role}:{secret}@127.0.0.1:55432/{db}"
    env["QV_LOCAL_POLICY"] = "m01-local-v1"
    env["QV_SIGNING_KEY"] = secrets.token_urlsafe(48)
    return env


def run(env, *arguments):
    subprocess.run([sys.executable, "-m", *arguments], cwd=API, env=env, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    migrate = commands.add_parser("migrate", help="Upgrade one local database to head")
    migrate.add_argument("target", choices=["test", "dev"])
    commands.add_parser("test", help="Run tests in rollback transactions on qualivern_test")
    commands.add_parser("serve", help="Serve API and built web client on loopback HTTPS")
    account = commands.add_parser("provision", help="Provision a development identity interactively")
    account.add_argument("--creator", action="store_true", help="Explicitly allow project creation")
    assign = commands.add_parser("assign", help="Give a provisioned account base membership")
    assign.add_argument("project_id")
    args = parser.parse_args()

    for name in list(os.environ):
        if name.startswith("PG") or name in ("DATABASE_URL", "MIGRATION_DATABASE_URL"):
            del os.environ[name]
    cluster.require(cluster.running(), "Run python scripts/database.py start first.")
    with cluster.connect() as connection:
        cluster.identify(connection)

    if args.command == "migrate":
        env = environment(args.target, migration=True)
        run(env, "alembic", "upgrade", "head")
        run(env, "alembic", "current")
    elif args.command == "test":
        run(environment("test", migration=True), "pytest", "-q", "-W", "error")
    elif args.command == "serve":
        identity = ROOT / ".local/tls"
        if not (ROOT / "apps/web/dist/index.html").exists():
            sys.exit("Build apps/web before starting the service.")
        if not (identity / "localhost.key").is_file():
            sys.exit("Run scripts/local-tls.ps1 first.")
        env = environment("dev")
        key = cluster.STATE / "m01-signing.key"
        if not key.exists():
            with key.open("x", encoding="ascii") as f:
                f.write(env["QV_SIGNING_KEY"])
        env["QV_SIGNING_KEY"] = key.read_text(encoding="ascii")
        run(env, "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8443",
            "--no-proxy-headers", "--no-access-log", "--no-server-header",
            "--ssl-keyfile", identity / "localhost.key",
            "--ssl-certfile", identity / "localhost.crt")
    else:
        options = (["--creator"] if args.creator else []) if args.command == "provision" else [args.project_id]
        run(environment("dev", migration=True), "app.operator_cli", args.command, *options)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
    except (cluster.psycopg.Error, OSError, RuntimeError):
        sys.exit("Local M01 startup failed. Check the private cluster and setup guide.")
    except KeyboardInterrupt:
        pass
