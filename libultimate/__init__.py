"""libultimate: Python API for Super Smash Bros. Ultimate via OpenSmash-Ultimate."""
from __future__ import annotations

import sys

from .config import ConsoleConfig
from .controller import (
    Controller,
    ControllerAction,
    PortController,
    clamp,
    make_action_packet,
)
from .enums import (
    FIGHTER_ID_TO_NAME,
    FIGHTER_NAME_TO_ID,
    STAGE_ID_MAP,
    STAGE_NAME_BY_ID,
    ActionFlags,
    ActionState,
    Button,
    Character,
    ControlMode,
    Fighter,
    MatchState,
    Port,
    SituationKind,
    Stage,
    StageForm,
    StateFlags,
    Stick,
    action_state_from_id,
    fighter_from_id,
    resolve_fighter,
    resolve_stage_form,
)
from .gamestate import (
    ACTION_PACKET_SIZE,
    IPC_VERSION,
    NUM_PORTS,
    STATE_PACKET_SIZE,
    ControllerState,
    GameState,
    PlayerState,
    pack_fighter,
    pack_state_packet,
    unpack_fighter,
    unpack_state_packet,
)
from .match import (
    DEFAULT_MENU_SEQUENCE,
    MatchConfig,
    build_debug_match,
    default_menu_sequence,
    default_multi_menu_sequence,
)
from .stages import (
    LEGAL_STAGES,
    STAGES,
    Platform,
    StageInfo,
    compute_is_offstage,
    distance_to_edge,
    get_stage_bounds,
    get_stage_info,
    resolve_stage,
    resolve_stage_enum,
)

__version__ = "0.1.0"

if sys.platform == "win32":
    from .console import (
        ConfigurationError,
        Console,
        MatchRecord,
        run_match,
    )

try:
    from .replay import (
        ReplayValidationError,
        compare_replay_states,
        decode_control_arrays,
        episode_from_states,
        get_meta,
        load_raw_episode,
        make_replay_policy,
        save_raw_episode,
        summarize_episode,
        validate_raw_episode,
    )
    _HAS_REPLAY = True
except ImportError:
    _HAS_REPLAY = False

__all__ = [
    "__version__",
    # Core classes
    "Console",
    "ConsoleConfig",
    "ConfigurationError",
    "PortController",
    "Controller",
    "ControllerAction",
    "ControllerState",
    "GameState",
    "PlayerState",
    "MatchConfig",
    "MatchRecord",
    # Enums
    "Port",
    "Stick",
    "Button",
    "ControlMode",
    "MatchState",
    "ActionFlags",
    "ActionState",
    "SituationKind",
    "Fighter",
    "Character",
    "Stage",
    "StageForm",
    "StateFlags",
    # Fighter & stage helpers
    "FIGHTER_ID_TO_NAME",
    "FIGHTER_NAME_TO_ID",
    "STAGE_ID_MAP",
    "STAGE_NAME_BY_ID",
    "STAGES",
    "LEGAL_STAGES",
    "Platform",
    "StageInfo",
    "resolve_fighter",
    "fighter_from_id",
    "action_state_from_id",
    "resolve_stage",
    "resolve_stage_enum",
    "resolve_stage_form",
    "get_stage_info",
    "get_stage_bounds",
    "compute_is_offstage",
    "distance_to_edge",
    # Match / menu helpers
    "DEFAULT_MENU_SEQUENCE",
    "build_debug_match",
    "default_menu_sequence",
    "default_multi_menu_sequence",
    "run_match",
    # Low-level IPC protocol
    "IPC_VERSION",
    "NUM_PORTS",
    "STATE_PACKET_SIZE",
    "ACTION_PACKET_SIZE",
    "clamp",
    "make_action_packet",
    "pack_fighter",
    "unpack_fighter",
    "pack_state_packet",
    "unpack_state_packet",
    # Replay (optional numpy extra)
    "ReplayValidationError",
    "compare_replay_states",
    "decode_control_arrays",
    "episode_from_states",
    "get_meta",
    "load_raw_episode",
    "make_replay_policy",
    "save_raw_episode",
    "summarize_episode",
    "validate_raw_episode",
]
