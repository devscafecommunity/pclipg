#!/usr/bin/env python3
"""Regenerate the README screenshots (docs/screenshots/*.svg) from the real interface, using the scripted demo.

    python scripts/gen_screenshots.py

Animations are turned off so every capture shows the final, deterministic state. Needs no LLM and touches no real saves.
"""
from __future__ import annotations

import asyncio
import dataclasses
import os
import random
import sys
from pathlib import Path
from unittest import mock

os.environ["PCLIPG_NO_ANIM"] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rpg_cli.config import AppConfig  # noqa: E402
from rpg_cli.tui import PclipgApp, services  # noqa: E402

OUT = ROOT / "docs" / "screenshots"
SIZE = (112, 34)


async def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cfg = services.demo_config(dataclasses.replace(AppConfig(), language="en"))
    seeded = random.Random(11)
    with mock.patch("rpg_cli.tools.handlers.random.Random", lambda *a, **k: seeded):
        app = PclipgApp(cfg)
        async with app.run_test(size=SIZE) as pilot:
            await pilot.pause(0.3)
            (OUT / "menu.svg").write_text(app.export_screenshot(title="pclipg"), encoding="utf-8")

            await pilot.press("n")
            await pilot.pause(0.3)
            app.screen.query_one("#name").value = "harbour-of-glass"
            app.screen.query_one("#genre").value = "gothic harbour mystery"
            app.screen.query_one("#tone").value = "brooding"
            await pilot.pause(0.2)
            (OUT / "new.svg").write_text(app.export_screenshot(title="pclipg — new campaign"), encoding="utf-8")
            await pilot.press("escape")
            await pilot.pause(0.2)

            await pilot.press("d")                       # scripted demo: no LLM
            await pilot.pause(0.8)
            await pilot.press(*"I knock back on the floor", "enter")
            await pilot.pause(2.0)
            (OUT / "play.svg").write_text(app.export_screenshot(title="pclipg — play"), encoding="utf-8")

            await pilot.press("f2")
            await pilot.pause(0.4)
            await pilot.press("down", "enter")
            await pilot.pause(0.2)
            (OUT / "map.svg").write_text(app.export_screenshot(title="pclipg — map"), encoding="utf-8")
            await pilot.press("escape", "escape")
            await pilot.pause(0.3)

            await pilot.press("s")
            await pilot.pause(0.3)
            (OUT / "settings.svg").write_text(app.export_screenshot(title="pclipg — settings"), encoding="utf-8")
    print("wrote", ", ".join(sorted(p.name for p in OUT.glob("*.svg"))))


if __name__ == "__main__":
    asyncio.run(main())
