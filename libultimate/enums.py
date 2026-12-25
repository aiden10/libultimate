"""Core enums and fighter/stage/action lookup tables for Super Smash Bros. Ultimate (v13.0.5)."""
from __future__ import annotations

from enum import Enum, IntEnum, IntFlag
from typing import Dict, FrozenSet, Optional, Union


class Port(IntEnum):
    """Match player port index (0-indexed to match IPC packets and GameState.players)."""

    P1 = 0
    P2 = 1

    @property
    def opponent(self) -> "Port":
        return Port.P2 if self == Port.P1 else Port.P1


class Stick(IntEnum):
    """Logical analog sticks exposed by the ControlModule IPC bridge."""

    MAIN = 0
    C = 1


class Button(IntFlag):
    """Logical 5-bit ControlModule button bitmask (matches ipc_protocol.h)."""

    NONE = 0
    ATTACK = 1 << 0
    SPECIAL = 1 << 1
    JUMP = 1 << 2
    GUARD = 1 << 3
    GRAB = 1 << 4
    ALL = 0x1F

    # libmelee-friendly convenience aliases
    A = ATTACK
    B = SPECIAL
    X = JUMP
    SHIELD = GUARD
    Z = GRAB


class MatchState(IntEnum):
    """High-level match lifecycle state reported in StatePacket.match_state."""

    MENU = 0
    COUNTDOWN = 1
    IN_GAME = 2
    RESULTS = 3


class ControlMode(IntEnum):
    """Per-port input injection mode sent in ActionPacket."""

    PASSTHROUGH = 0
    OVERRIDE = 1


class StateFlags(IntFlag):
    """Bit flags for StatePacket.flags."""

    NONE = 0
    HEADLESS = 1 << 0
    FAST_FORWARD = 1 << 1
    NORMALIZED_AMIIBO = 1 << 2
    SYMBOLS_READY = 1 << 3


class ActionFlags(IntFlag):
    """Bit flags for ActionPacket.flags."""

    NONE = 0
    SHUTDOWN = 1 << 0
    RESET_MATCH = 1 << 1  # reserved / unimplemented on engine side


class SituationKind(IntEnum):
    """StatusModule::situation_kind values."""

    GROUND = 0
    CLIFF = 1
    AIR = 2
    NONE = 3


class StageForm(str, Enum):
    """Stage layout form supported by OpenSmash's ``SSBU_DEBUG_MATCH`` (``form=``)."""

    NORMAL = "normal"
    BATTLEFIELD = "battlefield"
    OMEGA = "omega"


STAGE_FORM_ALIASES: Dict[str, StageForm] = {
    "normal": StageForm.NORMAL,
    "default": StageForm.NORMAL,
    "battlefield": StageForm.BATTLEFIELD,
    "battle_field": StageForm.BATTLEFIELD,
    "bf": StageForm.BATTLEFIELD,
    "omega": StageForm.OMEGA,
    "fd": StageForm.OMEGA,
}


def _normalize_token(name: str) -> str:
    return (
        name.strip()
        .lower()
        .replace("'", "")
        .replace("’", "")
        .replace("-", "_")
        .replace(" ", "_")
        .replace(".", "")
        .replace("&", "and")
        .replace("é", "e")
    )


def resolve_stage_form(form: Union[StageForm, str]) -> str:
    """Normalize a StageForm or alias (e.g. ``'bf'``, ``'omega'``) to OpenSmash's ``form=`` value."""
    if isinstance(form, StageForm):
        return form.value
    if isinstance(form, str):
        key = _normalize_token(form)
        resolved = STAGE_FORM_ALIASES.get(key)
        if resolved is not None:
            return resolved.value
    raise ValueError(
        f"unsupported stage form {form!r}; expected 'normal', 'battlefield' ('bf'), or 'omega'"
    )


# Raw engine stage IDs verified from MATCH_BLOCK+0x420 on SSBU v13.0.5
VERIFIED_STAGE_IDS: Dict[str, int] = {
    "battle_field": 0x000,
    "end": 0x003,
    "animal_village": 0x05F,
    "poke_stadium2": 0x06B,
    "battle_field_s": 0x15B,
}


class Stage(str, Enum):
    """All 116 SSBU v13.0.5 versus stages keyed by their verified ``ui_stage_*`` codename.

    Every member is a ``str`` holding the exact codename accepted by OpenSmash-Ultimate's
    ``SSBU_DEBUG_MATCH`` (``stage=<value>``). Stages whose raw numeric engine ``stage_id``
    has been verified from v13.0.5 runtime memory expose it via :attr:`stage_id` and can
    also be constructed from that integer via ``Stage(stage_id)`` or :meth:`from_id`.
    """

    # Smash Bros. Original
    BATTLEFIELD = "battle_field"
    BIG_BATTLEFIELD = "battle_field_l"
    SMALL_BATTLEFIELD = "battle_field_s"
    FINAL_DESTINATION = "end"

    # Super Smash Bros. (64)
    PEACHS_CASTLE = "mario_castle64"
    KONGO_JUNGLE = "dk_jungle"
    HYRULE_CASTLE = "zelda_hyrule"
    SUPER_HAPPY_TREE = "yoshi_story"
    DREAM_LAND = "kirby_pupupu64"
    SAFFRON_CITY = "poke_yamabuki"
    MUSHROOM_KINGDOM = "mario_past64"

    # Super Smash Bros. Melee
    PRINCESS_PEACHS_CASTLE = "mario_castledx"
    RAINBOW_CRUISE = "mario_rainbow"
    KONGO_FALLS = "dk_waterfall"
    JUNGLE_JAPES = "dk_lodge"
    GREAT_BAY = "zelda_greatbay"
    TEMPLE = "zelda_temple"
    BRINSTAR = "metroid_zebesdx"
    YOSHIS_ISLAND_MELEE = "yoshi_yoster"
    YOSHIS_STORY = "yoshi_cartboard"
    FOUNTAIN_OF_DREAMS = "kirby_fountain"
    GREEN_GREENS = "kirby_greens"
    CORNERIA = "fox_corneria"
    VENOM = "fox_venom"
    POKEMON_STADIUM = "poke_stadium"
    ONETT = "mother_onett"
    MUSHROOM_KINGDOM_II = "mario_pastusa"
    BRINSTAR_DEPTHS = "metroid_kraid"
    BIG_BLUE = "fzero_bigblue"
    FOURSIDE = "mother_fourside"

    # Super Smash Bros. Brawl
    DELFINO_PLAZA = "mario_dolpic"
    MUSHROOMY_KINGDOM = "mario_pastx"
    FIGURE_8_CIRCUIT = "kart_circuitx"
    WARIOWARE_INC = "wario_madein"
    BRIDGE_OF_ELDIN = "zelda_oldin"
    NORFAIR = "metroid_norfair"
    FRIGATE_ORPHEON = "metroid_orpheon"
    YOSHIS_ISLAND = "yoshi_island"
    HALBERD = "kirby_halberd"
    LYLAT_CRUISE = "fox_lylatcruise"
    POKEMON_STADIUM_2 = "poke_stadium2"
    PORT_TOWN_AERO_DIVE = "fzero_porttown"
    CASTLE_SIEGE = "fe_siege"
    DISTANT_PLANET = "pikmin_planet"
    SMASHVILLE = "animal_village"
    NEW_PORK_CITY = "mother_newpork"
    SUMMIT = "ice_top"
    SKYWORLD = "icarus_skyworld"
    SHADOW_MOSES_ISLAND = "mg_shadowmoses"
    LUIGIS_MANSION = "luigimansion"
    PIRATE_SHIP = "zelda_pirates"
    SPEAR_PILLAR = "poke_tengam"
    SEVENTY_FIVE_M = "75m"
    MARIO_BROS = "mariobros"
    HANENBOW = "plankton"
    GREEN_HILL_ZONE = "sonic_greenhill"

    # Super Smash Bros. for Nintendo 3DS / Wii U
    THREE_D_LAND = "mario_3dland"
    GOLDEN_PLAINS = "mario_newbros2"
    PAPER_MARIO = "mario_paper"
    GERUDO_VALLEY = "zelda_gerudo"
    SPIRIT_TRAIN = "zelda_train"
    DREAM_LAND_GB = "kirby_gameboy"
    UNOVA_POKEMON_LEAGUE = "poke_unova"
    PRISM_TOWER = "poke_tower"
    MUTE_CITY_SNES = "fzero_mutecity3ds"
    MAGICANT = "mother_magicant"
    ARENA_FEROX = "fe_arena"
    RESET_BOMB_FOREST = "icarus_uprising"
    TORTIMER_ISLAND = "animal_island"
    BALLOON_FIGHT = "balloonfight"
    LIVING_ROOM = "nintendogs"
    FIND_MII = "streetpass"
    TOMODACHI_LIFE = "tomodachi"
    PICTOCHAT_2 = "pictochat2"
    MUSHROOM_KINGDOM_U = "mario_uworld"
    MARIO_GALAXY = "mario_galaxy"
    MARIO_CIRCUIT = "kart_circuitfor"
    SKYLOFT = "zelda_skyward"
    THE_GREAT_CAVE_OFFENSIVE = "kirby_cave"
    KALOS_POKEMON_LEAGUE = "poke_kalos"
    COLISEUM = "fe_colloseum"
    FLAT_ZONE_X = "flatzonex"
    PALUTENAS_TEMPLE = "icarus_angeland"
    GAMER = "wario_gamer"
    GARDEN_OF_HOPE = "pikmin_garden"
    TOWN_AND_CITY = "animal_city"
    WII_FIT_STUDIO = "wiifit"
    BOXING_RING = "punchoutw"
    BOXING_RING_SMASH = "punchoutsb"
    GAUR_PLAIN = "xeno_gaur"
    DUCK_HUNT = "duckhunt"
    WRECKING_CREW = "wreckingcrew"
    PILOTWINGS = "pilotwings"
    WUHU_ISLAND = "wufuisland"
    WINDY_HILL_ZONE = "sonic_windyhill"
    WILY_CASTLE = "rock_wily"
    PAC_LAND = "pac_land"
    SUPER_MARIO_MAKER = "mario_maker"
    SUZAKU_CASTLE = "sf_suzaku"
    MIDGAR = "ff_midgar"
    UMBRA_CLOCK_TOWER = "bayo_clock"

    # Super Smash Bros. Ultimate (Base + DLC)
    NEW_DONK_CITY_HALL = "mario_odyssey"
    GREAT_PLATEAU_TOWER = "zelda_tower"
    MORAY_TOWERS = "spla_parking"
    DRACULAS_CASTLE = "dracula_castle"
    MEMENTOS = "jack_mementoes"
    YGGDRASILS_ALTAR = "brave_altar"
    SPIRAL_MOUNTAIN = "buddy_spiral"
    KING_OF_FIGHTERS_STADIUM = "dolly_stadium"
    GARREG_MACH_MONASTERY = "fe_shrine"
    SPRING_STADIUM = "tantan_spring"
    MINECRAFT_WORLD = "pickel_world"
    NORTHERN_CAVE = "ff_cave"
    CLOUD_SEA_OF_ALREST = "xeno_alst"
    MISHIMA_DOJO = "demon_dojo"
    HOLLOW_BASTION = "trail_castle"

    @property
    def debug_name(self) -> str:
        """Internal ``ui_stage_*`` codename expected by OpenSmash-Ultimate."""
        return self.value

    @property
    def stage_id(self) -> Optional[int]:
        """Verified raw engine stage ID from ``StatePacket.stage_id``, or ``None`` if unprobed."""
        return VERIFIED_STAGE_IDS.get(self.value)

    @classmethod
    def from_id(cls, stage_id: int) -> Optional["Stage"]:
        """Resolve a verified raw engine ``stage_id`` to a :class:`Stage` member, or ``None``."""
        return STAGE_ENUM_BY_ID.get(int(stage_id))

    @classmethod
    def from_name(cls, name: str) -> "Stage":
        """Resolve any Stage codename, English name, or shortcut alias."""
        key = _normalize_token(name)
        st = _STAGE_ALIASES.get(key)
        if st is None:
            raise ValueError(f"unknown stage name: {name!r}")
        return st

    @classmethod
    def _missing_(cls, value: object) -> Optional["Stage"]:
        if isinstance(value, int) and not isinstance(value, bool):
            return STAGE_ENUM_BY_ID.get(value)
        if isinstance(value, str):
            return _STAGE_ALIASES.get(_normalize_token(value))
        return None


STAGE_ENUM_BY_ID: Dict[int, Stage] = {
    sid: Stage(code) for code, sid in VERIFIED_STAGE_IDS.items()
}

STAGE_NAME_BY_ID: Dict[int, str] = {
    sid: code for code, sid in VERIFIED_STAGE_IDS.items()
}

STAGE_ID_MAP: Dict[str, int] = {
    "battle_field": VERIFIED_STAGE_IDS["battle_field"],
    "battlefield": VERIFIED_STAGE_IDS["battle_field"],
    "end": VERIFIED_STAGE_IDS["end"],
    "final_destination": VERIFIED_STAGE_IDS["end"],
    "fd": VERIFIED_STAGE_IDS["end"],
    "animal_village": VERIFIED_STAGE_IDS["animal_village"],
    "smashville": VERIFIED_STAGE_IDS["animal_village"],
    "poke_stadium2": VERIFIED_STAGE_IDS["poke_stadium2"],
    "pokemon_stadium_2": VERIFIED_STAGE_IDS["poke_stadium2"],
    "ps2": VERIFIED_STAGE_IDS["poke_stadium2"],
    "battle_field_s": VERIFIED_STAGE_IDS["battle_field_s"],
    "small_battlefield": VERIFIED_STAGE_IDS["battle_field_s"],
    "battle_field_small": VERIFIED_STAGE_IDS["battle_field_s"],
}


def _build_stage_aliases() -> Dict[str, Stage]:
    aliases: Dict[str, Stage] = {}
    for member in Stage:
        aliases[_normalize_token(member.value)] = member
        aliases[_normalize_token(member.name)] = member
        aliases[_normalize_token(member.name).replace("_", "")] = member
    extras: Dict[str, Stage] = {
        "bf": Stage.BATTLEFIELD,
        "sbf": Stage.SMALL_BATTLEFIELD,
        "battle_field_small": Stage.SMALL_BATTLEFIELD,
        "big_bf": Stage.BIG_BATTLEFIELD,
        "fd": Stage.FINAL_DESTINATION,
        "ps1": Stage.POKEMON_STADIUM,
        "ps2": Stage.POKEMON_STADIUM_2,
        "sv": Stage.SMASHVILLE,
        "tnc": Stage.TOWN_AND_CITY,
        "town_city": Stage.TOWN_AND_CITY,
        "kalos": Stage.KALOS_POKEMON_LEAGUE,
        "unova": Stage.UNOVA_POKEMON_LEAGUE,
        "hb": Stage.HOLLOW_BASTION,
        "ys": Stage.YOSHIS_STORY,
        "lylat": Stage.LYLAT_CRUISE,
        "fod": Stage.FOUNTAIN_OF_DREAMS,
        "dl": Stage.DREAM_LAND,
        "dl64": Stage.DREAM_LAND,
        "dream_land_64": Stage.DREAM_LAND,
        "hyrule_temple": Stage.TEMPLE,
        "kof": Stage.KING_OF_FIGHTERS_STADIUM,
        "kof_stadium": Stage.KING_OF_FIGHTERS_STADIUM,
        "minecraft": Stage.MINECRAFT_WORLD,
        "garreg_mach": Stage.GARREG_MACH_MONASTERY,
        "alrest": Stage.CLOUD_SEA_OF_ALREST,
        "great_cave_offensive": Stage.THE_GREAT_CAVE_OFFENSIVE,
        "3d_land": Stage.THREE_D_LAND,
        "super_mario_3d_land": Stage.THREE_D_LAND,
        "75m": Stage.SEVENTY_FIVE_M,
        "warioware": Stage.WARIOWARE_INC,
        "shadow_moses": Stage.SHADOW_MOSES_ISLAND,
        "new_donk_city": Stage.NEW_DONK_CITY_HALL,
        "jack_mementos": Stage.MEMENTOS,
        "fe_colosseum": Stage.COLISEUM,
    }
    aliases.update(extras)
    return aliases


_STAGE_ALIASES: Dict[str, Stage] = _build_stage_aliases()


class ActionState(IntEnum):
    """Common SSBU v13.0.5 fighter status IDs (FIGHTER_STATUS_KIND_*).

    Raw ``PlayerState.status_id`` is always preserved for fighter-specific statuses.
    """

    UNKNOWN = -1
    WAIT = 0
    DASH = 3
    RUN = 4
    TURN = 6
    JUMP_SQUAT = 10
    JUMP = 11
    FALL = 14
    SQUAT = 17
    LANDING = 22
    LANDING_LIGHT = 23
    GUARD_ON = 27
    GUARD = 28
    GUARD_OFF = 29
    GUARD_DAMAGE = 30
    ESCAPE = 31
    ESCAPE_F = 32
    ESCAPE_B = 33
    ESCAPE_AIR = 34
    ATTACK = 39
    ATTACK_S3 = 42
    ATTACK_HI3 = 43
    ATTACK_LW3 = 44
    ATTACK_S4_START = 45
    ATTACK_S4_HOLD = 46
    ATTACK_S4 = 47
    ATTACK_LW4_START = 48
    ATTACK_LW4_HOLD = 49
    ATTACK_LW4 = 50
    ATTACK_HI4_START = 51
    ATTACK_HI4_HOLD = 52
    ATTACK_HI4 = 53
    ATTACK_AIR = 54
    DAMAGE = 71
    DAMAGE_AIR = 72
    DAMAGE_FLY = 73
    DAMAGE_FALL = 79
    DOWN = 80
    CLIFF_WAIT = 118
    CLIFF_ATTACK = 120
    DEAD = 181
    SPECIAL_N = 476
    SPECIAL_S = 477
    SPECIAL_HI = 478
    SPECIAL_LW = 479


# Verified SSBU v13.0.5 status-ID groups for high-level PlayerState combat helpers
DAMAGE_STATUS_IDS: FrozenSet[int] = frozenset({71, 72, 73, 74, 75, 76, 77, 78, 79, 445})
GUARD_STATUS_IDS: FrozenSet[int] = frozenset({27, 28, 29, 30})
DODGE_STATUS_IDS: FrozenSet[int] = frozenset({31, 32, 33, 34})
SMASH_STATUS_IDS: FrozenSet[int] = frozenset({45, 46, 47, 48, 49, 50, 51, 52, 53})
ATTACK_STATUS_IDS: FrozenSet[int] = frozenset(
    {39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 120, 476, 477, 478, 479}
)


class Fighter(IntEnum):
    """SSBU v13.0.5 ``app::FighterKind`` IDs verified from runtime memory."""

    MARIO = 0
    DONKEY_KONG = 1
    LINK = 2
    SAMUS = 3
    DARK_SAMUS = 4
    YOSHI = 5
    KIRBY = 6
    FOX = 7
    PIKACHU = 8
    LUIGI = 9
    NESS = 10
    CAPTAIN_FALCON = 11
    JIGGLYPUFF = 12
    PEACH = 13
    DAISY = 14
    BOWSER = 15
    SHEIK = 16
    ZELDA = 17
    DR_MARIO = 18
    PICHU = 19
    FALCO = 20
    MARTH = 21
    LUCINA = 22
    YOUNG_LINK = 23
    GANONDORF = 24
    MEWTWO = 25
    ROY = 26
    CHROM = 27
    MR_GAME_AND_WATCH = 28
    META_KNIGHT = 29
    PIT = 30
    DARK_PIT = 31
    ZERO_SUIT_SAMUS = 32
    WARIO = 33
    SNAKE = 34
    IKE = 35
    SQUIRTLE = 36
    IVYSAUR = 37
    CHARIZARD = 38
    DIDDY_KONG = 39
    LUCAS = 40
    SONIC = 41
    KING_DEDEDE = 42
    OLIMAR = 43
    LUCARIO = 44
    ROB = 45
    TOON_LINK = 46
    WOLF = 47
    VILLAGER = 48
    MEGA_MAN = 49
    WII_FIT_TRAINER = 50
    ROSALINA = 51
    LITTLE_MAC = 52
    GRENINJA = 53
    PALUTENA = 54
    PAC_MAN = 55
    ROBIN = 56
    SHULK = 57
    BOWSER_JR = 58
    DUCK_HUNT = 59
    RYU = 60
    KEN = 61
    CLOUD = 62
    CORRIN = 63
    BAYONETTA = 64
    INKLING = 65
    RIDLEY = 66
    SIMON = 67
    RICHTER = 68
    KING_K_ROOL = 69
    ISABELLE = 70
    INCINEROAR = 71
    MII_BRAWLER = 72
    MII_SWORDFIGHTER = 73
    MII_GUNNER = 74
    POPO = 75
    NANA = 76
    GIGA_BOWSER = 77
    MII_ENEMY_F = 78
    MII_ENEMY_S = 79
    MII_ENEMY_G = 80
    PIRANHA_PLANT = 81
    JOKER = 82
    HERO = 83
    BANJO_AND_KAZOOIE = 84
    TERRY = 85
    BYLETH = 86
    MIN_MIN = 87
    STEVE = 88
    SEPHIROTH = 89
    PYRA = 90
    MYTHRA = 91
    KAZUYA = 92
    SORA = 93
    POKEMON_TRAINER = 114
    PYRA_MYTHRA = 117

    @property
    def internal_name(self) -> str:
        """Internal SSBU fighter codename (``FIGHTER_KIND_*``)."""
        return FIGHTER_ID_TO_NAME[int(self)]

    @property
    def ui_name(self) -> str:
        """Select-screen ``ui_chara_*`` codename expected by ``SSBU_DEBUG_MATCH``."""
        if self in (Fighter.POPO, Fighter.NANA):
            return "ice_climber"
        return FIGHTER_ID_TO_NAME[int(self)]

    @classmethod
    def from_name(cls, name: str) -> "Fighter":
        """Resolve an internal codename (e.g. ``'ganon'``) or English name (e.g. ``'ganondorf'``)."""
        key = _normalize_token(name)
        fid = _FIGHTER_ALIASES.get(key)
        if fid is None:
            raise ValueError(f"unknown fighter name: {name!r}")
        return cls(fid)


# libmelee-familiar alias
Character = Fighter


FIGHTER_ID_TO_NAME: Dict[int, str] = {
    0: "mario",
    1: "donkey",
    2: "link",
    3: "samus",
    4: "samusd",
    5: "yoshi",
    6: "kirby",
    7: "fox",
    8: "pikachu",
    9: "luigi",
    10: "ness",
    11: "captain",
    12: "purin",
    13: "peach",
    14: "daisy",
    15: "koopa",
    16: "sheik",
    17: "zelda",
    18: "mariod",
    19: "pichu",
    20: "falco",
    21: "marth",
    22: "lucina",
    23: "younglink",
    24: "ganon",
    25: "mewtwo",
    26: "roy",
    27: "chrom",
    28: "gamewatch",
    29: "metaknight",
    30: "pit",
    31: "pitb",
    32: "szerosuit",
    33: "wario",
    34: "snake",
    35: "ike",
    36: "pzenigame",
    37: "pfushigisou",
    38: "plizardon",
    39: "diddy",
    40: "lucas",
    41: "sonic",
    42: "dedede",
    43: "pikmin",
    44: "lucario",
    45: "robot",
    46: "toonlink",
    47: "wolf",
    48: "murabito",
    49: "rockman",
    50: "wiifit",
    51: "rosetta",
    52: "littlemac",
    53: "gekkouga",
    54: "palutena",
    55: "pacman",
    56: "reflet",
    57: "shulk",
    58: "koopajr",
    59: "duckhunt",
    60: "ryu",
    61: "ken",
    62: "cloud",
    63: "kamui",
    64: "bayonetta",
    65: "inkling",
    66: "ridley",
    67: "simon",
    68: "richter",
    69: "krool",
    70: "shizue",
    71: "gaogaen",
    72: "miifighter",
    73: "miiswordsman",
    74: "miigunner",
    75: "popo",
    76: "nana",
    77: "koopag",
    78: "miienemyf",
    79: "miienemys",
    80: "miienemyg",
    81: "packun",
    82: "jack",
    83: "brave",
    84: "buddy",
    85: "dolly",
    86: "master",
    87: "tantan",
    88: "pickel",
    89: "edge",
    90: "eflame",
    91: "elight",
    92: "demon",
    93: "trail",
    114: "ptrainer",
    117: "element",
}

FIGHTER_NAME_TO_ID: Dict[str, int] = {name: fid for fid, name in FIGHTER_ID_TO_NAME.items()}


def _build_fighter_aliases() -> Dict[str, int]:
    aliases: Dict[str, int] = {}
    for fid, internal in FIGHTER_ID_TO_NAME.items():
        aliases[_normalize_token(internal)] = fid
    for member in Fighter:
        aliases[_normalize_token(member.name)] = int(member)
        aliases[_normalize_token(member.name).replace("_", "")] = int(member)
    extras = {
        "dk": int(Fighter.DONKEY_KONG),
        "falcon": int(Fighter.CAPTAIN_FALCON),
        "puff": int(Fighter.JIGGLYPUFF),
        "zss": int(Fighter.ZERO_SUIT_SAMUS),
        "gnw": int(Fighter.MR_GAME_AND_WATCH),
        "g_and_w": int(Fighter.MR_GAME_AND_WATCH),
        "game_and_watch": int(Fighter.MR_GAME_AND_WATCH),
        "banjo": int(Fighter.BANJO_AND_KAZOOIE),
        "aegis": int(Fighter.PYRA_MYTHRA),
        "pythra": int(Fighter.PYRA_MYTHRA),
        "plant": int(Fighter.PIRANHA_PLANT),
        "ic": int(Fighter.POPO),
        "ice_climber": int(Fighter.POPO),
        "ice_climbers": int(Fighter.POPO),
        "k_rool": int(Fighter.KING_K_ROOL),
        "mac": int(Fighter.LITTLE_MAC),
        "megaman": int(Fighter.MEGA_MAN),
        "wiifittrainer": int(Fighter.WII_FIT_TRAINER),
        "rosalina_and_luma": int(Fighter.ROSALINA),
        "doc": int(Fighter.DR_MARIO),
        "young_link": int(Fighter.YOUNG_LINK),
        "toon_link": int(Fighter.TOON_LINK),
        "dark_samus": int(Fighter.DARK_SAMUS),
        "dark_pit": int(Fighter.DARK_PIT),
        "meta_knight": int(Fighter.META_KNIGHT),
        "king_dedede": int(Fighter.KING_DEDEDE),
        "diddy_kong": int(Fighter.DIDDY_KONG),
        "bowser_jr": int(Fighter.BOWSER_JR),
        "duck_hunt": int(Fighter.DUCK_HUNT),
        "pac_man": int(Fighter.PAC_MAN),
        "minmin": int(Fighter.MIN_MIN),
    }
    aliases.update(extras)
    return aliases


_FIGHTER_ALIASES: Dict[str, int] = _build_fighter_aliases()


def resolve_fighter(fighter: Union[Fighter, int, str]) -> str:
    """Resolve a Fighter enum, integer ID, English name, or codename to SSBU's ``ui_chara_*`` name."""
    if isinstance(fighter, Fighter):
        return fighter.ui_name
    if isinstance(fighter, int):
        if fighter not in FIGHTER_ID_TO_NAME:
            raise ValueError(f"unknown fighter id: {fighter}")
        return Fighter(fighter).ui_name
    if isinstance(fighter, str):
        key = _normalize_token(fighter)
        if key in ("ice_climber", "ice_climbers", "ic"):
            return "ice_climber"
        fid = _FIGHTER_ALIASES.get(key)
        if fid is not None:
            return Fighter(fid).ui_name
        stripped = fighter.strip()
        if stripped:
            return stripped
    raise ValueError(f"unsupported fighter specification: {fighter!r}")


def fighter_from_id(fighter_id: int) -> Optional[Fighter]:
    """Return ``Fighter`` for ``fighter_id`` or ``None`` if absent/unrecognized."""
    try:
        return Fighter(int(fighter_id))
    except ValueError:
        return None


def action_state_from_id(status_id: int) -> ActionState:
    """Return ``ActionState`` for ``status_id`` or ``ActionState.UNKNOWN`` if fighter-specific."""
    try:
        return ActionState(int(status_id))
    except ValueError:
        return ActionState.UNKNOWN


__all__ = [
    "Port",
    "Stick",
    "Button",
    "MatchState",
    "ControlMode",
    "StateFlags",
    "ActionFlags",
    "SituationKind",
    "Stage",
    "StageForm",
    "STAGE_FORM_ALIASES",
    "VERIFIED_STAGE_IDS",
    "STAGE_ENUM_BY_ID",
    "STAGE_ID_MAP",
    "STAGE_NAME_BY_ID",
    "resolve_stage_form",
    "ActionState",
    "DAMAGE_STATUS_IDS",
    "GUARD_STATUS_IDS",
    "DODGE_STATUS_IDS",
    "SMASH_STATUS_IDS",
    "ATTACK_STATUS_IDS",
    "Fighter",
    "Character",
    "FIGHTER_ID_TO_NAME",
    "FIGHTER_NAME_TO_ID",
    "resolve_fighter",
    "fighter_from_id",
    "action_state_from_id",
]
