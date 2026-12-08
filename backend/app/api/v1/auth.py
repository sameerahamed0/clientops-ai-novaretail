"""Authentication routes: register, login, refresh, logout, and current user profile."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from jwt import InvalidTokenError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.models.auth import Organization, User, UserRole
from app.monitoring.telemetry import record_audit_log
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    OrganizationOut,
    RefreshRequest,
    TokenResponse,
    UserOut,
    UserRegisterRequest,
)
from app.security.jwt_handler import (
    create_access_token,
    create_refresh_token,
    decode_token,
    is_token_revoked,
    revoke_token,
)
from app.security.passwords import hash_password, verify_password
from app.security.rbac import bearer_scheme, get_current_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _issue_tokens(user: User, org: Organization) -> TokenResponse:
    settings = get_settings()
    access_token, _, _ = create_access_token(user.id, org.id, user.role)
    refresh_token, _, _ = create_refresh_token(user.id, org.id, user.role)
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserOut.model_validate(user),
        organization=OrganizationOut.model_validate(org),
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: UserRegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Register a new organization and its initial Organization Admin user."""
    if db.query(User.id).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=409, detail="Email address is already registered")
    if db.query(Organization.id).filter(Organization.slug == payload.organization_slug).first():
        raise HTTPException(status_code=409, detail="Organization slug already exists")

    org = Organization(name=payload.organization_name.strip(), slug=payload.organization_slug)
    db.add(org)
    db.flush()

    user = User(
        organization_id=org.id,
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=UserRole.ORG_ADMIN.value,
    )
    db.add(user)
    db.commit()
    db.refresh(org)
    db.refresh(user)

    record_audit_log(
        db,
        organization_id=org.id,
        user_id=user.id,
        action="auth.registered",
        resource_type="organization",
        resource_id=org.id,
        details={"email": user.email, "org_slug": org.slug},
        ip_address=request.client.host if request.client else None,
    )
    return _issue_tokens(user, org)


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate user credentials and issue JWT access + refresh tokens."""
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is disabled")

    org = db.query(Organization).filter(Organization.id == user.organization_id).first()
    if not org or not org.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Organization is inactive")

    record_audit_log(
        db,
        organization_id=org.id,
        user_id=user.id,
        action="auth.login",
        resource_type="user",
        resource_id=user.id,
        ip_address=request.client.host if request.client else None,
    )
    return _issue_tokens(user, org)


@router.post("/refresh", response_model=TokenResponse)
def refresh_tokens(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Rotate refresh token and issue fresh access + refresh tokens."""
    try:
        decoded = decode_token(payload.refresh_token)
    except InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")

    if decoded.get("type") != "refresh" or is_token_revoked(db, decoded.get("jti", "")):
        raise HTTPException(status_code=401, detail="Refresh token is invalid or revoked")

    user = db.query(User).filter(User.id == decoded["sub"]).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")
    org = db.query(Organization).filter(Organization.id == user.organization_id).first()
    if not org:
        raise HTTPException(status_code=401, detail="Organization not found")

    exp_ts = decoded.get("exp", 0)
    revoke_token(
        db,
        jti=decoded["jti"],
        user_id=user.id,
        token_type="refresh",
        expires_at=datetime.fromtimestamp(exp_ts, tz=timezone.utc),
    )
    return _issue_tokens(user, org)


@router.post("/logout")
def logout(
    payload: LogoutRequest | None = None,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Invalidate current access token (and optional refresh token)."""
    if credentials and credentials.credentials:
        try:
            dec = decode_token(credentials.credentials)
            revoke_token(
                db,
                jti=dec["jti"],
                user_id=current_user.id,
                token_type="access",
                expires_at=datetime.fromtimestamp(dec["exp"], tz=timezone.utc),
            )
        except InvalidTokenError:
            pass

    if payload and payload.refresh_token:
        try:
            r_dec = decode_token(payload.refresh_token)
            revoke_token(
                db,
                jti=r_dec["jti"],
                user_id=current_user.id,
                token_type="refresh",
                expires_at=datetime.fromtimestamp(r_dec["exp"], tz=timezone.utc),
            )
        except InvalidTokenError:
            pass

    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        action="auth.logout",
        resource_type="user",
        resource_id=current_user.id,
    )
    return {"status": "logged_out"}


@router.get("/me")
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Return authenticated user profile and active organization."""
    org = db.query(Organization).filter(Organization.id == current_user.organization_id).first()
    return {
        "user": UserOut.model_validate(current_user),
        "organization": OrganizationOut.model_validate(org),
    }
