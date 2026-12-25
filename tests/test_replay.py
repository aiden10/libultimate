"""Tests for .npz replay storage, validation, and 0-frame-drift replay policy."""
from __future__ import annotations

import math

import pytest

np = pytest.importorskip("numpy")

import libultimate as ult


def _build_synthetic_match(n_frames: int = 320):
    states = []
    # Add one COUNTDOWN frame immediately before IN_GAME frame 100
    states.append(
        ult.GameState(
            frame=99,
            match_state=ult.MatchState.COUNTDOWN,
            stage_id=ult.Stage.FINAL_DESTINATION.stage_id,
            match_id=1,
            num_ports=2,
            players=[
                ult.PlayerState(fighter_id=int(ult.Fighter.FOX), entry_id=0, stocks=3, on_ground=1),
                ult.PlayerState(fighter_id=int(ult.Fighter.MARIO), entry_id=1, stocks=3, on_ground=1),
            ],
        )
    )
    for i in range(n_frames):
        f = 100 + i
        btn0 = int(ult.Button.ATTACK) if (i % 7 == 0) else 0
        btn1 = int(ult.Button.JUMP) if (i % 9 == 0) else 0
        sx0 = math.sin(i * 0.1)
        sx1 = math.cos(i * 0.1)
        states.append(
            ult.GameState(
                frame=f,
                match_state=ult.MatchState.IN_GAME,
                stage_id=ult.Stage.FINAL_DESTINATION.stage_id,
                match_id=1,
                num_ports=2,
                players=[
                    ult.PlayerState(
                        fighter_id=int(ult.Fighter.FOX),
                        entry_id=0,
                        motion_kind=0x1000 + i,
                        x=-30.0 + 0.1 * i,
                        y=0.0,
                        stocks=3,
                        jumps_left=2,
                        facing=1,
                        on_ground=1,
                        ctrl=ult.ControllerState(sx0, 0.0, 0.0, 0.0, btn0),
                    ),
                    ult.PlayerState(
                        fighter_id=int(ult.Fighter.MARIO),
                        entry_id=1,
                        motion_kind=0x2000 + i,
                        x=30.0 - 0.1 * i,
                        y=0.0,
                        stocks=3,
                        jumps_left=2,
                        facing=-1,
                        on_ground=1,
                        ctrl=ult.ControllerState(sx1, 0.0, 0.0, 0.0, btn1),
                    ),
                ],
            )
        )
    states.append(
        ult.GameState(
            frame=100 + n_frames,
            match_state=ult.MatchState.RESULTS,
            stage_id=ult.Stage.FINAL_DESTINATION.stage_id,
            match_id=1,
            num_ports=2,
            winner_port=0,
            players=[
                ult.PlayerState(fighter_id=int(ult.Fighter.FOX), entry_id=0, stocks=1),
                ult.PlayerState(fighter_id=int(ult.Fighter.MARIO), entry_id=1, stocks=0),
            ],
        )
    )
    return states


def test_replay_save_load_validate_and_policy(tmp_path):
    states = _build_synthetic_match(320)
    out = ult.save_raw_episode(tmp_path / "ep01", states, seed=77)
    assert out.suffix == ".npz"
    assert out.is_file()

    assert ult.validate_raw_episode(out) is True
    summary = ult.summarize_episode(out)
    assert summary["stage_name"] == "end"
    assert summary["fighter_names"] == ["fox", "mario"]
    assert summary["winner_port"] == 0
    assert summary["num_frames"] == 320

    # Verify 0-frame causal replay policy alignment
    policy = ult.make_replay_policy(out)
    # On COUNTDOWN frame 99 (= first_ig_frame - 1), emits ep[0]
    c0 = policy(states[0])
    assert c0 is not None
    assert c0.players[0].buttons == int(ult.Button.ATTACK)
    # On IN_GAME ordinal 0 (frame 100), emits ep[1]
    c1 = policy(states[1])
    assert c1 is not None
    assert c1.players[0].buttons == 0

    cmp = ult.compare_replay_states(out, states)
    assert cmp["compared"] == 320
    assert cmp["matched"] == 320
    assert cmp["match_rate"] == pytest.approx(1.0)


def test_replay_validation_rejects_bad_hitstun():
    states = _build_synthetic_match(320)
    ep = ult.episode_from_states(states)
    # Put non-zero hitstun outside a damage status -> must fail validation
    ep["state_f32"][10, 0, 7] = 5.0
    with pytest.raises(ult.ReplayValidationError, match="hitstun"):
        ult.validate_raw_episode(ep)
