"""High-throughput headless multi-match batch run using ConsoleConfig + MatchConfig.

Edit CONSOLE_CONFIG / BASE_MATCH below and run directly:
    python examples/multi_match_callback.py
"""
from __future__ import annotations

import argparse

import libultimate as ult

CONSOLE_CONFIG = ult.ConsoleConfig(
    opensmash_path=None,   # e.g. r"C:\path\to\OpenSmash-Ultimate"
    mods_dir=None,         # e.g. r"C:\path\to\mods"
    worker_id=82,
    headless=True,
    fast_forward=True,
    mute=True,
)

BASE_MATCH = ult.MatchConfig(
    p1="ganondorf",
    p2="lucina",
    p1_type="human",
    p2_type="cpu",
    cpu_level=5,
    stage="final_destination",
)

NUM_MATCHES = 3


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--opensmash", default=None)
    parser.add_argument("--mods", default=None)
    parser.add_argument("--worker-id", type=int, default=None)
    parser.add_argument("--matches", type=int, default=None)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = CONSOLE_CONFIG.with_overrides(
        opensmash_path=args.opensmash,
        mods_dir=args.mods,
        worker_id=args.worker_id,
    )
    n_matches = NUM_MATCHES if args.matches is None else args.matches
    match_configs = [BASE_MATCH.replace(seed=1001 + i) for i in range(n_matches)]

    def simple_policy(state: ult.GameState):
        if not state.in_game:
            return None
        ctrl = ult.Controller()
        dx = 1.0 if state.p2.x > state.p1.x else -1.0
        buttons = int(ult.Button.ATTACK) if state.distance < 20.0 and state.frame % 8 == 0 else 0
        ctrl.override(ult.Port.P1, stick_x=dx, buttons=buttons)
        return ctrl

    with ult.Console(config) as console:
        records = console.serve_matches(simple_policy, matches=match_configs)
        for rec in records:
            print(
                f"match_id={rec.match_id} packets={rec.packet_count} "
                f"winner_port={rec.winner_port} contiguous={rec.frame_contiguous}"
            )


if __name__ == "__main__":
    main()
