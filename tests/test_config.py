"""Tests for ConsoleConfig, MatchConfig helpers, file/env loading, and Console overrides."""
from __future__ import annotations

import json
import sys

import pytest

import libultimate as ult


def test_console_config_replace_and_with_overrides():
    base = ult.ConsoleConfig(
        opensmash_path=r"C:\opensmash",
        mods_dir=r"C:\mods",
        worker_id=2,
        headless=False,
        read_timeout=45.0,
    )
    updated = base.replace(worker_id=9, headless=True)
    assert base.worker_id == 2 and base.headless is False
    assert updated.worker_id == 9 and updated.headless is True
    assert updated.opensmash_path == r"C:\opensmash"

    # with_overrides ignores None values (ideal for CLI flag overlays)
    overlaid = base.with_overrides(opensmash_path=None, worker_id=12, mods_dir=r"C:\other")
    assert overlaid.opensmash_path == r"C:\opensmash"
    assert overlaid.mods_dir == r"C:\other"
    assert overlaid.worker_id == 12


def test_console_config_from_toml_and_json(tmp_path):
    toml_path = tmp_path / "libultimate.toml"
    toml_path.write_text(
        '[console]\n'
        'opensmash_path = "C:/OpenSmash"\n'
        'mods_dir = "C:/Mods"\n'
        'worker_id = 4\n'
        'headless = true\n'
        'deterministic = true\n'
        'fixed_seed = 999\n',
        encoding="utf-8",
    )
    cfg = ult.ConsoleConfig.from_file(toml_path, worker_id=7)
    assert cfg.opensmash_path == "C:/OpenSmash"
    assert cfg.mods_dir == "C:/Mods"
    assert cfg.worker_id == 7
    assert cfg.headless is True
    assert cfg.deterministic is True
    assert cfg.fixed_seed == 999

    json_path = tmp_path / "config.json"
    json_path.write_text(
        json.dumps({"ssbu_root": "C:/LegacySmash", "mods_dir": "C:/Mods2", "read_timeout": 90.0}),
        encoding="utf-8",
    )
    cfg2 = ult.ConsoleConfig.from_file(json_path)
    assert cfg2.opensmash_path == "C:/LegacySmash"
    assert cfg2.mods_dir == "C:/Mods2"
    assert cfg2.read_timeout == pytest.approx(90.0)


def test_console_config_from_env(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENSMASH_PATH", str(tmp_path / "OS"))
    monkeypatch.setenv("LIBULTIMATE_MODS_DIR", str(tmp_path / "MODS"))
    monkeypatch.setenv("LIBULTIMATE_WORKERS_DIR", str(tmp_path / "WORKERS"))

    cfg = ult.ConsoleConfig.from_env(worker_id=5)
    assert cfg.opensmash_path == str(tmp_path / "OS")
    assert cfg.mods_dir == str(tmp_path / "MODS")
    assert cfg.worker_root == str(tmp_path / "WORKERS" / "w5")
    assert cfg.worker_id == 5


@pytest.mark.skipif(sys.platform != "win32", reason="Windows Console only")
def test_console_accepts_config_positional_kwarg_and_overrides(tmp_path):
    cfg = ult.ConsoleConfig(
        opensmash_path=tmp_path / "OpenSmash",
        mods_dir=tmp_path / "Mods",
        worker_id=11,
        read_timeout=75.0,
        connect_timeout=180.0,
        headless=False,
    )

    # Positional config
    c1 = ult.Console(cfg)
    assert c1.worker_id == 11
    assert c1.opensmash_path == tmp_path / "OpenSmash"
    assert c1.mods_dir == tmp_path / "Mods"
    assert c1.read_timeout == pytest.approx(75.0)
    assert c1.connect_timeout == pytest.approx(180.0)

    # Keyword config + explicit overrides win
    c2 = ult.Console(config=cfg, worker_id=22, mods_dir=tmp_path / "OverrideMods", read_timeout=15.0)
    assert c2.worker_id == 22
    assert c2.mods_dir == tmp_path / "OverrideMods"
    assert c2.opensmash_path == tmp_path / "OpenSmash"
    assert c2.read_timeout == pytest.approx(15.0)

    # Cannot pass both positionally and as config=
    with pytest.raises(TypeError):
        ult.Console(cfg, config=cfg)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows Console only")
def test_console_run_and_launch_inherit_config_defaults(monkeypatch, tmp_path):
    # Prepare fake exe and mods dir so launch() reaches subprocess.Popen (mocked!)
    os_root = tmp_path / "OpenSmash"
    (os_root / "build").mkdir(parents=True)
    (os_root / "build" / "ssbu.exe").write_bytes(b"fake")
    mods = tmp_path / "Mods"
    mods.mkdir()

    captured = {}

    class _FakeProc:
        def poll(self):
            return 0
        def wait(self, timeout=None):
            return 0

    def _fake_popen(args, *, cwd, env, stdout, stderr, creationflags):
        captured["args"] = args
        captured["env"] = env
        return _FakeProc()

    monkeypatch.setattr("libultimate.console.subprocess.Popen", _fake_popen)

    cfg = ult.ConsoleConfig(
        opensmash_path=os_root,
        mods_dir=mods,
        worker_root=tmp_path / "w_run",
        worker_id=90,
        pipe_name=r"\\.\pipe\libultimate_cfg_test_dummy",
        headless=True,
        deterministic=True,
        fixed_seed=555,
        extra_env={"CUSTOM_FLAG": "hello"},
        extra_args=["--extra"],
    )

    with ult.Console(cfg) as c:
        c.run(match=ult.MatchConfig(p1="fox", p2="mario", stage="fd"))

    assert captured["env"]["SSBU_HEADLESS"] == "1"
    assert captured["env"]["SSBU_FFW"] == "1"
    assert captured["env"]["SSBU_RENDERER"] == "null"
    assert captured["env"]["SSBU_DETERMINISTIC"] == "1"
    assert captured["env"]["SSBU_FIXED_SEED"] == "555"
    assert captured["env"]["CUSTOM_FLAG"] == "hello"
    assert "p1=fox,p2=mario" in captured["env"]["SSBU_DEBUG_MATCH"]
    assert "stage=end" in captured["env"]["SSBU_DEBUG_MATCH"]
    assert "--extra" in captured["args"]

    # Explicit kwarg on run() overrides ConsoleConfig.headless
    captured.clear()
    with ult.Console(cfg.replace(worker_root=tmp_path / "w_override")) as c2:
        c2.run(match=ult.MatchConfig(p1="fox", p2="mario"), headless=False)
    assert captured["env"]["SSBU_HEADLESS"] == "0"
    assert captured["env"]["SSBU_FFW"] == "0"
    assert captured["env"]["SSBU_RENDERER"] == "auto"


def test_match_config_helpers():
    base = ult.MatchConfig(p1="fox", p2="mario", stage="battlefield", items="off", hazards="off")
    m2 = base.with_overrides(p1=None, p2="ganondorf", seed=77)
    assert m2.p1 == "fox"
    assert m2.p2 == "ganondorf"
    assert m2.seed == 77
    assert "p2=ganon" in m2.to_debug_match()

    m3 = ult.MatchConfig.from_dict({"p1": "joker", "p2": "cloud", "stock": 2, "cpu": 8, "stage": "ps2"})
    line = m3.to_debug_match()
    assert "p1=jack" in line
    assert "p2=cloud" in line
    assert "stock=2" in line
    assert "cpu=8" in line
    assert "stage=poke_stadium2" in line


def test_console_config_save_and_discover_precedence(monkeypatch, tmp_path):
    user_cfg_path = tmp_path / "user" / "config.toml"
    proj_dir = tmp_path / "proj"
    proj_dir.mkdir()
    proj_cfg_path = proj_dir / "libultimate.toml"

    # Save user-level config
    ult.ConsoleConfig(
        opensmash_path=str(tmp_path / "UserOpenSmash"),
        mods_dir=str(tmp_path / "UserMods"),
        worker_id=3,
        headless=True,
    ).save(user_cfg_path)

    # Save project-level config overriding mods_dir & worker_id
    ult.ConsoleConfig(
        mods_dir=str(tmp_path / "ProjMods"),
        worker_id=7,
    ).save(proj_cfg_path)

    monkeypatch.setattr(ult.ConsoleConfig, "default_user_config_path", classmethod(lambda cls: user_cfg_path))
    monkeypatch.delenv("OPENSMASH_PATH", raising=False)
    monkeypatch.delenv("LIBULTIMATE_OPENSMASH_PATH", raising=False)
    monkeypatch.delenv("LIBULTIMATE_MODS_DIR", raising=False)
    monkeypatch.delenv("LIBULTIMATE_EXE", raising=False)
    monkeypatch.delenv("LIBULTIMATE_WORKERS_DIR", raising=False)
    monkeypatch.delenv("LIBULTIMATE_IPC_ENDPOINT", raising=False)

    # User + project merge cleanly
    cfg = ult.ConsoleConfig.discover(cwd=proj_dir)
    assert cfg.opensmash_path == str(tmp_path / "UserOpenSmash")
    assert cfg.mods_dir == str(tmp_path / "ProjMods")
    assert cfg.worker_id == 7
    assert cfg.headless is True

    # Env vars override project config, and explicit kwargs override env vars
    monkeypatch.setenv("LIBULTIMATE_MODS_DIR", str(tmp_path / "EnvMods"))
    cfg2 = ult.ConsoleConfig.discover(cwd=proj_dir, worker_id=99)
    assert cfg2.mods_dir == str(tmp_path / "EnvMods")
    assert cfg2.worker_id == 99

    # JSON save round-trip
    json_out = tmp_path / "saved.json"
    cfg2.save(json_out)
    reloaded = ult.ConsoleConfig.from_file(json_out)
    assert reloaded.worker_id == 99
    assert reloaded.mods_dir == str(tmp_path / "EnvMods")

