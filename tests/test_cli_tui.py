"""How the plain CLI hands over to the interactive interface."""
import types

from click.testing import CliRunner

import rpg_cli.tui as tui_module
from rpg_cli import cli
from rpg_cli.cli import main


def test_bare_command_without_a_terminal_prints_help_and_does_not_start_the_ui(monkeypatch):
    called = []
    monkeypatch.setattr(tui_module, "run_tui", lambda *a, **k: called.append((a, k)))
    result = CliRunner().invoke(main, [], catch_exceptions=False)
    assert result.exit_code == 0 and "Usage:" in result.output and "tui" in result.output and called == []


def test_bare_command_in_a_terminal_opens_the_ui_with_the_config_path(monkeypatch, tmp_path):
    called = []
    monkeypatch.setattr(tui_module, "run_tui", lambda *a, **k: called.append((a, k)))
    tty = types.SimpleNamespace(isatty=lambda: True)
    monkeypatch.setattr(cli, "sys", types.SimpleNamespace(stdin=tty, stdout=tty))
    config = tmp_path / "config.yaml"
    config.write_text("language: pt\n", encoding="utf-8")
    result = CliRunner().invoke(main, ["--config", str(config)], catch_exceptions=False)
    assert result.exit_code == 0 and called == [((str(config),), {})]


def test_tui_subcommand_and_demo_flag(monkeypatch):
    called = []
    monkeypatch.setattr(tui_module, "run_tui", lambda *a, **k: called.append((a, k)))
    assert CliRunner().invoke(main, ["tui"], catch_exceptions=False).exit_code == 0
    assert CliRunner().invoke(main, ["tui", "--demo"], catch_exceptions=False).exit_code == 0
    assert called == [((None,), {"demo": False}), ((None,), {"demo": True})]
    assert "--demo" in CliRunner().invoke(main, ["tui", "--help"]).output


def test_manual_commands_still_print_the_welcome_line(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(main, ["map", "ghost"], catch_exceptions=False)
    assert "type /help" in result.output and "not found" in result.output.lower()
