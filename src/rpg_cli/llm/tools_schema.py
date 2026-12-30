"""JSON Schemas for the 8 agnostic tools, OpenAI-compatible `tools=[...]`
format. Kept deliberately flat (no oneOf/anyOf, no deep nesting) because
7B-14B local models reliably fail on complex schemas. Dynamic maps (stats,
tracks) use arrays of {key, value} objects instead of free-form `object`
properties, which local tool-callers handle far more reliably.

All human-facing strings (description, per-param descriptions) are pulled
from locales/<language>.yaml via I18n so the tool contract itself is
language-agnostic.
"""
from __future__ import annotations

from rpg_cli.i18n import I18n

# Which tools are exposed to which controller role per turn (see README /
# roles.py). Keeping the narrator's rule-setting tools away from player
# turns prevents a "player" LLM from rewriting the ruleset mid-scene.
TOOLS_FOR_GM = (
    "init_ruleset",
    "upsert_entity",
    "modify_track",
    "roll_check",
    "tick_clock",
    "upsert_location",
    "move_entity",
    "log_fact",
)
TOOLS_FOR_PLAYER = ("roll_check", "move_entity", "log_fact")

_KEY_VALUE_ARRAY = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {"key": {"type": "string"}, "value": {"type": "integer"}},
        "required": ["key", "value"],
    },
}


def _kv(i18n: I18n, tool: str, param: str) -> str:
    return i18n.tool_text(tool).get(param, param)


def _desc(i18n: I18n, tool: str) -> str:
    return i18n.tool_text(tool).get("description", tool)


def build_tool_schemas(i18n: I18n) -> dict[str, dict]:
    """Returns {tool_name: openai-style tool schema dict} localized to i18n.language."""
    t = lambda tool, param: _kv(i18n, tool, param)
    d = lambda tool: _desc(i18n, tool)

    return {
        "init_ruleset": {
            "type": "function",
            "function": {
                "name": "init_ruleset",
                "description": d("init_ruleset"),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "genre": {"type": "string", "description": t("init_ruleset", "genre")},
                        "resolution_mode": {
                            "type": "string",
                            "enum": ["d20_target", "2d6_tiers", "d100_under", "dice_pool"],
                            "description": t("init_ruleset", "resolution_mode"),
                        },
                        "tone": {"type": "string", "description": t("init_ruleset", "tone")},
                        "language": {"type": "string", "description": t("init_ruleset", "language")},
                        "stats": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": t("init_ruleset", "stats"),
                        },
                        "tracks": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "id": {"type": "string"},
                                    "min": {"type": "integer"},
                                    "max": {"type": "integer"},
                                    "on_zero": {"type": "string"},
                                },
                                "required": ["id", "min", "max", "on_zero"],
                            },
                            "description": t("init_ruleset", "tracks"),
                        },
                    },
                    "required": ["name", "genre", "resolution_mode"],
                },
            },
        },
        "upsert_entity": {
            "type": "function",
            "function": {
                "name": "upsert_entity",
                "description": d("upsert_entity"),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "description": t("upsert_entity", "id")},
                        "name": {"type": "string", "description": t("upsert_entity", "name")},
                        "role": {
                            "type": "string",
                            "enum": ["pc", "npc", "faction", "object"],
                            "description": t("upsert_entity", "role"),
                        },
                        "controller": {
                            "type": "string",
                            "enum": ["human", "llm_gm", "llm_player"],
                            "description": t("upsert_entity", "controller"),
                        },
                        "bio": {"type": "string", "description": t("upsert_entity", "bio")},
                        "stats": _KEY_VALUE_ARRAY,
                        "tracks": _KEY_VALUE_ARRAY,
                    },
                    "required": ["id", "name", "role", "controller"],
                },
            },
        },
        "modify_track": {
            "type": "function",
            "function": {
                "name": "modify_track",
                "description": d("modify_track"),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "entity_id": {"type": "string", "description": t("modify_track", "entity_id")},
                        "track_id": {"type": "string", "description": t("modify_track", "track_id")},
                        "delta": {"type": "integer", "description": t("modify_track", "delta")},
                        "reason": {"type": "string", "description": t("modify_track", "reason")},
                    },
                    "required": ["entity_id", "track_id", "delta"],
                },
            },
        },
        "roll_check": {
            "type": "function",
            "function": {
                "name": "roll_check",
                "description": d("roll_check"),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "entity_id": {"type": "string", "description": t("roll_check", "entity_id")},
                        "stat_id": {"type": "string", "description": t("roll_check", "stat_id")},
                        "difficulty": {"type": "integer", "description": t("roll_check", "difficulty")},
                        "advantage": {
                            "type": "integer",
                            "enum": [-1, 0, 1],
                            "description": t("roll_check", "advantage"),
                        },
                        "context": {"type": "string", "description": t("roll_check", "context")},
                    },
                    "required": ["entity_id", "stat_id", "difficulty"],
                },
            },
        },
        "tick_clock": {
            "type": "function",
            "function": {
                "name": "tick_clock",
                "description": d("tick_clock"),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "clock_id": {"type": "string", "description": t("tick_clock", "clock_id")},
                        "title": {"type": "string", "description": t("tick_clock", "title")},
                        "segments": {"type": "integer", "description": t("tick_clock", "segments")},
                        "delta": {"type": "integer", "description": t("tick_clock", "delta")},
                    },
                    "required": ["clock_id", "delta"],
                },
            },
        },
        "upsert_location": {
            "type": "function",
            "function": {
                "name": "upsert_location",
                "description": d("upsert_location"),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "description": t("upsert_location", "id")},
                        "name": {"type": "string", "description": t("upsert_location", "name")},
                        "description": {
                            "type": "string",
                            "description": t("upsert_location", "description"),
                        },
                        "connections": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": t("upsert_location", "connections"),
                        },
                        "tags": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": t("upsert_location", "tags"),
                        },
                    },
                    "required": ["id", "name"],
                },
            },
        },
        "move_entity": {
            "type": "function",
            "function": {
                "name": "move_entity",
                "description": d("move_entity"),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "entity_id": {"type": "string", "description": t("move_entity", "entity_id")},
                        "location_id": {"type": "string", "description": t("move_entity", "location_id")},
                    },
                    "required": ["entity_id", "location_id"],
                },
            },
        },
        "log_fact": {
            "type": "function",
            "function": {
                "name": "log_fact",
                "description": d("log_fact"),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "scope": {"type": "string", "description": t("log_fact", "scope")},
                        "fact": {"type": "string", "description": t("log_fact", "fact")},
                    },
                    "required": ["scope", "fact"],
                },
            },
        },
    }


def tools_for_role(i18n: I18n, controller: str) -> list[dict]:
    """controller: 'llm_gm' or 'llm_player' -> localized tool subset for that role."""
    schemas = build_tool_schemas(i18n)
    names = TOOLS_FOR_GM if controller == "llm_gm" else TOOLS_FOR_PLAYER
    return [schemas[name] for name in names]
