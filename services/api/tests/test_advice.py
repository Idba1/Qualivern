"""Synthetic data only. No model account, HTTP client or study result."""
import json
import pytest

from app.advice import SAMPLE, FixtureAdapter, GeminiAdapter, request, verify_with_advice
from tests.test_validations import step


@pytest.mark.parametrize("purpose", ["clarify", "edge", "check", "wording"])
def test_synthetic_envelope(purpose):
    def transport(payload):
        minimized = json.loads(payload["contents"][0]["parts"][0]["text"])
        assert minimized == {"purpose": purpose, "criterion:1": SAMPLE}
        output = FixtureAdapter().suggest(purpose, SAMPLE)
        return {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": output}]}}]}

    result = request(GeminiAdapter(transport), purpose, SAMPLE, synthetic=True)
    assert result.status == "draft" and result.advice.purpose == purpose


def test_no_traffic_invalid_schema_and_outage():
    denied = GeminiAdapter(lambda _: pytest.fail("disclosure"))
    assert request(denied, "edge", SAMPLE).status == "withheld"
    assert request(denied, "edge", "private-canary", synthetic=True).status == "withheld"
    assert request(GeminiAdapter(lambda _: {}), "check", SAMPLE, synthetic=True).status == "quarantined"

    def timeout(_):
        raise TimeoutError
    assert request(GeminiAdapter(timeout), "check", SAMPLE, synthetic=True).status == "indeterminate"


def test_model_cannot_clear_an_unsupported_or_stale_source():
    item = step(SAMPLE, text=SAMPLE, kind="criterion")
    outcome, findings, advice = verify_with_advice([item], {}, True, FixtureAdapter(), synthetic=True)
    assert outcome != "clear" and findings and advice[0].status == "draft"
