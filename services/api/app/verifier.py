"""Deterministic M04 assertion verification (QR-06). No model is used.

Every atomic expectation gets exactly one finding. The classes are:

- structural: the step cannot be checked (FR-M04.01).
- unsupported: no cited evidence for the claim (FR-M04.02).
- contradicted: the confirmed rule gives a different outcome for the input (FR-M04.03).
- held: a person must interpret it, for example a stale source, a one-way rule or free text (FR-M04.04).
- supported: the cited evidence agrees.

A one-way rule never implies the opposite outcome. Values are compared exactly, never rounded or
converted. Findings never grant approval. M05 decides.
"""

import re
from decimal import Decimal
from hashlib import sha256

from app.generation import HOLDS

METHOD = "rules-v2"
BLOCKING = ("structural", "unsupported", "contradicted")
NUMBER = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?(?![\w])")


def _numbers(text):
    found = set()
    for raw in NUMBER.findall(text):
        cleaned = raw.replace(",", "")
        try:
            found.add(Decimal(cleaned))
        except ArithmeticError:
            continue
    return found


def _same_text(left, right):
    return " ".join(left.split()) == " ".join(right.split())


def _matches_input(data, value, unit):
    """Only a single explicit measurement can be bound to the claim without guessing."""
    if len(data) != 1:
        return False
    measurement = re.fullmatch(r"(-?[0-9]+(?:\.[0-9]+)?)\s+(.+)", data[0]["value"].strip())
    return bool(measurement and measurement[2] == unit and Decimal(measurement[1]) == value)


def _verdict(rule, value, expects):
    """One rule against one claim. Returns (class, reason, holds)."""
    holds = HOLDS[rule["comparator"]](value, Decimal(rule["threshold"]))
    two_way = bool(rule.get("otherwise"))
    if expects == "consequence":
        if holds:
            return "supported", "rule_agrees", holds
        return ("contradicted", "rule_contradicts", holds) if two_way else ("held", "one_way_rule", holds)
    if expects == "otherwise":
        if not two_way:
            return "unsupported", "no_alternative_outcome", holds
        return ("contradicted", "rule_contradicts", holds) if holds else ("supported", "rule_agrees", holds)
    # not_consequence
    if holds:
        return "contradicted", "rule_contradicts", holds
    return ("supported", "rule_agrees", holds) if two_way else ("held", "one_way_rule", holds)


def _rule_evidence(rule):
    return {key: rule.get(key) for key in
            ("id", "clauseId", "condition", "comparator", "threshold", "unit", "consequence", "otherwise")}


def _check(step, rules, stale):
    expected = step["expected"]
    sources = step["sources"]
    cited = [{"clauseId": item["clause_id"], "kind": item["kind"], "text": item["text"],
              "start": item.get("start"), "end": item.get("end")} for item in sources]
    evidence = {"expected": expected, "claim": None, "sources": cited}
    if not expected or not expected.strip():
        return "structural", "missing_expected", None, evidence
    if not sources:
        return "structural", "missing_source", None, evidence
    for item in sources:
        if not item.get("span_matches", True) or sha256(item["text"].encode()).hexdigest() != item["fragment_hash"]:
            return "unsupported", "citation_mismatch", item["clause_id"], evidence

    claim = None
    if step["input"] and step["predicate"] and step["predicate"].get("expects"):
        claim = {"value": step["input"].get("value"), "unit": step["input"].get("unit"),
                 "expects": step["predicate"]["expects"]}
        evidence["claim"] = claim
    if stale:
        # Preserve the original citations for inspection without evaluating superseded rules.
        evidence.update(sourceVersionId=step.get("source_version_id"), approvedVersionId=step.get("approved_version_id"))
        return "held", "stale_source", None, evidence
    cited_rules = [rules[item["clause_id"]] for item in sources if item["clause_id"] in rules]

    # Every number in the expectation must come from a cited clause, a cited confirmed rule or the claim.
    allowed = set().union(*(_numbers(item["text"]) for item in sources))
    allowed |= {Decimal(rule["threshold"]) for rule in cited_rules}
    if claim:
        allowed |= _numbers(str(claim["value"]))
    if unsourced := sorted(_numbers(expected) - allowed):
        evidence["values"] = [format(value, "f") for value in unsourced]
        return "unsupported", "value_not_in_source", None, evidence

    if claim is None:
        for item in sources:
            if item["kind"] == "criterion" and _same_text(expected, item["text"]):
                return "supported", "verbatim_criterion", item["clause_id"], evidence
        return "held", "not_representable", None, evidence

    try:
        value = Decimal(str(claim["value"]))
    except ArithmeticError:
        return "structural", "invalid_claim", None, evidence
    relevant = [rule for rule in cited_rules if rule["unit"] == claim["unit"]]
    if not relevant:
        if cited_rules:
            evidence["rules"] = [_rule_evidence(rule) for rule in cited_rules]
            return "held", "unit_mismatch", None, evidence
        # Text without a confirmed rule ("refunds normally allowed") defers to a person.
        return "held", "rule_not_confirmed", None, evidence
    if step.get("test_data") and not _matches_input(step["test_data"], value, claim["unit"]):
        evidence["testData"] = step["test_data"]
        return "held", "input_mismatch", None, evidence
    verdicts = [(rule, *_verdict(rule, value, claim["expects"])) for rule in relevant]
    evidence["rules"] = [dict(_rule_evidence(rule), holds=holds, verdict=klass)
                         for rule, klass, _, holds in verdicts]
    if len({klass for _, klass, _, _ in verdicts}) > 1:
        return "held", "conflicting_sources", None, evidence
    rule, klass, reason, _ = verdicts[0]
    return klass, reason, rule["clauseId"], evidence


def evaluate(steps, rules, stale):
    """steps: ordered dicts with ordinal, assertion_id, expected, input, predicate and sources
    (clause_id, kind, text, fragment_hash). rules: clause ID to confirmed rule. stale: the case
    cites a revision that is no longer the approved one. Returns (outcome, findings)."""
    findings = []
    if not steps:
        findings.append({"step": None, "assertion_id": None, "clause_id": None, "class": "structural",
                         "reason": "no_steps", "evidence": {}})
    elif [step["ordinal"] for step in steps] != list(range(1, len(steps) + 1)):
        findings.append({"step": None, "assertion_id": None, "clause_id": None, "class": "structural",
                         "reason": "step_order", "evidence": {"ordinals": [step["ordinal"] for step in steps]}})
    for step in steps:
        klass, reason, clause_id, evidence = _check(step, rules, stale)
        findings.append({"step": step["ordinal"], "assertion_id": step["assertion_id"], "clause_id": clause_id,
                         "class": klass, "reason": reason, "evidence": evidence})
    classes = {item["class"] for item in findings}
    outcome = "blocked" if classes & set(BLOCKING) else "held" if "held" in classes else "clear"
    return outcome, findings
