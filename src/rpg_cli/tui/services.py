"""UI-independent services for the TUI: listing/creating campaigns, running one LLM turn, checking the LLM endpoint,
saving the config and a scripted demo (no LLM needed). Kept free of Textual so it is trivially testable.
"""
from __future__ import annotations

import dataclasses
import random
import re
import tempfile
from pathlib import Path
from typing import Any

import httpx
import yaml

from rpg_cli.config import AppConfig, LLMConfig
from rpg_cli.engine.storage import Storage
from rpg_cli.i18n import LOCALES_DIR, I18n
from rpg_cli.llm.client import ChatResult, LLMClient, ToolCall
from rpg_cli.session import Session
from rpg_cli.tools.handlers import ToolRouter

NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}\Z")
DEFAULT_STATS = [{"id": "vigor", "label": "Vigor"}, {"id": "wits", "label": "Wits"}, {"id": "nerve", "label": "Nerve"}]
DEFAULT_TRACKS = [{"id": "hp", "min": 0, "max": 10, "on_zero": "down"}, {"id": "resolve", "min": 0, "max": 10, "on_zero": "broken"}]
HERO_ID = "hero"


# ---------- campaigns ----------
def db_path(cfg: AppConfig, name: str) -> Path:
    return cfg.saves_dir / f"{name}.sqlite3"


def available_languages() -> list[str]:
    return sorted(p.stem for p in LOCALES_DIR.glob("*.yaml"))


def validate_name(cfg: AppConfig, name: str) -> str | None:
    """Return an i18n key describing the problem, or ``None`` when the name is usable."""
    if not NAME_RE.fullmatch(name or ""):
        return "tui.new.err_name"
    if db_path(cfg, name).exists():
        return "tui.new.err_exists"
    return None


@dataclasses.dataclass
class CampaignInfo:
    name: str
    genre: str
    resolution_mode: str
    language: str
    entities: int
    locations: int


def list_campaigns(cfg: AppConfig) -> list[CampaignInfo]:
    found: list[CampaignInfo] = []
    if not cfg.saves_dir.exists():
        return found
    for path in sorted(cfg.saves_dir.glob("*.sqlite3"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            storage = Storage(path)
            try:
                campaign = storage.get_campaign()
                if campaign is None:
                    continue
                found.append(CampaignInfo(path.stem, campaign["genre"], campaign["resolution_mode"], campaign["language"],
                                          len(storage.list_entity_ids()), len(storage.list_location_ids())))
            finally:
                storage.close()
        except Exception:  # noqa: BLE001 — a corrupt save must not break the menu
            continue
    return found


def create_campaign(cfg: AppConfig, name: str, genre: str, resolution_mode: str, tone: str, language: str, default_preset: bool = True) -> Path:
    path = db_path(cfg, name)
    storage = Storage(path)
    try:
        storage.init_ruleset(name=name, genre=genre, resolution_mode=resolution_mode, tone=tone, language=language,
                             stats=DEFAULT_STATS if default_preset else None, tracks=DEFAULT_TRACKS if default_preset else None)
    finally:
        storage.close()
    return path


@dataclasses.dataclass
class Snapshot:
    """Everything the play sidebar shows, read in one go (so the UI never touches SQLite directly)."""
    campaign: dict
    scene: dict | None
    entities: list[dict]
    track_defs: dict[str, dict]
    clocks: list[dict]
    events: list[dict]


def read_snapshot(path: Path) -> Snapshot:
    storage = Storage(path)
    try:
        entities = [e for e in (storage.get_entity(i) for i in storage.list_entity_ids()) if e]
        human = next((e for e in entities if e["controller"] == "human" and e.get("location_id")), None) or next((e for e in entities if e.get("location_id")), None)
        return Snapshot(
            campaign=storage.get_campaign() or {},
            scene=storage.scene_context(human["location_id"]) if human else None,
            entities=entities,
            track_defs={t: storage.get_track_def(t) or {} for t in storage.list_track_ids()},
            clocks=[dict(r) for r in storage.conn.execute("SELECT * FROM clocks")],
            events=storage.recent_events(8),
        )
    finally:
        storage.close()


def render_map(path: Path) -> tuple[dict[str, dict], dict[str, list[str]]]:
    """Locations by id and who is where, for the map screen."""
    storage = Storage(path)
    try:
        locations = {i: storage.get_location(i) for i in storage.list_location_ids()}
        present = {i: storage.scene_context(i)["entities_present"] for i in locations}
        return locations, present
    finally:
        storage.close()


def save_snapshot(path: Path, label: str) -> int:
    storage = Storage(path)
    try:
        return storage.save_snapshot(label=label)
    finally:
        storage.close()


# ---------- one LLM turn ----------
@dataclasses.dataclass
class TurnOutcome:
    narration: str | None = None
    tool_log: list[dict] = dataclasses.field(default_factory=list)
    error: str | None = None      # i18n key
    error_detail: str = ""


def run_turn(cfg: AppConfig, i18n: I18n, path: Path, user_message: str, llm: Any | None = None) -> TurnOutcome:
    """Open a private connection (safe from a worker thread), run one narrator turn and close everything."""
    storage = Storage(path)
    own_llm = llm is None
    client = llm or LLMClient(cfg.llm)
    try:
        session = Session(storage, i18n, client, ToolRouter(storage))
        result = session.run_turn("llm_gm", "narrator", user_message=user_message)
        return TurnOutcome(narration=result.narration, tool_log=result.tool_log)
    except httpx.ConnectError as error:
        return TurnOutcome(error="tui.play.err_connect", error_detail=str(error)[:120])
    except httpx.TimeoutException:
        return TurnOutcome(error="tui.play.err_timeout")
    except httpx.HTTPStatusError as error:
        return TurnOutcome(error="tui.play.err_http", error_detail=str(error.response.status_code))
    except Exception as error:  # noqa: BLE001 — surface anything else as a readable message instead of crashing the UI
        return TurnOutcome(error="tui.play.err_other", error_detail=f"{type(error).__name__}: {str(error)[:120]}")
    finally:
        if own_llm:
            client.close()
        storage.close()


# ---------- LLM endpoint & config ----------
def check_llm(llm: LLMConfig, client: httpx.Client | None = None) -> tuple[bool, str, list[str]]:
    """Ask the endpoint for its model list. Returns (ok, detail, models)."""
    own = client is None
    http = client or httpx.Client(timeout=4.0)
    try:
        reply = http.get(llm.base_url.rstrip("/") + "/models", headers={"Authorization": f"Bearer {llm.api_key}"})
        reply.raise_for_status()
        models = sorted(m.get("id", "") for m in reply.json().get("data", []) if isinstance(m, dict))
        return True, f"{len(models)}", [m for m in models if m]
    except httpx.HTTPStatusError as error:
        return False, f"HTTP {error.response.status_code}", []
    except (httpx.HTTPError, ValueError) as error:
        return False, type(error).__name__, []
    finally:
        if own:
            http.close()


def save_config(path: Path, cfg: AppConfig) -> None:
    """Write the settings the UI edits into the YAML file, preserving any other keys already there."""
    data: dict = {}
    if path.exists():
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    data["language"] = cfg.language
    llm = data.get("llm") if isinstance(data.get("llm"), dict) else {}
    llm.update(base_url=cfg.llm.base_url, api_key=cfg.llm.api_key, model=cfg.llm.model, timeout_s=cfg.llm.timeout_s)
    data["llm"] = llm
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    try:
        path.chmod(0o600)     # may hold an API key
    except OSError:
        pass


# ---------- scripted demo (no LLM) ----------
class DemoLLM:
    """A tiny scripted stand-in for the LLM so the UI can be tried with zero setup: it makes a real ``roll_check`` and a
    ``tick_clock`` call (resolved by the real engine) and then narrates. Exposes the same ``chat``/``close`` as LLMClient."""

    LINES = [
        "The harbour fog parts just long enough to show the lantern in the cellar window, then closes again.",
        "Old Tomas wipes the same glass for the third time. \"Some doors are better left alone,\" he mutters.",
        "Below the boards, something taps back — three slow knocks, as if it had been waiting for you.",
    ]

    def __init__(self) -> None:
        self.calls = 0
        self.rng = random.Random(7)

    def close(self) -> None:
        pass

    def chat(self, messages: list[dict], tools: list[dict] | None = None, temperature: float | None = None) -> ChatResult:
        if messages and messages[-1].get("role") == "tool":
            self.calls += 1
            return ChatResult(content=self.LINES[self.calls % len(self.LINES)], tool_calls=[], raw={})
        calls = [ToolCall("demo-1", "roll_check", {"entity_id": HERO_ID, "stat_id": "nerve", "difficulty": 12, "context": "steady your nerves"}),
                 ToolCall("demo-2", "tick_clock", {"clock_id": "tide", "title": "The tide is rising", "segments": 6, "delta": 1})]
        return ChatResult(content=None, tool_calls=calls, raw={})


def seed_demo(cfg: AppConfig, name: str = "demo") -> Path:
    path = create_campaign(cfg, name, "gothic harbour mystery", "d20_target", "brooding", cfg.language, default_preset=True)
    storage = Storage(path)
    try:
        storage.upsert_location("dock", "Salt Dock", "Wet planks, rope and fog.", ["tavern"], ["outdoors"])
        storage.upsert_location("tavern", "The Drowned Lantern", "A low room smelling of tar and pipe smoke.", ["dock", "cellar"], ["indoors"])
        storage.upsert_location("cellar", "Flooded Cellar", "Black water laps at the lowest step.", ["tavern"], ["dark"])
        storage.upsert_entity(HERO_ID, "Mara Vance", "pc", "human", "A salvager with a debt and a secret.",
                              stats={"vigor": 12, "wits": 14, "nerve": 11}, tracks={"hp": 9, "resolve": 7})
        storage.upsert_entity("tomas", "Old Tomas", "npc", "llm_gm", "Innkeeper who knows too much.", stats={"wits": 10}, tracks={"hp": 6})
        storage.move_entity(HERO_ID, "tavern")
        storage.move_entity("tomas", "tavern")
        storage.tick_clock("tide", "The tide is rising", 6, 2)
    finally:
        storage.close()
    return path


def demo_config(base: AppConfig) -> AppConfig:
    """A config whose saves live in a throw-away temp dir, so the demo never touches real campaigns."""
    return dataclasses.replace(base, saves_dir=Path(tempfile.mkdtemp(prefix="pclipg-demo-")))

