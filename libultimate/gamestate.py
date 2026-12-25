"""Binary IPC state layout and Python game-state dataclasses.

Mirrors native_bridge/ipc_protocol.h byte-for-byte on little-endian x86-64.
"""
from __future__ import annotations

import math
import struct
from dataclasses import dataclass, field
from typing import List, Optional, Union

from .enums import (
    ATTACK_STATUS_IDS,
    DAMAGE_STATUS_IDS,
    DODGE_STATUS_IDS,
    GUARD_STATUS_IDS,
    SMASH_STATUS_IDS,
    STAGE_ID_MAP,
    STAGE_NAME_BY_ID,
    ActionFlags,
    ActionState,
    Button,
    ControlMode,
    Fighter,
    MatchState,
    Port,
    SituationKind,
    Stage,
    StateFlags,
    action_state_from_id,
    fighter_from_id,
)
from .stages import (
    StageInfo,
    compute_is_offstage,
    distance_to_edge as _stage_distance_to_edge,
    get_stage_info,
    has_stage_geometry,
)


IPC_VERSION = 2
IPC_STATE_MAGIC = 0x55534253  # "SBSU"
IPC_ACTION_MAGIC = 0x54434153  # "SACT"
NUM_PORTS = 2
CMD_FLAG_CATS = 4

STATE_PACKET_SIZE = 256
ACTION_PACKET_SIZE = 56
CONTROLLER_SNAPSHOT_SIZE = 20
FIGHTER_STATE_SIZE = 112
PORT_ACTION_SIZE = 20


@dataclass(slots=True)
class ControllerState:
    """Observed logical ControlModule input snapshot for a single fighter."""

    stick_x: float = 0.0
    stick_y: float = 0.0
    cstick_x: float = 0.0
    cstick_y: float = 0.0
    buttons: int = 0

    @property
    def button_flags(self) -> Button:
        return Button(int(self.buttons) & int(Button.ALL))

    def is_pressed(self, button: Union[Button, str]) -> bool:
        bit = getattr(Button, button.upper()) if isinstance(button, str) else Button(button)
        return bool(int(self.buttons) & int(bit))

    def copy(self) -> "ControllerState":
        return ControllerState(self.stick_x, self.stick_y, self.cstick_x, self.cstick_y, self.buttons)


@dataclass(slots=True)
class PlayerState:
    """Per-port fighter state snapshot (P1 = index 0, P2 = index 1)."""

    fighter_id: int = -1
    entry_id: int = -1
    motion_kind: int = 0
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    percent: float = 0.0
    shield_hp: float = 0.0
    status_id: int = 0
    status_frame: int = 0
    motion_frame: float = 0.0
    hitstun_frames: float = 0.0
    shieldstun_frames: float = 0.0
    stocks: int = 0
    jumps_left: int = 0
    facing: int = 1
    on_ground: int = 0
    invulnerable: int = 0
    is_offstage: int = 0
    is_amiibo: int = 0
    situation_kind: int = 0
    is_stop: int = 0
    can_cancel: int = 0
    ctrl: ControllerState = field(default_factory=ControllerState)
    cmd_flags: List[int] = field(default_factory=lambda: [0, 0, 0, 0])
    # Non-serialized context attached by GameState for accurate stage-aware properties
    _stage_id: Optional[int] = field(default=None, repr=False, compare=False)

    # ---- identity & status properties -------------------------------------
    @property
    def fighter(self) -> Optional[Fighter]:
        """Resolved ``Fighter`` enum, or ``None`` if absent/unrecognized."""
        return fighter_from_id(self.fighter_id)

    @property
    def character(self) -> Optional[Fighter]:
        """libmelee-style alias for :attr:`fighter`."""
        return self.fighter

    @property
    def action(self) -> ActionState:
        """Resolved ``ActionState`` enum, or ``ActionState.UNKNOWN`` for fighter-specific statuses."""
        return action_state_from_id(self.status_id)

    @property
    def action_frame(self) -> int:
        """libmelee-style alias for :attr:`status_frame`."""
        return self.status_frame

    @property
    def situation(self) -> SituationKind:
        try:
            return SituationKind(int(self.situation_kind))
        except ValueError:
            return SituationKind.NONE

    # ---- spatial & movement properties ------------------------------------
    @property
    def grounded(self) -> bool:
        return bool(self.on_ground)

    @property
    def facing_right(self) -> bool:
        return int(self.facing) >= 0

    @property
    def facing_left(self) -> bool:
        return int(self.facing) < 0

    def is_facing(self, other: "PlayerState") -> bool:
        """Return True if this fighter is facing toward ``other`` horizontally."""
        dx = float(other.x) - float(self.x)
        if abs(dx) < 1e-6:
            return True
        return (dx > 0.0 and self.facing_right) or (dx < 0.0 and self.facing_left)

    @property
    def offstage(self) -> bool:
        """True if the fighter is airborne outside the stage edges or below stage floor.

        Uses the parent ``GameState``'s verified stage geometry when available (since the
        raw IPC ``is_offstage`` byte is always 0 on v13.0.5), falling back to the raw flag.
        """
        if self.is_offstage:
            return True
        if self._stage_id is not None and has_stage_geometry(self._stage_id):
            return compute_is_offstage(self.x, self.y, self._stage_id, on_ground=self.grounded)
        return False

    @property
    def on_platform(self) -> bool:
        """True when grounded above the main stage floor (i.e. standing on a platform)."""
        if not self.grounded:
            return False
        floor_y = 0.0
        if self._stage_id is not None and has_stage_geometry(self._stage_id):
            floor_y = get_stage_info(self._stage_id).floor_y
        return self.y > floor_y + 3.0

    @property
    def distance_to_edge(self) -> Optional[float]:
        """Signed horizontal distance inside the nearest ledge (>0 onstage, <0 offstage)."""
        if self._stage_id is not None and has_stage_geometry(self._stage_id):
            return _stage_distance_to_edge(self.x, self._stage_id)
        return None

    @property
    def distance_to_bottom_blast(self) -> Optional[float]:
        """Vertical clearance above the bottom blastzone (``None`` if stage geometry unknown)."""
        if self._stage_id is not None and has_stage_geometry(self._stage_id):
            return float(self.y) - get_stage_info(self._stage_id).bottom_blast
        return None

    # ---- high-level combat state helpers ----------------------------------
    @property
    def in_hitstun(self) -> bool:
        return self.hitstun_frames > 0.0 or int(self.status_id) in DAMAGE_STATUS_IDS

    @property
    def in_shieldstun(self) -> bool:
        return self.shieldstun_frames > 0.0 or int(self.status_id) == int(ActionState.GUARD_DAMAGE)

    @property
    def is_shielding(self) -> bool:
        return int(self.status_id) in GUARD_STATUS_IDS

    @property
    def is_dodging(self) -> bool:
        return int(self.status_id) in DODGE_STATUS_IDS

    @property
    def is_in_smash(self) -> bool:
        return int(self.status_id) in SMASH_STATUS_IDS

    @property
    def is_attacking(self) -> bool:
        return int(self.status_id) in ATTACK_STATUS_IDS

    @property
    def is_on_ledge(self) -> bool:
        return (
            int(self.status_id) == int(ActionState.CLIFF_WAIT)
            or int(self.situation_kind) == int(SituationKind.CLIFF)
        )

    @property
    def is_dead(self) -> bool:
        return int(self.status_id) == int(ActionState.DEAD)

    @property
    def invincible(self) -> bool:
        return bool(self.invulnerable)

    @property
    def in_hitlag(self) -> bool:
        return bool(self.is_stop)

    @property
    def buttons(self) -> int:
        return self.ctrl.buttons

    @property
    def position(self) -> tuple[float, float]:
        return (self.x, self.y)

    @property
    def velocity(self) -> tuple[float, float]:
        return (self.vx, self.vy)


@dataclass(slots=True)
class GameState:
    """Single-frame snapshot received from the OpenSmash-Ultimate IPC bridge."""

    frame: int = 0
    match_state: int = MatchState.MENU
    stage_id: int = 0
    worker_id: int = 0
    match_id: int = 0
    flags: int = 0
    num_ports: int = 0
    winner_port: int = -1
    players: List[PlayerState] = field(default_factory=lambda: [PlayerState(), PlayerState()])

    def __post_init__(self) -> None:
        if not isinstance(self.players, list):
            self.players = list(self.players)
        for p in self.players:
            p._stage_id = int(self.stage_id)

    @property
    def p1(self) -> PlayerState:
        return self.players[0]

    @property
    def p2(self) -> PlayerState:
        return self.players[1]

    def player(self, port: Union[Port, int]) -> PlayerState:
        idx = int(port)
        if idx < 0 or idx >= len(self.players):
            raise IndexError(f"port must be 0 or 1, got {port!r}")
        return self.players[idx]

    def opponent(self, port: Union[Port, int]) -> PlayerState:
        idx = int(port)
        if idx not in (0, 1):
            raise IndexError(f"port must be 0 or 1, got {port!r}")
        return self.players[1 - idx]

    def dx(self, port: Union[Port, int] = Port.P1) -> float:
        """Signed horizontal offset from ``player(port)`` to ``opponent(port)``."""
        return float(self.opponent(port).x) - float(self.player(port).x)

    def dy(self, port: Union[Port, int] = Port.P1) -> float:
        """Signed vertical offset from ``player(port)`` to ``opponent(port)``."""
        return float(self.opponent(port).y) - float(self.player(port).y)

    @property
    def facing_each_other(self) -> bool:
        """True if P1 and P2 are both facing toward one another."""
        return self.p1.is_facing(self.p2) and self.p2.is_facing(self.p1)

    @property
    def stage(self) -> Optional[Stage]:
        return Stage.from_id(self.stage_id)

    @property
    def stage_info(self) -> Optional[StageInfo]:
        if not has_stage_geometry(self.stage_id):
            return None
        return get_stage_info(self.stage_id)

    @property
    def in_game(self) -> bool:
        return int(self.match_state) == int(MatchState.IN_GAME)

    @property
    def is_countdown(self) -> bool:
        return int(self.match_state) == int(MatchState.COUNTDOWN)

    @property
    def is_menu(self) -> bool:
        return int(self.match_state) == int(MatchState.MENU)

    @property
    def is_results(self) -> bool:
        return int(self.match_state) == int(MatchState.RESULTS)

    @property
    def distance(self) -> float:
        """Euclidean distance between P1 and P2."""
        return math.hypot(self.p2.x - self.p1.x, self.p2.y - self.p1.y)

    def is_offstage(self, port: Union[Port, int]) -> bool:
        """Return True if the player on ``port`` is airborne offstage."""
        return self.player(port).offstage


# ---------------------------------------------------------------------------
# Struct definitions (asserted sizes match ipc_protocol.h static_asserts)
# ---------------------------------------------------------------------------
_CTRL_STRUCT = struct.Struct("<4fB3x")
_FIGHTER_STRUCT = struct.Struct("<iiQ6fii3fBBbBBBBBBB2x4fB3x4I4x")
_HEADER_STRUCT = struct.Struct("<IHHIIBBbBIII")
_PORT_ACTION_STRUCT = struct.Struct("<BB2x4f")
_ACTION_HEADER_STRUCT = struct.Struct("<IHHII")

assert _CTRL_STRUCT.size == CONTROLLER_SNAPSHOT_SIZE, _CTRL_STRUCT.size
assert _FIGHTER_STRUCT.size == FIGHTER_STATE_SIZE, _FIGHTER_STRUCT.size
assert _HEADER_STRUCT.size + 2 * FIGHTER_STATE_SIZE == STATE_PACKET_SIZE
assert _ACTION_HEADER_STRUCT.size + 2 * PORT_ACTION_SIZE == ACTION_PACKET_SIZE
assert _PORT_ACTION_STRUCT.size == PORT_ACTION_SIZE


def _clamp_u8(v: int) -> int:
    iv = int(v)
    return 0 if iv < 0 else 255 if iv > 255 else iv


def unpack_fighter(raw: bytes, *, stage_id: Optional[int] = None) -> PlayerState:
    (
        fighter_id, entry_id, motion_kind, x, y, vx, vy, percent, shield_hp, status_id, status_frame,
        motion_frame, hitstun, shieldstun, stocks, jumps_left, facing,
        on_ground, invulnerable, is_offstage, is_amiibo, situation_kind,
        is_stop, can_cancel,
        sx, sy, csx, csy, buttons, cf0, cf1, cf2, cf3,
    ) = _FIGHTER_STRUCT.unpack(raw)
    return PlayerState(
        fighter_id=fighter_id,
        entry_id=entry_id,
        motion_kind=motion_kind,
        x=x, y=y, vx=vx, vy=vy, percent=percent, shield_hp=shield_hp,
        status_id=status_id, status_frame=status_frame,
        motion_frame=motion_frame, hitstun_frames=hitstun, shieldstun_frames=shieldstun,
        stocks=stocks, jumps_left=jumps_left, facing=facing,
        on_ground=on_ground, invulnerable=invulnerable,
        is_offstage=is_offstage, is_amiibo=is_amiibo,
        situation_kind=situation_kind,
        is_stop=is_stop, can_cancel=can_cancel,
        ctrl=ControllerState(sx, sy, csx, csy, buttons & int(Button.ALL)),
        cmd_flags=[cf0, cf1, cf2, cf3],
        _stage_id=stage_id,
    )


def pack_fighter(player: PlayerState) -> bytes:
    return _FIGHTER_STRUCT.pack(
        int(player.fighter_id), int(player.entry_id), int(player.motion_kind) & 0xFFFFFFFFFFFFFFFF,
        float(player.x), float(player.y), float(player.vx), float(player.vy),
        float(player.percent), float(player.shield_hp),
        int(player.status_id), int(player.status_frame),
        float(player.motion_frame), float(player.hitstun_frames), float(player.shieldstun_frames),
        _clamp_u8(player.stocks), _clamp_u8(player.jumps_left),
        -1 if player.facing < 0 else 1,
        1 if player.on_ground else 0, 1 if player.invulnerable else 0,
        1 if player.is_offstage else 0, 1 if player.is_amiibo else 0,
        _clamp_u8(player.situation_kind),
        1 if player.is_stop else 0, 1 if player.can_cancel else 0,
        float(player.ctrl.stick_x), float(player.ctrl.stick_y),
        float(player.ctrl.cstick_x), float(player.ctrl.cstick_y),
        int(player.ctrl.buttons) & int(Button.ALL),
        *[int(v) & 0xFFFFFFFF for v in (list(player.cmd_flags) + [0, 0, 0, 0])[:4]],
    )


def unpack_state_packet(raw: bytes) -> GameState:
    if len(raw) != STATE_PACKET_SIZE:
        raise ValueError(f"StatePacket must be {STATE_PACKET_SIZE} bytes, got {len(raw)}")
    (
        magic, version, size, flags, frame, match_state, num_ports,
        winner_port, _reserved0, stage_id, worker_id, match_id,
    ) = _HEADER_STRUCT.unpack_from(raw, 0)
    if magic != IPC_STATE_MAGIC:
        raise ValueError(f"bad StatePacket magic: 0x{magic:08x}")
    if version != IPC_VERSION:
        raise ValueError(f"bad IPC version: {version}")
    if size != STATE_PACKET_SIZE:
        raise ValueError(f"bad StatePacket size field: {size}")
    off = _HEADER_STRUCT.size
    players = [
        unpack_fighter(
            raw[off + i * FIGHTER_STATE_SIZE: off + (i + 1) * FIGHTER_STATE_SIZE],
            stage_id=stage_id,
        )
        for i in range(NUM_PORTS)
    ]
    return GameState(
        frame=frame,
        match_state=MatchState(match_state),
        stage_id=stage_id,
        worker_id=worker_id,
        match_id=match_id,
        flags=flags,
        num_ports=num_ports,
        winner_port=winner_port,
        players=players,
    )


def pack_state_packet(state: GameState) -> bytes:
    hdr = _HEADER_STRUCT.pack(
        IPC_STATE_MAGIC, IPC_VERSION, STATE_PACKET_SIZE, int(state.flags) & 0xFFFFFFFF,
        int(state.frame) & 0xFFFFFFFF, int(state.match_state) & 0xFF,
        int(state.num_ports) & 0xFF,
        int(state.winner_port), 0, int(state.stage_id) & 0xFFFFFFFF,
        int(state.worker_id) & 0xFFFFFFFF, int(state.match_id) & 0xFFFFFFFF,
    )
    return hdr + b"".join(pack_fighter(p) for p in state.players[:NUM_PORTS])


__all__ = [
    "IPC_VERSION",
    "IPC_STATE_MAGIC",
    "IPC_ACTION_MAGIC",
    "NUM_PORTS",
    "CMD_FLAG_CATS",
    "STATE_PACKET_SIZE",
    "ACTION_PACKET_SIZE",
    "CONTROLLER_SNAPSHOT_SIZE",
    "FIGHTER_STATE_SIZE",
    "PORT_ACTION_SIZE",
    "ActionFlags",
    "ActionState",
    "Button",
    "ControlMode",
    "ControllerState",
    "GameState",
    "MatchState",
    "PlayerState",
    "SituationKind",
    "Stage",
    "STAGE_ID_MAP",
    "STAGE_NAME_BY_ID",
    "StateFlags",
    "unpack_fighter",
    "pack_fighter",
    "unpack_state_packet",
    "pack_state_packet",
]
