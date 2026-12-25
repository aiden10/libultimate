"""Tests for Fighter/Stage enums and stage geometry helpers."""
from __future__ import annotations

import pytest

import libultimate as ult


def test_fighter_resolution():
    assert ult.Fighter.GANONDORF.internal_name == "ganon"
    assert ult.Fighter.BOWSER.internal_name == "koopa"
    assert ult.Fighter.JOKER.internal_name == "jack"
    assert ult.Fighter.from_name("ganon") == ult.Fighter.GANONDORF
    assert ult.Fighter.from_name("Ganondorf") == ult.Fighter.GANONDORF
    assert ult.Fighter.from_name("captain falcon") == ult.Fighter.CAPTAIN_FALCON
    assert ult.Fighter.from_name("dk") == ult.Fighter.DONKEY_KONG
    assert ult.resolve_fighter(ult.Fighter.PYRA_MYTHRA) == "element"
    assert ult.resolve_fighter(7) == "fox"
    assert ult.resolve_fighter("aegis") == "element"
    assert ult.resolve_fighter("ice climbers") == "ice_climber"
    assert ult.resolve_fighter(ult.Fighter.POPO) == "ice_climber"
    assert ult.Character is ult.Fighter

    with pytest.raises(ValueError):
        ult.Fighter.from_name("not_a_real_character")


def test_all_116_stages_and_lookup():
    assert len(ult.Stage) == 116
    assert ult.Stage.FINAL_DESTINATION == "end"
    assert ult.Stage.FINAL_DESTINATION.stage_id == 0x003
    assert ult.Stage.HOLLOW_BASTION == "trail_castle"
    assert ult.Stage.HOLLOW_BASTION.stage_id is None
    assert ult.Stage(0x003) is ult.Stage.FINAL_DESTINATION
    assert ult.Stage("fd") is ult.Stage.FINAL_DESTINATION
    assert ult.Stage.from_name("Hollow Bastion") is ult.Stage.HOLLOW_BASTION
    assert ult.Stage.from_name("Yoshi's Story") is ult.Stage.YOSHIS_STORY
    assert ult.Stage.from_name("town & city") is ult.Stage.TOWN_AND_CITY
    assert ult.Stage.from_name("mementos") is ult.Stage.MEMENTOS
    assert ult.Stage.from_id(0x06B) is ult.Stage.POKEMON_STADIUM_2
    assert ult.Stage.from_id(99999) is None
    assert ult.has_stage_geometry(ult.Stage.BATTLEFIELD)
    assert not ult.has_stage_geometry(ult.Stage.HOLLOW_BASTION)
    assert ult.resolve_stage("hollow bastion") == "trail_castle"
    assert ult.resolve_stage(ult.Stage.MINECRAFT_WORLD) == "pickel_world"


def test_stage_resolution_and_geometry():
    assert ult.resolve_stage(ult.Stage.FINAL_DESTINATION) == "end"
    assert ult.resolve_stage("fd") == "end"
    assert ult.resolve_stage("Final Destination") == "end"
    assert ult.resolve_stage(0x06B) == "poke_stadium2"
    assert ult.resolve_stage("small_battlefield") == "battle_field_s"

    bf = ult.get_stage_info("battlefield")
    assert bf.stage == ult.Stage.BATTLEFIELD
    assert len(bf.platforms) == 3
    assert bf.left_edge == pytest.approx(-79.4)
    assert bf.right_edge == pytest.approx(79.4)

    assert ult.distance_to_edge(0.0, bf) == pytest.approx(79.4)
    assert ult.distance_to_edge(85.0, bf) == pytest.approx(-5.6)


def test_compute_is_offstage_variants():
    assert not ult.compute_is_offstage(0.0, 0.0, "end", True)
    assert not ult.compute_is_offstage(50.0, 20.0, ult.Stage.FINAL_DESTINATION, False)
    assert ult.compute_is_offstage(85.0, 10.0, "fd", False)
    assert ult.compute_is_offstage(0.0, -10.0, "fd", False)
    # Grounded fighters are never offstage
    assert not ult.compute_is_offstage(85.0, 0.0, "fd", True)

    p = ult.PlayerState(x=-95.0, y=5.0, on_ground=0)
    assert ult.compute_is_offstage(p, ult.Stage.POKEMON_STADIUM_2)
    p.x = -90.0
    assert not ult.compute_is_offstage(p, ult.Stage.POKEMON_STADIUM_2)
