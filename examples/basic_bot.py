"""Basic libmelee-style bot using ConsoleConfig, MatchConfig, combat helpers, and macros.

Configure paths once via `python -m libultimate init --user` (or edit CONSOLE_CONFIG below),
then run directly:
    python examples/basic_bot.py

Any setting can also be overridden on the command line:
    python examples/basic_bot.py --p1 ganondorf --p2 lucina --stage fd --headless
"""
from __future__ import annotations

import argparse

import libultimate as ult

# ---------------------------------------------------------------------------
# Define your configuration directly in code (auto-discovers libultimate.toml / env vars)
# ---------------------------------------------------------------------------
CONSOLE_CONFIG = ult.ConsoleConfig.discover(
    worker_id=80,
    headless=False,
)

MATCH_CONFIG = ult.MatchConfig(
    p1=ult.Fighter.FOX,              # Accepts Fighter enums or strings ("fox", "ganondorf")
    p2=ult.Fighter.MARIO,
    p1_type="human",                 # Use "human" for any port driven by IPC override
    p2_type="cpu",
    cpu_level=7,
    stage=ult.Stage.BATTLEFIELD,     # Accepts any of the 116 Stage enums or string aliases
    form=ult.StageForm.NORMAL,       # NORMAL, BATTLEFIELD ("bf"), or OMEGA
    stocks=3,
    time_minutes=7,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--opensmash", default=None, help="Override opensmash_path")
    parser.add_argument("--mods", default=None, help="Override mods_dir")
    parser.add_argument("--worker-id", type=int, default=None, help="Override worker_id")
    parser.add_argument("--headless", action="store_true", default=None, help="Run headless")
    parser.add_argument("--p1", default=None, help="Override P1 fighter")
    parser.add_argument("--p2", default=None, help="Override P2 fighter")
    parser.add_argument("--stage", default=None, help="Override stage")
    parser.add_argument("--form", default=None, help="Override stage form (normal/bf/omega)")
    parser.add_argument("--cpu-level", type=int, default=None, help="Override CPU level")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = CONSOLE_CONFIG.with_overrides(
        opensmash_path=args.opensmash,
        mods_dir=args.mods,
        worker_id=args.worker_id,
        headless=args.headless,
    )
    match = MATCH_CONFIG.with_overrides(
        p1=args.p1,
        p2=args.p2,
        stage=args.stage,
        form=args.form,
        cpu_level=args.cpu_level,
    )

    with ult.Console(config) as console:
        p1 = console.controller(ult.Port.P1)
        console.run(match=match)
        console.connect()

        while (state := console.step()) is not None:
            if state.is_results:
                print(f"Match complete! Winner port: {state.winner_port} ({state.frame} frames)")
                break
            if not state.in_game:
                p1.cancel_macro().passthrough().flush()
                continue

            # Continue any active multi-frame macro (short hop, up-B recovery, etc.)
            if p1.step_macro():
                p1.flush()
                continue

            me = state.p1
            p1.release_all()

            if me.offstage:
                dx = -1.0 if me.x > 0 else 1.0
                if me.jumps_left > 0 and me.vy < 0.0:
                    p1.tilt_main(dx, 0.5).press_button(ult.Button.JUMP)
                else:
                    p1.queue_macro(ult.up_b_recovery(dx)).step_macro()
            elif me.is_on_ledge:
                # Get up onto stage
                p1.tilt_main(-1.0 if me.x > 0 else 1.0, 0.0)
            elif state.distance < 18.0 and me.grounded and not state.p2.invincible:
                toward = 1.0 if state.dx() > 0 else -1.0
                p1.queue_macro(ult.short_hop_aerial(attack_x=toward, drift_x=toward)).step_macro()
            else:
                p1.tilt_main(1.0 if state.dx() > 0 else -1.0, 0.0)

            p1.flush()


if __name__ == "__main__":
    main()
