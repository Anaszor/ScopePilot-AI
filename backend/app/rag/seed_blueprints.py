"""15 rich consulting & software project blueprints seeded into Qdrant for Agentic RAG."""

from typing import Any

BLUEPRINTS: list[dict[str, Any]] = [
    {
        "blueprint_id": "BP-001",
        "title": "Multi-Warehouse OMS & Inventory Visibility Platform",
        "domain": "logistics",
        "complexity": "Medium",
        "region": "MENA",
        "typical_duration_weeks": 18,
        "typical_budget_usd": 145_000,
        "key_architecture": [
            "Event-driven Order Management Service",
            "PostgreSQL transactional inventory ledger",
            "Barcode/RFID mobile scanner PWA",
            "ERP connector (SAP/Odoo/NetSuite)",
        ],
        "description": (
            "Unified warehouse management and B2B/B2C order fulfillment system tracking stock "
            "levels, pick-pack-ship workflows, carrier labels, reorder alerts, and ERP sync "
            "across regional distribution centers."
        ),
        "lessons_learned": (
            "Legacy ERP SKU normalization took 3 weeks longer than estimated; start with a "
            "canonical SKU master and dual-write reconciliation."
        ),
    },
    {
        "blueprint_id": "BP-002",
        "title": "Enterprise Cold-Chain & Fleet Telemetry Control Tower",
        "domain": "supply_chain",
        "complexity": "High",
        "region": "Western Europe",
        "typical_duration_weeks": 28,
        "typical_budget_usd": 310_000,
        "key_architecture": [
            "Kafka IoT ingestion pipeline",
            "TimescaleDB telemetry store",
            "Predictive ETA & route optimization microservice",
            "Real-time Angular operations command center",
        ],
        "description": (
            "End-to-end fleet GPS, temperature sensor monitoring, exception alerting, and "
            "automated customs documentation for cross-border logistics operators."
        ),
        "lessons_learned": (
            "Hardware vendor firmware variability required an adapter abstraction layer and "
            "offline buffering on edge gateways."
        ),
    },
    {
        "blueprint_id": "BP-003",
        "title": "Omnichannel B2B Wholesale & D2C Commerce Suite",
        "domain": "ecommerce",
        "complexity": "Medium",
        "region": "North America",
        "typical_duration_weeks": 20,
        "typical_budget_usd": 185_000,
        "key_architecture": [
            "Headless storefront + customer self-service portal",
            "Dynamic tiered pricing & contract catalog engine",
            "Stripe / regional payment gateway orchestration",
            "Search & personalization via vector + keyword index",
        ],
        "description": (
            "Modern e-commerce platform supporting B2B credit terms, bulk quoting, multi-currency "
            "checkout, loyalty, and automated invoice reconciliation."
        ),
        "lessons_learned": (
            "Hybrid approach pairing a headless commerce engine with custom B2B quoting cut "
            "time-to-market by 35%."
        ),
    },
    {
        "blueprint_id": "BP-004",
        "title": "Regulated Digital Wallet & Cross-Border Payments Core",
        "domain": "fintech",
        "complexity": "High",
        "region": "MENA",
        "typical_duration_weeks": 32,
        "typical_budget_usd": 420_000,
        "key_architecture": [
            "Double-entry immutable ledger on PostgreSQL",
            "KYC/AML screening & sanctions webhook orchestrator",
            "PCI-DSS tokenized card vault integration",
            "Real-time fraud scoring & audit trail",
        ],
        "description": (
            "Multi-currency digital wallet with merchant QR settlements, instant P2P transfers, "
            "automated AML compliance reporting, and central bank regulatory exports."
        ),
        "lessons_learned": (
            "Engaging compliance counsel in week 1 avoided 8 weeks of rework on data residency "
            "and KYC document retention."
        ),
    },
    {
        "blueprint_id": "BP-005",
        "title": "Multi-Clinic Patient Portal, EHR & Telemedicine Platform",
        "domain": "healthcare",
        "complexity": "High",
        "region": "North America",
        "typical_duration_weeks": 26,
        "typical_budget_usd": 295_000,
        "key_architecture": [
            "HL7 FHIR R4 interoperability API",
            "Encrypted PHI datastore with field-level KMS",
            "WebRTC video consultations & appointment scheduling",
            "Insurance eligibility & e-prescription bridge",
        ],
        "description": (
            "HIPAA-ready clinical workflow and patient portal covering online booking, intake "
            "forms, physician notes, lab results, billing, and follow-up telehealth visits."
        ),
        "lessons_learned": (
            "Clinician adoption hinges on sub-2-second chart load times and pre-populated "
            "specialty templates."
        ),
    },
    {
        "blueprint_id": "BP-006",
        "title": "Multi-Tenant B2B SaaS Subscription & Workflow Platform",
        "domain": "saas",
        "complexity": "Medium",
        "region": "North America",
        "typical_duration_weeks": 16,
        "typical_budget_usd": 160_000,
        "key_architecture": [
            "Row-level tenant isolation on PostgreSQL",
            "SSO/OIDC + granular RBAC policy engine",
            "Usage-based billing & Stripe webhooks",
            "Audit logging & self-serve admin console",
        ],
        "description": (
            "Cloud-native B2B SaaS application with organization workspaces, approval workflows, "
            "API keys, webhook delivery, and executive usage analytics."
        ),
        "lessons_learned": (
            "Building tenant isolation, billing entitlements, and RBAC in Phase 1 prevents costly "
            "refactoring when enterprise buyers arrive."
        ),
    },
    {
        "blueprint_id": "BP-007",
        "title": "Smart Factory MES & Predictive Maintenance Suite",
        "domain": "manufacturing",
        "complexity": "High",
        "region": "Western Europe",
        "typical_duration_weeks": 30,
        "typical_budget_usd": 360_000,
        "key_architecture": [
            "OPC-UA / MQTT shop-floor PLC collectors",
            "OEE real-time line dashboard",
            "Anomaly detection ML pipeline for vibration/thermal drift",
            "CMMS automated work-order dispatch",
        ],
        "description": (
            "Manufacturing execution and predictive maintenance system digitizing shift handovers, "
            "quality defect capture, spare-parts tracking, and unplanned downtime alerts."
        ),
        "lessons_learned": (
            "OT/IT firewall segmentation must be signed off with plant engineers before pilot "
            "sensor onboarding."
        ),
    },
    {
        "blueprint_id": "BP-008",
        "title": "Unified HRIS, Payroll & Talent Onboarding Portal",
        "domain": "hr_tech",
        "complexity": "Medium",
        "region": "MENA",
        "typical_duration_weeks": 16,
        "typical_budget_usd": 125_000,
        "key_architecture": [
            "Employee self-service web & mobile portal",
            "Country-specific payroll & social security rules engine",
            "Leave, shift rostering & biometric attendance sync",
            "Document e-signature & onboarding checklists",
        ],
        "description": (
            "End-to-end HR operations hub streamlining recruitment handoff, attendance, regional "
            "labor compliance, WPS payroll files, and performance appraisals."
        ),
        "lessons_learned": (
            "Keeping payroll calculation tables data-driven allowed HR admins to handle statutory "
            "tax updates without engineering deploys."
        ),
    },
    {
        "blueprint_id": "BP-009",
        "title": "AI-Assisted Enterprise LMS & Certification Academy",
        "domain": "edtech",
        "complexity": "Low",
        "region": "APAC",
        "typical_duration_weeks": 12,
        "typical_budget_usd": 82_000,
        "key_architecture": [
            "Video CDN streaming with adaptive bitrate",
            "SCORM / xAPI course player & adaptive quizzes",
            "AI tutor RAG over proprietary course material",
            "Verifiable digital certificates & progress analytics",
        ],
        "description": (
            "Interactive learning management platform for corporate training and professional "
            "certifications with cohort tracking, assessments, and manager reporting."
        ),
        "lessons_learned": (
            "Launching an MVP with existing PDF/video assets and AI search delivered immediate "
            "learner engagement in week 6."
        ),
    },
    {
        "blueprint_id": "BP-010",
        "title": "Property Management, Leasing & Tenant Ops Platform",
        "domain": "real_estate",
        "complexity": "Medium",
        "region": "MENA",
        "typical_duration_weeks": 16,
        "typical_budget_usd": 130_000,
        "key_architecture": [
            "Unit portfolio & lease contract lifecycle engine",
            "Automated rent invoicing & arrears notifications",
            "Tenant maintenance ticketing with vendor SLA tracking",
            "Owner financial statements & occupancy BI",
        ],
        "description": (
            "Real estate operations suite managing residential and commercial units, renewals, "
            "facility maintenance dispatch, and accounting integration."
        ),
        "lessons_learned": (
            "WhatsApp/SMS notification channels drove 3x faster rent collection than email alone."
        ),
    },
    {
        "blueprint_id": "BP-011",
        "title": "Agentic AI Customer Support & Knowledge Copilots",
        "domain": "customer_support",
        "complexity": "Medium",
        "region": "North America",
        "typical_duration_weeks": 14,
        "typical_budget_usd": 115_000,
        "key_architecture": [
            "Hybrid Qdrant RAG over SOPs, tickets & product docs",
            "Multi-agent triage, tool-calling & human-in-the-loop handoff",
            "Zendesk / Freshdesk / CRM bi-directional sync",
            "Groundedness & hallucination evaluation harness",
        ],
        "description": (
            "Omnichannel AI service desk deflecting Tier-1 inquiries, drafting verified agent "
            "replies, and surfacing SLA breach risks across chat, email, and voice."
        ),
        "lessons_learned": (
            "Adding deterministic tool calls for order status and refunds reduced hallucinations "
            "below 1%."
        ),
    },
    {
        "blueprint_id": "BP-012",
        "title": "Smart Grid Metering & Solar Asset Analytics Portal",
        "domain": "energy",
        "complexity": "High",
        "region": "Western Europe",
        "typical_duration_weeks": 26,
        "typical_budget_usd": 285_000,
        "key_architecture": [
            "High-throughput smart meter ingestion & validation",
            "Time-series forecasting for load & solar generation",
            "Automated tariff billing & carbon ESG reporting",
            "Geo-spatial outage & inverter fault maps",
        ],
        "description": (
            "Distributed energy resource monitoring and commercial billing platform supporting "
            "utility operators and industrial microgrids."
        ),
        "lessons_learned": (
            "Early data-quality quarantine rules prevented corrupted meter reads from cascading "
            "into customer invoices."
        ),
    },
    {
        "blueprint_id": "BP-013",
        "title": "Citizen Digital Services & Permit Workflow Portal",
        "domain": "government",
        "complexity": "High",
        "region": "MENA",
        "typical_duration_weeks": 28,
        "typical_budget_usd": 340_000,
        "key_architecture": [
            "National Digital ID / SSO authentication",
            "Dynamic low-code form & multi-ministry approval engine",
            "Arabic/English RTL accessible frontend (WCAG 2.1 AA)",
            "Tamper-evident audit logs & sovereign cloud hosting",
        ],
        "description": (
            "Public-sector portal digitizing licensing, permit renewals, fee payments, and "
            "inter-agency case routing with strict sovereign data residency."
        ),
        "lessons_learned": (
            "Running usability workshops with frontline clerks eliminated 40% of redundant paper "
            "approval steps."
        ),
    },
    {
        "blueprint_id": "BP-014",
        "title": "Multi-Branch Retail POS, Loyalty & Replenishment Hub",
        "domain": "retail",
        "complexity": "Low",
        "region": "LATAM",
        "typical_duration_weeks": 14,
        "typical_budget_usd": 98_000,
        "key_architecture": [
            "Offline-first tablet POS with background sync",
            "Centralized SKU catalog, promotions & tax rules",
            "Store-level automated replenishment recommendations",
            "Real-time margin & shrinkage analytics",
        ],
        "description": (
            "Cloud-synced retail operations platform connecting store checkout terminals, loyalty "
            "tiers, supplier purchase orders, and daily P&L dashboards."
        ),
        "lessons_learned": (
            "Offline queue resilience during store internet outages was the #1 determinant of "
            "cashier trust."
        ),
    },
    {
        "blueprint_id": "BP-015",
        "title": "Executive Lakehouse, KPI Governance & AI BI Copilot",
        "domain": "analytics",
        "complexity": "Medium",
        "region": "North America",
        "typical_duration_weeks": 16,
        "typical_budget_usd": 155_000,
        "key_architecture": [
            "ELT pipelines (Airbyte/dbt) into governed warehouse",
            "Semantic KPI layer with certified SQL metrics",
            "Natural-language-to-SQL executive copilot with guardrails",
            "Automated anomaly alerts & board-ready exports",
        ],
        "description": (
            "Unified enterprise analytics platform consolidating ERP, CRM, and finance data into "
            "trusted executive dashboards and governed conversational BI."
        ),
        "lessons_learned": (
            "Defining a certified semantic metric glossary before enabling NL-to-SQL eliminated "
            "conflicting revenue figures across departments."
        ),
    },
]
