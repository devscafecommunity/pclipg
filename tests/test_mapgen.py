import pytest

from rpg_cli.engine import mapgen
from rpg_cli.engine.storage import Storage


@pytest.fixture
def storage(tmp_path):
    s = Storage(tmp_path / "campaign.sqlite3")
    yield s
    s.close()


def test_neighbors_empty_for_unknown_location(storage):
    assert mapgen.neighbors(storage, "nowhere") == []


def test_neighbors_returns_connections(storage):
    storage.upsert_location(id="a", name="A", connections=["b"])
    storage.upsert_location(id="b", name="B")
    assert mapgen.neighbors(storage, "a") == ["b"]


def test_bfs_path_finds_shortest_route(storage):
    storage.upsert_location(id="a", name="A", connections=["b"])
    storage.upsert_location(id="b", name="B", connections=["c"])
    storage.upsert_location(id="c", name="C")
    path = mapgen.bfs_path(storage, "a", "c")
    assert path == ["a", "b", "c"]


def test_bfs_path_none_when_unreachable_or_unknown(storage):
    storage.upsert_location(id="a", name="A")
    storage.upsert_location(id="isolated", name="Isolated")
    assert mapgen.bfs_path(storage, "a", "isolated") is None
    assert mapgen.bfs_path(storage, "a", "ghost") is None


def test_render_ascii_empty(storage):
    assert mapgen.render_ascii(storage) == "(no locations yet)"


def test_render_ascii_includes_name_tags_connections_and_entities(storage):
    storage.upsert_location(id="a", name="Room A", connections=["b"], tags=["dark"])
    storage.upsert_location(id="b", name="Room B")
    storage.upsert_entity(id="pc1", name="Hero", role="pc", controller="human")
    storage.move_entity("pc1", "a")

    out = mapgen.render_ascii(storage)
    assert "[a] Room A" in out
    assert "dark" in out
    assert "-> b" in out
    assert "here: pc1" in out
