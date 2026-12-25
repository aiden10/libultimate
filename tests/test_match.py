"""Tests for MatchConfig, debug-match serialization, and menu sequences."""
from __future__ import annotations

import pytest

import libultimate as ult


def test_match_config_serialization():
    cfg = ult.MatchConfig(
        p1=ult.Fighter.GANONDORF,
        p2="Lucina",
        p1_type="human",
        p2_type="cpu",
        cpu_level=7,
        stage=ult.Stage.FINAL_DESTINATION,
        stocks=3,
        time_minutes=7,
        seed=42,
        p1_tag=1,
    )
    line = cfg.to_debug_match()
    assert "p1=ganon" in line
    assert "p2=lucina" in line
    assert "p1type=human" in line
    assert "p2type=cpu" in line
    assert "cpu=7" in line
    assert "stage=end" in line
    assert "stock=3" in line
    assert "items=off" in line
    assert "hazards=off" in line
    assert "time=7" in line
    assert "seed=42" in line
    assert "tag1=1" in line


def test_multi_menu_sequence():
    s1 = ult.default_multi_menu_sequence(1)
    assert s1 == ult.default_menu_sequence()

    s3 = ult.default_multi_menu_sequence(3)
    assert "@fight\n" in s3
    assert "@results:1" in s3
    assert "@fight:2" in s3
    assert "@results:2" in s3
    assert "@fight:3" in s3

    with pytest.raises(ValueError):
        ult.default_multi_menu_sequence(0)
