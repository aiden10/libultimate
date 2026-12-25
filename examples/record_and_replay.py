"""Record a CPU-vs-CPU match to .npz, validate it, and replay it deterministically."""
from __future__ import annotations

import argparse
from pathlib import Path

import libultimate as ult


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--opensmash", default=None)
    parser.add_argument("--mods", default=None)
    parser.add_argument("--worker-id", type=int, default=83)
    parser.add_argument("--out", default="match_replay.npz")
    parser.add_argument("--seed", type=int, default=12345)
    args = parser.parse_args()

    match = ult.MatchConfig(
        p1=ult.Fighter.FOX,
        p2=ult.Fighter.MARIO,
        p1_type="cpu",
        p2_type="cpu",
        cpu_level=9,
        stage=ult.Stage.BATTLEFIELD,
        seed=args.seed,
    )

    with ult.Console(
        worker_id=args.worker_id,
        opensmash_path=args.opensmash,
        mods_dir=args.mods,
    ) as console:
        console.serve_matches(
            None,
            matches=[match],
            record_states=True,
            launch_kwargs={"headless": True, "deterministic": True, "fixed_seed": args.seed},
        )
        out_path = ult.save_raw_episode(Path(args.out), console.states, seed=args.seed, deterministic=True)
        ult.validate_raw_episode(out_path)
        print("Saved & validated:", out_path, ult.summarize_episode(out_path))


if __name__ == "__main__":
    main()
