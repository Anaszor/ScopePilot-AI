"""Chat, Session (with strict ownership isolation), and Live LLM Connection API routes."""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncGenerator
from datetime import datetime
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agents.graph import stream_scopepilot_pipeline
from app.auth import CallerContext, assert_owner_or_admin, get_caller_context
from app.db.models import Message, Proposal, Session
from app.db.session import AsyncSessionLocal, get_db
from app.llm.router import (
    LLMRuntimeOverride,
    get_llm_router,
    reset_request_llm_override,
    set_request_llm_override,
)
from app.schemas.proposal import (
    ChatMessageDTO,
    ChatRequest,
    ClarifyingQuestion,
    ProposalReport,
    SessionDetailResponse,
    SessionSummaryDTO,
)
from app.security import record_audit_event, validate_resource_id

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["Chat & Sessions"])


def _sse_event(event_type: str, payload: dict[str, Any]) -> str:
    return f"event: {event_type}\ndata: {json.dumps(payload, default=str)}\n\n"


class LLMTestRequest(BaseModel):
    """Request payload to validate a user-provided live LLM provider & model."""

    provider: str = Field(min_length=2, max_length=32)
    model: str = Field(default="", max_length=120)
    api_key: str = Field(default="", max_length=512)


@router.post("/llm/test")
async def test_llm_connection(
    payload: LLMTestRequest,
    caller: CallerContext = Depends(get_caller_context),
    x_llm_api_key: str | None = Header(default=None),
) -> dict[str, Any]:
    """Verify live Gemini, OpenAI, Anthropic, or Ollama credentials without storing them."""
    key = (x_llm_api_key or payload.api_key or "").strip()
    try:
        result = await get_llm_router().test_connection(
            provider=payload.provider,
            model=payload.model,
            api_key=key,
        )
        record_audit_event(
            action="llm_test",
            actor=caller.actor_label,
            outcome="allowed",
            resource=payload.provider,
        )
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.warning("LLM provider test failed for %s: %s", payload.provider, exc)
        raise HTTPException(
            status_code=502,
            detail=f"Provider connection failed ({exc.__class__.__name__}). Verify API key and model name.",
        ) from exc


@router.post("/chat")
async def chat_stream(
    request: ChatRequest,
    caller: CallerContext = Depends(get_caller_context),
    db: AsyncSession = Depends(get_db),
    x_llm_provider: str | None = Header(default=None),
    x_llm_model: str | None = Header(default=None),
    x_llm_api_key: str | None = Header(default=None),
) -> StreamingResponse:
    """Process a user prompt through the multi-agent LangGraph workflow with strict session ownership."""
    session_obj: Session | None = None
    safe_req_session_id = (
        validate_resource_id(request.session_id, "session_id")
        if request.session_id
        else None
    )

    if safe_req_session_id:
        res = await db.execute(
            select(Session)
            .options(selectinload(Session.messages), selectinload(Session.proposals))
            .where(Session.id == safe_req_session_id)
        )
        session_obj = res.scalar_one_or_none()
        if session_obj is not None:
            assert_owner_or_admin(session_obj.owner_id, caller, "session", session_obj.id)

    if session_obj is None:
        session_obj = Session(
            id=safe_req_session_id or str(uuid4()),
            owner_id=caller.owner_id,
            title=request.message.strip()[:80] or "New Advisory Session",
            status="discovering",
            discovery_context={},
        )
        db.add(session_obj)
        await db.flush()
        existing_messages: list[dict[str, str]] = []
        existing_proposal: dict[str, Any] | None = None
    else:
        existing_messages = [
            {"role": m.role, "content": m.content}
            for m in sorted(session_obj.messages, key=lambda x: x.created_at)
        ]
        existing_proposal = (
            dict(session_obj.proposals[-1].report_json)
            if (session_obj.proposals and session_obj.status != "awaiting_clarification")
            else None
        )

    user_msg = Message(
        session_id=session_obj.id,
        role="user",
        content=request.message.strip(),
        metadata_json={"force_generate": request.force_generate},
    )
    db.add(user_msg)
    session_obj.updated_at = datetime.utcnow()
    await db.commit()

    session_id = session_obj.id
    owner_id = session_obj.owner_id
    existing_ctx = dict(session_obj.discovery_context or {})
    conversation_history = existing_messages + [{"role": "user", "content": request.message.strip()}]

    llm_override: LLMRuntimeOverride | None = None
    if x_llm_provider and x_llm_provider.strip().lower() in {"openai", "gemini", "anthropic", "ollama"}:
        llm_override = LLMRuntimeOverride(
            provider=x_llm_provider.strip().lower(),
            model=(x_llm_model or "").strip(),
            api_key=(x_llm_api_key or "").strip(),
        )

    async def event_generator() -> AsyncGenerator[str, None]:
        token = set_request_llm_override(llm_override)
        try:
            yield _sse_event(
                "session",
                {
                    "session_id": session_id,
                    "user_message_id": user_msg.id,
                },
            )

            initial_state = {
                "session_id": session_id,
                "proposal_id": str(uuid4()),
                "user_message": request.message.strip(),
                "conversation_history": conversation_history,
                "force_generate": request.force_generate,
                "region_override": request.region_override,
                "discovery_context": existing_ctx,
                "existing_proposal": existing_proposal,
                "is_followup_chat": False,
                "critic_retries": 0,
                "trace_events": [],
            }

            final_state: dict[str, Any] = {}
            async for item in stream_scopepilot_pipeline(initial_state):
                if item["type"] == "trace":
                    yield _sse_event("trace", item["data"])
                elif item["type"] == "final_state":
                    final_state = item["data"]

            async with AsyncSessionLocal() as write_db:
                sess_res = await write_db.execute(select(Session).where(Session.id == session_id))
                sess = sess_res.scalar_one()
                discovery_ctx = final_state.get("discovery_context", existing_ctx)
                sess.discovery_context = discovery_ctx
                if discovery_ctx.get("project_title") and not final_state.get("is_followup_chat"):
                    sess.title = str(discovery_ctx["project_title"])[:255]

                assistant_reply = str(final_state.get("assistant_reply", ""))
                clarifying_questions = final_state.get("clarifying_questions", [])
                final_proposal = final_state.get("final_proposal")

                assistant_msg = Message(
                    session_id=session_id,
                    role="assistant",
                    content=assistant_reply,
                    metadata_json={
                        "clarifying_questions": clarifying_questions,
                        "proposal_id": final_proposal["proposal_id"] if final_proposal else None,
                    },
                )
                write_db.add(assistant_msg)

                if final_proposal:
                    sess.status = "proposal_ready"
                    rec_key = final_proposal.get("recommended_option_key", "balanced")
                    rec_opt = next(
                        (
                            o
                            for o in final_proposal["delivery_options"]
                            if o["option_key"] == rec_key
                        ),
                        final_proposal["delivery_options"][0],
                    )
                    proposal_row = Proposal(
                        id=final_proposal["proposal_id"],
                        owner_id=owner_id,
                        session_id=session_id,
                        project_title=final_proposal["project_title"],
                        domain=final_proposal["discovery_context"]["domain"],
                        complexity=final_proposal["discovery_context"]["complexity"],
                        verdict=final_proposal["feasibility"]["verdict"],
                        overall_score=float(final_proposal["feasibility"]["overall_score"]),
                        recommended_capex_usd=float(rec_opt["budget"]["total_capex_usd"]),
                        roi_percent=float(final_proposal["financials"]["roi_percent"]),
                        payback_months=final_proposal["financials"].get("payback_months"),
                        report_json=final_proposal,
                    )
                    write_db.add(proposal_row)
                elif final_state.get("needs_clarification"):
                    sess.status = "awaiting_clarification"

                sess.updated_at = datetime.utcnow()
                await write_db.commit()

            if final_state.get("is_followup_chat"):
                yield _sse_event(
                    "message",
                    {
                        "session_id": session_id,
                        "assistant_reply": final_state.get("assistant_reply", ""),
                        "llm_provider_used": get_llm_router().active_provider,
                    },
                )
            elif final_state.get("needs_clarification"):
                yield _sse_event(
                    "clarification",
                    {
                        "session_id": session_id,
                        "assistant_reply": final_state.get("assistant_reply", ""),
                        "clarifying_questions": final_state.get("clarifying_questions", []),
                        "discovery_context": final_state.get("discovery_context", {}),
                    },
                )
            elif final_state.get("final_proposal"):
                yield _sse_event(
                    "proposal",
                    {
                        "session_id": session_id,
                        "assistant_reply": final_state.get("assistant_reply", ""),
                        "proposal": final_state["final_proposal"],
                    },
                )

            yield _sse_event("done", {"session_id": session_id, "status": "ok"})
        except Exception:
            logger.exception("Error during SSE chat pipeline for session %s", session_id)
            yield _sse_event(
                "error",
                {
                    "message": "Advisory pipeline encountered an internal error. Please retry.",
                    "session_id": session_id,
                },
            )
        finally:
            reset_request_llm_override(token)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-store",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/sessions", response_model=list[SessionSummaryDTO])
async def list_sessions(
    all_users: bool = Query(default=False),
    caller: CallerContext = Depends(get_caller_context),
    db: AsyncSession = Depends(get_db),
) -> list[SessionSummaryDTO]:
    """List advisory sessions owned by the current caller (or all users for Admins with all_users=true)."""
    stmt = select(Session).options(selectinload(Session.proposals))
    if not (caller.is_admin and all_users):
        stmt = stmt.where(Session.owner_id == caller.owner_id)
    result = await db.execute(stmt.order_by(desc(Session.updated_at)).limit(25))
    sessions = result.scalars().all()
    items: list[SessionSummaryDTO] = []
    for s in sessions:
        latest_prop = s.proposals[-1] if s.proposals else None
        items.append(
            SessionSummaryDTO(
                id=s.id,
                title=s.title,
                status=s.status,
                domain=(s.discovery_context or {}).get("domain"),
                latest_proposal_id=latest_prop.id if latest_prop else None,
                created_at=s.created_at,
                updated_at=s.updated_at,
            )
        )
    return items


@router.get("/sessions/{session_id}", response_model=SessionDetailResponse)
async def get_session(
    session_id: str,
    caller: CallerContext = Depends(get_caller_context),
    db: AsyncSession = Depends(get_db),
) -> SessionDetailResponse:
    """Retrieve a single owned session with conversation history and latest proposal."""
    safe_id = validate_resource_id(session_id, "session_id")
    result = await db.execute(
        select(Session)
        .options(selectinload(Session.messages), selectinload(Session.proposals))
        .where(Session.id == safe_id)
    )
    session_obj = result.scalar_one_or_none()
    if session_obj is None:
        raise HTTPException(status_code=404, detail=f"Session '{safe_id}' not found.")
    assert_owner_or_admin(session_obj.owner_id, caller, "session", session_obj.id)

    messages_dto: list[ChatMessageDTO] = []
    for msg in sorted(session_obj.messages, key=lambda m: m.created_at):
        raw_qs = (msg.metadata_json or {}).get("clarifying_questions", [])
        messages_dto.append(
            ChatMessageDTO(
                id=msg.id,
                role=msg.role,  # type: ignore[arg-type]
                content=msg.content,
                clarifying_questions=[ClarifyingQuestion(**q) for q in raw_qs],
                created_at=msg.created_at,
            )
        )

    latest_proposal = (
        ProposalReport(**session_obj.proposals[-1].report_json)
        if session_obj.proposals
        else None
    )

    return SessionDetailResponse(
        id=session_obj.id,
        title=session_obj.title,
        status=session_obj.status,
        discovery_context=session_obj.discovery_context or {},
        messages=messages_dto,
        latest_proposal=latest_proposal,
        created_at=session_obj.created_at,
        updated_at=session_obj.updated_at,
    )


@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: str,
    caller: CallerContext = Depends(get_caller_context),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Delete an advisory session and its associated messages/proposals (Owner or Admin only)."""
    safe_id = validate_resource_id(session_id, "session_id")
    res = await db.execute(select(Session).where(Session.id == safe_id))
    session_obj = res.scalar_one_or_none()
    if session_obj is None:
        raise HTTPException(status_code=404, detail=f"Session '{safe_id}' not found.")
    assert_owner_or_admin(session_obj.owner_id, caller, "session", session_obj.id)

    await db.delete(session_obj)
    await db.commit()
    record_audit_event(
        action="session_deleted",
        actor=caller.actor_label,
        outcome="allowed",
        resource=f"session:{safe_id}",
    )
    return {"status": "deleted", "session_id": safe_id}
