# QV-003 prerequisites and safe sequence

**QV-002 planning checklist.** The owner authorized local setup in QV-003. See the [tested setup and verification record](local-development.md) for current commands and results. The [inventory](environment-audit.md) and [version selection](../architecture/technology-stack.md) describe the earlier assessment.

## What to obtain

1. Use the existing repository, Git, editor and browsers. Check origin, HEAD and unrelated files before generating anything. Keep the root README and test.py intact. No remote action is required.
2. Select Node **24.24.0 LTS** with its npm 11.21.3 and standard x64 CPython **3.14.11** side by side where possible. Their official [Node release index](https://nodejs.org/dist/index.json) and [Python Windows installers](https://www.python.org/downloads/windows/) provide version evidence. Verify integrity, current patches and effective versions again. Existing Node and Python should continue to work for other projects.
3. Create a dedicated Python virtual environment and npm workspace only after authorization. Pin compatible direct and transitive dependencies with hashes or lockfiles and retain the runtime version record. Separate application and test dependencies. No global framework installations. Do not install provider SDKs, workers, Redis, an emulator or browser binaries to initialize M01.
4. Reuse the non-default Android SDK with platform 36, build tools 36.0.0 and platform-tools. Check the Gradle-managed JDK 17 release and compiler. Use project-local SDK and Gradle JDK settings excluded from Git. Obtain the verified Gradle 8.13 wrapper distribution, Android plugins and dependencies for the [native build](../architecture/android-architecture.md). Install a supported stable Android Studio only if using its IDE features. A verified command-line build is acceptable. Check license terms before accepting any on the owner's behalf.
5. Prefer an authorized physical Android device for runtime tests. Confirm USB debugging consent and a trusted development TLS path. Without a phone, arrange an approved emulator-capable host or separately approve virtualization changes. Do not silently alter firmware. See [Google acceleration guidance](https://developer.android.com/studio/run/emulator-acceleration) and [device test instructions](https://developer.android.com/studio/run/device).
6. Target existing PostgreSQL **18**, using matching-major binaries by explicit location. No second installation recommended. Check [supported minor versions](https://www.postgresql.org/support/versioning/) and plan 18.7 or a newer supported security patch with the instance administrator. Never upgrade, restart or reconfigure a shared instance as a side effect of scaffolding.

## Verification order for the next task

| Gate | Evidence before advancing | If unavailable |
|---|---|---|
| Scope | Owner permits named setup actions and dependencies. Record academic stack consultation and actual install boundaries. | Continue non-mutating design review. |
| Toolchain | Check compiler/runtime paths and versions in a fresh project shell. Keep generated caches and secrets outside source control. Verify available space. | Pause only that build target. No use of embedded agent runtimes as product dependencies. |
| Repository | Approve proposed paths, example setting names with dummy values, ignore rules and lockfile policy. Inspect status before staging. | Stop on overlapping files. Never run a force scaffold over existing files. |
| Database | Verify permission, actual server major, target port, local-only access policy, name availability, backup state and isolated roles per [database plan](../database/database-design.md). | No privileged fallback and no reuse of unrelated schemas. Scaffold independent clients if permitted. |
| Local verification | Build a minimal shell per approved scope, validate contract references, verify isolated development and test targets and rehearse disposable migration and recovery when authorized. Record sanitized commands and actual outcomes. | Report each failing or unrun check. Do not claim feature readiness from an empty build. |

The initial environment needs no paid model, cloud subscription, app store account or release policy. Do not provision privileged accounts or enable external traffic until the corresponding decisions are recorded.
