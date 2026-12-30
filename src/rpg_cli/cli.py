"""CLI entry point for Procedural CLI RPG.

Two tiers:
  - manual commands (`init`, `entity`, `loc`, `roll`) work with zero LLM,
    driving the deterministic engine directly — useful for testing a
    ruleset or running a fully human-GM'd game.
  - `turn` runs one LLM-driven turn against an OpenAI-compatible local LLM
    (Ollama/llama.cpp/LM Studio) for narrator/player turns.
  - `tui` (also what bare `pclipg` opens in a terminal) is the animated
    full-screen menu: wizard, campaign list, play screen, map and settings.

All strings shown to the user go through I18n (config.language), defaulting
to English.
"""
from __future__ import annotations

import sys
from pathlib import Path

import click
from rich.console import Console

from rpg_cli.config import AppConfig
from rpg_cli.engine import mapgen
from rpg_cli.engine.storage import Storage
from rpg_cli.i18n import I18n
from rpg_cli.llm.client import LLMClient
from rpg_cli.session import Session
from rpg_cli.tools.handlers import ToolRouter

console = Console()


def _load(config_path: str | None) -> tuple[AppConfig, I18n]:
    cfg = AppConfig.load(config_path)
    return cfg, I18n(cfg.language)


def _db_path(cfg: AppConfig, campaign: str) -> Path:
    return cfg.saves_dir / f"{campaign}.sqlite3"


@click.group(invoke_without_command=True)
@click.option("--config", "config_path", default=None, help="Path to config.yaml")
@click.pass_context
def main(ctx: click.Context, config_path: str | None):
    """Procedural CLI RPG — genre-agnostic toolkit to play RPGs with local LLMs.

    Run without a command in a terminal to open the interactive menu.
    """
    cfg, i18n = _load(config_path)
    ctx.obj = {"config": cfg, "i18n": i18n, "config_path": config_path}
    if ctx.invoked_subcommand is None:
        if sys.stdin.isatty() and sys.stdout.isatty():
            from rpg_cli.tui import run_tui

            run_tui(config_path)
        else:
            click.echo(ctx.get_help())
        return
    console.print(i18n.t("cli.welcome"))


@main.command()
@click.option("--demo", is_flag=True, help="Try the interface with a scripted demo (no LLM needed; nothing is saved).")
@click.pass_context
def tui(ctx: click.Context, demo: bool):
    """Open the interactive, animated terminal interface."""
    from rpg_cli.tui import run_tui

    run_tui(ctx.obj["config_path"], demo=demo)


@main.command()
@click.argument("campaign")
@click.option("--genre", required=True)
@click.option("--resolution-mode", "resolution_mode", required=True,
              type=click.Choice(["d20_target", "2d6_tiers", "d100_under", "dice_pool"]))
@click.option("--tone", default="")
@click.option("--language", default=None, help="Campaign language (defaults to config language)")
@click.pass_context
def init(ctx: click.Context, campaign: str, genre: str, resolution_mode: str, tone: str, language: str | None):
    """Create a new campaign (Session Zero), manually (no LLM required)."""
    cfg: AppConfig = ctx.obj["config"]
    i18n: I18n = ctx.obj["i18n"]
    storage = Storage(_db_path(cfg, campaign))
    storage.init_ruleset(
        name=campaign,
        genre=genre,
        resolution_mode=resolution_mode,
        tone=tone,
        language=language or cfg.language,
    )
    console.print(i18n.t("cli.campaign_created", name=campaign, genre=genre, resolution_mode=resolution_mode))
    storage.close()


@main.command()
@click.argument("campaign")
@click.pass_context
def map(ctx: click.Context, campaign: str):
    """Render the current location graph as ASCII."""
    cfg: AppConfig = ctx.obj["config"]
    i18n: I18n = ctx.obj["i18n"]
    db_path = _db_path(cfg, campaign)
    if not db_path.exists():
        console.print(i18n.t("cli.campaign_not_found", name=campaign))
        return
    storage = Storage(db_path)
    console.print(mapgen.render_ascii(storage))
    storage.close()


@main.command()
@click.argument("campaign")
@click.pass_context
def who(ctx: click.Context, campaign: str):
    """List entities and their controllers."""
    cfg: AppConfig = ctx.obj["config"]
    i18n: I18n = ctx.obj["i18n"]
    db_path = _db_path(cfg, campaign)
    if not db_path.exists():
        console.print(i18n.t("cli.campaign_not_found", name=campaign))
        return
    storage = Storage(db_path)
    for eid in storage.list_entity_ids():
        e = storage.get_entity(eid)
        console.print(f"[{e['id']}] {e['name']} ({e['role']}, controller={e['controller']})")
    storage.close()


@main.command()
@click.argument("campaign")
@click.option("--actor", required=True, help="'narrator' or an entity id")
@click.option("--controller", required=True, type=click.Choice(["llm_gm", "llm_player"]))
@click.option("--message", default=None, help="User message / prompt for this turn")
@click.pass_context
def turn(ctx: click.Context, campaign: str, actor: str, controller: str, message: str | None):
    """Run a single LLM-driven turn (narrator or an AI-controlled character)."""
    cfg: AppConfig = ctx.obj["config"]
    i18n: I18n = ctx.obj["i18n"]
    db_path = _db_path(cfg, campaign)
    if not db_path.exists():
        console.print(i18n.t("cli.campaign_not_found", name=campaign))
        return

    storage = Storage(db_path)
    llm = LLMClient(cfg.llm)
    session = Session(storage, i18n, llm, ToolRouter(storage))
    console.print(i18n.t("cli.turn_header", turn=session.turn + 1, actor=actor))
    result = session.run_turn(controller, actor, user_message=message)
    for entry in result.tool_log:
        console.print(f"  tool: {entry['tool']}({entry['args']}) -> {entry['result']}")
    if result.narration:
        console.print(result.narration)
    llm.close()
    storage.close()


@main.command()
@click.argument("campaign")
@click.pass_context
def save(ctx: click.Context, campaign: str):
    """Save a labeled snapshot of the current campaign state."""
    cfg: AppConfig = ctx.obj["config"]
    i18n: I18n = ctx.obj["i18n"]
    db_path = _db_path(cfg, campaign)
    if not db_path.exists():
        console.print(i18n.t("cli.campaign_not_found", name=campaign))
        return
    storage = Storage(db_path)
    snapshot_id = storage.save_snapshot(label=f"manual-{campaign}")
    console.print(f"snapshot #{snapshot_id} saved")
    storage.close()


if __name__ == "__main__":
    main()
