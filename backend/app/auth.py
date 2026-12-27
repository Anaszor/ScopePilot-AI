"""Firebase Auth RS256 ID-token verification and FastAPI RBAC dependencies."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Literal

import httpx
import jwt
from cryptography.x509 import load_pem_x509_certificate
from fastapi import Depends, Header, HTTPException, status

logger = logging.getLogger(__name__)

RoleType = Literal["admin", "consultant", "client"]

BOOTSTRAP_ADMIN_EMAIL = "staranas16@gmail.com"
FIREBASE_PROJECT_ID = "cosmic-daylight-8mvz5"
GOOGLE_CERTS_URL = (
    "https://www.googleapis.com/robot/v1/metadata/x509/"
    "securetoken@system.gserviceaccount.com"
)

_cached_certs: dict[str, str] = {}
_certs_expires_at: float = 0.0

# In-memory role overrides synced from Admin Panel (admin email always stays admin)
_user_roles_store: dict[str, dict[str, str]] = {}


@dataclass(frozen=True)
class AuthPrincipal:
    """Verified caller identity and RBAC role."""

    uid: str
    email: str
    email_verified: bool
    display_name: str
    role: RoleType


async def _get_google_public_certs() -> dict[str, str]:
    """Fetch and cache Google's Firebase ID-token signing certificates."""
    global _cached_certs, _certs_expires_at
    now = time.time()
    if _cached_certs and now < _certs_expires_at:
        return _cached_certs

    async with httpx.AsyncClient(timeout=8.0) as client:
        res = await client.get(GOOGLE_CERTS_URL)
        res.raise_for_status()
        certs = res.json()
        if isinstance(certs, dict) and certs:
            _cached_certs = {str(k): str(v) for k, v in certs.items()}
            _certs_expires_at = now + 3600.0
    return _cached_certs


def resolve_user_role(uid: str, email: str, email_verified: bool) -> RoleType:
    """Resolve RBAC role with single verified admin bootstrap and stored role overrides."""
    if email_verified and email.lower() == BOOTSTRAP_ADMIN_EMAIL.lower():
        return "admin"
    record = _user_roles_store.get(uid)
    if record and record.get("role") in ("admin", "consultant", "client"):
        return record["role"]  # type: ignore[return-value]
    return "client"


def register_or_get_user_record(principal: AuthPrincipal) -> dict[str, str]:
    """Record active signed-in user for Admin RBAC directory."""
    existing = _user_roles_store.get(principal.uid)
    if existing:
        existing["display_name"] = principal.display_name or existing.get("display_name", "")
        existing["email"] = principal.email
        if principal.role == "admin":
            existing["role"] = "admin"
        return existing

    entry = {
        "uid": principal.uid,
        "email": principal.email,
        "display_name": principal.display_name or principal.email.split("@")[0],
        "role": principal.role,
    }
    _user_roles_store[principal.uid] = entry
    return entry


def list_registered_users() -> list[dict[str, str]]:
    """Return directory of registered users for Admin RBAC management."""
    return sorted(_user_roles_store.values(), key=lambda u: (u["role"] != "admin", u["email"]))


def set_user_role(uid: str, new_role: RoleType) -> dict[str, str]:
    """Update a user's RBAC role (cannot downgrade bootstrap admin)."""
    entry = _user_roles_store.get(uid)
    if entry is None:
        raise KeyError(f"User '{uid}' not found.")
    if entry["email"].lower() == BOOTSTRAP_ADMIN_EMAIL.lower() and new_role != "admin":
        raise ValueError("Cannot downgrade the primary bootstrapped admin account.")
    entry["role"] = new_role
    return entry


async def verify_firebase_id_token(token: str) -> AuthPrincipal:
    """Verify Firebase RS256 ID token against Google's public x509 signing certs."""
    try:
        header = jwt.get_unverified_header(token)
        kid = header.get("kid")
        certs = await _get_google_public_certs()
        cert_pem = certs.get(str(kid))
        if not cert_pem:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Unknown token signing key.",
            )
        public_key = load_pem_x509_certificate(cert_pem.encode("utf-8")).public_key()
        payload = jwt.decode(
            token,
            key=public_key,  # type: ignore[arg-type]
            algorithms=["RS256"],
            audience=FIREBASE_PROJECT_ID,
            issuer=f"https://securetoken.google.com/{FIREBASE_PROJECT_ID}",
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Firebase ID token verification failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Firebase authentication token.",
        ) from exc

    uid = str(payload.get("user_id") or payload.get("sub") or "")
    email = str(payload.get("email") or "")
    email_verified = bool(payload.get("email_verified", False))
    display_name = str(payload.get("name") or email.split("@")[0] or "User")
    if not uid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing subject UID.",
        )

    role = resolve_user_role(uid, email, email_verified)
    principal = AuthPrincipal(
        uid=uid,
        email=email,
        email_verified=email_verified,
        display_name=display_name,
        role=role,
    )
    register_or_get_user_record(principal)
    return principal


async def get_optional_principal(
    authorization: str | None = Header(default=None),
) -> AuthPrincipal | None:
    """Parse optional Bearer Firebase ID token; returns None for unauthenticated requests."""
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    raw_token = authorization.split(" ", 1)[1].strip()
    if not raw_token:
        return None
    return await verify_firebase_id_token(raw_token)


async def require_user(
    principal: AuthPrincipal | None = Depends(get_optional_principal),
) -> AuthPrincipal:
    """Require an authenticated Firebase user."""
    if principal is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Sign in with Google to access this resource.",
        )
    return principal


async def require_admin(
    principal: AuthPrincipal = Depends(require_user),
) -> AuthPrincipal:
    """Require Admin RBAC role."""
    if principal.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin role required for this operation.",
        )
    return principal
