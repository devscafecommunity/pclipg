"""Locale loader: resolves `locales/<language>.yaml`, falling back to English
for the whole file (missing locale) or per-key (incomplete translation).

Every string shown to the LLM or the human MUST go through here instead of
being hardcoded, so switching `language` in config.yaml fully re-languages
the tool contract, the system prompts and the CLI — nothing stays pinned to
English/Portuguese by accident.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

LOCALES_DIR = Path(__file__).resolve().parent.parent.parent / "locales"


def _deep_get(data: dict, dotted_key: str) -> Any:
    node: Any = data
    for part in dotted_key.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


class I18n:
    def __init__(self, language: str = "en", locales_dir: Path | None = None):
        self.language = language
        self.locales_dir = locales_dir or LOCALES_DIR
        self._active = self._load(language)
        self._fallback = self._active if language == "en" else self._load("en")

    def _load(self, language: str) -> dict:
        path = self.locales_dir / f"{language}.yaml"
        if not path.exists():
            return {}
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return raw.get("rpg_cli", {})

    def t(self, dotted_key: str, **kwargs) -> str:
        """Translate a dotted key, e.g. 'cli.welcome' or 'tools.roll_check.description'."""
        value = _deep_get(self._active, dotted_key)
        if value is None:
            value = _deep_get(self._fallback, dotted_key)
        if value is None:
            return dotted_key
        if kwargs:
            try:
                return value.format(**kwargs)
            except (KeyError, IndexError):
                return value
        return value

    def tool_text(self, tool_name: str) -> dict:
        """Returns the localized {description, <param>: text...} dict for a tool."""
        value = _deep_get(self._active, f"tools.{tool_name}")
        if not value:
            value = _deep_get(self._fallback, f"tools.{tool_name}")
        return value or {}
