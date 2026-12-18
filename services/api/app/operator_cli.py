"""Operator provisioning for local M01 accounts. Run only through scripts/m01.py."""

import argparse
from getpass import getpass
import sys
from uuid import UUID, uuid4

from email_validator import EmailNotValidError
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core import POLICY
from app.database import database_url
from app.models import (
    AccountGrant, Appearance, AuditEvent, AuthIdentity, Membership, MembershipRole, Project, User,
)
from app.security import hash_password, normalize_email


def record(db, action, subject_id, project_id=None):
    db.add(AuditEvent(
        service_ref="operator_cli", action=action, subject_kind=action.split(".")[0],
        subject_id=subject_id, project_id=project_id, outcome="accepted", reason_code="ok",
        correlation_id=uuid4(), policy_ref=POLICY,
    ))


def ask_email():
    try:
        return normalize_email(input("Email: ").strip())
    except EmailNotValidError:
        sys.exit("Enter a valid email address.")


def provision(db, creator):
    name = input("Display name: ").strip()
    if not name:
        sys.exit("Enter a display name.")
    email = ask_email()
    if db.scalar(select(AuthIdentity.id).where(AuthIdentity.email_normalized == email)):
        sys.exit("An account with this email already exists.")
    password = getpass("Password (12 or more characters): ")
    if len(password) < 12 or len(password) > 1024:
        sys.exit("Use a password of 12 to 1024 characters.")
    if getpass("Repeat password: ") != password:
        sys.exit("The passwords do not match.")
    user = User(display_name=name)
    db.add(user)
    db.flush()
    db.add_all([Appearance(user_id=user.id),
                AuthIdentity(user_id=user.id, email_normalized=email, password_hash=hash_password(password))])
    if creator:
        db.add(AccountGrant(user_id=user.id, capability="create_project", policy_version=POLICY))
    record(db, "account.provisioned", user.id)
    print(f"Provisioned {name}{' with project creation' if creator else ''}.")


def assign(db, project_id):
    project = db.get(Project, project_id)
    if project is None or project.status != "active":
        sys.exit("No active project has this ID.")
    user_id = db.scalar(select(AuthIdentity.user_id).where(AuthIdentity.email_normalized == ask_email()))
    if user_id is None:
        sys.exit("No provisioned account has this email.")
    membership = db.scalar(select(Membership).where(
        Membership.project_id == project.id, Membership.user_id == user_id).with_for_update())
    if membership is None:
        membership = Membership(project_id=project.id, user_id=user_id)
        db.add(membership)
    elif membership.status == "active":
        sys.exit("This account is already a member.")
    else:
        # Restore base access only. Earlier specialized roles stay ended.
        membership.status = "active"
        membership.version += 1
    db.flush()
    db.add(MembershipRole(project_id=project.id, membership_id=membership.id, role="member",
                          policy_version=POLICY))
    record(db, "membership.assigned", membership.id, project.id)
    print("Assigned base membership.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("provision").add_argument("--creator", action="store_true")
    commands.add_parser("assign").add_argument("project_id", type=UUID)
    args = parser.parse_args()
    engine = create_engine(database_url(migration=True), hide_parameters=True)
    try:
        with Session(engine) as db, db.begin():
            if args.command == "provision":
                provision(db, args.creator)
            else:
                assign(db, args.project_id)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
