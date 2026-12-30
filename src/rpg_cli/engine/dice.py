"""Deterministic dice engine: expression parser, seeded RNG, and the four
resolution_mode engines used by `roll_check`. The LLM never computes a
result — it only supplies stat_value/difficulty/advantage and reads back
the degree of success.
"""
from __future__ import annotations

import dataclasses
import random
import re

_DICE_RE = re.compile(r"^\s*(\d*)d(\d+)\s*([+-]\s*\d+)?\s*$", re.IGNORECASE)

RESOLUTION_MODES = ("d20_target", "2d6_tiers", "d100_under", "dice_pool")

DEGREE_CRIT_FAIL = "crit_fail"
DEGREE_FAIL = "fail"
DEGREE_PARTIAL = "partial"
DEGREE_SUCCESS = "success"
DEGREE_CRIT_SUCCESS = "crit_success"


@dataclasses.dataclass
class RollResult:
    resolution_mode: str
    rolls: list[int]
    total: int
    difficulty: int
    degree: str


def parse_dice_expr(expr: str) -> tuple[int, int, int]:
    """Parses '2d6+3' -> (count=2, sides=6, modifier=3). Count defaults to 1."""
    m = _DICE_RE.match(expr)
    if not m:
        raise ValueError(f"Invalid dice expression: {expr!r}")
    count = int(m.group(1)) if m.group(1) else 1
    sides = int(m.group(2))
    modifier = int(m.group(3).replace(" ", "")) if m.group(3) else 0
    if count < 1 or sides < 2:
        raise ValueError(f"Invalid dice expression: {expr!r}")
    return count, sides, modifier


def roll_expr(expr: str, rng: random.Random | None = None) -> tuple[list[int], int]:
    """Rolls a dice expression like '2d6+3'. Returns (individual_rolls, total)."""
    rng = rng or random.Random()
    count, sides, modifier = parse_dice_expr(expr)
    rolls = [rng.randint(1, sides) for _ in range(count)]
    return rolls, sum(rolls) + modifier


def _degree_from_margin(total: int, difficulty: int, crit_margin: int = 10) -> str:
    margin = total - difficulty
    if margin >= crit_margin:
        return DEGREE_CRIT_SUCCESS
    if margin >= 0:
        return DEGREE_SUCCESS
    if margin <= -crit_margin:
        return DEGREE_CRIT_FAIL
    return DEGREE_FAIL


def roll_check(
    resolution_mode: str,
    stat_value: int,
    difficulty: int,
    advantage: int = 0,
    rng: random.Random | None = None,
) -> RollResult:
    """Runs one check under the given resolution_mode.

    advantage: -1 disadvantage, 0 normal, 1 advantage. Applies to the modes
    that support it (d20_target, d100_under) by rolling twice and taking the
    better/worse raw die.
    """
    if resolution_mode not in RESOLUTION_MODES:
        raise ValueError(f"Unknown resolution_mode: {resolution_mode!r}")
    rng = rng or random.Random()

    if resolution_mode == "d20_target":
        rolls = [rng.randint(1, 20), rng.randint(1, 20)] if advantage else [rng.randint(1, 20)]
        die = max(rolls) if advantage > 0 else min(rolls) if advantage < 0 else rolls[0]
        total = die + stat_value
        if die == 20:
            degree = DEGREE_CRIT_SUCCESS
        elif die == 1:
            degree = DEGREE_CRIT_FAIL
        else:
            degree = DEGREE_SUCCESS if total >= difficulty else DEGREE_FAIL
        return RollResult(resolution_mode, rolls, total, difficulty, degree)

    if resolution_mode == "2d6_tiers":
        rolls = [rng.randint(1, 6), rng.randint(1, 6)]
        total = sum(rolls) + stat_value
        if total <= 6:
            degree = DEGREE_FAIL
        elif total <= 9:
            degree = DEGREE_PARTIAL
        else:
            degree = DEGREE_SUCCESS
        return RollResult(resolution_mode, rolls, total, difficulty, degree)

    if resolution_mode == "d100_under":
        rolls = [rng.randint(1, 100), rng.randint(1, 100)] if advantage else [rng.randint(1, 100)]
        die = min(rolls) if advantage > 0 else max(rolls) if advantage < 0 else rolls[0]
        target = stat_value if difficulty <= 0 else difficulty
        if die <= target // 5 or die <= 5:
            degree = DEGREE_CRIT_SUCCESS
        elif die <= target:
            degree = DEGREE_SUCCESS
        elif die >= 96:
            degree = DEGREE_CRIT_FAIL
        else:
            degree = DEGREE_FAIL
        return RollResult(resolution_mode, rolls, die, target, degree)

    if resolution_mode == "dice_pool":
        pool = max(1, stat_value)
        rolls = [rng.randint(1, 10) for _ in range(pool)]
        successes = sum(1 for r in rolls if r >= 6)
        needed = max(1, difficulty)
        if successes == 0:
            degree = DEGREE_CRIT_FAIL if 1 in rolls else DEGREE_FAIL
        elif successes >= needed * 2:
            degree = DEGREE_CRIT_SUCCESS
        elif successes >= needed:
            degree = DEGREE_SUCCESS
        else:
            degree = DEGREE_PARTIAL
        return RollResult(resolution_mode, rolls, successes, needed, degree)

    raise AssertionError("unreachable")
