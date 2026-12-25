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


def test_stage_forms_costumes_items_and_raw_stage():
    cfg = ult.MatchConfig(
        p1="dr. mario",
        p2="joker",
        p1_costume=2,
        p2_costume=7,
        stage="mario_castle64",
        form="bf",
        items="high",
        hazards=True,
    )
    line = cfg.to_debug_match()
    assert "p1=mariod" in line
    assert "p2=jack" in line
    assert "c1=2" in line
    assert "c2=7" in line
    assert "stage=mario_castle64" in line
    assert "form=battlefield" in line
    assert "items=high" in line
    assert "hazards=on" in line

    omega = cfg.replace(form=ult.StageForm.OMEGA, items=1)
    assert "form=omega" in omega.to_debug_match()
    assert "items=1" in omega.to_debug_match()

    with pytest.raises(ValueError, match="stage form"):
        ult.MatchConfig(form="invalid_form").to_debug_match()

    with pytest.raises(ValueError, match="p1_costume"):
        ult.MatchConfig(p1_costume=8).to_debug_match()

    with pytest.raises(ValueError, match="items"):
        ult.MatchConfig(items="ultra").to_debug_match()

