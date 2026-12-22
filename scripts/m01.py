"""Local M01 operations. Pass credentials to the one child process that needs them."""

import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
from uuid import UUID

import database as cluster


ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "services/api"
PROVIDER_KEYS = {f"QV_{name}_CLIENT_{part}" for name in ("GOOGLE", "GITHUB")
                 for part in ("ID", "SECRET")}


def private_providers():
    path = ROOT / ".local/tls/oauth.json"
    try:
        values = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
        if (not isinstance(values, dict) or set(values) - PROVIDER_KEYS
                or not all(isinstance(v, str) for v in values.values())):
            raise ValueError
    except (ValueError, OSError):
        sys.exit("Check the private OAuth settings file. Use only documented keys.")
    return values


def save_provider(provider):
    from getpass import getpass
    from tempfile import NamedTemporaryFile
    if provider not in ("google", "github") or not sys.stdin.isatty():
        sys.exit("Use an interactive terminal. Do not pass secrets as arguments.")
    path = ROOT / ".local/tls/oauth.json"
    if not path.parent.is_dir() or path.is_symlink():
        sys.exit("Configure the private TLS directory first.")
    values = private_providers()
    print(f"Callback URL https://localhost:8443/api/v1/auth/oauth/{provider}/callback")
    for name in ("ID", "SECRET"):
        value = getpass(f"{provider} client {name.lower()} (hidden): ").strip()
        if not 5 <= len(value) <= 1024 or not value.isascii() or not value.isprintable() or " " in value:
            sys.exit("Invalid client settings. Nothing changed.")
        values[f"QV_{provider.upper()}_CLIENT_{name}"] = value
    with NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf8", delete=False) as temp:
        json.dump(values, temp)
    staging = Path(temp.name)
    try:
        staging.replace(path)
    finally:
        staging.unlink(missing_ok=True)
    print("Settings saved. Restart the API and link this provider from Sign-in methods.")


def configure_providers(env):
    """Only the server receives provider credentials. Environment overrides the private file."""
    values = private_providers()
    for key in PROVIDER_KEYS:
        value = os.environ.get(key, values.get(key, "")).strip()
        if value:
            env[key] = value


def environment(target, *, migration=False):
    db = f"qualivern_{target}"
    if db not in cluster.DATABASES:
        raise ValueError("Unexpected target")
    role = db + ("_migrator" if migration else "_runtime")
    secret = json.loads(cluster.KEYS.read_text(encoding="utf-8"))[role]
    env = os.environ.copy()
    for key in PROVIDER_KEYS:
        env.pop(key, None)
    variable = "MIGRATION_DATABASE_URL" if migration else "DATABASE_URL"
    env[variable] = f"postgresql+psycopg://{role}:{secret}@127.0.0.1:55432/{db}"
    env["QV_LOCAL_POLICY"] = "m01-local-v1"
    env["QV_SIGNING_KEY"] = secrets.token_urlsafe(48)
    return env


def development_key(*, initialize=False):
    """Use the original private API key for all local services. Never rotate on read."""
    path = cluster.STATE / "m01-signing.key"
    if initialize and not path.exists():
        with path.open("x", encoding="ascii") as f:
            f.write(secrets.token_urlsafe(48))
    if not path.is_file() or path.is_symlink():
        sys.exit("Start the local API first.")
    key = path.read_text(encoding="ascii")
    if len(key) < 32 or not key.isprintable():
        sys.exit("Check the existing private development signing key.")
    return key


def run(env, *arguments):
    subprocess.run([sys.executable, "-m", *arguments], cwd=API, env=env, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    oauth = commands.add_parser("oauth", help="Save an OAuth client privately using hidden prompts")
    oauth.add_argument("provider", choices=["google", "github"])
    migrate = commands.add_parser("migrate", help="Upgrade one local database to head")
    migrate.add_argument("target", choices=["test", "dev"])
    build = commands.add_parser("build-event", help="Build and sign the local checkout event for a project")
    build.add_argument("project_id", type=UUID)
    commands.add_parser("worker", help="Run the private local fixture dispatcher")
    commands.add_parser("test", help="Run tests in rollback transactions on qualivern_test")
    commands.add_parser("serve", help="Serve API and built web client on loopback HTTPS")
    account = commands.add_parser("provision", help="Provision a development identity interactively")
    account.add_argument("--creator", action="store_true", help="Explicitly allow project creation")
    assign = commands.add_parser("assign", help="Give a provisioned account base membership")
    assign.add_argument("project_id")
    args = parser.parse_args()
    if args.command == "oauth":
        save_provider(args.provider)
        return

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
        env = environment("test", migration=True)
        env["DATABASE_URL"] = environment("test")["DATABASE_URL"]
        if os.name == "nt" and "QV_FIXTURE_PYTHON" not in env:
            try:
                env["QV_FIXTURE_PYTHON"] = subprocess.check_output(
                    ["py", "-3.13", "-I", "-c", "import sys, playwright; print(sys.executable)"],
                    text=True, stderr=subprocess.DEVNULL).strip()
            except (OSError, subprocess.CalledProcessError):
                pass  # Explicit Chrome tests skip when the optional interpreter is absent.
        run(env, "pytest", "-q", "-W", "error")
        # Second pass: the API on the service's own role, so a missing grant fails here (tests/conftest.py).
        run(env, "pytest", "-q", "-W", "error", "--runtime-role")
    elif args.command == "build-event":
        sys.path.insert(0, str(API))
        from app.pipeline import issue
        issue(args.project_id, development_key().encode("ascii"))
    elif args.command == "worker":
        env = environment("dev")
        env["QV_SIGNING_KEY"] = development_key()
        env["QV_FIXTURE_PYTHON"] = subprocess.check_output(
            ["py", "-3.13", "-I", "-c", "import sys, playwright; print(sys.executable)"], text=True).strip()
        run(env, "app.automation")
    elif args.command == "serve":
        identity = ROOT / ".local/tls"
        if not (ROOT / "apps/web/dist/index.html").exists():
            sys.exit("Build apps/web before starting the service.")
        if not (identity / "localhost.key").is_file():
            sys.exit("Run scripts/local-tls.ps1 first.")
        env = environment("dev")
        configure_providers(env)
        env["QV_SIGNING_KEY"] = development_key(initialize=True)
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
