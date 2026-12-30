"""SQLite-backed campaign state: the single source of truth. The LLM never
writes here directly — only validated tool handlers (see rpg_cli.tools) go
through this module. Includes an append-only event log and named snapshots
so long/infinite campaigns don't need to keep full history in the model's
context window.
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Iterable

SCHEMA = """
CREATE TABLE IF NOT EXISTS campaign (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    name TEXT NOT NULL,
    genre TEXT NOT NULL,
    resolution_mode TEXT NOT NULL,
    tone TEXT NOT NULL DEFAULT '',
    language TEXT NOT NULL DEFAULT 'en',
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS ruleset_stats (
    stat_id TEXT PRIMARY KEY,
    label TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ruleset_tracks (
    track_id TEXT PRIMARY KEY,
    min_value INTEGER NOT NULL,
    max_value INTEGER NOT NULL,
    on_zero TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS entities (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    controller TEXT NOT NULL,
    bio TEXT NOT NULL DEFAULT '',
    location_id TEXT
);

CREATE TABLE IF NOT EXISTS entity_stats (
    entity_id TEXT NOT NULL,
    stat_id TEXT NOT NULL,
    value INTEGER NOT NULL,
    PRIMARY KEY (entity_id, stat_id)
);

CREATE TABLE IF NOT EXISTS entity_tracks (
    entity_id TEXT NOT NULL,
    track_id TEXT NOT NULL,
    value INTEGER NOT NULL,
    PRIMARY KEY (entity_id, track_id)
);

CREATE TABLE IF NOT EXISTS entity_tags (
    entity_id TEXT NOT NULL,
    tag TEXT NOT NULL,
    duration INTEGER,
    PRIMARY KEY (entity_id, tag)
);

CREATE TABLE IF NOT EXISTS locations (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    tags TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS location_connections (
    from_id TEXT NOT NULL,
    to_id TEXT NOT NULL,
    PRIMARY KEY (from_id, to_id)
);

CREATE TABLE IF NOT EXISTS clocks (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    segments INTEGER NOT NULL,
    filled INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS facts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scope TEXT NOT NULL,
    fact TEXT NOT NULL,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_id TEXT NOT NULL,
    type TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    label TEXT NOT NULL,
    data_json TEXT NOT NULL,
    created_at REAL NOT NULL
);
"""


class NotFoundError(Exception):
    def __init__(self, kind: str, value: str, valid_ids: Iterable[str]):
        self.kind = kind
        self.value = value
        self.valid_ids = sorted(valid_ids)
        super().__init__(f"{kind} not found: {value}")


class Storage:
    """One Storage instance == one campaign save file (SQLite db)."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    # ---- campaign / ruleset -------------------------------------------------

    def init_ruleset(
        self,
        name: str,
        genre: str,
        resolution_mode: str,
        tone: str = "",
        language: str = "en",
        stats: Iterable[dict] | None = None,
        tracks: Iterable[dict] | None = None,
    ) -> None:
        self.conn.execute("DELETE FROM campaign")
        self.conn.execute(
            "INSERT INTO campaign (id, name, genre, resolution_mode, tone, language, created_at)"
            " VALUES (1, ?, ?, ?, ?, ?, ?)",
            (name, genre, resolution_mode, tone, language, time.time()),
        )
        self.conn.execute("DELETE FROM ruleset_stats")
        self.conn.execute("DELETE FROM ruleset_tracks")
        for stat in stats or []:
            self.conn.execute(
                "INSERT INTO ruleset_stats (stat_id, label) VALUES (?, ?)",
                (stat["id"], stat.get("label", stat["id"])),
            )
        for track in tracks or []:
            self.conn.execute(
                "INSERT INTO ruleset_tracks (track_id, min_value, max_value, on_zero)"
                " VALUES (?, ?, ?, ?)",
                (track["id"], track.get("min", 0), track.get("max", 100), track.get("on_zero", "")),
            )
        self.conn.commit()
        self.log_event("system", "init_ruleset", {"name": name, "genre": genre})

    def get_campaign(self) -> dict | None:
        row = self.conn.execute("SELECT * FROM campaign WHERE id = 1").fetchone()
        return dict(row) if row else None

    def get_track_def(self, track_id: str) -> dict | None:
        row = self.conn.execute(
            "SELECT * FROM ruleset_tracks WHERE track_id = ?", (track_id,)
        ).fetchone()
        return dict(row) if row else None

    def list_track_ids(self) -> list[str]:
        return [r[0] for r in self.conn.execute("SELECT track_id FROM ruleset_tracks")]

    def list_stat_ids(self) -> list[str]:
        return [r[0] for r in self.conn.execute("SELECT stat_id FROM ruleset_stats")]

    # ---- entities -------------------------------------------------------------

    def upsert_entity(
        self,
        id: str,
        name: str,
        role: str,
        controller: str,
        bio: str = "",
        stats: dict[str, int] | None = None,
        tracks: dict[str, int] | None = None,
    ) -> None:
        self.conn.execute(
            "INSERT INTO entities (id, name, role, controller, bio) VALUES (?, ?, ?, ?, ?)"
            " ON CONFLICT(id) DO UPDATE SET name=excluded.name, role=excluded.role,"
            " controller=excluded.controller, bio=excluded.bio",
            (id, name, role, controller, bio),
        )
        for stat_id, value in (stats or {}).items():
            self.conn.execute(
                "INSERT INTO entity_stats (entity_id, stat_id, value) VALUES (?, ?, ?)"
                " ON CONFLICT(entity_id, stat_id) DO UPDATE SET value=excluded.value",
                (id, stat_id, value),
            )
        for track_id, value in (tracks or {}).items():
            self.conn.execute(
                "INSERT INTO entity_tracks (entity_id, track_id, value) VALUES (?, ?, ?)"
                " ON CONFLICT(entity_id, track_id) DO UPDATE SET value=excluded.value",
                (id, track_id, value),
            )
        self.conn.commit()
        self.log_event(id, "upsert_entity", {"id": id, "name": name, "role": role})

    def get_entity(self, entity_id: str) -> dict | None:
        row = self.conn.execute("SELECT * FROM entities WHERE id = ?", (entity_id,)).fetchone()
        if not row:
            return None
        entity = dict(row)
        entity["stats"] = {
            r["stat_id"]: r["value"]
            for r in self.conn.execute(
                "SELECT stat_id, value FROM entity_stats WHERE entity_id = ?", (entity_id,)
            )
        }
        entity["tracks"] = {
            r["track_id"]: r["value"]
            for r in self.conn.execute(
                "SELECT track_id, value FROM entity_tracks WHERE entity_id = ?", (entity_id,)
            )
        }
        return entity

    def list_entity_ids(self) -> list[str]:
        return [r[0] for r in self.conn.execute("SELECT id FROM entities")]

    def require_entity(self, entity_id: str) -> dict:
        entity = self.get_entity(entity_id)
        if entity is None:
            raise NotFoundError("entity", entity_id, self.list_entity_ids())
        return entity

    # ---- tracks -----------------------------------------------------------

    def modify_track(self, entity_id: str, track_id: str, delta: int, reason: str = "") -> dict:
        self.require_entity(entity_id)
        track_def = self.get_track_def(track_id)
        if track_def is None:
            raise NotFoundError("track", track_id, self.list_track_ids())

        row = self.conn.execute(
            "SELECT value FROM entity_tracks WHERE entity_id = ? AND track_id = ?",
            (entity_id, track_id),
        ).fetchone()
        current = row["value"] if row else track_def["max_value"]
        new_value = max(track_def["min_value"], min(track_def["max_value"], current + delta))

        self.conn.execute(
            "INSERT INTO entity_tracks (entity_id, track_id, value) VALUES (?, ?, ?)"
            " ON CONFLICT(entity_id, track_id) DO UPDATE SET value=excluded.value",
            (entity_id, track_id, new_value),
        )
        self.conn.commit()
        triggered = new_value <= track_def["min_value"]
        self.log_event(
            entity_id, "modify_track",
            {"track_id": track_id, "delta": delta, "new_value": new_value, "reason": reason},
        )
        return {
            "entity_id": entity_id,
            "track_id": track_id,
            "old_value": current,
            "new_value": new_value,
            "min": track_def["min_value"],
            "max": track_def["max_value"],
            "triggered_on_zero": triggered,
            "on_zero_label": track_def["on_zero"] if triggered else None,
        }

    # ---- locations ----------------------------------------------------------

    def upsert_location(
        self,
        id: str,
        name: str,
        description: str = "",
        connections: list[str] | None = None,
        tags: list[str] | None = None,
    ) -> None:
        self.conn.execute(
            "INSERT INTO locations (id, name, description, tags) VALUES (?, ?, ?, ?)"
            " ON CONFLICT(id) DO UPDATE SET name=excluded.name,"
            " description=excluded.description, tags=excluded.tags",
            (id, name, description, json.dumps(tags or [])),
        )
        for target in connections or []:
            self.conn.execute(
                "INSERT OR IGNORE INTO location_connections (from_id, to_id) VALUES (?, ?)",
                (id, target),
            )
            self.conn.execute(
                "INSERT OR IGNORE INTO location_connections (from_id, to_id) VALUES (?, ?)",
                (target, id),
            )
        self.conn.commit()
        self.log_event("system", "upsert_location", {"id": id, "name": name})

    def get_location(self, location_id: str) -> dict | None:
        row = self.conn.execute("SELECT * FROM locations WHERE id = ?", (location_id,)).fetchone()
        if not row:
            return None
        loc = dict(row)
        loc["tags"] = json.loads(loc["tags"])
        loc["connections"] = [
            r["to_id"]
            for r in self.conn.execute(
                "SELECT to_id FROM location_connections WHERE from_id = ?", (location_id,)
            )
        ]
        return loc

    def list_location_ids(self) -> list[str]:
        return [r[0] for r in self.conn.execute("SELECT id FROM locations")]

    def move_entity(self, entity_id: str, location_id: str) -> dict:
        self.require_entity(entity_id)
        if self.get_location(location_id) is None:
            raise NotFoundError("location", location_id, self.list_location_ids())
        self.conn.execute(
            "UPDATE entities SET location_id = ? WHERE id = ?", (location_id, entity_id)
        )
        self.conn.commit()
        self.log_event(entity_id, "move_entity", {"location_id": location_id})
        return self.scene_context(location_id)

    def scene_context(self, location_id: str) -> dict:
        location = self.get_location(location_id)
        present = [
            r["id"]
            for r in self.conn.execute(
                "SELECT id FROM entities WHERE location_id = ?", (location_id,)
            )
        ]
        return {"location": location, "entities_present": present}

    # ---- clocks -------------------------------------------------------------

    def tick_clock(self, id: str, title: str = "", segments: int = 4, delta: int = 0) -> dict:
        row = self.conn.execute("SELECT * FROM clocks WHERE id = ?", (id,)).fetchone()
        if row is None:
            filled = max(0, min(segments, delta))
            self.conn.execute(
                "INSERT INTO clocks (id, title, segments, filled) VALUES (?, ?, ?, ?)",
                (id, title or id, segments, filled),
            )
        else:
            filled = max(0, min(row["segments"], row["filled"] + delta))
            self.conn.execute("UPDATE clocks SET filled = ? WHERE id = ?", (filled, id))
        self.conn.commit()
        updated = dict(self.conn.execute("SELECT * FROM clocks WHERE id = ?", (id,)).fetchone())
        self.log_event("system", "tick_clock", {"id": id, "delta": delta, "filled": updated["filled"]})
        updated["complete"] = updated["filled"] >= updated["segments"]
        return updated

    # ---- facts & log ----------------------------------------------------------

    def log_fact(self, scope: str, fact: str) -> dict:
        if scope != "global" and not scope.startswith("entity:"):
            raise ValueError("scope must be 'global' or 'entity:<id>'")
        if scope.startswith("entity:"):
            self.require_entity(scope.split(":", 1)[1])
        self.conn.execute(
            "INSERT INTO facts (scope, fact, created_at) VALUES (?, ?, ?)",
            (scope, fact, time.time()),
        )
        self.conn.commit()
        return {"scope": scope, "fact": fact}

    def facts_visible_to(self, entity_id: str | None) -> list[dict]:
        """Public facts plus private facts for this entity_id. entity_id=None
        (narrator view) sees everything."""
        if entity_id is None:
            rows = self.conn.execute("SELECT scope, fact FROM facts ORDER BY id")
        else:
            rows = self.conn.execute(
                "SELECT scope, fact FROM facts WHERE scope = 'global' OR scope = ? ORDER BY id",
                (f"entity:{entity_id}",),
            )
        return [dict(r) for r in rows]

    def log_event(self, actor_id: str, type_: str, payload: dict) -> None:
        self.conn.execute(
            "INSERT INTO events (actor_id, type, payload_json, created_at) VALUES (?, ?, ?, ?)",
            (actor_id, type_, json.dumps(payload), time.time()),
        )
        self.conn.commit()

    def recent_events(self, limit: int = 10) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        events = [dict(r) for r in rows]
        for e in events:
            e["payload"] = json.loads(e.pop("payload_json"))
        return list(reversed(events))

    # ---- snapshots ----------------------------------------------------------

    def save_snapshot(self, label: str) -> int:
        data = self.export_state()
        cur = self.conn.execute(
            "INSERT INTO snapshots (label, data_json, created_at) VALUES (?, ?, ?)",
            (label, json.dumps(data), time.time()),
        )
        self.conn.commit()
        return cur.lastrowid

    def export_state(self) -> dict[str, Any]:
        return {
            "campaign": self.get_campaign(),
            "entities": [self.get_entity(eid) for eid in self.list_entity_ids()],
            "locations": [self.get_location(lid) for lid in self.list_location_ids()],
            "clocks": [dict(r) for r in self.conn.execute("SELECT * FROM clocks")],
            "facts": [dict(r) for r in self.conn.execute("SELECT scope, fact FROM facts")],
        }
