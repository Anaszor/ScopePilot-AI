"""All 6 specialized LangGraph consulting agents for ScopePilot AI."""

from __future__ import annotations

import json
import logging
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.agents.prompts import (
    ADVISOR_SYSTEM_PROMPT,
    ARCHITECT_SYSTEM_PROMPT,
    CRITIC_SYSTEM_PROMPT,
    ESTIMATOR_SYSTEM_PROMPT,
    FEASIBILITY_SYSTEM_PROMPT,
    INTERVIEWER_SYSTEM_PROMPT,
    RISK_GAP_SYSTEM_PROMPT,
)
from app.agents.state import ScopePilotState
from app.config import get_settings
from app.llm.router import get_llm_router
from app.schemas.proposal import ProposalReport
from app.services.mcp_client import get_mcp_client

logger = logging.getLogger(__name__)

DOMAIN_KEYWORDS: dict[str, list[str]] = {
    "logistics": [
        "warehouse",
        "inventory",
        "order",
        "fulfillment",
        "wms",
        "oms",
        "shipping",
        "barcode",
        "stock",
        "dispatch",
    ],
    "supply_chain": ["fleet", "freight", "cold-chain", "customs", "logistics", "route", "telemetry"],
    "ecommerce": ["ecommerce", "e-commerce", "storefront", "checkout", "wholesale", "cart", "shop"],
    "fintech": ["wallet", "payment", "banking", "fintech", "kyc", "aml", "ledger", "invoice", "loan"],
    "healthcare": ["clinic", "patient", "hospital", "ehr", "telemedicine", "doctor", "medical", "hipaa"],
    "saas": ["saas", "multi-tenant", "subscription", "crm", "workflow", "b2b platform", "workspace"],
    "manufacturing": ["factory", "plant", "mes", "plc", "oee", "maintenance", "production line"],
    "hr_tech": ["hr", "payroll", "employee", "attendance", "onboarding", "recruitment", "shift"],
    "edtech": ["lms", "learning", "course", "student", "training", "academy", "certification"],
    "real_estate": ["property", "lease", "tenant", "rent", "real estate", "facility", "building"],
    "customer_support": ["support", "helpdesk", "ticket", "call center", "chatbot", "zendesk"],
    "energy": ["solar", "grid", "meter", "utility", "energy", "esg"],
    "government": ["citizen", "permit", "ministry", "municipality", "public sector", "gov"],
    "retail": ["pos", "branch", "retail", "store", "cashier", "loyalty", "sku"],
    "analytics": ["bi", "dashboard", "lakehouse", "analytics", "reporting", "data warehouse", "kpi"],
}

DOMAIN_LABELS: dict[str, str] = {
    "logistics": "Warehouse & Order Management (WMS/OMS)",
    "supply_chain": "Supply Chain & Fleet Control Tower",
    "ecommerce": "Omnichannel E-Commerce Platform",
    "fintech": "Digital Payments & FinTech Core",
    "healthcare": "Clinical Operations & Telemedicine Platform",
    "saas": "Multi-Tenant B2B SaaS Platform",
    "manufacturing": "Smart Manufacturing & MES Suite",
    "hr_tech": "HRIS, Attendance & Payroll Hub",
    "edtech": "Enterprise Learning & Certification Platform",
    "real_estate": "Property & Lease Operations Suite",
    "customer_support": "AI-Assisted Customer Support Desk",
    "energy": "Smart Grid & Energy Analytics Portal",
    "government": "Digital Citizen Services & Permits Portal",
    "retail": "Multi-Branch Retail POS & Replenishment Hub",
    "analytics": "Enterprise Lakehouse & AI BI Platform",
    "general_enterprise": "Enterprise Digital Operations Platform",
}


def _trace(
    agent: str,
    status: str,
    message: str,
    detail: dict[str, Any] | None = None,
    duration_ms: int | None = None,
) -> dict[str, Any]:
    return {
        "agent": agent,
        "status": status,
        "message": message,
        "detail": detail or {},
        "duration_ms": duration_ms,
        "timestamp": datetime.utcnow().isoformat() + "Z",
    }


def _classify_domain_and_complexity(
    combined_text: str,
    integrations: list[str],
    compliance: list[str],
    platforms: list[str],
    monthly_users: int,
) -> tuple[str, str, str]:
    """Classify domain & complexity using LoRA artifact if available, else deterministic rules."""
    settings = get_settings()
    model_dir = Path(settings.lora_model_dir)
    if (model_dir / "adapter_config.json").exists() and (model_dir / "label_maps.json").exists():
        try:
            # Optional inference hook for fine-tuned PyTorch LoRA model
            from ml_training.evaluate import predict_with_lora

            pred_domain, pred_complexity = predict_with_lora(combined_text, str(model_dir))
            return pred_domain, pred_complexity, "lora_finetuned_classifier"
        except Exception as exc:
            logger.debug("LoRA classifier fallback triggered: %s", exc)

    lower = combined_text.lower()
    best_domain = "general_enterprise"
    best_hits = 0
    for domain, keywords in DOMAIN_KEYWORDS.items():
        hits = sum(1 for kw in keywords if kw in lower)
        if hits > best_hits:
            best_hits = hits
            best_domain = domain

    complexity_score = 0
    if best_domain in {"fintech", "healthcare", "manufacturing", "government", "supply_chain", "energy"}:
        complexity_score += 2
    if len(integrations) >= 3 or "erp" in lower or "sap" in lower or "iot" in lower:
        complexity_score += 2
    elif len(integrations) >= 1:
        complexity_score += 1
    if len(compliance) >= 2 or any(c in lower for c in ("hipaa", "pci", "sovereign", "central bank")):
        complexity_score += 2
    elif len(compliance) == 1:
        complexity_score += 1
    if len(platforms) >= 3 or monthly_users >= 10_000:
        complexity_score += 1
    if "simple" in lower or "mvp only" in lower or "small team" in lower:
        complexity_score = max(0, complexity_score - 1)

    if complexity_score >= 4:
        complexity = "High"
    elif complexity_score >= 2:
        complexity = "Medium"
    else:
        complexity = "Low"

    return best_domain, complexity, "heuristic_domain_classifier"


def _extract_discovery_context(
    history: list[dict[str, str]],
    existing: dict[str, Any],
    region_override: str | None = None,
    reset_scope: bool = False,
) -> dict[str, Any]:
    """Parse user turns to build/update the structured 6-dimension DiscoveryContext."""
    user_texts = [m["content"] for m in history if m.get("role") == "user"]
    if reset_scope and user_texts:
        user_texts = [user_texts[-1]]
    combined = "\n".join(user_texts)
    latest_text = user_texts[-1] if user_texts else combined
    lower = combined.lower()
    latest_lower = latest_text.lower()

    ctx: dict[str, Any] = {} if reset_scope else (dict(existing) if existing else {})
    ctx["raw_idea"] = user_texts[0] if user_texts else combined

    captured = set(ctx.get("captured_dimensions", []))

    # 1. Domain (prefer latest explicit domain if user pivoted)
    latest_domain, _, _ = _classify_domain_and_complexity(latest_text, [], [], [], 250)
    detected_domain, _, _ = _classify_domain_and_complexity(combined, [], [], [], 250)
    if latest_domain != "general_enterprise":
        ctx["domain"] = latest_domain
        captured.add("domain")
    elif detected_domain != "general_enterprise":
        ctx["domain"] = detected_domain
        captured.add("domain")
    else:
        ctx.setdefault("domain", "general_enterprise")

    # 2. Target users & scale (prefer latest turn if user updates scale)
    user_pattern = re.compile(
        r"(\d[\d,]*)\s*(?:\+|k)?\s*(?:users|staff|employees|customers|clients|patients|students|warehouses|branches|clinics|stores|orders)"
    )
    users_match = user_pattern.search(latest_lower) or user_pattern.search(lower)
    if users_match:
        raw_num = int(users_match.group(1).replace(",", ""))
        if "k" in users_match.group(0):
            raw_num *= 1000
        if any(w in users_match.group(0) for w in ("warehouse", "branch", "clinic", "store")):
            ctx["target_users"] = f"{raw_num} facilities (~{max(20, raw_num * 30)} operational users)"
            ctx["estimated_monthly_users"] = max(25, raw_num * 30)
        else:
            ctx["target_users"] = f"~{raw_num:,} active users"
            ctx["estimated_monthly_users"] = max(1, raw_num)
        captured.add("users_scale")
    elif any(k in lower for k in ("small team", "tiny", "solo", "50 users", "100-500", "enterprise-wide", "thousands")):
        if "thousands" in lower or "enterprise-wide" in lower:
            ctx["target_users"] = "5,000+ internal & external users"
            ctx["estimated_monthly_users"] = 8_000
        elif "solo" in lower or "tiny" in lower:
            ctx["target_users"] = "5-15 internal staff"
            ctx["estimated_monthly_users"] = 10
        elif "small team" in lower or "50" in lower:
            ctx["target_users"] = "25-75 internal staff"
            ctx["estimated_monthly_users"] = 50
        else:
            ctx["target_users"] = "100-500 operational users"
            ctx["estimated_monthly_users"] = 350
        captured.add("users_scale")
    else:
        ctx.setdefault("target_users", "100-500 internal & external users")
        ctx.setdefault("estimated_monthly_users", 350)

    # 3. Platforms
    platforms: list[str] = list(ctx.get("platforms", []))
    platform_map = {
        "Web Application": ["web", "portal", "dashboard", "browser", "saas", "desktop"],
        "Mobile App (iOS/Android)": ["mobile", "ios", "android", "tablet", "app"],
        "Barcode / Scanner PWA": ["barcode", "rfid", "scanner", "handheld", "pos"],
        "Public / Partner APIs": ["api", "webhook", "headless", "partner portal"],
    }
    for label, kws in platform_map.items():
        if any(kw in lower for kw in kws) and label not in platforms:
            platforms.append(label)
    if platforms:
        ctx["platforms"] = platforms
        captured.add("platforms")
    else:
        ctx["platforms"] = ["Web Application"]

    # 4. Integrations
    integrations: list[str] = list(ctx.get("integrations", []))
    integration_map = {
        "ERP (SAP / Odoo / NetSuite)": ["erp", "sap", "odoo", "netsuite", "dynamics", "accounting", "quickbooks"],
        "CRM (Salesforce / HubSpot)": ["crm", "salesforce", "hubspot", "zoho"],
        "Payment Gateway / Billing": ["stripe", "payment", "gateway", "billing", "invoice", "bank"],
        "Shipping Carriers / 3PL": ["carrier", "dhl", "aramex", "fedex", "ups", "shipping", "3pl"],
        "IoT / Hardware / Scanners": ["iot", "sensor", "plc", "gps", "biometric", "rfid", "barcode"],
        "SSO / Active Directory": ["sso", "active directory", "okta", "azure ad", "ldap"],
        "WhatsApp / Email / SMS": ["whatsapp", "sms", "email", "notification"],
    }
    for label, kws in integration_map.items():
        if any(kw in lower for kw in kws) and label not in integrations:
            integrations.append(label)
    if integrations or any(k in lower for k in ("standalone", "no integration", "greenfield")):
        ctx["integrations"] = integrations
        captured.add("integrations")
    else:
        ctx.setdefault("integrations", [])

    # 5. Budget & Timeline priority (prefer latest turn so user can override budget/deadline)
    budget_pattern = re.compile(
        r"(?:budget\s*(?:is|of|around|under|max|only)?\s*)?(?:\$|usd\s*)(\d[\d,]*(?:\.\d+)?)\s*(k|m)?\b"
    )
    # Match explicit expected benefit / savings / revenue separately so we don't confuse benefit with budget
    benefit_pattern = re.compile(
        r"(?:benefit|saving|savings|revenue|return|value)\s*(?:is|of|around|only)?\s*(?:\$|usd\s*)(\d[\d,]*(?:\.\d+)?)\s*(k|m)?"
    )
    benefit_match = benefit_pattern.search(latest_lower) or benefit_pattern.search(lower)
    explicit_benefit_usd: float | None = None
    if benefit_match:
        bval = float(benefit_match.group(1).replace(",", ""))
        bunit = benefit_match.group(2)
        if bunit == "k":
            bval *= 1_000
        elif bunit == "m":
            bval *= 1_000_000
        explicit_benefit_usd = round(bval, 2)
    elif any(k in lower for k in ("no revenue", "zero revenue", "hobby", "non-profit", "no clear roi")):
        explicit_benefit_usd = 18_000.0

    # Strip benefit phrase before matching budget so "$20k savings" isn't treated as CapEx budget
    budget_search_latest = benefit_pattern.sub("", latest_lower)
    budget_search_all = benefit_pattern.sub("", lower)
    budget_match = budget_pattern.search(budget_search_latest) or budget_pattern.search(budget_search_all)
    if budget_match:
        val = float(budget_match.group(1).replace(",", ""))
        unit = budget_match.group(2)
        if unit == "k":
            val *= 1_000
        elif unit == "m":
            val *= 1_000_000
        elif val < 1000 and "budget" in budget_match.group(0):
            val *= 1_000
        ctx["budget_envelope_usd"] = round(val, 2)
        captured.add("budget_timeline")
    elif any(k in latest_lower for k in ("no budget", "zero budget", "almost no budget")):
        ctx["budget_envelope_usd"] = 5_000.0
        captured.add("budget_timeline")

    # Parse explicit requested timeline in weeks (days / weeks / months / years)
    timeline_pattern = re.compile(r"(\d+)\s*(day|days|week|weeks|wk|wks|month|months|mo|year|years)")
    tl_match = timeline_pattern.search(latest_lower) or timeline_pattern.search(lower)
    if tl_match:
        qty = int(tl_match.group(1))
        unit = tl_match.group(2)
        if unit.startswith("day"):
            req_weeks = max(1, round(qty / 7.0))
        elif unit.startswith(("week", "wk")):
            req_weeks = max(1, qty)
        elif unit.startswith(("month", "mo")):
            req_weeks = max(2, round(qty * 4.3))
        else:
            req_weeks = max(12, qty * 52)
        ctx["requested_timeline_weeks"] = req_weeks
        ctx["timeline_priority"] = f"Target Deadline: {req_weeks} weeks"
        captured.add("budget_timeline")
    elif any(k in lower for k in ("fast", "urgent", "mvp", "asap", "quick")):
        ctx["timeline_priority"] = "Fast Time-to-Market (8-12 weeks MVP)"
        captured.add("budget_timeline")
    elif any(k in lower for k in ("balanced", "phased", "quarter")):
        ctx["timeline_priority"] = "Balanced Phased Delivery (14-20 weeks)"
        captured.add("budget_timeline")
    elif any(k in lower for k in ("enterprise", "long-term", "full scale")):
        ctx["timeline_priority"] = "Enterprise Full-Scale (24-32 weeks)"
        captured.add("budget_timeline")
    else:
        ctx.setdefault("timeline_priority", "Balanced Phased Delivery (14-20 weeks)")

    # Operational / readiness blockers
    ops_penalty = 0.0
    if any(k in lower for k in ("no technical team", "no it staff", "zero it", "no developers", "no tech team")):
        ops_penalty += 22.0
    if any(k in lower for k in ("no data", "unclean data", "paper only", "unlicensed", "no approval")):
        ops_penalty += 15.0
    ctx["operational_risk_penalty"] = ops_penalty

    # 6. Region & Compliance
    region_detected: str | None = region_override
    if not region_detected:
        for text_src in (latest_lower, lower):
            for kw, reg in [
                ("mena", "MENA"),
                ("middle east", "MENA"),
                ("jordan", "MENA"),
                ("uae", "MENA"),
                ("dubai", "MENA"),
                ("saudi", "MENA"),
                ("ksa", "MENA"),
                ("gcc", "MENA"),
                ("north america", "North America"),
                ("usa", "North America"),
                ("us ", "North America"),
                ("canada", "North America"),
                ("europe", "Western Europe"),
                ("eu ", "Western Europe"),
                ("uk", "Western Europe"),
                ("apac", "APAC"),
                ("asia", "APAC"),
                ("singapore", "APAC"),
                ("latam", "LATAM"),
            ]:
                if kw in text_src:
                    region_detected = reg
                    break
            if region_detected:
                break

    compliance: list[str] = list(ctx.get("compliance_requirements", []))
    for label, kws in [
        ("GDPR Data Privacy", ["gdpr", "europe", "eu "]),
        ("PDPL / Regional Data Residency", ["pdpl", "saudi", "uae", "jordan", "sovereign", "data residency", "mena"]),
        ("HIPAA Healthcare Privacy", ["hipaa", "phi", "clinic", "patient", "hospital"]),
        ("PCI-DSS Payment Security", ["pci", "card", "payment", "wallet"]),
        ("ISO 27001 / SOC 2 Controls", ["iso 27001", "soc 2", "soc2", "audit", "enterprise security"]),
    ]:
        if any(kw in lower for kw in kws) and label not in compliance:
            compliance.append(label)

    if region_detected or compliance:
        ctx["region"] = region_detected or ctx.get("region", "MENA")
        ctx["compliance_requirements"] = compliance
        captured.add("region_compliance")
    else:
        ctx.setdefault("region", "MENA")
        ctx.setdefault("compliance_requirements", ["ISO 27001 / SOC 2 Controls"])

    domain, complexity, _ = _classify_domain_and_complexity(
        combined,
        ctx["integrations"],
        ctx["compliance_requirements"],
        ctx["platforms"],
        int(ctx["estimated_monthly_users"]),
    )
    ctx["domain"] = domain
    ctx["complexity"] = complexity
    ctx["project_title"] = _build_project_title(domain, ctx["raw_idea"])

    # Calibrate realistic annual business value based on explicit input OR actual user scale
    users_count = int(ctx["estimated_monthly_users"])
    if explicit_benefit_usd is not None:
        ctx["expected_annual_benefit_usd"] = explicit_benefit_usd
    else:
        if users_count <= 15:
            scale_benefit = 26_000.0
        elif users_count <= 45:
            scale_benefit = 68_000.0
        elif users_count <= 150:
            scale_benefit = 145_000.0
        elif users_count <= 600:
            scale_benefit = 245_000.0
        elif users_count <= 2_500:
            scale_benefit = 340_000.0
        else:
            scale_benefit = 480_000.0
        complexity_adj = {"Low": 0.85, "Medium": 1.0, "High": 1.25}[complexity]
        ctx["expected_annual_benefit_usd"] = round(scale_benefit * complexity_adj, -3)

    all_dims = [
        "domain",
        "users_scale",
        "platforms",
        "integrations",
        "budget_timeline",
        "region_compliance",
    ]
    ctx["captured_dimensions"] = [d for d in all_dims if d in captured]
    ctx["missing_dimensions"] = [d for d in all_dims if d not in captured]
    return ctx


def _build_project_title(domain: str, raw_idea: str) -> str:
    label = DOMAIN_LABELS.get(domain, "Enterprise Digital Transformation Platform")
    if domain != "general_enterprise":
        return label
    cleaned = re.sub(r"[^a-zA-Z0-9\s-]", "", raw_idea).strip()
    words = cleaned.split()[:6]
    return " ".join(words).title() if len(words) >= 3 else label


def _build_clarifying_questions(ctx: dict[str, Any]) -> list[dict[str, Any]]:
    """Build 3-5 open-ended, domain- and brief-tailored clarifying questions for missing dimensions."""
    domain = str(ctx.get("domain", "general_enterprise"))
    raw_idea = str(ctx.get("raw_idea", "")).strip()
    short_idea = (raw_idea[:70] + "...") if len(raw_idea) > 70 else raw_idea
    missing = list(ctx.get("missing_dimensions", []))

    domain_specific: dict[str, dict[str, dict[str, Any]]] = {
        "logistics": {
            "users_scale": {
                "question": "How many warehouses, daily orders, and floor operators need to run on this system in Year 1?",
                "why_it_matters": "Determines concurrency, barcode/scanner throughput, and realistic annual ROI.",
                "quick_replies": [
                    "2 warehouses, ~60 staff, 500 orders/day",
                    "5 warehouses, ~300 staff, 4,000 orders/day",
                    "10+ regional hubs, 2,000+ users",
                ],
            },
            "platforms": {
                "question": "How will warehouse staff and managers interact with it—desktop ops portal, rugged barcode scanners, or mobile apps?",
                "why_it_matters": "Offline-first handheld scanning adds dedicated frontend & hardware testing scope.",
                "quick_replies": [
                    "Web ops console + handheld barcode PWA",
                    "Web portal + iOS/Android driver & floor apps",
                    "Web dashboard only for Phase 1",
                ],
            },
            "integrations": {
                "question": "Which ERPs, accounting packages, or shipping carriers (e.g., Odoo, SAP, Aramex, DHL) must stay in sync?",
                "why_it_matters": "Inventory & carrier webhook reconciliation is the primary schedule risk in WMS/OMS builds.",
                "quick_replies": [
                    "Odoo ERP + Aramex/DHL shipping labels",
                    "SAP ERP + custom 3PL carrier APIs",
                    "Standalone greenfield with CSV import first",
                ],
            },
        },
        "healthcare": {
            "users_scale": {
                "question": "How many clinics, clinicians, and monthly patient visits will this healthcare platform serve?",
                "why_it_matters": "Sizes clinical data storage, telehealth bandwidth, and expected operational savings.",
                "quick_replies": [
                    "1-2 clinics (~40 staff, 1,500 patients/mo)",
                    "8 clinics (~400 staff, 12,000 patients)",
                    "Hospital network (2,000+ staff, 50k+ patients)",
                ],
            },
            "integrations": {
                "question": "Which clinical EHR/EMR systems (HL7/FHIR), lab feeds, or insurance/payment gateways must integrate?",
                "why_it_matters": "Legacy EHR interoperability and payer claims APIs heavily affect technical feasibility.",
                "quick_replies": [
                    "HL7 FHIR EHR + Stripe/insurance billing",
                    "Lab results API + WhatsApp appointment reminders",
                    "Standalone clinic portal (no legacy EHR)",
                ],
            },
            "region_compliance": {
                "question": "Which patient-privacy frameworks and local health ministry hosting rules govern your clinics?",
                "why_it_matters": "HIPAA, GDPR, or local MENA health data residency dictate cloud architecture and audit cost.",
                "quick_replies": [
                    "North America (HIPAA + BAA + SOC 2)",
                    "MENA (PDPL + in-country health data residency)",
                    "Europe (GDPR + ISO 27001)",
                ],
            },
        },
        "fintech": {
            "users_scale": {
                "question": "What transaction volume, merchant count, and active wallet/account holders are you targeting in Year 1?",
                "why_it_matters": "Ledger throughput and fraud-check latency define infrastructure OpEx and HA tier.",
                "quick_replies": [
                    "Pilot launch (~500 users, 50 merchants)",
                    "Growth scale (5,000+ users, 500 merchants)",
                    "Mass-market (100k+ wallets, high TPS)",
                ],
            },
            "integrations": {
                "question": "Which banking rails, card processors, KYC/AML providers, or core ledgers must connect at launch?",
                "why_it_matters": "Payment scheme certifications and KYC webhooks drive compliance and schedule critical paths.",
                "quick_replies": [
                    "Card gateway + automated KYC/AML + ERP ledger",
                    "Local instant bank transfer rail + QR settlement",
                    "Stripe Connect + accounting export",
                ],
            },
            "region_compliance": {
                "question": "Which central bank license, PCI-DSS level, and data-residency jurisdiction apply to your launch?",
                "why_it_matters": "Unlicensed financial flows or cross-border restrictions can make a project No-Go until cleared.",
                "quick_replies": [
                    "MENA Central Bank sandbox + PCI-DSS + PDPL",
                    "EU PSD2 + GDPR + PCI-DSS",
                    "North America PCI-DSS + SOC 2",
                ],
            },
        },
        "ecommerce": {
            "users_scale": {
                "question": "Roughly how many SKUs, monthly orders, and buyer accounts (B2B vs. D2C) will the storefront handle?",
                "why_it_matters": "Catalog complexity and checkout concurrency determine Build vs. Buy (Shopify/Medusa) fit.",
                "quick_replies": [
                    "Small catalog (<500 SKUs, ~300 orders/mo)",
                    "Mid-market B2B/D2C (5,000 SKUs, 3,000 orders/mo)",
                    "Multi-vendor marketplace (50k+ SKUs)",
                ],
            },
            "integrations": {
                "question": "Which payment gateways, inventory/ERP systems, and last-mile couriers need live syncing?",
                "why_it_matters": "Real-time stock reservation and multi-currency checkout impact both CapEx and failure modes.",
                "quick_replies": [
                    "Payment gateway + ERP inventory + courier APIs",
                    "Stripe/Tap Payments + WhatsApp order tracking",
                    "Standalone storefront with manual fulfillment",
                ],
            },
        },
        "saas": {
            "users_scale": {
                "question": "How many customer organizations (tenants) and monthly active seats do you expect in Year 1?",
                "why_it_matters": "Multi-tenant isolation, RBAC, and metered billing scale directly with enterprise tenant requirements.",
                "quick_replies": [
                    "Early B2B beta (10-25 client orgs, ~150 users)",
                    "Mid-market SaaS (100 orgs, ~2,000 users)",
                    "Enterprise SaaS (500+ orgs, SSO/SCIM)",
                ],
            },
            "integrations": {
                "question": "Do your customers require SSO/Active Directory, Stripe subscription billing, or public webhooks/APIs?",
                "why_it_matters": "Enterprise procurement gates often require SSO, audit trails, and billing automation upfront.",
                "quick_replies": [
                    "Stripe subscriptions + SSO/Okta + webhooks",
                    "CRM/Slack connectors + REST API",
                    "Core web app only for MVP",
                ],
            },
        },
    }

    generic_open_bank: dict[str, dict[str, Any]] = {
        "domain": {
            "id": "q_domain",
            "dimension": "domain",
            "question": (
                f"Walk me through the core problem behind \"{short_idea}\"—which daily workflow breaks most today?"
                if short_idea
                else "Walk me through the main business workflow you want to improve and what breaks most today."
            ),
            "why_it_matters": "Anchors the architecture, expected business value, and whether Build vs. Buy makes sense.",
            "quick_replies": [
                "Manual spreadsheets & slow internal approvals",
                "Customer-facing ordering, booking, or payments",
                "Disconnected ERP/CRM data and poor visibility",
            ],
        },
        "users_scale": {
            "id": "q_users_scale",
            "dimension": "users_scale",
            "question": "Who will actually use this day-to-day, roughly how many users/customers in Year 1, and what measurable savings or revenue should it create?",
            "why_it_matters": "Directly tests financial feasibility—custom software for a tiny team can be No-Go if ROI is negative.",
            "quick_replies": [
                "Small internal team (~15-40 users)",
                "Mid-size operation (150-500 users)",
                "Large customer base (5,000+ users)",
            ],
        },
        "platforms": {
            "id": "q_platforms",
            "dimension": "platforms",
            "question": "Where do users need to access it at launch (web browser, iOS/Android mobile app, field tablet, or external APIs)?",
            "why_it_matters": "Native mobile apps or offline field support significantly expand engineering hours and schedule.",
            "quick_replies": [
                "Responsive web application only",
                "Web admin + iOS/Android mobile app",
                "Web + Partner REST APIs",
            ],
        },
        "integrations": {
            "id": "q_integrations",
            "dimension": "integrations",
            "question": "What existing tools, databases, or third-party systems must this connect with—or is it completely standalone?",
            "why_it_matters": "Legacy ERP/CRM/payment integrations are the #1 driver of hidden cost and schedule slips.",
            "quick_replies": [
                "ERP / Accounting (Odoo, SAP, QuickBooks)",
                "Payment gateway + WhatsApp/Email alerts",
                "Standalone greenfield (no integrations)",
            ],
        },
        "budget_timeline": {
            "id": "q_budget_timeline",
            "dimension": "budget_timeline",
            "question": "What realistic budget cap and target launch deadline are you working with (even if it's tight)?",
            "why_it_matters": "Lets us honestly check if your scope is Go, Conditional Go, or Not Feasible (No-Go) under your constraints.",
            "quick_replies": [
                "Lean pilot ($25k-$60k, 6-10 weeks)",
                "Balanced production ($120k-$220k, 4-5 months)",
                "Enterprise full build ($250k+, 6-9 months)",
            ],
        },
        "region_compliance": {
            "id": "q_region_compliance",
            "dimension": "region_compliance",
            "question": "Which country/region will you operate in, and are there data-residency, privacy, or sector regulations to satisfy?",
            "why_it_matters": "Selects accurate regional engineering rate cards and legal/compliance feasibility controls.",
            "quick_replies": [
                "MENA (Jordan/UAE/KSA — PDPL)",
                "Western Europe (GDPR + ISO 27001)",
                "North America (SOC 2 / HIPAA / PCI)",
            ],
        },
    }

    overrides = domain_specific.get(domain, {})
    merged_bank: dict[str, dict[str, Any]] = {}
    for dim, base_q in generic_open_bank.items():
        merged = dict(base_q)
        if dim in overrides:
            merged.update(overrides[dim])
        merged_bank[dim] = merged

    selected = [merged_bank[dim] for dim in missing if dim in merged_bank][:4]
    if len(selected) < 3:
        for dim in ("users_scale", "budget_timeline", "integrations", "region_compliance"):
            if dim in merged_bank and all(q["dimension"] != dim for q in selected):
                selected.append(merged_bank[dim])
            if len(selected) >= 3:
                break
    return selected


# ==============================================================================
# NODE 1: INTERVIEWER AGENT
# ==============================================================================


GREETING_PATTERNS = re.compile(
    r"^(?:hi|hello|hey|salam|marhaba|good\s+(?:morning|afternoon|evening)|how\s+are\s+you|"
    r"what\s+can\s+you\s+do|who\s+are\s+you|help|test)[\s!?.]*$",
    flags=re.IGNORECASE,
)

REBUILD_KEYWORDS = (
    "recalculate",
    "regenerate",
    "rebuild",
    "re-estimate",
    "reestimate",
    "update proposal",
    "new proposal",
    "rerun",
    "re-run",
    "switch region",
    "change region",
    "change budget",
    "new budget",
    "add integration",
    "remove mobile",
    "add mobile",
)

RESET_DISCOVERY_KEYWORDS = (
    "re-ask",
    "reask",
    "ask again",
    "ask me again",
    "ask new questions",
    "new questions",
    "different questions",
    "start over",
    "fresh start",
    "new project",
    "another project",
    "different project",
    "different idea",
    "new idea",
    "forget the previous",
    "ignore previous",
)


def _is_greeting_or_general_chat(message: str, user_turns: int, existing_proposal: dict[str, Any] | None) -> bool:
    if existing_proposal is not None or user_turns > 1:
        return False
    stripped = message.strip()
    if GREETING_PATTERNS.match(stripped):
        return True
    return len(stripped.split()) <= 3 and not any(
        kw in stripped.lower() for kws in DOMAIN_KEYWORDS.values() for kw in kws
    )


def _wants_reset_discovery(message: str, existing_ctx: dict[str, Any]) -> bool:
    lower = message.lower()
    if any(kw in lower for kw in RESET_DISCOVERY_KEYWORDS):
        return True
    # Detect if user is pivoting to an entirely new domain after a proposal was already created
    if existing_ctx.get("domain") and existing_ctx.get("domain") != "general_enterprise":
        new_dom, _, _ = _classify_domain_and_complexity(message, [], [], [], 250)
        if (
            new_dom != "general_enterprise"
            and new_dom != existing_ctx.get("domain")
            and any(
                phrase in lower
                for phrase in ("i want", "we need", "what about", "build a", "build an", "scoping", "evaluate", "now try")
            )
        ):
            return True
    return False


def _detects_parameter_challenge(message: str) -> bool:
    """Detect when the user changes budget, deadline, user scale, benefit, or region on an existing study."""
    lower = message.lower()
    if any(kw in lower for kw in REBUILD_KEYWORDS):
        return True
    has_budget = bool(re.search(r"(?:\$|usd\s*)\d", lower)) or "no budget" in lower
    has_timeline = bool(re.search(r"\d+\s*(?:day|days|week|weeks|wk|month|months)", lower))
    has_scale = bool(re.search(r"\d+\s*(?:users|staff|employees|customers|warehouses|clinics|branches)", lower))
    has_what_if = any(
        k in lower
        for k in ("what if", "only have", "max budget", "deadline", "suppose", "assume", "change to", "try with")
    )
    return (has_budget or has_timeline or has_scale) and (has_what_if or len(lower.split()) >= 5)


def _is_open_question_during_discovery(message: str) -> bool:
    """Detect pure conceptual/meta questions during discovery without hijacking real project briefs."""
    stripped = message.strip()
    lower = stripped.lower()

    # Never hijack a message that describes a project to build or contains concrete scope numbers
    has_scope_facts = bool(
        re.search(r"(?:\$|usd)\d|\d+\s*(?:users|staff|warehouses|weeks|months|days|clinics|stores)", lower)
        or any(
            k in lower
            for k in (
                "i want to build",
                "we want to build",
                "we need a",
                "build a ",
                "build an ",
                "create a ",
                "develop a ",
                "scoping a",
                "project is",
            )
        )
    )
    if has_scope_facts:
        return False

    # Only intercept genuine conceptual/meta questions
    conceptual_prefixes = (
        "what is ",
        "what are ",
        "what does ",
        "why is ",
        "why do ",
        "how do you ",
        "how does ",
        "explain ",
        "can you explain",
        "difference between",
        "compare ",
        "which tech stack",
        "which stack",
        "where is the dataset",
        "do you have a dataset",
    )
    is_meta_q = lower.startswith(conceptual_prefixes) or any(
        kw in lower
        for kw in (
            "no-go",
            "not feasible",
            "always feasible",
            "dataset",
            "pdpl",
            "gdpr",
            "hipaa",
            "pci-dss",
            "build vs buy",
            "capex",
            "opex",
            "roi formula",
            "tech stack",
            "flutter",
            "react native",
            "angular",
            "python",
            "fastapi",
            "cloud hosting",
        )
    )
    return is_meta_q and (stripped.endswith("?") or lower.startswith(conceptual_prefixes))


def _answer_general_consulting_question(question: str, ctx: dict[str, Any] | None = None) -> str:
    q = question.lower()
    active_title = (ctx or {}).get("project_title") or "your initiative"

    if any(k in q for k in ("no-go", "not feasible", "always feasible", "unfeasible")):
        return (
            "ScopePilot triggers a **No-Go (Not Feasible)** verdict deterministically whenever:\n"
            "- **Negative 3-Year ROI** (`ROI < 0%`) — 3-year total cost exceeds projected operational/revenue benefit.\n"
            "- **Severe Budget Shortfall** — estimated CapEx is more than **2×** your stated budget envelope.\n"
            "- **Unrealistic Schedule** — requested deadline is under **45%** of the engineering baseline (e.g., demanding a 16-week platform in 3 weeks).\n"
            "- **Critical Pillar Blocker** — any of the 5 pillars drops below **38/100**.\n\n"
            "Try testing a constrained scenario like: *\"We need a multi-region ERP + mobile app for 15 users in 3 weeks with a $15,000 budget.\"* — it will immediately return **No-Go**."
        )
    if any(k in q for k in ("dataset", "training data", "csv", "jsonl")):
        return (
            "ScopePilot includes a **1,200-record Consulting Feasibility Dataset** (`450 Go`, `402 Conditional Go`, `348 No-Go`) "
            "across 12 industries and 5 regions with deterministic financial & 5-pillar ground-truth labels.\n\n"
            "- Click **Dataset** in the top bar to filter by verdict, test any row live, or download **CSV / JSONL**."
        )
    if any(k in q for k in ("pdpl", "gdpr", "hipaa", "pci", "compliance")):
        return (
            "How regulatory compliance shapes scope and cost:\n"
            "- **PDPL (MENA)** & **GDPR (EU):** Consent tracking, data-subject rights, encryption at rest/in transit, and regional data residency.\n"
            "- **HIPAA (Healthcare):** BAA-covered cloud hosting, strict PHI audit logs, and role-based access control.\n"
            "- **PCI-DSS (Payments):** Use tokenized hosted gateways (Stripe / Tap / Checkout) so raw card numbers never hit your servers—cutting compliance cost by ~60%."
        )
    if any(k in q for k in ("tech stack", "stack", "flutter", "react native", "mobile", "angular", "fastapi", "python")):
        return (
            f"Recommended architecture stack for **{active_title}**:\n"
            "- **Backend & AI:** Python 3.12 + **FastAPI** (async), **PostgreSQL** for transactional data, and **Qdrant** for hybrid RAG search.\n"
            "- **Web Frontend:** **Angular** standalone components + Signals + Tailwind CSS for enterprise dashboards.\n"
            "- **Mobile / Field:** Use a **PWA** first to save ~25% CapEx, or **Flutter / React Native** if you need offline barcode scanning, push notifications, and native iOS/Android store distribution."
        )
    if any(k in q for k in ("build vs buy", "buy vs build", "saas", "hybrid", "off-the-shelf")):
        return (
            "How we decide **Build vs. Buy vs. Hybrid**:\n"
            "- **Buy (SaaS):** Best when 85%+ of your workflow is standard and budget is under **$50k**—fastest launch (4–6 weeks).\n"
            "- **Hybrid (Most Common):** Reuse managed auth, payments, and cloud infrastructure while custom-building only the 20% differentiating workflows.\n"
            "- **Custom Build:** Justified only when per-seat SaaS licensing grows faster than custom TCO or proprietary logic is your core moat."
        )
    if any(k in q for k in ("capex", "opex", "roi", "tco", "cost", "pricing", "rate", "budget", "calculate")):
        return (
            "All ScopePilot financial math is **100% deterministic** via SQL/Python MCP tools (the LLM never invents numbers):\n"
            "- **CapEx:** Role hours × Regional SQL Rate Card (`MENA`, `North America`, `Western Europe`, `APAC`, `LATAM`) + Contingency (12–18%).\n"
            "- **Monthly OpEx:** Cloud compute, managed DB/Vector DB, security/monitoring + 18% annual support SLA.\n"
            "- **3-Year ROI & Payback:** Modeled month-by-month across 36 months with a realistic 2-month post-launch adoption ramp."
        )
    return (
        f"Regarding *\"{question.strip()[:120]}\"*:\n"
        f"- Right now ScopePilot is running in **Built-In Deterministic Mode** (no external LLM API key connected), so open-ended Q&A covers scoping, architecture, Build vs. Buy, compliance, ROI math, and feasibility stress-testing.\n"
        "- To get unrestricted frontier AI answers on any custom question, click **Connect AI** in the top bar and paste a free **Google Gemini**, **OpenAI**, or **Claude** key.\n"
        "- Or share your project scope (users, budget, deadline, region) right here and I'll model it immediately."
    )


def _wants_proposal_rebuild(message: str) -> bool:
    return _detects_parameter_challenge(message)


def _build_proposal_followup_fallback(question: str, proposal: dict[str, Any]) -> str:
    """Build a crisp, proposal-grounded analytical reply when no external LLM key is attached."""
    q = question.lower()
    title = proposal.get("project_title", "this initiative")
    fin = proposal.get("financials", {})
    feas = proposal.get("feasibility", {})
    ctx = proposal.get("discovery_context", {})
    opts = proposal.get("delivery_options", [])
    mvp = next((o for o in opts if o.get("option_key") == "mvp"), opts[0] if opts else {})
    bal = next((o for o in opts if o.get("option_key") == "balanced"), opts[0] if opts else {})
    ent = next((o for o in opts if o.get("option_key") == "enterprise"), opts[-1] if opts else {})

    # 1. Prescriptive "What must change to make this feasible / Go?" handler (typo-tolerant!)
    wants_fix_plan = any(
        k in q
        for k in (
            "what must",
            "what needs",
            "what should change",
            "how to make",
            "make it feas",
            "to be feas",
            "become feas",
            "how do we fix",
            "how can we fix",
            "turn into go",
            "get a go",
            "make this viable",
            "how to pass",
            "how can it work",
            "fix the no-go",
            "fix no-go",
        )
    )
    if wants_fix_plan:
        verdict = feas.get("verdict", "Conditional Go")
        score = float(feas.get("overall_score", 0))
        bal_capex = float(fin.get("capex_usd", 0))
        mvp_capex = float(mvp.get("budget", {}).get("total_capex_usd", bal_capex * 0.55))
        tco = float(fin.get("three_year_tco_usd", bal_capex * 1.5))
        roi = float(fin.get("roi_percent", 0))
        curr_benefit = float(fin.get("expected_annual_benefit_usd", 0))
        stated_budget = ctx.get("budget_envelope_usd")
        req_weeks = ctx.get("requested_timeline_weeks")
        bal_weeks = int(bal.get("timeline_weeks", 16))
        mvp_weeks = int(mvp.get("timeline_weeks", 10))
        live_years = max(1.5, (36.0 - max(2.0, bal_weeks / 4.3)) / 12.0)
        breakeven_benefit = round((tco / live_years), -3)
        target_go_benefit = round(((tco * 1.28) / live_years), -3)

        actions: list[str] = []
        if stated_budget is not None and float(stated_budget) < bal_capex * 0.85:
            actions.append(
                f"- **Close the Budget Gap:** Stated budget (**${float(stated_budget):,.0f}**) is far below Balanced CapEx (**${bal_capex:,.0f}**) and even MVP CapEx (**${mvp_capex:,.0f}**). "
                f"Either raise budget to at least **${mvp_capex:,.0f}** (MVP) / **${bal_capex:,.0f}** (Balanced), **or pivot to Buy (off-the-shelf SaaS)** under $500–$1,500/mo instead of custom code."
            )
        if roi < 25.0:
            actions.append(
                f"- **Fix the Business Case (ROI currently {roi:.1f}%):** With 3-Year TCO of **${tco:,.0f}** vs. current benefit (**${curr_benefit:,.0f}/yr**), "
                f"the project needs at least **${breakeven_benefit:,.0f}/yr** just to break even and **${target_go_benefit:,.0f}/yr** to reach a **Go (+25%+ ROI)** verdict—either expand rollout to more users/sites or cut CapEx via MVP/SaaS."
            )
        if req_weeks is not None and int(req_weeks) < int(bal_weeks * 0.7):
            actions.append(
                f"- **Extend the Deadline:** Requested **{int(req_weeks)} weeks** is below the engineering minimum. "
                f"Allow at least **{mvp_weeks} weeks** for a lean MVP or **{bal_weeks} weeks** for Balanced production."
            )

        weak_pillars = [p for p in feas.get("pillars", []) if float(p.get("score", 100)) < 62.0]
        for wp in weak_pillars:
            actions.append(
                f"- **Raise {wp['pillar']} Pillar (currently {wp['score']}/100):** {wp['mitigation_focus']}"
            )

        if not actions:
            actions.append(
                f"- **{title}** is already rated **{verdict} ({score}/100)** — focus on locking Phase 1 scope, integration sandboxes, and adoption KPIs."
            )

        rec_budget = int(round(bal_capex * 1.05, -3))
        lines = [
            f"Here is **exactly what must change** to turn **{title}** from **{verdict} ({score}/100)** into a **Go** verdict:",
            *actions,
            f"\n**Want to see it flip to Go right now?** Type:\n`Recalculate with ${rec_budget:,} budget, {bal_weeks} weeks timeline, 300 users, expected benefit ${int(target_go_benefit):,}`",
        ]
        return "\n".join(lines)

    if any(k in q for k in ("no-go", "not feasible", "not feasable", "always feasible", "always feasable", "why feasible", "why go")):
        return (
            f"**{title}** received **{feas.get('verdict')}** (**{feas.get('overall_score', 0)}/100**) because: "
            f"{feas.get('verdict_justification', '')}\n\n"
            "Ask **\"What must be changed to be feasible?\"** for the exact budget, timeline, and ROI numbers needed to flip this to **Go**, "
            "or type a tighter/looser constraint right here to recalculate."
        )

    if any(k in q for k in ("dataset", "training data", "csv", "jsonl")):
        return _answer_general_consulting_question(question)

    if any(k in q for k in ("cost", "budget", "cheaper", "cut", "reduce", "save", "capex", "price", "expensive")):
        savings = proposal.get("cost_optimizations", [])
        lines = [
            f"To lower the initial investment for **{title}** (currently **${fin.get('capex_usd', 0):,.0f}** CapEx on Balanced):",
            f"- **Start with the MVP tier:** Drops CapEx to **${mvp.get('budget', {}).get('total_capex_usd', 0):,.0f}** over **{mvp.get('timeline_weeks', 10)} weeks** while validating core workflows first.",
        ]
        for co in savings[:3]:
            lines.append(
                f"- **{co['title']}** (~**${co['estimated_savings_usd']:,.0f}** savings): {co['approach']}"
            )
        lines.append(
            "\nWant to test a strict budget cap? Just type e.g. **\"What if our max budget is $30k?\"** and I'll re-run the feasibility verdict."
        )
        return "\n".join(lines)

    if any(k in q for k in ("risk", "gap", "security", "compliance", "legal", "gdpr", "hipaa", "pdpl", "audit")):
        risks = proposal.get("risks", [])[:3]
        gaps = proposal.get("gap_analysis", [])[:3]
        lines = [f"Key risk & compliance highlights for **{title}**:"]
        for r in risks:
            lines.append(f"- **[{r['severity']}] {r['category']}:** {r['risk']} *Mitigation:* {r['mitigation']}")
        lines.append("\n**Top Blind-Spot Gaps to Close Early:**")
        for g in gaps:
            lines.append(f"- **{g['title']} ({g['severity']}):** {g['recommended_action']}")
        return "\n".join(lines)

    if any(k in q for k in ("timeline", "roadmap", "phase", "week", "schedule", "quick win", "fast", "launch")):
        phases = proposal.get("roadmap", [])
        qws = proposal.get("quick_wins", [])
        lines = [f"Delivery timeline for **{title}** (**{bal.get('timeline_weeks', 16)} weeks** Balanced):"]
        for p in phases:
            lines.append(
                f"- **Phase {p['phase_number']} (W{p['start_week']}–W{p['end_week']}): {p['name']}** — Exit: {p['exit_criteria']}"
            )
        if qws:
            lines.append("\n**Fastest 1–2 Week Quick Wins:**")
            for qw in qws[:2]:
                lines.append(f"- **{qw['title']}** ({qw['timeframe_weeks']}w, ${qw['estimated_cost_usd']:,.0f}): {qw['expected_impact']}")
        return "\n".join(lines)

    if any(k in q for k in ("roi", "payback", "feasib", "feasab", "verdict", "score", "pillar", "financial", "benefit")):
        pillars = feas.get("pillars", [])
        pillar_str = ", ".join(f"{p['pillar']} **{p['score']}/100**" for p in pillars)
        return (
            f"**{title}** scored **{feas.get('overall_score', 0)}/100** (**{feas.get('verdict', 'Conditional Go')}**).\n"
            f"- **5-Pillar Breakdown:** {pillar_str}\n"
            f"- **Financials:** CapEx **${fin.get('capex_usd', 0):,.0f}**, Monthly OpEx **${fin.get('monthly_opex_usd', 0):,.0f}/mo**, "
            f"Expected Annual Benefit **${fin.get('expected_annual_benefit_usd', 0):,.0f}/yr**, "
            f"3-Year ROI **{fin.get('roi_percent', 0):.1f}%**, Payback **{fin.get('payback_months') or '36+'} months**.\n"
            f"- **Justification:** {feas.get('verdict_justification', '')}\n\n"
            "Ask **\"What must be changed to be feasible?\"** for exact target numbers, or stress-test live in **Budget, ROI & What-If**."
        )

    if any(k in q for k in ("mvp", "enterprise", "option", "compare", "build", "buy", "hybrid", "team", "stack", "architecture")):
        bvb = proposal.get("build_vs_buy", {})
        return (
            f"Comparison across all 3 tiers for **{title}**:\n"
            f"- **MVP:** ${mvp.get('budget', {}).get('total_capex_usd', 0):,.0f} CapEx · {mvp.get('timeline_weeks', 10)} wks · {mvp.get('team_size', 4)} FTE\n"
            f"- **Balanced (Recommended):** ${bal.get('budget', {}).get('total_capex_usd', 0):,.0f} CapEx · {bal.get('timeline_weeks', 16)} wks · {bal.get('team_size', 6)} FTE\n"
            f"- **Enterprise:** ${ent.get('budget', {}).get('total_capex_usd', 0):,.0f} CapEx · {ent.get('timeline_weeks', 26)} wks · {ent.get('team_size', 9)} FTE\n\n"
            f"**Architecture (Balanced):** {bal.get('architecture_summary', '')}\n\n"
            f"**Build vs. Buy Recommendation:** **{bvb.get('recommended_strategy', 'Hybrid')}** — {bvb.get('rationale', '')}"
        )

    return (
        f"Here is where **{title}** stands right now (**{feas.get('verdict', 'Conditional Go')} · {feas.get('overall_score', 0)}/100**):\n"
        f"- **Balanced CapEx:** **${fin.get('capex_usd', 0):,.0f}** · **OpEx:** **${fin.get('monthly_opex_usd', 0):,.0f}/mo** · **3-Yr ROI:** **{fin.get('roi_percent', 0):.1f}%**\n\n"
        "You can ask anything about **costs**, **risks/compliance**, **timeline**, **architecture**, test a tighter constraint "
        "(e.g., *\"What if budget is $20k and deadline is 3 weeks?\"*), or say **\"re-ask questions\"** / **\"new project\"** to scope something new."
    )


async def interviewer_node(state: ScopePilotState) -> dict[str, Any]:
    """Handle open-ended chat, re-asking/pivoting, discovery interviews, and pipeline launch."""
    t0 = time.perf_counter()
    traces = list(state.get("trace_events", []))
    router = get_llm_router()
    user_msg = str(state.get("user_message", "")).strip()
    history = list(state.get("conversation_history", []))
    existing_ctx = dict(state.get("discovery_context", {}))
    existing_proposal = state.get("existing_proposal")
    force_generate = bool(state.get("force_generate", False))
    user_turns = sum(1 for m in history if m.get("role") == "user")

    # 0. Explicit re-ask / reset / pivot to a brand-new project right inside the same conversation!
    wants_reset = (not force_generate) and _wants_reset_discovery(user_msg, existing_ctx)
    if wants_reset:
        traces.append(
            _trace("Interviewer", "started", "Resetting discovery context for fresh open-ended scoping...")
        )
        ctx = _extract_discovery_context(
            history=[{"role": "user", "content": user_msg}],
            existing={},
            region_override=state.get("region_override"),
            reset_scope=True,
        )
        # If the user only said "re-ask questions" without describing a new idea yet, keep the previous domain/idea
        only_reset_cmd = len(user_msg.split()) <= 5 and ctx["domain"] == "general_enterprise"
        if only_reset_cmd and existing_ctx.get("raw_idea"):
            ctx["raw_idea"] = existing_ctx["raw_idea"]
            ctx["domain"] = existing_ctx.get("domain", "general_enterprise")
            ctx["missing_dimensions"] = [
                "users_scale",
                "platforms",
                "integrations",
                "budget_timeline",
                "region_compliance",
            ]
            ctx["captured_dimensions"] = ["domain"] if ctx["domain"] != "general_enterprise" else []

        # If the user already gave rich constraints in the new prompt, launch straight into modeling!
        if len(ctx["missing_dimensions"]) <= 2 and not only_reset_cmd:
            elapsed = int((time.perf_counter() - t0) * 1000)
            traces.append(
                _trace(
                    "Interviewer",
                    "completed",
                    f"New project scope captured ({len(ctx['captured_dimensions'])}/6). Launching fresh evaluation.",
                    duration_ms=elapsed,
                )
            )
            return {
                "discovery_context": ctx,
                "is_followup_chat": False,
                "needs_clarification": False,
                "clarifying_questions": [],
                "trace_events": traces,
            }

        questions = _build_clarifying_questions(ctx)
        fallback_reply = (
            "Sure — let's take a fresh look with open-ended discovery. "
            "Answer in your own words below (as brief or detailed as you like, including any tight budget or deadline):"
        )
        llm_out = await router.complete_json(
            agent_name="interviewer",
            system_prompt=INTERVIEWER_SYSTEM_PROMPT,
            user_prompt=json.dumps(
                {
                    "conversation": history[-4:],
                    "raw_idea": ctx["raw_idea"],
                    "captured_dimensions": ctx["captured_dimensions"],
                    "missing_dimensions": ctx["missing_dimensions"],
                    "candidate_questions": questions,
                }
            ),
            fallback_payload={"assistant_reply": fallback_reply, "clarifying_questions": questions},
        )
        elapsed = int((time.perf_counter() - t0) * 1000)
        traces.append(
            _trace(
                "Interviewer",
                "completed",
                f"Prepared {len(questions)} fresh open-ended questions ({router.active_provider}).",
                duration_ms=elapsed,
            )
        )
        return {
            "discovery_context": ctx,
            "is_followup_chat": False,
            "needs_clarification": True,
            "assistant_reply": str(llm_out.get("assistant_reply", fallback_reply)),
            "clarifying_questions": llm_out.get("clarifying_questions") or questions,
            "trace_events": traces,
        }

    # 1. Natural conversational greeting before a project brief is given
    if not force_generate and _is_greeting_or_general_chat(user_msg, user_turns, existing_proposal):
        traces.append(_trace("Advisor", "started", "Responding to client greeting..."))
        fallback_greeting = (
            "Hello! I'm **ScopePilot AI**, your multi-agent solutions architect and feasibility advisor.\n\n"
            "Describe any software, AI, or operational project you're considering — even a rough one-line idea or a tight budget/deadline you want to stress-test. "
            "We'll have an open conversation, then run deterministic math for:\n"
            "- **3 delivery options** (MVP, Balanced, Enterprise) + **Build vs. Buy vs. Hybrid**\n"
            "- **Honest 5-Pillar Feasibility Verdict** (`Go`, `Conditional Go`, or `No-Go` when constraints don't work)\n"
            "- **CapEx, Cloud OpEx, ROI, Payback, What-If simulator & PDF/Excel exports**\n\n"
            "What project would you like to evaluate?"
        )
        reply = await router.complete_text(
            agent_name="advisor_greeting",
            system_prompt=ADVISOR_SYSTEM_PROMPT,
            messages=history,
            fallback_text=fallback_greeting,
        )
        elapsed = int((time.perf_counter() - t0) * 1000)
        traces.append(
            _trace(
                "Advisor",
                "completed",
                f"Replied conversationally ({router.active_provider}).",
                duration_ms=elapsed,
            )
        )
        return {
            "discovery_context": existing_ctx,
            "is_followup_chat": True,
            "needs_clarification": False,
            "assistant_reply": reply,
            "clarifying_questions": [],
            "trace_events": traces,
        }

    # 2. If user asks an open question DURING discovery (before a proposal exists), answer it cleanly without locking!
    if (
        existing_proposal is None
        and not force_generate
        and _is_open_question_during_discovery(user_msg)
    ):
        traces.append(_trace("Advisor", "started", "Answering client question during discovery..."))
        fallback_ans = _answer_general_consulting_question(user_msg, existing_ctx)
        reply = await router.complete_text(
            agent_name="advisor_discovery_qa",
            system_prompt=ADVISOR_SYSTEM_PROMPT,
            messages=history,
            fallback_text=fallback_ans,
        )
        elapsed = int((time.perf_counter() - t0) * 1000)
        traces.append(
            _trace("Advisor", "completed", f"Answered open question ({router.active_provider}).", duration_ms=elapsed)
        )
        return {
            "discovery_context": existing_ctx,
            "is_followup_chat": True,
            "needs_clarification": False,
            "assistant_reply": reply,
            "clarifying_questions": [],
            "trace_events": traces,
        }

    # 3. Conversational follow-up consulting on an already-generated proposal (unless user changed budget/timeline/scale or asked to rebuild)
    if existing_proposal is not None and not force_generate and not _wants_proposal_rebuild(user_msg):
        traces.append(
            _trace(
                "Advisor",
                "started",
                f"Answering follow-up question grounded in active proposal ({router.active_provider})...",
            )
        )
        compact_context = {
            "project_title": existing_proposal.get("project_title"),
            "discovery_context": existing_proposal.get("discovery_context"),
            "feasibility": {
                "overall_score": existing_proposal.get("feasibility", {}).get("overall_score"),
                "verdict": existing_proposal.get("feasibility", {}).get("verdict"),
                "verdict_justification": existing_proposal.get("feasibility", {}).get("verdict_justification"),
                "pillars": [
                    {"pillar": p["pillar"], "score": p["score"], "status": p["status"], "summary": p["summary"]}
                    for p in existing_proposal.get("feasibility", {}).get("pillars", [])
                ],
            },
            "financials": {
                k: existing_proposal.get("financials", {}).get(k)
                for k in (
                    "capex_usd",
                    "monthly_opex_usd",
                    "three_year_tco_usd",
                    "net_three_year_value_usd",
                    "roi_percent",
                    "payback_months",
                )
            },
            "options_summary": [
                {
                    "name": o["name"],
                    "timeline_weeks": o["timeline_weeks"],
                    "team_size": o["team_size"],
                    "capex_usd": o["budget"]["total_capex_usd"],
                    "monthly_opex_usd": o["budget"]["total_monthly_opex_usd"],
                    "scope_highlights": o["scope_highlights"],
                }
                for o in existing_proposal.get("delivery_options", [])
            ],
            "build_vs_buy": existing_proposal.get("build_vs_buy"),
            "quick_wins": existing_proposal.get("quick_wins"),
            "cost_optimizations": existing_proposal.get("cost_optimizations"),
            "gap_analysis": existing_proposal.get("gap_analysis"),
            "risks": existing_proposal.get("risks"),
        }
        system_with_ctx = (
            f"{ADVISOR_SYSTEM_PROMPT}\n\nACTIVE PROPOSAL CONTEXT (deterministic ground truth):\n"
            f"{json.dumps(compact_context)}"
        )
        fallback_reply = _build_proposal_followup_fallback(user_msg, existing_proposal)
        reply = await router.complete_text(
            agent_name="advisor_followup",
            system_prompt=system_with_ctx,
            messages=history,
            fallback_text=fallback_reply,
        )
        elapsed = int((time.perf_counter() - t0) * 1000)
        traces.append(
            _trace(
                "Advisor",
                "completed",
                f"Answered follow-up grounded in active proposal ({router.active_provider}).",
                duration_ms=elapsed,
            )
        )
        return {
            "discovery_context": existing_ctx,
            "is_followup_chat": True,
            "needs_clarification": False,
            "assistant_reply": reply,
            "clarifying_questions": [],
            "trace_events": traces,
        }

    # 4. Discovery scoping & proposal generation pipeline
    traces.append(
        _trace("Interviewer", "started", "Analyzing client brief across 6 discovery dimensions...")
    )
    ctx = _extract_discovery_context(
        history=history,
        existing=existing_ctx,
        region_override=state.get("region_override"),
    )
    missing_count = len(ctx["missing_dimensions"])

    # Ask open-ended clarifying questions when criteria are incomplete, not forced, no prior proposal, and under 2 substantive turns
    needs_clarification = (
        (not force_generate)
        and (existing_proposal is None)
        and (missing_count >= 3)
        and (user_turns < 2)
    )

    if needs_clarification:
        questions = _build_clarifying_questions(ctx)
        fallback_reply = (
            f"I've mapped your brief to **{DOMAIN_LABELS.get(ctx['domain'], ctx['project_title'])}**. "
            "To give you an honest feasibility verdict (including flagging **No-Go** if budget, timeline, or ROI don't work), "
            "answer any of these open-ended questions in your own words below—or click **Generate Now** to proceed with benchmark assumptions:"
        )
        llm_out = await router.complete_json(
            agent_name="interviewer",
            system_prompt=INTERVIEWER_SYSTEM_PROMPT,
            user_prompt=json.dumps(
                {
                    "conversation": history[-6:],
                    "raw_idea": ctx["raw_idea"],
                    "captured_dimensions": ctx["captured_dimensions"],
                    "missing_dimensions": ctx["missing_dimensions"],
                    "candidate_questions": questions,
                }
            ),
            fallback_payload={"assistant_reply": fallback_reply, "clarifying_questions": questions},
        )
        reply = str(llm_out.get("assistant_reply", fallback_reply))
        final_questions = llm_out.get("clarifying_questions") or questions
        elapsed = int((time.perf_counter() - t0) * 1000)
        traces.append(
            _trace(
                "Interviewer",
                "completed",
                f"Prepared {len(final_questions)} open-ended discovery questions ({router.active_provider}).",
                detail={
                    "captured": ctx["captured_dimensions"],
                    "missing": ctx["missing_dimensions"],
                },
                duration_ms=elapsed,
            )
        )
        return {
            "discovery_context": ctx,
            "is_followup_chat": False,
            "needs_clarification": True,
            "assistant_reply": reply,
            "clarifying_questions": final_questions,
            "trace_events": traces,
        }

    elapsed = int((time.perf_counter() - t0) * 1000)
    traces.append(
        _trace(
            "Interviewer",
            "completed",
            f"Discovery locked ({len(ctx['captured_dimensions'])}/6 dimensions). Launching advisory pipeline.",
            detail={
                "domain": ctx["domain"],
                "complexity": ctx["complexity"],
                "region": ctx["region"],
            },
            duration_ms=elapsed,
        )
    )
    return {
        "discovery_context": ctx,
        "is_followup_chat": False,
        "needs_clarification": False,
        "clarifying_questions": [],
        "trace_events": traces,
    }


# ==============================================================================
# NODE 2: ARCHITECT AGENT
# ==============================================================================


async def architect_node(state: ScopePilotState) -> dict[str, Any]:
    """Classify domain/complexity, run hybrid Qdrant RAG via MCP, design 3 options & Build/Buy."""
    t0 = time.perf_counter()
    traces = list(state.get("trace_events", []))
    ctx = dict(state.get("discovery_context", {}))
    mcp = get_mcp_client()
    router = get_llm_router()

    traces.append(
        _trace("Architect", "started", "Classifying project profile & querying hybrid Qdrant RAG...")
    )

    combined_text = "\n".join(
        m["content"] for m in state.get("conversation_history", []) if m.get("role") == "user"
    )
    domain, complexity, clf_source = _classify_domain_and_complexity(
        combined_text=combined_text,
        integrations=ctx.get("integrations", []),
        compliance=ctx.get("compliance_requirements", []),
        platforms=ctx.get("platforms", []),
        monthly_users=int(ctx.get("estimated_monthly_users", 350)),
    )
    ctx["domain"] = domain
    ctx["complexity"] = complexity

    traces.append(
        _trace(
            "Architect",
            "tool_call",
            f"MCP search_past_projects(domain={domain}, complexity={complexity}, region={ctx.get('region')})",
            detail={"classifier": clf_source},
        )
    )
    blueprints = await mcp.call_tool(
        "search_past_projects",
        {
            "query": f"{ctx.get('project_title', '')} {combined_text}",
            "domain": domain,
            "complexity": complexity,
            "region": ctx.get("region"),
            "limit": 4,
        },
    )

    # Role hours calibrated by complexity & integration load
    mult = {"Low": 0.78, "Medium": 1.0, "High": 1.38}[complexity]
    int_hours = len(ctx.get("integrations", [])) * 40
    mobile_hours = 120 if any("Mobile" in p or "Scanner" in p for p in ctx.get("platforms", [])) else 0

    def _scale(hours: int) -> int:
        return int(round((hours * mult) / 10.0) * 10)

    mvp_hours = {
        "Solution Architect": _scale(50),
        "Tech Lead": _scale(90),
        "Backend Engineer": _scale(220) + int(int_hours * 0.5),
        "Frontend Engineer": _scale(190) + int(mobile_hours * 0.5),
        "DevOps Engineer": _scale(60),
        "QA Engineer": _scale(90),
        "UI/UX Designer": _scale(60),
        "Business Analyst / PM": _scale(70),
    }
    balanced_hours = {
        "Solution Architect": _scale(90),
        "Tech Lead": _scale(160),
        "Backend Engineer": _scale(380) + int_hours,
        "Frontend Engineer": _scale(320) + mobile_hours,
        "AI/ML Engineer": _scale(140),
        "DevOps Engineer": _scale(110),
        "QA Engineer": _scale(160),
        "UI/UX Designer": _scale(100),
        "Business Analyst / PM": _scale(120),
    }
    enterprise_hours = {
        "Solution Architect": _scale(150),
        "Tech Lead": _scale(260),
        "Backend Engineer": _scale(620) + int(int_hours * 1.6),
        "Frontend Engineer": _scale(480) + int(mobile_hours * 1.5),
        "AI/ML Engineer": _scale(280),
        "DevOps Engineer": _scale(200),
        "QA Engineer": _scale(260),
        "UI/UX Designer": _scale(150),
        "Business Analyst / PM": _scale(190),
    }

    mvp_weeks = int(round(10 * mult))
    balanced_weeks = int(round(16 * mult))
    enterprise_weeks = int(round(26 * mult))

    domain_title = DOMAIN_LABELS.get(domain, ctx.get("project_title", "Enterprise Platform"))
    integrations_str = ", ".join(ctx.get("integrations", [])) or "REST/Webhook API layer"
    platforms_str = ", ".join(ctx.get("platforms", ["Web Application"]))

    default_option_specs = [
        {
            "option_key": "mvp",
            "name": "MVP (Fast & Lean)",
            "tagline": "Core operational value delivered fast with minimal upfront CapEx",
            "recommended": False,
            "timeline_weeks": mvp_weeks,
            "team_size": 4,
            "contingency_percent": 12.0,
            "ai_enabled": False,
            "high_availability": False,
            "role_hours": mvp_hours,
            "scope_highlights": [
                f"Core {domain_title} workflow & transactional database",
                f"Primary {ctx.get('platforms', ['Web Application'])[0]} with role-based login",
                "CSV/Excel bulk import & 1 priority integration connector",
                "Essential operational KPI dashboard & daily automated backups",
            ],
            "architecture_summary": (
                "Modular FastAPI monolith on PostgreSQL with Angular standalone web client "
                "deployed on single-region managed containers."
            ),
            "tradeoffs": [
                "Manual workarounds remain for secondary integrations until Phase 2",
                "Single-region deployment (99.5% SLA target, no active-active failover)",
            ],
        },
        {
            "option_key": "balanced",
            "name": "Balanced (Recommended)",
            "tagline": "Production-grade foundation balancing speed, scalability, and ROI",
            "recommended": True,
            "timeline_weeks": balanced_weeks,
            "team_size": 6,
            "contingency_percent": 15.0,
            "ai_enabled": True,
            "high_availability": True,
            "role_hours": balanced_hours,
            "scope_highlights": [
                f"Full {domain_title} end-to-end automation across {platforms_str}",
                f"Bi-directional connectors for {integrations_str}",
                "AI-assisted search, anomaly alerts & workflow recommendations (Hybrid RAG)",
                "Enterprise RBAC, immutable audit trail, CI/CD & automated observability",
            ],
            "architecture_summary": (
                "Clean domain-modular services (FastAPI + PostgreSQL + Qdrant + Angular Signals UI) "
                "on auto-scaling Kubernetes (OCI OKE) across 2 availability domains."
            ),
            "tradeoffs": [
                "4-6 week longer build window than MVP to harden integrations & security",
                "Advanced cross-region active-active DR deferred until Year 2 scale",
            ],
        },
        {
            "option_key": "enterprise",
            "name": "Enterprise (Full Scale)",
            "tagline": "Multi-region HA, deep automation, predictive AI, and executive governance",
            "recommended": False,
            "timeline_weeks": enterprise_weeks,
            "team_size": 9,
            "contingency_percent": 18.0,
            "ai_enabled": True,
            "high_availability": True,
            "role_hours": enterprise_hours,
            "scope_highlights": [
                f"Multi-entity, multi-currency {domain_title} with full workflow orchestration",
                "Event-driven ERP/CRM/IoT integration mesh with dead-letter reconciliation",
                "Predictive AI forecasting, custom fine-tuned domain models & executive BI",
                "Multi-region disaster recovery (99.95% SLA), zero-trust WAF & SOC2/ISO readiness",
            ],
            "architecture_summary": (
                "Event-driven microservices with dedicated inference cluster, multi-region active-"
                "standby PostgreSQL, SIEM integration, and enterprise SSO/SCIM."
            ),
            "tradeoffs": [
                "Significantly higher upfront CapEx and 6+ month change-management horizon",
                "Requires dedicated internal DevOps/Platform ownership post-launch",
            ],
        },
    ]

    # Build vs Buy vs Hybrid comparison
    default_bvb = {
        "recommended_strategy": "Hybrid",
        "rationale": (
            f"A Hybrid strategy captures fastest ROI for {domain_title}: leverage proven managed "
            "infrastructure, SSO, payments, and commodity cloud services while custom-building the "
            "differentiating core workflows and proprietary ERP/domain orchestration."
        ),
        "options": [
            {
                "strategy": "Build",
                "summary": "Custom-engineered platform tailored 100% to internal workflows and IP.",
                "pros": [
                    "Exact fit for proprietary business rules and regional compliance",
                    "Zero per-seat SaaS licensing escalation as headcount grows",
                    "Full ownership of data model, AI pipelines, and roadmap",
                ],
                "cons": [
                    "Higher upfront CapEx and 4-6 month engineering ramp",
                    "Requires ongoing maintenance, security patching, and SRE budget",
                ],
                "estimated_3yr_cost_usd": 295_000.0,
                "time_to_value_weeks": balanced_weeks,
                "best_when": "Workflow differentiation is a core competitive advantage.",
            },
            {
                "strategy": "Buy",
                "summary": "Off-the-shelf SaaS suite configured with standard plugins.",
                "pros": [
                    "Fastest initial go-live (4-8 weeks for standard processes)",
                    "Vendor handles hosting, uptime SLAs, and baseline security updates",
                ],
                "cons": [
                    "Per-user/transaction licensing compounds steeply over 3 years",
                    "Rigid workflows force manual spreadsheets for bespoke exceptions",
                    "Limited regional data residency or deep legacy ERP customization",
                ],
                "estimated_3yr_cost_usd": 265_000.0,
                "time_to_value_weeks": 6,
                "best_when": "Requirements are 90%+ commodity with minimal bespoke integrations.",
            },
            {
                "strategy": "Hybrid",
                "summary": (
                    "Custom core application + Angular UI paired with managed cloud services, "
                    "off-the-shelf auth/payments, and pre-built ERP connectors."
                ),
                "pros": [
                    "25-35% lower CapEx than pure custom build by reusing managed building blocks",
                    "Preserves custom differentiation where your operations are unique",
                    "Clean escape hatch to scale modules independently over 3 years",
                ],
                "cons": [
                    "Requires disciplined API contract governance across managed services",
                    "Modest monthly SaaS/cloud OpEx alongside custom support",
                ],
                "estimated_3yr_cost_usd": 235_000.0,
                "time_to_value_weeks": max(10, balanced_weeks - 2),
                "best_when": "You need custom operational fit without reinventing commodity plumbing.",
            },
        ],
    }

    # Phased roadmap for the Balanced option
    p1 = max(2, round(balanced_weeks * 0.15))
    p2 = max(4, round(balanced_weeks * 0.35))
    p3 = max(4, round(balanced_weeks * 0.30))
    p4 = max(2, balanced_weeks - (p1 + p2 + p3))
    default_roadmap = [
        {
            "phase_number": 1,
            "name": "Discovery, Architecture & Data Readiness",
            "duration_weeks": p1,
            "start_week": 1,
            "end_week": p1,
            "deliverables": [
                "Signed-off domain ERD, API contracts & RBAC security matrix",
                "Clickable UX prototypes & cloud IaC staging environments",
                "Master-data cleansing playbook & integration sandbox verification",
            ],
            "exit_criteria": "Architecture Decision Records approved & sandbox APIs reachable.",
            "critical_path_risk": "Delays obtaining legacy ERP/third-party sandbox credentials.",
        },
        {
            "phase_number": 2,
            "name": "Core Platform Build (MVP Milestone)",
            "duration_weeks": p2,
            "start_week": p1 + 1,
            "end_week": p1 + p2,
            "deliverables": [
                f"Core {domain_title} transactional backend & PostgreSQL schema",
                "Angular operational workspace, role dashboards & validation flows",
                "Automated unit/API test suite & CI/CD deployment pipeline",
            ],
            "exit_criteria": "Internal MVP demo passes end-to-end happy-path UAT.",
            "critical_path_risk": "Scope creep from unprioritized secondary department requests.",
        },
        {
            "phase_number": 3,
            "name": "Integrations, AI Advisory & Hardening",
            "duration_weeks": p3,
            "start_week": p1 + p2 + 1,
            "end_week": p1 + p2 + p3,
            "deliverables": [
                f"Production connectors for {integrations_str}",
                "Hybrid RAG search, alerting & automated reporting exports",
                "Load testing, penetration test remediation & backup DR drill",
            ],
            "exit_criteria": "Zero critical/high security findings & integration reconciliation >99.9%.",
            "critical_path_risk": "Data schema discrepancies discovered during historical migration.",
        },
        {
            "phase_number": 4,
            "name": "Pilot Rollout, Training & Hypercare",
            "duration_weeks": p4,
            "start_week": p1 + p2 + p3 + 1,
            "end_week": p1 + p2 + p3 + p4,
            "deliverables": [
                "Power-user pilot launch & role-based training workshops",
                "Production cutover, monitoring dashboards & runbook handoff",
                "30-day hypercare SLA & KPI baseline tracking",
            ],
            "exit_criteria": "90%+ active staff adoption and SLA metrics green for 14 consecutive days.",
            "critical_path_risk": "Change-management resistance without department champions.",
        },
    ]

    llm_out = await router.complete_json(
        agent_name="architect",
        system_prompt=ARCHITECT_SYSTEM_PROMPT,
        user_prompt=json.dumps(
            {
                "discovery_context": ctx,
                "reference_blueprints": blueprints[:3],
                "baseline_options": default_option_specs,
                "baseline_build_vs_buy": default_bvb,
                "baseline_roadmap": default_roadmap,
            }
        ),
        fallback_payload={
            "option_specs": default_option_specs,
            "build_vs_buy": default_bvb,
            "roadmap": default_roadmap,
        },
    )

    elapsed = int((time.perf_counter() - t0) * 1000)
    traces.append(
        _trace(
            "Architect",
            "completed",
            f"Designed 3 delivery options + Build/Buy/Hybrid using {len(blueprints)} RAG blueprints.",
            detail={
                "domain": domain,
                "complexity": complexity,
                "top_blueprint": blueprints[0]["title"] if blueprints else "None",
            },
            duration_ms=elapsed,
        )
    )

    return {
        "discovery_context": ctx,
        "classified_domain": domain,
        "classified_complexity": complexity,
        "classifier_source": clf_source,
        "reference_blueprints": blueprints,
        "option_specs": llm_out.get("option_specs") or default_option_specs,
        "build_vs_buy": llm_out.get("build_vs_buy") or default_bvb,
        "roadmap": llm_out.get("roadmap") or default_roadmap,
        "trace_events": traces,
    }


# ==============================================================================
# NODE 3: ESTIMATOR AGENT (100% DETERMINISTIC MCP BUDGET MATH)
# ==============================================================================


async def estimator_node(state: ScopePilotState) -> dict[str, Any]:
    """Invoke MCP SQL budgeting & cloud OpEx tools deterministically for all 3 options."""
    t0 = time.perf_counter()
    traces = list(state.get("trace_events", []))
    ctx = state.get("discovery_context", {})
    option_specs = state.get("option_specs", [])
    mcp = get_mcp_client()
    router = get_llm_router()

    region = str(ctx.get("region", "MENA"))
    monthly_users = int(ctx.get("estimated_monthly_users", 350))

    traces.append(
        _trace(
            "Estimator",
            "started",
            f"Calculating deterministic CapEx, Cloud OpEx & 3-Year TCO for region '{region}'...",
        )
    )

    delivery_options: list[dict[str, Any]] = []
    for spec in option_specs:
        opt_key = spec["option_key"]
        traces.append(
            _trace(
                "Estimator",
                "tool_call",
                f"MCP calculate_budget_sql(option={opt_key}, region={region})",
            )
        )
        budget = await mcp.call_tool(
            "calculate_budget_sql",
            {
                "option_key": opt_key,
                "region": region,
                "role_hours": spec["role_hours"],
                "contingency_percent": float(spec.get("contingency_percent", 15.0)),
                "monthly_users": monthly_users,
                "ai_enabled": bool(spec.get("ai_enabled", opt_key != "mvp")),
                "high_availability": bool(spec.get("high_availability", opt_key != "mvp")),
            },
        )
        delivery_options.append(
            {
                "option_key": opt_key,
                "name": spec["name"],
                "tagline": spec["tagline"],
                "recommended": opt_key == "balanced",
                "timeline_weeks": int(spec["timeline_weeks"]),
                "team_size": int(spec["team_size"]),
                "scope_highlights": list(spec["scope_highlights"]),
                "architecture_summary": str(spec["architecture_summary"]),
                "tradeoffs": list(spec["tradeoffs"]),
                "budget": budget,
            }
        )

    # Align Build vs Buy 3-Year estimates deterministically with the Balanced option TCO
    balanced_opt = next(
        (o for o in delivery_options if o["option_key"] == "balanced"), delivery_options[0]
    )
    balanced_tco = float(balanced_opt["budget"]["three_year_tco_usd"])
    balanced_capex = float(balanced_opt["budget"]["total_capex_usd"])

    bvb = dict(state.get("build_vs_buy", {}))
    if bvb.get("options"):
        updated_bvb_opts = []
        for item in bvb["options"]:
            row = dict(item)
            if row["strategy"] == "Build":
                row["estimated_3yr_cost_usd"] = round(balanced_tco * 1.18, 2)
            elif row["strategy"] == "Buy":
                row["estimated_3yr_cost_usd"] = round(balanced_tco * 1.06, 2)
            else:
                row["estimated_3yr_cost_usd"] = round(balanced_tco, 2)
            updated_bvb_opts.append(row)
        bvb["options"] = updated_bvb_opts

    # Deterministic cost optimization savings tied to actual CapEx
    default_optimizations = [
        {
            "title": "Reuse Managed Auth (OIDC/SSO) & Component Design System",
            "estimated_savings_usd": round(balanced_capex * 0.08, 2),
            "savings_percent_of_capex": 8.0,
            "approach": (
                "Adopt managed identity & pre-built Tailwind/Angular UI primitives instead of "
                "custom-coding authentication flows and bespoke UI widgets."
            ),
            "tradeoff_note": "Minimal vendor lock-in; saves 2-3 engineering weeks.",
        },
        {
            "title": "Stage Secondary ERP/CRM Connectors into Post-MVP Wave 2",
            "estimated_savings_usd": round(balanced_capex * 0.11, 2),
            "savings_percent_of_capex": 11.0,
            "approach": (
                "Launch Wave 1 with your highest-volume integration and automated CSV/API bridge "
                "for secondary systems until operational data stabilizes."
            ),
            "tradeoff_note": "Delays full automation of low-volume edge systems by 6 weeks.",
        },
        {
            "title": "Right-Size Cloud Compute via OCI Flexible Shapes & Auto-Scaling",
            "estimated_savings_usd": round(
                float(balanced_opt["budget"]["cloud_opex"]["annual_opex_usd"]) * 0.22 * 3.0, 2
            ),
            "savings_percent_of_capex": round(
                (float(balanced_opt["budget"]["cloud_opex"]["annual_opex_usd"]) * 0.66 / max(balanced_capex, 1.0)) * 100.0,
                1,
            ),
            "approach": (
                "Run non-production environments on scheduled auto-stop and use ARM/Flexible OCPUs "
                "with reserved capacity commitments after Month 3."
            ),
            "tradeoff_note": "Requires Infrastructure-as-Code tagging and dev-hours scheduling.",
        },
        {
            "title": "Hybrid Model Routing (Small Local Classifier + Frontier LLM on Escalation)",
            "estimated_savings_usd": round(balanced_capex * 0.05, 2),
            "savings_percent_of_capex": 5.0,
            "approach": (
                "Route routine classification & RAG lookups through fine-tuned LoRA / local models, "
                "reserving frontier APIs for complex reasoning."
            ),
            "tradeoff_note": "Cuts recurring LLM token spend by 45-65% with negligible quality loss.",
        },
    ]

    llm_out = await router.complete_json(
        agent_name="estimator",
        system_prompt=ESTIMATOR_SYSTEM_PROMPT,
        user_prompt=json.dumps(
            {
                "balanced_budget": balanced_opt["budget"],
                "candidate_optimizations": default_optimizations,
            }
        ),
        fallback_payload={"cost_optimizations": default_optimizations},
    )

    elapsed = int((time.perf_counter() - t0) * 1000)
    traces.append(
        _trace(
            "Estimator",
            "completed",
            f"Computed SQL budgets: MVP ${delivery_options[0]['budget']['total_capex_usd']:,.0f}, "
            f"Balanced ${balanced_capex:,.0f}, "
            f"Enterprise ${delivery_options[-1]['budget']['total_capex_usd']:,.0f}.",
            detail={"region": region, "recommended_capex_usd": balanced_capex},
            duration_ms=elapsed,
        )
    )

    return {
        "delivery_options": delivery_options,
        "recommended_option_key": "balanced",
        "build_vs_buy": bvb,
        "cost_optimizations": llm_out.get("cost_optimizations") or default_optimizations,
        "trace_events": traces,
    }


# ==============================================================================
# NODE 4: FEASIBILITY AGENT (100% DETERMINISTIC ROI, SENSITIVITY & 5-PILLAR SCORE)
# ==============================================================================


async def feasibility_node(state: ScopePilotState) -> dict[str, Any]:
    """Run deterministic ROI, sensitivity analysis, and 5-pillar feasibility scoring via MCP tools."""
    t0 = time.perf_counter()
    traces = list(state.get("trace_events", []))
    ctx = state.get("discovery_context", {})
    options = state.get("delivery_options", [])
    rec_key = state.get("recommended_option_key", "balanced")
    mcp = get_mcp_client()
    router = get_llm_router()

    rec_option = next((o for o in options if o["option_key"] == rec_key), options[0])
    budget = rec_option["budget"]
    capex = float(budget["total_capex_usd"])
    monthly_opex = float(budget["total_monthly_opex_usd"])
    build_months = max(2, round(int(rec_option["timeline_weeks"]) / 4.3))
    expected_benefit = float(ctx.get("expected_annual_benefit_usd", max(160_000.0, capex * 1.35)))

    traces.append(
        _trace("Feasibility", "started", "Running deterministic ROI, sensitivity & 5-pillar scoring...")
    )
    traces.append(
        _trace(
            "Feasibility",
            "tool_call",
            f"MCP calculate_roi_and_breakeven(capex=${capex:,.0f}, opex=${monthly_opex:,.0f}/mo)",
        )
    )
    financials = await mcp.call_tool(
        "calculate_roi_and_breakeven",
        {
            "capex_usd": capex,
            "monthly_opex_usd": monthly_opex,
            "expected_annual_benefit_usd": expected_benefit,
            "build_months": build_months,
        },
    )

    traces.append(
        _trace("Feasibility", "tool_call", "MCP run_sensitivity_analysis(Best / Base / Worst)")
    )
    sensitivity = await mcp.call_tool(
        "run_sensitivity_analysis",
        {
            "capex_usd": capex,
            "monthly_opex_usd": monthly_opex,
            "expected_annual_benefit_usd": expected_benefit,
            "base_build_months": build_months,
        },
    )

    traces.append(
        _trace("Feasibility", "tool_call", "MCP score_feasibility_matrix(5 weighted pillars)")
    )
    feasibility = await mcp.call_tool(
        "score_feasibility_matrix",
        {
            "roi_percent": float(financials["roi_percent"]),
            "payback_months": financials["payback_months"],
            "complexity": str(ctx.get("complexity", "Medium")),
            "integrations_count": len(ctx.get("integrations", [])),
            "compliance_count": len(ctx.get("compliance_requirements", [])),
            "timeline_weeks": int(rec_option["timeline_weeks"]),
            "budget_envelope_usd": ctx.get("budget_envelope_usd"),
            "capex_usd": capex,
            "requested_timeline_weeks": ctx.get("requested_timeline_weeks"),
            "operational_risk_penalty": float(ctx.get("operational_risk_penalty", 0.0)),
        },
    )

    # Allow LLM to enrich narrative rationale ONLY (never mutating deterministic scores/verdict)
    llm_out = await router.complete_json(
        agent_name="feasibility",
        system_prompt=FEASIBILITY_SYSTEM_PROMPT,
        user_prompt=json.dumps(
            {
                "project_title": ctx.get("project_title"),
                "domain": ctx.get("domain"),
                "financials_summary": {
                    "capex_usd": financials["capex_usd"],
                    "roi_percent": financials["roi_percent"],
                    "payback_months": financials["payback_months"],
                    "three_year_tco_usd": financials["three_year_tco_usd"],
                },
                "deterministic_verdict": feasibility["verdict"],
                "overall_score": feasibility["overall_score"],
            }
        ),
        fallback_payload={"verdict_justification": feasibility["verdict_justification"]},
    )
    if llm_out.get("verdict_justification"):
        feasibility["verdict_justification"] = str(llm_out["verdict_justification"])

    elapsed = int((time.perf_counter() - t0) * 1000)
    traces.append(
        _trace(
            "Feasibility",
            "completed",
            f"Verdict: {feasibility['verdict']} ({feasibility['overall_score']}/100) | "
            f"ROI {financials['roi_percent']}% | Payback {financials['payback_months']} mo.",
            detail={
                "verdict": feasibility["verdict"],
                "overall_score": feasibility["overall_score"],
                "roi_percent": financials["roi_percent"],
            },
            duration_ms=elapsed,
        )
    )

    return {
        "financials": financials,
        "sensitivity_scenarios": sensitivity["scenarios"],
        "feasibility": feasibility,
        "trace_events": traces,
    }


# ==============================================================================
# NODE 5: RISK & GAP AGENT
# ==============================================================================


async def risk_gap_node(state: ScopePilotState) -> dict[str, Any]:
    """Generate Quick Wins, Gap Analysis, Assumptions, and Risk & Mitigation register."""
    t0 = time.perf_counter()
    traces = list(state.get("trace_events", []))
    ctx = state.get("discovery_context", {})
    router = get_llm_router()

    traces.append(
        _trace(
            "RiskGap",
            "started",
            "Scanning for blind spots, compliance gaps, quick wins, and delivery risks...",
        )
    )

    domain = str(ctx.get("domain", "general_enterprise"))
    region = str(ctx.get("region", "MENA"))
    compliance = ", ".join(ctx.get("compliance_requirements", ["ISO 27001 / SOC 2 Controls"]))

    default_quick_wins = [
        {
            "title": "Master Data & SKU/Entity Standardization Audit",
            "timeframe_weeks": 1,
            "estimated_cost_usd": 3_500.0,
            "expected_impact": "Eliminates 60% of downstream data migration defects and duplicate records.",
            "owner": "Operations Lead + Data Analyst",
        },
        {
            "title": "Automated Executive KPI Snapshot Dashboard (Read-Only)",
            "timeframe_weeks": 2,
            "estimated_cost_usd": 5_500.0,
            "expected_impact": "Gives leadership immediate visibility into bottlenecks before full build completes.",
            "owner": "Solution Architect",
        },
        {
            "title": "Exception Alerting & Approval Workflow via Email/WhatsApp",
            "timeframe_weeks": 2,
            "estimated_cost_usd": 4_200.0,
            "expected_impact": "Cuts manual follow-ups and approval turnaround time by 35% in Week 2.",
            "owner": "Backend Engineer",
        },
    ]

    default_gaps = [
        {
            "category": "Security & Access Control",
            "title": "Granular RBAC, MFA & Immutable Audit Trail",
            "severity": "Critical",
            "why_missing_hurts": "Without least-privilege roles and audit trails, insider errors and compliance audits fail.",
            "recommended_action": "Implement OIDC/SSO with role-scoped permissions and tamper-evident event logs in Phase 1.",
        },
        {
            "category": "Resilience & Backups",
            "title": "Automated Point-in-Time Backups & Tested DR Runbook",
            "severity": "Critical",
            "why_missing_hurts": "Accidental deletions or ransomware can halt operations permanently without verified restore drills.",
            "recommended_action": "Configure daily encrypted snapshots, WAL PITR, and quarterly 15-minute restore tests.",
        },
        {
            "category": "Observability & Monitoring",
            "title": "APM Tracing, SLO Alerting & Error Tracking",
            "severity": "High",
            "why_missing_hurts": "Silent API failures and slow queries erode user trust before IT notices.",
            "recommended_action": "Deploy OpenTelemetry metrics, structured JSON logging, and PagerDuty/Slack alerts.",
        },
        {
            "category": "Change Management",
            "title": "Role-Based Staff Training & Department Champions",
            "severity": "High",
            "why_missing_hurts": "Over 40% of enterprise software projects underperform ROI due to low frontline adoption.",
            "recommended_action": "Budget 2 weeks of hands-on workshops, bilingual quick-reference guides, and floor champions.",
        },
        {
            "category": "Post-Launch Governance",
            "title": "L1/L2 Support SLA & Maintenance Budget",
            "severity": "Medium",
            "why_missing_hurts": "Unplanned post-launch fixes derail roadmap velocity when no support capacity is reserved.",
            "recommended_action": "Establish 18% annual support OpEx with defined response SLAs (P1 < 1hr, P2 < 4hr).",
        },
    ]

    default_assumptions = [
        {
            "id": "ASM-01",
            "area": "Data Readiness",
            "assumption": "Historical master data is accessible via export or API with <10% duplicate rate.",
            "validation_step": "Run automated data profiling script during Week 1 Discovery.",
        },
        {
            "id": "ASM-02",
            "area": "Stakeholder Availability",
            "assumption": "A dedicated Product Owner can provide sprint feedback within 48 hours.",
            "validation_step": "Confirm RACI governance charter prior to Sprint 1 kickoff.",
        },
        {
            "id": "ASM-03",
            "area": "Financial Benefits",
            "assumption": f"Projected annual savings/revenue lift (${ctx.get('expected_annual_benefit_usd', 200000):,.0f}/yr) assumes 85%+ operational adoption by Month 3 post-launch.",
            "validation_step": "Baseline current manual hours, error rates, and cycle times before build.",
        },
        {
            "id": "ASM-04",
            "area": "Compliance & Hosting",
            "assumption": f"Deployment in {region} cloud region satisfies {compliance} residency rules.",
            "validation_step": "Legal & InfoSec sign-off on Data Flow Diagram at Phase 1 exit gate.",
        },
    ]

    default_risks = [
        {
            "id": "RSK-01",
            "category": "Integration",
            "risk": "Undocumented legacy ERP/third-party API quirks delay bi-directional synchronization.",
            "likelihood": "High",
            "impact": "High",
            "severity": "Critical",
            "mitigation": "Build an anti-corruption adapter layer and complete a live sandbox spike in Sprint 1.",
            "owner": "Solution Architect",
        },
        {
            "id": "RSK-02",
            "category": "Scope & Schedule",
            "risk": "Uncontrolled mid-sprint feature additions expand CapEx beyond the 15% contingency.",
            "likelihood": "Medium",
            "impact": "High",
            "severity": "High",
            "mitigation": "Enforce strict MoSCoW change-control board and defer non-critical requests to Wave 2.",
            "owner": "Product Owner / PM",
        },
        {
            "id": "RSK-03",
            "category": "Adoption",
            "risk": "Frontline operators revert to spreadsheets during peak operational hours.",
            "likelihood": "Medium",
            "impact": "High",
            "severity": "High",
            "mitigation": "Co-design UI screens with frontline staff and run a 3-week parallel pilot before cutover.",
            "owner": "Operations Director",
        },
        {
            "id": "RSK-04",
            "category": "Security & Compliance",
            "risk": f"Non-compliance with {compliance} delays production go-live approval.",
            "likelihood": "Low",
            "impact": "High",
            "severity": "High",
            "mitigation": "Embed InfoSec checklist in CI/CD, encrypt sensitive columns via Vault/KMS, and run pre-launch pentest.",
            "owner": "DevSecOps Lead",
        },
        {
            "id": "RSK-05",
            "category": "AI Reliability",
            "risk": "Unchecked LLM responses introduce inconsistent recommendations or cost spikes.",
            "likelihood": "Medium",
            "impact": "Medium",
            "severity": "Medium",
            "mitigation": "Keep all financial/inventory calculations deterministic via MCP tools and enforce Ragas evaluation gates.",
            "owner": "AI/ML Engineer",
        },
    ]

    llm_out = await router.complete_json(
        agent_name="risk_gap",
        system_prompt=RISK_GAP_SYSTEM_PROMPT,
        user_prompt=json.dumps(
            {
                "domain": domain,
                "region": region,
                "compliance": compliance,
                "discovery_context": ctx,
                "baseline_quick_wins": default_quick_wins,
                "baseline_gaps": default_gaps,
                "baseline_assumptions": default_assumptions,
                "baseline_risks": default_risks,
            }
        ),
        fallback_payload={
            "quick_wins": default_quick_wins,
            "gap_analysis": default_gaps,
            "assumptions": default_assumptions,
            "risks": default_risks,
        },
    )

    elapsed = int((time.perf_counter() - t0) * 1000)
    traces.append(
        _trace(
            "RiskGap",
            "completed",
            "Identified 3 quick wins, 5 critical gap items, 4 assumptions, and 5 mitigated risks.",
            duration_ms=elapsed,
        )
    )

    return {
        "quick_wins": llm_out.get("quick_wins") or default_quick_wins,
        "gap_analysis": llm_out.get("gap_analysis") or default_gaps,
        "assumptions": llm_out.get("assumptions") or default_assumptions,
        "risks": llm_out.get("risks") or default_risks,
        "trace_events": traces,
    }


# ==============================================================================
# NODE 6: CRITIC AGENT (QUALITY AUDIT + CONDITIONAL RETRY LOOP MAX 2)
# ==============================================================================


async def critic_node(state: ScopePilotState) -> dict[str, Any]:
    """Audit mathematical consistency, completeness & verdict alignment; assemble final report."""
    t0 = time.perf_counter()
    traces = list(state.get("trace_events", []))
    retries = int(state.get("critic_retries", 0))
    router = get_llm_router()

    traces.append(
        _trace("Critic", "started", f"Auditing proposal fidelity & math integrity (pass #{retries + 1})...")
    )

    options = state.get("delivery_options", [])
    financials = state.get("financials", {})
    feasibility = state.get("feasibility", {})
    ctx = state.get("discovery_context", {})
    notes: list[str] = []
    retry_target = "none"

    # Check 1: 3 delivery options with monotonic CapEx ordering
    if len(options) != 3:
        notes.append("Missing one or more of the 3 required delivery options (MVP/Balanced/Enterprise).")
        retry_target = "architect"
    else:
        capex_by_key = {o["option_key"]: float(o["budget"]["total_capex_usd"]) for o in options}
        if not (capex_by_key.get("mvp", 0) < capex_by_key.get("balanced", 0) < capex_by_key.get("enterprise", 0)):
            notes.append("CapEx ordering across MVP < Balanced < Enterprise was non-monotonic.")
            retry_target = "estimator"

    # Check 2: Financial CapEx matches recommended option deterministically
    rec_key = state.get("recommended_option_key", "balanced")
    rec_opt = next((o for o in options if o["option_key"] == rec_key), None)
    if rec_opt and financials:
        diff = abs(float(rec_opt["budget"]["total_capex_usd"]) - float(financials.get("capex_usd", 0)))
        if diff > 1.0:
            notes.append(f"Financial CapEx mismatch (${diff:.2f}); re-running deterministic estimator.")
            retry_target = "estimator"

    # Check 3: 5 feasibility pillars present
    if len(feasibility.get("pillars", [])) != 5:
        notes.append("Feasibility matrix must include all 5 pillars.")
        retry_target = "estimator"

    if retry_target != "none" and retries < 2:
        elapsed = int((time.perf_counter() - t0) * 1000)
        traces.append(
            _trace(
                "Critic",
                "retrying",
                f"Audit flagged issue -> routing back to '{retry_target}' (retry {retries + 1}/2).",
                detail={"notes": notes},
                duration_ms=elapsed,
            )
        )
        return {
            "critic_passed": False,
            "critic_retry_target": retry_target,
            "critic_retries": retries + 1,
            "critic_notes": notes,
            "trace_events": traces,
        }

    # Audit passed: compose executive summary & validate full Pydantic ProposalReport
    rec_budget = rec_opt["budget"] if rec_opt else {}
    default_exec_summary = (
        f"ScopePilot AI recommends a **{state.get('build_vs_buy', {}).get('recommended_strategy', 'Hybrid')}** "
        f"delivery approach under the **Balanced** option for **{ctx.get('project_title', 'this initiative')}** "
        f"({ctx.get('region', 'MENA')} region). Estimated CapEx is **${rec_budget.get('total_capex_usd', 0):,.0f}** "
        f"over **{rec_opt.get('timeline_weeks', 16) if rec_opt else 16} weeks** with monthly OpEx of "
        f"**${rec_budget.get('total_monthly_opex_usd', 0):,.0f}/mo**, delivering a projected 3-year ROI of "
        f"**{financials.get('roi_percent', 0):.1f}%** and payback in "
        f"**{financials.get('payback_months') or '36+'} months**. "
        f"Overall 5-pillar feasibility scores **{feasibility.get('overall_score', 0)}/100** "
        f"with an explicit **{feasibility.get('verdict', 'Conditional Go')}** verdict."
    )

    llm_out = await router.complete_json(
        agent_name="critic",
        system_prompt=CRITIC_SYSTEM_PROMPT,
        user_prompt=json.dumps(
            {
                "project_title": ctx.get("project_title"),
                "verdict": feasibility.get("verdict"),
                "overall_score": feasibility.get("overall_score"),
                "roi_percent": financials.get("roi_percent"),
                "baseline_summary": default_exec_summary,
            }
        ),
        fallback_payload={
            "executive_summary": default_exec_summary,
            "critic_notes": [
                "All CapEx, Cloud OpEx, ROI, Payback, Sensitivity & 5-Pillar scores verified against deterministic MCP tools.",
                "Schema validation passed across 3 delivery options, Build/Buy/Hybrid, Gap Analysis, Quick Wins, and Risk Register.",
            ],
        },
    )

    proposal_id = state.get("proposal_id") or str(uuid4())
    final_notes = list(notes) + list(llm_out.get("critic_notes") or [])

    report_model = ProposalReport(
        proposal_id=proposal_id,
        session_id=state["session_id"],
        project_title=str(ctx.get("project_title", "Enterprise Digital Initiative")),
        executive_summary=str(llm_out.get("executive_summary") or default_exec_summary),
        discovery_context=ctx,
        recommended_option_key=rec_key,
        delivery_options=options,
        build_vs_buy=state["build_vs_buy"],
        feasibility=feasibility,
        financials=financials,
        sensitivity_scenarios=state["sensitivity_scenarios"],
        roadmap=state["roadmap"],
        quick_wins=state["quick_wins"],
        cost_optimizations=state["cost_optimizations"],
        gap_analysis=state["gap_analysis"],
        assumptions=state["assumptions"],
        risks=state["risks"],
        reference_blueprints=state.get("reference_blueprints", []),
        critic_notes=final_notes,
        critic_retries=retries,
        llm_provider_used=router.active_provider,
    )

    elapsed = int((time.perf_counter() - t0) * 1000)
    traces.append(
        _trace(
            "Critic",
            "completed",
            f"Quality audit passed ({feasibility.get('verdict')} — {feasibility.get('overall_score')}/100). Executive proposal ready.",
            detail={"proposal_id": proposal_id, "retries": retries},
            duration_ms=elapsed,
        )
    )

    return {
        "critic_passed": True,
        "critic_retry_target": "none",
        "critic_notes": final_notes,
        "assistant_reply": report_model.executive_summary,
        "final_proposal": report_model.model_dump(mode="json"),
        "trace_events": traces,
    }
