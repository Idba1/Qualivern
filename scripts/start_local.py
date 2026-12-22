"""Local supervisor. The only public listener is the existing loopback HTTPS service."""
from contextlib import contextmanager
from http.client import HTTPSConnection
import json
import os
import socket
import ssl
import subprocess
import sys
import time

import m01

ROOT, API = m01.ROOT, m01.API
TLS = ROOT / ".local/tls"


def fixture_python():
    return subprocess.check_output(
        ["py", "-3.13", "-I", "-c", "import sys, playwright; print(sys.executable)"],
        text=True, stderr=subprocess.DEVNULL).strip()


def build():
    # Do not forward database, OAuth or unrelated provider credentials to the web toolchain.
    env = {k: v for k, v in os.environ.items() if k.upper() in {
        "SYSTEMROOT", "WINDIR", "PATH", "PATHEXT", "TEMP", "TMP", "USERPROFILE", "APPDATA",
        "LOCALAPPDATA", "COMSPEC", "NPM_CONFIG_CACHE"}}
    env["npm_config_offline"] = "true"
    subprocess.run(["npm.cmd", "run", "build"], cwd=ROOT / "apps/web", env=env, check=True)


@contextmanager
def child(env, *args):
    process = subprocess.Popen([sys.executable, "-m", *args], cwd=API, env=env, stdin=subprocess.DEVNULL)
    try:
        yield process
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def wait_online(server):
    context = ssl.create_default_context(cafile=str(TLS / "localhost.crt"))
    for _ in range(100):
        if server.poll() is not None:
            raise RuntimeError("HTTPS service exited during startup.")
        connection = HTTPSConnection("127.0.0.1", 8443, context=context, timeout=3)
        try:
            connection.request("GET", "/")
            page = connection.getresponse()
            if page.status != 200 or page.read() != (ROOT / "apps/web/dist/index.html").read_bytes():
                raise RuntimeError("Unexpected browser build on port 8443.")
            connection.request("GET", "/api/v1/auth/oauth/providers")
            response = connection.getresponse()
            if response.status != 200 or not {"github", "google"} <= json.loads(response.read()).keys():
                raise RuntimeError("Authentication API unavailable.")
            return
        except ConnectionRefusedError:
            time.sleep(.15)
        finally:
            connection.close()
    raise RuntimeError("HTTPS startup timed out.")


@contextmanager
def api_server(env):
    with child(env, "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8443",
               "--no-proxy-headers", "--no-access-log", "--no-server-header",
               "--ssl-keyfile", TLS / "localhost.key", "--ssl-certfile", TLS / "localhost.crt") as server:
        wait_online(server)
        yield server


def main(mode):
    if mode not in ("--check", "--defence", "--run"):
        raise SystemExit("Use start.ps1, optionally with -Check or -Defence.")
    for key in list(os.environ):
        if key.startswith("PG") or key in ("MIGRATION_DATABASE_URL", "DATABASE_URL", "QV_SIGNING_KEY"):
            os.environ.pop(key)
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", 8443))
        except OSError:
            raise RuntimeError("Port 8443 is occupied. Stop the existing local service first.") from None
    interpreter = fixture_python()
    # Keep model and unrelated service credentials out of child environments.
    for key in tuple(os.environ):
        if key not in m01.PROVIDER_KEYS and key.upper().endswith(("_API_KEY", "_TOKEN", "_CLIENT_SECRET")):
            os.environ.pop(key)
    subprocess.run([sys.executable, "scripts/database.py", "start"], cwd=ROOT, check=True)
    build()
    if mode == "--defence":
        for key in (*m01.PROVIDER_KEYS, "QV_CHECKOUT_LAB"):
            os.environ.pop(key, None)
        subprocess.run([sys.executable, "scripts/browser_qa.py"], cwd=ROOT, check=True)
        return
    env = m01.environment("dev")
    env["QV_SIGNING_KEY"] = m01.development_key(initialize=True)
    env["QV_FIXTURE_PYTHON"] = interpreter
    server_env = env.copy()
    m01.configure_providers(server_env)
    m01.run(env, "app.automation", "--check")
    with api_server(server_env) as server:
        if mode == "--check":
            print("Verified the local browser build, HTTPS API and worker database access. No jobs claimed.")
            return
        with child(env, "app.automation") as worker:
            print("Qualivern is available at https://localhost:8443/  |  Ctrl+C stops the API and dispatcher.",
                  flush=True)
            while server.poll() is None and worker.poll() is None:
                time.sleep(.5)
            raise RuntimeError("A service exited. Stopping its companion.")


if __name__ == "__main__":
    try:
        main(sys.argv[1] if len(sys.argv) == 2 else "")
    except KeyboardInterrupt:
        print("Qualivern stopped. The private PostgreSQL cluster stays available.")
    except RuntimeError as exc:
        sys.exit(str(exc))
    except (subprocess.CalledProcessError, OSError, ValueError) as exc:
        sys.exit(f"Local service check failed ({type(exc).__name__}). See docs/setup/local-development.md.")
