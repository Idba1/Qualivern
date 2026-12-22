"""D5 evidence policy. No public input, score, authorization or release command."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Gate = Literal["traceability", "manual_testing", "regression", "defects", "web_automation",
               "api_testing", "mobile_testing", "non_functional"]


class EvidencePolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    version: str = Field(pattern=r"^[a-z0-9-]{1,64}$")
    required: tuple[Gate, ...] = Field(min_length=1)
    max_age_seconds: int | None = Field(default=None, gt=0)

    def classify(self, gates, at: datetime):
        by_key = {item["key"]: item for item in gates}
        result = {}
        for name in self.required:
            item = by_key.get(name)
            state = item["state"] if item else "unavailable"
            if state not in ("stale", "available"):
                state = "unavailable"
            if state == "available" and self.max_age_seconds is not None:
                try:
                    age = (at - datetime.fromisoformat(item["sourceTime"])).total_seconds()
                    if age < 0:
                        state = "unavailable"
                    elif age > self.max_age_seconds:
                        state = "stale"
                except (KeyError, TypeError, ValueError):
                    state = "unavailable"
            result[name] = state
        return result


DEFAULT = EvidencePolicy(version="local-inspection-v1", required=(
    "traceability", "manual_testing", "regression", "defects", "web_automation",
    "api_testing", "mobile_testing", "non_functional"))


def inspect(body, at, policy=DEFAULT):
    statuses = policy.classify(body["gates"], at)
    for gate in body["gates"]:
        gate["state"] = statuses.get(gate["key"], "unavailable")
    # Independently guard every response even if a policy definition changes.
    body.update(score=None, policy={"id": None, "state": "not_approved", "decision": "D5"},
                decision={"state": "withheld", "reason": "release_policy_required"},
                viewer={"canDecide": False, "canOverride": False})
    return body
