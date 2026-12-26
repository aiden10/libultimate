"""Setup diagnostics for verifying OpenSmash-Ultimate, native bridge mods, and optional extras."""
from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from .config import ConsoleConfig
from .console import Console


@dataclass(frozen=True, slots=True)
class CheckItem:
    """Single diagnostic check result."""

    name: str
    status: str  # "ok" | "warn" | "fail" | "info"
    detail: str
    hint: str = ""


@dataclass
class SetupReport:
    """Aggregated result of :func:`check_setup`."""

    items: List[CheckItem] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return all(item.status != "fail" for item in self.items)

    @property
    def warnings(self) -> List[CheckItem]:
        return [item for item in self.items if item.status == "warn"]

    @property
    def failures(self) -> List[CheckItem]:
        return [item for item in self.items if item.status == "fail"]

    def format(self) -> str:
        tags = {"ok": "[OK]  ", "warn": "[WARN]", "fail": "[FAIL]", "info": "[INFO]"}
        lines = []
        for item in self.items:
            lines.append(f"{tags.get(item.status, '[????]')} {item.name}: {item.detail}")
            if item.hint:
                lines.append(f"       -> {item.hint}")
        summary = "READY" if self.ok else f"NOT READY ({len(self.failures)} issue(s))"
        lines.append(f"\nSetup status: {summary}")
        return "\n".join(lines)


def _native_mod_extensions() -> tuple[str, ...]:
    if sys.platform == "win32":
        return (".dll",)
    if sys.platform == "darwin":
        return (".dylib", ".so")
    return (".so",)


def _find_native_mods(mods_dir: Path) -> List[Path]:
    exts = _native_mod_extensions()
    found: List[Path] = []
    if not mods_dir.is_dir():
        return found
    for p in mods_dir.rglob("*"):
        if p.is_file() and p.suffix.lower() in exts:
            found.append(p)
    return sorted(found)


def check_setup(
    config: Optional[ConsoleConfig] = None,
    *,
    discover: bool = True,
) -> SetupReport:
    """Validate OpenSmash-Ultimate paths, native bridge mod files, and optional dependencies."""
    cfg = config if config is not None else (ConsoleConfig.discover() if discover else ConsoleConfig())
    console = Console(cfg)
    items: List[CheckItem] = []

    # 1. OpenSmash root
    if console.opensmash_path.is_dir():
        items.append(CheckItem("opensmash_path", "ok", str(console.opensmash_path)))
    else:
        items.append(
            CheckItem(
                "opensmash_path",
                "fail",
                f"directory not found: {console.opensmash_path}",
                hint="Set OPENSMASH_PATH, pass opensmash_path=..., or run `python -m libultimate init`.",
            )
        )

    # 2. OpenSmash executable
    if console.exe.is_file():
        items.append(CheckItem("executable", "ok", str(console.exe)))
    else:
        items.append(
            CheckItem(
                "executable",
                "fail",
                f"OpenSmash binary not found: {console.exe}",
                hint="Build OpenSmash-Ultimate or set LIBULTIMATE_EXE / ConsoleConfig(exe=...).",
            )
        )

    # 3. Game dump modules
    modules_dir = console.opensmash_path / "dump" / "modules"
    if modules_dir.is_dir():
        items.append(CheckItem("dump/modules", "ok", str(modules_dir)))
    else:
        items.append(
            CheckItem(
                "dump/modules",
                "warn",
                f"not found at {modules_dir}",
                hint="OpenSmash expects your dumped modules under <opensmash_path>/dump/modules.",
            )
        )

    # 4. Native bridge mods directory + compiled bridge_mod library
    if not console.mods_dir.is_dir():
        items.append(
            CheckItem(
                "mods_dir",
                "fail",
                f"directory not found: {console.mods_dir}",
                hint=(
                    "Set LIBULTIMATE_MODS_DIR or pass mods_dir=... pointing to your built bridge_mod.dll "
                    "(build with OpenSmash's ssbu-recomp/fighter_sdk/tools/build_mod.py)."
                ),
            )
        )
    else:
        libs = _find_native_mods(console.mods_dir)
        has_bridge_mod = any(p.stem.lower() == "bridge_mod" for p in libs)
        if libs and has_bridge_mod:
            names = ", ".join(p.name for p in libs[:4])
            extra = f" (+{len(libs) - 4} more)" if len(libs) > 4 else ""
            items.append(CheckItem("mods_dir", "ok", f"{console.mods_dir} ({names}{extra})"))
        elif libs:
            names = ", ".join(p.name for p in libs[:4])
            extra = f" (+{len(libs) - 4} more)" if len(libs) > 4 else ""
            items.append(
                CheckItem(
                    "mods_dir",
                    "warn",
                    f"{console.mods_dir} has {names}{extra}, but no bridge_mod library was found",
                    hint=(
                        "Build native_bridge/bridge_mod.cpp with OpenSmash's "
                        "ssbu-recomp/fighter_sdk/tools/build_mod.py (headless_patch.dll is optional)."
                    ),
                )
            )
        else:
            exts = "/".join(_native_mod_extensions())
            items.append(
                CheckItem(
                    "mods_dir",
                    "warn",
                    f"{console.mods_dir} exists, but contains no {exts} native bridge library",
                    hint=(
                        "Build native_bridge/bridge_mod.cpp into this folder using OpenSmash's "
                        "ssbu-recomp/fighter_sdk/tools/build_mod.py (headless_patch.dll is optional)."
                    ),
                )
            )

    # 5. Save template
    if console.save_template.is_dir():
        items.append(CheckItem("save_template", "ok", str(console.save_template)))
    else:
        items.append(
            CheckItem(
                "save_template",
                "warn",
                f"not found at {console.save_template} (workers will start with empty save dir)",
            )
        )

    # 6. Endpoint / transport & optional extras
    items.append(CheckItem("ipc_endpoint", "info", f"{console.endpoint} ({type(console._transport).__name__})"))
    has_np = importlib.util.find_spec("numpy") is not None
    has_gym = importlib.util.find_spec("gymnasium") is not None
    items.append(
        CheckItem(
            "optional_extras",
            "info",
            f"replay(numpy)={'available' if has_np else 'not installed'}, "
            f"gym(gymnasium)={'available' if has_gym else 'not installed'}",
        )
    )

    return SetupReport(items=items)


__all__ = ["CheckItem", "SetupReport", "check_setup"]
