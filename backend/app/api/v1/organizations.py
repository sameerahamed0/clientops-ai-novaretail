"""Organization and User management routes with RBAC and tenant enforcement."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.auth import Organization, User, UserRole
from app.monitoring.telemetry import record_audit_log
from app.schemas.auth import (
    OrganizationCreate,
    OrganizationOut,
    UserCreateByAdmin,
    UserOut,
    UserRoleUpdate,
)
from app.security.passwords import hash_password
from app.security.rbac import (
    require_permission,
    require_roles,
    resolve_organization_id,
)

router = APIRouter(prefix="/organizations", tags=["Organizations & Users"])


@router.get("", response_model=list[OrganizationOut])
def list_organizations(
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN)),
    db: Session = Depends(get_db),
) -> list[OrganizationOut]:
    """List all tenant organizations (Super Admin only)."""
    orgs = db.query(Organization).order_by(Organization.created_at.desc()).all()
    return [OrganizationOut.model_validate(o) for o in orgs]


@router.post("", response_model=OrganizationOut, status_code=status.HTTP_201_CREATED)
def create_organization(
    payload: OrganizationCreate,
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN)),
    db: Session = Depends(get_db),
) -> OrganizationOut:
    """Create a new tenant organization (Super Admin only)."""
    if db.query(Organization.id).filter(Organization.slug == payload.slug).first():
        raise HTTPException(status_code=409, detail="Organization slug already exists")
    org = Organization(**payload.model_dump())
    db.add(org)
    db.commit()
    db.refresh(org)
    return OrganizationOut.model_validate(org)


@router.get("/current", response_model=OrganizationOut)
def get_current_organization(
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("org:read")),
    db: Session = Depends(get_db),
) -> OrganizationOut:
    """Return active organization metadata."""
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    return OrganizationOut.model_validate(org)


@router.get("/users", response_model=list[UserOut])
def list_org_users(
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
) -> list[UserOut]:
    """List users within the current organization."""
    users = (
        db.query(User)
        .filter(User.organization_id == org_id)
        .order_by(User.created_at.desc())
        .all()
    )
    return [UserOut.model_validate(u) for u in users]


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_org_user(
    payload: UserCreateByAdmin,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
) -> UserOut:
    """Create a user inside the organization (Organization Admin / Super Admin)."""
    if payload.role == UserRole.SUPER_ADMIN and current_user.role != UserRole.SUPER_ADMIN.value:
        raise HTTPException(status_code=403, detail="Only Super Admin may create Super Admin users")
    if db.query(User.id).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=409, detail="Email already exists")

    user = User(
        organization_id=org_id,
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=payload.role.value,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    record_audit_log(
        db,
        organization_id=org_id,
        user_id=current_user.id,
        action="user.created",
        resource_type="user",
        resource_id=user.id,
        details={"email": user.email, "role": user.role},
    )
    return UserOut.model_validate(user)


@router.patch("/users/{user_id}", response_model=UserOut)
def update_org_user(
    user_id: str,
    payload: UserRoleUpdate,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
) -> UserOut:
    """Update a user's role or active status within the organization."""
    user = db.query(User).filter(User.id == user_id, User.organization_id == org_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found in organization")
    if payload.role == UserRole.SUPER_ADMIN and current_user.role != UserRole.SUPER_ADMIN.value:
        raise HTTPException(status_code=403, detail="Cannot assign Super Admin role")

    user.role = payload.role.value
    if payload.is_active is not None:
        user.is_active = payload.is_active
    db.commit()
    db.refresh(user)
    record_audit_log(
        db,
        organization_id=org_id,
        user_id=current_user.id,
        action="user.updated",
        resource_type="user",
        resource_id=user.id,
        details={"role": user.role, "is_active": user.is_active},
    )
    return UserOut.model_validate(user)
