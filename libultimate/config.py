"""Typed configuration classes for launching and connecting to OpenSmash-Ultimate."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, fields, replace as _dc_replace
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Union

try:
    import tomllib  # Python 3.11+
except ImportError:  # pragma: no cover
    tomllib = None  # type: ignore[assignment]


@dataclass
class ConsoleConfig:
    """Configuration for :class:`~libultimate.Console` paths, IPC, and launch defaults.

    Define once in code (similar to ``libmelee``), load from a ``.toml``/``.json`` file,
    or combine with keyword arguments on ``Console(...)``, ``console.run(...)``, or
    ``console.launch(...)``. Any explicit keyword argument overrides the corresponding
    field on ``ConsoleConfig``.

    Example::

        config = ConsoleConfig(
            opensmash_path=r"C:\\path\\to\\OpenSmash-Ultimate",
            mods_dir=r"C:\\path\\to\\mods",
            worker_id=0,
            headless=False,
        )
        with Console(config) as console:
            console.run(match=MatchConfig(p1="fox", p2="mario", stage="battlefield"))
    """

    # Paths (strings or Path objects; None falls back to environment variables / defaults)
    opensmash_path: Optional[Union[str, Path]] = None
    mods_dir: Optional[Union[str, Path]] = None
    exe: Optional[Union[str, Path]] = None
    worker_root: Optional[Union[str, Path]] = None
    save_template: Optional[Union[str, Path]] = None
    shader_cache_template: Optional[Union[str, Path]] = None
    ssbu_ai_root: Optional[Union[str, Path]] = None

    # Worker / IPC settings
    worker_id: int = 0
    pipe_name: Optional[str] = None
    copy_shader_cache: bool = True
    read_timeout: float = 30.0
    connect_timeout: float = 300.0

    # Launch / runtime defaults (None lets run()/launch() choose its standard default)
    headless: Optional[bool] = None
    fast_forward: Optional[bool] = None
    mute: Optional[bool] = None
    renderer: Optional[str] = None
    deterministic: bool = False
    fixed_seed: Optional[int] = None
    normalize_amiibo: bool = False
    skip_movies: Union[int, str] = 120
    extra_env: Dict[str, Any] = field(default_factory=dict)
    extra_args: List[str] = field(default_factory=list)

    def replace(self, **overrides: Any) -> "ConsoleConfig":
        """Return a copy of this config with selected fields updated."""
        # Ignore None overrides only if explicitly desired? No — dataclasses.replace
        # allows setting Optional fields back to None explicitly.
        if "extra_env" in overrides and overrides["extra_env"] is not None:
            overrides["extra_env"] = dict(overrides["extra_env"])
        if "extra_args" in overrides and overrides["extra_args"] is not None:
            overrides["extra_args"] = list(overrides["extra_args"])
        return _dc_replace(self, **overrides)

    def with_overrides(self, **overrides: Any) -> "ConsoleConfig":
        """Return a copy applying only non-``None`` overrides (handy for CLI flag overlays)."""
        filtered = {k: v for k, v in overrides.items() if v is not None}
        if not filtered:
            return self.replace()
        return self.replace(**filtered)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "ConsoleConfig":
        """Construct a ``ConsoleConfig`` from a mapping (accepts ``ssbu_root`` alias)."""
        valid = {f.name for f in fields(cls)}
        kwargs: Dict[str, Any] = {}
        for k, v in data.items():
            key = "opensmash_path" if k == "ssbu_root" else k
            if key not in valid:
                raise TypeError(f"unknown ConsoleConfig field: {k!r}")
            kwargs[key] = v
        if "extra_env" in kwargs and kwargs["extra_env"] is not None:
            kwargs["extra_env"] = dict(kwargs["extra_env"])
        if "extra_args" in kwargs and kwargs["extra_args"] is not None:
            kwargs["extra_args"] = list(kwargs["extra_args"])
        return cls(**kwargs)

    @classmethod
    def from_env(cls, **overrides: Any) -> "ConsoleConfig":
        """Build a ``ConsoleConfig`` populated from ``OPENSMASH_PATH`` / ``LIBULTIMATE_*`` env vars."""
        data: Dict[str, Any] = {}
        opensmash = os.environ.get("OPENSMASH_PATH") or os.environ.get("LIBULTIMATE_OPENSMASH_PATH")
        if opensmash:
            data["opensmash_path"] = opensmash
        if os.environ.get("LIBULTIMATE_MODS_DIR"):
            data["mods_dir"] = os.environ["LIBULTIMATE_MODS_DIR"]
        if os.environ.get("LIBULTIMATE_EXE"):
            data["exe"] = os.environ["LIBULTIMATE_EXE"]
        if os.environ.get("LIBULTIMATE_WORKERS_DIR"):
            wid = int(overrides.get("worker_id", 0))
            data["worker_root"] = str(Path(os.environ["LIBULTIMATE_WORKERS_DIR"]) / f"w{wid}")
        data.update({k: v for k, v in overrides.items() if v is not None})
        return cls.from_dict(data)

    @classmethod
    def from_file(cls, path: Union[str, Path], **overrides: Any) -> "ConsoleConfig":
        """Load a ``ConsoleConfig`` from a ``.toml`` or ``.json`` file.

        In TOML files, settings may live at the top level or under a ``[console]`` or
        ``[libultimate]`` table.
        """
        p = Path(path)
        suffix = p.suffix.lower()
        if suffix == ".json":
            raw = json.loads(p.read_text(encoding="utf-8"))
        elif suffix == ".toml":
            if tomllib is None:  # pragma: no cover
                raise RuntimeError("TOML loading requires Python 3.11+ (stdlib tomllib)")
            raw = tomllib.loads(p.read_text(encoding="utf-8"))
        else:
            raise ValueError(f"unsupported config file extension: {p.suffix!r} (expected .toml or .json)")

        if not isinstance(raw, Mapping):
            raise ValueError(f"config file {p} must decode to a table/object")
        if "console" in raw and isinstance(raw["console"], Mapping):
            section = dict(raw["console"])
        elif "libultimate" in raw and isinstance(raw["libultimate"], Mapping):
            section = dict(raw["libultimate"])
        else:
            section = dict(raw)

        cfg = cls.from_dict(section)
        return cfg.with_overrides(**overrides) if overrides else cfg


__all__ = ["ConsoleConfig"]
