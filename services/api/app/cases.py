"""M03 rule-based generation and versioned test cases.

Only authors generate, edit and archive. Generation reads the revision pinned in the current
baseline and derives cases with the deterministic rules in app.generation. The model route
(FR-M03.02) stays disabled until D3, so nothing leaves the service. Generated cases are drafts:
generation never counts as execution or approval (FR-M03.06).
"""

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from sqlalchemy import func, select

from app import generation
from app.auth import Db, current_user
from app.core import Problem
from app.models import (
    Assertion, AssertionSource, Baseline, BaselineItem, CaseVersion, Generation, Requirement,
    RequirementClause, RequirementVersion, RuleDecision, TestCase, TestStep, User,
)
from app.protocol import Page, Write, check_version, digest, tag
from app.requirements import Priority, _approved, _author, _clause_text, _load, _replay
from app.workspaces import _member

router = APIRouter(prefix="/projects/{projectId}")
Actor = Annotated[User, Depends(current_user)]
Category = Literal["functional", "negative", "boundary", "edge"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Step = Annotated[str, Field(pattern=r"^[0-9]{1,12}(\.[0-9]{1,6})?$")]


class GenerationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    requirementId: UUID
    versionId: UUID
    categories: list[Category] = Field(min_length=1, max_length=4)
    # Step size per confirmed rule clause, for example "1" for whole BDT. Missing holds the rule.
    steps: dict[UUID, Step] = Field(default_factory=dict, max_length=200)

    @field_validator("categories")
    @classmethod
    def unique(cls, value):
        if len(set(value)) != len(value):
            raise ValueError("duplicate categories")
        return value

    @field_validator("steps")
    @classmethod
    def positive(cls, value):
        if any(float(item) <= 0 for item in value.values()):
            raise ValueError("step must be positive")
        return value


class DataItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    value: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class ClaimInput(BaseModel):
    """The machine-checkable part of an expectation: the input value and the outcome it claims."""
    model_config = ConfigDict(extra="forbid")
    value: Annotated[str, Field(pattern=r"^-?[0-9]{1,12}(\.[0-9]{1,6})?$")]
    unit: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    expects: Literal["consequence", "otherwise", "not_consequence"]


class StepInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Text
    testData: list[DataItem] = Field(default_factory=list, max_length=50)
    expected: Text
    sourceClauseIds: list[UUID] = Field(min_length=1, max_length=20)
    claim: ClaimInput | None = None


class CaseInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    priority: Priority | None = None
    preconditions: Annotated[str | None, Field(max_length=4000)] = None
    steps: list[StepInput] = Field(min_length=1, max_length=100)


class ArchiveInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CasePage(Page):
    requirementId: UUID | None = None
    category: Category | None = None
    archived: bool = False
    approvedOnly: bool = False


def _content_hash(title, category, priority, preconditions, steps, *, legacy=False):
    content = [[s["action"], s["data"], s["expected"], sorted(s["sources"])] for s in steps]
    # Only the authored claim matters, not derived fields such as "holds".
    claims = [[s["input"], s["predicate"]["expects"]] if (s.get("predicate") or {}).get("expects")
              else None for s in steps]
    if legacy or not any(claims):
        return digest("case-v1", title, category, priority, preconditions, content)
    return digest("case-v2", title, category, priority, preconditions, content, claims)


def _head(db, case_id):
    return db.scalar(select(CaseVersion).where(CaseVersion.case_id == case_id)
                     .order_by(CaseVersion.revision.desc()).limit(1))


def _load_case(db, project_id, case_id, *, lock=False):
    statement = select(TestCase).where(TestCase.project_id == project_id, TestCase.id == case_id)
    case = db.scalar(statement.with_for_update() if lock else statement)
    if case is None:
        raise Problem(404, "case_not_found")
    return case


def _steps(db, version):
    """Ordered steps with their single assertion and cited clause spans."""
    source = db.get(RequirementVersion, version.source_version_id)
    clauses = {item.id: item for item in db.scalars(select(RequirementClause).where(
        RequirementClause.requirement_version_id == version.source_version_id))}
    items = []
    for step in db.scalars(select(TestStep).where(TestStep.case_version_id == version.id).order_by(TestStep.ordinal)):
        assertion = db.scalar(select(Assertion).where(Assertion.step_id == step.id))
        citations = db.scalars(select(AssertionSource).where(AssertionSource.assertion_id == assertion.id)
                               .order_by(AssertionSource.span_start)).all()
        items.append({
            "ordinal": step.ordinal, "action": step.action, "testData": step.test_data,
            "assertion": {
                "expected": assertion.expected, "input": assertion.input, "predicate": assertion.predicate,
                "sources": [{"clauseId": str(item.clause_id), "kind": item.support_kind, "start": item.span_start,
                             "end": item.span_end, "text": _clause_text(db, source, clauses[item.clause_id])}
                            for item in citations],
            },
        })
    return items


def _version(db, version, *, full=True):
    source = db.get(RequirementVersion, version.source_version_id)
    body = {
        "id": str(version.id), "revision": version.revision,
        "previousId": str(version.previous_id) if version.previous_id else None,
        "origin": version.origin, "category": version.category, "title": version.title,
        "priority": version.priority, "contentHash": version.content_hash,
        "sourceRevision": source.revision, "sourceVersionId": str(source.id),
        "createdAt": version.created_at.isoformat(),
    }
    if full:
        body |= {"preconditions": version.preconditions, "steps": _steps(db, version)}
    return body


def _case(db, case):
    from app import reviews, validations  # Both modules also read cases.
    head = _head(db, case.id)
    requirement = db.get(Requirement, case.requirement_id)
    origin = db.get(Generation, head.generation_id)
    reviews_for_case = reviews.history(db, case)
    history = db.scalars(select(CaseVersion).where(CaseVersion.case_id == case.id)
                         .order_by(CaseVersion.revision.desc()))
    return {
        "id": str(case.id), "code": case.code, "projectId": str(case.project_id),
        "requirementId": str(requirement.id), "requirementCode": requirement.code,
        # The revision in the current baseline. A different head source means the case is stale (M06).
        "approvedSourceRevision": approved.revision if (approved := _approved(db, requirement.id)) else None,
        "archivedAt": case.archived_at.isoformat() if case.archived_at else None,
        "reviewState": next((item["state"] for item in reviews_for_case if item["current"]), "draft"),
        "reviews": reviews_for_case,
        "generation": {"id": str(origin.id), "route": origin.route, "method": origin.method,
                       "createdAt": origin.created_at.isoformat()},
        "head": _version(db, head), "revisions": [_version(db, item, full=False) for item in history],
        "latestValidation": validations.latest(db, case, head),
    }


def _tag(case):
    return tag("case", case, {"case": str(case.id)})


def _summary(case, version, requirement_code):
    return {"id": str(case.id), "code": case.code, "requirementCode": requirement_code,
            "revision": version.revision, "category": version.category, "origin": version.origin,
            "title": version.title, "priority": version.priority,
            "archived": case.archived_at is not None, "updatedAt": version.created_at.isoformat()}


def _store(db, case, previous, membership, generation_id, source_version_id, origin, category, title, priority,
           preconditions, steps):
    """steps: dicts with action, data, expected, sources (generation.Source), input and predicate."""
    hash_ = _content_hash(title, category, priority, preconditions,
                          [{**s, "sources": [str(item.clause_id) for item in s["sources"]]} for s in steps])
    version = CaseVersion(
        id=uuid4(), project_id=case.project_id, case_id=case.id,
        revision=previous.revision + 1 if previous else 1, previous_id=previous.id if previous else None,
        generation_id=generation_id, source_version_id=source_version_id, editor_id=membership.id,
        origin=origin, category=category, title=title, priority=priority, preconditions=preconditions,
        content_hash=hash_)
    db.add(version)
    db.flush()
    for ordinal, item in enumerate(steps, 1):
        step = TestStep(id=uuid4(), case_version_id=version.id, ordinal=ordinal, action=item["action"],
                        test_data=item["data"])
        db.add(step)
        db.flush()
        assertion = Assertion(id=uuid4(), step_id=step.id, ordinal=1, input=item.get("input"),
                              predicate=item.get("predicate"), expected=item["expected"],
                              assertion_hash=digest("assertion-v1", item.get("input"), item.get("predicate"),
                                                    item["expected"]))
        db.add(assertion)
        db.flush()
        db.add_all(AssertionSource(assertion_id=assertion.id, clause_id=UUID(source.clause_id), support_kind=source.kind,
                                   span_start=source.start, span_end=source.end, fragment_hash=source.hash)
                   for source in item["sources"])
    return version


def _generation(db, record):
    requirement = db.get(Requirement, record.requirement_id)
    version = db.get(RequirementVersion, record.requirement_version_id)
    rows = db.execute(select(TestCase, CaseVersion).join(CaseVersion, CaseVersion.case_id == TestCase.id).where(
        CaseVersion.generation_id == record.id, CaseVersion.revision == 1).order_by(TestCase.code)).all()
    cases = sorted((_summary(case, first, requirement.code) for case, first in rows),
                   key=lambda item: int(item["code"].split("-")[1]))
    coverage = {category: sum(1 for item in cases if item["category"] == category)
                for category in record.categories}
    return {
        "id": str(record.id), "projectId": str(record.project_id), "requirementId": str(requirement.id),
        "requirementCode": requirement.code, "versionId": str(version.id), "revision": version.revision,
        "baselineId": str(record.baseline_id), "route": record.route, "method": record.method,
        "categories": record.categories, "steps": record.steps, "createdAt": record.created_at.isoformat(),
        "cases": cases, "coverage": coverage, "skipped": record.skipped,
    }


def _cited(db, version):
    """Frozen clauses of the approved revision with text and confirmed rule decisions."""
    clauses = []
    for clause in db.scalars(select(RequirementClause).where(
            RequirementClause.requirement_version_id == version.id).order_by(RequirementClause.ordinal)):
        rule = db.scalar(select(RuleDecision).where(RuleDecision.clause_id == clause.id))
        clauses.append({
            "id": str(clause.id), "source": clause.source, "start": clause.span_start, "end": clause.span_end,
            "text": _clause_text(db, version, clause),
            "ruleDecision": None if rule is None else {
                "decision": rule.decision, "condition": rule.condition, "comparator": rule.comparator,
                "threshold": None if rule.threshold is None else format(rule.threshold.normalize(), "f"),
                "unit": rule.unit, "consequence": rule.consequence, "otherwise": rule.otherwise},
        })
    return clauses


@router.post("/generations", status_code=201, operation_id="createGeneration")
def create_generation(projectId: UUID, payload: GenerationInput, request: Request, response: Response,
                      db: Db, actor: Actor):
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    _, membership = _author(db, actor, projectId)
    requirement = _load(db, projectId, payload.requirementId, lock=True)
    approved = _approved(db, requirement.id)
    # Only the revision pinned in the current baseline may be used. Drafts and superseded text are refused.
    if approved is None or approved.id != payload.versionId:
        raise Problem(409, "source_not_approved")
    baseline_id = db.scalar(select(Baseline.id).join(BaselineItem, BaselineItem.baseline_id == Baseline.id).where(
        BaselineItem.requirement_version_id == approved.id, Baseline.superseded_at.is_(None)))
    clauses = _cited(db, approved)
    confirmed = {item["id"] for item in clauses if (item["ruleDecision"] or {}).get("decision") == "confirmed"}
    unknown = [key for key in map(str, payload.steps) if key not in confirmed]
    if unknown:
        raise Problem(422, "step_without_rule", errors=[{"pointer": f"/steps/{key}", "code": "not_confirmed_rule"}
                                                        for key in unknown])
    steps = {str(key): value for key, value in payload.steps.items()}
    result = generation.derive(requirement.code, approved.revision, clauses, payload.categories, steps)
    # Identical content already active for this requirement is reported, not created again.
    existing = {head.content_hash: case.code for case, head in db.execute(
        select(TestCase, CaseVersion).join(CaseVersion, CaseVersion.case_id == TestCase.id).where(
            TestCase.requirement_id == requirement.id, TestCase.archived_at.is_(None),
            CaseVersion.revision == select(func.max(CaseVersion.revision)).where(
                CaseVersion.case_id == TestCase.id).correlate(TestCase).scalar_subquery()))}
    skipped, fresh, planned = list(result.skipped), [], set()
    for draft in result.cases:
        steps_ = [{"action": s.action, "data": s.data, "expected": s.expected, "sources": s.sources,
                   "input": s.input, "predicate": s.predicate} for s in draft.steps]
        content = [{**s, "sources": [item.clause_id for item in s["sources"]]} for s in steps_]
        hash_ = _content_hash(draft.title, draft.category, None, None, content)
        # Do not regenerate identical examples stored before claims were included in case hashes.
        duplicate = existing.get(hash_) or existing.get(
            _content_hash(draft.title, draft.category, None, None, content, legacy=True))
        if duplicate:
            skipped.append({"category": draft.category, "clauseId": draft.clause_id,
                            "reason": "duplicate", "caseCode": duplicate})
            continue
        if hash_ not in planned:  # derive() never repeats a draft, but never store one twice.
            planned.add(hash_)
            fresh.append((draft, steps_))
    # Generations are insert-only for the runtime role, so the record is complete before it is stored.
    record = Generation(id=uuid4(), project_id=projectId, requirement_id=requirement.id,
                        requirement_version_id=approved.id, baseline_id=baseline_id,
                        requested_by=membership.id, route="rules_only", method=generation.METHOD,
                        categories=list(payload.categories), steps=steps, skipped=skipped)
    db.add(record)
    db.flush()
    db.execute(select(func.pg_advisory_xact_lock(
        int.from_bytes(bytes.fromhex(digest("case-code", projectId))[:8], signed=True))))
    count = db.scalar(select(func.count()).select_from(TestCase).where(TestCase.project_id == projectId))
    for draft, steps_ in fresh:
        count += 1
        case = TestCase(id=uuid4(), project_id=projectId, requirement_id=requirement.id, code=f"TC-{count}",
                        created_by=actor.id)
        db.add(case)
        db.flush()
        _store(db, case, None, membership, record.id, approved.id, draft.origin, draft.category, draft.title,
               None, None, steps_)
    db.flush()
    body = _generation(db, record)
    receipt = SimpleNamespace(id=record.id, version=1)
    return write.finish(response, "generation.created", receipt, body, kind="generation", project_id=projectId,
                        created=True, etag=tag("generation", receipt, {"id": body["id"]}),
                        location=f"/api/v1/projects/{projectId}/generations/{record.id}")


@router.get("/generations/{generationId}", operation_id="getGeneration")
def get_generation(projectId: UUID, generationId: UUID, db: Db, actor: Actor):
    _member(db, actor, projectId)
    record = db.scalar(select(Generation).where(Generation.project_id == projectId, Generation.id == generationId))
    if record is None:
        raise Problem(404, "generation_not_found")
    return _generation(db, record)


@router.get("/cases", operation_id="listCases")
def list_cases(projectId: UUID, db: Db, actor: Actor, page: Annotated[CasePage, Query()]):
    _member(db, actor, projectId)
    head = (select(CaseVersion.case_id, func.max(CaseVersion.revision).label("revision"))
            .where(CaseVersion.project_id == projectId).group_by(CaseVersion.case_id).subquery())
    statement = (
        select(TestCase, CaseVersion, Requirement.code)
        .join(head, head.c.case_id == TestCase.id)
        .join(CaseVersion, (CaseVersion.case_id == TestCase.id) & (CaseVersion.revision == head.c.revision))
        .join(Requirement, Requirement.id == TestCase.requirement_id)
        .where(TestCase.project_id == projectId,
               TestCase.archived_at.is_not(None) if page.archived else TestCase.archived_at.is_(None))
    )
    if page.requirementId:
        statement = statement.where(TestCase.requirement_id == page.requirementId)
    if page.category:
        statement = statement.where(CaseVersion.category == page.category)
    if page.approvedOnly:
        from app.reviews import approved_versions
        statement = statement.where(CaseVersion.id.in_(approved_versions(projectId)))
    rows, cursor = page.rows(db, statement, TestCase, TestCase.code + " " + CaseVersion.title,
                             [str(projectId), str(page.requirementId), page.category, page.archived, page.approvedOnly])
    return {"items": [_summary(case, version, code) for case, version, code in rows], "nextCursor": cursor}


@router.get("/cases/{caseId}", operation_id="getCase")
def get_case(projectId: UUID, caseId: UUID, response: Response, db: Db, actor: Actor):
    _member(db, actor, projectId)
    case = _load_case(db, projectId, caseId)
    response.headers["ETag"] = _tag(case)
    return _case(db, case)


def _finish(write, response, db, action, case):
    db.flush()
    body = _case(db, case)
    return write.finish(response, action, case, body, kind="case", project_id=case.project_id, etag=_tag(case))


@router.post("/cases/{caseId}/versions", operation_id="reviseCase")
def revise_case(projectId: UUID, caseId: UUID, payload: CaseInput, request: Request, response: Response,
                db: Db, actor: Actor):
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    _, membership = _author(db, actor, projectId)
    case = _load_case(db, projectId, caseId, lock=True)
    check_version(write.match, _tag(case))
    if case.archived_at:
        raise Problem(409, "case_archived")
    head = _head(db, case.id)
    source = db.get(RequirementVersion, head.source_version_id)
    clauses = {item.id: item for item in db.scalars(select(RequirementClause).where(
        RequirementClause.requirement_version_id == source.id))}
    # Citations keep their earlier support kind. Newly cited clauses are marked as the author's.
    kinds = dict(db.execute(select(AssertionSource.clause_id, AssertionSource.support_kind)
                            .join(Assertion, Assertion.id == AssertionSource.assertion_id)
                            .join(TestStep, TestStep.id == Assertion.step_id)
                            .where(TestStep.case_version_id == head.id)).all())
    bad = [{"pointer": f"/steps/{index}/sourceClauseIds", "code": "not_in_source_revision"}
           for index, step in enumerate(payload.steps) if any(key not in clauses for key in step.sourceClauseIds)]
    if bad:
        raise Problem(422, "invalid_source", errors=bad)
    previous = {step["ordinal"]: step for step in _steps(db, head)}
    steps = []
    for ordinal, step in enumerate(payload.steps, 1):
        before = previous.get(ordinal)
        # Structured rule input survives only while the step's data and expectation are unchanged.
        same = (before and before["testData"] == [item.model_dump() for item in step.testData]
                and before["assertion"]["expected"] == step.expected
                and {s["clauseId"] for s in before["assertion"]["sources"]} == set(map(str, step.sourceClauseIds)))
        sources = []
        for key in dict.fromkeys(step.sourceClauseIds):
            clause = clauses[key]
            text = _clause_text(db, source, clause)
            sources.append(generation.Source(str(key), kinds.get(key, "author"), clause.span_start,
                                             clause.span_end, text))
        if step.claim:
            # An explicit claim replaces any earlier one. M04 checks it against the cited rule.
            claim_input = {"value": step.claim.value, "unit": step.claim.unit}
            claim_predicate = {"expects": step.claim.expects}
        else:
            claim_input = before["assertion"]["input"] if same else None
            claim_predicate = before["assertion"]["predicate"] if same else None
        steps.append({"action": step.action, "data": [item.model_dump() for item in step.testData],
                      "expected": step.expected, "sources": sources,
                      "input": claim_input, "predicate": claim_predicate})
    preconditions = (payload.preconditions or "").strip() or None
    hash_ = _content_hash(payload.title, head.category, payload.priority, preconditions,
                          [{**s, "sources": [str(item.clause_id) for item in s["sources"]]} for s in steps])
    # Recompute the prior revision using the same format, including for immutable v1 records.
    prior = [{"action": s["action"], "data": s["testData"], **s["assertion"],
              "sources": [item["clauseId"] for item in s["assertion"]["sources"]]} for s in previous.values()]
    if hash_ == _content_hash(head.title, head.category, head.priority, head.preconditions, prior):
        raise Problem(422, "no_change", errors=[{"pointer": "/steps", "code": "unchanged"}])
    # The successor keeps the generation and source revision. The original stays intact.
    _store(db, case, head, membership, head.generation_id, head.source_version_id, "edited", head.category,
           payload.title, payload.priority, preconditions, steps)
    case.version += 1
    return _finish(write, response, db, "case.revised", case)


@router.post("/cases/{caseId}/archives", operation_id="archiveCase")
def archive_case(projectId: UUID, caseId: UUID, payload: ArchiveInput, request: Request, response: Response,
                 db: Db, actor: Actor):
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    _author(db, actor, projectId)
    case = _load_case(db, projectId, caseId, lock=True)
    check_version(write.match, _tag(case))
    if case.archived_at:
        raise Problem(409, "case_archived")
    # Archiving keeps every version, step, assertion and citation.
    case.archived_at = datetime.now(UTC)
    case.version += 1
    return _finish(write, response, db, "case.archived", case)


def case_count(db, project_id):
    return db.scalar(select(func.count()).select_from(TestCase).where(
        TestCase.project_id == project_id, TestCase.archived_at.is_(None)))
