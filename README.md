# TSMod: new recruits, cut battles, and a save editor for Triangle Strategy

TSMod is a mod for **Triangle Strategy** (PC / Steam, v1.1.0). It has 3 parts:

- **20 new recruits:** characters and bosses from the story become permanent members of your army.
- **9 cut-content battles:** the developers made these battles and then removed them. The mod puts them back, and you can play them.
- **A save editor:** you can change each value in a save. The editor gives each change a risk level: Safe, Risky, or Dangerous.

The [imgur album](https://imgur.com/a/MJwAZbd) shows screenshots of the new content.

## The recruits

These are the 20 recruits: Booker, Clarus, Dragan, Erika, Exharme, Gustadolph, Idore, Jerrom, Kamsell, Landroi, Lyla,
Patriatte, Plinius, Rufus, Silvio, Sorsley, Svarog, Sycras, Symon, and Thalas.

Each recruit uses the moves that the character has in the game. Each recruit also has new moves that are
correct for that character. The recruits get promotions with medals, as the primary characters do. Each recruit has a weapon, an upgrade tree, and a weapon
skill. Each recruit has its own battle sprites and menu sprites, which include sprites on a horse. The
[characters/](characters/README.md) page gives the classes, the moves, the weapon tree, and the stats of each recruit.

- **New Game:** you do not do a step. All 20 recruits come into your army immediately after the battle of Chapter 1
  (when Anna comes into your army). Their level is the level that the game gives to characters
  that come into your army in subsequent chapters.
- **A save that you started without the mod, or a New Game+ from that save:** the game makes character slots only at
  New Game. Thus, add the recruits 1 time with the save editor ("Add TSMod recruits").
  The recruits come into your army at the next story scene or at the next visit to the world map. Their level is the
  same level that a New Game gives to them.
- **Golden Route:** in Chapter 17, the army divides into 3 squads. At that time, the recruits go into the squads
  automatically. The save editor can move each recruit to a different squad.

## Cut-content battles

The game files contain 9 battles that the developers removed. You can play them from the **Story Battles** list.
Their titles have "(Cut Content)" at the start.

| Battle | Description |
|---|---|
| The Tourney Final | The last part of the tourney in Chapter 2. Serenoa and Roland battle against Maxwell and Julio for the title. |
| Roland's Defiance | A duel from Chapter 17. If the vote selects the plan of Benedict, Roland and Serenoa are the only 2 units in the duel. |
| Frederica's Defiance | The same duel, when the vote selects the plan of Roland. |
| Benedict's Defiance | The same duel, when the vote selects the plan of Frederica. |
| Routing the Roselle (Draft) | A draft of the battle against Jerrom on a previous map. It has rain, barricades, and Rufus on your side. |
| The Norzelia River (Test) | A test version of the battle on the ship of Avlora. The battle is almost the same, but a basic polygon staircase replaces the boarding mechanic. |
| Fighting Idore (Early) | A previous version of the battle at the waterfall. It has a different Hyzantine force, and Roselle fighters are also enemies. |
| Fighting Lyla (Early) | A previous version of the battle in the streets of Hyzante, with a different enemy force. |
| The Final Battle (Early) | A previous version of the last battle. Idore and the Hierophant are together in the audience hall, with Automatons around them. |

The list shows these battles from the start of the game. Thus, their titles can tell you parts of the story before
you see them. When you win one of these battles, you get its rewards. But you do not get a crown.
[CUT_CONTENT.md](CUT_CONTENT.md) tells you about the other cut content and the source of these battles.

## Save editor

The save editor is a program that operates independently of the game. You can use it with all Triangle Strategy
saves, with or without the mod. It operates on Windows and on Steam Deck / Linux (Desktop Mode). The editor uses
the data of the game to give each change a risk level: **Safe**, **Risky**, or **Dangerous**. Before the editor does a Dangerous change, it tells you to give approval.
Before each write, it makes a backup of the full save folder. The editor does not write while the game operates.

The editor has these tabs and functions:

- **Units:** change the level, the EXP, the stats, the class, and the weapon. Add moves to a unit, or remove moves
  from it. Use **Learn all qualifying moves**. Promote and demote a unit. Remove the purchase of weapon-tree nodes.
  Export a unit to a file, and import it into a different save. Copy a unit from a different save. Use **Recruit
  base-game characters** to put base-game characters into the party immediately. This function uses only the
  characters that you did not recruit in your game. They come into the party with the same procedure as the
  characters that come into the army in subsequent chapters.
- **Recruits:** add the TSMod recruits to a save, or remove them. Make a backup of a recruit, and restore it. Select
  the Golden Route squad of each recruit. Use **Scrub TSMod data** to remove all TSMod data from a save. Thus, you
  can go back to the game without the mod. At this time, no test in the game shows that this function is correct.
- **Items and shop:** change the quantities of items, materials, medals, and accessories. Set the shop stock, or
  restock all items that are sold out.
- **Quietus and unlocks:** Quietus orders, mental mock battles, and character-story episodes.
- **Story:** go back to a story point with a world-map marker. Select it from a tree of all chapters. You can also
  go forward (experimental). The editor then plays the branches and the party
  changes again in sequence.
- **Overview:** gold, the Scales of Conviction, script variables, story flags, and a Fast Chapter 1 battle switch.
- **Issues:** a report of the problems in the full save, with a 1-click repair for frequent problems.
- **Backups, Compare, Undo:** restore a backup. Compare the save with a different slot or a backup. Undo and redo
  changes.
- **Export crash logs:** the editor puts the crash reports of the game into 1 zip file. It removes your machine IDs
  and your user name from the reports.

[tools/saveeditor/README.md](tools/saveeditor/README.md) gives the setup and more information.

## Install

To install the mod, do these steps:

1. Download the latest `TSMod_v*.zip` from the [Releases](../../releases) page, and unzip it.
2. Close the game.
3. In Steam, right-click Triangle Strategy → Manage → Browse local files.
4. Open `TRIANGLE_STRATEGY\Content\Paks`.
5. Copy `TSMod_P.pak` into that folder, adjacent to `TRIANGLE_STRATEGY-WindowsNoEditor.pak`. Do not change the name.
6. Put the `SaveEditor` folder in a location that you select.
7. Start the editor:
   - On Windows, double-click `TSMod Save Editor.bat`. Python 3.11 or newer is necessary. If Python is not installed,
     the editor can install it for you.
   - On Steam Deck / Linux, double-click `TSMod Save Editor.sh`. As an alternative, run `sh "TSMod Save Editor.sh"`
     in a terminal.

**Steam Deck:** [STEAM_DECK.md](STEAM_DECK.md) gives a procedure with all the steps.

**Make a backup of your saves first** (`Documents\My Games\TRIANGLE_STRATEGY\Steam\<id>\SaveGames`).

**Turn off Steam Cloud for Triangle Strategy before you change saves** (right-click the game → Properties →
General → Steam Cloud). If Steam Cloud is on, Steam can replace a new save from the editor with a previous copy from the
cloud. Steam can also upload a save with mod data. Then the pak is necessary on each PC where you play.

## Important information

- The mod operates only with the current Steam version of the game (v1.1.0). The mod does not operate with previous versions of the game.
- Install only 1 TSMod pak at a time. Do not change the name of the pak. The `_P` suffix causes the game to load it
  as a patch.
- A save with the recruits loads only when the pak is installed. Do not remove the pak while you play such a save.
- To remove the mod, delete `TSMod_P.pak`. Then play saves that you made before you installed the mod, or play a
  backup.
- The weapon trees of the recruits cost only gold, because the Materials screen of the game has space for only a
  set number of characters.
- The roster and the smithy lists show Exharme and Clarus on foot. In battle and in the menus that show information about a unit, they are
  on a horse.
- **Crash reports:** in the save editor, click **Export crash logs…** on the Overview tab. Attach the zip file to
  your report.

## For modders

These documents give information for modders:

- [SYSTEMS.md](SYSTEMS.md): how the battle data, the AI, the sprites, the maps, and the scripts of the game operate
  together. It also tells you which parts you can change with a mod.
- [SAVE_FORMAT.md](SAVE_FORMAT.md): the format of the save file (encryption, unit records, lists of learned moves,
  weapon purchases).
- [CUT_CONTENT.md](CUT_CONTENT.md): the cut content and the content that the game does not use (battles,
  scenes, moves, the debug menu).

Each claim in these documents has a tag:

- **[tested]**: a test in the game shows it.
- **[read]**: the data or the scripts of the game show it.
- **[community]**: other modders gave a report about it.
- **[inferred]**: the author used other facts to find it. No test shows it.

## Building from source

The repository contains the mod sources and the tools that build them (`tools/`). The mod sources (`mods/`) are data
changes in JSON and Lua hooks. The build reads the data tables and the scripts from the game that you installed.

The repository also contains some changed game assets, because the build puts them into the pak without changes:

- The 6 levels of the cut battles (`mods/cut_battles/maps/out/`).
- The trap actor of Dragan, and its actor table (`mods/dragan_trap/src/`).

The repository also contains the Lua XOR key of the game (`lub_key.bin`). The tools use this key to decrypt the scripts
and to encrypt them again.

You must have these items to build the mod:

- Python 3.11 or newer, with `pycryptodome`.
- [repak](https://github.com/trumank/repak) as `tools/repak/repak.exe`.
- A Lua 5.1 compiler as `tools/lua51/luac5.1.exe`.
- A Java runtime (Java 8 or newer, for example Eclipse Temurin). [unluac](https://sourceforge.net/projects/unluac/)
  is a Java program. Thus, you must have Java to decompile the scripts.
- The Lua scripts of the game, in the 3 types that the build uses:
  1. Extract the scripts from the game pak into `extracted_lub/`. They stay encrypted.
     Use `python tools/tspak.py extract <game pak> extracted_lub LuaScriptBin`.
  2. Decrypt each script into `decrypted_lub/` with `python tools/lubcrypt.py dec <in.lub> <out.luac>`. This tool uses
     the 256-byte XOR key `lub_key.bin` in the root of the repository.
  3. Decompile the decrypted scripts with unluac into `decompiled/`. Keep the folder structure below
     `LuaScriptBin/Src/`. Run unluac with Java for each file: `java -jar unluac.jar <file.luac> > <file.lua>`.
     The build adds the Lua hooks to the end of these sources.
- The data tables of the game as JSON (`python tools/dump_tables.py`, into `data/tables/`). They are necessary only when
  you make a recruit again with `tools/gen_recruit.py`.

If the game is not in a standard Steam folder, set `TS_PAKS_DIR` to its `Content\Paks` folder.

These commands build the full release pak. Use them in bash or Git Bash. `build_mod.py` does not expand the
`recruit_*_full` pattern. Thus, in cmd or PowerShell, write the 20 `mods/recruit_<name>_full` folders as a replacement for
the pattern.

```
python tools/build_mod.py mods/recruit_*_full mods/join_release mods/ch17g_split mods/dragan_trap mods/landroi_heroic_end mods/b2_hooks mods/c_hooks mods/d_hooks mods/cut_battles mods/npc_prohibit mods/fast_ch1 mods/unlock_repair mods/release_log mods/deploy_fix --name TSMod --out build
python tools/verify_stage.py build
```

## Tests

To run the unit tests, use `python -m pytest` in the root of the repository. For these tests, `pytest` is necessary.

- The save tests use the 2 saves in `tests/fixtures/saves/`. They also use the copies of your saves in `tests/saves/`.
  [tests/saves/README.md](tests/saves/README.md) tells you how to add copies.
- To use a different save folder, set `TSMOD_TEST_SAVES` to that folder. If the folder is not there, the save tests give
  a failure.
- The game-data tests read the game paks from `TSMOD_EDITOR_PAKS` or from the game that you installed. Without the
  game, these tests do not run (for example, in CI).
- For the Lua tests, Lua 5.1 is necessary. Put it in `tools/lua51/` or on the `PATH`, or set `TSMOD_LUA51`.
- [tests/TEST_PLAN.md](tests/TEST_PLAN.md) gives the test plan.
- GitHub Actions runs the tests on each push to `main` and on each pull request (`.github/workflows/tests.yml`).

## License

The code and the data changes of the mod have the MIT license ([LICENSE](LICENSE)). Triangle Strategy and its assets
are the property of Square Enix.

## Credits

Thank you to the Triangle Strategy modding community for the work that this mod uses. Thank you also to the authors
of [repak](https://github.com/trumank/repak), [UAssetGUI](https://github.com/atenfyr/UAssetGUI), and unluac.
Triangle Strategy is © Square Enix. This mod is an unofficial fan project. It has no connection to Square Enix, and
it does not have the approval of Square Enix.

---
<sub>The author used AI (Claude, by Anthropic) for research, tools, and code. The author made the decisions about the mod
and did the tests in the game.</sub>
