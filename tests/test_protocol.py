"""Tests for binary IPC StatePacket/ActionPacket serialization and GameState ergonomics."""
from __future__ import annotations

import struct

import pytest

import libultimate as ult
from libultimate.gamestate import (
    ACTION_PACKET_SIZE,
    FIGHTER_STATE_SIZE,
    IPC_STATE_MAGIC,
    IPC_VERSION,
    STATE_PACKET_SIZE,
    _HEADER_STRUCT,
)


def _sample_state(*, stage_id: int = ult.Stage.BATTLEFIELD.stage_id) -> ult.GameState:
    p1 = ult.PlayerState(
        fighter_id=int(ult.Fighter.GANONDORF),
        entry_id=0,
        motion_kind=0x123456789ABCDEF0,
        x=-30.5,
        y=0.0,
        vx=1.25,
        vy=0.0,
        percent=42.5,
        shield_hp=48.0,
        status_id=int(ult.ActionState.DASH),
        status_frame=5,
        motion_frame=4.5,
        hitstun_frames=0.0,
        shieldstun_frames=0.0,
        stocks=3,
        jumps_left=2,
        facing=1,
        on_ground=1,
        invulnerable=0,
        is_offstage=0,
        is_amiibo=0,
        situation_kind=int(ult.SituationKind.GROUND),
        is_stop=0,
        can_cancel=1,
        ctrl=ult.ControllerState(0.75, -0.25, 0.0, 1.0, int(ult.Button.ATTACK | ult.Button.JUMP)),
        cmd_flags=[1, 2, 3, 4],
    )
    p2 = ult.PlayerState(
        fighter_id=int(ult.Fighter.LUCINA),
        entry_id=1,
        motion_kind=0x00000000DEADBEEF,
        x=95.0,
        y=-10.0,
        vx=-0.5,
        vy=-1.5,
        percent=110.0,
        shield_hp=50.0,
        status_id=int(ult.ActionState.FALL),
        status_frame=12,
        motion_frame=11.0,
        hitstun_frames=0.0,
        shieldstun_frames=0.0,
        stocks=2,
        jumps_left=1,
        facing=-1,
        on_ground=0,
        invulnerable=0,
        is_offstage=0,
        is_amiibo=0,
        situation_kind=int(ult.SituationKind.AIR),
        is_stop=0,
        can_cancel=0,
        ctrl=ult.ControllerState(-1.0, 0.5, 0.0, 0.0, int(ult.Button.SPECIAL)),
        cmd_flags=[10, 20, 30, 40],
    )
    return ult.GameState(
        frame=1234,
        match_state=ult.MatchState.IN_GAME,
        stage_id=stage_id,
        worker_id=7,
        match_id=2,
        flags=int(ult.StateFlags.HEADLESS | ult.StateFlags.SYMBOLS_READY),
        num_ports=2,
        winner_port=-1,
        players=[p1, p2],
    )


def test_state_packet_round_trip_byte_exact():
    st = _sample_state()
    raw = ult.pack_state_packet(st)
    assert len(raw) == STATE_PACKET_SIZE == 256

    unpacked = ult.unpack_state_packet(raw)
    assert unpacked == st
    assert ult.pack_state_packet(unpacked) == raw


def test_gamestate_ergonomics_and_offstage():
    st = ult.unpack_state_packet(ult.pack_state_packet(_sample_state()))
    assert st.in_game
    assert not st.is_results
    assert st.stage == ult.Stage.BATTLEFIELD
    assert st.stage_info is not None
    assert st.stage_info.display_name == "Battlefield"

    assert st.p1.fighter == ult.Fighter.GANONDORF
    assert st.p1.character == ult.Fighter.GANONDORF
    assert st.p1.action == ult.ActionState.DASH
    assert st.p1.action_frame == 5
    assert st.p1.grounded
    assert not st.p1.offstage
    assert not st.p1.on_platform
    assert st.p1.ctrl.is_pressed(ult.Button.ATTACK)
    assert st.p1.ctrl.is_pressed("jump")
    assert not st.p1.ctrl.is_pressed(ult.Button.GUARD)

    # P2 is at x=95.0, y=-10.0 on Battlefield (right_edge=79.4) -> offstage!
    assert st.p2.fighter == ult.Fighter.LUCINA
    assert not st.p2.grounded
    assert st.p2.offstage
    assert st.is_offstage(ult.Port.P2)
    assert not st.is_offstage(ult.Port.P1)
    assert st.player(ult.Port.P1) is st.p1
    assert st.opponent(ult.Port.P1) is st.p2
    assert st.distance > 120.0


def test_player_on_platform_detection():
    st = _sample_state(stage_id=ult.Stage.BATTLEFIELD.stage_id)
    st.p1.y = 24.13
    st.p1.on_ground = 1
    assert st.p1.on_platform
    st.p1.on_ground = 0
    assert not st.p1.on_platform


def test_bad_state_packet_errors():
    with pytest.raises(ValueError, match="256 bytes"):
        ult.unpack_state_packet(b"\x00" * 10)

    bad_magic = _HEADER_STRUCT.pack(
        0xDEADBEEF, IPC_VERSION, STATE_PACKET_SIZE, 0, 0, 0, 2, -1, 0, 0, 0, 0
    ) + b"\x00" * (2 * FIGHTER_STATE_SIZE)
    with pytest.raises(ValueError, match="magic"):
        ult.unpack_state_packet(bad_magic)

    bad_ver = _HEADER_STRUCT.pack(
        IPC_STATE_MAGIC, 99, STATE_PACKET_SIZE, 0, 0, 0, 2, -1, 0, 0, 0, 0
    ) + b"\x00" * (2 * FIGHTER_STATE_SIZE)
    with pytest.raises(ValueError, match="IPC version"):
        ult.unpack_state_packet(bad_ver)


def test_action_packet_round_trip():
    ctrl = ult.Controller()
    ctrl.override(ult.Port.P1, buttons=int(ult.Button.A | ult.Button.B), stick_x=1.5, stick_y=-2.0)
    raw = ctrl.to_bytes(frame=77, flags=int(ult.ActionFlags.SHUTDOWN))
    assert len(raw) == ACTION_PACKET_SIZE == 56

    parsed = ult.Controller.from_bytes(raw)
    assert parsed.players[0].mode == int(ult.ControlMode.OVERRIDE)
    assert parsed.players[0].buttons == int(ult.Button.ATTACK | ult.Button.SPECIAL)
    assert parsed.players[0].stick_x == pytest.approx(1.0)
    assert parsed.players[0].stick_y == pytest.approx(-1.0)
    assert parsed.players[1].mode == int(ult.ControlMode.PASSTHROUGH)

    magic, ver, sz, frame, flags = struct.unpack_from("<IHHII", raw, 0)
    assert frame == 77
    assert flags == int(ult.ActionFlags.SHUTDOWN)
