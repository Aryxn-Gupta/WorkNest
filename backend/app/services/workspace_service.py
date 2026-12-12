"""Workspace and membership business logic with strict backend authorization."""

import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models import User, Workspace, WorkspaceMember, WorkspaceRole
from app.schemas import WorkspaceCreate, WorkspaceMemberAdd, WorkspaceUpdate


def _generate_slug(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "workspace"
    return f"{base[:100]}-{uuid.uuid4().hex[:6]}"


def get_membership(db: Session, workspace_id: int, user_id: int) -> WorkspaceMember | None:
    stmt = select(WorkspaceMember).where(
        WorkspaceMember.workspace_id == workspace_id,
        WorkspaceMember.user_id == user_id,
    )
    return db.scalars(stmt).first()


def require_workspace_member(
    db: Session,
    workspace_id: int,
    user: User,
    allowed_roles: tuple[WorkspaceRole, ...] | None = None,
) -> WorkspaceMember:
    """Verify the user belongs to the workspace and optionally holds one of allowed_roles."""
    membership = get_membership(db, workspace_id, user.id)
    if membership is None:
        raise PermissionError("You do not have access to this workspace.")
    if allowed_roles is not None and membership.role not in allowed_roles:
        allowed = ", ".join(r.value for r in allowed_roles)
        raise PermissionError(
            f"Workspace permission denied. Required role: {allowed}. Current role: {membership.role.value}."
        )
    return membership


def create_workspace(db: Session, owner: User, payload: WorkspaceCreate) -> Workspace:
    """Create a workspace and add the creator as OWNER in a single transaction."""
    workspace = Workspace(
        name=payload.name,
        slug=_generate_slug(payload.name),
        description=payload.description,
        owner_id=owner.id,
    )
    db.add(workspace)
    db.flush()

    membership = WorkspaceMember(
        workspace_id=workspace.id,
        user_id=owner.id,
        role=WorkspaceRole.OWNER,
    )
    db.add(membership)
    db.commit()
    db.refresh(workspace)
    return workspace


def list_user_workspaces(db: Session, user_id: int) -> list[tuple[Workspace, WorkspaceRole]]:
    stmt = (
        select(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == user_id)
        .order_by(Workspace.id.asc())
    )
    return list(db.execute(stmt).all())


def get_workspace(db: Session, workspace_id: int) -> Workspace | None:
    return db.get(Workspace, workspace_id)


def update_workspace(db: Session, workspace: Workspace, payload: WorkspaceUpdate) -> Workspace:
    if payload.name is not None:
        workspace.name = payload.name
    if payload.description is not None:
        workspace.description = payload.description
    db.commit()
    db.refresh(workspace)
    return workspace


def delete_workspace(db: Session, workspace: Workspace) -> None:
    db.delete(workspace)
    db.commit()


def list_workspace_members(db: Session, workspace_id: int) -> list[WorkspaceMember]:
    stmt = (
        select(WorkspaceMember)
        .options(joinedload(WorkspaceMember.user))
        .where(WorkspaceMember.workspace_id == workspace_id)
        .order_by(WorkspaceMember.id.asc())
    )
    return list(db.scalars(stmt).all())


def add_workspace_member(
    db: Session,
    workspace_id: int,
    payload: WorkspaceMemberAdd,
) -> WorkspaceMember:
    user = db.scalars(select(User).where(User.email == payload.email)).first()
    if user is None:
        raise LookupError(f"User with email '{payload.email}' not found.")

    existing = get_membership(db, workspace_id, user.id)
    if existing is not None:
        raise ValueError("User is already a member of this workspace.")

    member = WorkspaceMember(
        workspace_id=workspace_id,
        user_id=user.id,
        role=payload.role,
    )
    db.add(member)
    db.commit()
    db.refresh(member)
    return db.scalars(
        select(WorkspaceMember)
        .options(joinedload(WorkspaceMember.user))
        .where(WorkspaceMember.id == member.id)
    ).one()


def update_workspace_member_role(
    db: Session,
    workspace_id: int,
    target_user_id: int,
    new_role: WorkspaceRole,
) -> WorkspaceMember:
    member = db.scalars(
        select(WorkspaceMember)
        .options(joinedload(WorkspaceMember.user))
        .where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == target_user_id,
        )
    ).first()
    if member is None:
        raise LookupError("Workspace member not found.")
    if member.role == WorkspaceRole.OWNER and new_role != WorkspaceRole.OWNER:
        owners_count = len(
            db.scalars(
                select(WorkspaceMember).where(
                    WorkspaceMember.workspace_id == workspace_id,
                    WorkspaceMember.role == WorkspaceRole.OWNER,
                )
            ).all()
        )
        if owners_count <= 1:
            raise ValueError("Cannot demote the last workspace OWNER.")

    member.role = new_role
    db.commit()
    db.refresh(member)
    return member


def remove_workspace_member(db: Session, workspace_id: int, target_user_id: int) -> None:
    member = get_membership(db, workspace_id, target_user_id)
    if member is None:
        raise LookupError("Workspace member not found.")
    if member.role == WorkspaceRole.OWNER:
        raise ValueError("Cannot remove the workspace OWNER.")
    db.delete(member)
    db.commit()
