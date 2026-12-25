"""Verified SSBU v13.0.5 legal stage geometry, blastzones, platforms, and spatial helpers."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple, Union

from .enums import STAGE_ENUM_BY_ID, Stage


@dataclass(frozen=True, slots=True)
class Platform:
    """Horizontal pass-through platform bounds in SSBU world coordinates."""

    name: str
    y: float
    x_left: float
    x_right: float

    @property
    def width(self) -> float:
        return self.x_right - self.x_left

    @property
    def center_x(self) -> float:
        return 0.5 * (self.x_left + self.x_right)


@dataclass(frozen=True, slots=True)
class StageInfo:
    """Geometry and blastzone bounds for one SSBU stage."""

    stage: Stage
    name: str
    display_name: str
    stage_id: int
    left_edge: float
    right_edge: float
    floor_y: float
    left_blast: float
    right_blast: float
    top_blast: float
    bottom_blast: float
    camera_range: Tuple[float, float, float, float]
    platforms: Tuple[Platform, ...] = ()

    @property
    def edge_x(self) -> float:
        return self.right_edge

    @property
    def blastzones(self) -> Tuple[float, float, float, float]:
        return (self.left_blast, self.right_blast, self.top_blast, self.bottom_blast)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "display_name": self.display_name,
            "debug_name": self.name,
            "stage_id": self.stage_id,
            "edge_x": self.edge_x,
            "left_edge": self.left_edge,
            "right_edge": self.right_edge,
            "floor_y": self.floor_y,
            "stage_y": self.floor_y,
            "left_blast": self.left_blast,
            "right_blast": self.right_blast,
            "top_blast": self.top_blast,
            "bottom_blast": self.bottom_blast,
            "camera_range": list(self.camera_range),
            "blastzones": list(self.blastzones),
            "platforms": [
                {"name": p.name, "y": p.y, "x_left": p.x_left, "x_right": p.x_right}
                for p in self.platforms
            ],
        }


# Verified live-probed v13.0.5 geometry for the 5 legal stages.
# Note: Battlefield platforms are live-measured; Small Battlefield / PS2 / Smashville
# blastzones and ledges are live-measured, and PlayerState.on_platform works across all
# stages via grounded && y > floor_y + 3.0.
STAGES: Dict[Stage, StageInfo] = {
    Stage.BATTLEFIELD: StageInfo(
        stage=Stage.BATTLEFIELD,
        name="battle_field",
        display_name="Battlefield",
        stage_id=0x000,
        left_edge=-79.4,
        right_edge=79.4,
        floor_y=0.0,
        left_blast=-240.0,
        right_blast=240.0,
        top_blast=192.0,
        bottom_blast=-140.0,
        camera_range=(-170.0, 170.0, 130.0, -80.0),
        platforms=(
            Platform("left", 24.13, -58.87, -25.35),
            Platform("right", 24.13, 25.35, 58.87),
            Platform("top", 47.2, -16.7, 16.7),
        ),
    ),
    Stage.SMALL_BATTLEFIELD: StageInfo(
        stage=Stage.SMALL_BATTLEFIELD,
        name="battle_field_s",
        display_name="Small Battlefield",
        stage_id=0x15B,
        left_edge=-78.8,
        right_edge=78.8,
        floor_y=0.0,
        left_blast=-240.0,
        right_blast=240.0,
        top_blast=180.0,
        bottom_blast=-140.0,
        camera_range=(-170.0, 170.0, 130.0, -80.0),
        platforms=(),
    ),
    Stage.FINAL_DESTINATION: StageInfo(
        stage=Stage.FINAL_DESTINATION,
        name="end",
        display_name="Final Destination",
        stage_id=0x003,
        left_edge=-79.1,
        right_edge=79.1,
        floor_y=0.0,
        left_blast=-240.0,
        right_blast=240.0,
        top_blast=180.0,
        bottom_blast=-140.0,
        camera_range=(-180.0, 180.0, 130.0, -60.0),
        platforms=(),
    ),
    Stage.POKEMON_STADIUM_2: StageInfo(
        stage=Stage.POKEMON_STADIUM_2,
        name="poke_stadium2",
        display_name="Pokemon Stadium 2",
        stage_id=0x06B,
        left_edge=-93.7,
        right_edge=93.7,
        floor_y=0.0,
        left_blast=-250.0,
        right_blast=250.0,
        top_blast=180.0,
        bottom_blast=-125.0,
        camera_range=(-180.0, 180.0, 130.0, -50.0),
        platforms=(),
    ),
    Stage.SMASHVILLE: StageInfo(
        stage=Stage.SMASHVILLE,
        name="animal_village",
        display_name="Smashville",
        stage_id=0x05F,
        left_edge=-70.2,
        right_edge=70.2,
        floor_y=0.0,
        left_blast=-229.0,
        right_blast=230.0,
        top_blast=190.0,
        bottom_blast=-115.0,
        camera_range=(-159.0, 160.0, 140.0, -50.0),
        platforms=(),
    ),
}

LEGAL_STAGES: Dict[str, Dict[str, Any]] = {info.name: info.to_dict() for info in STAGES.values()}


def resolve_stage_enum(stage: Any) -> Optional[Stage]:
    """Normalize any Stage enum, name/alias, verified stage ID, or GameState to a :class:`Stage`."""
    if stage is None:
        return None
    if isinstance(stage, Stage):
        return stage
    if hasattr(stage, "stage_id") and not isinstance(stage, (int, str)):
        stage = stage.stage_id
    if isinstance(stage, int) and not isinstance(stage, bool):
        return STAGE_ENUM_BY_ID.get(stage)
    if isinstance(stage, str):
        try:
            return Stage.from_name(stage)
        except ValueError:
            return None
    return None


def resolve_stage(stage: Any) -> Optional[str]:
    """Normalize a Stage enum, raw ID, name/alias, or GameState to its ``ui_stage_*`` codename."""
    st = resolve_stage_enum(stage)
    if st is not None:
        return st.value
    return None


def has_stage_geometry(stage: Any) -> bool:
    """Return True if verified ledge/blastzone geometry is available for ``stage``."""
    st = resolve_stage_enum(stage)
    return st is not None and st in STAGES


def get_stage_info(stage: Any) -> StageInfo:
    """Return :class:`StageInfo` for any stage with verified geometry."""
    st = resolve_stage_enum(stage)
    if st is None or st not in STAGES:
        raise KeyError(f"no verified geometry for stage: {stage!r}")
    return STAGES[st]


def get_stage_bounds(stage: Any) -> Dict[str, Any]:
    """Return a dict of stage bounds (backwards-compatible with ssbu-ai constants)."""
    return get_stage_info(stage).to_dict()


def compute_is_offstage(
    *args: Any,
    stage: Any = None,
    stage_id: Any = None,
    on_ground: Optional[bool] = None,
    grounded: Optional[bool] = None,
    edge_margin: float = 0.0,
    floor_margin: float = 4.0,
) -> bool:
    """Return True when a fighter is airborne outside the stage ledge or below the stage floor.

    Accepts either ``compute_is_offstage(player, stage)`` or
    ``compute_is_offstage(x, y, stage, on_ground=False)``.
    """
    st_arg = stage if stage is not None else stage_id
    is_grounded = False
    if on_ground is not None:
        is_grounded = bool(on_ground)
    elif grounded is not None:
        is_grounded = bool(grounded)

    if len(args) == 2 and hasattr(args[0], "x") and hasattr(args[0], "y"):
        player, st_arg = args
        x, y = float(player.x), float(player.y)
        if on_ground is None and grounded is None:
            is_grounded = bool(getattr(player, "on_ground", False))
    elif len(args) >= 2:
        x, y = float(args[0]), float(args[1])
        rest = list(args[2:])
        if st_arg is None and rest:
            st_arg = rest.pop(0)
        if rest:
            is_grounded = bool(rest.pop(0))
        if rest:
            raise TypeError("too many positional arguments")
    else:
        raise TypeError("compute_is_offstage expects (player, stage) or (x, y, stage[, on_ground])")

    info = get_stage_info(st_arg)
    if is_grounded:
        return False
    if x < info.left_edge - float(edge_margin) or x > info.right_edge + float(edge_margin):
        return True
    if y < info.floor_y - float(floor_margin):
        return True
    if y <= info.bottom_blast:
        return True
    return False


def distance_to_edge(x: float, stage: Union[Stage, int, str, StageInfo]) -> float:
    """Signed horizontal distance inside the nearest ledge (>0 onstage, <0 offstage)."""
    info = stage if isinstance(stage, StageInfo) else get_stage_info(stage)
    return min(float(x) - info.left_edge, info.right_edge - float(x))


__all__ = [
    "Platform",
    "StageInfo",
    "STAGES",
    "LEGAL_STAGES",
    "has_stage_geometry",
    "resolve_stage",
    "resolve_stage_enum",
    "get_stage_info",
    "get_stage_bounds",
    "compute_is_offstage",
    "distance_to_edge",
]
