"""Seeds PostgreSQL regional rate cards, cloud pricing tiers, and Qdrant RAG blueprints."""

from __future__ import annotations

import asyncio
import logging

from sqlalchemy import select

from app.db.models import CloudTier, RoleRateCard
from app.db.session import AsyncSessionLocal, init_db
from app.rag.qdrant_store import get_blueprint_store
from app.rag.seed_blueprints import BLUEPRINTS

logger = logging.getLogger(__name__)

# Regional hourly consulting & engineering rates (USD/hr)
REGIONAL_RATE_CARDS: dict[str, dict[str, float]] = {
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

CLOUD_TIERS_SEED: list[dict[str, object]] = [
    {
        "tier_key": "mvp",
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
    {
        "tier_key": "balanced",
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
    {
        "tier_key": "enterprise",
        "tier_name": "Enterprise High-Availability Cloud Stack",
        "provider": "OCI Multi-Region OKE + Active-Standby DB",
        "max_monthly_users": 250_000,
        "compute_monthly_usd": 1_850.0,
        "database_monthly_usd": 1_450.0,
        "storage_network_monthly_usd": 520.0,
        "observability_security_monthly_usd": 680.0,
        "sizing_notes": (
            "Multi-region active-passive disaster recovery (RPO < 5m, RTO < 15m), dedicated GPU/"
            "inference pool, SIEM + zero-trust WAF, private VCN peering & SOC2/ISO audit trail."
        ),
    },
]


async def seed_database() -> dict[str, int]:
    """Idempotently seed PostgreSQL/SQLite rate cards, cloud tiers, and Qdrant blueprints."""
    await init_db()
    inserted_rates = 0
    inserted_tiers = 0

    async with AsyncSessionLocal() as session:
        existing_rates_res = await session.execute(
            select(RoleRateCard.region, RoleRateCard.role)
        )
        existing_rates = {(r[0], r[1]) for r in existing_rates_res.all()}

        for region, roles in REGIONAL_RATE_CARDS.items():
            for role, rate in roles.items():
                if (region, role) not in existing_rates:
                    session.add(
                        RoleRateCard(
                            region=region,
                            role=role,
                            hourly_rate_usd=rate,
                            seniority="Senior",
                            currency="USD",
                        )
                    )
                    inserted_rates += 1

        existing_tiers_res = await session.execute(select(CloudTier.tier_key, CloudTier.provider))
        existing_tiers = {(t[0], t[1]) for t in existing_tiers_res.all()}

        for tier in CLOUD_TIERS_SEED:
            key_pair = (str(tier["tier_key"]), str(tier["provider"]))
            if key_pair not in existing_tiers:
                session.add(CloudTier(**tier))
                inserted_tiers += 1

        await session.commit()

    store = get_blueprint_store()
    blueprints_count = store.upsert_blueprints(BLUEPRINTS)
    logger.info(
        "Seeding complete: +%d rate cards, +%d cloud tiers, %d Qdrant blueprints.",
        inserted_rates,
        inserted_tiers,
        blueprints_count,
    )
    return {
        "rate_cards_inserted": inserted_rates,
        "cloud_tiers_inserted": inserted_tiers,
        "blueprints_indexed": blueprints_count,
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(seed_database())
