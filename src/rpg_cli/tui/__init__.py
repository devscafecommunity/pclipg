"""Interactive terminal UI (Textual): animated menu, campaign wizard, play screen, map and settings.

Everything here is a *view* over the same engine the manual CLI commands use: the LLM still only narrates and calls
tools, and the deterministic engine remains the single source of truth. The UI never computes game results.
"""
from rpg_cli.tui.app import PclipgApp, run_tui

__all__ = ["PclipgApp", "run_tui"]
