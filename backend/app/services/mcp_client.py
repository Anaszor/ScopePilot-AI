"""Clean client invoking standalone FastMCP tools with deterministic in-process fallback."""

from __future__ import annotations

import inspect
import logging
import sys
from pathlib import Path
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

# Ensure monorepo root is importable for deterministic local MCP tool fallback
_ROOT_DIR = Path(__file__).resolve().parents[3]
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))


class MCPToolClient:
    """Calls standalone FastMCP server over HTTP with zero-downtime local fallback."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.base_url = self.settings.mcp_server_url.rstrip("/")

    async def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> Any:
        """Invoke a named MCP tool remotely first, then locally if MCP server is offline."""
        if self.base_url:
            try:
                async with httpx.AsyncClient(timeout=6.0) as client:
                    response = await client.post(
                        f"{self.base_url}/tools/{tool_name}",
                        json=arguments,
                    )
                    if response.status_code == 200:
                        return response.json()["result"]
                    logger.warning(
                        "Remote MCP tool '%s' returned HTTP %d; using local deterministic tool.",
                        tool_name,
                        response.status_code,
                    )
            except Exception as exc:
                logger.debug(
                    "MCP server unreachable at %s (%s); invoking local tool '%s'.",
                    self.base_url,
                    exc,
                    tool_name,
                )

        return await self._call_local(tool_name, arguments)

    async def _call_local(self, tool_name: str, arguments: dict[str, Any]) -> Any:
        from mcp_server.tools import (
            calculate_budget_sql,
            calculate_roi_and_breakeven,
            estimate_cloud_cost,
            run_sensitivity_analysis,
            score_feasibility_matrix,
            search_past_projects,
            trigger_proposal_export,
        )

        local_registry: dict[str, Any] = {
            "search_past_projects": search_past_projects,
            "calculate_budget_sql": calculate_budget_sql,
            "estimate_cloud_cost": estimate_cloud_cost,
            "calculate_roi_and_breakeven": calculate_roi_and_breakeven,
            "run_sensitivity_analysis": run_sensitivity_analysis,
            "score_feasibility_matrix": score_feasibility_matrix,
            "trigger_proposal_export": trigger_proposal_export,
        }
        fn = local_registry.get(tool_name)
        if fn is None:
            raise ValueError(f"Unknown MCP tool: {tool_name}")

        result = fn(**arguments)
        if inspect.isawaitable(result):
            result = await result
        return result

    async def check_health(self) -> tuple[str, str]:
        """Probe standalone FastMCP server health for /api/health."""
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                res = await client.get(f"{self.base_url}/health")
                if res.status_code == 200:
                    data = res.json()
                    count = len(data.get("tools", []))
                    return "healthy", f"Standalone FastMCP server active ({count} tools)"
        except Exception as exc:
            return (
                "degraded",
                f"Remote MCP server unreachable ({exc.__class__.__name__}); local deterministic fallback active",
            )
        return "degraded", "Remote MCP server degraded; local deterministic fallback active"


_mcp_client: MCPToolClient | None = None


def get_mcp_client() -> MCPToolClient:
    """Return singleton MCPToolClient instance."""
    global _mcp_client
    if _mcp_client is None:
        _mcp_client = MCPToolClient()
    return _mcp_client
