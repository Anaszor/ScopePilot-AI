"""LangGraph StateGraph wiring all 6 ScopePilot agents with conditional Critic retry loop."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from langgraph.graph import END, START, StateGraph

from app.agents.nodes import (
    architect_node,
    critic_node,
    estimator_node,
    feasibility_node,
    interviewer_node,
    risk_gap_node,
)
from app.agents.state import ScopePilotState


def _route_after_interviewer(state: ScopePilotState) -> str:
    """Stop after Interviewer if clarifying questions or conversational follow-up reply was produced."""
    if state.get("needs_clarification", False) or state.get("is_followup_chat", False):
        return END
    return "architect"


def _route_after_critic(state: ScopePilotState) -> str:
    """Route back to Architect or Estimator if Critic requests retry (max 2)."""
    if state.get("critic_passed", True):
        return END
    target = state.get("critic_retry_target", "none")
    if target in ("architect", "estimator"):
        return target
    return END


def build_scopepilot_graph() -> Any:
    """Compile the stateful cyclic LangGraph workflow."""
    builder = StateGraph(ScopePilotState)

    builder.add_node("interviewer", interviewer_node)
    builder.add_node("architect", architect_node)
    builder.add_node("estimator", estimator_node)
    builder.add_node("feasibility", feasibility_node)
    builder.add_node("risk_gap", risk_gap_node)
    builder.add_node("critic", critic_node)

    builder.add_edge(START, "interviewer")
    builder.add_conditional_edges(
        "interviewer",
        _route_after_interviewer,
        {END: END, "architect": "architect"},
    )
    builder.add_edge("architect", "estimator")
    builder.add_edge("estimator", "feasibility")
    builder.add_edge("feasibility", "risk_gap")
    builder.add_edge("risk_gap", "critic")
    builder.add_conditional_edges(
        "critic",
        _route_after_critic,
        {END: END, "architect": "architect", "estimator": "estimator"},
    )

    return builder.compile()


scopepilot_graph = build_scopepilot_graph()


async def stream_scopepilot_pipeline(
    initial_state: ScopePilotState,
) -> AsyncGenerator[dict[str, Any], None]:
    """Stream LangGraph node updates and live AgentTraceEvent emissions for SSE."""
    emitted_trace_count = 0
    latest_state: dict[str, Any] = dict(initial_state)

    async for update in scopepilot_graph.astream(initial_state, stream_mode="updates"):
        for _node_name, node_output in update.items():
            if not isinstance(node_output, dict):
                continue
            latest_state.update(node_output)
            traces = node_output.get("trace_events", [])
            if len(traces) > emitted_trace_count:
                for event in traces[emitted_trace_count:]:
                    yield {"type": "trace", "data": event}
                emitted_trace_count = len(traces)

    yield {"type": "final_state", "data": latest_state}
