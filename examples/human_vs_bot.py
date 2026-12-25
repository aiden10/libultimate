"""Windowed human (P1) vs. scripted bot (P2) example."""
from __future__ import annotations

import argparse

import libultimate as ult


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--opensmash", default=None)
    parser.add_argument("--mods", default=None)
    parser.add_argument("--worker-id", type=int, default=81)
    parser.add_argument("--human-fighter", default="fox")
    parser.add_argument("--bot-fighter", default="ganondorf")
    parser.add_argument("--stage", default="final_destination")
    args = parser.parse_args()

    match = ult.MatchConfig(
        p1=args.human_fighter,
        p2=args.bot_fighter,
        p1_type="human",  # P1 is left in PASSTHROUGH so your physical controller works
        p2_type="human",  # P2 is overridden by our bot below
        stage=args.stage,
        stocks=3,
    )

    with ult.Console(
        worker_id=args.worker_id,
        opensmash_path=args.opensmash,
        mods_dir=args.mods,
    ) as console:
        bot = console.controller(ult.Port.P2)
        console.run(match=match, headless=False)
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
