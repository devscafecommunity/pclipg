"""Animated building blocks: shimmering banner, smooth gauges, clocks, dice tray and a typewriter message log.

Every animation honours Textual's ``animation_level`` (set ``TEXTUAL_ANIMATIONS=none`` or ``PCLIPG_NO_ANIM=1``): with
animations off, the final state is drawn at once, which also keeps tests deterministic.
"""
from __future__ import annotations

import math
import os
import random

from rich.style import Style
from rich.text import Text
from textual.containers import VerticalScroll
from textual.reactive import reactive
from textual.widgets import Static

PALETTE = {"violet": (155, 109, 255), "cyan": (79, 209, 197), "gold": (255, 209, 102), "rose": (255, 107, 134), "green": (88, 214, 141), "amber": (255, 176, 59)}

_GLYPHS = {
    "P": ["██████╗ ", "██╔══██╗", "██████╔╝", "██╔═══╝ ", "██║     ", "╚═╝     "],
    "C": [" ██████╗", "██╔════╝", "██║     ", "██║     ", "╚██████╗", " ╚═════╝"],
    "L": ["██╗     ", "██║     ", "██║     ", "██║     ", "███████╗", "╚══════╝"],
    "I": ["██╗", "██║", "██║", "██║", "██║", "╚═╝"],
    "G": [" ██████╗ ", "██╔════╝ ", "██║  ███╗", "██║   ██║", "╚██████╔╝", " ╚═════╝ "],
}
BANNER = ["".join(_GLYPHS[ch][row] for ch in "PCLIPG") for row in range(6)]
DEGREE_COLORS = {"critical_success": "gold", "success": "green", "partial": "amber", "failure": "rose", "critical_failure": "rose"}


def animations_on(widget) -> bool:
    if os.environ.get("PCLIPG_NO_ANIM") == "1":
        return False
    try:
        return widget.app.animation_level != "none"
    except Exception:  # noqa: BLE001 — widget not attached yet
        return True


def blend(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> str:
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Banner(Static):
    """The PCLIPG logo with a light sweep moving across a violet→cyan gradient."""

    phase = 0.0

    def on_mount(self) -> None:
        self._paint()
        if animations_on(self):
            self.set_interval(1 / 20, self._tick)

    def _tick(self) -> None:
        self.phase += 0.35
        self._paint()

    def _paint(self) -> None:
        width = max(len(r) for r in BANNER)
        text = Text(no_wrap=True)
        for row in BANNER:
            for x, ch in enumerate(row):
                if ch == " ":
                    text.append(" ")
                    continue
                base = blend(PALETTE["violet"], PALETTE["cyan"], x / width)
                glint = max(0.0, math.sin(x * 0.22 - self.phase)) ** 6 if animations_on(self) else 0.0
                color = blend((int(base[1:3], 16), int(base[3:5], 16), int(base[5:7], 16)), PALETTE["gold"], glint * 0.85)
                text.append(ch, style=Style(color=color, bold=True))
            text.append("\n")
        self.update(text)


class Typed(Static):
    """Text that appears character by character (instantly when animations are off). ``finish()`` skips ahead."""

    def __init__(self, full: str, style: str = "", classes: str = ""):
        super().__init__("", classes=classes)
        self.full, self.ink, self.shown, self._timer = full, style, 0, None

    def on_mount(self) -> None:
        if not animations_on(self) or not self.full:
            self.finish()
            return
        step = max(2, len(self.full) // 140)         # long passages still finish in about 2-3 s
        self._step = step
        self._timer = self.set_interval(0.016, self._advance)

    def _advance(self) -> None:
        self.shown = min(len(self.full), self.shown + self._step)
        self.update(Text(self.full[: self.shown], style=self.ink))
        self.parent and hasattr(self.parent, "scroll_end") and self.parent.scroll_end(animate=False)
        if self.shown >= len(self.full):
            self.finish()

    def finish(self) -> None:
        if self._timer is not None:
            self._timer.stop()
            self._timer = None
        self.shown = len(self.full)
        self.update(Text(self.full, style=self.ink))

    @property
    def typing(self) -> bool:
        return self._timer is not None


class StoryLog(VerticalScroll):
    """Scrollable conversation: plain lines for the player and tools, typewriter for narration."""

    can_focus = False

    def line(self, text: str, classes: str = "", style: str = "") -> Static:
        widget = Static(Text(text, style=style), classes=("msg " + classes).strip())
        self.mount(widget)
        self.scroll_end(animate=False)
        return widget

    def typed(self, text: str, classes: str = "narration", style: str = "") -> Typed:
        widget = Typed(text, style=style, classes=("msg " + classes).strip())
        self.mount(widget)
        self.scroll_end(animate=False)
        return widget

    def skip_typing(self) -> None:
        for child in self.query(Typed):
            if child.typing:
                child.finish()

    def is_typing(self) -> bool:
        return any(child.typing for child in self.query(Typed))


class Gauge(Static):
    """A track (HP, sanity, fuel...) drawn as a bar that glides to its new value and changes colour as it drops."""

    fraction = reactive(0.0, layout=False)

    def __init__(self, label: str, current: int, low: int, high: int):
        super().__init__()
        self.label, self.current, self.low, self.high = label, current, low, high
        self.fraction = self._frac(current)

    def _frac(self, value: int) -> float:
        span = max(1, self.high - self.low)
        return max(0.0, min(1.0, (value - self.low) / span))

    def set_value(self, current: int) -> None:
        self.current = current
        if animations_on(self) and self.is_attached:
            self.animate("fraction", self._frac(current), duration=0.6, easing="out_cubic")
        else:
            self.fraction = self._frac(current)

    def render(self) -> Text:
        width = max(6, self.size.width - len(self.label) - len(f" {self.current}/{self.high}") - 3)
        filled = fraction_cells = self.fraction * width
        whole = int(filled)
        partial = " ▏▎▍▌▋▊▉█"[int((fraction_cells - whole) * 8)] if whole < width else ""
        color = PALETTE["green"] if self.fraction > 0.5 else PALETTE["amber"] if self.fraction > 0.25 else PALETTE["rose"]
        text = Text(f"{self.label} ", style="bold")
        text.append("█" * whole + partial, style=Style(color="#%02x%02x%02x" % color))
        text.append("░" * max(0, width - whole - (1 if partial.strip() else 0)), style="grey35")
        text.append(f" {self.current}/{self.high}", style="grey70")
        return text


class ClockBar(Static):
    """A segmented progress/threat clock; turns red as it nears completion."""

    def __init__(self, title: str, filled: int, segments: int):
        super().__init__()
        self.set(title, filled, segments)

    def set(self, title: str, filled: int, segments: int) -> None:
        danger = segments > 0 and filled / segments >= 0.66
        text = Text(f"{title}\n", style="bold")
        text.append("▰" * filled, style="#ff6b86" if danger else "#4fd1c5")
        text.append("▱" * max(0, segments - filled), style="grey35")
        text.append(f"  {filled}/{segments}", style="grey70")
        self.update(text)


class DiceTray(Static):
    """Cosmetic dice animation: shuffles random faces, then settles on the *engine's* real result."""

    MODE_SIDES = {"d20_target": 20, "2d6_tiers": 6, "d100_under": 100, "dice_pool": 6}

    def on_mount(self) -> None:
        self.update("")

    def settle_text(self, result: dict) -> Text:
        degree = str(result.get("degree", ""))
        text = Text("🎲 ")
        text.append(" ".join(str(r) for r in result.get("rolls", [])), style="bold")
        text.append(f"  total {result.get('total')} vs {result.get('difficulty')}  →  ")
        text.append(degree.replace("_", " "), style=Style(color="#%02x%02x%02x" % PALETTE[DEGREE_COLORS.get(degree, "cyan")], bold=True))
        return text

    async def roll(self, result: dict) -> None:
        import asyncio

        sides = self.MODE_SIDES.get(result.get("resolution_mode", ""), 20)
        dice = max(1, len(result.get("rolls", [])))
        if animations_on(self):
            for _ in range(12):
                self.update(Text("🎲 " + " ".join(str(random.randint(1, sides)) for _ in range(dice)), style="bold #ffd166"))
                await asyncio.sleep(0.06)
        self.update(self.settle_text(result))
