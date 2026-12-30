"""Screens: menu, new-campaign wizard, campaign list, play, map, settings and info pop-ups."""
from __future__ import annotations

import itertools
from pathlib import Path

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, Checkbox, Input, Label, OptionList, Select, Static, Tree
from textual.widgets.option_list import Option

from rpg_cli.engine import dice
from rpg_cli.tui import services
from rpg_cli.tui.widgets import Banner, ClockBar, DiceTray, Gauge, StoryLog, animations_on

SPINNER = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"


class AppScreen(Screen):
    """Base with a shortcut to translations and a fade-in on entry."""

    def t(self, key: str, **kwargs) -> str:
        return self.app.i18n.t(key, **kwargs)

    def on_mount(self) -> None:
        if animations_on(self):
            self.styles.opacity = 0.0
            self.styles.animate("opacity", 1.0, duration=0.35)


class InfoModal(ModalScreen):
    BINDINGS = [Binding("escape", "dismiss", "close"), Binding("enter", "dismiss", "close")]

    def __init__(self, title: str, body: str):
        super().__init__()
        self.title_text, self.body_text = title, body

    def compose(self) -> ComposeResult:
        with Vertical(id="info-box"):
            yield Static(Text(self.title_text, style="bold #ffd166"))
            yield Static(Text(self.body_text), classes="hint")
            yield Static(Text(self.app.i18n.t("tui.common.close_hint"), style="#8a86a8"), classes="hint")

    def action_dismiss(self) -> None:  # type: ignore[override]
        self.dismiss()


# ======================= menu =======================
class MenuScreen(AppScreen):
    BINDINGS = [Binding("n", "new", show=False), Binding("c", "continue_", show=False), Binding("d", "demo", show=False),
                Binding("s", "settings", show=False), Binding("l", "language", show=False), Binding("h", "help", show=False),
                Binding("a", "about", show=False), Binding("q", "quit_app", show=False)]

    def compose(self) -> ComposeResult:
        with Vertical(id="menu-root"):
            with Vertical(id="menu-box"):
                yield Banner()
                yield Static(id="tagline")
                yield OptionList(id="menu")
                yield Static(id="menu-status")
                yield Static(id="menu-keys")

    def on_mount(self) -> None:
        super().on_mount()
        self.refresh_texts()
        self.query_one("#menu", OptionList).focus()
        self._type_tagline()

    def _type_tagline(self) -> None:
        full, tag = self.t("tui.tagline"), self.query_one("#tagline", Static)
        if not animations_on(self):
            tag.update(full)
            return
        counter = itertools.count(1)

        def step() -> None:
            n = next(counter)
            tag.update(full[:n] + ("▌" if n < len(full) else ""))
            if n >= len(full):
                timer.stop()
        timer = self.set_interval(0.025, step)

    def refresh_texts(self) -> None:
        menu = self.query_one("#menu", OptionList)
        menu.clear_options()
        has_saves = bool(services.list_campaigns(self.app.cfg))
        menu.add_options([
            Option(self.t("tui.menu.continue"), id="continue", disabled=not has_saves),
            Option(self.t("tui.menu.new"), id="new"),
            Option(self.t("tui.menu.demo"), id="demo"),
            Option(self.t("tui.menu.settings"), id="settings"),
            Option(self.t("tui.menu.help"), id="help"),
            Option(self.t("tui.menu.about"), id="about"),
            Option(self.t("tui.menu.quit"), id="quit"),
        ])
        menu.highlighted = 0 if not has_saves else 0
        llm = self.app.cfg.llm
        self.query_one("#menu-status", Static).update(Text(self.t("tui.menu.status", model=llm.model, url=llm.base_url, language=self.app.i18n.language)))
        self.query_one("#menu-keys", Static).update(Text(self.t("tui.menu.keys")))
        if not has_saves:
            menu.highlighted = 1

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        getattr(self, f"action_{ {'continue': 'continue_', 'quit': 'quit_app'}.get(event.option.id, event.option.id) }")()

    def action_new(self) -> None:
        self.app.push_screen(NewCampaignScreen())

    def action_continue_(self) -> None:
        if services.list_campaigns(self.app.cfg):
            self.app.push_screen(LoadScreen())

    def action_demo(self) -> None:
        cfg = services.demo_config(self.app.cfg)
        path = services.seed_demo(cfg)
        self.app.push_screen(PlayScreen("demo", path, llm=services.DemoLLM()))

    def action_settings(self) -> None:
        self.app.push_screen(SettingsScreen())

    def action_language(self) -> None:
        languages = services.available_languages()
        nxt = languages[(languages.index(self.app.i18n.language) + 1) % len(languages)] if self.app.i18n.language in languages else "en"
        self.app.set_language(nxt)
        self.refresh_texts()
        self._type_tagline()

    def action_help(self) -> None:
        self.app.push_screen(InfoModal(self.t("tui.help.title"), self.t("tui.help.body")))

    def action_about(self) -> None:
        self.app.push_screen(InfoModal(self.t("tui.about.title"), self.t("tui.about.body")))

    def action_quit_app(self) -> None:
        self.app.exit()

    def on_screen_resume(self) -> None:
        self.refresh_texts()


# ======================= new campaign =======================
class NewCampaignScreen(AppScreen):
    BINDINGS = [Binding("escape", "back", show=False)]
    MODES = list(dice.RESOLUTION_MODES)

    def compose(self) -> ComposeResult:
        with Vertical(classes="form-screen"):
            with VerticalScroll(classes="form"):
                yield Static(self.t("tui.new.title"), classes="form-title")
                yield Label(self.t("tui.new.name"))
                yield Input(placeholder=self.t("tui.new.name_ph"), id="name", max_length=40)
                yield Label(self.t("tui.new.genre"))
                yield Input(placeholder=self.t("tui.new.genre_ph"), id="genre")
                yield Label(self.t("tui.new.tone"))
                yield Input(placeholder=self.t("tui.new.tone_ph"), id="tone")
                yield Label(self.t("tui.new.mode"))
                yield Select([(self.t(f"tui.new.modes.{m}"), m) for m in self.MODES], value="d20_target", allow_blank=False, id="mode")
                yield Label(self.t("tui.new.language"))
                yield Select([(code, code) for code in services.available_languages()], value=self._lang(), allow_blank=False, id="language")
                yield Checkbox(self.t("tui.new.preset"), value=True, id="preset")
                yield Static("", id="form-error", classes="error")
                with Horizontal(classes="buttons"):
                    yield Button(self.t("tui.common.cancel"), id="cancel")
                    yield Button(self.t("tui.new.create"), id="create", variant="primary")

    def _lang(self) -> str:
        return self.app.i18n.language if self.app.i18n.language in services.available_languages() else "en"

    def on_mount(self) -> None:
        super().on_mount()
        self.query_one("#name", Input).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "cancel":
            self.action_back()
        elif event.button.id == "create":
            self._create()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self._create()

    def _create(self) -> None:
        name = self.query_one("#name", Input).value.strip()
        genre = self.query_one("#genre", Input).value.strip()
        error = services.validate_name(self.app.cfg, name) or (None if genre else "tui.new.err_genre")
        if error:
            self.query_one("#form-error", Static).update(Text("✗ " + self.t(error)))
            return
        path = services.create_campaign(self.app.cfg, name, genre, self.query_one("#mode", Select).value, self.query_one("#tone", Input).value.strip(),
                                        self.query_one("#language", Select).value, self.query_one("#preset", Checkbox).value)
        self.app.switch_screen(PlayScreen(name, path))

    def action_back(self) -> None:
        self.app.pop_screen()


# ======================= load =======================
class LoadScreen(AppScreen):
    BINDINGS = [Binding("escape", "back", show=False)]

    def compose(self) -> ComposeResult:
        with Vertical(classes="form-screen"):
            with Vertical(classes="form"):
                yield Static(self.t("tui.load.title"), classes="form-title")
                yield OptionList(id="saves")
                yield Static(self.t("tui.common.close_hint"), classes="hint")

    def on_mount(self) -> None:
        super().on_mount()
        saves = self.query_one("#saves", OptionList)
        for info in services.list_campaigns(self.app.cfg):
            saves.add_option(Option(self.t("tui.load.row", name=info.name, genre=info.genre, mode=info.resolution_mode,
                                           entities=info.entities, locations=info.locations), id=info.name))
        saves.focus()
        saves.highlighted = 0

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        name = str(event.option.id)
        self.app.switch_screen(PlayScreen(name, services.db_path(self.app.cfg, name)))

    def action_back(self) -> None:
        self.app.pop_screen()


# ======================= play =======================
class PlayScreen(AppScreen):
    BINDINGS = [Binding("escape", "back", show=False), Binding("ctrl+s", "snapshot", show=False), Binding("f2", "map", show=False),
                Binding("f1", "help", show=False)]

    def __init__(self, name: str, path: Path, llm=None):
        super().__init__()
        self.campaign, self.path, self.llm = name, path, llm
        self._busy = False
        self._gauges: dict[tuple[str, str], Gauge] = {}
        self._clocks: dict[str, ClockBar] = {}
        self._spin = itertools.cycle(SPINNER)
        self._spin_timer = None
        self._lines: list[str] = []

    def compose(self) -> ComposeResult:
        with Horizontal(id="play"):
            with Vertical(id="main"):
                yield Static(id="play-title")
                yield StoryLog(id="story")
                yield DiceTray(id="dice")
                yield Static(id="thinking")
                yield Input(placeholder=self.t("tui.play.input_ph"), id="action")
            with VerticalScroll(id="side"):
                with Vertical(classes="panel"):
                    yield Static(self.t("tui.play.scene"), classes="panel-title")
                    yield Static(id="scene")
                with Vertical(classes="panel", id="party-panel"):
                    yield Static(self.t("tui.play.party"), classes="panel-title")
                with Vertical(classes="panel", id="clock-panel"):
                    yield Static(self.t("tui.play.clocks"), classes="panel-title")
                with Vertical(classes="panel"):
                    yield Static(self.t("tui.play.events"), classes="panel-title")
                    yield Static(id="events")

    def on_mount(self) -> None:
        super().on_mount()
        self.query_one("#play-title", Static).update(Text("◈ " + self.t("tui.play.title", name=self.campaign) + "  ·  " + str(services.read_snapshot(self.path).campaign.get("resolution_mode", ""))))
        story = self.query_one("#story", StoryLog)
        story.line(self.t("tui.play.welcome"), "system", "#ffd166")
        self._refresh_sidebar()
        if not self._snapshot_has_world:
            story.line(self.t("tui.play.empty_world"), "tool")
        self.query_one("#action", Input).focus()

    # ---- sidebar ----
    _snapshot_has_world = False

    def _refresh_sidebar(self) -> None:
        snap = services.read_snapshot(self.path)
        self._snapshot_has_world = bool(snap.entities or snap.scene)
        scene = self.query_one("#scene", Static)
        if snap.scene and snap.scene["location"]:
            loc = snap.scene["location"]
            here = ", ".join(snap.scene["entities_present"]) or "—"
            scene.update(Text(f"{loc['name']}\n{loc.get('description', '')}\n→ {', '.join(loc['connections']) or '—'}\n⚑ {here}"))
        else:
            scene.update(Text(self.t("tui.play.no_scene"), style="#8a86a8"))
        party = self.query_one("#party-panel", Vertical)
        for entity in snap.entities:
            if not entity["tracks"]:
                continue
            for track, value in entity["tracks"].items():
                key = (entity["id"], track)
                definition = snap.track_defs.get(track, {})
                if key in self._gauges:
                    self._gauges[key].set_value(value)
                else:
                    if not any(k[0] == entity["id"] for k in self._gauges):
                        party.mount(Static(Text(f"{entity['name']}", style="bold #ffd166"), classes="entity-name"))
                    gauge = Gauge(track, value, definition.get("min_value", 0), definition.get("max_value", max(10, value)))
                    self._gauges[key] = gauge
                    party.mount(gauge)
        clocks = self.query_one("#clock-panel", Vertical)
        for clock in snap.clocks:
            if clock["id"] in self._clocks:
                self._clocks[clock["id"]].set(clock["title"], clock["filled"], clock["segments"])
            else:
                bar = ClockBar(clock["title"], clock["filled"], clock["segments"])
                self._clocks[clock["id"]] = bar
                clocks.mount(bar)
        self.query_one("#events", Static).update(Text("\n".join(f"· {e['type']}" for e in snap.events[-5:]) or "—", style="#8a86a8"))

    # ---- input ----
    def on_input_submitted(self, event: Input.Submitted) -> None:
        text = event.value.strip()
        event.input.value = ""
        story = self.query_one("#story", StoryLog)
        if not text:
            story.skip_typing()
            return
        if text.startswith("/"):
            self._command(text)
            return
        if self._busy:
            return
        story.skip_typing()
        story.line("▸ " + text, "you")
        self._begin(text)

    def _command(self, text: str) -> None:
        story = self.query_one("#story", StoryLog)
        cmd = text.split()[0].lower()
        if cmd == "/help":
            story.line(self.t("tui.play.help"), "system", "#ffd166")
        elif cmd == "/map":
            self.action_map()
        elif cmd == "/who":
            snap = services.read_snapshot(self.path)
            story.line("\n".join(f"[{e['id']}] {e['name']} ({e['role']}, {e['controller']})" for e in snap.entities) or "—", "tool")
        elif cmd == "/save":
            self.action_snapshot()
        elif cmd in ("/menu", "/back"):
            self.action_back()
        elif cmd == "/quit":
            self.app.exit()
        else:
            story.line(self.t("tui.play.unknown_cmd", cmd=cmd), "error-line")

    # ---- turn ----
    def _begin(self, text: str) -> None:
        self._busy = True
        thinking = self.query_one("#thinking", Static)
        lines = self.t("tui.play.thinking_lines")
        phrase = itertools.cycle(lines if isinstance(lines, list) else [str(lines)])
        current = {"text": next(phrase), "tick": 0}

        def spin() -> None:
            current["tick"] += 1
            if current["tick"] % 14 == 0:
                current["text"] = next(phrase)
            thinking.update(Text(f"{next(self._spin)} {current['text']}"))
        spin()
        if animations_on(self):
            self._spin_timer = self.set_interval(0.08, spin)
        self.run_worker(lambda: self._work(text), thread=True, exclusive=True, name="turn")

    def _work(self, text: str) -> None:
        outcome = services.run_turn(self.app.cfg, self.app.i18n, self.path, text, llm=self.llm)
        self.app.call_from_thread(self._arrived, outcome)

    def _arrived(self, outcome: services.TurnOutcome) -> None:
        if self._spin_timer is not None:
            self._spin_timer.stop()
            self._spin_timer = None
        self.query_one("#thinking", Static).update("")
        self.run_worker(self._present(outcome), name="present")

    async def _present(self, outcome: services.TurnOutcome) -> None:
        story = self.query_one("#story", StoryLog)
        if outcome.error:
            story.line("✗ " + self.t(outcome.error, url=self.app.cfg.llm.base_url, detail=outcome.error_detail), "error-line")
        else:
            for entry in outcome.tool_log:
                result = entry["result"]
                ok = bool(result.get("ok"))
                story.line(f"{'✓' if ok else '✗'} {entry['tool']}  {_summarize(result)}", "tool" if ok else "tool-bad")
                if entry["tool"] == "roll_check" and ok:
                    await self.query_one("#dice", DiceTray).roll(result)
            if outcome.narration:
                story.typed(outcome.narration)
            elif not outcome.tool_log:
                story.line(self.t("tui.play.no_reply"), "tool")
        self._busy = False
        self._refresh_sidebar()
        self.query_one("#action", Input).focus()

    # ---- actions ----
    def action_snapshot(self) -> None:
        snapshot_id = services.save_snapshot(self.path, f"manual-{self.campaign}")
        self.query_one("#story", StoryLog).line(self.t("tui.play.saved", id=snapshot_id), "system", "#ffd166")

    def action_map(self) -> None:
        self.app.push_screen(MapScreen(self.path))

    def action_help(self) -> None:
        self.app.push_screen(InfoModal(self.t("tui.help.title"), self.t("tui.help.body")))

    def action_back(self) -> None:
        story = self.query_one("#story", StoryLog)
        if story.is_typing():
            story.skip_typing()
        elif not self._busy:
            self.app.pop_screen()


def _summarize(result: dict) -> str:
    if not result.get("ok"):
        return str(result.get("message") or result.get("error") or "")[:90]
    brief = {k: v for k, v in result.items() if k != "ok" and not isinstance(v, (dict, list))}
    return "  ".join(f"{k}={v}" for k, v in list(brief.items())[:4])[:90]


# ======================= map =======================
class MapScreen(AppScreen):
    BINDINGS = [Binding("escape", "back", show=False)]

    def __init__(self, path: Path):
        super().__init__()
        self.path = path
        self.locations: dict[str, dict] = {}
        self.present: dict[str, list[str]] = {}

    def compose(self) -> ComposeResult:
        yield Static(self.t("tui.map.title"), classes="screen-title")
        with Horizontal(id="map-row"):
            yield Tree("world", id="map-tree")
            yield Static(id="map-detail")
        yield Static(self.t("tui.common.close_hint"), classes="keys-line")

    def on_mount(self) -> None:
        super().on_mount()
        self.locations, self.present = services.render_map(self.path)
        tree = self.query_one("#map-tree", Tree)
        tree.root.label = self.t("tui.map.root")
        tree.show_root = False
        snap = services.read_snapshot(self.path)
        here = snap.scene["location"]["id"] if snap.scene and snap.scene["location"] else None
        seen: set[str] = set()

        def label(loc_id: str) -> str:
            who = self.present.get(loc_id, [])
            return ("★ " if loc_id == here else "") + self.locations[loc_id]["name"] + (f"  ⚑{len(who)}" if who else "")

        def grow(node, loc_id: str) -> None:
            seen.add(loc_id)
            child = node.add(label(loc_id), data=loc_id, expand=True)
            for nxt in self.locations[loc_id]["connections"]:
                if nxt in self.locations and nxt not in seen:
                    grow(child, nxt)

        for start in ([here] if here else []) + list(self.locations):
            if start in self.locations and start not in seen:
                grow(tree.root, start)
        tree.focus()
        detail = self.query_one("#map-detail", Static)
        detail.update(Text(self.t("tui.map.empty") if not self.locations else self.t("tui.map.pick"), style="#8a86a8"))

    def on_tree_node_selected(self, event: Tree.NodeSelected) -> None:
        loc = self.locations.get(event.node.data or "")
        if loc:
            body = Text()
            body.append(loc["name"] + "\n\n", style="bold #ffd166")
            body.append(loc.get("description") or "—")
            body.append(f"\n\n{self.t('tui.map.tags')}: {', '.join(loc['tags']) or '—'}")
            body.append(f"\n{self.t('tui.map.exits')}: {', '.join(loc['connections']) or '—'}")
            body.append(f"\n{self.t('tui.map.here')}: {', '.join(self.present.get(loc['id'], [])) or '—'}")
            self.query_one("#map-detail", Static).update(body)

    def action_back(self) -> None:
        self.app.pop_screen()


# ======================= settings =======================
class SettingsScreen(AppScreen):
    BINDINGS = [Binding("escape", "back", show=False)]

    def compose(self) -> ComposeResult:
        llm = self.app.cfg.llm
        with Vertical(classes="form-screen"):
            with VerticalScroll(classes="form"):
                yield Static(self.t("tui.settings.title"), classes="form-title")
                yield Label(self.t("tui.settings.base_url"))
                yield Input(llm.base_url, id="base_url")
                yield Label(self.t("tui.settings.model"))
                yield Input(llm.model, id="model")
                yield Label(self.t("tui.settings.api_key"))
                yield Input(llm.api_key, password=True, id="api_key")
                yield Label(self.t("tui.settings.timeout"))
                yield Input(str(llm.timeout_s), id="timeout", type="integer")
                yield Label(self.t("tui.settings.language"))
                langs = services.available_languages()
                yield Select([(c, c) for c in langs], value=self.app.i18n.language if self.app.i18n.language in langs else "en", allow_blank=False, id="language")
                yield Static("", id="settings-msg")
                with Horizontal(classes="buttons"):
                    yield Button(self.t("tui.common.back"), id="back")
                    yield Button(self.t("tui.settings.test"), id="test")
                    yield Button(self.t("tui.settings.save"), id="save", variant="primary")

    def on_mount(self) -> None:
        super().on_mount()
        self.query_one("#base_url", Input).focus()

    def _apply(self) -> None:
        cfg = self.app.cfg
        cfg.llm.base_url = self.query_one("#base_url", Input).value.strip().rstrip("/") or cfg.llm.base_url
        cfg.llm.model = self.query_one("#model", Input).value.strip() or cfg.llm.model
        cfg.llm.api_key = self.query_one("#api_key", Input).value or cfg.llm.api_key
        timeout = self.query_one("#timeout", Input).value
        cfg.llm.timeout_s = int(timeout) if timeout.isdigit() and int(timeout) > 0 else cfg.llm.timeout_s
        language = self.query_one("#language", Select).value
        if language != self.app.i18n.language:
            self.app.set_language(str(language))
        cfg.language = self.app.i18n.language

    def on_button_pressed(self, event: Button.Pressed) -> None:
        message = self.query_one("#settings-msg", Static)
        if event.button.id == "back":
            self.action_back()
        elif event.button.id == "test":
            self._apply()
            message.update(Text(self.t("tui.settings.testing"), style="#8a86a8"))
            self.run_worker(self._test, thread=True, exclusive=True)
        elif event.button.id == "save":
            self._apply()
            path = self.app.config_path or Path("config.yaml")
            services.save_config(path, self.app.cfg)
            message.set_classes("ok")
            message.update(Text("✓ " + self.t("tui.settings.saved", path=str(path))))

    def _test(self) -> None:
        ok, detail, _ = services.check_llm(self.app.cfg.llm)
        self.app.call_from_thread(self._tested, ok, detail)

    def _tested(self, ok: bool, detail: str) -> None:
        message = self.query_one("#settings-msg", Static)
        message.set_classes("ok" if ok else "error")
        message.update(Text(("✓ " + self.t("tui.settings.test_ok", count=detail)) if ok else ("✗ " + self.t("tui.settings.test_fail", detail=detail))))

    def action_back(self) -> None:
        self.app.pop_screen()



