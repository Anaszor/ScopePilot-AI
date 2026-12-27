"""FastAPI integration tests covering health, SSE discovery/proposal chat, sensitivity, and exports."""

from __future__ import annotations

import json
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from app.db.seed import seed_database
from app.main import app


def _parse_sse_stream(raw_text: str) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for block in raw_text.strip().split("\n\n"):
        event_type = "message"
        data_lines: list[str] = []
        for line in block.splitlines():
            if line.startswith("event:"):
                event_type = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                data_lines.append(line.split(":", 1)[1].strip())
        if data_lines:
            events.append({"event": event_type, "data": json.loads("\n".join(data_lines))})
    return events


@pytest.mark.asyncio
async def test_health_endpoint() -> None:
    await seed_database()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["demo_mode"] is True
    assert any(c["name"] == "database" and c["status"] == "healthy" for c in body["components"])


@pytest.mark.asyncio
async def test_full_discovery_to_proposal_and_exports_flow() -> None:
    await seed_database()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Turn 1: vague brief -> Interviewer asks 3-5 clarifying questions
        r1 = await client.post(
            "/api/chat",
            json={
                "message": "I want a system to manage my company's warehouses and orders, not sure where to start"
            },
        )
        assert r1.status_code == 200
        events_1 = _parse_sse_stream(r1.text)
        session_evt = next(e for e in events_1 if e["event"] == "session")
        session_id = session_evt["data"]["session_id"]

        clarification_evt = next(e for e in events_1 if e["event"] == "clarification")
        questions = clarification_evt["data"]["clarifying_questions"]
        assert 3 <= len(questions) <= 5
        assert all(len(q["quick_replies"]) >= 2 for q in questions)

        # Turn 2: answer discovery questions -> full 6-agent pipeline generates proposal
        r2 = await client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": (
                    "We operate 5 warehouses with 300 users. We need Web + Barcode Scanner PWA, "
                    "Odoo ERP and Aramex shipping integration, balanced budget around $180k in MENA with PDPL."
                ),
            },
        )
        assert r2.status_code == 200
        events_2 = _parse_sse_stream(r2.text)
        trace_agents = {e["data"]["agent"] for e in events_2 if e["event"] == "trace"}
        assert {"Interviewer", "Architect", "Estimator", "Feasibility", "RiskGap", "Critic"}.issubset(
            trace_agents
        )

        proposal_evt = next(e for e in events_2 if e["event"] == "proposal")
        proposal = proposal_evt["data"]["proposal"]
        proposal_id = proposal["proposal_id"]

        assert len(proposal["delivery_options"]) == 3
        assert len(proposal["feasibility"]["pillars"]) == 5
        assert proposal["feasibility"]["verdict"] in {"Go", "Conditional Go", "No-Go"}
        assert len(proposal["sensitivity_scenarios"]) == 3
        assert len(proposal["quick_wins"]) >= 3
        assert len(proposal["gap_analysis"]) >= 4

        # Verify GET /api/sessions/{id}
        sess_res = await client.get(f"/api/sessions/{session_id}")
        assert sess_res.status_code == 200
        assert sess_res.json()["latest_proposal"]["proposal_id"] == proposal_id

        # Verify GET /api/proposals & GET /api/proposals/{id}
        list_res = await client.get("/api/proposals")
        assert list_res.status_code == 200
        assert any(p["proposal_id"] == proposal_id for p in list_res.json())

        get_res = await client.get(f"/api/proposals/{proposal_id}")
        assert get_res.status_code == 200
        assert get_res.json()["project_title"] == proposal["project_title"]

        # Verify live What-If Sensitivity endpoint
        sens_res = await client.post(
            f"/api/proposals/{proposal_id}/sensitivity",
            json={
                "cost_overrun_percent": 15.0,
                "launch_delay_months": 2,
                "benefit_variance_percent": -10.0,
            },
        )
        assert sens_res.status_code == 200
        sens_data = sens_res.json()
        assert sens_data["custom_scenario"]["cost_overrun_percent"] == 15.0
        assert len(sens_data["updated_cashflow_curve"]) == 36

        # Verify Exports: PDF, Excel (.xlsx), JSON
        pdf_res = await client.get(f"/api/proposals/{proposal_id}/export?format=pdf")
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.content[:4] == b"%PDF"

        xlsx_res = await client.get(f"/api/proposals/{proposal_id}/export?format=xlsx")
        assert xlsx_res.status_code == 200
        assert "spreadsheetml" in xlsx_res.headers["content-type"]
        assert xlsx_res.content[:2] == b"PK"

        json_res = await client.get(f"/api/proposals/{proposal_id}/export?format=json")
        assert json_res.status_code == 200
        assert json_res.json()["proposal_id"] == proposal_id

        # Turn 3: follow-up conversational question grounded in active proposal
        r3 = await client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "How can we cut the CapEx cost?",
            },
        )
        assert r3.status_code == 200
        events_3 = _parse_sse_stream(r3.text)
        msg_evt = next(e for e in events_3 if e["event"] == "message")
        assert "MVP" in msg_evt["data"]["assistant_reply"]


@pytest.mark.asyncio
async def test_greeting_chat_and_llm_test_validation() -> None:
    await seed_database()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_hi = await client.post("/api/chat", json={"message": "hello"})
        assert r_hi.status_code == 200
        events = _parse_sse_stream(r_hi.text)
        msg_evt = next(e for e in events if e["event"] == "message")
        assert "ScopePilot" in msg_evt["data"]["assistant_reply"]

        r_bad = await client.post(
            "/api/llm/test",
            json={"provider": "gemini", "model": "gemini-2.0-flash", "api_key": ""},
        )
        assert r_bad.status_code == 400


@pytest.mark.asyncio
async def test_rbac_guards_and_workspace_defaults() -> None:
    await seed_database()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        me_res = await client.get("/api/me")
        assert me_res.status_code == 200
        assert me_res.json()["authenticated"] is False
        assert me_res.json()["role"] == "client"

        def_res = await client.get("/api/settings/defaults")
        assert def_res.status_code == 200
        assert def_res.json()["default_region"] == "MENA"
        assert "JOD" in def_res.json()["currencies"]

        # Admin-protected routes must reject unauthenticated callers with 401
        unauth_rates = await client.get("/api/admin/rate-cards")
        assert unauth_rates.status_code == 401

        unauth_put = await client.put(
            "/api/settings/defaults",
            json={
                "default_region": "MENA",
                "default_currency": "JOD",
                "default_contingency_percent": 15.0,
                "default_strategy": "Hybrid",
            },
        )
        assert unauth_put.status_code == 401


@pytest.mark.asyncio
async def test_nogo_verdict_reask_dynamic_questions_and_dataset_api() -> None:
    await seed_database()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Domain-specific open-ended questions must differ between Logistics and FinTech
        r_log = await client.post("/api/chat", json={"message": "I want a warehouse system"})
        r_fin = await client.post("/api/chat", json={"message": "I want a fintech digital wallet"})
        q_log = [
            q["question"]
            for q in next(e for e in _parse_sse_stream(r_log.text) if e["event"] == "clarification")[
                "data"
            ]["clarifying_questions"]
        ]
        q_fin = [
            q["question"]
            for q in next(e for e in _parse_sse_stream(r_fin.text) if e["event"] == "clarification")[
                "data"
            ]["clarifying_questions"]
        ]
        assert q_log != q_fin

        # 2. Severely underfunded + impossible deadline project MUST produce No-Go
        r_nogo = await client.post(
            "/api/chat",
            json={
                "message": (
                    "We want a full custom SAP-integrated enterprise warehouse + mobile app for 12 users "
                    "in North America with a max budget of $15,000 and hard deadline of 3 weeks, "
                    "expected annual savings $18,000."
                ),
                "force_generate": True,
            },
        )
        assert r_nogo.status_code == 200
        events_nogo = _parse_sse_stream(r_nogo.text)
        sess_id = next(e for e in events_nogo if e["event"] == "session")["data"]["session_id"]
        prop = next(e for e in events_nogo if e["event"] == "proposal")["data"]["proposal"]
        assert prop["feasibility"]["verdict"] == "No-Go"

        # 2b. Asking "what must be changed to be feasable" returns exact budget/ROI/timeline prescriptions
        r_fix = await client.post(
            "/api/chat",
            json={"session_id": sess_id, "message": "what must be changed to be feasable"},
        )
        assert r_fix.status_code == 200
        fix_reply = next(e for e in _parse_sse_stream(r_fix.text) if e["event"] == "message")[
            "data"
        ]["assistant_reply"]
        assert "exactly what must change" in fix_reply.lower()
        assert "budget gap" in fix_reply.lower() or "business case" in fix_reply.lower()

        # 3. User can re-ask discovery questions inside the same session after a proposal exists
        r_reask = await client.post(
            "/api/chat",
            json={"session_id": sess_id, "message": "Re-ask discovery questions"},
        )
        assert r_reask.status_code == 200
        events_reask = _parse_sse_stream(r_reask.text)
        clar_evt = next(e for e in events_reask if e["event"] == "clarification")
        assert len(clar_evt["data"]["clarifying_questions"]) >= 3

        # 4. Dataset API returns balanced Go / Conditional Go / No-Go summary and CSV download
        ds_res = await client.get("/api/dataset/summary?verdict=No-Go&limit=10")
        assert ds_res.status_code == 200
        ds_data = ds_res.json()
        assert ds_data["total_records"] >= 1000
        assert ds_data["verdict_distribution"].get("No-Go", 0) >= 200
        assert len(ds_data["samples"]) == 10
        assert all(s["verdict"] == "No-Go" for s in ds_data["samples"])

        csv_res = await client.get("/api/dataset/download?format=csv")
        assert csv_res.status_code == 200
        assert "verdict_reason" in csv_res.text.splitlines()[0]

