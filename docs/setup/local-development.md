# Qualivern local development • QV-003

The Windows x64 checkout contains a blank React page, a FastAPI process with no routes, a blank Compose activity and two empty PostgreSQL databases. [The M01 OpenAPI file](../api/openapi.json) remains a design contract. The [verification record](#verification-record) describes the checks completed on 19 December 2026.

## Reopen this checkout

Use PowerShell 7 at the repository root. The saved Android paths on this machine are private to this checkout. Omit `-Android` when working only with the web or API tools.

```powershell
& ./scripts/use-tools.ps1 -Android
python scripts/database.py start
python scripts/database.py check
```

The first command selects project executables and caches for this shell only. The second starts just this checkout's cluster if necessary. The third checks server identity, role separation, denied connections and Alembic connectivity. Blank revision output is expected. The project has no migration history yet.

Run `python scripts/database.py status` to inspect the process. Close connections and run `python scripts/database.py stop` to stop it. The stop command aborts unfinished transactions on this cluster. There is no Windows service or automatic startup. Close the shell to discard its tool selection.

## Prepare another Windows checkout

Use a trusted local NTFS checkout, Git, PowerShell 7, Windows tar, sufficient disk space, network access for the initial downloads and a free IPv4 loopback port 55432. Run as the developer's own account. The Python wheel locks target CPython 3.14 on Windows x64. The web and Android commands assume the pinned versions below.

```powershell
& ./scripts/install-node.ps1
& ./scripts/install-python.ps1
& ./scripts/install-postgres.ps1
& ./scripts/use-tools.ps1
Push-Location apps/web
npm.cmd ci --ignore-scripts --no-fund --no-audit --engine-strict
Pop-Location
python scripts/database.py init
python scripts/database.py check
```

Stop on any error. The installers check the downloaded [Node distribution](https://nodejs.org/dist/v24.24.0/SHASUMS256.txt), [CPython NuGet archive](https://api.nuget.org/v3/catalog0/data/2026.12.08.15.19.29/python.3.14.11.json) and [EDB PostgreSQL archive](https://get.enterprisedb.com/postgresql/postgresql-18.7-1-windows-x64-binaries.zip.sha256) against pinned digests. They use `.local/tools` and `services/api/.venv`. The [runtime lock](../../services/api/requirements.lock) and [test lock](../../services/api/requirements-dev.lock) require hashed binary wheels. The [npm lock](../../apps/web/package-lock.json) records the web dependency graph. A failed checksum requires investigating the download before retrying. Never bypass verification or force a scaffold over existing files.

### Android

Reuse a JDK 17 and the Android SDK with platform 36, build tools 36.0.0 and platform-tools. Pass the actual directories or set `JAVA_HOME` and `ANDROID_HOME` in the shell. To remember non-default paths, save the following example with your own paths as `.local/android/paths.json`. The local file takes precedence over inherited environment values. Explicit parameters override both.

```json
{"jdk": "D:/example/jdk-17", "sdk": "D:/example/Android/sdk"}
```

```powershell
& ./scripts/use-tools.ps1 -Android -JdkHome 'D:/example/jdk-17' -SdkHome 'D:/example/Android/sdk'
Push-Location apps/android
./gradlew.bat --no-daemon --max-workers=2 :app:assembleDebug :app:testDebugUnitTest :app:lintDebug
Pop-Location
```

The first build fetches the pinned Gradle distribution and dependencies. For a cached repeat add `--offline`. The [wrapper](../../apps/android/gradle/wrapper/gradle-wrapper.properties) pins the distribution checksum. The [version catalog](../../apps/android/gradle/libs.versions.toml) and [dependency lock](../../apps/android/app/gradle.lockfile) record the selected versions and resolved configurations. The debug APK appears under `apps/android/app/build/outputs/apk/debug`. A signing key created for debugging stays local. This build needs neither an emulator nor USB access.

### Web and API

From the repository root after tool selection, run the following checks.

```powershell
Push-Location apps/web
npm.cmd run build
npm.cmd test
npm.cmd audit
Pop-Location
Push-Location services/api
python -m pip check
python -m pytest -q -W error
python -m alembic heads
Pop-Location
```

For a local preview, run `npm.cmd run dev` in `apps/web` or `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000` in `services/api`. Stop each with Ctrl+C. The web page intentionally shows no content. HTTP 404 is expected from the API, including its root and documentation paths. It needs no database credential to start. The clients have no API or SQL integration.

## Database boundaries

The machine already had shared PostgreSQL services on ports 5432 and 5433. Both had wildcard listeners. The [PostgreSQL Windows archive](https://www.postgresql.org/download/windows/) allows project-only binaries at the [selected 18.7 patch](https://www.postgresql.org/support/versioning/). There is no dependency on a shared service or its administrator credentials. The scripts use explicit paths. Avoid unqualified `psql` connections because libpq defaults can select a different instance.

[The database helper](../../scripts/database.py) uses [initdb](https://www.postgresql.org/docs/18/app-initdb.html) and [pg_ctl](https://www.postgresql.org/docs/18/app-pg-ctl.html). It binds only `127.0.0.1:55432`, uses SCRAM-SHA-256, UTF-8 and UTC, and checks the actual data directory before provisioning. Initialization refuses a partial directory. A successful repeat reuses existing data and credentials. Never point it at a shared directory. If the port is occupied, identify the conflict before retrying. Leave unrelated services running. If initialization was interrupted, preserve the directory and inspect the private log before recovery.

| Database | Non-login owner | Migration login | Runtime login |
|---|---|---|---|
| `qualivern_dev` | `qualivern_dev_owner` | `qualivern_dev_migrator` | `qualivern_dev_runtime` |
| `qualivern_test` | `qualivern_test_owner` | `qualivern_test_migrator` | `qualivern_test_runtime` |

Each login can connect only to its assigned project database. The migrator can create objects in `public`. The runtime has schema usage and no creation rights. Future migrations must grant specific table and sequence permissions explicitly. The cluster administrator is reserved for local management. Project users and their credentials have not been created.

The helper restricts `.local/postgres` to the current Windows account before writing randomly generated credentials. The JSON file contains plaintext secrets protected by the directory ACL. Keep the entire directory private, including logs and data. Never commit, sync or share it. The [settings template](../../services/api/.env.example) documents the two role-specific URLs. There is no automatic dotenv loading. The `check` command supplies only the selected migration URL to each Alembic child process. No secret is needed in web or Android settings. Do not use a blanket cleanup such as `git clean -fdx`, which would destroy ignored local data.

## Verification record

| Area | Observed result |
|---|---|
| Tool selection | Standalone PowerShell 7.7.1 selected Node 24.24.0, npm 11.21.3, CPython 3.14.11 and JDK 17.0.21.1. The shared PostgreSQL process IDs and listeners stayed unchanged. |
| Web | React 19.3.1, TypeScript 7.1.2, Vite 8.4.4 and Tailwind 4.3.5. Clean lockfile install, type check, build and one Vitest render check passed. Loopback preview returned HTML, CSS and JavaScript. npm audit reported zero known vulnerabilities at check time. |
| API | FastAPI 0.168.3, Uvicorn 0.58.0, Pydantic 2.14.4, SQLAlchemy 2.1.10, psycopg 3.3.10 and Alembic 1.20.1. All 13 pytest cases passed, including native OpenAPI 3.1 validation and rejection of target overrides. Live Uvicorn returned the expected 404 responses. pip check passed. All 45 wheel pins matched PyPI hashes and installed versions. Version records listed no known advisories at check time. |
| PostgreSQL | Repeated init, stop, start, live SQLAlchemy runtime connections and Alembic current succeeded. Both public schemas contained zero relations. All four cross-database attempts were denied. A second disposable cluster verified fresh setup, denied runtime DDL, transactional rollback, inverse Alembic operations and a custom-format dump and restore of one synthetic row with its table owner. The temporary cluster was stopped and removed. No application revisions ran. |
| Android | Gradle 8.13, AGP 8.13.2, Kotlin 2.3.21, Compose BOM 2026.03.00. Clean offline debug build, unchanged locks and APK v2 signature verified. Final offline lint had zero errors and one warning for target 36. Online checks flagged newer tools and dependencies. The SDK XML reader warned about version 4 metadata and two native libraries were packaged without stripping. The JVM test task reported `NO-SOURCE`. |

The Android application ID `com.qualivern.app` and minimum API 26 are provisional. No physical device or emulator run, browser interaction suite, feature acceptance, live provider call, worker setup, production recovery test or release signing occurred. The dependency checks are snapshots. Review patches and device support again before release.


## Local execution after migration 0018

Use the repository tool shell with Android enabled. Run `python scripts/m01.py serve` after building the web client, then `python scripts/m01.py worker` in a second tool shell. The dispatcher needs the installed Python 3.13 Playwright environment and Chrome. The API creates the private signing key in the protected PostgreSQL state directory once. The dispatcher and local build command read that same key. The service derives its evidence key from it. Keep this key private and stable. An unavailable or replaced key prevents retrieval.

A reviewer must approve an unedited functional criterion case with the exact text “Confirmation shows the order number”. Assign a separate operator and open Execution. Select a named profile and that case. The Chrome page and single-use HTTP server are synthetic. The dispatcher checks grants and current approval again. Refresh jobs for authoritative results. A worker that exits unexpectedly leaves an interrupted job after the lease expires and the dispatcher resumes. Retention requires a running dispatcher. Isolated here means a fresh process, directory, minimal environment and fixed trusted inputs under the local user. There is no OS sandbox for arbitrary workloads.

An operator can select a fixed API profile and save a private draft before any case is ready. The server stores only the catalog reference and ownership metadata. Use saved request restores that selection on either client. A separate queue command requires a current approved revision.

The mobile inventory is empty by default. Only on a dedicated authorized, already running disposable emulator, pin `QV_CHECKOUT_LAB` in both processes to `emulator-5554:<debug APK SHA-256>:<androidTest APK SHA-256>` using the actual assigned emulator port and lowercase digests of preinstalled APKs. Never configure a personal phone. The worker checks both package hashes, runs only CheckoutLabTest and discards raw output. No install, reset, logcat or global screenshot command is available. Expiry or loss during work quarantines the target. Only unused reservations can be released manually.


## Local build inbox

After starting the API once, run `python scripts/m01.py build-event PROJECT_UUID` from the tool shell on main with a clean web tree. The command builds the web bundle offline and signs the project, repository, commit, branch, pipeline and bundle digest. A project integrator can bind that event to an approved checkout check from Execution. Repeated delivery resolves to one job. Removing the private per-project manifest from .local/tls or replacing it invalidates outstanding dispatch authority. The synthetic downstream test checks the fixture only. It cannot attest that the whole product works or release any build.


## Provider setup

Email/password uses explicitly provisioned identities. Use `python scripts/m01.py provision` in a private terminal. Sign in first and link each provider from Sign-in methods. Email matching never enrolls an account. OAuth clients must be registered for this local service before the provider buttons become usable.

| Provider | Exact callback | Hidden credential prompt |
|---|---|---|
| Google web client | `https://localhost:8443/api/v1/auth/oauth/google/callback` | `python scripts/m01.py oauth google` |
| GitHub OAuth app | `https://localhost:8443/api/v1/auth/oauth/github/callback` | `python scripts/m01.py oauth github` |

Use the protected TLS directory on the service machine. Both prompts are hidden. The command updates only the chosen provider in ignored `.local/tls/oauth.json` under the directory's private ACL. Environment overrides take precedence. Restart the service after changes. Do not paste secrets into chat, shell arguments, the browser client, APK, screenshots or project files.


## Single-command startup on the configured machine

Run these alternatives from the repository root with PowerShell 7. They require the checked out tools, installed web dependencies, existing private cluster migrated to 0018, Python 3.13 with Playwright and Chrome. The desktop workflow is independent of Android unless a lab is explicitly configured.

| Command | Effect |
|---|---|
| `pwsh -NoProfile -File .\start.ps1` | Validate checkout TLS, start and check the existing cluster, build offline, check runtime table access, verify HTTPS and serve the application and dispatcher at [localhost](https://localhost:8443/). Ctrl+C stops both child services. |
| `pwsh -NoProfile -File .\start.ps1 -Check` | Run the same preflight and exercise the actual web and authentication endpoints. Stop without dispatching work. |
| `pwsh -NoProfile -File .\start.ps1 -Defence` | Run the synthetic workflow on qualivern_test with live provider configuration disabled. The service restarts and reopens a report and protected screenshot. The script exits after verification. |

Use one mode at a time. Occupied port 8443 causes a refusal. No global trust, firmware, package installation, data reset or account creation occurs on normal startup. The launcher verifies the HTTPS certificate using the checkout’s own certificate file. The OS browser may display a warning for this private identity. Never install a trust root for a demonstration. Normal operation requires a previously provisioned identity. The test mode supplies its own temporary identities.
