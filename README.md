# libultimate

A clean, `libmelee`-inspired Python library for writing **Super Smash Bros. Ultimate** (v13.0.5) bots, scripted opponents, and reinforcement-learning environments on top of **OpenSmash-Ultimate** and its native ControlModule IPC bridge.

---

## Highlights

- **`libmelee`-style imperative loop** (`console.run()` → `console.connect()` → `console.step()` + `PortController.flush()`) **and** high-throughput callback loops (`serve()`, `serve_matches()`).
- **Complete SSBU v13.0.5 enums**: all **116 stages** (`Stage`) and **96 fighters** (`Fighter` / `Character`), plus `StageForm` (`NORMAL` / `BATTLEFIELD` / `OMEGA`), `ActionState`, `Button`, `Stick`, and `Port`.
- **Combat helpers & multi-frame macros**: `player.offstage`, `player.in_hitstun`, `player.is_shielding`, `player.is_on_ledge`, `player.is_facing(opp)`, `player.distance_to_edge`, plus built-in macros (`short_hop`, `short_hop_aerial`, `smash_attack`, `up_b_recovery`, `air_dodge`, `shield_grab`, `dash_dance`).
- **Config-in-code, machine-wide discovery, or CLI/kwargs**: define `ConsoleConfig` and `MatchConfig` once in code, save a `libultimate.toml` via `python -m libultimate init`, or override any field via kwargs / CLI flags.
- **Pause-safe & fast crash detection**: `read_timeout` defaults to `None` (never times out while the game is paused or alive, while still failing immediately with `ProcessExitedError` + the tail of `worker.log` if OpenSmash exits early; pass `read_timeout=60.0` for headless RL hang watchdogs). `python -m libultimate check` verifies your paths and native bridge mod.
- **Cross-platform IPC transports**: Windows Named Pipes (`\\.\pipe\ssbu_ipc_<id>`), POSIX Unix Domain Sockets (`unix:///tmp/ssbu_ipc_<id>.sock`), and cross-platform localhost TCP (`tcp://127.0.0.1:<port>`).
- **Zero required dependencies** (pure Python stdlib); optional `[replay]` (`numpy`) and `[gym]` (`gymnasium` + `numpy`) extras.

---

## Installation

```bash
# Core library (zero third-party dependencies)
pip install -e .

# With .npz replay recording/validation support (numpy)
pip install -e ".[replay]"

# With Gymnasium RL environment wrapper (gymnasium + numpy)
pip install -e ".[gym]"

# Everything + dev test tools
pip install -e ".[all,dev]"
```

### Build the Native Bridge Mods (Required on Windows)

`libultimate` needs **`bridge_mod.dll`** loaded into OpenSmash-Ultimate via `SSBU_MODS` — it is the native hook mod that reads fighter state each frame, connects to the IPC pipe, and injects controller overrides. Without it, `ssbu.exe` boots normally and never connects to IPC.

The C++ source lives in [`native_bridge/`](native_bridge/):
- [`native_bridge/bridge_mod.cpp`](native_bridge/bridge_mod.cpp) — **required** ControlModule & state IPC bridge (`bridge_mod.dll`).
- [`native_bridge/ipc_protocol.h`](native_bridge/ipc_protocol.h) — shared binary packet layout (`StatePacket` 256 B / `ActionPacket` 56 B).
- [`native_bridge/headless_patch.cpp`](native_bridge/headless_patch.cpp) — **optional** diagnostic companion (`headless_patch.dll`) that logs and sanity-checks `SSBU_*` worker env vars at startup (OpenSmash's runtime already implements headless/fast-forward/mute itself).

Build them using OpenSmash-Ultimate's `build_mod.py` helper (run from inside your `OpenSmash-Ultimate` folder):

```powershell
# Required: builds bridge_mod.dll into your chosen mods folder
python ssbu-recomp\fighter_sdk\tools\build_mod.py C:\path\to\libultimate\native_bridge\bridge_mod.cpp C:\path\to\mods

# Optional: builds headless_patch.dll (env-var logging companion)
python ssbu-recomp\fighter_sdk\tools\build_mod.py C:\path\to\libultimate\native_bridge\headless_patch.cpp C:\path\to\mods
```

*(If `libultimate` is next to `OpenSmash-Ultimate`, you can use `..\libultimate\native_bridge\bridge_mod.cpp` and `..\libultimate\mods`.)*

Then point `mods_dir` / `LIBULTIMATE_MODS_DIR` at that output folder.

---

### One-Time Machine Setup & Diagnostics

```bash
# Create a user-wide config once (~/.config/libultimate/config.toml or %APPDATA%\libultimate\config.toml)
python -m libultimate init --user --opensmash "C:\path\to\OpenSmash-Ultimate" --mods "C:\path\to\mods"

# Verify OpenSmash executable, dump/modules, and native bridge mod DLL
python -m libultimate check

# Browse all 116 stages and 96 fighters from the terminal
python -m libultimate stages --search battlefield
python -m libultimate fighters --search ganon
```

---

## Configuration (`ConsoleConfig` + `MatchConfig`)

Define paths and runtime settings directly in code, auto-discover from `./libultimate.toml` / user config / env vars via `ConsoleConfig.discover()`, or pass kwargs directly (explicit kwargs always take precedence):

```python
import libultimate as ult

# Define directly in code:
config = ult.ConsoleConfig(
    opensmash_path=r"C:\path\to\OpenSmash-Ultimate",
    mods_dir=r"C:\path\to\mods",
    worker_id=0,
    headless=False,
)

# Or discover automatically from user config -> ./libultimate.toml -> env vars:
# config = ult.ConsoleConfig.discover(worker_id=0, headless=False)
```

| Setting | `ConsoleConfig` / `Console(...)` field | Environment Variable |
|---|---|---|
| OpenSmash-Ultimate root | `opensmash_path` | `OPENSMASH_PATH` (or `LIBULTIMATE_OPENSMASH_PATH`) |
| Explicit executable | `exe` | `LIBULTIMATE_EXE` |
| Native bridge mods folder | `mods_dir` | `LIBULTIMATE_MODS_DIR` |
| Isolated worker data root | `worker_root` | `LIBULTIMATE_WORKERS_DIR` |
| IPC endpoint / transport | `endpoint` / `pipe_name` | `LIBULTIMATE_IPC_ENDPOINT` |

---

## Quickstart (`libmelee`-Style Imperative Loop)

Both plain strings (`"fox"`, `"hollow bastion"`, `"omega"`) and global enums (`Fighter.FOX`, `Stage.HOLLOW_BASTION`, `StageForm.OMEGA`) work in `MatchConfig`:

```python
import libultimate as ult

config = ult.ConsoleConfig.discover(worker_id=0, headless=False)

match = ult.MatchConfig(
    p1=ult.Fighter.FOX,
    p2=ult.Fighter.MARIO,
    p1_type="human",                # Use "human" for any port driven by IPC override
    p2_type="cpu",
    cpu_level=9,
    stage=ult.Stage.BATTLEFIELD,    # Or "battlefield", "fd", Stage.HOLLOW_BASTION, etc.
    form=ult.StageForm.NORMAL,      # NORMAL, BATTLEFIELD ("bf"), or OMEGA
    stocks=3,
    time_minutes=7,
)

with ult.Console(config) as console:
    p1 = console.controller(ult.Port.P1)

    console.run(match=match)
    console.connect()

    while (state := console.step()) is not None:
        if state.is_results:
            break
        if not state.in_game:
            p1.cancel_macro().passthrough().flush()
            continue

        # Finish any in-progress multi-frame macro first
        if p1.step_macro():
            p1.flush()
            continue

        me = state.p1
        p1.release_all()

        if me.offstage:
            dx = -1.0 if me.x > 0 else 1.0
            p1.queue_macro(ult.up_b_recovery(dx)).step_macro()
        elif state.distance < 18.0 and me.grounded:
            p1.queue_macro(ult.short_hop_aerial(attack_x=1.0 if state.dx() > 0 else -1.0)).step_macro()
        else:
            p1.tilt_analog(ult.Stick.MAIN, 1.0 if state.dx() > 0 else -1.0, 0.0)

        p1.flush()
```

### Conventions (vs. `libmelee`)

- **Sticks are signed `[-1.0, +1.0]`** with `(0.0, 0.0)` as neutral (unlike `libmelee`'s `[0.0, 1.0]` GameCube range).
- **Ports are 0-indexed**: use `Port.P1` (`0`) and `Port.P2` (`1`) everywhere (`state.players[Port.P1]`, `state.p1`, `console.controller(Port.P1)`, `state.winner_port`).
- **Two-player self-play**: attach both `p1 = console.controller(Port.P1)` and `p2 = console.controller(Port.P2)`. Calling `p1.flush()` stages P1; calling `p2.flush()` transmits one combined 56-byte `ActionPacket`.

---

## High-Throughput Callback API & Gymnasium Wrapper

### Callback API (`serve_matches`)

```python
import libultimate as ult

matches = [
    ult.MatchConfig(p1=ult.Fighter.GANONDORF, p2=ult.Fighter.LUCINA, stage=ult.Stage.FINAL_DESTINATION, seed=1001 + i)
    for i in range(5)
]

def policy(state: ult.GameState):
    if not state.in_game:
        return None
    ctrl = ult.Controller()
    ctrl.override(ult.Port.P1, stick_x=1.0 if state.dx() > 0 else -1.0)
    return ctrl

with ult.Console(ult.ConsoleConfig.discover(worker_id=10, headless=True)) as console:
    records = console.serve_matches(policy, matches=matches)
    for rec in records:
        print(f"match={rec.match_id} winner={rec.winner_port} frames={rec.packet_count}")
```

### Optional Gymnasium Environment (`libultimate.gym`)

```python
from libultimate.gym import UltimateEnv
import libultimate as ult

env = UltimateEnv(
    config=ult.ConsoleConfig.discover(worker_id=20),
    match=ult.MatchConfig(p1=ult.Fighter.FOX, p2=ult.Fighter.MARIO, stage=ult.Stage.FINAL_DESTINATION),
    headless=True,
)
obs, info = env.reset(seed=42)
obs, reward, terminated, truncated, info = env.step(env.action_space.sample())
env.close()
```

---

## Stages, Stage Forms, Fighters & Match Options

See **[docs/REFERENCE.md](docs/REFERENCE.md)** for the complete reference of all **116 `Stage` enum members**, **96 `Fighter` enum members**, stage forms (`normal`, `battlefield`, `omega`), costumes, item levels, and `MatchConfig` fields (note: OpenSmash-Ultimate's `SSBU_DEBUG_MATCH` does not currently support overriding music/BGM).

---

## Cross-Platform Support

- **Windows**: Default Win32 Named Pipes (`\\.\pipe\ssbu_ipc_<id>`), matching OpenSmash-Ultimate's native Windows mod loader (`hook_host.c`) and `native_bridge/bridge_mod.cpp`.
- **Linux / macOS**: The Python client supports `build-linux/ssbu` / `build-mac/ssbu`, POSIX Unix Domain Sockets (`/tmp/ssbu_ipc_<id>.sock`), and localhost TCP (`endpoint="tcp://127.0.0.1:<port>"`, also useful for WSL2 → Windows). However, OpenSmash's `build_mod.py` / `hook_host.c` currently loads native mods on Windows only, and `native_bridge/bridge_mod.cpp` currently uses Win32 Named Pipes — so live engine control on Linux/macOS requires porting both the mod loader and bridge transport first. (Offline replay analysis, config tooling, and tests work on all platforms.)

---

## Examples

See [examples/](examples/):
- [basic_bot.py](examples/basic_bot.py) — imperative `step()`, `PortController`, combat helpers, and macros
- [items_match.py](examples/items_match.py) — casual match with `items="high"`, stage hazards, and costumes
- [human_vs_bot.py](examples/human_vs_bot.py) — windowed human (P1) vs. scripted bot (P2)
- [multi_match_callback.py](examples/multi_match_callback.py) — headless batch run with `serve_matches`
- [record_and_replay.py](examples/record_and_replay.py) — recording, validating, and replaying `.npz` episodes
- [gym_env.py](examples/gym_env.py) — Gymnasium RL loop using `libultimate.gym.UltimateEnv`

## Running Tests

All unit, macro, config, doctor, Gymnasium, TCP, and Windows named-pipe tests run offline using an in-process mock engine client:

```bash
pytest
```
