import random

import pytest

from rpg_cli.engine import dice


def test_parse_dice_expr():
    assert dice.parse_dice_expr("2d6+3") == (2, 6, 3)
    assert dice.parse_dice_expr("d20") == (1, 20, 0)
    assert dice.parse_dice_expr("1d100-5") == (1, 100, -5)


def test_parse_dice_expr_invalid():
    with pytest.raises(ValueError):
        dice.parse_dice_expr("not-a-dice")


def test_roll_expr_seeded_deterministic():
    rng1 = random.Random(42)
    rng2 = random.Random(42)
    assert dice.roll_expr("3d6+1", rng1) == dice.roll_expr("3d6+1", rng2)


def test_roll_check_d20_target_crit_success_on_natural_20():
    rng = random.Random()
    rng.randint = lambda a, b: 20  # force a nat 20
    result = dice.roll_check("d20_target", stat_value=0, difficulty=25, rng=rng)
    assert result.degree == dice.DEGREE_CRIT_SUCCESS


def test_roll_check_d20_target_crit_fail_on_natural_1():
    rng = random.Random()
    rng.randint = lambda a, b: 1
    result = dice.roll_check("d20_target", stat_value=10, difficulty=5, rng=rng)
    assert result.degree == dice.DEGREE_CRIT_FAIL


def test_roll_check_2d6_tiers_partial_and_success():
    rng = random.Random(1)
    seen = {dice.roll_check("2d6_tiers", stat_value=0, difficulty=0, rng=rng).degree for _ in range(200)}
    assert seen <= {dice.DEGREE_FAIL, dice.DEGREE_PARTIAL, dice.DEGREE_SUCCESS}
    assert dice.DEGREE_PARTIAL in seen or dice.DEGREE_SUCCESS in seen


def test_roll_check_d100_under_success_when_roll_leq_target():
    rng = random.Random()
    rng.randint = lambda a, b: 30
    result = dice.roll_check("d100_under", stat_value=50, difficulty=0, rng=rng)
    assert result.degree == dice.DEGREE_SUCCESS


def test_roll_check_dice_pool_counts_successes():
    rng = random.Random()
    rng.randint = lambda a, b: 8  # every die a success (>=6)
    result = dice.roll_check("dice_pool", stat_value=3, difficulty=2, rng=rng)
    assert result.total == 3
    assert result.degree in (dice.DEGREE_SUCCESS, dice.DEGREE_CRIT_SUCCESS)


def test_roll_check_unknown_mode_raises():
    with pytest.raises(ValueError):
        dice.roll_check("made_up_mode", stat_value=1, difficulty=1)
