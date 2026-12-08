"""JWT access/refresh token creation, verification, and revocation."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.auth import RevokedToken


def _create_token(
    subject: str,
    organization_id: str,
    role: str,
    token_type: str,
    expires_delta: timedelta,
) -> tuple[str, str, datetime]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + expires_delta
    jti = str(uuid.uuid4())
    payload = {
        "sub": subject,
        "org_id": organization_id,
        "role": role,
        "type": token_type,
        "jti": jti,
        "iat": now,
        "exp": expire,
    }
    encoded = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return encoded, jti, expire


def create_access_token(user_id: str, organization_id: str, role: str) -> tuple[str, str, datetime]:
    """Generate a signed short-lived JWT access token."""
    settings = get_settings()
    return _create_token(
        subject=user_id,
        organization_id=organization_id,
        role=role,
        token_type="access",
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
    )


def create_refresh_token(user_id: str, organization_id: str, role: str) -> tuple[str, str, datetime]:
    """Generate a signed refresh token."""
    settings = get_settings()
    return _create_token(
        subject=user_id,
        organization_id=organization_id,
        role=role,
        token_type="refresh",
        expires_delta=timedelta(days=settings.refresh_token_expire_days),
    )


def decode_token(token: str) -> dict[str, Any]:
    """Decode and validate signature and expiration of a JWT."""
    settings = get_settings()
    return jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
        options={"require": ["sub", "org_id", "role", "type", "jti", "exp"]},
    )


def is_token_revoked(db: Session, jti: str) -> bool:
    """Check whether a token JTI has been invalidated."""
    return db.query(RevokedToken.id).filter(RevokedToken.jti == jti).first() is not None


def revoke_token(
    db: Session,
    jti: str,
    user_id: str,
    token_type: str,
    expires_at: datetime,
) -> None:
    """Persist token JTI in revocation table for logout/rotation."""
    existing = db.query(RevokedToken).filter(RevokedToken.jti == jti).first()
    if existing:
        return
    db.add(
        RevokedToken(
            jti=jti,
            user_id=user_id,
            token_type=token_type,
            expires_at=expires_at,
        )
    )
    db.commit()
