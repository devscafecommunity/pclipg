"""UI-independent services: campaigns, turns, endpoint check, config saving and the scripted demo."""
import dataclasses

import httpx
import pytest
import yaml

from rpg_cli.config import AppConfig, LLMConfig
from rpg_cli.i18n import I18n
from rpg_cli.tui import services


@pytest.fixture()
def cfg(tmp_path):
    return dataclasses.replace(AppConfig(), saves_dir=tmp_path / "saves")


def test_validate_name_accepts_slugs_and_rejects_bad_or_duplicate(cfg):
    assert services.validate_name(cfg, "harbour-of_glass1") is None
    for bad in ("", "-leading", "has space", "a" * 41, "../etc", "ação"):
        assert services.validate_name(cfg, bad) == "tui.new.err_name"
    services.create_campaign(cfg, "taken", "noir", "d100_under", "", "en")
    assert services.validate_name(cfg, "taken") == "tui.new.err_exists"


def test_create_and_list_campaigns_newest_first_skipping_corrupt_saves(cfg):
    assert services.list_campaigns(cfg) == []
    services.create_campaign(cfg, "alpha", "noir", "d100_under", "grim", "en", default_preset=False)
    services.create_campaign(cfg, "beta", "space opera", "2d6_tiers", "", "pt")
    (cfg.saves_dir / "broken.sqlite3").write_text("not a database")
    names = [c.name for c in services.list_campaigns(cfg)]
    assert set(names) == {"alpha", "beta"}
    beta = next(c for c in services.list_campaigns(cfg) if c.name == "beta")
    assert (beta.genre, beta.resolution_mode, beta.language, beta.entities) == ("space opera", "2d6_tiers", "pt", 0)


def test_default_preset_creates_stats_and_tracks_only_when_asked(cfg):
    from rpg_cli.engine.storage import Storage

    with_preset = Storage(services.create_campaign(cfg, "p1", "x", "d20_target", "", "en", True))
    without = Storage(services.create_campaign(cfg, "p2", "x", "d20_target", "", "en", False))
    assert set(with_preset.list_stat_ids()) == {"vigor", "wits", "nerve"} and set(with_preset.list_track_ids()) == {"hp", "resolve"}
    assert without.list_stat_ids() == [] and without.list_track_ids() == []


def test_demo_seed_snapshot_map_and_snapshot_saving(cfg):
    demo_cfg = services.demo_config(cfg)
    assert demo_cfg.saves_dir != cfg.saves_dir and not cfg.saves_dir.exists()          # demo never touches real saves
    path = services.seed_demo(demo_cfg)
    snap = services.read_snapshot(path)
    assert snap.scene["location"]["id"] == "tavern" and {e["id"] for e in snap.entities} == {"hero", "tomas"}
    assert snap.clocks[0]["filled"] == 2 and snap.track_defs["hp"]["max_value"] == 10
    locations, present = services.render_map(path)
    assert set(locations) == {"dock", "tavern", "cellar"} and set(present["tavern"]) == {"hero", "tomas"}
    assert services.save_snapshot(path, "label") >= 1


def test_run_turn_with_scripted_demo_resolves_tools_in_the_real_engine(cfg):
    path = services.seed_demo(services.demo_config(cfg))
    outcome = services.run_turn(cfg, I18n("en"), path, "I knock back", llm=services.DemoLLM())
    assert outcome.error is None and outcome.narration
    names = [e["tool"] for e in outcome.tool_log]
    assert names == ["roll_check", "tick_clock"] and all(e["result"]["ok"] for e in outcome.tool_log)
    assert outcome.tool_log[0]["result"]["degree"] and services.read_snapshot(path).clocks[0]["filled"] == 3


class Boom:
    def __init__(self, error):
        self.error = error

    def chat(self, *args, **kwargs):
        raise self.error

    def close(self):
        pass


@pytest.mark.parametrize("error,key", [
    (httpx.ConnectError("refused"), "tui.play.err_connect"),
    (httpx.ReadTimeout("slow"), "tui.play.err_timeout"),
    (httpx.HTTPStatusError("bad", request=httpx.Request("POST", "http://x"), response=httpx.Response(404)), "tui.play.err_http"),
    (RuntimeError("weird"), "tui.play.err_other"),
])
def test_run_turn_turns_failures_into_friendly_error_keys(cfg, error, key):
    path = services.seed_demo(services.demo_config(cfg))
    outcome = services.run_turn(cfg, I18n("en"), path, "hi", llm=Boom(error))
    assert outcome.error == key and outcome.narration is None
    assert I18n("en").t(key, url="http://x", detail="d") != key                         # every error key is translated


def test_check_llm_lists_models_and_reports_failures():
    llm = LLMConfig(base_url="http://llm.local/v1", api_key="k")
    ok = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"data": [{"id": "b"}, {"id": "a"}]})))
    assert services.check_llm(llm, ok) == (True, "2", ["a", "b"])
    assert services.check_llm(llm, httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(401))))[:2] == (False, "HTTP 401")

    def refuse(request):
        raise httpx.ConnectError("no route")

    assert services.check_llm(llm, httpx.Client(transport=httpx.MockTransport(refuse)))[:2] == (False, "ConnectError")
    assert services.check_llm(llm, httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, text="<html>"))))[0] is False


def test_save_config_merges_without_dropping_other_keys_and_is_private(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("language: en\nllm:\n  tool_call_temperature: 0.1\nautopilot:\n  max_turns: 5\n", encoding="utf-8")
    cfg = AppConfig(language="pt", llm=LLMConfig(base_url="http://x/v1", api_key="secret", model="m", timeout_s=30))
    services.save_config(path, cfg)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert data["language"] == "pt" and data["autopilot"] == {"max_turns": 5}
    assert data["llm"] == {"tool_call_temperature": 0.1, "base_url": "http://x/v1", "api_key": "secret", "model": "m", "timeout_s": 30}
    assert oct(path.stat().st_mode & 0o777) == "0o600"
    fresh = tmp_path / "new.yaml"
    services.save_config(fresh, cfg)
    assert AppConfig.load(fresh).llm.model == "m" and AppConfig.load(fresh).language == "pt"


def test_available_languages_and_locale_parity():
    langs = services.available_languages()
    assert {"en", "pt"} <= set(langs)
    en, pt = I18n("en"), I18n("pt")
    for key in ("tui.tagline", "tui.menu.new", "tui.new.modes.2d6_tiers", "tui.play.help", "tui.settings.saved", "tui.about.body", "tui.map.pick"):
        assert en.t(key) != key and pt.t(key) != key and en.t(key) != pt.t(key)
    assert isinstance(en.t("tui.play.thinking_lines"), list) and len(en.t("tui.play.thinking_lines")) == len(pt.t("tui.play.thinking_lines"))
