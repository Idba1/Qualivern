"""D3 synthetic adapter boundary. No network transport is installed or selected by the API."""
from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app import verifier

Purpose = Literal["clarify", "edge", "check", "wording"]
SAMPLE = "Confirmation shows the order number"


class Advice(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    purpose: Purpose
    citation: Literal["criterion:1"]
    suggestion: str = Field(min_length=1, max_length=300, pattern=r"^[^\x00-\x1f]+$")


class Adapter(Protocol):
    name: str

    def suggest(self, purpose: Purpose, text: str) -> str: ...


class FixtureAdapter:
    name = "synthetic-v1"

    def suggest(self, purpose, text):
        examples = {"clarify": "Which order identifier is visible?",
                    "edge": "Review an order number with leading zeros.",
                    "check": "Compare the displayed identifier with the submitted order.",
                    "wording": "The confirmation omitted the order number."}
        return json.dumps(dict(purpose=purpose, citation="criterion:1", suggestion=examples[purpose]))


class GeminiAdapter:
    """Translate the generateContent JSON envelope using an injected synthetic transport."""
    name = "gemini-contract-v1"

    def __init__(self, transport):
        self.transport = transport

    def suggest(self, purpose, text):
        data = self.transport({
            "contents": [{"parts": [{"text": json.dumps({"purpose": purpose, "criterion:1": text})}]}],
            "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": 200},
        })
        candidate, = data["candidates"]
        if candidate["finishReason"] != "STOP":
            raise ValueError
        part, = candidate["content"]["parts"]
        return part["text"]


@dataclass(frozen=True)
class Result:
    status: str
    provider: str
    revision_hash: str
    advice: Advice | None = None


def request(adapter: Adapter, purpose: Purpose, text: str, *, synthetic=False):
    source = sha256(text.encode()).hexdigest()
    if not synthetic or text != SAMPLE or purpose not in ("clarify", "edge", "check", "wording"):
        return Result("withheld", adapter.name, source)
    try:
        raw = adapter.suggest(purpose, text)
        if type(raw) is not str or len(raw.encode()) > 2048:
            raise ValueError
        parsed = Advice.model_validate_json(raw)
        if parsed.purpose != purpose:
            raise ValueError
        return Result("draft", adapter.name, source, parsed)
    except (TimeoutError, OSError):
        return Result("indeterminate", adapter.name, source)
    except (ValueError, TypeError, KeyError, IndexError, ValidationError):
        return Result("quarantined", adapter.name, source)


def verify_with_advice(steps, rules, stale, adapter, *, synthetic=False):
    outcome, findings = verifier.evaluate(steps, rules, stale)
    advisory = [request(adapter, "check", step["expected"], synthetic=synthetic) for step in steps]
    return outcome, findings, advisory
