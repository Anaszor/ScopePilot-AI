"""Complete Pydantic v2 schemas for ScopePilot AI chat, multi-agent trace, and proposals."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ClarifyingQuestion(BaseModel):
    """Targeted discovery question with clickable quick-reply chips."""

    id: str
    dimension: Literal[
        "domain",
        "users_scale",
        "platforms",
        "integrations",
        "budget_timeline",
        "region_compliance",
    ]
    question: str
    why_it_matters: str
    quick_replies: list[str] = Field(default_factory=list)


class DiscoveryContext(BaseModel):
    """Structured discovery profile captured during the interactive interview."""

    project_title: str = "Enterprise Digital Initiative"
    raw_idea: str = ""
    domain: str = "general_enterprise"
    complexity: Literal["Low", "Medium", "High"] = "Medium"
    target_users: str = "50-250 internal & external users"
    estimated_monthly_users: int = 250
    platforms: list[str] = Field(default_factory=lambda: ["Web Application"])
    integrations: list[str] = Field(default_factory=list)
    timeline_priority: str = "Balanced (3-5 months)"
    budget_envelope_usd: float | None = None
    region: str = "MENA"
    compliance_requirements: list[str] = Field(default_factory=list)
    expected_annual_benefit_usd: float = 180_000.0
    captured_dimensions: list[str] = Field(default_factory=list)
    missing_dimensions: list[str] = Field(default_factory=list)


class AgentTraceEvent(BaseModel):
    """Real-time SSE event emitted as each LangGraph agent executes."""

    agent: str
    status: Literal["started", "tool_call", "completed", "retrying", "warning", "error"]
    message: str
    detail: dict[str, Any] = Field(default_factory=dict)
    duration_ms: int | None = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class BlueprintMatch(BaseModel):
    """Reference past project blueprint returned by hybrid Qdrant RAG."""

    blueprint_id: str
    title: str
    domain: str
    complexity: Literal["Low", "Medium", "High"]
    region: str
    relevance_score: float = Field(ge=0.0, le=1.0)
    typical_duration_weeks: int
    typical_budget_usd: float
    key_architecture: list[str] = Field(default_factory=list)
    lessons_learned: str


class RoleEstimate(BaseModel):
    """Deterministic role-level labor estimate sourced from SQL rate cards."""

    role: str
    region: str
    hourly_rate_usd: float
    hours: int
    subtotal_usd: float


class CloudCostEstimate(BaseModel):
    """Deterministic cloud infrastructure monthly OpEx estimate."""

    tier_name: str
    provider: str
    compute_monthly_usd: float
    database_monthly_usd: float
    storage_network_monthly_usd: float
    observability_security_monthly_usd: float
    total_monthly_opex_usd: float
    annual_opex_usd: float
    sizing_notes: str


class BudgetBreakdown(BaseModel):
    """Full CapEx + OpEx budget calculation for a delivery option."""

    option_key: Literal["mvp", "balanced", "enterprise"]
    region: str
    roles: list[RoleEstimate]
    engineering_capex_usd: float
    contingency_percent: float
    contingency_usd: float
    total_capex_usd: float
    cloud_opex: CloudCostEstimate
    support_maintenance_monthly_usd: float
    total_monthly_opex_usd: float
    three_year_tco_usd: float


class DeliveryOption(BaseModel):
    """One of the three concrete consulting delivery options."""

    option_key: Literal["mvp", "balanced", "enterprise"]
    name: str
    tagline: str
    recommended: bool = False
    timeline_weeks: int
    team_size: int
    scope_highlights: list[str]
    architecture_summary: str
    tradeoffs: list[str]
    budget: BudgetBreakdown


class BuildVsBuyOption(BaseModel):
    """Single row of Build vs. Buy vs. Hybrid strategic comparison."""

    strategy: Literal["Build", "Buy", "Hybrid"]
    summary: str
    pros: list[str]
    cons: list[str]
    estimated_3yr_cost_usd: float
    time_to_value_weeks: int
    best_when: str


class BuildVsBuyComparison(BaseModel):
    """Complete Build vs. Buy vs. Hybrid strategic analysis."""

    recommended_strategy: Literal["Build", "Buy", "Hybrid"]
    rationale: str
    options: list[BuildVsBuyOption]


class PaybackPoint(BaseModel):
    """Monthly cumulative cashflow point for the 36-month ROI curve."""

    month: int
    cumulative_cost_usd: float
    cumulative_benefit_usd: float
    net_cumulative_value_usd: float


class FinancialMetrics(BaseModel):
    """Deterministic financial model outputs for the recommended option."""

    capex_usd: float
    monthly_opex_usd: float
    annual_opex_usd: float
    expected_annual_benefit_usd: float
    three_year_tco_usd: float
    three_year_gross_benefit_usd: float
    net_three_year_value_usd: float
    roi_percent: float
    payback_months: float | None
    npv_usd: float
    irr_approx_percent: float
    cashflow_curve: list[PaybackPoint] = Field(default_factory=list)


class SensitivityScenario(BaseModel):
    """Deterministic What-If sensitivity scenario (Best / Base / Worst / Custom)."""

    scenario_name: str
    cost_overrun_percent: float
    launch_delay_months: int
    benefit_variance_percent: float
    adjusted_capex_usd: float
    adjusted_three_year_tco_usd: float
    adjusted_net_three_year_value_usd: float
    adjusted_roi_percent: float
    adjusted_payback_months: float | None
    verdict_impact: str


class FeasibilityPillar(BaseModel):
    """Single scored pillar of the 5-pillar feasibility study."""

    pillar: Literal[
        "Financial",
        "Technical",
        "Operational",
        "Schedule",
        "Legal & Compliance",
    ]
    score: float = Field(ge=0.0, le=100.0)
    weight: float = Field(gt=0.0, le=1.0)
    weighted_score: float = Field(ge=0.0, le=100.0)
    status: Literal["Strong", "Moderate", "At Risk"]
    summary: str
    key_factors: list[str]
    mitigation_focus: str


class FeasibilityStudy(BaseModel):
    """Full 5-Pillar Feasibility Study with deterministic weighted score and verdict."""

    overall_score: float = Field(ge=0.0, le=100.0)
    verdict: Literal["Go", "Conditional Go", "No-Go"]
    verdict_justification: str
    conditions_for_success: list[str]
    pillars: list[FeasibilityPillar]


class TimelinePhase(BaseModel):
    """Project delivery roadmap phase with deliverables and sprint window."""

    phase_number: int
    name: str
    duration_weeks: int
    start_week: int
    end_week: int
    deliverables: list[str]
    exit_criteria: str
    critical_path_risk: str


class QuickWin(BaseModel):
    """Low-cost action deliverable in 1-2 weeks for immediate value."""

    title: str
    timeframe_weeks: int = Field(ge=1, le=2)
    estimated_cost_usd: float
    expected_impact: str
    owner: str


class CostOptimization(BaseModel):
    """Actionable way to reduce budget without breaking core requirements."""

    title: str
    estimated_savings_usd: float
    savings_percent_of_capex: float
    approach: str
    tradeoff_note: str


class GapItem(BaseModel):
    """Critical requirement or operational capability the client forgot to mention."""

    category: str
    title: str
    severity: Literal["Critical", "High", "Medium"]
    why_missing_hurts: str
    recommended_action: str


class RiskItem(BaseModel):
    """Project risk register item with likelihood, impact, severity, and owner."""

    id: str
    category: str
    risk: str
    likelihood: Literal["Low", "Medium", "High"]
    impact: Literal["Low", "Medium", "High"]
    severity: Literal["Low", "Medium", "High", "Critical"]
    mitigation: str
    owner: str


class AssumptionItem(BaseModel):
    """Explicit planning assumption used in scope and financial modeling."""

    id: str
    area: str
    assumption: str
    validation_step: str


class ProposalReport(BaseModel):
    """Complete ScopePilot AI Executive Advisory & Feasibility Study Report."""

    model_config = ConfigDict(from_attributes=True)

    proposal_id: str
    session_id: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    project_title: str
    executive_summary: str
    discovery_context: DiscoveryContext
    recommended_option_key: Literal["mvp", "balanced", "enterprise"] = "balanced"
    delivery_options: list[DeliveryOption]
    build_vs_buy: BuildVsBuyComparison
    feasibility: FeasibilityStudy
    financials: FinancialMetrics
    sensitivity_scenarios: list[SensitivityScenario]
    roadmap: list[TimelinePhase]
    quick_wins: list[QuickWin]
    cost_optimizations: list[CostOptimization]
    gap_analysis: list[GapItem]
    assumptions: list[AssumptionItem]
    risks: list[RiskItem]
    reference_blueprints: list[BlueprintMatch] = Field(default_factory=list)
    critic_notes: list[str] = Field(default_factory=list)
    critic_retries: int = 0
    llm_provider_used: str = "demo"


class ChatRequest(BaseModel):
    """Incoming user message to start or continue a ScopePilot session."""

    session_id: str | None = None
    message: str = Field(min_length=1, max_length=6000)
    force_generate: bool = False
    region_override: str | None = None


class ChatMessageDTO(BaseModel):
    """Serialized conversation message."""

    id: str
    role: Literal["user", "assistant", "system"]
    content: str
    clarifying_questions: list[ClarifyingQuestion] = Field(default_factory=list)
    created_at: datetime


class SessionSummaryDTO(BaseModel):
    """Compact session entry for history list."""

    id: str
    title: str
    status: str
    domain: str | None = None
    latest_proposal_id: str | None = None
    created_at: datetime
    updated_at: datetime


class SessionDetailResponse(BaseModel):
    """Full session detail including messages and latest proposal."""

    id: str
    title: str
    status: str
    discovery_context: dict[str, Any] = Field(default_factory=dict)
    messages: list[ChatMessageDTO] = Field(default_factory=list)
    latest_proposal: ProposalReport | None = None
    created_at: datetime
    updated_at: datetime


class ProposalSummaryDTO(BaseModel):
    """Lightweight proposal summary for GET /api/proposals."""

    proposal_id: str
    session_id: str
    project_title: str
    domain: str
    complexity: str
    verdict: Literal["Go", "Conditional Go", "No-Go"]
    overall_score: float
    recommended_capex_usd: float
    roi_percent: float
    payback_months: float | None
    created_at: datetime


class SensitivityRequest(BaseModel):
    """Live What-If slider inputs for deterministic sensitivity recalculation."""

    cost_overrun_percent: float = Field(default=0.0, ge=-30.0, le=100.0)
    launch_delay_months: int = Field(default=0, ge=0, le=18)
    benefit_variance_percent: float = Field(default=0.0, ge=-60.0, le=100.0)
    option_key: Literal["mvp", "balanced", "enterprise"] | None = None


class SensitivityResponse(BaseModel):
    """Response from POST /api/proposals/{id}/sensitivity."""

    proposal_id: str
    option_key: Literal["mvp", "balanced", "enterprise"]
    custom_scenario: SensitivityScenario
    standard_scenarios: list[SensitivityScenario]
    updated_cashflow_curve: list[PaybackPoint]


class ComponentHealth(BaseModel):
    """Health details of an individual dependency."""

    name: str
    status: Literal["healthy", "degraded", "unavailable"]
    detail: str


class HealthResponse(BaseModel):
    """Response from GET /api/health."""

    status: Literal["healthy", "degraded"]
    demo_mode: bool
    llm_provider: str
    embedding_provider: str
    components: list[ComponentHealth]
    timestamp: datetime = Field(default_factory=datetime.utcnow)
