"""The Textual app, driven end to end with Textual's pilot (animations off for determinism)."""
import asyncio
import dataclasses
import time

import pytest
import yaml

from rpg_cli.config import AppConfig
from rpg_cli.tui import PclipgApp, services
from rpg_cli.tui.screens import InfoModal, LoadScreen, MapScreen, MenuScreen, NewCampaignScreen, PlayScreen, SettingsScreen
from rpg_cli.tui.widgets import BANNER, Banner, ClockBar, DiceTray, Gauge, StoryLog, Typed, blend


@pytest.fixture(autouse=True)
def no_animations(monkeypatch):
    monkeypatch.setenv("PCLIPG_NO_ANIM", "1")


@pytest.fixture()
def cfg(tmp_path):
    return dataclasses.replace(AppConfig(), saves_dir=tmp_path / "saves")


def run(coro):
    return asyncio.run(coro)


async def settle(pilot, seconds=0.6):
    await pilot.pause(seconds)


async def press(pilot, app, selector):
    """Activate a button directly: independent of layout/coordinates, so it is stable under slow (traced) runs."""
    from textual.widgets import Button

    app.screen.query_one(selector, Button).press()
    await pilot.pause()


async def wait_until(pilot, predicate, timeout=6.0):
    """Poll instead of sleeping a fixed time: stays stable when the machine is slow or coverage tracing is on."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return True
        await pilot.pause(0.05)
    return predicate()


def story_text(app) -> str:
    return "\n".join(str(w.render()) for w in app.screen.query(".msg"))


def test_menu_lists_actions_and_disables_continue_without_saves(cfg):
    async def scenario():
        app = PclipgApp(cfg)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            assert isinstance(app.screen, MenuScreen)
            menu = app.screen.query_one("#menu")
            ids = [menu.get_option_at_index(i).id for i in range(menu.option_count)]
            assert ids == ["continue", "new", "demo", "settings", "help", "about", "quit"]
            assert menu.get_option("continue").disabled is True
            assert "llama3.1:8b" in str(app.screen.query_one("#menu-status").render())
            await pilot.press("c")                                  # nothing to continue: stays on the menu
            await pilot.pause()
            assert isinstance(app.screen, MenuScreen)

    run(scenario())


def test_language_switch_retranslates_the_menu(cfg):
    async def scenario():
        app = PclipgApp(cfg)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            assert "narrates" in str(app.screen.query_one("#tagline").render())
            await pilot.press("l")
            await pilot.pause()
            assert app.i18n.language == "pt" and "narra" in str(app.screen.query_one("#tagline").render())
            assert "Nova campanha" in str(app.screen.query_one("#menu").get_option("new").prompt)

    run(scenario())


def test_help_about_and_quit(cfg):
    async def scenario():
        app = PclipgApp(cfg)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("h")
            await pilot.pause()
            assert isinstance(app.screen, InfoModal)
            await pilot.press("escape")
            await pilot.pause()
            await pilot.press("a")
            await pilot.pause()
            assert isinstance(app.screen, InfoModal) and "Textual" in app.screen.body_text
            await pilot.press("enter")
            await pilot.pause()
            assert isinstance(app.screen, MenuScreen)
            await pilot.press("q")
            await pilot.pause()
        assert app.return_code in (0, None)

    run(scenario())


def test_new_campaign_wizard_validates_then_creates_and_opens_play(cfg):
    async def scenario():
        app = PclipgApp(cfg)
        async with app.run_test(size=(120, 50)) as pilot:
            await pilot.pause()
            await pilot.press("n")
            await pilot.pause()
            assert isinstance(app.screen, NewCampaignScreen)
            await press(pilot, app, "#create")                            # empty form -> error, nothing created
            await pilot.pause()
            assert "✗" in str(app.screen.query_one("#form-error").render()) and not cfg.saves_dir.exists()
            app.screen.query_one("#name").value = "bad name!"
            app.screen.query_one("#genre").value = "noir"
            await press(pilot, app, "#create")
            await pilot.pause()
            assert isinstance(app.screen, NewCampaignScreen)
            app.screen.query_one("#name").value = "case-one"
            await press(pilot, app, "#create")
            assert await wait_until(pilot, lambda: isinstance(app.screen, PlayScreen))
            created = services.list_campaigns(cfg)
            assert [c.name for c in created] == ["case-one"], created
            assert (created[0].genre, created[0].resolution_mode) == ("noir", "d20_target"), created
            assert await wait_until(pilot, lambda: "empty" in story_text(app))

    run(scenario())


def test_continue_lists_saves_and_opens_the_selected_campaign(cfg):
    services.create_campaign(cfg, "one", "noir", "d100_under", "", "en")
    services.create_campaign(cfg, "two", "sci-fi", "2d6_tiers", "", "en")

    async def scenario():
        app = PclipgApp(cfg)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            assert app.screen.query_one("#menu").get_option("continue").disabled is False
            await pilot.press("c")
            await pilot.pause()
            assert isinstance(app.screen, LoadScreen)
            assert app.screen.query_one("#saves").option_count == 2
            await pilot.press("enter")
            assert await wait_until(pilot, lambda: isinstance(app.screen, PlayScreen))
            await pilot.press("escape")                             # back to the menu
            await pilot.pause()

    run(scenario())


def test_demo_play_flow_with_dice_tools_sidebar_commands_and_map(cfg):
    async def scenario():
        app = PclipgApp(cfg, demo=True)
        async with app.run_test(size=(130, 42)) as pilot:
            assert await wait_until(pilot, lambda: isinstance(app.screen, PlayScreen) and bool(app.screen.query(Gauge)))
            gauge = app.screen.query(Gauge).first()
            assert gauge.fraction == pytest.approx(0.9)             # hero hp 9/10 shown from the engine state
            clocks = list(app.screen.query(ClockBar))
            assert len(clocks) == 1
            await pilot.press(*"I knock back", "enter")
            assert await wait_until(pilot, lambda: "3/6" in str(clocks[0].render()) and not app.screen._busy and "total" in str(app.screen.query_one(DiceTray).render()))
            text = story_text(app)
            assert "▸ I knock back" in text and "roll_check" in text and "tick_clock" in text
            assert "Old Tomas" in text or "knock" in text or "fog" in text                 # one of the scripted narrations
            assert "total" in str(app.screen.query_one(DiceTray).render())                   # dice settled on the engine's result
            assert "3/6" in str(clocks[0].render())                                          # clock advanced by the tool call
            await pilot.press(*"/who", "enter")
            await pilot.pause()
            assert "Mara Vance" in story_text(app)
            await pilot.press(*"/save", "enter")
            await pilot.pause()
            assert "Snapshot #" in story_text(app)
            await pilot.press(*"/bogus", "enter")
            await pilot.pause()
            assert "/bogus" in story_text(app)
            await pilot.press(*"/help", "enter")
            await pilot.pause()
            assert "/map" in story_text(app)
            await pilot.press("f2")
            assert await wait_until(pilot, lambda: isinstance(app.screen, MapScreen) and bool(list(_walk(app.screen.query_one("#map-tree").root))))
            tree = app.screen.query_one("#map-tree")
            assert any("★" in str(n.label) for n in _walk(tree.root))                         # current location marked
            await pilot.press("escape")
            await pilot.pause()
            await pilot.press(*"/menu", "enter")
            await pilot.pause()
            assert isinstance(app.screen, MenuScreen)

    run(scenario())


def _walk(node):
    for child in node.children:
        yield child
        yield from _walk(child)


def test_play_shows_friendly_error_when_the_llm_is_unreachable(cfg):
    services.create_campaign(cfg, "offline", "noir", "d20_target", "", "en")
    cfg.llm.base_url = "http://127.0.0.1:9/v1"            # nothing listens here

    async def scenario():
        app = PclipgApp(cfg)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("c", "enter")
            assert await wait_until(pilot, lambda: isinstance(app.screen, PlayScreen))
            await pilot.press(*"hello", "enter")
            assert await wait_until(pilot, lambda: "Could not reach the LLM" in story_text(app), timeout=10)
            assert app.screen._busy is False                  # input is usable again

    run(scenario())


def test_settings_test_connection_and_save(cfg, tmp_path, monkeypatch):
    monkeypatch.setattr(services, "check_llm", lambda llm, client=None: (True, "3", ["a", "b", "c"]))
    path = tmp_path / "config.yaml"

    async def scenario():
        app = PclipgApp(cfg, config_path=path)
        async with app.run_test(size=(120, 50)) as pilot:
            await pilot.pause()
            await pilot.press("s")
            await pilot.pause()
            assert isinstance(app.screen, SettingsScreen)
            app.screen.query_one("#model").value = "qwen2.5:14b"
            app.screen.query_one("#base_url").value = "http://box:8080/v1/"
            await press(pilot, app, "#test")
            assert await wait_until(pilot, lambda: "3 model(s)" in str(app.screen.query_one("#settings-msg").render()))
            await press(pilot, app, "#save")
            await pilot.pause()
            assert "Saved to" in str(app.screen.query_one("#settings-msg").render())
            await press(pilot, app, "#back")
            await pilot.pause()
            assert isinstance(app.screen, MenuScreen) and "qwen2.5:14b" in str(app.screen.query_one("#menu-status").render())

    run(scenario())
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert data["llm"]["model"] == "qwen2.5:14b" and data["llm"]["base_url"] == "http://box:8080/v1"


def test_settings_reports_connection_failure(cfg, monkeypatch):
    monkeypatch.setattr(services, "check_llm", lambda llm, client=None: (False, "ConnectError", []))

    async def scenario():
        app = PclipgApp(cfg)
        async with app.run_test(size=(120, 50)) as pilot:
            await pilot.pause()
            await pilot.press("s")
            await pilot.pause()
            await press(pilot, app, "#test")
            assert await wait_until(pilot, lambda: "ConnectError" in str(app.screen.query_one("#settings-msg").render()))

    run(scenario())


# ---------- widgets ----------
def test_banner_is_aligned_and_gradient_blends():
    assert len({len(row) for row in BANNER}) == 1 and len(BANNER) == 6
    assert blend((0, 0, 0), (255, 255, 255), 0.0) == "#000000" and blend((0, 0, 0), (255, 255, 255), 1.0) == "#ffffff"


def test_widgets_animate_when_animations_are_on(cfg, monkeypatch):
    monkeypatch.delenv("PCLIPG_NO_ANIM")
    from textual.app import App

    class Host(App):
        def compose(self):
            yield Banner()
            yield StoryLog(id="log")
            yield Gauge("hp", 10, 0, 10)

    async def scenario():
        app = Host()
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            banner = app.query_one(Banner)
            before = banner.phase
            await pilot.pause(0.3)
            assert banner.phase > before                                  # the light sweep is moving
            log = app.query_one("#log", StoryLog)
            typed = log.typed("x" * 400)
            await pilot.pause(0.1)
            assert typed.typing and 0 < typed.shown < 400 and log.is_typing()
            log.skip_typing()
            assert typed.shown == 400 and not log.is_typing()
            gauge = app.query_one(Gauge)
            gauge.set_value(2)
            await pilot.pause(1.0)
            assert gauge.fraction == pytest.approx(0.2, abs=0.01)         # glided down to the new value

    run(scenario())


def test_gauge_colour_follows_level_and_dice_tray_settles(cfg):
    from textual.app import App

    class Host(App):
        def compose(self):
            yield Gauge("hp", 9, 0, 10)
            yield Gauge("hp", 1, 0, 10)
            yield DiceTray()

    async def scenario():
        app = Host()
        async with app.run_test(size=(80, 20)) as pilot:
            await pilot.pause()
            high, low = app.query(Gauge)
            assert high.render().plain.endswith("9/10") and low.render().plain.endswith("1/10")
            tray = app.query_one(DiceTray)
            await tray.roll({"resolution_mode": "2d6_tiers", "rolls": [3, 4], "total": 7, "difficulty": 7, "degree": "partial"})
            assert "3 4" in tray.render().plain and "partial" in tray.render().plain

    run(scenario())
