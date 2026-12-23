"""Deterministic SQL-backed labor budgeting and cloud OpEx estimation tools."""

from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

# Canonical fallback regional rate cards (mirrors PostgreSQL role_rate_cards seed)
DEFAULT_RATE_CARDS: dict[str, dict[str, float]] = {
    "North America": {
        "Solution Architect": 175.0,
        "Tech Lead": 155.0,
        "Backend Engineer": 135.0,
        "Frontend Engineer": 125.0,
        "AI/ML Engineer": 160.0,
        "DevOps Engineer": 140.0,
        "QA Engineer": 95.0,
        "UI/UX Designer": 115.0,
        "Business Analyst / PM": 120.0,
    },
    "Western Europe": {
        "Solution Architect": 150.0,
        "Tech Lead": 135.0,
        "Backend Engineer": 115.0,
        "Frontend Engineer": 108.0,
        "AI/ML Engineer": 140.0,
        "DevOps Engineer": 120.0,
        "QA Engineer": 85.0,
        "UI/UX Designer": 100.0,
        "Business Analyst / PM": 105.0,
    },
    "MENA": {
        "Solution Architect": 115.0,
        "Tech Lead": 98.0,
        "Backend Engineer": 82.0,
        "Frontend Engineer": 75.0,
        "AI/ML Engineer": 105.0,
        "DevOps Engineer": 88.0,
        "QA Engineer": 58.0,
        "UI/UX Designer": 70.0,
        "Business Analyst / PM": 78.0,
    },
    "APAC": {
        "Solution Architect": 105.0,
        "Tech Lead": 88.0,
        "Backend Engineer": 72.0,
        "Frontend Engineer": 68.0,
        "AI/ML Engineer": 95.0,
        "DevOps Engineer": 78.0,
        "QA Engineer": 50.0,
        "UI/UX Designer": 62.0,
        "Business Analyst / PM": 68.0,
    },
    "LATAM": {
        "Solution Architect": 110.0,
        "Tech Lead": 92.0,
        "Backend Engineer": 78.0,
        "Frontend Engineer": 72.0,
        "AI/ML Engineer": 98.0,
        "DevOps Engineer": 84.0,
        "QA Engineer": 55.0,
        "UI/UX Designer": 66.0,
        "Business Analyst / PM": 74.0,
    },
}

DEFAULT_CLOUD_TIERS: dict[str, dict[str, Any]] = {
    "mvp": {
        "tier_name": "Lean MVP Cloud Stack",
        "provider": "OCI Container Instances / Managed Postgres",
        "max_monthly_users": 1_000,
        "compute_monthly_usd": 190.0,
        "database_monthly_usd": 160.0,
        "storage_network_monthly_usd": 65.0,
        "observability_security_monthly_usd": 85.0,
        "sizing_notes": (
            "Single-region containerized API + Angular CDN, managed PostgreSQL with daily "
            "automated snapshots, basic WAF & centralized log retention."
        ),
    },
    "balanced": {
        "tier_name": "Production Balanced Cloud Stack",
        "provider": "OCI OKE / Autonomous DB + Qdrant",
        "max_monthly_users": 25_000,
        "compute_monthly_usd": 620.0,
        "database_monthly_usd": 480.0,
        "storage_network_monthly_usd": 180.0,
        "observability_security_monthly_usd": 240.0,
        "sizing_notes": (
            "Auto-scaling Kubernetes cluster across 2 availability domains, HA PostgreSQL with "
            "point-in-time recovery, managed vector DB, OCI Vault secrets, APM & alerting."
        ),
    },
    "enterprise": {
        "tier_name": "Enterprise High-Availability Cloud Stack",
        "provider": "OCI Multi-Region OKE + Active-Standby DB",
        "max_monthly_users": 250_000,
        "compute_monthly_usd": 1_850.0,
        "database_monthly_usd": 1_450.0,
        "storage_network_monthly_usd": 520.0,
        "observability_security_monthly_usd": 680.0,
        "sizing_notes": (
            "Multi-region active-passive disaster recovery (RPO < 5m, RTO < 15m), dedicated "
            "inference pool, SIEM + zero-trust WAF, private VCN peering & SOC2/ISO audit trail."
        ),
    },
}

REGION_ALIASES: dict[str, str] = {
    "us": "North America",
    "usa": "North America",
    "canada": "North America",
    "north america": "North America",
    "eu": "Western Europe",
    "europe": "Western Europe",
    "uk": "Western Europe",
    "western europe": "Western Europe",
    "mena": "MENA",
    "middle east": "MENA",
    "jordan": "MENA",
    "uae": "MENA",
    "ksa": "MENA",
    "saudi": "MENA",
    "gcc": "MENA",
    "apac": "APAC",
    "asia": "APAC",
    "india": "APAC",
    "singapore": "APAC",
    "latam": "LATAM",
    "brazil": "LATAM",
    "mexico": "LATAM",
}


def normalize_region(region: str | None) -> str:
    """Normalize free-text region names to a canonical rate card key."""
    if not region:
        return "MENA"
    cleaned = region.strip().lower()
    for alias, canonical in REGION_ALIASES.items():
        if alias in cleaned:
            return canonical
    for canonical in DEFAULT_RATE_CARDS:
        if canonical.lower() == cleaned:
            return canonical
    return "MENA"


async def _fetch_sql_rates(region: str) -> dict[str, float]:
    """Query PostgreSQL/SQLite role_rate_cards if database is reachable; fallback cleanly."""
    db_url = os.getenv("DATABASE_URL", "")
    if not db_url:
        return dict(DEFAULT_RATE_CARDS.get(region, DEFAULT_RATE_CARDS["MENA"]))

    try:
        from sqlalchemy import text
        from sqlalchemy.ext.asyncio import create_async_engine

        connect_args: dict[str, object] = (
            {"check_same_thread": False} if db_url.startswith("sqlite") else {}
        )
        temp_engine = create_async_engine(db_url, connect_args=connect_args)
        try:
            async with temp_engine.connect() as conn:
                result = await conn.execute(
                    text(
                        "SELECT role, hourly_rate_usd FROM role_rate_cards WHERE region = :region"
                    ),
                    {"region": region},
                )
                rows = result.fetchall()
                if rows:
                    return {str(row[0]): float(row[1]) for row in rows}
        finally:
            await temp_engine.dispose()
    except Exception as exc:
        logger.debug("SQL rate lookup fell back to canonical table: %s", exc)

    return dict(DEFAULT_RATE_CARDS.get(region, DEFAULT_RATE_CARDS["MENA"]))


async def _fetch_sql_cloud_tier(tier_key: str) -> dict[str, Any]:
    """Query cloud_tiers table if available; fallback to canonical tier config."""
    normalized_key = tier_key.lower() if tier_key.lower() in DEFAULT_CLOUD_TIERS else "balanced"
    db_url = os.getenv("DATABASE_URL", "")
    if not db_url:
        return dict(DEFAULT_CLOUD_TIERS[normalized_key])

    try:
        from sqlalchemy import text
        from sqlalchemy.ext.asyncio import create_async_engine

        connect_args: dict[str, object] = (
            {"check_same_thread": False} if db_url.startswith("sqlite") else {}
        )
        temp_engine = create_async_engine(db_url, connect_args=connect_args)
        try:
            async with temp_engine.connect() as conn:
                result = await conn.execute(
                    text(
                        """
                        SELECT tier_name, provider, max_monthly_users,
                               compute_monthly_usd, database_monthly_usd,
                               storage_network_monthly_usd, observability_security_monthly_usd,
                               sizing_notes
                        FROM cloud_tiers
                        WHERE tier_key = :tier_key
                        LIMIT 1
                        """
                    ),
                    {"tier_key": normalized_key},
                )
                row = result.fetchone()
                if row:
                    return {
                        "tier_name": str(row[0]),
                        "provider": str(row[1]),
                        "max_monthly_users": int(row[2]),
                        "compute_monthly_usd": float(row[3]),
                        "database_monthly_usd": float(row[4]),
                        "storage_network_monthly_usd": float(row[5]),
                        "observability_security_monthly_usd": float(row[6]),
                        "sizing_notes": str(row[7]),
                    }
        finally:
            await temp_engine.dispose()
    except Exception as exc:
        logger.debug("SQL cloud tier lookup fell back to canonical table: %s", exc)

    return dict(DEFAULT_CLOUD_TIERS[normalized_key])


async def estimate_cloud_cost(
    option_key: str = "balanced",
    monthly_users: int = 1_000,
    ai_enabled: bool = True,
    high_availability: bool = False,
) -> dict[str, Any]:
    """Deterministically estimate monthly and annual cloud OpEx based on tier & load."""
    tier = await _fetch_sql_cloud_tier(option_key)
    base_max_users = max(1, int(tier.get("max_monthly_users", 1000)))
    scale_factor = 1.0
    if monthly_users > base_max_users:
        excess_ratio = (monthly_users - base_max_users) / base_max_users
        scale_factor += min(2.5, round(excess_ratio * 0.35, 3))

    ha_multiplier = 1.35 if high_availability and option_key != "enterprise" else 1.0
    ai_compute_addon = 180.0 if (ai_enabled and option_key == "mvp") else (
        420.0 if (ai_enabled and option_key == "balanced") else (950.0 if ai_enabled else 0.0)
    )

    compute = round(tier["compute_monthly_usd"] * scale_factor * ha_multiplier + ai_compute_addon, 2)
    database = round(tier["database_monthly_usd"] * (1.0 + (scale_factor - 1.0) * 0.6) * ha_multiplier, 2)
    storage = round(tier["storage_network_monthly_usd"] * scale_factor, 2)
    security = round(tier["observability_security_monthly_usd"] * ha_multiplier, 2)

    total_monthly = round(compute + database + storage + security, 2)
    annual = round(total_monthly * 12.0, 2)

    return {
        "tier_name": tier["tier_name"],
        "provider": tier["provider"],
        "compute_monthly_usd": compute,
        "database_monthly_usd": database,
        "storage_network_monthly_usd": storage,
        "observability_security_monthly_usd": security,
        "total_monthly_opex_usd": total_monthly,
        "annual_opex_usd": annual,
        "sizing_notes": tier["sizing_notes"],
    }


async def calculate_budget_sql(
    option_key: str,
    region: str,
    role_hours: dict[str, int],
    contingency_percent: float = 15.0,
    monthly_users: int = 1_000,
    ai_enabled: bool = True,
    high_availability: bool = False,
) -> dict[str, Any]:
    """Deterministically calculate CapEx, monthly OpEx, and 3-Year TCO using SQL rate cards."""
    canonical_region = normalize_region(region)
    rates = await _fetch_sql_rates(canonical_region)
    fallback_rates = DEFAULT_RATE_CARDS[canonical_region]

    role_estimates: list[dict[str, Any]] = []
    engineering_capex = 0.0
    for role, hours in role_hours.items():
        clean_hours = max(0, int(hours))
        if clean_hours == 0:
            continue
        rate = float(rates.get(role, fallback_rates.get(role, 95.0)))
        subtotal = round(clean_hours * rate, 2)
        engineering_capex += subtotal
        role_estimates.append(
            {
                "role": role,
                "region": canonical_region,
                "hourly_rate_usd": rate,
                "hours": clean_hours,
                "subtotal_usd": subtotal,
            }
        )

    engineering_capex = round(engineering_capex, 2)
    contingency_pct = max(0.0, min(40.0, float(contingency_percent)))
    contingency_usd = round(engineering_capex * (contingency_pct / 100.0), 2)
    total_capex = round(engineering_capex + contingency_usd, 2)

    cloud_opex = await estimate_cloud_cost(
        option_key=option_key,
        monthly_users=monthly_users,
        ai_enabled=ai_enabled,
        high_availability=high_availability,
    )

    # Support & maintenance OpEx: 15% of CapEx annually for MVP, 18% Balanced, 20% Enterprise
    maint_annual_ratio = {"mvp": 0.15, "balanced": 0.18, "enterprise": 0.20}.get(
        option_key.lower(), 0.18
    )
    support_monthly = round((total_capex * maint_annual_ratio) / 12.0, 2)
    total_monthly_opex = round(cloud_opex["total_monthly_opex_usd"] + support_monthly, 2)
    three_year_tco = round(total_capex + total_monthly_opex * 36.0, 2)

    return {
        "option_key": option_key.lower(),
        "region": canonical_region,
        "roles": role_estimates,
        "engineering_capex_usd": engineering_capex,
        "contingency_percent": contingency_pct,
        "contingency_usd": contingency_usd,
        "total_capex_usd": total_capex,
        "cloud_opex": cloud_opex,
        "support_maintenance_monthly_usd": support_monthly,
        "total_monthly_opex_usd": total_monthly_opex,
        "three_year_tco_usd": three_year_tco,
    }
