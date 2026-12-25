# libultimate

A clean, `libmelee`-inspired Python library for writing **Super Smash Bros. Ultimate** (v13.0.5) bots, scripted opponents, and reinforcement-learning environments on top of **OpenSmash-Ultimate** and its native ControlModule IPC bridge.

---

## How It Works

`libultimate` communicates with `OpenSmash-Ultimate` over a lock-step **Windows Named Pipe** (`\\.\pipe\ssbu_ipc_<worker_id>`):

1. **Game + Native Bridge Mod**: `Console.run()` / `Console.launch()` starts `OpenSmash-Ultimate`'s `ssbu.exe` with the native ControlModule bridge mod loaded (`SSBU_MODS`), isolated per-worker save/shader directories, and optional auto-navigation menu sequences (`SSBU_SEQ`).
2. **Lock-step Frame IPC (1 engine logic frame = 1 Python step)**:
   - At the end of frame `t`, the native bridge sends a **256-byte `StatePacket`** containing both fighters' positions, velocities, percent, shield HP, `status_id`, `status_frame`, `motion_kind`, hitstun/shieldstun, stocks, jumps, facing, grounded/invulnerable/hitlag/cancel flags, observed inputs, stage ID, and match state.
   - The engine pauses until Python replies with a **56-byte `ActionPacket`** specifying each port's mode (`PASSTHROUGH` or `OVERRIDE`), 5 logical buttons (`ATTACK`, `SPECIAL`, `JUMP`, `GUARD`, `GRAB`), main stick, and C-stick.
   - The returned action executes on engine frame `t + 1`.
3. **Worker Isolation**: Every `worker_id` gets its own save copy (auto-patched via `libultimate.save` so unlock/Challenge popups never interrupt matches), config files, logs, and named pipe — enabling parallel headless RL rollouts or real-time windowed play.

---

## Installation

```bash
# Editable install (core library has zero third-party dependencies)
pip install -e .

# With .npz replay recording/validation support (numpy)
pip install -e ".[replay]"

# With development/test tools (pytest + numpy)
pip install -e ".[dev]"
```

### Configuration (`ConsoleConfig` + `MatchConfig`)

Define paths and runtime settings once in code with `ConsoleConfig` (or load them from a `.toml`/`.json` file, env vars, or keyword arguments — explicit keyword arguments always override `ConsoleConfig` fields):

```python
import libultimate as ult

config = ult.ConsoleConfig(
    opensmash_path=r"C:\path\to\OpenSmash-Ultimate",
    mods_dir=r"C:\path\to\mods",
    worker_id=0,
    headless=False,
)

# Or load from a config file / environment variables:
# config = ult.ConsoleConfig.from_file("libultimate.toml")
# config = ult.ConsoleConfig.from_env(worker_id=0)
```

Environment variable fallbacks (used whenever a path is `None`):

| Setting | `ConsoleConfig` / `Console(...)` field | Environment Variable |
|---|---|---|
| OpenSmash-Ultimate root | `opensmash_path` | `OPENSMASH_PATH` (or `LIBULTIMATE_OPENSMASH_PATH`) |
| Explicit `ssbu.exe` path | `exe` | `LIBULTIMATE_EXE` |
| Native bridge mods folder | `mods_dir` | `LIBULTIMATE_MODS_DIR` |
| Isolated worker data root | `worker_root` | `LIBULTIMATE_WORKERS_DIR` |

---

## Quickstart (`libmelee`-Style Imperative Loop)

Both plain strings (`"fox"`, `"battlefield"`, `"fd"`) and typed enums (`Fighter.FOX`, `Stage.BATTLEFIELD`) work in `MatchConfig`:

```python
import libultimate as ult

config = ult.ConsoleConfig(
    opensmash_path=r"C:\path\to\OpenSmash-Ultimate",
    mods_dir=r"C:\path\to\mods",
    worker_id=0,
    headless=False,
)

match = ult.MatchConfig(
    p1="fox",
    p2="mario",
    p1_type="human",   # Use "human" for any port driven by IPC override
    p2_type="cpu",
    cpu_level=9,
    stage="battlefield",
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
            p1.passthrough()
            p1.flush()
            continue

        me = state.p1
        opp = state.p2
        p1.release_all()

        if me.offstage:
            # Recover toward center stage
            dx = -1.0 if me.x > 0 else 1.0
            p1.tilt_analog(ult.Stick.MAIN, dx, 1.0)
            p1.press_button(ult.Button.SPECIAL)
        else:
            dx = 1.0 if opp.x > me.x else -1.0
            p1.tilt_analog(ult.Stick.MAIN, dx, 0.0)
            if state.distance < 18.0:
                p1.press_button(ult.Button.ATTACK)

        p1.flush()
```

You can also pass kwargs directly without `ConsoleConfig` (or override individual fields from a shared config):

```python
# Direct kwargs
console = ult.Console(worker_id=0, opensmash_path=r"C:\path\to\OpenSmash-Ultimate", mods_dir=r"C:\path\to\mods")

# Shared config with per-worker override
console = ult.Console(config, worker_id=4)
```

### Stick & Port Conventions (vs. `libmelee`)

- **Sticks are signed `[-1.0, +1.0]`** with `(0.0, 0.0)` as neutral (unlike `libmelee`'s `[0.0, 1.0]` GameCube range).
- **Ports are 0-indexed**: use `Port.P1` (`0`) and `Port.P2` (`1`) everywhere (`state.players[Port.P1]`, `state.p1`, `console.controller(Port.P1)`, `state.winner_port`).
- **Two-player self-play**: attach both `p1 = console.controller(Port.P1)` and `p2 = console.controller(Port.P2)`. Calling `p1.flush()` stages P1; calling `p2.flush()` transmits one combined 56-byte `ActionPacket` for the frame.

---

## High-Throughput Callback API (RL / Batch Evaluation)

`Console.serve()` and `Console.serve_matches()` remain fully supported for headless multi-match rollouts:

```python
import libultimate as ult

matches = [
    ult.MatchConfig(p1=ult.Fighter.GANONDORF, p2=ult.Fighter.LUCINA, stage=ult.Stage.FINAL_DESTINATION, seed=1001 + i)
    for i in range(5)
]

def policy(state: ult.GameState):
    if not state.in_game:
        return None  # passthrough
    ctrl = ult.Controller()
    dx = 1.0 if state.p2.x > state.p1.x else -1.0
    ctrl.override(ult.Port.P1, stick_x=dx, buttons=ult.Button.ATTACK if state.distance < 20.0 else 0)
    return ctrl

with ult.Console(worker_id=10) as console:
    records = console.serve_matches(policy, matches=matches, launch_kwargs={"headless": True})
    for rec in records:
        print(f"match={rec.match_id} winner={rec.winner_port} frames={rec.packet_count}")
```

---

## Stages, Stage Forms, Fighters & Match Options

You don't need to memorize internal SSBU codenames like `"end"`, `"koopa"`, or `"jack"` — `MatchConfig` accepts friendly English names, common shortcuts, raw internal names, or typed enums:

- **Legal stages (with verified geometry / `player.offstage`)**:
  `"battlefield"` (`battle_field`), `"small_battlefield"` (`battle_field_s`), `"final_destination"` / `"fd"` (`end`), `"pokemon_stadium_2"` / `"ps2"` (`poke_stadium2`), `"smashville"` (`animal_village`). Any other SSBU `ui_stage_<name>` (e.g. `"animal_city"`, `"mario_castle64"`) also works verbatim.
- **Stage forms**: `form="normal"`, `form="battlefield"` (`"bf"`), or `form="omega"` (`StageForm.NORMAL` / `BATTLEFIELD` / `OMEGA`).
- **Costumes & rules**: `p1_costume=0..7`, `p2_costume=0..7`, `items="off"|"low"|"on"|"high"|0..4`, `hazards=True|False`, `p1_tag`/`p2_tag`.
- **Music / BGM**: OpenSmash-Ultimate's `SSBU_DEBUG_MATCH` does not currently expose a track/BGM override; matches use the stage's default / My Music selection.

See **[docs/REFERENCE.md](docs/REFERENCE.md)** for the full table of all 96 fighters, aliases, stage bounds, forms, and `MatchConfig` options.

---

## Examples

See [examples/](file:///C:/Users/aiden/Documents/libultimate/examples/):
- [basic_bot.py](file:///C:/Users/aiden/Documents/libultimate/examples/basic_bot.py) — imperative `step()` + `PortController` bot
- [items_match.py](file:///C:/Users/aiden/Documents/libultimate/examples/items_match.py) — casual match with `items="high"`, stage hazards, and costumes
- [human_vs_bot.py](file:///C:/Users/aiden/Documents/libultimate/examples/human_vs_bot.py) — windowed human (P1) vs. scripted bot (P2)
- [multi_match_callback.py](file:///C:/Users/aiden/Documents/libultimate/examples/multi_match_callback.py) — headless batch run with `serve_matches`
- [record_and_replay.py](file:///C:/Users/aiden/Documents/libultimate/examples/record_and_replay.py) — recording, validating, and replaying `.npz` episodes

## Running Tests

All unit and Windows named-pipe integration tests run offline using an in-process mock engine client on randomized test pipes:

```bash
pytest
```
