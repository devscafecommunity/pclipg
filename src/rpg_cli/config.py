"""User-facing configuration: LLM endpoint, language, storage paths.

The `language` field is the single source of truth for every string shown to
the LLM (system prompts, tool descriptions) and to the human (CLI messages).
It defaults to English but is fully overridable — this keeps the whole stack
genre- *and* language-agnostic instead of silently biasing the model towards
one language regardless of the campaign being played.
"""
from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any

import yaml

DEFAULT_LANGUAGE = "en"


@dataclasses.dataclass
class LLMConfig:
    base_url: str = "http://localhost:11434/v1"
    api_key: str = "ollama"
    model: str = "llama3.1:8b"
    tool_call_temperature: float = 0.2
    narration_temperature: float = 0.8
    timeout_s: int = 120


@dataclasses.dataclass
class AppConfig:
    language: str = DEFAULT_LANGUAGE
    llm: LLMConfig = dataclasses.field(default_factory=LLMConfig)
    saves_dir: Path = Path("saves")
    autopilot_max_turns: int = 20

    @classmethod
    def load(cls, path: str | Path | None) -> "AppConfig":
        """Load config from a YAML file, falling back to defaults for any
        missing key. `path=None` or a missing file returns pure defaults
        (manual mode, English, no LLM endpoint assumed reachable)."""
        data: dict[str, Any] = {}
        if path is not None:
            p = Path(path)
            if p.exists():
                data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}

        llm_data = data.get("llm", {}) or {}
        llm = LLMConfig(
            base_url=llm_data.get("base_url", LLMConfig.base_url),
            api_key=llm_data.get("api_key", LLMConfig.api_key),
            model=llm_data.get("model", LLMConfig.model),
            tool_call_temperature=float(
                llm_data.get("tool_call_temperature", LLMConfig.tool_call_temperature)
            ),
            narration_temperature=float(
                llm_data.get("narration_temperature", LLMConfig.narration_temperature)
            ),
            timeout_s=int(llm_data.get("timeout_s", LLMConfig.timeout_s)),
        )

        storage_data = data.get("storage", {}) or {}
        autopilot_data = data.get("autopilot", {}) or {}

        return cls(
            language=str(data.get("language", DEFAULT_LANGUAGE)),
            llm=llm,
            saves_dir=Path(storage_data.get("saves_dir", "saves")),
            autopilot_max_turns=int(autopilot_data.get("max_turns", 20)),
        )
