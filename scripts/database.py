"""Manage only this checkout's private PostgreSQL cluster (Windows x64)."""

import argparse
import csv
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys

import psycopg
from psycopg import sql

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / ".local/tools/postgresql-18.7/bin"
STATE = ROOT / ".local/postgres"
DATA = STATE / "data"
KEYS = STATE / "credentials.json"
HOST, PORT = "127.0.0.1", 55432
ADMIN = "qualivern_admin"
DATABASES = ("qualivern_dev", "qualivern_test")
LOGIN_ROLES = [f"{db}_{kind}" for db in DATABASES for kind in ("runtime", "migrator")]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def control(*args, check=True):
    return subprocess.run(
        [BIN / "pg_ctl.exe", "-D", DATA, *args],
        check=check, stdout=subprocess.DEVNULL
    ).returncode


def running():
    code = control("status", check=False)
    require(code in (0, 3), "Cannot determine local cluster status.")
    return code == 0


def check_port():
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        probe.bind((HOST, PORT))


def start():
    if not running():
        check_port()
        control("start", "-l", STATE / "postgres.log", "-w", "-t", "45")


def connect(database="postgres", role=ADMIN):
    keys = json.loads(KEYS.read_text(encoding="utf-8"))
    return psycopg.connect(
        host=HOST, port=PORT, dbname=database, user=role, password=keys[role],
        require_auth="scram-sha-256", connect_timeout=4, autocommit=True,
    )


def identify(admin):
    row = admin.execute("""
        SELECT current_database(), current_user, host(inet_server_addr()),
               inet_server_port(), current_setting('listen_addresses'),
               current_setting('data_directory'), current_setting('server_version_num')
    """).fetchone()
    require(row[:5] == ("postgres", ADMIN, HOST, PORT, HOST)
            and DATA.samefile(row[5]) and row[6] == "180007",
            "Refusing to manage an unexpected database server.")


def initialize():
    # Never adopt a pre-existing directory, even if a prior setup was interrupted.
    check_port()
    subprocess.run(["git", "check-ignore", "-q", ".local/postgres/credentials.json"],
                   cwd=ROOT, check=True)
    STATE.mkdir()
    who = subprocess.check_output(["whoami.exe", "/user", "/fo", "csv", "/nh"])
    sid = next(csv.reader([who.decode(errors="replace").strip()]))[1]
    subprocess.run(["icacls.exe", STATE, "/inheritance:r", "/grant:r",
                    f"*{sid}:(OI)(CI)F"], check=True, stdout=subprocess.DEVNULL)

    keys = {role: secrets.token_hex(32) for role in [ADMIN, *LOGIN_ROLES]}
    KEYS.write_text(json.dumps(keys), encoding="utf-8")
    password_file = STATE / "init.pw"
    try:
        password_file.write_text(keys[ADMIN] + "\n", encoding="ascii")
        subprocess.run([
            BIN / "initdb.exe", "-D", DATA, "-U", ADMIN, "--pwfile", password_file,
            "--auth=scram-sha-256", "--encoding=UTF8", "--locale=C",
        ], check=True, stdout=subprocess.DEVNULL)
    finally:
        password_file.unlink(missing_ok=True)

    with (DATA / "postgresql.conf").open("a", encoding="ascii") as config:
        config.write(f"\nlisten_addresses = '{HOST}'\nport = {PORT}\ntimezone = 'UTC'\n")
    (DATA / "pg_hba.conf").write_text(
        f"host all all {HOST}/32 scram-sha-256\n", encoding="ascii"
    )
    start()
    configure_roles(keys)


def configure_roles(keys):
    with connect() as admin:
        identify(admin)
        admin.execute("REVOKE ALL ON DATABASE postgres, template1 FROM PUBLIC")
        for role in LOGIN_ROLES:
            # Keep plaintext out of SQL statements and server logs.
            verifier = admin.pgconn.encrypt_password(
                keys[role].encode(), role.encode(), b"scram-sha-256"
            ).decode()
            admin.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                sql.Identifier(role), sql.Literal(verifier)
            ))
        for database in DATABASES:
            provision(admin, database)
    (STATE / "initialized").touch(exist_ok=False)


def provision(admin, database):
    db, owner, runtime, migrator = map(sql.Identifier, [
        database, database + "_owner", database + "_runtime", database + "_migrator"
    ])
    admin.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(owner))
    admin.execute(sql.SQL("CREATE DATABASE {} OWNER {} TEMPLATE template0").format(db, owner))
    admin.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(db))
    admin.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}, {}").format(db, runtime, migrator))
    with connect(database) as target:
        target.execute("REVOKE ALL ON SCHEMA public FROM PUBLIC")
        target.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}, {}").format(runtime, migrator))
        target.execute(sql.SQL("GRANT CREATE ON SCHEMA public TO {}").format(migrator))
        # Future migrations must grant object access explicitly (including sequences).
        target.execute(sql.SQL(
            "ALTER DEFAULT PRIVILEGES FOR ROLE {} REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC"
        ).format(migrator))


def check_alembic(database):
    role = database + "_migrator"
    password = json.loads(KEYS.read_text(encoding="utf-8"))[role]
    env = os.environ.copy()
    env.pop("DATABASE_URL", None)
    env["MIGRATION_DATABASE_URL"] = (
        f"postgresql+psycopg://{role}:{password}@{HOST}:{PORT}/{database}"
    )
    subprocess.run([sys.executable, "-m", "alembic", "current"], check=True,
                   cwd=ROOT / "services/api", env=env)


def check(*, alembic=False):
    with connect() as admin:
        identify(admin)
        rules = admin.execute("""
            SELECT type, database, user_name, address, netmask, auth_method, error
            FROM pg_hba_file_rules
        """).fetchall()
        require(rules == [("host", ["all"], ["all"], HOST, "255.255.255.255", "scram-sha-256", None)],
                "Unexpected client authentication rules.")
        membership = admin.execute("""
            SELECT 1 FROM pg_auth_members m JOIN pg_roles r ON m.member = r.oid
            WHERE r.rolname = ANY(%s)
        """, (LOGIN_ROLES,)).fetchone()
        require(membership is None, "Unexpected role membership.")
        for database in DATABASES:
            other = next(name for name in DATABASES if name != database)
            owner = admin.execute("""
                SELECT rolname, rolcanlogin FROM pg_database JOIN pg_roles ON datdba = pg_roles.oid
                WHERE datname = %s
            """, (database,)).fetchone()
            require(owner == (database + "_owner", False), "Unexpected database owner.")
            for kind in ("runtime", "migrator"):
                role = database + "_" + kind
                with connect(database, role) as session:
                    result = session.execute("""
                        SELECT current_database(), current_user, current_setting('TimeZone'),
                               current_setting('server_encoding'),
                               has_schema_privilege('public', 'CREATE'),
                               has_schema_privilege('public', 'USAGE'),
                               has_database_privilege(current_database(), 'CREATE,TEMP'),
                               has_database_privilege(%s, 'CONNECT'),
                               rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls
                        FROM pg_roles WHERE rolname = current_user
                    """, (other,)).fetchone()
                    require(result == (database, role, "UTC", "UTF8", kind == "migrator",
                                       True, False, False, False), f"Unexpected access for {role}.")
                try:
                    with connect(other, role):
                        raise RuntimeError(f"Cross-database access granted to {role}.")
                except psycopg.OperationalError as exc:
                    require("permission denied for database" in str(exc),
                            "Cross-database access failed for an unexpected reason.")
            if alembic:
                check_alembic(database)
                print(f"{database} Alembic connection verified.")
            print(f"{database} verified. UTF8, UTC, separate roles and denied cross-access.")
    print(f"PostgreSQL 18.7 on {HOST}:{PORT}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("init", "start", "check", "stop", "status"))
    action = parser.parse_args().action
    # Do not inherit another installation's libpq service, host or startup settings.
    for key in list(os.environ):
        if key.startswith("PG") or key in ("DATABASE_URL", "MIGRATION_DATABASE_URL"):
            del os.environ[key]
    require(BIN.is_dir(), "Run scripts/install-postgres.ps1 first.")
    require(STATE.resolve() == STATE and DATA.resolve() == DATA,
            "The local database path must not be redirected.")
    if action == "init" and not STATE.exists():
        initialize()
    require((STATE / "initialized").is_file(),
            "Missing or partial cluster. Inspect .local/postgres before retrying.")
    if action in ("init", "start"):
        start()
    if action in ("status", "stop"):
        if running():
            with connect() as admin:
                identify(admin)
            if action == "stop":
                control("stop", "-m", "fast", "-w")
        print("Local cluster running." if running() else "Local cluster stopped.")
    else:
        require(running(), "Local cluster is stopped. Run the start command.")
        check(alembic=action == "check")


if __name__ == "__main__":
    try:
        main()
    except psycopg.Error as exc:
        sys.exit(f"Database check failed ({type(exc).__name__}). Inspect the private PostgreSQL log.")
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
