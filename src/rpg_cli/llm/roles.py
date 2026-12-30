"""System prompts per controller role (narrator vs. AI player), built from
localized templates in locales/<language>.yaml. Also builds the restricted
context each role is allowed to see, to prevent meta-gaming: a `llm_player`
turn never receives the narrator's hidden facts or the raw ruleset editing
tools.
"""
from __future__ import annotations

from rpg_cli.engine.storage import Storage
from rpg_cli.i18n import I18n


def narrator_system_prompt(i18n: I18n, storage: Storage) -> str:
    campaign = storage.get_campaign() or {}
    return i18n.t(
        "roles.narrator_system",
        genre=campaign.get("genre", "unspecified"),
        tone=campaign.get("tone", "neutral"),
        resolution_mode=campaign.get("resolution_mode", "d20_target"),
        language=i18n.language,
    )


def player_system_prompt(i18n: I18n, storage: Storage, entity_id: str) -> str:
    campaign = storage.get_campaign() or {}
    entity = storage.require_entity(entity_id)
    return i18n.t(
        "roles.player_system",
        entity_name=entity["name"],
        genre=campaign.get("genre", "unspecified"),
        tone=campaign.get("tone", "neutral"),
        language=i18n.language,
    )


def narrator_context(storage: Storage) -> dict:
    """Full visibility: all facts (public + private), clocks, recent events."""
    return {
        "campaign": storage.get_campaign(),
        "facts": storage.facts_visible_to(None),
        "clocks": [dict(r) for r in storage.conn.execute("SELECT * FROM clocks")],
        "recent_events": storage.recent_events(10),
    }


def player_context(storage: Storage, entity_id: str) -> dict:
    """Restricted visibility for a turn controlled by an AI player: only the
    entity's own sheet, the scene it currently occupies, and facts scoped to
    'global' or 'entity:<entity_id>'."""
    entity = storage.require_entity(entity_id)
    scene = storage.scene_context(entity["location_id"]) if entity["location_id"] else None
    return {
        "self": entity,
        "scene": scene,
        "facts": storage.facts_visible_to(entity_id),
        "recent_events": storage.recent_events(10),
    }
