"""High-throughput headless multi-match batch run using Console.serve_matches()."""
from __future__ import annotations

import argparse

import libultimate as ult


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--opensmash", default=None)
    parser.add_argument("--mods", default=None)
    parser.add_argument("--worker-id", type=int, default=82)
    parser.add_argument("--matches", type=int, default=3)
    args = parser.parse_args()

    match_configs = [
        ult.MatchConfig(
            p1=ult.Fighter.GANONDORF,
            p2=ult.Fighter.LUCINA,
            p1_type="human",
            p2_type="cpu",
            cpu_level=5,
            stage=ult.Stage.FINAL_DESTINATION,
            seed=1001 + i,
        )
        for i in range(args.matches)
    ]

    def simple_policy(state: ult.GameState):
        if not state.in_game:
            return None
        ctrl = ult.Controller()
        dx = 1.0 if state.p2.x > state.p1.x else -1.0
        buttons = int(ult.Button.ATTACK) if state.distance < 20.0 and state.frame % 8 == 0 else 0
        ctrl.override(ult.Port.P1, stick_x=dx, buttons=buttons)
        return ctrl

    with ult.Console(
        worker_id=args.worker_id,
        opensmash_path=args.opensmash,
        mods_dir=args.mods,
    ) as console:
        records = console.serve_matches(
            simple_policy,
            matches=match_configs,
            launch_kwargs={"headless": True},
        )
        for rec in records:
            print(
                f"match_id={rec.match_id} packets={rec.packet_count} "
                f"winner_port={rec.winner_port} contiguous={rec.frame_contiguous}"
            )


if __name__ == "__main__":
    main()
