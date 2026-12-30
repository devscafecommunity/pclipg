"""Thin OpenAI-compatible chat-completions client (works with Ollama,
llama.cpp server, LM Studio, vLLM, etc. — anything exposing
POST /chat/completions with a `tools=[...]` array).
"""
from __future__ import annotations

import dataclasses
import json
from typing import Any

import httpx

from rpg_cli.config import LLMConfig


@dataclasses.dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclasses.dataclass
class ChatResult:
    content: str | None
    tool_calls: list[ToolCall]
    raw: dict


class LLMClient:
    def __init__(self, config: LLMConfig):
        self.config = config
        self._client = httpx.Client(base_url=config.base_url, timeout=config.timeout_s)

    def close(self) -> None:
        self._client.close()

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict] | None = None,
        temperature: float | None = None,
    ) -> ChatResult:
        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": messages,
            "temperature": (
                temperature
                if temperature is not None
                else (self.config.tool_call_temperature if tools else self.config.narration_temperature)
            ),
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        headers = {"Authorization": f"Bearer {self.config.api_key}"}
        resp = self._client.post("/chat/completions", json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()

        choice = data["choices"][0]["message"]
        tool_calls = []
        for tc in choice.get("tool_calls") or []:
            fn = tc["function"]
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            tool_calls.append(ToolCall(id=tc.get("id", ""), name=fn["name"], arguments=args))

        return ChatResult(content=choice.get("content"), tool_calls=tool_calls, raw=data)
