import pytest

from rpg_cli.engine.storage import Storage
from rpg_cli.tools.handlers import ToolRouter


@pytest.fixture
def router(tmp_path):
    storage = Storage(tmp_path / "campaign.sqlite3")
    r = ToolRouter(storage)
    yield r
    storage.close()


def test_init_ruleset_via_tool(router):
    out = router.dispatch("init_ruleset", {
        "name": "Test", "genre": "noir", "resolution_mode": "d20_target",
        "stats": ["wits"], "tracks": [{"id": "hp", "min": 0, "max": 10, "on_zero": "down"}],
    })
    assert out["ok"] is True
    assert out["campaign"]["genre"] == "noir"


def test_init_ruleset_invalid_resolution_mode(router):
    out = router.dispatch("init_ruleset", {
        "name": "Test", "genre": "noir", "resolution_mode": "not_a_mode",
    })
    assert out["ok"] is False
    assert out["error"] == "invalid_resolution_mode"


def test_upsert_entity_via_tool(router):
    out = router.dispatch("upsert_entity", {
        "id": "pc1", "name": "Aria", "role": "pc", "controller": "human",
        "stats": [{"key": "wits", "value": 5}],
        "tracks": [{"key": "hp", "value": 10}],
    })
    assert out["ok"] is True
    assert out["entity"]["stats"] == {"wits": 5}


def test_modify_track_unknown_entity_returns_error_contract(router):
    router.dispatch("init_ruleset", {
        "name": "Test", "genre": "noir", "resolution_mode": "d20_target",
        "tracks": [{"id": "hp", "min": 0, "max": 10, "on_zero": "down"}],
    })
    out = router.dispatch("modify_track", {"entity_id": "ghost", "track_id": "hp", "delta": -1})
    assert out["ok"] is False
    assert out["error"] == "entity_not_found"
    assert "valid_ids" in out


def test_roll_check_via_tool_full_flow(router):
    router.dispatch("init_ruleset", {
        "name": "Test", "genre": "noir", "resolution_mode": "d20_target",
        "stats": ["wits"], "tracks": [],
    })
    router.dispatch("upsert_entity", {
        "id": "pc1", "name": "Aria", "role": "pc", "controller": "human",
        "stats": [{"key": "wits", "value": 5}],
    })
    out = router.dispatch("roll_check", {
        "entity_id": "pc1", "stat_id": "wits", "difficulty": 10, "context": "pick a lock",
    })
    assert out["ok"] is True
    assert out["degree"] in {"crit_fail", "fail", "success", "crit_success"}


def test_roll_check_unknown_stat_returns_valid_ids(router):
    router.dispatch("init_ruleset", {
        "name": "Test", "genre": "noir", "resolution_mode": "d20_target", "stats": ["wits"],
    })
    router.dispatch("upsert_entity", {
        "id": "pc1", "name": "Aria", "role": "pc", "controller": "human",
        "stats": [{"key": "wits", "value": 5}],
    })
    out = router.dispatch("roll_check", {"entity_id": "pc1", "stat_id": "charisma", "difficulty": 10})
    assert out["ok"] is False
    assert out["error"] == "stat_not_found"
    assert out["valid_ids"] == ["wits"]


def test_upsert_location_and_move_entity_via_tools(router):
    router.dispatch("upsert_location", {"id": "room_a", "name": "Room A"})
    router.dispatch("upsert_location", {"id": "room_b", "name": "Room B", "connections": ["room_a"]})
    router.dispatch("upsert_entity", {"id": "pc1", "name": "Aria", "role": "pc", "controller": "human"})
    out = router.dispatch("move_entity", {"entity_id": "pc1", "location_id": "room_b"})
    assert out["ok"] is True
    assert out["location"]["id"] == "room_b"


def test_move_entity_unknown_location_returns_error(router):
    router.dispatch("upsert_entity", {"id": "pc1", "name": "Aria", "role": "pc", "controller": "human"})
    out = router.dispatch("move_entity", {"entity_id": "pc1", "location_id": "nowhere"})
    assert out["ok"] is False
    assert out["error"] == "location_not_found"


def test_tick_clock_via_tool(router):
    out = router.dispatch("tick_clock", {"clock_id": "threat", "title": "Threat", "segments": 4, "delta": 2})
    assert out["ok"] is True
    assert out["filled"] == 2
    assert out["complete"] is False


def test_log_fact_via_tool_invalid_scope(router):
    out = router.dispatch("log_fact", {"scope": "bogus", "fact": "x"})
    assert out["ok"] is False
    assert out["error"] == "invalid_args"


def test_unknown_tool_name(router):
    out = router.dispatch("delete_everything", {})
    assert out["ok"] is False
    assert out["error"] == "unknown_tool"
