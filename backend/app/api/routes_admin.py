"""RBAC profile, workspace defaults, and Admin rate-card management API routes."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    AuthPrincipal,
    RoleType,
    get_optional_principal,
    list_registered_users,
    require_admin,
    set_user_role,
)
from app.db.models import RoleRateCard
from app.db.session import get_db
from app.security import list_audit_events, record_audit_event

router = APIRouter(prefix="/api", tags=["RBAC & Workspace Admin"])

# Default organization settings (updatable live by Admin)
_workspace_defaults: dict[str, object] = {
    "default_region": "MENA",
    "default_currency": "USD",
    "default_contingency_percent": 15.0,
    "default_strategy": "Hybrid",
}

CURRENCY_RATES_FROM_USD: dict[str, dict[str, object]] = {
    "USD": {"symbol": "$", "rate": 1.0, "label": "USD ($)"},
    "JOD": {"symbol": "JOD ", "rate": 0.709, "label": "JOD (Jordanian Dinar)"},
    "SAR": {"symbol": "SAR ", "rate": 3.75, "label": "SAR (Saudi Riyal)"},
    "AED": {"symbol": "AED ", "rate": 3.6725, "label": "AED (UAE Dirham)"},
    "EUR": {"symbol": "€", "rate": 0.92, "label": "EUR (€)"},
}


class WorkspaceDefaultsDTO(BaseModel):
    default_region: Literal["MENA", "North America", "Western Europe", "APAC", "LATAM"] = "MENA"
    default_currency: Literal["USD", "JOD", "SAR", "AED", "EUR"] = "USD"
    default_contingency_percent: float = Field(default=15.0, ge=0.0, le=40.0)
    default_strategy: Literal["Build", "Buy", "Hybrid"] = "Hybrid"


class RateCardUpdateItem(BaseModel):
    region: str = Field(min_length=2, max_length=64)
    role: str = Field(min_length=2, max_length=100)
    hourly_rate_usd: float = Field(gt=10.0, le=1000.0)


class UserRoleUpdateRequest(BaseModel):
    role: RoleType


@router.get("/me")
async def get_current_identity(
    principal: AuthPrincipal | None = Depends(get_optional_principal),
) -> dict[str, object]:
    """Return current authenticated RBAC principal or guest status."""
    if principal is None:
        return {
            "authenticated": False,
            "uid": None,
            "email": None,
            "display_name": "Guest",
            "role": "client",
            "permissions": ["chat", "view_proposal", "export"],
        }

    perms_by_role = {
        "admin": [
            "chat",
            "view_proposal",
            "create_proposal",
            "export",
            "manage_rate_cards",
            "manage_defaults",
            "manage_users",
        ],
        "consultant": ["chat", "view_proposal", "create_proposal", "export", "share_proposal"],
        "client": ["chat", "view_proposal", "export"],
    }
    return {
        "authenticated": True,
        "uid": principal.uid,
        "email": principal.email,
        "display_name": principal.display_name,
        "role": principal.role,
        "permissions": perms_by_role[principal.role],
    }


@router.get("/settings/defaults")
async def get_workspace_defaults() -> dict[str, object]:
    """Return active organization defaults and currency conversion table."""
    return {
        **_workspace_defaults,
        "currencies": CURRENCY_RATES_FROM_USD,
    }


@router.put("/settings/defaults")
async def update_workspace_defaults(
    payload: WorkspaceDefaultsDTO,
    admin: AuthPrincipal = Depends(require_admin),
) -> dict[str, object]:
    """Update workspace defaults (Admin role required)."""
    _workspace_defaults.update(payload.model_dump())
    record_audit_event(
        action="defaults_updated",
        actor=admin.email or admin.uid,
        outcome="allowed",
        resource="workspace_defaults",
        detail=f"region={payload.default_region}, currency={payload.default_currency}",
    )
    return {
        **_workspace_defaults,
        "currencies": CURRENCY_RATES_FROM_USD,
    }


@router.get("/admin/rate-cards")
async def list_rate_cards(
    region: str | None = None,
    _admin: AuthPrincipal = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, object]]:
    """List SQL hourly rate cards for Admin editing."""
    stmt = select(RoleRateCard).order_by(RoleRateCard.region, RoleRateCard.role)
    if region:
        stmt = stmt.where(RoleRateCard.region == region)
    res = await db.execute(stmt)
    return [
        {
            "id": r.id,
            "region": r.region,
            "role": r.role,
            "hourly_rate_usd": r.hourly_rate_usd,
            "seniority": r.seniority,
        }
        for r in res.scalars().all()
    ]


@router.put("/admin/rate-cards")
async def update_rate_card(
    payload: RateCardUpdateItem,
    admin: AuthPrincipal = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    """Update or insert a regional hourly rate card (Admin role required)."""
    res = await db.execute(
        select(RoleRateCard).where(
            RoleRateCard.region == payload.region,
            RoleRateCard.role == payload.role,
        )
    )
    row = res.scalar_one_or_none()
    if row is None:
        row = RoleRateCard(
            region=payload.region,
            role=payload.role,
            hourly_rate_usd=payload.hourly_rate_usd,
        )
        db.add(row)
    else:
        row.hourly_rate_usd = payload.hourly_rate_usd
    await db.commit()
    record_audit_event(
        action="rate_card_updated",
        actor=admin.email or admin.uid,
        outcome="allowed",
        resource=f"{payload.region}:{payload.role}",
        detail=f"${payload.hourly_rate_usd}/hr",
    )
    return {
        "region": row.region,
        "role": row.role,
        "hourly_rate_usd": row.hourly_rate_usd,
    }


@router.get("/admin/users")
async def get_admin_users(
    _admin: AuthPrincipal = Depends(require_admin),
) -> list[dict[str, str]]:
    """List signed-in workspace users and their RBAC roles (Admin only)."""
    return list_registered_users()


@router.put("/admin/users/{uid}/role")
async def update_admin_user_role(
    uid: str,
    payload: UserRoleUpdateRequest,
    admin: AuthPrincipal = Depends(require_admin),
) -> dict[str, str]:
    """Assign an RBAC role to a workspace user (Admin only)."""
    try:
        return set_user_role(uid, payload.role, actor=admin.email or admin.uid)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/admin/audit-log")
async def get_security_audit_log(
    limit: int = 80,
    _admin: AuthPrincipal = Depends(require_admin),
) -> list[dict[str, object]]:
    """Return structured security audit events (Admin role required)."""
    return list_audit_events(limit=limit)
