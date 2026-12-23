"""Hybrid LLM router supporting OpenAI, Gemini, Anthropic, Ollama, Langfuse, and DEMO_MODE."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


class HybridLLMRouter:
    """Routes structured JSON completions across frontier APIs, Ollama, or DEMO_MODE."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self._langfuse = self._init_langfuse()

    def _init_langfuse(self) -> Any | None:
        if not self.settings.langfuse_enabled:
            return None
        try:
            from langfuse import Langfuse

            return Langfuse(
                public_key=self.settings.langfuse_public_key,
                secret_key=self.settings.langfuse_secret_key,
                host=self.settings.langfuse_host,
            )
        except Exception as exc:
            logger.warning("Langfuse initialization skipped: %s", exc)
            return None

    @property
    def active_provider(self) -> str:
        return self.settings.effective_llm_provider

    async def complete_json(
        self,
        agent_name: str,
        system_prompt: str,
        user_prompt: str,
        fallback_payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Request a structured JSON response from the configured LLM, or return fallback in DEMO_MODE."""
        provider = self.active_provider
        if provider == "demo":
            return fallback_payload

        trace = None
        if self._langfuse is not None:
            try:
                trace = self._langfuse.trace(name=f"scopepilot.{agent_name}")
            except Exception:
                trace = None

        try:
            raw_text = await self._dispatch(provider, system_prompt, user_prompt)
            parsed = self._extract_json(raw_text)
            if isinstance(parsed, dict):
                if trace is not None:
                    trace.generation(
                        name=agent_name,
                        model=self.settings.llm_model,
                        input=user_prompt[:1500],
                        output=raw_text[:1500],
                    )
                # Merge parsed values over fallback keys so schema guarantees never break
                merged = dict(fallback_payload)
                merged.update({k: v for k, v in parsed.items() if v is not None})
                return merged
        except Exception as exc:
            logger.warning(
                "LLM provider '%s' failed in agent '%s' (%s); using structured fallback.",
                provider,
                agent_name,
                exc,
            )

        return fallback_payload

    async def _dispatch(self, provider: str, system_prompt: str, user_prompt: str) -> str:
        if provider == "openai":
            return await self._call_openai(system_prompt, user_prompt)
        if provider == "anthropic":
            return await self._call_anthropic(system_prompt, user_prompt)
        if provider == "gemini":
            return await self._call_gemini(system_prompt, user_prompt)
        if provider == "ollama":
            return await self._call_ollama(system_prompt, user_prompt)
        return ""

    async def _call_openai(self, system_prompt: str, user_prompt: str) -> str:
        async with httpx.AsyncClient(timeout=45.0) as client:
            res = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.settings.openai_api_key}"},
                json={
                    "model": self.settings.llm_model,
                    "temperature": self.settings.llm_temperature,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
            )
            res.raise_for_status()
            return str(res.json()["choices"][0]["message"]["content"])

    async def _call_anthropic(self, system_prompt: str, user_prompt: str) -> str:
        async with httpx.AsyncClient(timeout=45.0) as client:
            res = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": self.settings.anthropic_api_key,
                    "anthropic-version": "2023-06-01",
                },
                json={
                    "model": self.settings.llm_model or "claude-3-5-sonnet-latest",
                    "max_tokens": 2400,
                    "temperature": self.settings.llm_temperature,
                    "system": system_prompt,
                    "messages": [{"role": "user", "content": user_prompt}],
                },
            )
            res.raise_for_status()
            blocks = res.json().get("content", [])
            return "\n".join(b.get("text", "") for b in blocks if b.get("type") == "text")

    async def _call_gemini(self, system_prompt: str, user_prompt: str) -> str:
        model = self.settings.llm_model or "gemini-2.0-flash"
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            f"?key={self.settings.gemini_api_key}"
        )
        async with httpx.AsyncClient(timeout=45.0) as client:
            res = await client.post(
                url,
                json={
                    "system_instruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                    "generationConfig": {
                        "temperature": self.settings.llm_temperature,
                        "responseMimeType": "application/json",
                    },
                },
            )
            res.raise_for_status()
            candidates = res.json().get("candidates", [])
            parts = candidates[0]["content"]["parts"]
            return "".join(p.get("text", "") for p in parts)

    async def _call_ollama(self, system_prompt: str, user_prompt: str) -> str:
        base = self.settings.ollama_base_url.rstrip("/")
        async with httpx.AsyncClient(timeout=60.0) as client:
            res = await client.post(
                f"{base}/api/chat",
                json={
                    "model": self.settings.ollama_model,
                    "stream": False,
                    "format": "json",
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
            )
            res.raise_for_status()
            return str(res.json()["message"]["content"])

    @staticmethod
    def _extract_json(raw_text: str) -> Any:
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
            cleaned = re.sub(r"\s*```$", "", cleaned)
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
            if match:
                return json.loads(match.group(0))
            raise


_router_singleton: HybridLLMRouter | None = None


def get_llm_router() -> HybridLLMRouter:
    """Return singleton HybridLLMRouter instance."""
    global _router_singleton
    if _router_singleton is None:
        _router_singleton = HybridLLMRouter()
    return _router_singleton
