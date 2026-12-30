"""Map rendering and graph queries over the location graph stored in
Storage. Genre-agnostic by design: a "location" is just a node with a
description and tags, equally valid for a dungeon room, a starship deck, or
a city district.
"""
from __future__ import annotations

from collections import deque

from rpg_cli.engine.storage import Storage


def neighbors(storage: Storage, location_id: str) -> list[str]:
    location = storage.get_location(location_id)
    if location is None:
        return []
    return location["connections"]


def bfs_path(storage: Storage, start_id: str, goal_id: str) -> list[str] | None:
    if storage.get_location(start_id) is None or storage.get_location(goal_id) is None:
        return None
    frontier = deque([[start_id]])
    seen = {start_id}
    while frontier:
        path = frontier.popleft()
        node = path[-1]
        if node == goal_id:
            return path
        for nxt in neighbors(storage, node):
            if nxt not in seen:
                seen.add(nxt)
                frontier.append(path + [nxt])
    return None


def render_ascii(storage: Storage) -> str:
    """Simple text graph render: one line per location with its connections
    and the entities currently present. Works for any node count/topology —
    no attempt at 2D layout, which doesn't generalize across genres."""
    lines = []
    for loc_id in storage.list_location_ids():
        loc = storage.get_location(loc_id)
        scene = storage.scene_context(loc_id)
        present = ", ".join(scene["entities_present"]) or "-"
        conns = ", ".join(loc["connections"]) or "-"
        tags = ", ".join(loc["tags"]) or "-"
        lines.append(
            f"[{loc_id}] {loc['name']}\n"
            f"    tags: {tags}\n"
            f"    -> {conns}\n"
            f"    here: {present}"
        )
    return "\n".join(lines) if lines else "(no locations yet)"
