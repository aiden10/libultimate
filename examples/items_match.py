"""Casual match with items and stage hazards enabled using MatchConfig + PortController.

Edit CONSOLE_CONFIG / MATCH_CONFIG below and run directly:
    python examples/items_match.py

Override any setting from the CLI if desired:
    python examples/items_match.py --items low --stage mario_castle64 --form normal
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
    worker_id=84,
    headless=False,
)

MATCH_CONFIG = ult.MatchConfig(
    p1="kirby",
    p2="pikachu",
    p1_type="human",       # IPC-controlled bot on P1
    p2_type="cpu",
    cpu_level=6,
    p1_costume=1,          # Costume slot 0..7
    p2_costume=3,
    stage="battlefield",   # Any legal stage alias or raw ui_stage_* name
    form="normal",         # "normal", "battlefield" ("bf"), or "omega"
    stocks=3,
    time_minutes=5,
    items="high",          # "off" (0), "low" (1), "on" (2), "high" (3), or 0..4
    hazards=True,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--opensmash", default=None)
    parser.add_argument("--mods", default=None)
    parser.add_argument("--worker-id", type=int, default=None)
    parser.add_argument("--headless", action="store_true", default=None)
    parser.add_argument("--p1", default=None)
    parser.add_argument("--p2", default=None)
    parser.add_argument("--stage", default=None)
    parser.add_argument("--form", default=None)
    parser.add_argument("--items", default=None, help="off, low, on, high, or 0..4")
    parser.add_argument("--no-hazards", dest="hazards", action="store_false", default=None)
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
        items=args.items,
        hazards=args.hazards,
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
                # Periodic ATTACK presses also pick up / use nearby items in SSBU
                if state.frame % 12 == 0:
                    p1.press_button(ult.Button.ATTACK)
                elif state.distance < 25.0 and state.frame % 18 == 6:
                    p1.press_button(ult.Button.GRAB)

            p1.flush()


if __name__ == "__main__":
    main()
