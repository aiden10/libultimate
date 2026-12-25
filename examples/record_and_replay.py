"""Record a CPU-vs-CPU match to .npz and validate it using ConsoleConfig + MatchConfig.

Edit CONSOLE_CONFIG / MATCH_CONFIG below and run directly:
    python examples/record_and_replay.py
"""
from __future__ import annotations

import argparse
from pathlib import Path

import libultimate as ult

CONSOLE_CONFIG = ult.ConsoleConfig(
    opensmash_path=None,   # e.g. r"C:\path\to\OpenSmash-Ultimate"
    mods_dir=None,         # e.g. r"C:\path\to\mods"
    worker_id=83,
    headless=True,
    deterministic=True,
    fixed_seed=12345,
)

MATCH_CONFIG = ult.MatchConfig(
    p1="fox",
    p2="mario",
    p1_type="cpu",
    p2_type="cpu",
    cpu_level=9,
    stage="battlefield",
    seed=12345,
)

OUTPUT_PATH = "match_replay.npz"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--opensmash", default=None)
    parser.add_argument("--mods", default=None)
    parser.add_argument("--worker-id", type=int, default=None)
    parser.add_argument("--out", default=None)
    parser.add_argument("--seed", type=int, default=None)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = CONSOLE_CONFIG.with_overrides(
        opensmash_path=args.opensmash,
        mods_dir=args.mods,
        worker_id=args.worker_id,
        fixed_seed=args.seed,
    )
    match = MATCH_CONFIG.with_overrides(seed=args.seed)
    out_file = Path(OUTPUT_PATH if args.out is None else args.out)

    with ult.Console(config) as console:
        console.serve_matches(None, matches=[match], record_states=True)
        out_path = ult.save_raw_episode(
            out_file,
            console.states,
            seed=match.seed,
            deterministic=config.deterministic,
        )
        ult.validate_raw_episode(out_path)
        print("Saved & validated:", out_path, ult.summarize_episode(out_path))


if __name__ == "__main__":
    main()
