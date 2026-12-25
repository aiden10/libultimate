# Stage, Fighter, and MatchConfig Reference

This document lists every stage (`Stage`), stage form (`StageForm`), fighter (`Fighter` / `Character`), and `MatchConfig` option accepted by `libultimate` and OpenSmash-Ultimate (`SSBU_DEBUG_MATCH`).

You can also search these tables directly from the terminal:
```bash
python -m libultimate stages --search battlefield
python -m libultimate fighters --search mario
```

---

## Legal Stages (Verified Geometry & `player.offstage`)

These 5 stages have verified v13.0.5 numeric `stage_id`s, ledge edges, and blastzones built into `libultimate.stages` (so `player.offstage`, `player.distance_to_edge`, `player.distance_to_bottom_blast`, and `state.stage_info` work automatically):

| `Stage` Enum | Internal Name (`ui_stage_*`) | Verified Stage ID | Edges (`x`) | Blastzones (`L / R / T / B`) |
| :--- | :--- | :---: | :---: | :---: |
| `Stage.BATTLEFIELD` | `battle_field` | `0x000` (0) | `±79.4` | `-240 / 240 / 192 / -140` |
| `Stage.SMALL_BATTLEFIELD` | `battle_field_s` | `0x15B` (347) | `±78.8` | `-240 / 240 / 180 / -140` |
| `Stage.FINAL_DESTINATION` | `end` | `0x003` (3) | `±79.1` | `-240 / 240 / 180 / -140` |
| `Stage.POKEMON_STADIUM_2` | `poke_stadium2` | `0x06B` (107) | `±93.7` | `-250 / 250 / 180 / -125` |
| `Stage.SMASHVILLE` | `animal_village` | `0x05F` (95) | `±70.2` | `-229 / 230 / 190 / -115` |

---

## All 116 Stages (`libultimate.Stage`)

Every `Stage` member is a `str` enum holding the exact `ui_stage_*` codename verified against OpenSmash-Ultimate. `MatchConfig(stage=...)` accepts any `Stage` member, its codename, its English name (case-insensitive; spaces, hyphens, and apostrophes are ignored — e.g. `"Yoshi's Story"`, `"town and city"`, `"Hollow Bastion"`), or any extra shortcut listed below.

| `Stage` Enum | Internal Name (`ui_stage_*`) | Verified ID | Extra Shortcuts |
| :--- | :--- | :---: | :--- |
| `Stage.BATTLEFIELD` | `battle_field` | `0x000` | `bf` |
| `Stage.BIG_BATTLEFIELD` | `battle_field_l` | — | `big_bf` |
| `Stage.SMALL_BATTLEFIELD` | `battle_field_s` | `0x15B` | `battle_field_small`, `sbf` |
| `Stage.FINAL_DESTINATION` | `end` | `0x003` | `fd` |
| `Stage.PEACHS_CASTLE` | `mario_castle64` | — | — |
| `Stage.KONGO_JUNGLE` | `dk_jungle` | — | — |
| `Stage.HYRULE_CASTLE` | `zelda_hyrule` | — | — |
| `Stage.SUPER_HAPPY_TREE` | `yoshi_story` | — | — |
| `Stage.DREAM_LAND` | `kirby_pupupu64` | — | `dl`, `dl64`, `dream_land_64` |
| `Stage.SAFFRON_CITY` | `poke_yamabuki` | — | — |
| `Stage.MUSHROOM_KINGDOM` | `mario_past64` | — | — |
| `Stage.PRINCESS_PEACHS_CASTLE` | `mario_castledx` | — | — |
| `Stage.RAINBOW_CRUISE` | `mario_rainbow` | — | — |
| `Stage.KONGO_FALLS` | `dk_waterfall` | — | — |
| `Stage.JUNGLE_JAPES` | `dk_lodge` | — | — |
| `Stage.GREAT_BAY` | `zelda_greatbay` | — | — |
| `Stage.TEMPLE` | `zelda_temple` | — | `hyrule_temple` |
| `Stage.BRINSTAR` | `metroid_zebesdx` | — | — |
| `Stage.YOSHIS_ISLAND_MELEE` | `yoshi_yoster` | — | — |
| `Stage.YOSHIS_STORY` | `yoshi_cartboard` | — | `ys` |
| `Stage.FOUNTAIN_OF_DREAMS` | `kirby_fountain` | — | `fod` |
| `Stage.GREEN_GREENS` | `kirby_greens` | — | — |
| `Stage.CORNERIA` | `fox_corneria` | — | — |
| `Stage.VENOM` | `fox_venom` | — | — |
| `Stage.POKEMON_STADIUM` | `poke_stadium` | — | `ps1` |
| `Stage.ONETT` | `mother_onett` | — | — |
| `Stage.MUSHROOM_KINGDOM_II` | `mario_pastusa` | — | — |
| `Stage.BRINSTAR_DEPTHS` | `metroid_kraid` | — | — |
| `Stage.BIG_BLUE` | `fzero_bigblue` | — | — |
| `Stage.FOURSIDE` | `mother_fourside` | — | — |
| `Stage.DELFINO_PLAZA` | `mario_dolpic` | — | — |
| `Stage.MUSHROOMY_KINGDOM` | `mario_pastx` | — | — |
| `Stage.FIGURE_8_CIRCUIT` | `kart_circuitx` | — | — |
| `Stage.WARIOWARE_INC` | `wario_madein` | — | `warioware` |
| `Stage.BRIDGE_OF_ELDIN` | `zelda_oldin` | — | — |
| `Stage.NORFAIR` | `metroid_norfair` | — | — |
| `Stage.FRIGATE_ORPHEON` | `metroid_orpheon` | — | — |
| `Stage.YOSHIS_ISLAND` | `yoshi_island` | — | — |
| `Stage.HALBERD` | `kirby_halberd` | — | — |
| `Stage.LYLAT_CRUISE` | `fox_lylatcruise` | — | `lylat` |
| `Stage.POKEMON_STADIUM_2` | `poke_stadium2` | `0x06B` | `ps2` |
| `Stage.PORT_TOWN_AERO_DIVE` | `fzero_porttown` | — | — |
| `Stage.CASTLE_SIEGE` | `fe_siege` | — | — |
| `Stage.DISTANT_PLANET` | `pikmin_planet` | — | — |
| `Stage.SMASHVILLE` | `animal_village` | `0x05F` | `sv` |
| `Stage.NEW_PORK_CITY` | `mother_newpork` | — | — |
| `Stage.SUMMIT` | `ice_top` | — | — |
| `Stage.SKYWORLD` | `icarus_skyworld` | — | — |
| `Stage.SHADOW_MOSES_ISLAND` | `mg_shadowmoses` | — | `shadow_moses` |
| `Stage.LUIGIS_MANSION` | `luigimansion` | — | — |
| `Stage.PIRATE_SHIP` | `zelda_pirates` | — | — |
| `Stage.SPEAR_PILLAR` | `poke_tengam` | — | — |
| `Stage.SEVENTY_FIVE_M` | `75m` | — | — |
| `Stage.MARIO_BROS` | `mariobros` | — | — |
| `Stage.HANENBOW` | `plankton` | — | — |
| `Stage.GREEN_HILL_ZONE` | `sonic_greenhill` | — | — |
| `Stage.THREE_D_LAND` | `mario_3dland` | — | `3d_land`, `super_mario_3d_land` |
| `Stage.GOLDEN_PLAINS` | `mario_newbros2` | — | — |
| `Stage.PAPER_MARIO` | `mario_paper` | — | — |
| `Stage.GERUDO_VALLEY` | `zelda_gerudo` | — | — |
| `Stage.SPIRIT_TRAIN` | `zelda_train` | — | — |
| `Stage.DREAM_LAND_GB` | `kirby_gameboy` | — | — |
| `Stage.UNOVA_POKEMON_LEAGUE` | `poke_unova` | — | `unova` |
| `Stage.PRISM_TOWER` | `poke_tower` | — | — |
| `Stage.MUTE_CITY_SNES` | `fzero_mutecity3ds` | — | — |
| `Stage.MAGICANT` | `mother_magicant` | — | — |
| `Stage.ARENA_FEROX` | `fe_arena` | — | — |
| `Stage.RESET_BOMB_FOREST` | `icarus_uprising` | — | — |
| `Stage.TORTIMER_ISLAND` | `animal_island` | — | — |
| `Stage.BALLOON_FIGHT` | `balloonfight` | — | — |
| `Stage.LIVING_ROOM` | `nintendogs` | — | — |
| `Stage.FIND_MII` | `streetpass` | — | — |
| `Stage.TOMODACHI_LIFE` | `tomodachi` | — | — |
| `Stage.PICTOCHAT_2` | `pictochat2` | — | — |
| `Stage.MUSHROOM_KINGDOM_U` | `mario_uworld` | — | — |
| `Stage.MARIO_GALAXY` | `mario_galaxy` | — | — |
| `Stage.MARIO_CIRCUIT` | `kart_circuitfor` | — | — |
| `Stage.SKYLOFT` | `zelda_skyward` | — | — |
| `Stage.THE_GREAT_CAVE_OFFENSIVE` | `kirby_cave` | — | `great_cave_offensive` |
| `Stage.KALOS_POKEMON_LEAGUE` | `poke_kalos` | — | `kalos` |
| `Stage.COLISEUM` | `fe_colloseum` | — | `fe_colosseum` |
| `Stage.FLAT_ZONE_X` | `flatzonex` | — | — |
| `Stage.PALUTENAS_TEMPLE` | `icarus_angeland` | — | — |
| `Stage.GAMER` | `wario_gamer` | — | — |
| `Stage.GARDEN_OF_HOPE` | `pikmin_garden` | — | — |
| `Stage.TOWN_AND_CITY` | `animal_city` | — | `tnc`, `town_city` |
| `Stage.WII_FIT_STUDIO` | `wiifit` | — | — |
| `Stage.BOXING_RING` | `punchoutw` | — | — |
| `Stage.BOXING_RING_SMASH` | `punchoutsb` | — | — |
| `Stage.GAUR_PLAIN` | `xeno_gaur` | — | — |
| `Stage.DUCK_HUNT` | `duckhunt` | — | — |
| `Stage.WRECKING_CREW` | `wreckingcrew` | — | — |
| `Stage.PILOTWINGS` | `pilotwings` | — | — |
| `Stage.WUHU_ISLAND` | `wufuisland` | — | — |
| `Stage.WINDY_HILL_ZONE` | `sonic_windyhill` | — | — |
| `Stage.WILY_CASTLE` | `rock_wily` | — | — |
| `Stage.PAC_LAND` | `pac_land` | — | — |
| `Stage.SUPER_MARIO_MAKER` | `mario_maker` | — | — |
| `Stage.SUZAKU_CASTLE` | `sf_suzaku` | — | — |
| `Stage.MIDGAR` | `ff_midgar` | — | — |
| `Stage.UMBRA_CLOCK_TOWER` | `bayo_clock` | — | — |
| `Stage.NEW_DONK_CITY_HALL` | `mario_odyssey` | — | `new_donk_city` |
| `Stage.GREAT_PLATEAU_TOWER` | `zelda_tower` | — | — |
| `Stage.MORAY_TOWERS` | `spla_parking` | — | — |
| `Stage.DRACULAS_CASTLE` | `dracula_castle` | — | — |
| `Stage.MEMENTOS` | `jack_mementoes` | — | `jack_mementos` |
| `Stage.YGGDRASILS_ALTAR` | `brave_altar` | — | — |
| `Stage.SPIRAL_MOUNTAIN` | `buddy_spiral` | — | — |
| `Stage.KING_OF_FIGHTERS_STADIUM` | `dolly_stadium` | — | `kof`, `kof_stadium` |
| `Stage.GARREG_MACH_MONASTERY` | `fe_shrine` | — | `garreg_mach` |
| `Stage.SPRING_STADIUM` | `tantan_spring` | — | — |
| `Stage.MINECRAFT_WORLD` | `pickel_world` | — | `minecraft` |
| `Stage.NORTHERN_CAVE` | `ff_cave` | — | — |
| `Stage.CLOUD_SEA_OF_ALREST` | `xeno_alst` | — | `alrest` |
| `Stage.MISHIMA_DOJO` | `demon_dojo` | — | — |
| `Stage.HOLLOW_BASTION` | `trail_castle` | — | `hb` |

---

## Stage Forms (Normal / Battlefield / Omega)

OpenSmash-Ultimate supports choosing any stage's **Normal**, **Battlefield**, or **Omega (Ω)** layout via `MatchConfig(form=...)` (or `StageForm`):

| `StageForm` Enum | OpenSmash Value (`form=`) | Accepted String Aliases |
| :--- | :--- | :--- |
| `StageForm.NORMAL` | `normal` | `normal`, `default` |
| `StageForm.BATTLEFIELD` | `battlefield` | `battlefield`, `battle_field`, `bf` |
| `StageForm.OMEGA` | `omega` | `omega`, `fd` |

Example:
```python
match = ult.MatchConfig(
    p1=ult.Fighter.FOX,
    p2=ult.Fighter.FALCO,
    stage=ult.Stage.HOLLOW_BASTION,
    form=ult.StageForm.OMEGA,  # or "omega", "battlefield", "bf", "normal"
)
```

---

## Music / BGM Selection

**Not currently supported by OpenSmash-Ultimate's `SSBU_DEBUG_MATCH`.**

OpenSmash's debug-match parser (`runtime/fight_test.h`) overrides fighters, costumes, player types, CPU levels, name tags, stage, form, hazards, items, stocks, time limit, and RNG seed — it does **not** have a `bgm=` parameter. Matches therefore play whichever track the stage / My Music settings select (or silent when `mute=True`).

---

## MatchConfig Options Summary

| `MatchConfig` Field | OpenSmash Key | Values / Notes |
| :--- | :--- | :--- |
| `p1`, `p2` | `p1=`, `p2=` | `Fighter` enum, integer fighter ID, friendly name, alias, or raw `ui_chara_*` codename |
| `p1_type`, `p2_type` | `p1type=`, `p2type=` | `"human"` (use for IPC-controlled bots or human players) or `"cpu"` |
| `cpu_level` | `cpu=` | `1`–`9` (default CPU level for any CPU port) |
| `p1_cpu_level`, `p2_cpu_level` | `cpu1=`, `cpu2=` | Optional per-port CPU level (`1`–`9`) |
| `p1_costume`, `p2_costume` | `c1=`, `c2=` | Costume / color slot `0`–`7` (`c00`–`c07`) |
| `stage` | `stage=` | Any `Stage` enum (116 stages), alias, or raw `ui_stage_*` name |
| `form` | `form=` | `"normal"`, `"battlefield"` (`"bf"`), or `"omega"` (`StageForm`) |
| `stocks` | `stock=` | Stock count (e.g. `3`) |
| `time_minutes` | `time=` | Match time limit in minutes (e.g. `7`) |
| `items` | `items=` | `False`/`"off"` (`0`), `"low"` (`1`), `True`/`"on"` (`2`), `"high"` (`3`), or `0`–`4` |
| `hazards` | `hazards=` | `False`/`"off"` or `True`/`"on"` |
| `p1_tag`, `p2_tag` | `tag1=`, `tag2=` | Save name-tag slot `1`–`60` (`0` = none) |
| `seed` | `seed=` | Deterministic RNG seed passed to OpenSmash |
| `extra` | `<k>=<v>` | Dict of any extra raw key/value pairs (e.g. `{"p3": "kirby", "c3": 2}`) |

---

## Fighters (All 96 SSBU v13.0.5 Roster Entries)

`MatchConfig(p1=..., p2=...)` accepts any value from `Fighter` (aliased as `Character`), its internal name, or any alias below (case-insensitive; spaces, hyphens, and `.` are ignored). Any unrecognized non-empty string passes through verbatim for custom/modded fighters.

> **OpenSmash notes:**
> - **Ice Climbers**: `Fighter.POPO` / `"ice_climbers"` / `"ic"` automatically serialize as `ice_climber` (the select-screen `ui_chara_ice_climber` codename expected by `SSBU_DEBUG_MATCH`), while runtime `PlayerState.fighter_id` reports `75` (`Fighter.POPO`) / `76` (`Fighter.NANA`).
> - **Mii Fighters**: In OpenSmash-Ultimate, selecting a Mii Fighter directly via `SSBU_DEBUG_MATCH` can crash on load because the Mii slot is chosen on the select screen.

| ID | `Fighter` Enum | `ui_chara_*` (`SSBU_DEBUG_MATCH`) | Accepted Aliases |
| :---: | :--- | :--- | :--- |
| 0 | `Fighter.MARIO` | `mario` | — |
| 1 | `Fighter.DONKEY_KONG` | `donkey` | `donkey_kong`, `donkeykong`, `dk` |
| 2 | `Fighter.LINK` | `link` | — |
| 3 | `Fighter.SAMUS` | `samus` | — |
| 4 | `Fighter.DARK_SAMUS` | `samusd` | `dark_samus`, `darksamus` |
| 5 | `Fighter.YOSHI` | `yoshi` | — |
| 6 | `Fighter.KIRBY` | `kirby` | — |
| 7 | `Fighter.FOX` | `fox` | — |
| 8 | `Fighter.PIKACHU` | `pikachu` | — |
| 9 | `Fighter.LUIGI` | `luigi` | — |
| 10 | `Fighter.NESS` | `ness` | — |
| 11 | `Fighter.CAPTAIN_FALCON` | `captain` | `captain_falcon`, `captainfalcon`, `falcon` |
| 12 | `Fighter.JIGGLYPUFF` | `purin` | `jigglypuff`, `puff` |
| 13 | `Fighter.PEACH` | `peach` | — |
| 14 | `Fighter.DAISY` | `daisy` | — |
| 15 | `Fighter.BOWSER` | `koopa` | `bowser` |
| 16 | `Fighter.SHEIK` | `sheik` | — |
| 17 | `Fighter.ZELDA` | `zelda` | — |
| 18 | `Fighter.DR_MARIO` | `mariod` | `dr_mario`, `drmario`, `doc` |
| 19 | `Fighter.PICHU` | `pichu` | — |
| 20 | `Fighter.FALCO` | `falco` | — |
| 21 | `Fighter.MARTH` | `marth` | — |
| 22 | `Fighter.LUCINA` | `lucina` | — |
| 23 | `Fighter.YOUNG_LINK` | `younglink` | `young_link` |
| 24 | `Fighter.GANONDORF` | `ganon` | `ganondorf` |
| 25 | `Fighter.MEWTWO` | `mewtwo` | — |
| 26 | `Fighter.ROY` | `roy` | — |
| 27 | `Fighter.CHROM` | `chrom` | — |
| 28 | `Fighter.MR_GAME_AND_WATCH` | `gamewatch` | `mr_game_and_watch`, `mrgameandwatch`, `game_and_watch`, `g_and_w`, `gnw` |
| 29 | `Fighter.META_KNIGHT` | `metaknight` | `meta_knight` |
| 30 | `Fighter.PIT` | `pit` | — |
| 31 | `Fighter.DARK_PIT` | `pitb` | `dark_pit`, `darkpit` |
| 32 | `Fighter.ZERO_SUIT_SAMUS` | `szerosuit` | `zero_suit_samus`, `zerosuitsamus`, `zss` |
| 33 | `Fighter.WARIO` | `wario` | — |
| 34 | `Fighter.SNAKE` | `snake` | — |
| 35 | `Fighter.IKE` | `ike` | — |
| 36 | `Fighter.SQUIRTLE` | `pzenigame` | `squirtle` |
| 37 | `Fighter.IVYSAUR` | `pfushigisou` | `ivysaur` |
| 38 | `Fighter.CHARIZARD` | `plizardon` | `charizard` |
| 39 | `Fighter.DIDDY_KONG` | `diddy` | `diddy_kong`, `diddykong` |
| 40 | `Fighter.LUCAS` | `lucas` | — |
| 41 | `Fighter.SONIC` | `sonic` | — |
| 42 | `Fighter.KING_DEDEDE` | `dedede` | `king_dedede`, `kingdedede` |
| 43 | `Fighter.OLIMAR` | `pikmin` | `olimar` |
| 44 | `Fighter.LUCARIO` | `lucario` | — |
| 45 | `Fighter.ROB` | `robot` | `rob` |
| 46 | `Fighter.TOON_LINK` | `toonlink` | `toon_link` |
| 47 | `Fighter.WOLF` | `wolf` | — |
| 48 | `Fighter.VILLAGER` | `murabito` | `villager` |
| 49 | `Fighter.MEGA_MAN` | `rockman` | `mega_man`, `megaman` |
| 50 | `Fighter.WII_FIT_TRAINER` | `wiifit` | `wii_fit_trainer`, `wiifittrainer` |
| 51 | `Fighter.ROSALINA` | `rosetta` | `rosalina`, `rosalina_and_luma` |
| 52 | `Fighter.LITTLE_MAC` | `littlemac` | `little_mac`, `mac` |
| 53 | `Fighter.GRENINJA` | `gekkouga` | `greninja` |
| 54 | `Fighter.PALUTENA` | `palutena` | — |
| 55 | `Fighter.PAC_MAN` | `pacman` | `pac_man` |
| 56 | `Fighter.ROBIN` | `reflet` | `robin` |
| 57 | `Fighter.SHULK` | `shulk` | — |
| 58 | `Fighter.BOWSER_JR` | `koopajr` | `bowser_jr`, `bowserjr` |
| 59 | `Fighter.DUCK_HUNT` | `duckhunt` | `duck_hunt` |
| 60 | `Fighter.RYU` | `ryu` | — |
| 61 | `Fighter.KEN` | `ken` | — |
| 62 | `Fighter.CLOUD` | `cloud` | — |
| 63 | `Fighter.CORRIN` | `kamui` | `corrin` |
| 64 | `Fighter.BAYONETTA` | `bayonetta` | — |
| 65 | `Fighter.INKLING` | `inkling` | — |
| 66 | `Fighter.RIDLEY` | `ridley` | — |
| 67 | `Fighter.SIMON` | `simon` | — |
| 68 | `Fighter.RICHTER` | `richter` | — |
| 69 | `Fighter.KING_K_ROOL` | `krool` | `king_k_rool`, `kingkrool`, `k_rool` |
| 70 | `Fighter.ISABELLE` | `shizue` | `isabelle` |
| 71 | `Fighter.INCINEROAR` | `gaogaen` | `incineroar` |
| 72 | `Fighter.MII_BRAWLER` | `miifighter` | `mii_brawler`, `miibrawler` |
| 73 | `Fighter.MII_SWORDFIGHTER` | `miiswordsman` | `mii_swordfighter`, `miiswordfighter` |
| 74 | `Fighter.MII_GUNNER` | `miigunner` | `mii_gunner` |
| 75 | `Fighter.POPO` | `ice_climber` | `popo`, `ice_climbers`, `ice_climber`, `ic` |
| 76 | `Fighter.NANA` | `ice_climber` | `nana` |
| 77 | `Fighter.GIGA_BOWSER` | `koopag` | `giga_bowser`, `gigabowser` |
| 78 | `Fighter.MII_ENEMY_F` | `miienemyf` | `mii_enemy_f` |
| 79 | `Fighter.MII_ENEMY_S` | `miienemys` | `mii_enemy_s` |
| 80 | `Fighter.MII_ENEMY_G` | `miienemyg` | `mii_enemy_g` |
| 81 | `Fighter.PIRANHA_PLANT` | `packun` | `piranha_plant`, `piranhaplant`, `plant` |
| 82 | `Fighter.JOKER` | `jack` | `joker` |
| 83 | `Fighter.HERO` | `brave` | `hero` |
| 84 | `Fighter.BANJO_AND_KAZOOIE` | `buddy` | `banjo_and_kazooie`, `banjoandkazooie`, `banjo` |
| 85 | `Fighter.TERRY` | `dolly` | `terry` |
| 86 | `Fighter.BYLETH` | `master` | `byleth` |
| 87 | `Fighter.MIN_MIN` | `tantan` | `min_min`, `minmin` |
| 88 | `Fighter.STEVE` | `pickel` | `steve` |
| 89 | `Fighter.SEPHIROTH` | `edge` | `sephiroth` |
| 90 | `Fighter.PYRA` | `eflame` | `pyra` |
| 91 | `Fighter.MYTHRA` | `elight` | `mythra` |
| 92 | `Fighter.KAZUYA` | `demon` | `kazuya` |
| 93 | `Fighter.SORA` | `trail` | `sora` |
| 114 | `Fighter.POKEMON_TRAINER` | `ptrainer` | `pokemon_trainer`, `pokemontrainer` |
| 117 | `Fighter.PYRA_MYTHRA` | `element` | `pyra_mythra`, `pyramythra`, `pythra`, `aegis` |
