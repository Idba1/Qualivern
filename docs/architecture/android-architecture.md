# Native Android client

## Recommended compatible baseline

Select Android Studio stable with support for AGP 8.13.2 if an IDE is needed. Android Studio is optional for a command-line build. The following combination deliberately avoids the additional built-in Kotlin migration of AGP 9 for this initial project. Revalidate the IDE support window and advisories before locking dependencies.

| Layer | Selection and checks |
|---|---|
| Build | [Android Gradle plugin 8.13.2](https://developer.android.com/build/releases/agp-8-13-0-release-notes), Gradle wrapper 8.13, JDK 17 for Gradle and JVM target, compile and target API 36, build tools 36.0.0. AGP 8.13.2 supports Kotlin 2.3 and API up to 36.1. Avoid using default JDK 23 or cached wrapper 9.4.1 for this pair. |
| Language | [Kotlin 2.3.21](https://kotlinlang.org/docs/gradle-configure-project.html) with matching Compose compiler and serialization plugins. Its listed Gradle 7.6.3–9.3.0 and AGP 8.2.2–9.0.0 ranges include these choices. Proposed minSdk 26 pending D9 and device evidence. Distribution target rules must be rechecked before publication. |
| UI | [Compose BOM 2026.03.00](https://dl.google.com/dl/android/maven2/androidx/compose/compose-bom/2026.03.00/compose-bom-2026.03.00.pom) maps UI 1.10.5 and Material 3 1.4.0. Use the [same BOM](https://developer.android.com/develop/ui/compose/bom) for UI instrumentation dependencies. |
| State | [Activity Compose 1.12.4](https://developer.android.com/jetpack/androidx/releases/activity), [Lifecycle 2.10.0](https://developer.android.com/jetpack/androidx/releases/lifecycle), [Navigation 3 UI 1.0.1](https://developer.android.com/jetpack/androidx/releases/navigation3), [DataStore Preferences 1.2.1](https://developer.android.com/jetpack/androidx/releases/datastore). |
| Transport | [Retrofit 3.0.0](https://repo.maven.apache.org/maven2/com/squareup/retrofit2/retrofit/3.0.0/retrofit-3.0.0.pom), matching converter-kotlinx-serialization, [kotlinx.serialization JSON 1.10.0](https://repo.maven.apache.org/maven2/org/jetbrains/kotlinx/kotlinx-serialization-json/1.10.0/kotlinx-serialization-json-1.10.0.pom). Align OkHttp and MockWebServer using [OkHttp BOM 4.12.1](https://repo.maven.apache.org/maven2/com/squareup/okhttp3/okhttp-bom/4.12.1/okhttp-bom-4.12.1.pom), superseding Retrofit's declared 4.12.0. |

The developer matrices and Google Maven / Maven Central POMs established candidate compatibility in QV-002. [QV-003](../setup/local-development.md) verified the Gradle resolution, debug APK, lint and signature. Installation, rotation and authenticated client behavior still need authorized device checks when those features exist.

## One application, feature packages

Use a single activity and an app-level dependency container with constructor injection. Follow [Android architecture guidance](https://developer.android.com/topic/architecture/recommendations). Group destinations by the [module boundaries](module-boundaries.md). Typed navigation keys carry opaque resource IDs, never serialized credentials or decisions. Use compact drill-in on phones and list/detail on wide windows. Back navigates to the originating filtered list. Preserve the 43 module-view references and directory in TP-DES-002. Supporting pickers and dialogs are states, not extra product modules.

| Layer | Responsibility and failure handling |
|---|---|
| Compose screen | Render immutable view state and send intents. Recompose on theme or role changes. Guard edits on Back and keep submit clear of insets. Announce validation errors and retain field focus. |
| Screen ViewModel | Expose StateFlow with lifecycle-aware collection. Hold current draft through rotation, track operation ID and pending state, cancel obsolete reads on project switch. Process death restores only safe navigation identifiers, then reauthenticate and fetch current resources. No guarantee of restoring sensitive unsaved text. |
| Repository | Map API DTOs into domain display state. Never decide authorization or re-evaluate assertions locally. Key state by account, project and revision. Keep only non-sensitive preferences in DataStore. No offline approval, local SQL replica or implicit write queue. |
| Network adapter | Use suspend calls, TLS, explicit host allowlist and per-request session attachment. No cookie jar or WebView sign-in. Parse problem details, surface field pointers, keep unknown statuses non-actionable and retry reads with a bounded policy. |

## Session and continuity

Use POST /api/v1/auth/native-sessions with the native response contract. Keep the bearer secret in process memory, never in DataStore, saved state, analytics, deep links or logs. On expiry end sensitive views, clear credentials and request sign-in. On logout revoke the current session when possible, clear the active cache and explain any unconfirmed server revocation. An offline sign-out cannot promise remote revocation. Use [network security configuration](https://developer.android.com/privacy-and-security/security-config) to isolate any approved debug CA from release builds.

For a write retain one Idempotency-Key per intent. Supply the last ETag as If-Match on versioned edits. A stale response triggers reload and comparison, never a silent overwrite. After a lost acknowledgment query the authoritative resource or retry the exact intent under the same key. On reconnect read status by job ID, stop polling in the background and resume when visible. Activity destruction cannot cancel a remote attempt. Explicit cancellation follows [API conventions](../api/api-conventions.md).

Select redacted attachments through platform pickers. Do not request blanket storage or device-control permissions. A remote M17 target is selected from the permitted backend inventory. The client never issues ADB commands, hosts Appium, assumes the phone is a target or holds worker credentials. Apply the [token contract](design-tokens.md) across all destinations. Exercise QR-01–09, real-device rotation, connectivity loss and denial flows per the [test plan](testing-strategy.md).
