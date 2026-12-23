"""Strongly-typed LangGraph state definition for ScopePilot AI multi-agent workflow."""

from __future__ import annotations

from typing import Any, Literal, TypedDict


class ScopePilotState(TypedDict, total=False):
    """Shared state passed across the 6 LangGraph consulting agents."""

    session_id: str
    proposal_id: str
    user_message: str
    conversation_history: list[dict[str, str]]
    force_generate: bool
    region_override: str | None

    # Discovery & Interviewer outputs
    discovery_context: dict[str, Any]
    existing_proposal: dict[str, Any] | None
    is_followup_chat: bool
    needs_clarification: bool
    assistant_reply: str
    clarifying_questions: list[dict[str, Any]]

    # Architect outputs
    classified_domain: str
    classified_complexity: Literal["Low", "Medium", "High"]
    classifier_source: str
    reference_blueprints: list[dict[str, Any]]
    option_specs: list[dict[str, Any]]
    build_vs_buy: dict[str, Any]
    roadmap: list[dict[str, Any]]

    # Estimator outputs (deterministic MCP tools)
    delivery_options: list[dict[str, Any]]
    recommended_option_key: Literal["mvp", "balanced", "enterprise"]
    cost_optimizations: list[dict[str, Any]]

    # Feasibility outputs (deterministic MCP tools)
    financials: dict[str, Any]
    sensitivity_scenarios: list[dict[str, Any]]
    feasibility: dict[str, Any]

    # Risk & Gap outputs
    quick_wins: list[dict[str, Any]]
    gap_analysis: list[dict[str, Any]]
    assumptions: list[dict[str, Any]]
    risks: list[dict[str, Any]]

    # Critic loop & final assembly
    critic_passed: bool
    critic_retry_target: Literal["architect", "estimator", "none"]
    critic_retries: int
    critic_notes: list[str]
    final_proposal: dict[str, Any] | None

    # Trace log emitted over SSE
    trace_events: list[dict[str, Any]]
