"""The Textual application: owns config, i18n and the (optional) scripted demo LLM."""
from __future__ import annotations

from pathlib import Path

from textual.app import App

from rpg_cli.config import AppConfig
from rpg_cli.i18n import I18n
from rpg_cli.tui.screens import MenuScreen


class PclipgApp(App):
    CSS_PATH = "theme.tcss"
    TITLE = "pclipg"
    BINDINGS = [("ctrl+q", "quit", "Quit")]

    def __init__(self, cfg: AppConfig, config_path: Path | None = None, demo: bool = False):
        super().__init__()
        self.cfg, self.config_path, self.start_in_demo = cfg, config_path, demo
        self.i18n = I18n(cfg.language)

    def set_language(self, code: str) -> None:
        self.i18n = I18n(code)

    def on_mount(self) -> None:
        self.push_screen(MenuScreen())
        if self.start_in_demo:
            self.call_after_refresh(self.screen_stack[-1].action_demo)


def run_tui(config_path: str | None = None, demo: bool = False) -> None:
    cfg = AppConfig.load(config_path)
    PclipgApp(cfg, Path(config_path) if config_path else None, demo).run()
