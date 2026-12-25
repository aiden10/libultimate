"""CLI entry point for `python -m libultimate` (check, init, stages, fighters)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from .config import ConsoleConfig
from .doctor import check_setup
from .enums import Fighter, Stage


def _cmd_check(args: argparse.Namespace) -> int:
    cfg = ConsoleConfig.discover(
        path=args.config,
        opensmash_path=args.opensmash,
        mods_dir=args.mods,
        exe=args.exe,
        worker_id=args.worker_id,
    )
    report = check_setup(cfg, discover=False)
    print(report.format())
    return 0 if report.ok else 1


def _cmd_init(args: argparse.Namespace) -> int:
    target = (
        ConsoleConfig.default_user_config_path()
        if args.user
        else Path(args.out or "libultimate.toml")
    )
    if target.exists() and not args.force:
        print(f"Config already exists at {target} (pass --force to overwrite)", file=sys.stderr)
        return 1
    cfg = ConsoleConfig(
        opensmash_path=args.opensmash or "",
        mods_dir=args.mods or "",
        worker_id=int(args.worker_id),
        headless=False,
    )
    saved = cfg.save(target)
    print(f"Wrote starter config to {saved}")
    return 0


def _cmd_stages(args: argparse.Namespace) -> int:
    q = (args.search or "").strip().lower()
    count = 0
    for st in Stage:
        sid = f"0x{st.stage_id:03X}" if st.stage_id is not None else "  -  "
        line = f"Stage.{st.name:<28}  ui_stage={st.value:<20}  id={sid}"
        if not q or q in line.lower():
            print(line)
            count += 1
    print(f"\nTotal: {count} stage(s)")
    return 0


def _cmd_fighters(args: argparse.Namespace) -> int:
    q = (args.search or "").strip().lower()
    count = 0
    for f in Fighter:
        line = f"{int(f):>3}  Fighter.{f.name:<22}  ui_chara={f.ui_name:<15}  kind={f.internal_name}"
        if not q or q in line.lower():
            print(line)
            count += 1
    print(f"\nTotal: {count} fighter(s)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="libultimate",
        description="libultimate utilities: validate setup, create config, list stages/fighters.",
    )
    sub = parser.add_subparsers(dest="command")

    p_check = sub.add_parser("check", help="Validate OpenSmash-Ultimate paths and native bridge mods")
    p_check.add_argument("--config", default=None, help="Path to libultimate.toml / .json")
    p_check.add_argument("--opensmash", default=None, help="Override opensmash_path")
    p_check.add_argument("--mods", default=None, help="Override mods_dir")
    p_check.add_argument("--exe", default=None, help="Override executable path")
    p_check.add_argument("--worker-id", type=int, default=None, help="Worker ID")
    p_check.set_defaults(func=_cmd_check)

    p_init = sub.add_parser("init", help="Write a starter libultimate.toml config file")
    p_init.add_argument("--out", default=None, help="Output file path (default: ./libultimate.toml)")
    p_init.add_argument("--user", action="store_true", help="Write to user-wide config directory")
    p_init.add_argument("--opensmash", default=None, help="OpenSmash-Ultimate root path")
    p_init.add_argument("--mods", default=None, help="Native bridge mods directory")
    p_init.add_argument("--worker-id", type=int, default=0)
    p_init.add_argument("--force", action="store_true", help="Overwrite existing file")
    p_init.set_defaults(func=_cmd_init)

    p_stages = sub.add_parser("stages", help="List all 116 SSBU Stage enum members and codenames")
    p_stages.add_argument("--search", "-s", default=None, help="Filter stages by substring")
    p_stages.set_defaults(func=_cmd_stages)

    p_fighters = sub.add_parser("fighters", help="List all 96 SSBU Fighter enum members and codenames")
    p_fighters.add_argument("--search", "-s", default=None, help="Filter fighters by substring")
    p_fighters.set_defaults(func=_cmd_fighters)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not hasattr(args, "func"):
        parser.print_help()
        return 0
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
