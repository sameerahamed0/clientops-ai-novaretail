"""Role-based access control (RBAC) and strict multi-tenant isolation dependencies."""

from typing import Callable

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.auth import Organization, User, UserRole
from app.security.jwt_handler import decode_token, is_token_revoked

bearer_scheme = HTTPBearer(auto_error=False)

ROLE_PERMISSIONS: dict[str, set[str]] = {
    UserRole.SUPER_ADMIN.value: {"*"},
    UserRole.ORG_ADMIN.value: {
        "org:read",
        "org:manage",
        "users:manage",
        "documents:read",
        "documents:write",
        "documents:delete",
        "documents:inspect_chunks",
        "rag:query",
        "tickets:read",
        "tickets:write",
        "tickets:approve",
        "agents:run",
        "agents:approve",
        "analytics:read",
        "integrations:read",
        "integrations:manage",
        "monitoring:read",
        "audit:read",
    },
    UserRole.MANAGER.value: {
        "org:read",
        "documents:read",
        "documents:write",
        "documents:inspect_chunks",
        "rag:query",
        "tickets:read",
        "tickets:write",
        "tickets:approve",
        "agents:run",
        "agents:approve",
        "analytics:read",
        "integrations:read",
        "monitoring:read",
        "audit:read",
    },
    UserRole.SUPPORT_AGENT.value: {
        "org:read",
        "documents:read",
        "rag:query",
        "tickets:read",
        "tickets:write",
        "tickets:approve",
        "agents:run",
        "analytics:read",
        "integrations:read",
    },
    UserRole.VIEWER.value: {
        "org:read",
        "documents:read",
        "rag:query",
        "tickets:read",
        "analytics:read",
    },
    UserRole.CUSTOMER.value: {
        "storefront:read",
        "storefront:checkout",
        "storefront:tickets",
        "storefront:ai_chat",
    },
}


def has_permission(role: str, permission: str) -> bool:
    """Return True if role holds the requested permission."""
    perms = ROLE_PERMISSIONS.get(role, set())
    return "*" in perms or permission in perms


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate Bearer JWT and return active User."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication credentials",
        )
    try:
        payload = decode_token(credentials.credentials)
    except InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
        )

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
        )

    jti = payload.get("jti", "")
    if is_token_revoked(db, jti):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked",
        )

    user = db.query(User).filter(User.id == payload.get("sub")).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive",
        )
    return user


def require_permission(permission: str) -> Callable[[User], User]:
    """FastAPI dependency enforcing an explicit RBAC permission."""

    def _dependency(current_user: User = Depends(get_current_user)) -> User:
        if not has_permission(current_user.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions: '{permission}' required",
            )
        return current_user

    return _dependency


def require_roles(*allowed_roles: UserRole) -> Callable[[User], User]:
    """FastAPI dependency enforcing membership in one of allowed_roles."""
    allowed_values = {r.value for r in allowed_roles}

    def _dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_values:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Role is not authorized for this action",
            )
        return current_user

    return _dependency


def resolve_organization_id(
    current_user: User = Depends(get_current_user),
    x_organization_id: str | None = Header(default=None, alias="X-Organization-ID"),
    db: Session = Depends(get_db),
) -> str:
    """Resolve and strictly enforce tenant isolation on every request."""
    if x_organization_id is None or x_organization_id == current_user.organization_id:
        return current_user.organization_id

    if current_user.role == UserRole.SUPER_ADMIN.value:
        org = db.query(Organization).filter(Organization.id == x_organization_id).first()
        if not org:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Requested organization not found",
            )
        return org.id

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Cross-tenant organization access is forbidden",
    )
