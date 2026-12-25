"""End-to-end offline Windows named-pipe tests using a mock engine client.

Every test uses a unique randomized pipe name (never touching ``ssbu_ipc_*``) so it is
100% isolated from any running OpenSmash-Ultimate training workers.
"""
from __future__ import annotations

import os
import struct
import sys
import threading
import time
import uuid
from typing import List, Tuple

import pytest

import libultimate as ult
from libultimate.gamestate import ACTION_PACKET_SIZE

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows named pipes only")


def _unique_pipe() -> str:
    return rf"\\.\pipe\libultimate_test_{os.getpid()}_{uuid.uuid4().hex[:8]}"


def _make_state(
    frame: int,
    *,
    match_id: int = 1,
    match_state: ult.MatchState = ult.MatchState.IN_GAME,
    stage_id: int = int(ult.Stage.FINAL_DESTINATION),
    winner_port: int = -1,
    p1_x: float = -20.0,
    p2_x: float = 20.0,
) -> ult.GameState:
    return ult.GameState(
        frame=frame,
        match_state=match_state,
        stage_id=stage_id,
        worker_id=999,
        match_id=match_id,
        num_ports=2,
        winner_port=winner_port,
        players=[
            ult.PlayerState(fighter_id=int(ult.Fighter.FOX), entry_id=0, x=p1_x, stocks=3, on_ground=1),
            ult.PlayerState(fighter_id=int(ult.Fighter.MARIO), entry_id=1, x=p2_x, stocks=3, on_ground=1),
        ],
    )


def _mock_engine_client(
    pipe_name: str,
    states_to_send: List[ult.GameState],
    received_out: List[Tuple[int, int, ult.Controller]],
) -> None:
    """Connects to the named pipe as a client, sends StatePackets, records ActionPackets."""
    deadline = time.monotonic() + 5.0
    f = None
    while time.monotonic() < deadline:
        try:
            f = open(pipe_name, "r+b", buffering=0)
            break
        except OSError:
            time.sleep(0.01)
    assert f is not None, f"mock client could not open {pipe_name}"
    try:
        for st in states_to_send:
            f.write(ult.pack_state_packet(st))
            raw = bytearray()
            while len(raw) < ACTION_PACKET_SIZE:
                chunk = f.read(ACTION_PACKET_SIZE - len(raw))
                if not chunk:
                    return
                raw.extend(chunk)
            _magic, _ver, _sz, frame, flags = struct.unpack_from("<IHHII", raw, 0)
            ctrl = ult.Controller.from_bytes(bytes(raw))
            received_out.append((frame, flags, ctrl))
            if flags & int(ult.ActionFlags.SHUTDOWN):
                return
    finally:
        f.close()


def test_imperative_step_and_single_port_controller():
    pipe = _unique_pipe()
    states = [_make_state(f) for f in range(10, 15)]
    received: List[Tuple[int, int, ult.Controller]] = []

    with ult.Console(pipe_name=pipe, read_timeout=5.0, connect_timeout=5.0) as console:
        p1 = console.controller(ult.Port.P1)
        console.create_pipe()
        t = threading.Thread(target=_mock_engine_client, args=(pipe, states, received), daemon=True)
        t.start()

        assert console.connect()
        seen_frames = []
        while (st := console.step()) is not None:
            seen_frames.append(st.frame)
            p1.release_all()
            p1.tilt_main(1.0, 0.0)
            if st.frame % 2 == 0:
                p1.press_button(ult.Button.ATTACK)
            assert p1.flush() is True
        t.join(timeout=5.0)

    assert seen_frames == [10, 11, 12, 13, 14]
    assert len(received) == 5
    for idx, (frame, flags, ctrl) in enumerate(received):
        assert frame == 10 + idx
        assert flags == 0
        assert ctrl.players[0].mode == int(ult.ControlMode.OVERRIDE)
        assert ctrl.players[0].stick_x == pytest.approx(1.0)
        expected_btn = int(ult.Button.ATTACK) if frame % 2 == 0 else 0
        assert ctrl.players[0].buttons == expected_btn
        assert ctrl.players[1].mode == int(ult.ControlMode.PASSTHROUGH)


def test_imperative_two_port_selfplay_combines_into_single_packet():
    pipe = _unique_pipe()
    states = [_make_state(f) for f in range(1, 4)]
    received: List[Tuple[int, int, ult.Controller]] = []

    with ult.Console(pipe_name=pipe, read_timeout=5.0, connect_timeout=5.0) as console:
        p1 = console.controller(ult.Port.P1)
        p2 = console.controller(ult.Port.P2)
        console.create_pipe()
        t = threading.Thread(target=_mock_engine_client, args=(pipe, states, received), daemon=True)
        t.start()

        console.connect()
        while (st := console.step()) is not None:
            p1.simple_press(1.0, 0.0, ult.Button.ATTACK)
            p2.simple_press(-1.0, 0.5, ult.Button.GUARD)
            # First flush stages P1; second flush transmits the combined packet
            assert p1.flush() is False
            assert p2.flush() is True
        t.join(timeout=5.0)

    assert len(received) == 3
    for _frame, _flags, ctrl in received:
        assert ctrl.players[0].buttons == int(ult.Button.ATTACK)
        assert ctrl.players[0].stick_x == pytest.approx(1.0)
        assert ctrl.players[1].buttons == int(ult.Button.GUARD)
        assert ctrl.players[1].stick_x == pytest.approx(-1.0)
        assert ctrl.players[1].stick_y == pytest.approx(0.5)


def test_imperative_auto_flush_and_strict_mode_and_stop():
    pipe = _unique_pipe()
    states = [_make_state(f) for f in range(1, 5)]
    received: List[Tuple[int, int, ult.Controller]] = []

    with ult.Console(pipe_name=pipe, read_timeout=5.0, connect_timeout=5.0) as console:
        console.create_pipe()
        t = threading.Thread(target=_mock_engine_client, args=(pipe, states, received), daemon=True)
        t.start()

        console.connect()
        s1 = console.step()
        assert s1 is not None and s1.frame == 1

        # Strict mode rejects skipping send()
        with pytest.raises(RuntimeError, match="before sending action"):
            console.step(auto_flush=False)

        # Default auto_flush=True flushes passthrough and advances cleanly
        s2 = console.step()
        assert s2 is not None and s2.frame == 2

        # stop() sends SHUTDOWN for the pending frame
        console.stop()
        t.join(timeout=5.0)

    assert len(received) == 2
    assert received[0][0] == 1 and received[0][1] == 0
    assert received[1][0] == 2 and (received[1][1] & int(ult.ActionFlags.SHUTDOWN))


def test_serve_and_serve_matches_callbacks():
    pipe = _unique_pipe()
    states = [
        _make_state(1, match_id=1, match_state=ult.MatchState.IN_GAME),
        _make_state(2, match_id=1, match_state=ult.MatchState.RESULTS, winner_port=0),
        _make_state(1, match_id=2, match_state=ult.MatchState.IN_GAME),
        _make_state(2, match_id=2, match_state=ult.MatchState.RESULTS, winner_port=1),
    ]
    received: List[Tuple[int, int, ult.Controller]] = []
    started = []
    ended = []

    console = ult.Console(pipe_name=pipe, read_timeout=5.0, connect_timeout=5.0)
    console.create_pipe()
    console._proc = object()  # prevent launch() in mock pipe test; we test pipe loop directly
    # Replace _proc with None after creating a tiny dummy with poll() returning 0
    class _DoneProc:
        def poll(self):
            return 0
        def wait(self, timeout=None):
            return 0

    console._proc = _DoneProc()  # type: ignore[assignment]
    t = threading.Thread(target=_mock_engine_client, args=(pipe, states, received), daemon=True)
    t.start()

    records = console.serve_matches(
        lambda st: ult.Controller(ult.ControllerAction(buttons=int(ult.Button.JUMP))),
        max_matches=2,
        shutdown_on_last_results=True,
        on_match_start=lambda r: started.append(r.match_id),
        on_match_end=lambda r: ended.append((r.match_id, r.winner_port)),
    )
    t.join(timeout=5.0)

    assert len(records) == 2
    assert started == [1, 2]
    assert ended == [(1, 0), (2, 1)]
    assert records[0].saw_results and records[0].winner_port == 0
    assert records[1].saw_results and records[1].winner_port == 1
    assert received[-1][1] & int(ult.ActionFlags.SHUTDOWN)


def test_env_var_path_discovery_and_missing_exe_error(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENSMASH_PATH", str(tmp_path / "OpenSmash"))
    monkeypatch.setenv("LIBULTIMATE_MODS_DIR", str(tmp_path / "my_mods"))
    monkeypatch.setenv("LIBULTIMATE_WORKERS_DIR", str(tmp_path / "workers"))

    c = ult.Console(worker_id=3)
    assert c.opensmash_path == tmp_path / "OpenSmash"
    assert c.exe == tmp_path / "OpenSmash" / "build" / "ssbu.exe"
    assert c.mods_dir == tmp_path / "my_mods"
    assert c.worker_root == tmp_path / "workers" / "w3"

    with pytest.raises(ult.ConfigurationError, match="OPENSMASH_PATH"):
        c.run(match=ult.MatchConfig())
