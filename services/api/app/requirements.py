"""M02 requirement inventory, revisions, analysis, clarification, submission and review.

Every member may read. Only the author role writes text. D2 (owner decision, 20 December
2026): authors cannot approve, and administrators assign independent reviewers. A reviewer
decides rule mappings and baselines only for requirements they never created, edited,
clarified or submitted, even after a role change. Approval pins the revision in a new
project baseline atomically. Only the revision in the current baseline is approved.
"""

import re
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from hashlib import sha256
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Path, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import func, select

from app import analysis
from app.auth import Db, current_user
from app.core import Problem
from app.models import (
    AcceptanceCriterion, Baseline, BaselineItem, Clarification, Membership, Requirement,
    RequirementAnalysis, RequirementClause, RequirementQuestion, RequirementVersion, ReviewDecision,
    RuleDecision, User,
)
from app.protocol import Page, Write, check_version, digest, tag
from app.workspaces import _member


router = APIRouter(prefix="/projects/{projectId}")
Actor = Annotated[User, Depends(current_user)]

Kind = Literal["story", "feature", "requirement"]
Priority = Literal["low", "medium", "high", "critical"]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Body = Annotated[str, Field(min_length=1, max_length=20000, pattern=r"\S")]
SourceRef = Annotated[str | None, Field(max_length=500)]
Wording = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class RevisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Title
    kind: Kind
    priority: Priority
    body: Body
    sourceRef: SourceRef = None
    criteria: list[Wording] = Field(default_factory=list, max_length=50)


class AnalysisInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ClarificationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["answer", "defer"]
    response: Annotated[str | None, Field(max_length=4000)] = None
    sourceRef: SourceRef = None

    @model_validator(mode="after")
    def validate_response(self):
        if self.action == "answer" and not (self.response and self.response.strip()):
            raise ValueError("an answer needs a nonblank response")
        if self.action == "defer" and self.response is not None and not self.response.strip():
            self.response = None
        return self


class SubmissionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


Short = Annotated[str | None, Field(max_length=500)]
Reason = Annotated[str, Field(min_length=1, max_length=2000, pattern=r"\S")]


class RuleDecisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["confirmed", "informal"]
    condition: Short = None
    comparator: Literal["<", "<=", ">", ">=", "="] | None = None
    threshold: Annotated[str | None, Field(pattern=r"^-?[0-9]{1,12}(\.[0-9]{1,6})?$")] = None
    unit: Annotated[str | None, Field(max_length=40)] = None
    consequence: Short = None
    # Two-way rule: the outcome when the condition does not hold. Optional. Without it a
    # violated condition implies nothing (QR-06).
    otherwise: Short = None
    reason: Annotated[str | None, Field(max_length=2000)] = None


class DecisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    outcome: Literal["approve", "return", "reject"]
    reason: Reason


State = Literal["draft", "submitted", "approved", "returned", "rejected"]
REVIEW_STATE = {"draft": "draft", "submitted": "awaiting_review", "approved": "approved",
                "returned": "returned", "rejected": "rejected"}
OUTCOME = {"approve": "approved", "return": "returned", "reject": "rejected"}
MAPPING_FIELDS = ("condition", "comparator", "threshold", "unit", "consequence")


class RequirementPage(Page):
    kind: Kind | None = None
    priority: Priority | None = None
    state: State | None = None


def _author(db, actor, project_id):
    project, membership, roles = _member(db, actor, project_id, write=True)
    if "author" not in roles:
        raise Problem(403, "author_required")
    return project, membership


def _contributors(db, requirement):
    """Users who created, edited, clarified or submitted any revision. They can never decide it."""
    editors = select(RequirementVersion.editor_id).where(RequirementVersion.requirement_id == requirement.id)
    submitters = select(RequirementVersion.submitted_by).where(
        RequirementVersion.requirement_id == requirement.id, RequirementVersion.submitted_by.is_not(None))
    users = set(db.scalars(select(Membership.user_id).where(Membership.id.in_(editors.union(submitters)))))
    return users | {requirement.created_by}


def _reviewer(db, actor, project_id, requirement):
    _, membership, roles = _member(db, actor, project_id, write=True)
    if "independent_reviewer" not in roles:
        raise Problem(403, "reviewer_required")
    if actor.id in _contributors(db, requirement):
        raise Problem(403, "self_review")
    return membership


def _viewer(db, actor, requirement):
    _, _, roles = _member(db, actor, requirement.project_id)
    reviewer = "independent_reviewer" in roles
    return {"author": "author" in roles, "reviewer": reviewer,
            "independent": reviewer and actor.id not in _contributors(db, requirement)}


def _approved(db, requirement_id):
    """The revision pinned for this requirement in the project's current baseline."""
    return db.scalar(select(RequirementVersion).join(
        BaselineItem, BaselineItem.requirement_version_id == RequirementVersion.id).join(
        Baseline, Baseline.id == BaselineItem.baseline_id).where(
        BaselineItem.requirement_id == requirement_id, Baseline.superseded_at.is_(None)))


def _reviewer_names(db, membership_ids):
    if not membership_ids:
        return {}
    return dict(db.execute(select(Membership.id, User.display_name).join(User, User.id == Membership.user_id)
                           .where(Membership.id.in_(membership_ids))).all())


def _criteria(db, version_id):
    return list(db.scalars(select(AcceptanceCriterion.wording).where(
        AcceptanceCriterion.requirement_version_id == version_id).order_by(AcceptanceCriterion.ordinal)))


def _answers(db, requirement_id, revision):
    """Answers recorded in successors up to and including this revision, latest per question."""
    rows = db.execute(
        select(Clarification, RequirementVersion.revision)
        .join(RequirementVersion, RequirementVersion.id == Clarification.successor_id)
        .where(Clarification.requirement_id == requirement_id, Clarification.action == "answer",
               RequirementVersion.revision <= revision)
        .order_by(Clarification.created_at)
    ).all()
    return {row.fingerprint: row for row, _ in rows}


def _content_hash(fields, criteria, answers):
    clarified = sorted([key, item.response, item.source_ref] for key, item in answers.items())
    return digest("requirement-v1", fields, criteria, clarified)


def _head(db, requirement_id):
    return db.scalar(select(RequirementVersion).where(RequirementVersion.requirement_id == requirement_id)
                     .order_by(RequirementVersion.revision.desc()).limit(1))


def _latest_analysis(db, version_id):
    return db.scalar(select(RequirementAnalysis).where(
        RequirementAnalysis.requirement_version_id == version_id)
        .order_by(RequirementAnalysis.created_at.desc(), RequirementAnalysis.id.desc()).limit(1))


def _current_analysis(db, head):
    """Latest analysis of the head's exact wording.

    Answering a question creates a successor with identical wording, so the analysis that raised
    the question stays current until the text itself changes.
    """
    record = db.scalar(select(RequirementAnalysis).join(
        RequirementVersion, RequirementVersion.id == RequirementAnalysis.requirement_version_id)
        .where(RequirementVersion.requirement_id == head.requirement_id)
        .order_by(RequirementVersion.revision.desc(), RequirementAnalysis.created_at.desc(),
                  RequirementAnalysis.id.desc()).limit(1))
    if record is None:
        return None
    analyzed = db.get(RequirementVersion, record.requirement_version_id)
    return record if _text(db, analyzed) == _text(db, head) else None


def _deferrals(db, requirement_id):
    rows = db.scalars(select(Clarification).where(
        Clarification.requirement_id == requirement_id, Clarification.action == "defer")
        .order_by(Clarification.created_at))
    return {row.fingerprint: row for row in rows}


def _questions(db, record, version):
    if record is None:
        return []
    answers = _answers(db, version.requirement_id, version.revision)
    deferred = _deferrals(db, version.requirement_id)
    items = []
    for question in db.scalars(select(RequirementQuestion).where(
            RequirementQuestion.analysis_id == record.id).order_by(RequirementQuestion.ordinal)):
        answer = answers.get(question.fingerprint)
        hold = deferred.get(question.fingerprint)
        status = "answered" if answer else "deferred" if hold else "open"
        items.append({
            "id": str(question.id), "ordinal": question.ordinal, "clause": question.clause_ordinal,
            "kind": question.kind, "term": question.term, "prompt": question.prompt,
            "required": question.required, "status": status,
            "response": answer.response if answer else None,
            "sourceRef": answer.source_ref if answer else None,
        })
    return items


def _analysis(db, record, version):
    if record is None:
        return None
    return {"id": str(record.id), "versionId": str(record.requirement_version_id),
            "createdAt": record.created_at.isoformat(), **record.content,
            "questions": _questions(db, record, version)}


def _version(db, version, *, full=True):
    body = {
        "id": str(version.id), "revision": version.revision,
        "previousId": str(version.previous_id) if version.previous_id else None,
        "title": version.title, "kind": version.kind, "priority": version.priority,
        "state": version.state, "contentHash": version.content_hash,
        "createdAt": version.created_at.isoformat(),
        "submittedAt": version.submitted_at.isoformat() if version.submitted_at else None,
    }
    if full:
        body |= {"body": version.body, "sourceRef": version.source_ref,
                 "criteria": _criteria(db, version.id)}
        clauses = list(db.scalars(select(RequirementClause).where(
            RequirementClause.requirement_version_id == version.id).order_by(RequirementClause.ordinal)))
        rules = {item.clause_id: item for item in db.scalars(select(RuleDecision).where(
            RuleDecision.requirement_version_id == version.id))}
        decision = db.scalar(select(ReviewDecision).where(ReviewDecision.requirement_version_id == version.id))
        names = _reviewer_names(db, {item.reviewer_id for item in rules.values()}
                                | ({decision.reviewer_id} if decision else set()))
        body["frozenClauses"] = [{
            "id": str(item.id), "lineageId": str(item.lineage_id), "ordinal": item.ordinal,
            "source": item.source, "start": item.span_start, "end": item.span_end,
            "textHash": item.text_hash, "mode": item.mode, "proposal": item.proposal,
            "ruleDecision": _rule(rules.get(item.id), names),
        } for item in clauses]
        replaced = decision and decision.replaced_version_id and db.get(RequirementVersion, decision.replaced_version_id)
        body["decision"] = None if decision is None else {
            "outcome": decision.outcome, "reason": decision.reason, "reviewerName": names[decision.reviewer_id],
            "decidedAt": decision.created_at.isoformat(), "contentHash": decision.content_hash,
            "replacedRevision": replaced.revision if replaced else None,
        }
    return body


def _rule(item, names):
    if item is None:
        return None
    return {"id": str(item.id), "decision": item.decision, "condition": item.condition,
            "comparator": item.comparator,
            "threshold": None if item.threshold is None else format(item.threshold.normalize(), "f"),
            "unit": item.unit, "consequence": item.consequence, "otherwise": item.otherwise,
            "reason": item.reason,
            "reviewerName": names[item.reviewer_id], "decidedAt": item.created_at.isoformat()}


def _requirement(db, requirement, actor):
    head = _head(db, requirement.id)
    history = db.scalars(select(RequirementVersion).where(
        RequirementVersion.requirement_id == requirement.id).order_by(RequirementVersion.revision.desc()))
    approved = _approved(db, requirement.id)
    return {
        "id": str(requirement.id), "code": requirement.code, "projectId": str(requirement.project_id),
        "reviewState": REVIEW_STATE[head.state],
        # Only the revision in the current baseline is approved. A later draft never replaces it.
        "approvedRevision": approved.revision if approved else None,
        "generationEligible": approved is not None,
        "viewer": _viewer(db, actor, requirement),
        "head": _version(db, head),
        "analysis": _analysis(db, _current_analysis(db, head), head),
        "revisions": [_version(db, item, full=False) for item in history],
    }


def _tag(requirement, body):
    # Analyses, deferrals and rule decisions never make a tag stale. Text and state changes do.
    return tag("requirement", requirement, {"head": body["head"]["id"], "state": body["head"]["state"]})


def _current_tag(db, requirement):
    head = _head(db, requirement.id)
    return _tag(requirement, {"head": {"id": str(head.id), "state": head.state}})


def _load(db, project_id, requirement_id, *, lock=False):
    statement = select(Requirement).where(Requirement.project_id == project_id,
                                          Requirement.id == requirement_id)
    if lock:
        statement = statement.with_for_update()
    requirement = db.scalar(statement)
    if requirement is None:
        raise Problem(404, "requirement_not_found")
    return requirement


def _add_version(db, requirement, membership, fields, criteria, previous, answer=None):
    revision = previous.revision + 1 if previous else 1
    answers = _answers(db, requirement.id, revision - 1) if previous else {}
    if answer:
        answers[answer.fingerprint] = answer
    version = RequirementVersion(
        id=uuid4(), project_id=requirement.project_id, requirement_id=requirement.id,
        revision=revision, previous_id=previous.id if previous else None, editor_id=membership.id,
        content_hash=_content_hash(fields, criteria, answers), **fields)
    db.add(version)
    db.flush()
    db.add_all(AcceptanceCriterion(requirement_version_id=version.id, ordinal=number, wording=wording)
               for number, wording in enumerate(criteria, 1))
    return version


def _text(db, version):
    fields = {key: getattr(version, key) for key in ("title", "kind", "priority", "body", "source_ref")}
    return fields, _criteria(db, version.id)


def _fields(payload):
    return {"title": payload.title, "kind": payload.kind, "priority": payload.priority,
            "body": payload.body, "source_ref": payload.sourceRef or None}


def _finish(write, response, db, action, requirement, *, created=False):
    db.flush()
    body = _requirement(db, requirement, write.actor)
    location = f"/api/v1/projects/{requirement.project_id}/requirements/{requirement.id}"
    return write.finish(response, action, requirement, body, kind="requirement",
                        project_id=requirement.project_id, created=created,
                        etag=_tag(requirement, body), location=location)


def _replay(write, response, db, actor, project_id):
    def still_member(_):
        _member(db, actor, project_id)
    return write.replay(response, authorize=still_member)


@router.get("/requirements", operation_id="listRequirements")
def list_requirements(projectId: UUID, db: Db, actor: Actor, page: Annotated[RequirementPage, Query()]):
    _member(db, actor, projectId)
    head = (select(RequirementVersion.requirement_id, func.max(RequirementVersion.revision).label("revision"))
            .where(RequirementVersion.project_id == projectId)
            .group_by(RequirementVersion.requirement_id).subquery())
    statement = (
        select(Requirement, RequirementVersion)
        .join(head, head.c.requirement_id == Requirement.id)
        .join(RequirementVersion, (RequirementVersion.requirement_id == Requirement.id)
              & (RequirementVersion.revision == head.c.revision))
        .where(Requirement.project_id == projectId, Requirement.archived_at.is_(None))
    )
    for column, value in ((RequirementVersion.kind, page.kind), (RequirementVersion.priority, page.priority),
                          (RequirementVersion.state, page.state)):
        if value:
            statement = statement.where(column == value)
    label = Requirement.code + " " + RequirementVersion.title
    rows, cursor = page.rows(db, statement, Requirement, label,
                             [str(projectId), page.kind, page.priority, page.state])
    items = [{
        "id": str(requirement.id), "code": requirement.code, "revision": version.revision,
        "title": version.title, "kind": version.kind, "priority": version.priority,
        "reviewState": REVIEW_STATE[version.state],
        "updatedAt": version.created_at.isoformat(),
    } for requirement, version in rows]
    return {"items": items, "nextCursor": cursor}


@router.post("/requirements", status_code=201, operation_id="createRequirement")
def create_requirement(projectId: UUID, payload: RevisionInput, request: Request, response: Response,
                       db: Db, actor: Actor):
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    _, membership = _author(db, actor, projectId)
    # Serialize code allocation per project without locking the project row.
    db.execute(select(func.pg_advisory_xact_lock(
        int.from_bytes(bytes.fromhex(digest("requirement-code", projectId))[:8], signed=True))))
    count = db.scalar(select(func.count()).select_from(Requirement).where(Requirement.project_id == projectId))
    requirement = Requirement(id=uuid4(), project_id=projectId, code=f"REQ-{count + 1}", created_by=actor.id)
    db.add(requirement)
    db.flush()
    _add_version(db, requirement, membership, _fields(payload), payload.criteria, None)
    return _finish(write, response, db, "requirement.created", requirement, created=True)


@router.get("/requirements/{requirementId}", operation_id="getRequirement")
def get_requirement(projectId: UUID, requirementId: UUID, response: Response, db: Db, actor: Actor):
    _member(db, actor, projectId)
    requirement = _load(db, projectId, requirementId)
    body = _requirement(db, requirement, actor)
    response.headers["ETag"] = _tag(requirement, body)
    return body


@router.get("/requirements/{requirementId}/versions/{revision}", operation_id="getRequirementVersion")
def get_version(projectId: UUID, requirementId: UUID, revision: Annotated[int, Path(ge=1, le=2**31 - 1)],
                db: Db, actor: Actor):
    _member(db, actor, projectId)
    _load(db, projectId, requirementId)
    version = db.scalar(select(RequirementVersion).where(
        RequirementVersion.requirement_id == requirementId, RequirementVersion.revision == revision))
    if version is None:
        raise Problem(404, "revision_not_found")
    return {**_version(db, version), "analysis": _analysis(db, _latest_analysis(db, version.id), version)}


@router.post("/requirements/{requirementId}/versions", operation_id="reviseRequirement")
def revise_requirement(projectId: UUID, requirementId: UUID, payload: RevisionInput, request: Request,
                       response: Response, db: Db, actor: Actor):
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    _, membership = _author(db, actor, projectId)
    requirement = _load(db, projectId, requirementId, lock=True)
    check_version(write.match, _current_tag(db, requirement))
    head = _head(db, requirement.id)
    fields = _fields(payload)
    if (fields, payload.criteria) == _text(db, head):
        raise Problem(422, "no_change", errors=[{"pointer": "/body", "code": "unchanged"}])
    # A pending edit never replaces earlier text. The predecessor stays readable and unchanged.
    _add_version(db, requirement, membership, fields, payload.criteria, head)
    requirement.version += 1
    return _finish(write, response, db, "requirement.revised", requirement)


def _current_version(db, project_id, version_id, *, lock):
    version = db.scalar(select(RequirementVersion).where(
        RequirementVersion.project_id == project_id, RequirementVersion.id == version_id))
    if version is None:
        raise Problem(404, "revision_not_found")
    requirement = _load(db, project_id, version.requirement_id, lock=lock)
    if _head(db, requirement.id).id != version.id:
        raise Problem(409, "revision_not_current")
    return requirement, version


@router.post("/requirement-versions/{versionId}/analyses", status_code=201, operation_id="analyzeRequirement")
def analyze_requirement(projectId: UUID, versionId: UUID, payload: AnalysisInput, request: Request,
                        response: Response, db: Db, actor: Actor):
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    _, membership = _author(db, actor, projectId)
    requirement, version = _current_version(db, projectId, versionId, lock=True)
    result = analysis.analyze(version.body, _criteria(db, version.id))
    # Answered limits become candidate proposals for review. They never become thresholds here.
    answers = _answers(db, requirement.id, version.revision)
    content = result.content()
    content["clarifications"] = [{"response": item.response, "sourceRef": item.source_ref}
                                 for item in answers.values()]
    record = RequirementAnalysis(id=uuid4(), project_id=projectId, requirement_version_id=version.id,
                                 actor_id=membership.id, method=result.method, content=content)
    db.add(record)
    db.flush()
    db.add_all(RequirementQuestion(
        project_id=projectId, analysis_id=record.id, ordinal=number, clause_ordinal=item.clause,
        kind=item.kind, term=item.term, prompt=item.prompt, required=item.required,
        fingerprint=item.fingerprint) for number, item in enumerate(result.questions, 1))
    return _finish(write, response, db, "requirement.analyzed", requirement)


@router.post("/requirement-questions/{questionId}/clarifications", status_code=201,
             operation_id="clarifyRequirement")
def clarify_requirement(projectId: UUID, questionId: UUID, payload: ClarificationInput, request: Request,
                        response: Response, db: Db, actor: Actor):
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    _, membership = _author(db, actor, projectId)
    question = db.scalar(select(RequirementQuestion).where(
        RequirementQuestion.project_id == projectId, RequirementQuestion.id == questionId))
    if question is None:
        raise Problem(404, "question_not_found")
    analyzed = db.get(RequirementVersion, db.get(RequirementAnalysis, question.analysis_id).requirement_version_id)
    requirement = _load(db, projectId, analyzed.requirement_id, lock=True)
    head = _head(db, requirement.id)
    current = _current_analysis(db, head)
    if current is None or current.id != question.analysis_id:
        raise Problem(409, "analysis_not_current")
    if question.fingerprint in _answers(db, requirement.id, head.revision):
        raise Problem(409, "question_answered")
    if payload.action == "defer" and question.fingerprint in _deferrals(db, requirement.id):
        raise Problem(409, "question_deferred")
    response_text = payload.response.strip() if payload.response else None
    successor = None
    if payload.action == "answer":
        check_version(write.match, _current_tag(db, requirement))
        # The successor keeps the original wording. The answer and its source are recorded with it.
        answer = SimpleNamespace(fingerprint=question.fingerprint, response=response_text,
                                 source_ref=payload.sourceRef or None)
        successor = _add_version(db, requirement, membership, _text(db, head)[0], _text(db, head)[1],
                                 head, answer)
        requirement.version += 1
    db.add(Clarification(
        project_id=projectId, requirement_id=requirement.id, question_id=question.id,
        fingerprint=question.fingerprint, action=payload.action, response=response_text,
        source_ref=payload.sourceRef or None, actor_id=membership.id,
        successor_id=successor.id if successor else None))
    return _finish(write, response, db, f"requirement.clarification_{payload.action}", requirement)


@router.post("/requirement-versions/{versionId}/submissions", operation_id="submitRequirement")
def submit_requirement(projectId: UUID, versionId: UUID, payload: SubmissionInput, request: Request,
                       response: Response, db: Db, actor: Actor):
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    _, membership = _author(db, actor, projectId)
    requirement, version = _current_version(db, projectId, versionId, lock=True)
    check_version(write.match, _current_tag(db, requirement))
    # Returned and rejected revisions stay decided. A successor revision carries the changes.
    if version.state != "draft":
        raise Problem(409, "revision_submitted")
    record = _current_analysis(db, version)
    if record is None:
        raise Problem(409, "analysis_required")
    blocking = [item for item in _questions(db, record, version)
                if item["required"] and item["status"] != "answered"]
    if blocking:
        raise Problem(409, "clarification_required",
                      errors=[{"pointer": f"/questions/{item['ordinal']}", "code": item["kind"]}
                              for item in blocking])
    # Freeze clause identities. Identical wording keeps its lineage from the predecessor.
    lineage = {}
    if version.previous_id:
        for item in db.scalars(select(RequirementClause).join(
                RequirementVersion, RequirementVersion.id == RequirementClause.requirement_version_id)
                .where(RequirementVersion.requirement_id == requirement.id)
                .order_by(RequirementVersion.revision)):
            lineage[(item.source, item.text_hash)] = item.lineage_id
    used = set()
    for clause in record.content["clauses"]:
        text_hash = sha256(clause["text"].encode()).hexdigest()
        # Repeated wording inside one revision keeps the inherited lineage only once.
        inherited = lineage.get((clause["source"], text_hash))
        lineage_id = inherited if inherited and inherited not in used else uuid4()
        used.add(lineage_id)
        db.add(RequirementClause(
            requirement_version_id=version.id, ordinal=clause["ordinal"], source=clause["source"],
            lineage_id=lineage_id,
            span_start=clause["start"], span_end=clause["end"], text_hash=text_hash,
            mode=clause["mode"], proposal=clause["proposal"]))
    version.state, version.submitted_at, version.submitted_by = "submitted", datetime.now(UTC), membership.id
    requirement.version += 1
    return _finish(write, response, db, "requirement.submitted", requirement)


def _clause_text(db, version, clause):
    if clause.source == "body":
        return version.body[clause.span_start:clause.span_end]
    criteria = _criteria(db, version.id)
    return criteria[int(clause.source.partition(":")[2]) - 1][clause.span_start:clause.span_end]


def _sourced(sources, threshold, unit):
    """A confirmed limit must appear verbatim with its unit in the clause or its recorded answer."""
    for text_ in sources:
        numbers = {Decimal(item) for item in re.findall(r"(?<![\w.])\d+(?:\.\d+)?", text_)}
        if threshold in numbers and unit.casefold() in text_.casefold():
            return True
    return False


@router.post("/requirement-clauses/{clauseId}/rule-decisions", status_code=201, operation_id="decideRuleMapping")
def decide_rule(projectId: UUID, clauseId: UUID, payload: RuleDecisionInput, request: Request,
                response: Response, db: Db, actor: Actor):
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    clause = db.scalar(select(RequirementClause).join(
        RequirementVersion, RequirementVersion.id == RequirementClause.requirement_version_id).where(
        RequirementVersion.project_id == projectId, RequirementClause.id == clauseId))
    if clause is None:
        raise Problem(404, "clause_not_found")
    version = db.get(RequirementVersion, clause.requirement_version_id)
    requirement = _load(db, projectId, version.requirement_id, lock=True)
    membership = _reviewer(db, actor, projectId, requirement)
    if _head(db, requirement.id).id != version.id:
        raise Problem(409, "revision_not_current")
    if version.state != "submitted":
        raise Problem(409, "revision_not_submitted")
    if db.scalar(select(RuleDecision.id).where(RuleDecision.clause_id == clause.id)):
        raise Problem(409, "rule_decided")
    values = {key: getattr(payload, key) for key in MAPPING_FIELDS}
    if payload.decision == "informal":
        values["otherwise"] = payload.otherwise
        if any(value is not None for value in values.values()):
            raise Problem(422, "informal_has_mapping", errors=[
                {"pointer": f"/{key}", "code": "not_allowed"} for key, value in values.items() if value is not None])
        threshold = None
    else:
        missing = [key for key, value in values.items() if value is None or not value.strip()]
        if missing:
            raise Problem(422, "incomplete_mapping",
                          errors=[{"pointer": f"/{key}", "code": "required"} for key in missing])
        threshold = Decimal(payload.threshold)
        record = _current_analysis(db, version)
        answers = [item["response"] for item in _questions(db, record, version)
                   if item["clause"] == clause.ordinal and item["status"] == "answered"]
        if not _sourced([_clause_text(db, version, clause), *answers], threshold, payload.unit.strip()):
            raise Problem(422, "threshold_not_in_source",
                          errors=[{"pointer": "/threshold", "code": "not_in_source"}])
    strip = lambda value: value.strip() if value else None
    db.add(RuleDecision(
        project_id=projectId, requirement_version_id=version.id, clause_id=clause.id,
        reviewer_id=membership.id, decision=payload.decision, condition=strip(payload.condition),
        comparator=payload.comparator, threshold=threshold, unit=strip(payload.unit),
        consequence=strip(payload.consequence), otherwise=strip(payload.otherwise) or None, reason=strip(payload.reason)))
    return _finish(write, response, db, "requirement.rule_decided", requirement, created=True)


@router.post("/requirement-versions/{versionId}/decisions", operation_id="decideRequirement")
def decide_requirement(projectId: UUID, versionId: UUID, payload: DecisionInput, request: Request,
                       response: Response, db: Db, actor: Actor):
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    requirement, version = _current_version(db, projectId, versionId, lock=True)
    membership = _reviewer(db, actor, projectId, requirement)
    check_version(write.match, _current_tag(db, requirement))
    if version.state != "submitted":
        raise Problem(409, "revision_not_submitted")
    outcome = OUTCOME[payload.outcome]
    replaced = None
    if outcome == "approved":
        decided = set(db.scalars(select(RuleDecision.clause_id).where(
            RuleDecision.requirement_version_id == version.id)))
        undecided = db.scalars(select(RequirementClause.ordinal).where(
            RequirementClause.requirement_version_id == version.id,
            RequirementClause.mode == "formal_candidate", RequirementClause.id.not_in(decided))
            .order_by(RequirementClause.ordinal)).all()
        if undecided:
            raise Problem(409, "rule_decisions_required",
                          errors=[{"pointer": f"/clauses/{ordinal}", "code": "undecided"} for ordinal in undecided])
        replaced = _approved(db, requirement.id)
    decision = ReviewDecision(
        id=uuid4(), project_id=projectId, requirement_id=requirement.id, requirement_version_id=version.id,
        reviewer_id=membership.id, outcome=outcome, reason=payload.reason.strip(),
        content_hash=version.content_hash, replaced_version_id=replaced.id if replaced else None)
    db.add(decision)
    db.flush()
    if outcome == "approved":
        _activate(db, projectId, membership, requirement, version, decision)
    version.state = outcome
    requirement.version += 1
    return _finish(write, response, db, f"requirement.{outcome}", requirement)


def _activate(db, project_id, membership, requirement, version, decision):
    """Supersede the current baseline with one that pins this revision, in the same transaction."""
    db.execute(select(func.pg_advisory_xact_lock(
        int.from_bytes(bytes.fromhex(digest("baseline", project_id))[:8], signed=True))))
    current = db.scalar(select(Baseline).where(Baseline.project_id == project_id,
                                               Baseline.superseded_at.is_(None)).with_for_update())
    items = {}
    if current:
        for item in db.scalars(select(BaselineItem).where(BaselineItem.baseline_id == current.id)):
            items[item.requirement_id] = (item.requirement_version_id, item.approval_id)
        current.superseded_at = datetime.now(UTC)
        db.flush()
    items[requirement.id] = (version.id, decision.id)
    hashes = dict(db.execute(select(RequirementVersion.id, RequirementVersion.content_hash).where(
        RequirementVersion.id.in_([value[0] for value in items.values()]))).all())
    baseline = Baseline(
        id=uuid4(), project_id=project_id, sequence_no=current.sequence_no + 1 if current else 1,
        predecessor_id=current.id if current else None, approved_by=membership.id,
        set_hash=digest("baseline-v1", sorted([str(key), str(value[0]), hashes[value[0]]]
                                              for key, value in items.items())))
    db.add(baseline)
    db.flush()
    db.add_all(BaselineItem(baseline_id=baseline.id, requirement_id=key, requirement_version_id=value[0],
                            approval_id=value[1]) for key, value in items.items())
    if current:
        # FR-M06.03. Compare affected assertions in the same transaction, so no case is ever seen
        # against the new baseline without its comparison. M06 reads requirements, so the import is local.
        from app import impact
        db.flush()
        impact.record(db, project_id, current, baseline, requirement, version)


def requirement_count(db, project_id):
    return db.scalar(select(func.count()).select_from(Requirement).where(
        Requirement.project_id == project_id, Requirement.archived_at.is_(None)))
