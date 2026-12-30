import pytest

from rpg_cli.engine.storage import Storage
from rpg_cli.i18n import I18n
from rpg_cli.llm.roles import narrator_context, narrator_system_prompt, player_context, player_system_prompt


@pytest.fixture
def storage(tmp_path):
    s = Storage(tmp_path / "campaign.sqlite3")
    s.init_ruleset(name="Test", genre="noir", resolution_mode="d20_target", tone="grim")
    s.upsert_entity(id="pc1", name="Aria", role="pc", controller="llm_player", bio="A detective.")
    s.upsert_location(id="office", name="Office")
    s.move_entity("pc1", "office")
    s.log_fact("global", "It's raining.")
    s.log_fact("entity:pc1", "You owe money to a loan shark.")
    yield s
    s.close()


def test_narrator_system_prompt_contains_genre_and_language(storage):
    i18n = I18n("en")
    prompt = narrator_system_prompt(i18n, storage)
    assert "noir" in prompt
    assert "grim" in prompt
    assert "en" in prompt


def test_player_system_prompt_contains_entity_name(storage):
    i18n = I18n("pt")
    prompt = player_system_prompt(i18n, storage, "pc1")
    assert "Aria" in prompt
    assert "pt" in prompt


def test_narrator_context_sees_all_facts(storage):
    ctx = narrator_context(storage)
    assert len(ctx["facts"]) == 2


def test_player_context_sees_only_own_and_global_facts_and_scene(storage):
    ctx = player_context(storage, "pc1")
    assert len(ctx["facts"]) == 2  # global + its own
    assert ctx["self"]["id"] == "pc1"
    assert ctx["scene"]["location"]["id"] == "office"
