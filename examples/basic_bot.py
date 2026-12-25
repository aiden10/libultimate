"""Basic libmelee-style bot using ConsoleConfig, MatchConfig, Console.step(), and PortController.

Edit CONSOLE_CONFIG / MATCH_CONFIG below and run directly:
    python examples/basic_bot.py

Any setting can also be overridden on the command line (or via OPENSMASH_PATH / LIBULTIMATE_MODS_DIR):
    python examples/basic_bot.py --p1 ganondorf --p2 lucina --stage fd --headless
"""
from __future__ import annotations

import argparse

import libultimate as ult

# ---------------------------------------------------------------------------
# Define your configuration directly in code (None falls back to env vars)
# ---------------------------------------------------------------------------
CONSOLE_CONFIG = ult.ConsoleConfig(
    opensmash_path=None,   # e.g. r"C:\path\to\OpenSmash-Ultimate"
    mods_dir=None,         # e.g. r"C:\path\to\mods"
    worker_id=80,
    headless=False,
)

MATCH_CONFIG = ult.MatchConfig(
    p1="fox",              # Accepts strings ("fox", "ganondorf") or Fighter enums
    p2="mario",
    p1_type="human",       # Use "human" for any port driven by IPC override
    p2_type="cpu",
    cpu_level=7,
    stage="battlefield",   # Accepts strings ("battlefield", "fd", "ps2") or Stage enums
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
                p1.passthrough()
                p1.flush()
                continue

            me = state.p1
            opp = state.p2
            p1.release_all()

            if me.offstage:
                # Recover back toward stage center
                dx = -1.0 if me.x > 0 else 1.0
                if me.jumps_left > 0 and me.vy < 0.0:
                    p1.tilt_main(dx, 0.5)
                    p1.press_button(ult.Button.JUMP)
                else:
                    p1.tilt_main(dx, 1.0)
                    p1.press_button(ult.Button.SPECIAL)
            else:
                dx = 1.0 if opp.x > me.x else -1.0
                p1.tilt_main(dx, 0.0)
                if state.distance < 18.0 and (state.frame % 6 == 0):
                    p1.press_button(ult.Button.ATTACK)

            p1.flush()


if __name__ == "__main__":
    main()
