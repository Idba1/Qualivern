# Shared HTTP contract

The [OpenAPI 3.1 document](openapi.json) is the initial M01 design for both clients. The [full inventory](endpoint-inventory.md) is planning scope. No route has been implemented or enabled. See [security](../architecture/security-architecture.md), the [role matrix](../requirements/permission-matrix.md) and the [data dictionary](../database/data-dictionary.md). D2, D4 and D9 cover remaining foundational policy.

## Representation and versioning

- Use HTTPS and /api/v1. Use plural resource nouns, UUIDs as opaque path identifiers and lower-case hyphenated path segments. JSON keys use camelCase. Enum codes use lower snake case. Serialize instants in UTC with an explicit Z and exact monetary values as validated integer units or canonical decimal strings according to the approved rule. Never infer currency or compare binary floats as business thresholds.
- The specification version labels the contract draft. Breaking request, meaning or required-field changes need a new API major and a tested transition for installed Android versions. Versioned clients must be tested before adding fields to closed schemas. Unknown enum states render non-actionable. A changed database schema alone does not change the HTTP major.
- GET is safe. POST creates a resource or an event. PUT replaces all client-writable fields on the addressed resource. DELETE revokes a session. Server-owned timestamps, grants, approval attributes and identities cannot be mass assigned. Reject unsupported media and unknown write properties. Use JSON resource bodies directly. Return 200 for reads and successful replacements, 201 for creation, 202 with job reference for queued work, 204 for logout. No secrets or query text in monitoring URLs.
- All responses carry X-Correlation-Id and no-store caching for private content. Browser login returns Set-Cookie and a Session representation. Native login returns a bearer accessToken and Session data. No shared session refresh flow. Error objects use [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457) application/problem+json. Never include rejected secret values or stack traces.

### Authentication and effective authority

1. Browser requests GET /auth/csrf before sign-in. Bind the returned challenge to a server-protected, short-lived pre-authentication nonce cookie __Host-qv_pre or the active session. Require the matching X-CSRF-Token and exact configured Origin on browser writes, including login. Use a signed, expiring pre-auth nonce, keep the signing secret server-side and discard the nonce on login. Rotate to a new session-bound challenge. Web login must set __Host-qv_session with Secure, HttpOnly, SameSite=Lax and Path=/, no Domain. Fetch the authenticated challenge again on login. Refuse cross-origin credential reads.
2. Native Android sends JSON to /auth/native-sessions without cookies or browser Origin. Use the returned opaque bearer in process memory only. Browser authentication never yields an API bearer. Deny mixed channels, replayed revoked sessions, missing grants and disabled identities. OpenAPI models the browser cookie plus CSRF as an AND pair and native bearer as the alternative. The conditional Origin rule also applies where the shared header is optional in the schema.
3. GET /auth/session restores visible entitlements but cannot replace checks on later requests. Explicitly configured governancePolicyIds are available only to authorized creators. If no authorized bootstrap mapping exists, project creation stays unavailable. The proposed policy must grant the creator a defined membership for the returned view. No implicit approval role. Role codes map to the project matrix. Active membership grants base member access. Return member plus configured specialized roles for an active membership, and an empty set for a revoked one. Validate permitted combinations and deny self-escalation in the transaction.
4. No registration, persistent native session, arbitrary role editing, self-approval exception or unapproved release route. On expiry or invalidation clear sensitive views and prompt for sign-in. DELETE /auth/session revokes current session and expires browser cookie. Repeated logout after revocation may return 401. Locally clear on either outcome. Offline logout clears local state and reports unconfirmed server revocation. Never retain a raw token solely to replay logout.
5. Every project read and write derives actor from credentials, resolves project and subject together and checks authorization, assignment and current status. Confirm again when committing decisions and serving protected evidence. Filter membership **before** pagination and counts. Invalid UUID is a validation error. An inaccessible resource may use the same 404 as an absent resource.

### Mutation and conflict handling

Use a fresh UUID Idempotency-Key per client domain write, including create and edit. For an exact retry preserve actor, method, resource path, original precondition and canonical validated payload. Use a versioned digest of this tuple. Auth operations are excluded from receipt caching. Internal worker reports use the fenced attempt and result digest. Provider ingress uses the verified integration and delivery ID with a payload digest. Each delivery can authorize at most one logical job. Sign-in is never silently repeated. Store the actor/key pair uniquely. After authentication and current authorization, check receipts **before** evaluating a repeated If-Match. For an exact completed request return its recorded resource result only if all returned fields are still permitted. Do not repeat the effect. When permission changed, withhold the prior representation. Different digest returns 409. An in-progress request returns conflict with a reconciliation code or its existing job link. An expired replay window requires resource reconciliation before another intent.

A versioned GET or PUT emits a strong quoted ETag based on a resource-specific version or the exact authorized representation. Never use a workspace tag for its settings or members. Mutating an existing versioned resource requires one matching If-Match, no wildcard. Missing gives 428. Stale gives 412 with no mutation. Reload and compare, then issue a new key after user resolution. The role-dependent project read has its own representation tag. Use distinct settings and membership versions. A generation or job submit pins immutable inputs, and the server rejects an obsolete baseline even with a fresh key.

**Example.** The browser reads preferences with ETag "pref-5". Android saves its own draft using "pref-5", obtaining "pref-6". The browser's write receives 412. It preserves the draft, reads the new choices and asks the user to resolve. Resending the successful Android intent with the original key after acknowledgment loss replays the existing result.

### Errors and list queries

```json
{
  "type": "urn:qualivern:problem:validation",
  "title": "A field needs correction",
  "status": 422,
  "code": "invalid_input",
  "correlationId": "118ab8c0-82ea-47dd-8f8c-91300cd2f1a2",
  "errors": [{"pointer": "/name", "code": "blank"}]
}
```

Use 400 for invalid request syntax or cursors, 401 for invalid identity, 403 for denied action, 404 for absent or hidden scope, 409 for state or key conflict, 412 or 428 for version errors, 422 for field rules, 429 for capacity limits and 503 for unavailable dependencies. If a delay is known supply Retry-After on overload. Never auto-retry an uncertain non-idempotent operation. Return field errors by JSON Pointer and localize the displayed explanation in the client.

Lists return items and nextCursor, null at the end. Use q for a bounded literal search on visible names, limit for requested page size and sort=created_at or -created_at with id as a stable tie breaker in the same direction. Default ascending. Bound permitted sizes and default limits in configuration. Bind the opaque authenticated cursor to scope, sort, filters, version and last tuple. Refuse tampered or mismatched cursors. Reset on scope or access changes. Module-specific filters include baselineId, status and assignment only where declared. Empty results are successful lists.

## Extended interfaces • later increments

- A job submission returns 202 with id, state, attemptId when assigned, version, status link and correlationId. Request cancellation as a separate recorded intent. States are queued, running, succeeded, failed, interrupted, indeterminate and cancelled. Queued cancellation is terminal before claim. Running cancellation sets cancelRequestedAt and awaits acknowledgment. A disconnect does not cancel. Recheck authorization and state on every retry. Reconcile unknown effects before starting another attempt. Terminal results remain immutable. Poll the status link with bounded backoff only while the view is active. Job success does not imply a passing test.
- Internal worker interface is separate from the public API. Authenticated worker identity can request a scoped claim, heartbeat its own attempt, submit permitted step evidence and finalize once with the active fencing capability. Reject old lease, mismatched job, wrong project and altered duplicate payload. Workers have no project-list or review rights.
- Reserve evidence metadata against an authorized run, then stream permitted bytes to an opaque attachment ID with the declared type, size and digest. Bind repeat content to the same digest. Inspect and redact in private quarantine. Enable retrieval only for ready, authorized, unexpired content after verifying digest. Deny active or unsafe content. A partial upload remains pending. Return safe metadata only to eligible users. D4 controls limits. D7 governs separate export and publication rights.
- Audit records include actor or service, resource, project if applicable, timestamp, policy and revision, operation outcome, reason and correlation ID. Return only permitted resource history, never entire internal logs. Record a retry as transport activity without creating duplicate business events.

Contract review references [OpenAPI 3.1](https://spec.openapis.org/oas/v3.1.0.html) and [HTTP semantics](https://www.rfc-editor.org/rfc/rfc9110). Check actual response headers and cross-field constraints separately from structural validation.
