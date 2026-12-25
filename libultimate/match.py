"""Match configuration, debug-match serialization, and OpenSmash menu macro sequences."""
from __future__ import annotations

from dataclasses import dataclass, field, fields, replace as _dc_replace
from typing import Any, Dict, Mapping, Optional, Union

from .enums import Fighter, Stage, StageForm, resolve_fighter, resolve_stage_form
from .stages import resolve_stage


DEFAULT_MENU_SEQUENCE = """@movie
@draws:430-520/30
30:A
@until:400-3000/40:A/60
@until:2500-9000/30:A/60
30:SUP/30 15:SLEFT/18 20:A
45:PLUS
45:A
@fight
"""

_FIRST_MENU_SEQUENCE = DEFAULT_MENU_SEQUENCE

_NEXT_MATCH_BLOCK = """@results:{prev}
@until:2500-9000/30:A/45
30:SUP/30 15:SLEFT/18 20:A
45:PLUS
45:A
@fight:{n}
"""


def default_menu_sequence() -> str:
    """Return the verified boot-to-first-match OpenSmash menu sequence."""
    return DEFAULT_MENU_SEQUENCE


def default_multi_menu_sequence(n_matches: int) -> str:
    """Menu sequence that plays ``n_matches`` debug-match-list matches in one process.

    The first fight uses the verified boot path; every later fight closes the results screen,
    waits for the loading screen, waits for character select, repeats the token/ready presses,
    and waits for the next ``fight:<n>`` mark.
    """
    n = int(n_matches)
    if n < 1:
        raise ValueError("n_matches must be >= 1")
    if n == 1:
        return DEFAULT_MENU_SEQUENCE
    parts = [_FIRST_MENU_SEQUENCE.rstrip()]
    for k in range(2, n + 1):
        parts.append(_NEXT_MATCH_BLOCK.format(prev=k - 1, n=k).rstrip())
    return "\n".join(parts) + "\n"


def _resolve_stage_debug_name(stage: Union[Stage, int, str]) -> str:
    resolved = resolve_stage(stage)
    if resolved is not None:
        return resolved
    if isinstance(stage, str) and stage.strip():
        return stage.strip()
    raise ValueError(f"unsupported stage specification: {stage!r}")


def _on_off(value: Union[bool, str]) -> str:
    if isinstance(value, bool):
        return "on" if value else "off"
    s = str(value).strip().lower()
    if s in ("on", "off"):
        return s
    raise ValueError(f"expected bool or 'on'/'off', got {value!r}")


def _items_setting(value: Union[bool, int, str]) -> str:
    if isinstance(value, bool):
        return "on" if value else "off"
    if isinstance(value, int) and 0 <= value <= 4:
        return str(value)
    s = str(value).strip().lower()
    if s in ("off", "low", "on", "high", "0", "1", "2", "3", "4"):
        return s
    raise ValueError(f"expected bool, 'off'/'low'/'on'/'high', or 0..4 for items, got {value!r}")


def build_debug_match(
    p1: Union[Fighter, int, str],
    p2: Union[Fighter, int, str],
    *,
    p1_type: Optional[str] = "human",
    p2_type: Optional[str] = "cpu",
    cpu: int = 9,
    cpu1: Optional[int] = None,
    cpu2: Optional[int] = None,
    p1_costume: Optional[int] = None,
    p2_costume: Optional[int] = None,
    stage: Union[Stage, int, str] = "battle_field",
    form: Union[StageForm, str] = "normal",
    stock: int = 3,
    items: Union[bool, int, str] = "off",
    hazards: Union[bool, str] = "off",
    time_minutes: int = 7,
    extra: Optional[Dict[str, Any]] = None,
) -> str:
    """Format an ``SSBU_DEBUG_MATCH`` / ``SSBU_DEBUG_MATCH_LIST`` entry line."""
    p1_name = resolve_fighter(p1)
    p2_name = resolve_fighter(p2)
    stage_name = _resolve_stage_debug_name(stage)
    form_name = resolve_stage_form(form)

    parts = [f"p1={p1_name}", f"p2={p2_name}"]
    if p1_type is not None:
        if p1_type not in ("cpu", "human"):
            raise ValueError(f"p1_type must be 'cpu', 'human', or None, got {p1_type!r}")
        parts.append(f"p1type={p1_type}")
    if p2_type is not None:
        if p2_type not in ("cpu", "human"):
            raise ValueError(f"p2_type must be 'cpu', 'human', or None, got {p2_type!r}")
        parts.append(f"p2type={p2_type}")
    any_cpu = p1_type == "cpu" or p2_type == "cpu"
    if any_cpu:
        parts.append(f"cpu={int(cpu)}")
    if cpu1 is not None:
        parts.append(f"cpu1={int(cpu1)}")
    if cpu2 is not None:
        parts.append(f"cpu2={int(cpu2)}")
    if p1_costume is not None:
        c1 = int(p1_costume)
        if not (0 <= c1 <= 7):
            raise ValueError(f"p1_costume must be in 0..7, got {p1_costume!r}")
        parts.append(f"c1={c1}")
    if p2_costume is not None:
        c2 = int(p2_costume)
        if not (0 <= c2 <= 7):
            raise ValueError(f"p2_costume must be in 0..7, got {p2_costume!r}")
        parts.append(f"c2={c2}")
    parts.extend([
        f"stage={stage_name}",
        f"form={form_name}",
        f"stock={int(stock)}",
        f"items={_items_setting(items)}",
        f"hazards={_on_off(hazards)}",
        f"time={int(time_minutes)}",
    ])
    if extra:
        for k, v in extra.items():
            parts.append(f"{k}={v}")
    return ",".join(parts)


@dataclass
class MatchConfig:
    """Typed match setup for OpenSmash-Ultimate.

    Note: Use ``"human"`` for any port you plan to drive via IPC override (so built-in
    CPU AI does not compete with your controller). Use ``"cpu"`` for built-in CPU slots.
    """

    p1: Union[Fighter, int, str] = Fighter.FOX
    p2: Union[Fighter, int, str] = Fighter.MARIO
    p1_type: str = "human"
    p2_type: str = "cpu"
    cpu_level: int = 9
    p1_cpu_level: Optional[int] = None
    p2_cpu_level: Optional[int] = None
    p1_costume: Optional[int] = None
    p2_costume: Optional[int] = None
    stage: Union[Stage, int, str] = Stage.BATTLEFIELD
    form: Union[StageForm, str] = StageForm.NORMAL
    stocks: int = 3
    time_minutes: int = 7
    items: Union[bool, int, str] = False
    hazards: Union[bool, str] = False
    seed: Optional[int] = None
    p1_tag: Optional[int] = None
    p2_tag: Optional[int] = None
    extra: Dict[str, Any] = field(default_factory=dict)

    def replace(self, **overrides: Any) -> "MatchConfig":
        """Return a copy of this match config with selected fields updated."""
        if "extra" in overrides and overrides["extra"] is not None:
            overrides["extra"] = dict(overrides["extra"])
        return _dc_replace(self, **overrides)

    def with_overrides(self, **overrides: Any) -> "MatchConfig":
        """Return a copy applying only non-``None`` overrides (handy for CLI flag overlays)."""
        filtered = {k: v for k, v in overrides.items() if v is not None}
        if not filtered:
            return self.replace()
        return self.replace(**filtered)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "MatchConfig":
        """Construct a ``MatchConfig`` from a mapping."""
        valid = {f.name for f in fields(cls)}
        aliases = {"stock": "stocks", "cpu": "cpu_level", "c1": "p1_costume", "c2": "p2_costume"}
        kwargs: Dict[str, Any] = {}
        for k, v in data.items():
            key = aliases.get(k, k)
            if key not in valid:
                raise TypeError(f"unknown MatchConfig field: {k!r}")
            kwargs[key] = v
        if "extra" in kwargs and kwargs["extra"] is not None:
            kwargs["extra"] = dict(kwargs["extra"])
        return cls(**kwargs)

    def to_debug_match(self) -> str:
        """Serialize to OpenSmash's comma-separated debug-match format."""
        extra_fields = dict(self.extra)
        if self.seed is not None and "seed" not in extra_fields:
            extra_fields["seed"] = int(self.seed)
        if self.p1_tag is not None and "tag1" not in extra_fields:
            extra_fields["tag1"] = int(self.p1_tag)
        if self.p2_tag is not None and "tag2" not in extra_fields:
            extra_fields["tag2"] = int(self.p2_tag)
        return build_debug_match(
            self.p1,
            self.p2,
            p1_type=self.p1_type,
            p2_type=self.p2_type,
            cpu=self.cpu_level,
            cpu1=self.p1_cpu_level,
            cpu2=self.p2_cpu_level,
            p1_costume=self.p1_costume,
            p2_costume=self.p2_costume,
            stage=self.stage,
            form=self.form,
            stock=self.stocks,
            items=self.items,
            hazards=self.hazards,
            time_minutes=self.time_minutes,
            extra=extra_fields or None,
        )


def format_match_entry(entry: Union[MatchConfig, str, Dict[str, Any]]) -> str:
    """Convert a ``MatchConfig``, raw string, or dict into a debug-match line."""
    if isinstance(entry, MatchConfig):
        return entry.to_debug_match()
    if isinstance(entry, str):
        return entry.strip()
    if isinstance(entry, dict):
        return ",".join(f"{k}={v}" for k, v in entry.items())
    raise TypeError(f"unsupported debug match entry: {type(entry)!r}")


__all__ = [
    "DEFAULT_MENU_SEQUENCE",
    "MatchConfig",
    "build_debug_match",
    "default_menu_sequence",
    "default_multi_menu_sequence",
    "format_match_entry",
]
