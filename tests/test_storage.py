import pytest

from rpg_cli.engine.storage import NotFoundError, Storage


@pytest.fixture
def storage(tmp_path):
    s = Storage(tmp_path / "campaign.sqlite3")
    yield s
    s.close()


def test_init_ruleset_and_get_campaign(storage):
    storage.init_ruleset(
        name="Test Campaign",
        genre="cosmic horror",
        resolution_mode="d100_under",
        tone="grim",
        language="en",
        stats=[{"id": "nerve", "label": "Nerve"}],
        tracks=[{"id": "sanity", "min": 0, "max": 100, "on_zero": "panic"}],
    )
    campaign = storage.get_campaign()
    assert campaign["name"] == "Test Campaign"
    assert campaign["resolution_mode"] == "d100_under"
    assert storage.list_stat_ids() == ["nerve"]
    assert storage.get_track_def("sanity")["max_value"] == 100


def test_upsert_entity_and_get(storage):
    storage.upsert_entity(
        id="pc_aria", name="Aria", role="pc", controller="human",
        bio="A diver.", stats={"nerve": 10}, tracks={"sanity": 80},
    )
    entity = storage.get_entity("pc_aria")
    assert entity["name"] == "Aria"
    assert entity["stats"] == {"nerve": 10}
    assert entity["tracks"] == {"sanity": 80}


def test_modify_track_clamps_to_bounds(storage):
    storage.init_ruleset(
        name="c", genre="g", resolution_mode="d20_target",
        tracks=[{"id": "hp", "min": 0, "max": 10, "on_zero": "down"}],
    )
    storage.upsert_entity(id="pc1", name="P", role="pc", controller="human", tracks={"hp": 10})
    result = storage.modify_track("pc1", "hp", -5, reason="hit")
    assert result["new_value"] == 5
    assert result["triggered_on_zero"] is False

    result2 = storage.modify_track("pc1", "hp", -100, reason="big hit")
    assert result2["new_value"] == 0
    assert result2["triggered_on_zero"] is True
    assert result2["on_zero_label"] == "down"


def test_modify_track_unknown_entity_raises_not_found(storage):
    storage.init_ruleset(
        name="c", genre="g", resolution_mode="d20_target",
        tracks=[{"id": "hp", "min": 0, "max": 10, "on_zero": "down"}],
    )
    with pytest.raises(NotFoundError):
        storage.modify_track("ghost", "hp", -1)


def test_locations_connections_and_move(storage):
    storage.upsert_location(id="room_a", name="Room A", connections=["room_b"])
    storage.upsert_location(id="room_b", name="Room B")
    storage.upsert_entity(id="pc1", name="P", role="pc", controller="human")

    scene = storage.move_entity("pc1", "room_b")
    assert scene["location"]["id"] == "room_b"
    assert "pc1" in scene["entities_present"]

    loc_a = storage.get_location("room_a")
    assert "room_b" in loc_a["connections"]
    loc_b = storage.get_location("room_b")
    assert "room_a" in loc_b["connections"]  # bidirectional


def test_move_entity_unknown_location_raises(storage):
    storage.upsert_entity(id="pc1", name="P", role="pc", controller="human")
    with pytest.raises(NotFoundError):
        storage.move_entity("pc1", "nowhere")


def test_tick_clock_create_and_advance_and_complete(storage):
    c1 = storage.tick_clock("threat", title="Threat", segments=4, delta=1)
    assert c1["filled"] == 1
    assert c1["complete"] is False
    c2 = storage.tick_clock("threat", delta=10)
    assert c2["filled"] == 4
    assert c2["complete"] is True


def test_log_fact_scopes_and_visibility(storage):
    storage.upsert_entity(id="pc1", name="P", role="pc", controller="human")
    storage.log_fact("global", "The sky is red.")
    storage.log_fact("entity:pc1", "You are secretly a spy.")

    visible_to_pc1 = storage.facts_visible_to("pc1")
    assert len(visible_to_pc1) == 2

    visible_to_narrator = storage.facts_visible_to(None)
    assert len(visible_to_narrator) == 2

    storage.upsert_entity(id="pc2", name="Q", role="pc", controller="human")
    visible_to_pc2 = storage.facts_visible_to("pc2")
    assert len(visible_to_pc2) == 1  # only the global fact


def test_log_fact_invalid_scope_raises(storage):
    with pytest.raises(ValueError):
        storage.log_fact("not_a_valid_scope", "x")


def test_save_snapshot_roundtrip(storage):
    storage.upsert_entity(id="pc1", name="P", role="pc", controller="human")
    snap_id = storage.save_snapshot("checkpoint-1")
    assert isinstance(snap_id, int)
    rows = storage.conn.execute("SELECT * FROM snapshots WHERE id = ?", (snap_id,)).fetchall()
    assert len(rows) == 1


def test_event_log_append_only(storage):
    storage.upsert_entity(id="pc1", name="P", role="pc", controller="human")
    storage.log_fact("global", "fact one")
    events = storage.recent_events(limit=10)
    types = [e["type"] for e in events]
    assert "upsert_entity" in types
