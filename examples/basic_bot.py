"""Basic libmelee-style bot using Console.step() and PortController.

Set OPENSMASH_PATH and LIBULTIMATE_MODS_DIR before running, or pass them via CLI flags:
    python examples/basic_bot.py --opensmash "C:/path/to/OpenSmash-Ultimate" --mods "C:/path/to/mods"
"""
from __future__ import annotations

import argparse

import libultimate as ult


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--opensmash", default=None, help="Path to OpenSmash-Ultimate root")
    parser.add_argument("--mods", default=None, help="Path to native bridge mods directory")
    parser.add_argument("--worker-id", type=int, default=80)
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--p1", default="fox")
    parser.add_argument("--p2", default="mario")
    parser.add_argument("--stage", default="battlefield")
    parser.add_argument("--cpu-level", type=int, default=7)
    args = parser.parse_args()

    match = ult.MatchConfig(
        p1=args.p1,
        p2=args.p2,
        p1_type="human",
        p2_type="cpu",
        cpu_level=args.cpu_level,
        stage=args.stage,
        stocks=3,
        time_minutes=7,
    )

    with ult.Console(
        worker_id=args.worker_id,
        opensmash_path=args.opensmash,
        mods_dir=args.mods,
    ) as console:
        p1 = console.controller(ult.Port.P1)
        console.run(match=match, headless=args.headless)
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
