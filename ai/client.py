from __future__ import annotations

import json
from typing import Any, Optional

import requests

from config.settings import AI_MODEL, GROQ_API_KEY, GEMINI_API_KEY, GEMINI_MODEL, AI_PROVIDER


class AIClient:
    """Provider-agnostic AI client supporting Groq / OpenAI compatible endpoints."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None, provider: Optional[str] = None) -> None:
        self.provider = (provider or AI_PROVIDER).strip().lower()
        if self.provider not in {'groq', 'gemini'}:
            raise ValueError('AI_PROVIDER must be groq or gemini.')
        self.api_key = api_key if api_key is not None else (GEMINI_API_KEY if self.provider == 'gemini' else GROQ_API_KEY)
        self.model = model or (GEMINI_MODEL if self.provider == 'gemini' else AI_MODEL)
        self.base_url = ('https://generativelanguage.googleapis.com/v1beta/openai'
                         if self.provider == 'gemini' else 'https://api.groq.com/openai/v1')

    @property
    def is_available(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    def chat_completion(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 1500,
        response_format: Optional[dict[str, Any]] = None,
        reasoning_effort: Optional[str] = None,
        model: Optional[str] = None,
    ) -> tuple[bool, str, Optional[str]]:
        """Executes chat completion. Returns (success, content_or_error, raw_reason)."""
        if not self.is_available:
            return False, "AI suggestions are currently unavailable.", "no_api_key"

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": model or self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if reasoning_effort is not None:
            payload["reasoning_effort"] = reasoning_effort
        if response_format:
            payload["response_format"] = response_format

        try:
            resp = requests.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
                timeout=25,
            )
            if resp.status_code == 200:
                data = resp.json()
                choice = data["choices"][0]
                if choice.get("finish_reason") == "length":
                    return False, "AI review reached its response limit. Please try again.", "response_truncated"
                content = choice["message"]["content"]
                return True, content, None
            else:
                if resp.status_code == 401:
                    key_name = 'GEMINI_API_KEY' if self.provider == 'gemini' else 'GROQ_API_KEY'
                    return False, (
                        f"AI authentication failed. Update {key_name} in .streamlit/secrets.toml "
                        "(not secrets.toml.example), check for an environment override, and restart the app."
                    ), "invalid_api_key"
                return (
                    False,
                    f"AI suggestions are currently unavailable (Status {resp.status_code}).",
                    resp.text,
                )
        except Exception as e:
            return False, f"AI suggestions are currently unavailable ({e}).", "request_exception"


default_ai_client = AIClient()
