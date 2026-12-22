"""Workspace, membership and account appearance operations for M01."""

from typing import Annotated, Literal, get_args
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints, model_validator
from sqlalchemy import func, select, update

from app.auth import Db, current_user
from app.core import POLICY, Problem, governance, settings
from app.models import Appearance, Membership, MembershipRole, Project, User
from app.protocol import Page, Write, check_version, tag


router = APIRouter()
Actor = Annotated[User, Depends(current_user)]

Role = Literal["member", "administrator", "author", "analyst", "independent_reviewer",
               "tester", "operator", "integrator", "release_reviewer"]
ROLES = get_args(Role)
# Local policy m01-local-v1: the creator administers. Administrators assign authorship or
# independent review to other members. D2 (owner, 20 December 2026): authors cannot approve,
# so one member never holds both roles. Review independence is also checked per requirement.
# D2 (owner, 22 December 2026): administrators assign testers, and authors and reviewers cannot
# test, so the tester role never combines with either. M07 also checks independence per case.
CREATOR_ROLES = ["member", "administrator"]
ASSIGNABLE = {frozenset({"member"}), frozenset({"member", "author"}),
              frozenset({"member", "independent_reviewer"}), frozenset({"member", "tester"}),
              frozenset({"member", "operator"}), frozenset({"member", "integrator"})}

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Description = Annotated[str | None, Field(max_length=4000)]


class SettingsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name
    description: Description


class ProjectInput(SettingsInput):
    description: Description = None
    governancePolicyId: UUID


class GrantChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    roles: list[Role]
    state: Literal["active", "revoked"]

    @model_validator(mode="after")
    def consistent(self):
        if len(set(self.roles)) != len(self.roles):
            raise ValueError("duplicate roles")
        if self.roles if self.state == "revoked" else "member" not in self.roles:
            raise ValueError("revoked access has no roles and active access includes member")
        return self


class AppearanceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["system", "light", "dark"]
    accent: Literal["indigo", "blue", "teal", "forest", "plum", "rose", "amber", "slate"]
    background: Literal["default", "soft_tint", "minimal"]
    deviceColor: StrictBool


def _roles(db, membership_ids) -> dict[UUID, list[str]]:
    found = {item: [] for item in membership_ids}
    for membership_id, role in db.execute(select(MembershipRole.membership_id, MembershipRole.role).where(
        MembershipRole.membership_id.in_(found), MembershipRole.ended_at.is_(None),
    )):
        found[membership_id].append(role)
    return {key: sorted(value, key=ROLES.index) for key, value in found.items()}


def _member(db, actor, project_id, *, admin=False, write=False):
    """Resolve the project through the actor's active membership. Hide every other project."""
    statement = (
        select(Project, Membership).join(Membership, Membership.project_id == Project.id)
        .where(Project.id == project_id, Project.status == "active",
               Membership.user_id == actor.id, Membership.status == "active")
    )
    if write:
        # Role changes lock the target membership for update, so they wait for this decision.
        statement = statement.with_for_update(of=Membership, read=True)
    row = db.execute(statement).one_or_none()
    roles = _roles(db, [row[1].id])[row[1].id] if row else []
    if "member" not in roles:
        raise Problem(404, "project_not_found")
    if admin and "administrator" not in roles:
        raise Problem(403, "administrator_required")
    return row[0], row[1], roles


def _project(project, roles):
    return {"id": str(project.id), "name": project.name, "description": project.description,
            "governancePolicyId": str(project.governance_policy_id), "roles": roles}


def _settings(project):
    return {"name": project.name, "description": project.description}


def _membership(membership, display_name, roles):
    return {"id": str(membership.id), "projectId": str(membership.project_id),
            "userId": str(membership.user_id), "displayName": display_name,
            "roles": roles if membership.status == "active" else [], "state": membership.status}


def _appearance(row):
    return {"mode": row.mode, "accent": row.accent, "background": row.background,
            "deviceColor": row.device_color}


def _target(db, project_id, membership_id, *, lock=False):
    statement = (select(Membership, User.display_name).join(User, User.id == Membership.user_id)
                 .where(Membership.id == membership_id, Membership.project_id == project_id))
    if lock:
        statement = statement.with_for_update(of=Membership)
    row = db.execute(statement).one_or_none()
    if row is None:
        raise Problem(404, "membership_not_found")
    membership, display_name = row
    return membership, display_name, _roles(db, [membership.id])[membership.id]


def _own_appearance(db, actor, *, lock=False):
    statement = select(Appearance).where(Appearance.user_id == actor.id)
    row = db.scalar(statement.with_for_update() if lock else statement)
    if row is None:
        # Provisioning creates the preference row. The runtime role cannot insert one.
        raise Problem(404, "appearance_not_found")
    return row


@router.get("/projects", operation_id="listProjects")
def list_projects(db: Db, actor: Actor, page: Annotated[Page, Query()]):
    statement = (
        select(Project, Membership.id).join(Membership, Membership.project_id == Project.id)
        .where(Membership.user_id == actor.id, Membership.status == "active", Project.status == "active")
    )
    rows, cursor = page.rows(db, statement, Project, Project.name, ("projects", actor.id))
    roles = _roles(db, [membership_id for _, membership_id in rows])
    return {"items": [_project(project, roles[membership_id]) for project, membership_id in rows],
            "nextCursor": cursor}


@router.post("/projects", status_code=201, operation_id="createProject")
def create_project(payload: ProjectInput, request: Request, response: Response, db: Db, actor: Actor):
    write = Write(db, request, actor, payload)
    policies = governance(db, actor)
    if not policies:
        raise Problem(403, "creation_not_permitted")

    def still_visible(body):
        # Withhold the recorded view once the creator's access to it has changed.
        if _member(db, actor, UUID(body["id"]))[2] != body["roles"]:
            raise Problem(409, "reconcile_required")

    replayed = write.replay(response, authorize=still_visible)
    if replayed is not None:
        return replayed
    if payload.governancePolicyId not in policies:
        raise Problem(422, "invalid_input",
                      errors=[{"pointer": "/governancePolicyId", "code": "unsupported_policy"}])
    project = Project(creator_id=actor.id, name=payload.name, description=payload.description,
                      governance_policy_id=payload.governancePolicyId, policy_version=POLICY)
    db.add(project)
    db.flush()
    membership = Membership(project_id=project.id, user_id=actor.id)
    db.add(membership)
    db.flush()
    db.add_all(MembershipRole(project_id=project.id, membership_id=membership.id, role=role,
                              policy_version=POLICY) for role in CREATOR_ROLES)
    db.flush()
    return write.finish(response, "project.created", project, _project(project, CREATOR_ROLES),
                        kind="project", project_id=project.id, created=True)


@router.get("/projects/{projectId}", operation_id="getProject")
def get_project(projectId: UUID, response: Response, db: Db, actor: Actor):
    project, _, roles = _member(db, actor, projectId)
    body = _project(project, roles)
    response.headers["ETag"] = tag("project", project, body)
    return body


@router.get("/projects/{projectId}/dashboard", operation_id="getDashboard")
def get_dashboard(projectId: UUID, db: Db, actor: Actor):
    from app.cases import case_count  # M02 and M03 import this module.
    from app.requirements import requirement_count
    project, _, _ = _member(db, actor, projectId)
    # Draft cases are counted, never as executed or approved. QRS and overrides stay unavailable (D5).
    return {"projectId": str(project.id), "evaluationState": "unevaluated",
            "requirementCount": requirement_count(db, project.id), "caseCount": case_count(db, project.id),
            "qrs": None, "overrideAllowed": False}


@router.get("/projects/{projectId}/settings", operation_id="getSettings")
def get_settings(projectId: UUID, response: Response, db: Db, actor: Actor):
    project, _, _ = _member(db, actor, projectId)
    body = _settings(project)
    response.headers["ETag"] = tag("settings", project, body)
    return body


@router.put("/projects/{projectId}/settings", operation_id="replaceSettings")
def replace_settings(projectId: UUID, payload: SettingsInput, request: Request, response: Response,
                     db: Db, actor: Actor):
    write = Write(db, request, actor, payload)
    project, _, _ = _member(db, actor, projectId, admin=True, write=True)
    replayed = write.replay(response)
    if replayed is not None:
        return replayed
    project = db.get(Project, project.id, with_for_update=True, populate_existing=True)
    check_version(write.match, tag("settings", project, _settings(project)))
    if (payload.name, payload.description) != (project.name, project.description):
        project.name, project.description = payload.name, payload.description
        project.version += 1
        db.flush()
    return write.finish(response, "project.settings_replaced", project, _settings(project),
                        kind="settings", project_id=project.id)


@router.get("/projects/{projectId}/memberships", operation_id="listMemberships")
def list_memberships(projectId: UUID, db: Db, actor: Actor, page: Annotated[Page, Query()]):
    _member(db, actor, projectId, admin=True)
    statement = (select(Membership, User.display_name).join(User, User.id == Membership.user_id)
                 .where(Membership.project_id == projectId))
    rows, cursor = page.rows(db, statement, Membership, User.display_name,
                             ("memberships", projectId, actor.id))
    roles = _roles(db, [membership.id for membership, _ in rows])
    return {"items": [_membership(membership, name, roles[membership.id]) for membership, name in rows],
            "nextCursor": cursor}


@router.get("/projects/{projectId}/memberships/{membershipId}", operation_id="getMembership")
def get_membership(projectId: UUID, membershipId: UUID, response: Response, db: Db, actor: Actor):
    _member(db, actor, projectId, admin=True)
    membership, name, roles = _target(db, projectId, membershipId)
    body = _membership(membership, name, roles)
    response.headers["ETag"] = tag("membership", membership, body)
    return body


@router.put("/projects/{projectId}/memberships/{membershipId}", operation_id="replaceMembership")
def replace_membership(projectId: UUID, membershipId: UUID, payload: GrantChange, request: Request,
                       response: Response, db: Db, actor: Actor):
    write = Write(db, request, actor, payload)
    _, own, _ = _member(db, actor, projectId, admin=True, write=True)
    replayed = write.replay(response)
    if replayed is not None:
        return replayed
    target, name, current = _target(db, projectId, membershipId, lock=True)
    if target.id == own.id:
        raise Problem(403, "self_escalation")
    if not settings().manage_roles:
        raise Problem(403, "roles_not_configured")
    # Assign one local role at a time. Administrators stay untouched.
    if target.status != "active" or frozenset(current) not in ASSIGNABLE:
        raise Problem(403, "membership_not_editable")
    wanted = set(payload.roles)
    if payload.state == "active" and frozenset(wanted) not in ASSIGNABLE:
        raise Problem(403, "role_not_permitted")
    check_version(write.match, tag("membership", target, _membership(target, name, current)))
    ended, added = set(current) - wanted, wanted - set(current)
    if ended or added or payload.state != target.status:
        db.execute(update(MembershipRole).where(
            MembershipRole.membership_id == target.id, MembershipRole.role.in_(ended),
            MembershipRole.ended_at.is_(None),
        ).values(ended_at=func.now()))
        db.add_all(MembershipRole(project_id=projectId, membership_id=target.id, role=role,
                                  policy_version=POLICY) for role in sorted(added))
        target.status = payload.state
        target.version += 1
        db.flush()
    body = _membership(target, name, sorted(wanted, key=ROLES.index))
    return write.finish(response, "membership.replaced", target, body,
                        kind="membership", project_id=projectId)


@router.get("/me/appearance", operation_id="getAppearance")
def get_appearance(response: Response, db: Db, actor: Actor):
    row = _own_appearance(db, actor)
    body = _appearance(row)
    response.headers["ETag"] = tag("appearance", row, body)
    return body


@router.put("/me/appearance", operation_id="replaceAppearance")
def replace_appearance(payload: AppearanceInput, request: Request, response: Response,
                       db: Db, actor: Actor):
    write = Write(db, request, actor, payload)
    replayed = write.replay(response)
    if replayed is not None:
        return replayed
    row = _own_appearance(db, actor, lock=True)
    check_version(write.match, tag("appearance", row, _appearance(row)))
    wanted = payload.model_dump()
    if wanted != _appearance(row):
        row.mode, row.accent, row.background = payload.mode, payload.accent, payload.background
        row.device_color = payload.deviceColor
        row.version += 1
        db.flush()
    return write.finish(response, "appearance.replaced", row, _appearance(row), kind="appearance")
