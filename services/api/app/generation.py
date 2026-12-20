"""Deterministic M03 case derivation from an approved requirement revision. No model is used.

Rule examples come only from rules an independent reviewer confirmed (FR-M02.06), using a
step size the author supplies. A rule without a step is held, never guessed (FR-M03.03).
Functional cases restate acceptance criteria verbatim. Edge cases need a model route (D3).
"""

from dataclasses import dataclass, field
from decimal import Decimal
from hashlib import sha256

METHOD = "rules-v1"
CATEGORIES = ("functional", "negative", "boundary", "edge")
HOLDS = {
    "<": lambda value, bound: value < bound, "<=": lambda value, bound: value <= bound,
    ">": lambda value, bound: value > bound, ">=": lambda value, bound: value >= bound,
    "=": lambda value, bound: value == bound,
}
WORDS = {"<": "below", "<=": "at most", ">": "above", ">=": "at least", "=": "exactly"}


@dataclass
class Source:
    clause_id: str
    kind: str
    start: int
    end: int
    fragment: str

    @property
    def hash(self):
        return sha256(self.fragment.encode()).hexdigest()


@dataclass
class Step:
    action: str
    data: list
    expected: str
    sources: list
    input: dict | None = None
    predicate: dict | None = None


@dataclass
class Case:
    category: str
    origin: str
    title: str
    steps: list
    clause_id: str
    preconditions: str | None = None
    priority: str | None = None


@dataclass
class Result:
    cases: list = field(default_factory=list)
    skipped: list = field(default_factory=list)


def _text(value: Decimal, scale: int) -> str:
    quantum = Decimal(1).scaleb(-scale)
    return format(value.quantize(quantum), "f")


def _rule_steps(rule, clause_source, step: Decimal):
    bound = Decimal(rule["threshold"])
    scale = max(-bound.as_tuple().exponent, -step.as_tuple().exponent, 0)
    unit, comparator = rule["unit"], rule["comparator"]
    points = []
    otherwise = rule.get("otherwise")
    for value in (bound - step, bound, bound + step):
        holds = HOLDS[comparator](value, bound)
        shown = _text(value, scale)
        # The claimed outcome is explicit so M04 can check it. A one-way rule only lets the
        # violated example claim that the consequence is not guaranteed.
        if holds:
            expects = "consequence"
            outcome = (f"Rule holds: {shown} {unit} is {WORDS[comparator]} {rule['threshold']} {unit}. "
                       f"Expect: {rule['consequence']}")
        elif otherwise:
            expects = "otherwise"
            outcome = (f"Rule is violated: {shown} {unit} is not {WORDS[comparator]} {rule['threshold']} {unit}. "
                       f"Expect: {otherwise}")
        else:
            expects = "not_consequence"
            outcome = (f"Rule is violated: {shown} {unit} is not {WORDS[comparator]} {rule['threshold']} {unit}. "
                       f"Do not accept \"{rule['consequence']}\" as met")
        points.append((value, holds, Step(
            action=f"{rule['condition']}. Use {shown} {unit}.",
            data=[{"name": rule["condition"], "value": f"{shown} {unit}"}],
            expected=outcome, sources=[clause_source],
            input={"value": shown, "unit": unit},
            predicate={"comparator": comparator, "threshold": rule["threshold"], "unit": unit, "holds": holds,
                       "expects": expects},
        )))
    return bound, points


def derive(code, revision, clauses, categories, steps):
    """clauses: frozen clauses with text and ruleDecision. steps: clause ID to step string."""
    result = Result()
    wanted = [item for item in CATEGORIES if item in categories]
    if "edge" in wanted:
        result.skipped.append({"category": "edge", "clauseId": None, "reason": "model_route_required"})
    for clause in clauses:
        rule = clause.get("ruleDecision")
        source = Source(clause["id"], "rule", clause["start"], clause["end"], clause["text"])
        if clause["source"].startswith("criterion:") and "functional" in wanted:
            number = clause["source"].partition(":")[2]
            result.cases.append(Case(
                "functional", "criterion", f"{code} criterion {number}: {clause['text']}"[:200],
                [Step(f"Perform the behavior described in acceptance criterion {number}.", [],
                      clause["text"], [Source(clause["id"], "criterion", clause["start"], clause["end"],
                                              clause["text"])])],
                clause["id"]))
        if not rule or rule["decision"] != "confirmed":
            continue
        rule_categories = [item for item in wanted if item in ("functional", "negative", "boundary")]
        if not rule_categories:
            continue
        raw = steps.get(clause["id"])
        if raw is None:
            result.skipped.append({"category": None, "clauseId": clause["id"], "reason": "step_required"})
            continue
        bound, points = _rule_steps(rule, source, Decimal(raw))
        label = f"{rule['condition']} {rule['comparator']} {rule['threshold']} {rule['unit']}"
        inside = [p for p in points if p[1]]
        outside = [p for p in points if not p[1]]
        # Partition representatives prefer values off the threshold, which the boundary case covers.
        valid = [p for p in inside if p[0] != bound] or inside
        invalid = [p for p in outside if p[0] != bound] or outside
        for category, chosen, title in (
                ("functional", valid, f"{code} valid partition: {label}"),
                ("negative", invalid, f"{code} invalid partition: {label}"),
                ("boundary", points, f"{code} boundary: {label}")):
            if category not in rule_categories:
                continue
            if not chosen:
                result.skipped.append({"category": category, "clauseId": clause["id"],
                                       "reason": "partition_not_applicable"})
                continue
            result.cases.append(Case(category, "rule_example", title[:200], [p[2] for p in chosen], clause["id"]))
    return result
