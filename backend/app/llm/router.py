"""Hybrid LLM router supporting OpenAI, Gemini, Anthropic, Ollama, per-request BYOK, Langfuse, and fallback."""

from __future__ import annotations

import json
import logging
import re
from contextvars import ContextVar, Token
from dataclasses import dataclass
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LLMRuntimeOverride:
    """Ephemeral per-request LLM credentials/model passed over HTTPS headers (never persisted)."""

    provider: str
    model: str = ""
    api_key: str = ""


_request_llm_override: ContextVar[LLMRuntimeOverride | None] = ContextVar(
    "scopepilot_llm_override", default=None
)


def set_request_llm_override(override: LLMRuntimeOverride | None) -> Token[LLMRuntimeOverride | None]:
    """Bind an ephemeral LLM override to the current async request context."""
    return _request_llm_override.set(override)


def reset_request_llm_override(token: Token[LLMRuntimeOverride | None]) -> None:
    """Restore previous request LLM context."""
    _request_llm_override.reset(token)


DEFAULT_MODELS: dict[str, str] = {
    "gemini": "gemini-2.0-flash",
    "openai": "gpt-4o-mini",
    "anthropic": "claude-3-5-sonnet-latest",
    "ollama": "llama3.1:8b",
}


class HybridLLMRouter:
    """Routes structured JSON and conversational completions across frontier APIs, Ollama, or built-in mode."""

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

    def _resolve_runtime(self) -> tuple[str, str, str]:
        """Return (provider, model, api_key) honoring per-request BYOK override first."""
        override = _request_llm_override.get()
        if override is not None and override.provider in {"openai", "gemini", "anthropic", "ollama"}:
            provider = override.provider
            model = override.model.strip() or DEFAULT_MODELS.get(provider, self.settings.llm_model)
            key = override.api_key.strip()
            if provider == "ollama" or key:
                return provider, model, key

        provider = self.settings.effective_llm_provider
        if provider == "openai":
            return "openai", self.settings.llm_model or DEFAULT_MODELS["openai"], self.settings.openai_api_key
        if provider == "gemini":
            return "gemini", self.settings.llm_model or DEFAULT_MODELS["gemini"], self.settings.gemini_api_key
        if provider == "anthropic":
            return "anthropic", self.settings.llm_model or DEFAULT_MODELS["anthropic"], self.settings.anthropic_api_key
        if provider == "ollama":
            return "ollama", self.settings.ollama_model or DEFAULT_MODELS["ollama"], ""
        return "demo", "built-in", ""

    @property
    def active_provider(self) -> str:
        provider, model, _ = self._resolve_runtime()
        if provider == "demo":
            return "demo"
        return f"{provider}:{model}"

    @property
    def is_live_llm(self) -> bool:
        provider, _, _ = self._resolve_runtime()
        return provider != "demo"

    async def test_connection(self, provider: str, model: str, api_key: str) -> dict[str, Any]:
        """Verify live LLM credentials with a tiny ping completion."""
        clean_provider = provider.strip().lower()
        if clean_provider not in {"openai", "gemini", "anthropic", "ollama"}:
            raise ValueError(f"Unsupported provider '{provider}'.")
        clean_model = model.strip() or DEFAULT_MODELS[clean_provider]
        if clean_provider != "ollama" and not api_key.strip():
            raise ValueError("API key is required for cloud LLM providers.")

        reply = await self._dispatch(
            provider=clean_provider,
            model=clean_model,
            api_key=api_key.strip(),
            system_prompt="Reply with exactly: OK",
            user_prompt="Connection test.",
            json_mode=False,
        )
        return {
            "connected": True,
            "provider": clean_provider,
            "model": clean_model,
            "reply_preview": reply.strip()[:40] or "OK",
        }

    async def complete_text(
        self,
        agent_name: str,
        system_prompt: str,
        messages: list[dict[str, str]],
        fallback_text: str,
    ) -> str:
        """Generate a natural conversational markdown reply using the active live LLM."""
        provider, model, api_key = self._resolve_runtime()
        if provider == "demo":
            return fallback_text

        prompt_text = "\n\n".join(
            f"{m['role'].upper()}: {m['content']}" for m in messages[-12:]
        )
        try:
            raw_text = await self._dispatch(
                provider=provider,
                model=model,
                api_key=api_key,
                system_prompt=system_prompt,
                user_prompt=prompt_text,
                json_mode=False,
            )
            if raw_text.strip():
                self._log_langfuse(agent_name, model, prompt_text, raw_text)
                return raw_text.strip()
        except Exception as exc:
            logger.warning(
                "Live LLM text completion failed in '%s' (%s); falling back.",
                agent_name,
                exc,
            )
        return fallback_text

    async def complete_json(
        self,
        agent_name: str,
        system_prompt: str,
        user_prompt: str,
        fallback_payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Request a structured JSON response from the configured LLM, or return fallback."""
        provider, model, api_key = self._resolve_runtime()
        if provider == "demo":
            return fallback_payload

        try:
            raw_text = await self._dispatch(
                provider=provider,
                model=model,
                api_key=api_key,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                json_mode=True,
            )
            parsed = self._extract_json(raw_text)
            if isinstance(parsed, dict):
                self._log_langfuse(agent_name, model, user_prompt, raw_text)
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

    def _log_langfuse(self, agent_name: str, model: str, user_prompt: str, raw_text: str) -> None:
        if self._langfuse is None:
            return
        try:
            trace = self._langfuse.trace(name=f"scopepilot.{agent_name}")
            trace.generation(
                name=agent_name,
                model=model,
                input=user_prompt[:1500],
                output=raw_text[:1500],
            )
        except Exception:
            pass

    async def _dispatch(
        self,
        provider: str,
        model: str,
        api_key: str,
        system_prompt: str,
        user_prompt: str,
        json_mode: bool = True,
    ) -> str:
        if provider == "openai":
            return await self._call_openai(model, api_key, system_prompt, user_prompt, json_mode)
        if provider == "anthropic":
            return await self._call_anthropic(model, api_key, system_prompt, user_prompt)
        if provider == "gemini":
            return await self._call_gemini(model, api_key, system_prompt, user_prompt, json_mode)
        if provider == "ollama":
            return await self._call_ollama(model, system_prompt, user_prompt, json_mode)
        return ""

    async def _call_openai(
        self,
        model: str,
        api_key: str,
        system_prompt: str,
        user_prompt: str,
        json_mode: bool,
    ) -> str:
        body: dict[str, Any] = {
            "model": model,
            "temperature": self.settings.llm_temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        async with httpx.AsyncClient(timeout=45.0) as client:
            res = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json=body,
            )
            res.raise_for_status()
            return str(res.json()["choices"][0]["message"]["content"])

    async def _call_anthropic(
        self,
        model: str,
        api_key: str,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        async with httpx.AsyncClient(timeout=45.0) as client:
            res = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                },
                json={
                    "model": model,
                    "max_tokens": 2400,
                    "temperature": self.settings.llm_temperature,
                    "system": system_prompt,
                    "messages": [{"role": "user", "content": user_prompt}],
                },
            )
            res.raise_for_status()
            blocks = res.json().get("content", [])
            return "\n".join(b.get("text", "") for b in blocks if b.get("type") == "text")

    async def _call_gemini(
        self,
        model: str,
        api_key: str,
        system_prompt: str,
        user_prompt: str,
        json_mode: bool,
    ) -> str:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            f"?key={api_key}"
        )
        gen_cfg: dict[str, Any] = {"temperature": self.settings.llm_temperature}
        if json_mode:
            gen_cfg["responseMimeType"] = "application/json"
        async with httpx.AsyncClient(timeout=45.0) as client:
            res = await client.post(
                url,
                json={
                    "system_instruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                    "generationConfig": gen_cfg,
                },
            )
            res.raise_for_status()
            candidates = res.json().get("candidates", [])
            parts = candidates[0]["content"]["parts"]
            return "".join(p.get("text", "") for p in parts)

    async def _call_ollama(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        json_mode: bool,
    ) -> str:
        base = self.settings.ollama_base_url.rstrip("/")
        body: dict[str, Any] = {
            "model": model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if json_mode:
            body["format"] = "json"
        async with httpx.AsyncClient(timeout=60.0) as client:
            res = await client.post(f"{base}/api/chat", json=body)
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
