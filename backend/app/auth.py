"""Firebase Auth RS256 ID-token verification, Caller Ownership Context, and RBAC dependencies."""

from __future__ import annotations

import hashlib
import logging
import time
from dataclasses import dataclass
from typing import Literal

import httpx
import jwt
from cryptography.x509 import load_pem_x509_certificate
from fastapi import Depends, Header, HTTPException, status

from app.config import get_settings
from app.security import record_audit_event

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
    """Verified Firebase caller identity and RBAC role."""

    uid: str
    email: str
    email_verified: bool
    display_name: str
    role: RoleType


@dataclass(frozen=True)
class CallerContext:
    """Unified caller ownership scope for both signed-in Firebase users and isolated guest browsers."""

    owner_id: str
    authenticated: bool
    role: RoleType
    is_admin: bool
    principal: AuthPrincipal | None = None

    @property
    def actor_label(self) -> str:
        if self.principal:
            return f"{self.principal.email or self.principal.uid} ({self.role})"
        return self.owner_id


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


def set_user_role(uid: str, new_role: RoleType, actor: str = "admin") -> dict[str, str]:
    """Update a user's RBAC role (cannot downgrade bootstrap admin)."""
    entry = _user_roles_store.get(uid)
    if entry is None:
        raise KeyError(f"User '{uid}' not found.")
    if entry["email"].lower() == BOOTSTRAP_ADMIN_EMAIL.lower() and new_role != "admin":
        raise ValueError("Cannot downgrade the primary bootstrapped admin account.")
    prev = entry["role"]
    entry["role"] = new_role
    record_audit_event(
        action="role_updated",
        actor=actor,
        outcome="allowed",
        resource=f"user:{uid}",
        detail=f"{prev} -> {new_role}",
    )
    return entry


async def verify_firebase_id_token(token: str) -> AuthPrincipal:
    """Verify Firebase RS256 ID token against Google's public x509 signing certs."""
    try:
        header = jwt.get_unverified_header(token)
        kid = header.get("kid")
        certs = await _get_google_public_certs()
        cert_pem = certs.get(str(kid))
        if not cert_pem:
            record_audit_event("auth_failed", "bearer", "failed", detail="Unknown signing kid")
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
            leeway=30,
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Firebase ID token verification failed: %s", exc)
        record_audit_event("auth_failed", "bearer", "failed", detail=exc.__class__.__name__)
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
    """Parse optional Bearer Firebase ID token; rejects invalid Bearer tokens with 401."""
    if not authorization:
        return None
    if not authorization.lower().startswith("bearer "):
        record_audit_event("auth_failed", "header", "failed", detail="Malformed Authorization header")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header must use Bearer token format.",
        )
    raw_token = authorization.split(" ", 1)[1].strip()
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Empty Bearer authentication token.",
        )
    return await verify_firebase_id_token(raw_token)


async def get_caller_context(
    principal: AuthPrincipal | None = Depends(get_optional_principal),
    x_client_session_key: str | None = Header(default=None),
) -> CallerContext:
    """Resolve strict per-user or per-guest-browser ownership scope."""
    if principal is not None:
        return CallerContext(
            owner_id=f"user:{principal.uid}",
            authenticated=True,
            role=principal.role,
            is_admin=(principal.role == "admin"),
            principal=principal,
        )

    settings = get_settings()
    if settings.require_auth_for_api:
        record_audit_event("auth_required", "anonymous", "denied", detail="REQUIRE_AUTH_FOR_API=true")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Sign in with Google to access ScopePilot API.",
        )

    raw_key = (x_client_session_key or "").strip()
    if len(raw_key) >= 8:
        digest = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:24]
        return CallerContext(
            owner_id=f"guest:{digest}",
            authenticated=False,
            role="client",
            is_admin=False,
            principal=None,
        )

    return CallerContext(
        owner_id="guest:anonymous",
        authenticated=False,
        role="client",
        is_admin=False,
        principal=None,
    )


def assert_owner_or_admin(
    resource_owner_id: str,
    caller: CallerContext,
    resource_type: str,
    resource_id: str,
) -> None:
    """Enforce strict resource ownership (Owner or Admin only); prevents IDOR attacks."""
    if caller.is_admin:
        return
    if resource_owner_id != caller.owner_id:
        record_audit_event(
            action="ownership_denied",
            actor=caller.actor_label,
            outcome="denied",
            resource=f"{resource_type}:{resource_id}",
            detail=f"Owner mismatch (resource owned by {resource_owner_id})",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"You do not have permission to access this {resource_type}.",
        )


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
        record_audit_event(
            action="admin_denied",
            actor=principal.email or principal.uid,
            outcome="denied",
            detail=f"Role '{principal.role}' attempted admin operation",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin role required for this operation.",
        )
    return principal
