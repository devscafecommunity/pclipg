"""Deterministic handlers for the 8 agnostic tools.

Every handler takes raw (already-JSON-decoded) tool-call arguments, validates
them against the live campaign state in `Storage`, and returns a plain dict
always shaped as either:

    {"ok": True, ...result...}
    {"ok": False, "error": "<code>", "message": "<human text>", "valid_ids": [...]}

so a small local model gets a short, actionable correction instead of a
stack trace, and can retry in the same turn (per the "post-validation on the
host" rule from the design doc).
"""
from __future__ import annotations

import random

from rpg_cli.engine import dice
from rpg_cli.engine.storage import NotFoundError, Storage


def _kv_list_to_dict(items: list[dict] | None) -> dict:
    return {i["key"]: i["value"] for i in (items or [])}


def _err(code: str, message: str, **extra) -> dict:
    return {"ok": False, "error": code, "message": message, **extra}


def _ok(**result) -> dict:
    return {"ok": True, **result}


class ToolRouter:
    """Dispatches tool-call dicts (name + args) to Storage, catching domain
    errors and turning them into the {"ok": false, ...} contract."""

    def __init__(self, storage: Storage, rng: random.Random | None = None):
        self.storage = storage
        self.rng = rng or random.Random()

    def dispatch(self, name: str, args: dict) -> dict:
        handler = getattr(self, f"handle_{name}", None)
        if handler is None:
            return _err("unknown_tool", f"No such tool: {name}")
        try:
            return handler(args)
        except NotFoundError as e:
            return _err(f"{e.kind}_not_found", str(e), valid_ids=e.valid_ids)
        except (ValueError, KeyError) as e:
            return _err("invalid_args", str(e))

    # ---- handlers -------------------------------------------------------------

    def handle_init_ruleset(self, args: dict) -> dict:
        name = args["name"]
        genre = args["genre"]
        resolution_mode = args["resolution_mode"]
        if resolution_mode not in dice.RESOLUTION_MODES:
            return _err(
                "invalid_resolution_mode",
                f"resolution_mode must be one of {dice.RESOLUTION_MODES}",
            )
        stats = [{"id": s, "label": s} for s in args.get("stats", [])]
        tracks = args.get("tracks", [])
        self.storage.init_ruleset(
            name=name,
            genre=genre,
            resolution_mode=resolution_mode,
            tone=args.get("tone", ""),
            language=args.get("language", "en"),
            stats=stats,
            tracks=tracks,
        )
        return _ok(campaign=self.storage.get_campaign())

    def handle_upsert_entity(self, args: dict) -> dict:
        self.storage.upsert_entity(
            id=args["id"],
            name=args["name"],
            role=args["role"],
            controller=args["controller"],
            bio=args.get("bio", ""),
            stats=_kv_list_to_dict(args.get("stats")),
            tracks=_kv_list_to_dict(args.get("tracks")),
        )
        return _ok(entity=self.storage.get_entity(args["id"]))

    def handle_modify_track(self, args: dict) -> dict:
        result = self.storage.modify_track(
            entity_id=args["entity_id"],
            track_id=args["track_id"],
            delta=int(args["delta"]),
            reason=args.get("reason", ""),
        )
        return _ok(**result)

    def handle_roll_check(self, args: dict) -> dict:
        campaign = self.storage.get_campaign()
        if campaign is None:
            return _err("no_ruleset", "Call init_ruleset before roll_check.")
        entity = self.storage.require_entity(args["entity_id"])
        stat_id = args["stat_id"]
        stat_value = entity["stats"].get(stat_id)
        if stat_value is None:
            return _err(
                "stat_not_found", f"Entity has no stat {stat_id!r}",
                valid_ids=list(entity["stats"].keys()),
            )
        result = dice.roll_check(
            resolution_mode=campaign["resolution_mode"],
            stat_value=stat_value,
            difficulty=int(args["difficulty"]),
            advantage=int(args.get("advantage", 0)),
            rng=self.rng,
        )
        self.storage.log_event(
            args["entity_id"], "roll_check",
            {"stat_id": stat_id, "context": args.get("context", ""), "degree": result.degree},
        )
        return _ok(
            resolution_mode=result.resolution_mode,
            rolls=result.rolls,
            total=result.total,
            difficulty=result.difficulty,
            degree=result.degree,
        )

    def handle_tick_clock(self, args: dict) -> dict:
        result = self.storage.tick_clock(
            id=args["clock_id"],
            title=args.get("title", ""),
            segments=int(args.get("segments", 4)),
            delta=int(args["delta"]),
        )
        return _ok(**result)

    def handle_upsert_location(self, args: dict) -> dict:
        self.storage.upsert_location(
            id=args["id"],
            name=args["name"],
            description=args.get("description", ""),
            connections=args.get("connections", []),
            tags=args.get("tags", []),
        )
        return _ok(location=self.storage.get_location(args["id"]))

    def handle_move_entity(self, args: dict) -> dict:
        scene = self.storage.move_entity(args["entity_id"], args["location_id"])
        return _ok(**scene)

    def handle_log_fact(self, args: dict) -> dict:
        result = self.storage.log_fact(args["scope"], args["fact"])
        return _ok(**result)
