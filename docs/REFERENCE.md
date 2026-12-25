# Stage, Fighter, and MatchConfig Reference

This document lists every stage name, stage form, fighter name/alias, and `MatchConfig` option accepted by `libultimate` and OpenSmash-Ultimate (`SSBU_DEBUG_MATCH`).

---

## Stages

`MatchConfig(stage=...)` accepts any `Stage` enum, verified alias, or raw SSBU `ui_stage_<name>` internal codename (case-insensitive; spaces and hyphens are normalized to underscores).

### Legal Stages (Verified Geometry & `player.offstage`)

These 5 stages have verified v13.0.5 stage IDs, ledge coordinates, blastzones, and platforms built into `libultimate.stages` (so `player.offstage`, `player.on_platform`, `state.stage_info`, and `distance_to_edge()` work automatically):

| Stage Enum | Internal Name (`ui_stage_*`) | Accepted Aliases | Raw Stage ID | Edges (`x`) | Blastzones (`L / R / T / B`) |
| :--- | :--- | :--- | :---: | :---: | :---: |
| `Stage.BATTLEFIELD` | `battle_field` | `battlefield` | `0x000` (0) | `±79.4` | `-240 / 240 / 192 / -140` |
| `Stage.SMALL_BATTLEFIELD` | `battle_field_s` | `small_battlefield`, `battle_field_small` | `0x15B` (347) | `±78.8` | `-240 / 240 / 180 / -140` |
| `Stage.FINAL_DESTINATION` | `end` | `final_destination`, `fd` | `0x003` (3) | `±79.1` | `-240 / 240 / 180 / -140` |
| `Stage.POKEMON_STADIUM_2` | `poke_stadium2` | `pokemon_stadium_2`, `ps2` | `0x06B` (107) | `±93.7` | `-250 / 250 / 180 / -125` |
| `Stage.SMASHVILLE` | `animal_village` | `smashville` | `0x05F` (95) | `±70.2` | `-229 / 230 / 190 / -115` |

### Other SSBU Stages

OpenSmash-Ultimate resolves `stage=<name>` by computing the Hash40 of `ui_stage_<name>`, so **any other Smash Ultimate stage works** if you pass its internal `ui_stage_*` name to `MatchConfig(stage=...)` — for example:

- `battle_field_l` (Big Battlefield)
- `animal_city` (Town and City)
- `poke_kalos` (Kalos Pokémon League)
- `yoshi_story` (Yoshi's Story)
- `fox_lylatcruise` (Lylat Cruise)
- `trail_castle` (Hollow Bastion)
- `mario_castle64` (Peach's Castle)
- `zelda_hyrule` (Hyrule Castle)

> **Note:** For stages outside the 5 verified legal stages above, `MatchConfig` passes the name straight through to OpenSmash, while `state.stage_info` returns `None` and `player.offstage` falls back to the raw IPC flag.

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
    p1="fox",
    p2="falco",
    stage="mario_castle64",
    form="omega",         # or ult.StageForm.OMEGA / "battlefield" / "bf"
)
```

---

## Music / BGM Selection

**Not currently supported by OpenSmash-Ultimate's `SSBU_DEBUG_MATCH`.**

OpenSmash's debug-match parser (`runtime/fight_test.h`) overrides fighters, costumes, player types, CPU levels, name tags, stage, form, hazards, items, stocks, time limit, and RNG seed — it does **not** have a `bgm=` parameter. Matches therefore play whichever track the stage / My Music settings select (or use `mute=True` / `SSBU_VOLUME=0` for silent headless runs).

---

## MatchConfig Options Summary

| `MatchConfig` Field | OpenSmash Key | Values / Notes |
| :--- | :--- | :--- |
| `p1`, `p2` | `p1=`, `p2=` | `Fighter` enum, integer fighter ID, friendly name, alias, or raw `ui_chara_*` codename |
| `p1_type`, `p2_type` | `p1type=`, `p2type=` | `"human"` (use for IPC-controlled bots or human players) or `"cpu"` |
| `cpu_level` | `cpu=` | `1`–`9` (default CPU level for any CPU port) |
| `p1_cpu_level`, `p2_cpu_level` | `cpu1=`, `cpu2=` | Optional per-port CPU level (`1`–`9`) |
| `p1_costume`, `p2_costume` | `c1=`, `c2=` | Costume / color slot `0`–`7` (`c00`–`c07`) |
| `stage` | `stage=` | `Stage` enum, alias, or any `ui_stage_*` name |
| `form` | `form=` | `"normal"`, `"battlefield"` (`"bf"`), or `"omega"` (`StageForm`) |
| `stocks` | `stock=` | Stock count (e.g. `3`) |
| `time_minutes` | `time=` | Match time limit in minutes (e.g. `7`) |
| `items` | `items=` | `False`/`"off"` (`0`), `"low"` (`1`), `True`/`"on"` (`2`), `"high"` (`3`), or `0`–`4` |
| `hazards` | `hazards=` | `False`/`"off"` or `True`/`"on"` |
| `p1_tag`, `p2_tag` | `tag1=`, `tag2=` | Save name-tag slot `1`–`60` (`0` = none) |
| `seed` | `seed=` | Deterministic RNG seed passed to OpenSmash |
| `extra` | `<k>=<v>` | Dict of any extra raw key/value pairs (e.g. `{"p3": "kirby", "c3": 2}`) |

---

## Fighters (All SSBU v13.0.5 Roster Entries)

`MatchConfig(p1=..., p2=...)` accepts any value from the **Fighter Enum**, **Internal Name**, or **Accepted Aliases** columns (case-insensitive; spaces, hyphens, and `.` are ignored — e.g. `"Dr. Mario"`, `"dr_mario"`, `"doc"`, and `"mariod"` all resolve to `mariod`). Any unrecognized non-empty string also passes through verbatim for custom/modded fighters.

| ID | `Fighter` Enum | Internal Name (`ui_chara_*`) | Accepted Aliases |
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
| 75 | `Fighter.POPO` | `popo` | `ice_climbers`, `ic` |
| 76 | `Fighter.NANA` | `nana` | — |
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
