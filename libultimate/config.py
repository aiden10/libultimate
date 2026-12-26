"""Typed configuration classes for launching and connecting to OpenSmash-Ultimate."""
from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field, fields, replace as _dc_replace
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Union

try:
    import tomllib  # Python 3.11+
except ImportError:  # pragma: no cover
    tomllib = None  # type: ignore[assignment]


def _toml_value(val: Any) -> str:
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, int):
        return str(val)
    if isinstance(val, float):
        return repr(val)
    if isinstance(val, Path):
        return json.dumps(str(val))
    if isinstance(val, str):
        return json.dumps(val)
    if isinstance(val, (list, tuple)):
        return "[" + ", ".join(_toml_value(x) for x in val) + "]"
    if isinstance(val, dict):
        items = ", ".join(f"{json.dumps(str(k))} = {_toml_value(v)}" for k, v in val.items())
        return "{ " + items + " }"
    return json.dumps(str(val))


@dataclass
class ConsoleConfig:
    """Configuration for :class:`~libultimate.Console` paths, IPC, and launch defaults.

    Define once in code (similar to ``libmelee``), discover automatically from
    ``./libultimate.toml`` / user config / environment variables via :meth:`discover`,
    load from a ``.toml``/``.json`` file via :meth:`from_file`, or combine with keyword
    arguments on ``Console(...)``, ``console.run(...)``, or ``console.launch(...)``.
    Explicit keyword arguments always override ``ConsoleConfig`` fields.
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
    endpoint: Optional[str] = None
    copy_shader_cache: bool = True
    read_timeout: Optional[float] = None       # None = never time out while game is alive (safe to pause)
    connect_timeout: Optional[float] = 300.0   # None = wait indefinitely until connected or process exits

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

    def to_dict(self, *, omit_none: bool = True) -> Dict[str, Any]:
        """Serialize config fields to a JSON/TOML-friendly dict."""
        out: Dict[str, Any] = {}
        for f in fields(self):
            val = getattr(self, f.name)
            if omit_none and val is None:
                continue
            if isinstance(val, Path):
                val = str(val)
            elif isinstance(val, dict):
                if omit_none and not val:
                    continue
                val = dict(val)
            elif isinstance(val, list):
                if omit_none and not val:
                    continue
                val = list(val)
            out[f.name] = val
        return out

    def save(self, path: Union[str, Path]) -> Path:
        """Save this config to a ``.toml`` or ``.json`` file."""
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        data = self.to_dict(omit_none=True)
        suffix = p.suffix.lower()
        if suffix == ".json":
            p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        elif suffix == ".toml":
            lines = ["[console]"]
            for k, v in data.items():
                lines.append(f"{k} = {_toml_value(v)}")
            p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        else:
            raise ValueError(f"unsupported config file extension: {p.suffix!r} (expected .toml or .json)")
        return p

    @classmethod
    def default_user_config_path(cls) -> Path:
        """Return the machine-wide user config path for the current OS."""
        if sys.platform == "win32":
            appdata = os.environ.get("APPDATA")
            if appdata:
                return Path(appdata) / "libultimate" / "config.toml"
        xdg = os.environ.get("XDG_CONFIG_HOME")
        if xdg:
            return Path(xdg) / "libultimate" / "config.toml"
        return Path.home() / ".config" / "libultimate" / "config.toml"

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
        if os.environ.get("LIBULTIMATE_IPC_ENDPOINT"):
            data["endpoint"] = os.environ["LIBULTIMATE_IPC_ENDPOINT"]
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

    @classmethod
    def discover(
        cls,
        *,
        path: Optional[Union[str, Path]] = None,
        cwd: Optional[Union[str, Path]] = None,
        include_user_config: bool = True,
        include_env: bool = True,
        **overrides: Any,
    ) -> "ConsoleConfig":
        """Discover configuration automatically from machine/project files and environment.

        Precedence (lowest to highest):
          1. User config (``%APPDATA%/libultimate/config.toml`` or ``~/.config/libultimate/config.toml``)
          2. Project config (``./libultimate.toml`` or ``./libultimate.json``) or explicit ``path``
          3. Environment variables (``OPENSMASH_PATH``, ``LIBULTIMATE_MODS_DIR``, etc.)
          4. Explicit ``**overrides`` (non-``None`` values)
        """
        merged: Dict[str, Any] = {}

        def _merge_file(candidate: Path) -> None:
            if candidate.is_file():
                loaded = cls.from_file(candidate)
                merged.update(loaded.to_dict(omit_none=True))

        if include_user_config:
            user_toml = cls.default_user_config_path()
            if user_toml.is_file():
                _merge_file(user_toml)
            elif user_toml.with_suffix(".json").is_file():
                _merge_file(user_toml.with_suffix(".json"))

        if path is not None:
            _merge_file(Path(path))
        else:
            base = Path(cwd) if cwd is not None else Path.cwd()
            for name in ("libultimate.toml", "libultimate.json"):
                cand = base / name
                if cand.is_file():
                    _merge_file(cand)
                    break

        if include_env:
            env_opensmash = os.environ.get("OPENSMASH_PATH") or os.environ.get("LIBULTIMATE_OPENSMASH_PATH")
            if env_opensmash:
                merged["opensmash_path"] = env_opensmash
            if os.environ.get("LIBULTIMATE_MODS_DIR"):
                merged["mods_dir"] = os.environ["LIBULTIMATE_MODS_DIR"]
            if os.environ.get("LIBULTIMATE_EXE"):
                merged["exe"] = os.environ["LIBULTIMATE_EXE"]
            if os.environ.get("LIBULTIMATE_IPC_ENDPOINT"):
                merged["endpoint"] = os.environ["LIBULTIMATE_IPC_ENDPOINT"]
            if os.environ.get("LIBULTIMATE_WORKERS_DIR"):
                wid = int(overrides.get("worker_id", merged.get("worker_id", 0)))
                merged["worker_root"] = str(Path(os.environ["LIBULTIMATE_WORKERS_DIR"]) / f"w{wid}")

        for k, v in overrides.items():
            if v is not None:
                merged[k] = v

        return cls.from_dict(merged)


__all__ = ["ConsoleConfig"]
