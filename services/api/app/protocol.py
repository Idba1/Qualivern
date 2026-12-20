"""Version checks, replay protection and signed keyset pagination for M01."""

from base64 import b64decode, urlsafe_b64encode
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from hmac import compare_digest
import json
import re
from typing import Literal
from uuid import UUID

from fastapi import Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, tuple_

from app.core import Problem, audit
from app.models import Receipt
from app.security import sign


def digest(*values):
    return sha256(json.dumps(values, sort_keys=True, separators=(",", ":"),
                             default=str).encode()).hexdigest()


def tag(kind, record, representation):
    return '"' + digest(kind, record.id, record.version, representation) + '"'


def check_version(given, current):
    if not given:
        raise Problem(428, "precondition_required")
    if not re.fullmatch(r'"[!-!#-~]+"', given):
        raise Problem(400, "invalid_precondition")
    if given != current:
        raise Problem(412, "stale_version")


class Write:
    """Call replay only after checking current access, before comparing the version."""

    def __init__(self, db, request: Request, actor, payload):
        self.db, self.request, self.actor = db, request, actor
        keys = request.headers.getlist("idempotency-key")
        if len(keys) != 1:
            raise Problem(422, "invalid_operation_key")
        try:
            self.key = UUID(keys[0])
        except ValueError:
            raise Problem(422, "invalid_operation_key") from None
        matches = request.headers.getlist("if-match")
        if len(matches) > 1:
            raise Problem(400, "invalid_precondition")
        self.match = matches[0] if matches else None
        self.path = request.url.path
        self.fingerprint = digest("v1", actor.id, request.method, self.path, self.match,
                                  payload.model_dump(mode="json"))

    def replay(self, response: Response, *, authorize=None):
        # The DB lock serializes simultaneous submissions even before a receipt exists.
        lock = int.from_bytes(bytes.fromhex(digest(self.actor.id, self.key))[:8], signed=True)
        self.db.execute(select(func.pg_advisory_xact_lock(lock)))
        receipt = self.db.scalar(select(Receipt).where(
            Receipt.actor_id == self.actor.id, Receipt.operation_key == self.key,
        ))
        if not receipt:
            return None
        if receipt.request_digest != self.fingerprint:
            raise Problem(409, "key_reused")
        if receipt.expires_at <= datetime.now(UTC):
            raise Problem(409, "reconcile_required")
        saved = receipt.result
        if authorize:
            authorize(saved["body"])
        response.status_code = receipt.http_status
        response.headers.update(saved["headers"])
        return saved["body"]

    def finish(self, response, action, record, body, *, kind, project_id=None, created=False,
               etag=None, location=None):
        # The tag kind matches the GET of the same resource, so a saved tag stays usable.
        headers = {"ETag": etag or tag(kind, record, body)}
        if created:
            headers["Location"] = location or f"/api/v1/projects/{record.id}"
        response.headers.update(headers)
        audit(self.db, self.request, action, actor_id=self.actor.id, project_id=project_id,
              subject_id=record.id, revision=record.version)
        self.db.add(Receipt(
            actor_id=self.actor.id, project_id=project_id, operation_key=self.key,
            route=self.path, resource_ref=str(record.id), request_digest=self.fingerprint,
            http_status=201 if created else 200, result={"body": body, "headers": headers},
            expires_at=datetime.now(UTC) + timedelta(hours=24),
        ))
        return body


class Page(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cursor: str | None = Field(default=None, max_length=512)
    limit: int = Field(default=25, ge=1, le=100)
    q: str | None = Field(default=None, pattern=r"\S", max_length=160)
    sort: Literal["created_at", "-created_at"] = "created_at"

    def rows(self, db, statement, resource, label, scope, *, include_total=False):
        descending = self.sort.startswith("-")
        binding = digest("page-v1", scope, self.q, self.sort, self.limit)
        if self.q:
            if "\0" in self.q:
                raise Problem(400, "invalid_search")
            statement = statement.where(label.icontains(self.q, autoescape=True))
        if include_total:
            # The same statement supplies the filtered total before applying the keyset boundary.
            count = select(func.count()).select_from(statement.subquery())
            statement = statement.add_columns(count.scalar_subquery().label("total"))
        if self.cursor is not None:
            payload, _, signature = self.cursor.partition(".")
            if not self.cursor.isascii() or not compare_digest(signature, sign(binding, payload)):
                raise Problem(400, "invalid_cursor")
            try:
                when, record_id = json.loads(b64decode(payload, altchars=b"-_", validate=True))
                boundary = (datetime.fromisoformat(when), UUID(record_id))
            except (ValueError, TypeError):
                raise Problem(400, "invalid_cursor") from None
            position = tuple_(resource.created_at, resource.id)
            statement = statement.where(position < boundary if descending else position > boundary)
        order = (resource.created_at, resource.id)
        if descending:
            order = tuple(expr.desc() for expr in order)
        rows = db.execute(statement.order_by(*order).limit(self.limit + 1)).all()
        cursor = None
        if len(rows) > self.limit:
            rows.pop()
            last = rows[-1][0]
            raw = json.dumps([last.created_at.isoformat(), str(last.id)]).encode()
            payload = urlsafe_b64encode(raw).decode()
            cursor = payload + "." + sign(binding, payload)
        if include_total:
            total = rows[0].total if rows else (db.scalar(count) if self.cursor else 0)
            return [row[:-1] for row in rows], cursor, total
        return rows, cursor
