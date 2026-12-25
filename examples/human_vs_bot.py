"""Windowed human (P1) vs. scripted bot (P2) example.

Edit CONSOLE_CONFIG / MATCH_CONFIG below and run directly:
    python examples/human_vs_bot.py
"""
from __future__ import annotations

import argparse

import libultimate as ult

CONSOLE_CONFIG = ult.ConsoleConfig(
    opensmash_path=None,   # e.g. r"C:\path\to\OpenSmash-Ultimate"
    mods_dir=None,         # e.g. r"C:\path\to\mods"
    worker_id=81,
    headless=False,
)

MATCH_CONFIG = ult.MatchConfig(
    p1="fox",              # Human-controlled (left in PASSTHROUGH below)
    p2="ganondorf",        # Bot-controlled via IPC override
    p1_type="human",
    p2_type="human",
    stage="final_destination",
    stocks=3,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--opensmash", default=None)
    parser.add_argument("--mods", default=None)
    parser.add_argument("--worker-id", type=int, default=None)
    parser.add_argument("--human-fighter", default=None)
    parser.add_argument("--bot-fighter", default=None)
    parser.add_argument("--stage", default=None)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = CONSOLE_CONFIG.with_overrides(
        opensmash_path=args.opensmash,
        mods_dir=args.mods,
        worker_id=args.worker_id,
    )
    match = MATCH_CONFIG.with_overrides(
        p1=args.human_fighter,
        p2=args.bot_fighter,
        stage=args.stage,
    )

    with ult.Console(config) as console:
        bot = console.controller(ult.Port.P2)
        console.run(match=match)
        console.connect()

        while (state := console.step()) is not None:
            if state.is_results:
                print(f"Winner port: {state.winner_port}")
                break
            if not state.in_game:
                bot.passthrough()
                bot.flush()
                continue

            me = state.p2
            opp = state.p1
            bot.release_all()

            if me.offstage:
                dx = -1.0 if me.x > 0 else 1.0
                bot.tilt_main(dx, 1.0)
                bot.press_button(ult.Button.SPECIAL)
            else:
                dx = 1.0 if opp.x > me.x else -1.0
                bot.tilt_main(dx, 0.0)
                if state.distance < 22.0 and (state.frame % 10 == 0):
                    bot.press_button(ult.Button.ATTACK)

            bot.flush()


if __name__ == "__main__":
    main()
