"""Tests for PlayerState/GameState combat helpers and multi-frame input macros."""
from __future__ import annotations

import pytest

import libultimate as ult


def test_player_and_gamestate_combat_helpers():
    p1 = ult.PlayerState(
        fighter_id=int(ult.Fighter.FOX),
        x=-30.0,
        y=0.0,
        facing=1,
        on_ground=1,
        status_id=int(ult.ActionState.GUARD),
        shield_hp=40.0,
    )
    p2 = ult.PlayerState(
        fighter_id=int(ult.Fighter.MARIO),
        x=20.0,
        y=10.0,
        facing=-1,
        on_ground=0,
        status_id=int(ult.ActionState.DAMAGE_FLY),
        hitstun_frames=18.0,
    )
    st = ult.GameState(
        frame=50,
        match_state=ult.MatchState.IN_GAME,
        stage_id=ult.Stage.BATTLEFIELD.stage_id,
        players=[p1, p2],
    )

    assert st.dx(ult.Port.P1) == pytest.approx(50.0)
    assert st.dy(ult.Port.P1) == pytest.approx(10.0)
    assert st.dx(ult.Port.P2) == pytest.approx(-50.0)
    assert st.facing_each_other
    assert p1.facing_right and not p1.facing_left
    assert p2.facing_left and not p2.facing_right
    assert p1.is_facing(p2) and p2.is_facing(p1)

    assert p1.is_shielding and not p1.in_shieldstun
    assert p1.distance_to_edge == pytest.approx(79.4 - 30.0)
    assert p1.distance_to_bottom_blast == pytest.approx(140.0)

    assert p2.in_hitstun and not p2.is_shielding

    # Shieldstun, ledge, smash, attack, dodge, dead
    p1.status_id = int(ult.ActionState.GUARD_DAMAGE)
    p1.shieldstun_frames = 8.0
    assert p1.is_shielding and p1.in_shieldstun

    p1.status_id = int(ult.ActionState.CLIFF_WAIT)
    p1.situation_kind = int(ult.SituationKind.CLIFF)
    assert p1.is_on_ledge

    p1.status_id = int(ult.ActionState.ATTACK_S4)
    assert p1.is_in_smash and p1.is_attacking

    p1.status_id = int(ult.ActionState.ESCAPE_AIR)
    assert p1.is_dodging

    p1.status_id = int(ult.ActionState.DEAD)
    assert p1.is_dead


def test_macros_expansion_and_port_controller_queue():
    sh = ult.short_hop(direction_x=1.0)
    assert len(sh) == 3
    frames = sh.expand()
    assert frames[0].buttons == int(ult.Button.JUMP)
    assert frames[1].buttons == int(ult.Button.JUMP)
    assert frames[2].buttons == 0
    assert frames[0].stick_x == pytest.approx(1.0)

    combo = ult.short_hop() + ult.wait_frames(2)
    assert len(combo) == 5

    # Built-in macro constructors all expand cleanly
    for macro in (
        ult.full_hop(-1.0),
        ult.short_hop_aerial(1.0, 0.0, drift_x=0.5),
        ult.short_hop_aerial(0.0, 0.0, use_cstick=False),
        ult.smash_attack(1.0, 0.0, charge_frames=4),
        ult.tilt_attack(0.0, 1.0),
        ult.tilt_attack(0.0, 0.0),
        ult.up_b_recovery(-1.0, drift_frames=5),
        ult.air_dodge(-1.0, -1.0),
        ult.shield_grab(),
        ult.dash_dance(cycles=2, dash_frames=4),
    ):
        assert len(macro) > 0
        assert len(macro.expand()) == len(macro)

    # PortController macro queue execution
    p1 = ult.PortController(console=None, port=ult.Port.P1)
    assert not p1.has_macro
    p1.queue_macro(ult.shield_grab())
    assert p1.has_macro
    seen_buttons = []
    while p1.step_macro():
        seen_buttons.append(p1.to_action().buttons)
    assert seen_buttons == [
        int(ult.Button.GUARD),
        int(ult.Button.GUARD | ult.Button.GRAB),
        int(ult.Button.GUARD | ult.Button.GRAB),
        0,
    ]
    assert not p1.has_macro
    assert p1.step_macro() is False
