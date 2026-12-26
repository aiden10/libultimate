"""Offline tests for cross-platform transports (TCP/AF_UNIX), crash detection, doctor CLI, and Gym env."""
from __future__ import annotations

import socket
import struct
import threading
import time
from typing import List, Tuple

import pytest

import libultimate as ult
from libultimate.__main__ import main as cli_main
from libultimate.gamestate import ACTION_PACKET_SIZE


def _make_state(
    frame: int,
    *,
    match_state: ult.MatchState = ult.MatchState.IN_GAME,
    p1_pct: float = 0.0,
    p2_pct: float = 0.0,
    p1_stocks: int = 3,
    p2_stocks: int = 3,
    winner_port: int = -1,
) -> ult.GameState:
    return ult.GameState(
        frame=frame,
        match_state=match_state,
        stage_id=ult.Stage.FINAL_DESTINATION.stage_id,
        match_id=1,
        num_ports=2,
        winner_port=winner_port,
        players=[
            ult.PlayerState(
                fighter_id=int(ult.Fighter.FOX),
                entry_id=0,
                x=-20.0,
                percent=p1_pct,
                stocks=p1_stocks,
                on_ground=1,
            ),
            ult.PlayerState(
                fighter_id=int(ult.Fighter.MARIO),
                entry_id=1,
                x=20.0,
                percent=p2_pct,
                stocks=p2_stocks,
                on_ground=1,
            ),
        ],
    )


def _tcp_mock_client(
    host: str,
    port: int,
    states: List[ult.GameState],
    received: List[Tuple[int, int, ult.Controller]],
) -> None:
    sock = socket.create_connection((host, port), timeout=5.0)
    try:
        for st in states:
            sock.sendall(ult.pack_state_packet(st))
            raw = bytearray()
            while len(raw) < ACTION_PACKET_SIZE:
                chunk = sock.recv(ACTION_PACKET_SIZE - len(raw))
                if not chunk:
                    return
                raw.extend(chunk)
            _m, _v, _s, frame, flags = struct.unpack_from("<IHHII", raw, 0)
            received.append((frame, flags, ult.Controller.from_bytes(bytes(raw))))
            if flags & int(ult.ActionFlags.SHUTDOWN):
                return
    finally:
        sock.close()


def test_cross_platform_tcp_transport_step_and_flush():
    states = [_make_state(f) for f in range(1, 5)]
    received: List[Tuple[int, int, ult.Controller]] = []

    with ult.Console(endpoint="tcp://127.0.0.1:0", read_timeout=5.0, connect_timeout=5.0) as console:
        p1 = console.controller(ult.Port.P1)
        console.open_transport()
        assert console.endpoint.startswith("tcp://127.0.0.1:")
        port = int(console.endpoint.rsplit(":", 1)[1])

        t = threading.Thread(target=_tcp_mock_client, args=("127.0.0.1", port, states, received), daemon=True)
        t.start()

        assert console.connect()
        frames = []
        while (st := console.step()) is not None:
            frames.append(st.frame)
            p1.simple_press(1.0, 0.0, ult.Button.ATTACK)
            assert p1.flush() is True
        t.join(timeout=5.0)

    assert frames == [1, 2, 3, 4]
    assert len(received) == 4
    assert all(ctrl.players[0].buttons == int(ult.Button.ATTACK) for _, _, ctrl in received)


@pytest.mark.skipif(not hasattr(socket, "AF_UNIX"), reason="AF_UNIX not available")
def test_unix_socket_transport(tmp_path):
    sock_path = tmp_path / "test_ipc.sock"
    states = [_make_state(1), _make_state(2)]
    received: List[Tuple[int, int, ult.Controller]] = []

    def _unix_client():
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(5.0)
        s.connect(str(sock_path))
        try:
            for st in states:
                s.sendall(ult.pack_state_packet(st))
                raw = bytearray()
                while len(raw) < ACTION_PACKET_SIZE:
                    chunk = s.recv(ACTION_PACKET_SIZE - len(raw))
                    if not chunk:
                        return
                    raw.extend(chunk)
                _m, _v, _s, frame, flags = struct.unpack_from("<IHHII", raw, 0)
                received.append((frame, flags, ult.Controller.from_bytes(bytes(raw))))
        finally:
            s.close()

    with ult.Console(endpoint=f"unix://{sock_path}", read_timeout=5.0, connect_timeout=5.0) as console:
        console.open_transport()
        t = threading.Thread(target=_unix_client, daemon=True)
        t.start()
        assert console.connect()
        seen = []
        while (st := console.step()) is not None:
            seen.append(st.frame)
            console.send(ult.Controller())
        t.join(timeout=5.0)

    assert seen == [1, 2]
    assert len(received) == 2


def test_connect_fails_fast_when_process_exits_early(tmp_path):
    log_file = tmp_path / "worker.log"
    log_file.write_text("boot line 1\nfatal: bad stage name\n", encoding="utf-8")

    class _CrashedProc:
        def __init__(self):
            self._t0 = time.monotonic()

        def poll(self):
            # Simulate process crashing 0.1s after launch
            return 139 if (time.monotonic() - self._t0) >= 0.1 else None

        def kill(self):
            pass

        def wait(self, timeout=None):
            return 139

    t0 = time.monotonic()
    with ult.Console(endpoint="tcp://127.0.0.1:0", connect_timeout=30.0) as console:
        console.log_path = log_file
        console._proc = _CrashedProc()  # type: ignore[assignment]
        with pytest.raises(ult.ProcessExitedError) as exc_info:
            console.connect()
    elapsed = time.monotonic() - t0

    assert elapsed < 3.0, f"expected fast failure, took {elapsed:.2f}s"
    assert exc_info.value.returncode == 139
    assert "fatal: bad stage name" in str(exc_info.value)


def test_doctor_check_setup_and_cli(tmp_path, capsys):
    # Incomplete directory -> check_setup fails with clear hints
    bad_cfg = ult.ConsoleConfig(opensmash_path=tmp_path / "missing", mods_dir=tmp_path / "missing_mods")
    rep = ult.check_setup(bad_cfg, discover=False)
    assert not rep.ok
    assert "NOT READY" in rep.format()

    # Complete directory with exe, dump/modules, mods dll, save
    os_root = tmp_path / "OpenSmash"
    (os_root / "build").mkdir(parents=True)
    exe_name = "ssbu.exe" if ult.console.sys.platform == "win32" else "ssbu"
    (os_root / "build" / exe_name).write_bytes(b"exe")
    (os_root / "dump" / "modules").mkdir(parents=True)
    (os_root / "save").mkdir(parents=True)
    mods = tmp_path / "Mods"
    mods.mkdir()
    lib_ext = ".dll" if ult.console.sys.platform == "win32" else ".so"
    other_lib = mods / f"headless_patch{lib_ext}"
    other_lib.write_bytes(b"lib")

    warn_cfg = ult.ConsoleConfig(opensmash_path=os_root, mods_dir=mods)
    rep_warn = ult.check_setup(warn_cfg, discover=False)
    assert rep_warn.ok
    assert any("bridge_mod" in w.detail for w in rep_warn.warnings)

    (mods / f"bridge_mod{lib_ext}").write_bytes(b"bridge")
    good_cfg = ult.ConsoleConfig(opensmash_path=os_root, mods_dir=mods)
    rep_ok = ult.check_setup(good_cfg, discover=False)
    assert rep_ok.ok
    assert not rep_ok.warnings
    assert "READY" in rep_ok.format()

    # CLI subcommands
    cfg_out = tmp_path / "libultimate.toml"
    assert cli_main(["init", "--out", str(cfg_out), "--opensmash", str(os_root), "--mods", str(mods)]) == 0
    assert cfg_out.is_file()
    assert cli_main(["check", "--config", str(cfg_out)]) == 0
    assert cli_main(["stages", "--search", "hollow"]) == 0
    out_stages = capsys.readouterr().out
    assert "HOLLOW_BASTION" in out_stages and "trail_castle" in out_stages

    assert cli_main(["fighters", "--search", "ganon"]) == 0
    out_fighters = capsys.readouterr().out
    assert "GANONDORF" in out_fighters


def test_gym_ultimate_env_offline_episode():
    np = pytest.importorskip("numpy")
    from libultimate.gym import OBS_DIM, UltimateEnv

    states = [
        _make_state(1, match_state=ult.MatchState.MENU),
        _make_state(2, match_state=ult.MatchState.COUNTDOWN),
        _make_state(3, match_state=ult.MatchState.IN_GAME, p1_pct=0.0, p2_pct=0.0, p1_stocks=3, p2_stocks=3),
        _make_state(4, match_state=ult.MatchState.IN_GAME, p1_pct=0.0, p2_pct=15.0, p1_stocks=3, p2_stocks=3),
        _make_state(5, match_state=ult.MatchState.RESULTS, p1_pct=0.0, p2_pct=15.0, p1_stocks=3, p2_stocks=2, winner_port=0),
    ]
    received: List[Tuple[int, int, ult.Controller]] = []
    client_thread_holder = []

    def _factory(_cfg, _match):
        c = ult.Console(endpoint="tcp://127.0.0.1:0", read_timeout=5.0, connect_timeout=5.0)
        c.open_transport()
        port = int(c.endpoint.rsplit(":", 1)[1])
        t = threading.Thread(target=_tcp_mock_client, args=("127.0.0.1", port, states, received), daemon=True)
        t.start()
        client_thread_holder.append(t)
        c.connect()
        return c

    env = UltimateEnv(
        config=ult.ConsoleConfig(),
        match=ult.MatchConfig(p1=ult.Fighter.FOX, p2=ult.Fighter.MARIO, stage=ult.Stage.FINAL_DESTINATION),
        console_factory=_factory,
    )
    try:
        obs, info = env.reset(seed=7)
        assert obs.shape == (OBS_DIM,)
        assert obs.dtype == np.float32
        assert info["frame"] == 3  # skipped MENU & COUNTDOWN

        # Step 1: dealt 15% damage -> reward = +0.15
        act_vec = np.array([1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0], dtype=np.float32)
        obs, r1, term1, trunc1, _info1 = env.step(act_vec)
        assert r1 == pytest.approx(0.15)
        assert not term1 and not trunc1

        # Step 2: opponent loses 1 stock (+1.0) + RESULTS win (+0.5) -> reward = +1.5
        obs, r2, term2, trunc2, info2 = env.step({"sticks": [0.0, 1.0, 0.0, 0.0], "buttons": [0, 1, 0, 0, 0]})
        assert r2 == pytest.approx(1.5)
        assert term2 is True and trunc2 is False
        assert info2["winner_port"] == 0
    finally:
        env.close()
        for t in client_thread_holder:
            t.join(timeout=5.0)

    # Frame 3 action had ATTACK pressed; Frame 4 action had SPECIAL pressed
    assert received[2][2].players[0].buttons == int(ult.Button.ATTACK)
    assert received[3][2].players[0].buttons == int(ult.Button.SPECIAL)


def test_pause_never_times_out_by_default_and_explicit_timeout_still_works():
    # Default read_timeout is None (pause-safe), and None overrides a finite config value
    assert ult.ConsoleConfig().read_timeout is None
    assert ult.Console(endpoint="tcp://127.0.0.1:0").read_timeout is None
    cfg_finite = ult.ConsoleConfig(read_timeout=15.0)
    assert ult.Console(cfg_finite, read_timeout=None, endpoint="tcp://127.0.0.1:0").read_timeout is None

    # Simulate a mid-match pause spanning several transport poll_intervals -> must NOT time out
    states = [_make_state(1), _make_state(2)]
    received: List[Tuple[int, int, ult.Controller]] = []

    def _pausing_tcp_client(host: str, port: int) -> None:
        sock = socket.create_connection((host, port), timeout=5.0)
        try:
            # Frame 1
            sock.sendall(ult.pack_state_packet(states[0]))
            raw = sock.recv(ACTION_PACKET_SIZE)
            received.append((1, 0, ult.Controller.from_bytes(raw)))
            # Pause for 0.35s (7x poll_interval of 0.05s)
            time.sleep(0.35)
            # Unpause -> Frame 2
            sock.sendall(ult.pack_state_packet(states[1]))
            raw2 = sock.recv(ACTION_PACKET_SIZE)
            received.append((2, 0, ult.Controller.from_bytes(raw2)))
        finally:
            sock.close()

    with ult.Console(endpoint="tcp://127.0.0.1:0", connect_timeout=5.0) as console:
        console._transport.poll_interval = 0.05
        assert console.read_timeout is None
        console.open_transport()
        port = int(console.endpoint.rsplit(":", 1)[1])
        t = threading.Thread(target=_pausing_tcp_client, args=("127.0.0.1", port), daemon=True)
        t.start()

        console.connect()
        s1 = console.step()
        assert s1 is not None and s1.frame == 1
        console.send(ult.Controller())

        # Waits peacefully through the pause with no TimeoutError
        s2 = console.step()
        assert s2 is not None and s2.frame == 2
        console.send(ult.Controller())
        t.join(timeout=5.0)

    assert len(received) == 2

    # Explicit finite read_timeout still raises TimeoutError when the engine goes silent
    hold_open = threading.Event()

    def _silent_tcp_client(host: str, port: int) -> None:
        sock = socket.create_connection((host, port), timeout=5.0)
        try:
            hold_open.wait(timeout=5.0)
        finally:
            sock.close()

    with ult.Console(endpoint="tcp://127.0.0.1:0", read_timeout=0.15, connect_timeout=5.0) as console:
        console._transport.poll_interval = 0.05
        console.open_transport()
        port = int(console.endpoint.rsplit(":", 1)[1])
        t = threading.Thread(target=_silent_tcp_client, args=("127.0.0.1", port), daemon=True)
        t.start()
        console.connect()
        with pytest.raises(TimeoutError):
            console.step()
        hold_open.set()
        t.join(timeout=5.0)

