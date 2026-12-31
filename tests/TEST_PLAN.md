# Test plan: save editor, Lua hooks, and build tools

This plan gives the unit tests of the save editor (`tools/saveeditor`) and the stub tests of the Lua hooks (`mods/dragan_trap`, `mods/landroi_heroic_end`, `mods/d_hooks`, and `mods/b2_hooks`), and the tests of the build tools. The method comes from Bill Laboon, "A Friendly Introduction to Software Testing" (chapters 4, 6, 13, and 14):

- Each function has equivalence classes. The tests use the boundary values on the 2 sides of each limit, and 1 middle value of each class.
- The tests include usual conditions, edge conditions, and corner conditions. They include conditions that are satisfactory and conditions that are not satisfactory.
- Each test has no connection to the other tests. Each test gets a copy of the data, and the sequence of the tests is not important.
- Test doubles replace the external parts: stubs give set values, mocks record calls, and fakes give a simple version of an object.
- Each test examines 1 behavior. The docstring or comment of each test starts with its test ID.
- If its repair is removed, each regression test must give an unsatisfactory result. The mutation tests and the copies of the code without the repairs show this.

## Run the tests

To run all tests, do these steps:

1. Install Python 3.11 or a subsequent version, and `pytest`.
2. Optional: copy your saves into `tests/saves/`. The tests also read the 2 saves in `tests/fixtures/saves/`. The file `tests/saves/README.md` tells where the game keeps the saves. To use a different folder, set `TSMOD_TEST_SAVES`.
3. In the root folder of the repository, type `python -m pytest`.

The tests use these markers:

| Marker | The test must have | If it is not available |
|---|---|---|
| `saves` | Saves in `TSMOD_TEST_SAVES`. If that variable has no value, saves in `tests/saves/` and `tests/fixtures/saves/`. | The test does not run. If `TSMOD_TEST_SAVES` gives a folder that is not there, each save test gives a test error. |
| `gamedata` | The game pak, from `TSMOD_EDITOR_PAKS` or the installed game. | The test does not run. |
| `lua` | Lua 5.1 in `tools/lua51/` or in `TSMOD_LUA51`. The values `none`, `off`, and an empty value stop the Lua tests. | The test does not run. If `TSMOD_LUA51` gives a path with no file, each Lua test gives a test error. |
| Tk (not a marker) | A Tk display for the App tests. | The test does not run. If `TSMOD_REQUIRE_TK` has a value (not empty and not `0`), each App test gives a test error. CI sets `TSMOD_REQUIRE_TK=1`. |

Before a change, the tests write a copy of each save to a temporary folder. The tests do not write to the save folder. Only the 2 saves in `tests/fixtures/saves/` are in git.

## Defects

The tests found 5 defects. The code has the repairs of all 5 defects.

If a test finds a new defect, give the test the `xfail(strict=True)` mark until a repair is in the code. Then the test shows `XPASS` and gives an unsatisfactory result. Thus, you must remove the mark after the repair.

| ID | Defect | Repair location | Tests |
|---|---|---|---|
| DEFECT-LUA-1 | An error in the status read removed the Sticky Charge mark immediately. The error count did not increase. | `mods/dragan_trap/src/battlebase_append.lua`, `tsmod_sc_read` | LUA-DT-35, LUA-DT-44, LUA-DT-45, LUA-DT-47 |
| DEFECT-SE-2 | When the backup gave an error, `write` left the `.tsmod_tmp` file in the save folder. | `tools/saveeditor/safety.py`, `write` | SE-SAFE-27 |
| DEFECT-SE-3 | `restore` took the hash from the backup file, not from the manifest. Thus, a damaged backup replaced the save with no error. | `tools/saveeditor/safety.py`, `restore` and `manifest_hash` | SE-SAFE-30, SE-SAFE-31 |
| DEFECT-SE-1 | A file that was not a GVAS file gave `AssertionError`, not `ParseError`. | `tools/tssave.py`, `parse`, and `tools/saveeditor/model.py`, `Save` | SE-MODEL-34 |
| DEFECT-SE-4 | With `python -O`, Python removed the `assert` and its read of 4 bytes. Thus, no save opened. | `tools/tssave.py`, `parse` | SE-MODEL-54 |

A review of the save tools on 2026-12-31 found these defects. The code has the repairs.

| ID | Defect | Repair location | Tests |
|---|---|---|---|
| DEFECT-SE-5 | A script-variable value that looks like the count of a shorter table (`SCENARIO_ANCHOR` 21 in a `0x39` save) hid the variables before it. | `tools/saveeditor/model.py`, `_find_sysvars` | SE-MODEL-55, SE-MODEL-56 |
| DEFECT-SE-6 | A slot with a unit value that is not in the limits gave `SystemExit`. Thus, the editor stopped. | `tools/saveeditor/model.py`, `reparse` | SE-MODEL-57, SE-APP-16 |
| DEFECT-SE-7 | Write to slot replaced a newer game save with the save that was opened before it, and did not tell the user. | `tools/saveeditor/safety.py`, `slot_change` and `write`, and `app.py`, `write_slot` | SE-SAFE-35, SE-APP-14 |
| DEFECT-SE-8 | Write to slot changed backups and files that are not slots. A backup of a different folder had all its files. | `tools/saveeditor/safety.py`, `write_refusal` and `backup` | SE-SAFE-39, SE-SAFE-40, SE-SAFE-41, SE-APP-15 |
| DEFECT-SE-9 | 1 damaged `manifest.json` stopped the open, write, and restore of all saves. | `tools/saveeditor/safety.py`, `list_backups` and `backup` | SE-SAFE-42, SE-SAFE-43 |
| DEFECT-SE-10 | When `tasklist` gave an error code, the editor showed the game as closed. | `tools/saveeditor/safety.py`, `tasklist_running` | SE-SAFE-44 |
| DEFECT-SE-11 | Learn with an empty box made the learned list unreadable. | `tools/tsunits.py`, `check_ability_id`, and `app.py`, `learn` | SE-MODEL-58, SE-APP-17 |
| DEFECT-SE-12 | An item in an incorrect category was Safe. | `tools/saveeditor/checks.py`, `item_map_status` | SE-CHECK-19, SE-APP-18 |
| DEFECT-SE-13 | Compare showed no difference for the squad, the party state, the dialogue choices, the story chart, and a double shop row. | `tools/saveeditor/features.py`, `compare` | SE-FEAT-2, SE-FEAT-3, SE-FEAT-4, SE-FEAT-5, SE-FEAT-6 |
| DEFECT-SE-14 | `tsunits` and `tsshop` could replace their input before the check of the new file. | `tools/tssave.py`, `checked_out` | SE-TOOL-1, SE-TOOL-2, SE-TOOL-3 |
| DEFECT-SE-15 | `tsshop` changed the inventory, not the shop, when the player had the medal. | `tools/tsshop.py`, `table` | SE-TOOL-5, SE-TOOL-6 |
| DEFECT-SE-16 | A backup that stopped (a full disk) stayed on the disk. The Backups tab did not show it, and `prune` did not delete it. | `tools/saveeditor/safety.py`, `backup` | SE-SAFE-29, SE-SAFE-43, SE-SAFE-45 |
| DEFECT-SE-17 | Copy to slot and Compare showed the open slot as a different slot if its path had a different spelling. | `tools/saveeditor/safety.py`, `other_slots` | SE-SAFE-46, SE-APP-19 |
| DEFECT-SE-18 | `tssave` `encrypt` and `decrypt` could replace their input, and `encrypt` accepted a plaintext that was cut or incorrect. | `tools/tssave.py`, `check_plain` and the 2 commands | SE-TOOL-8, SE-TOOL-9 |
| DEFECT-SE-19 | A negative stat of the last unit moved the end of the unit array. Thus, the editor showed and changed incorrect gold. | `tools/tsunits.py`, `unit_array`, and `tools/saveeditor/checks.py`, `stat_status` | SE-MODEL-60, SE-CHECK-5 |
| DEFECT-SE-20 | "Save copy as…" could write in the backup folder. Later, `prune` deleted the copy with the old backup. | `tools/saveeditor/app.py`, `save_copy` | SE-APP-20 |

# Part 1: save editor

### Requirements

The requirements come from the code, the docstrings, and the README of the save editor. Each line is 1 requirement.

- **REQ-SE-1**: The reader reads little-endian int32, u8, u16, u64, and f32 values. A read after the end gives `ParseError`.
- **REQ-SE-2**: A bool field accepts only 0 and 1. Each other value gives `ParseError`.
- **REQ-SE-3**: An FString with length 0 is empty. A positive length is Latin-1 with a NUL, a negative length is UTF-16LE. A length above 0x10000 or a missing NUL gives `ParseError`.
- **REQ-SE-4**: A count must be from 0 to its limit. Other counts give `ParseError`.
- **REQ-SE-5**: `fstring()` encodes text that the reader reads back without change. ASCII text gets a positive length.
- **REQ-SE-6**: The part walk reads the 2 added location fields and the 2 added maps only when the version is more than 0x38.
- **REQ-SE-7**: A game save of version 0x34 or 0x39 opens. An encode without changes gives the same bytes.
- **REQ-SE-8**: Each change writes new bytes into `s1` and parses `s1` again. Then the save is dirty and has 1 more history line. If the new parse is not satisfactory, the change gives `ParseError` and adds no dirty flag and no history line. `set_map_value` (new key), `remove_map_entry`, and `insert_unit_record` change `s1` before the reparse. When the reparse is not satisfactory, the new bytes stay, and `App.edit` gives back the save.
- **REQ-SE-9**: Undo and redo give back `s1`, the header, the history, and the dirty flag. A new checkpoint removes the redo steps. The undo list keeps the last 50 steps.
- **REQ-SE-10**: A damaged file, or a file that is not a game save, gives `ParseError`.
- **REQ-SE-11**: `worldmap_location` gives the full template for a version above 0x38. For 0x38 and lower, it gives the template without the 5 bytes of the bool and the byte.
- **REQ-SE-12**: `set_position` writes the location data of the version of the save, sets `SCENARIO_ANCHOR`, sets dirty, and adds a history line. The result parses again. A point without a map marker gives `ValueError` and changes nothing.
- **REQ-SE-13**: `recruit_now` puts only never-joined units in the party, sets dirty, and adds 1 history line. When it has nothing to do, it returns [] and changes nothing.
- **REQ-SE-14**: The story helpers (`part_key`, `roman_chapter`, `is_target`, and `describe`) give correct results at the ends of their ranges.
- **REQ-SE-15**: A backup makes a copy of each file of the save folder (REQ-SE-45 gives the rule for other folders) and writes the SHA-256 of each file in a manifest. Each backup has its own folder. A pinned backup has -pin in its name.
- **REQ-SE-16**: `prune` keeps the newest `KEEP_BACKUPS` unpinned backups. It does not delete a pinned backup or the backup in `keep`.
- **REQ-SE-17**: Slot 1 (`SaveData_0`) is locked by its name. A byte copy of the save with protection is locked if its name is not a slot name. The other slots are not locked.
- **REQ-SE-18**: `game_running` is `True` when the game process is found or when the check is not satisfactory. It ignores the process of the editor.
- **REQ-SE-19**: Restore stops when the game runs or when the target is locked. Before it replaces the file, it makes a backup. The unlock is for 1 restore only.
- **REQ-SE-20**: Write stops when the game runs or when the target is locked. It parses the new bytes before the backup, makes the backup before the replace, and then does a check of the file.
- **REQ-SE-21**: `is_game_save_location` is `True` for a game save file name and for a path in a SaveGames folder of the game.
- **REQ-SE-22**: The value ratings (gold, level, EXP, count, stat, and flag) give Safe, Risky, or Dangerous at the documented limits.
- **REQ-SE-23**: The id ratings give Safe for a table id and Risky for a known vanilla orphan. They give Dangerous for an unknown id. `worst()` gives the status with the most danger. `new_findings()` gives only the new results. `report()` puts the results with the most danger first.
- **REQ-SE-24**: `App.edit` with no open save sets a status text and returns `False`.
- **REQ-SE-25**: `App.edit` adds an undo step only when the change function changes the save. A change function without a change keeps the redo steps.
- **REQ-SE-26**: When the change function is not satisfactory (an exception or `SystemExit`), `App.edit` gives back the save as it was and shows an error. This is also correct when the change function changes `s1` before the reparse.
- **REQ-SE-27**: A Dangerous change shows a question first. If the answer is No, nothing changes.
- **REQ-SE-28**: A restore of the open file opens the file again. A restore that does not change the file keeps the open save and its changes.
- **REQ-SE-29**: When the file does not open after a restore, the App has no save, the tabs are empty, and no action handler gives an error. The selections of the unit, flag, item, variable, order, and issue trees are empty.
- **REQ-SE-30**: Before `restore` makes a backup or writes a file, it compares the SHA-256 of the backup file with the hash in the manifest. If the hashes do not agree, or the manifest has no hash for the file, `restore` gives `IOError` and changes nothing. A file that is not in the backup gives `FileNotFoundError` and changes nothing. After each call, the unlock is off.
- **REQ-SE-31**: If an error occurs after `write` writes the temp file and before the replace, `write` removes the temp file. If the hash of the file after the replace is not the hash of the new bytes, `write` gives `IOError`. Then the backup has the initial bytes.
- **REQ-SE-32**: `backup` gives `IOError` when a copy does not agree with its source.
- **REQ-SE-33**: `pin` adds `-pin` to the folder name of an unpinned backup. For a pinned backup, it changes nothing.
- **REQ-SE-34**: `set_unit_stat` writes int stats as int32 and `speed_f` and `tp_turn_f` as float32. `set_unit_squad` accepts 0 to 3 and gives an error for other values. `add_learned` adds a move at the end of the list. `remove_learned` does not remove the last learned move. These functions do not accept a move that the unit has (add) or does not have (remove).
- **REQ-SE-35**: `remove_unit_record`, `set_flag`, and `set_sysvar` (also with a string value of a different length) give a save that parses again. `verify` gives `True` for a correct save and `ParseError` when the encrypted bytes do not decrypt.
- **REQ-SE-36**: `_find_sysvars` accepts a table with a count from 10 to 500.
- **REQ-SE-37**: `ability_status` gives Safe for a move of the class or weapon kit, Risky for a different known move, and Dangerous for an unknown id. `report` gives a Risky result for more than `SHOWN_LEARNED` learned moves. It gives a Dangerous result when `SCENARIO_ANCHOR` is missing or is not an index of the story points.
- **REQ-SE-38**: `warp_plan` and `forward_plan` change nothing. `warp_plan` gives the direction and the status of a warp. `forward_plan` gives the path from the current point to the target. `forward_jump` moves the save to the target, and the result parses again. A point that is not a marker gives `ValueError`.
- **REQ-SE-39**: `point_kind`, `chapter_no`, and `recommended_level` give the documented results for each type of point.
- **REQ-SE-40**: `tssave.parse` reads the header fields after the 4 bytes `GVAS`, also with `python -O` (DEFECT-SE-4).
- **REQ-SE-41**: "Add TSMod recruits" writes correct unit records on version `0x34` saves and on version `0x39` saves. The file parses again with the same records.
- **REQ-SE-42**: A value in the script-variable table does not hide the variables before it.
- **REQ-SE-43**: A unit array that `tsunits` cannot read gives `ParseError`, not `SystemExit`. The slot list, "Add unit from another save", and Compare then continue.
- **REQ-SE-44**: If the slot is not the file that was opened, `write_slot` shows the 2 saves and asks before the write. The replaced save goes into a pinned backup. If the slot changes after the question, `write` replaces nothing.
- **REQ-SE-45**: `write_slot` writes only to slot files. No function writes into the backup folder. From a folder that is not a `SaveGames` folder of the game, a backup has only the `.sav` files.
- **REQ-SE-46**: A damaged manifest does not stop `list_backups`, `backup`, or `prune`. `prune` does not delete that backup. A stopped `backup` leaves no folder.
- **REQ-SE-47**: `tasklist_running` gives `False` only for a correct process list without the game.
- **REQ-SE-48**: `add_learned` accepts only ids that the learned list can give back. Learn with an empty box does nothing.
- **REQ-SE-49**: An item that is not in the tables of the category is Dangerous, unless the category has it. A new category clears the box.
- **REQ-SE-50**: `compare` gives a row for each difference in the squad, party state, dialogue choices, story chart, and each shop row. If only other bytes of `s1` are different, it gives 1 `Raw` row.
- **REQ-SE-51**: A command of `tssave`, `tsunits`, or `tsshop` that writes a file does not accept an input as its output. The output changes only after the checks. `set_level` accepts 1 to 99. `tssave encrypt` accepts only a full plaintext of the same kind as the template.
- **REQ-SE-52**: `tsshop.table` gives the stock table, not the inventory. If there is no table with 20 or more rows, it stops.
- **REQ-SE-53**: Copy to slot and Compare do not show the open slot, for each spelling of its path.
- **REQ-SE-54**: A negative stat of a unit does not change the end of the unit array. A negative stat is Dangerous.

### Equivalence classes and boundary values

This section gives the classes of each function that the tests examine. For each class, the tests use the boundary values on the 2 sides and 1 middle value. The method comes from Laboon, chapters 4, 6, 13, and 14.

| Function | Classes | Boundary and middle values |
|---|---|---|
| `R.i32`, `R.u8`, `R.u16`, `R.u64`, `R.f32` | Sufficient bytes. Not sufficient bytes. | 4 of 4 bytes (correct). 3 bytes and 0 bytes (bad). The `end` limit 6 in a buffer of 8. |
| `R.boolean` | 0 and 1 (correct). Below 0. Above 1. | -1, 0, 1, 2. Middle bad value 26 (the value of the 0x34 error). The largest int32. |
| `R.fstr` | Length 0. Positive length (Latin-1). Negative length (UTF-16). Length above 0x10000. No NUL. | 0. 0x10000 (correct). 0x10001 and -0x10001 (bad). Length 3 with no NUL. |
| `R.fstr` (negative length) | -0x10000 (correct). Below -0x10000 (bad). | -0x10000, -0x10001. |
| `R.count` | From 0 to the limit. Below 0. Above the limit. | -1, 0, limit, limit + 1. |
| `fstring` | Empty text. ASCII text. Latin-1 text. Text that is not in Latin-1. | `''`, `ITEM_POTION`, `Zoë`, `Ä€`. |
| `_skip_parts_before_units` | Version 0x38 and lower (previous layout). Version 0x39 and higher (new layout). Version and layout do not agree. | 0x34 (middle), 0x38, 0x39, 0x40 (middle). 0x38 with the new layout. 0x39 with the previous layout. |
| `_find_sysvars` | Count from 10 to 500. Below 10. Above 500. | 9, 10, 500, 501. |
| `Save.checkpoint` | Less than 50 steps. 50 steps. More than 50 steps. | 49, 50, 51. |
| `Save.splice` | The new parse is satisfactory. The new parse is not satisfactory. | 1 synthetic test for each class. |
| `set_unit_squad` | 0 to 3. Above 3. Below 0. No squad byte. | 0, 3, 4, -1. Current byte 4. |
| `remove_learned` | 2 or more moves. 1 move. A move that the unit does not have. | 2, 1. |
| `Save` (game files) | Version 0x34. Version 0x39. Damaged blob. Not a GVAS file. | 1 save of each version. 1 inverted byte. An empty file and text bytes. |
| `worldmap_location` | Version 0x38 and lower. Version 0x39 and higher. | 0x34, 0x38, 0x39, 0x40. |
| `is_target` | Below 1. From 1 to the last index. At or above the number of story points. | -1, 0, the number of story points. |
| `is_target` (top end) | Last index. First index after the list. | The last index, the number of story points. |
| `roman_chapter` | A Roman number. No number. No text. | I (the smallest), IV (subtraction), XVIII, `Prologue`, `''`, None. |
| `recruit_now` | Never-joined unit (party value 0). Unit in the party (1). Unit that left (2). No units. Unknown unit. | Party values 0, 1, 2. An empty list. `UNIT_MASTER_CH_P099`. |
| `recruit_candidates` | Playable unit with party value 0. Other party values. Other unit types. | `P013` (0), `P014` (1), `P015` (2), an enemy unit, `P100`. |
| `Safety.prune` | Unpinned backups at the limit. Above the limit. Pinned backups. The `keep` backup. | `KEEP_BACKUPS` = 2 with 1, 2, and 3 backups. `KEEP_BACKUPS` = 1 with `keep` = the oldest. |
| `Safety.is_locked` | Slot 1 name. Other slot names. Other names with the bytes of the save with protection. Other names with other bytes. Missing file. | `SaveData_0`, `SaveData_1`, `SaveData_9`. `backup.sav` with the hash of the save with protection. `x.sav` with other bytes and with no file. |
| `game_running` | Game found. Game not found. Check not satisfactory. Process of the editor. | `tasklist` and `/proc` lists with and without the game. A name with the game text but without `.EXE`. A missing `/proc`. The pid of the editor. |
| `Safety.restore` and `Safety.write` | Game closed and not locked. The game runs. Locked without unlock. Locked with unlock. Bytes that do not parse. | 1 test for each class. |
| `Safety.restore` (backup check) | Hash agrees. Hash does not agree. No hash. No file in the backup. | 1 test for each class. |
| `Safety.write` (errors) | Backup error. Hash after the replace does not agree. | 1 test for each class. |
| `gold_status` | Below 0 (Dangerous). 0 to 9,999,999 (Safe). Above (Risky). | -1, 0, 5000, 9999999, 10000000, 2^31-1. |
| `level_status` | Below 1. 1 to 50. 51 to 99. Above 99. | 0, 1, 25, 50, 51, 99, 100. |
| `exp_status` | Below 0. 0 to 99. Above 99. | -1, 0, 50, 99, 100. |
| `count_status` | Below 0. 0 to 99. Above 99. | -1, 0, 99, 100. |
| `stat_status` | `hp`: 1 to 9999. `move_x100`: 100 to 1500. A stat without a limit. No value. Level. | 0, 1, 9999, 10000. 99, 100, 1500, 1501. |
| `flag_status` | 0 and 1. Other values. | -1, 0, 1, 2. |
| `worst` | Empty list. 1 item. More items. | `[]`, `[SAFE]`, 2 items, 3 items in mixed order. |
| `report` (learned moves) | 7 or less. More than 7. | 7, 8. |
| `report` (`SCENARIO_ANCHOR`) | In the range. Below. Above. Missing. | -1, 0, the last index, the number of story points. |
| `App.edit` | No save. Change. No change. Unsatisfactory function (exception). Unsatisfactory function (`SystemExit`). Dangerous with No. | 1 test for each class. No change with and without redo steps. |
| `App.restore` | Open file, file changed. Open file, file not changed. The open after the restore is not satisfactory. | 1 test for each class. |
| `App.write_slot` | Slot not changed. Slot changed, with No and Yes. A backup. A file that is not a slot. | 1 test for each class. |
| `tasklist_running` | Correct list with and without the game. Error code. No process rows. | Exit codes 0 and 1. An empty output, no output, and an information line. |
| `item_map_status` | Item of the category. Item of another category, new and there already. Table not loaded. | 1 test for each class. |
| `check_ability_id` | 1 to 63 characters after the prefix. 0. More than 63. Other text. | 0, 1, 63, 64. A space and a different prefix. |
| `tsunits.set_level` | 1 to 99. Below. Above. | 0, 1, 99, 100. |

### Test doubles

These test doubles replace the external systems:

- Stubs: the process check (`safety.game_running`, `subprocess.run`), the message boxes, the pick dialog, `find_save_dirs`, and the background load of the game tables.
- Fakes: `FakeSave` (a save with 20-byte unit records), `FakeTables` (a set of ids that does not change), a fake `/proc` folder, fake backup folders, and a fake save with an `encoded()` that always gives the same bytes.
- No mocks are necessary. The tests examine the results and the recorded calls of the stubs.

### Test data and independence

- The game saves come from the folder in `TSMOD_TEST_SAVES`. If that variable has no value, they come from `tests/saves/` and from the 2 saves in `tests/fixtures/saves/`. A session fixture reads each file 1 time. It gets the version from the decrypted header, not from the file name. Each test writes a copy to its `tmp_path`. No test writes to the folder of the user.
- If the folder in `TSMOD_TEST_SAVES` has save files (not SystemData), but no file gives a version, the catalog fixture gives a failure, not a skip. A skip in this condition can hide a defect in the decrypt.
- If `TSMOD_TEST_SAVES` gives a folder that is not there, the catalog fixture gives a failure, not a skip. The value is incorrect, and a skip can hide that error. An empty value uses the default folders.
- If 2 save folders have a file with the same bytes, the catalog keeps 1 copy. The fixture compares the SHA-256 values of the files.
- Slot 1 (`SaveData_0`) is not in the catalog. The safety code locks it.
- The App tests use 1 hidden Tk root for each module. Each test makes a new App on it. The teardown removes the widgets and the pending callbacks. A new `tk.Tk()` for each test sometimes gave errors on Windows.
- If Tk has no display, the App tests do not run. If `TSMOD_REQUIRE_TK` has a value (not empty and not `0`), the Tk root fixture gives a failure, not a skip. Thus, CI cannot skip the App tests when its display setup has a defect.
- The tests are satisfactory in the usual order and in the opposite order.

### Tests

This table shows each test. The marker column shows what the test must have. A test without a marker uses only synthetic data and always runs. "Tk" means that the test must have a Tk display.

| ID | Summary | Preconditions | Input | Expected | Requirements | Marker |
|---|---|---|---|---|---|---|
| SE-MODEL-1 | `R.i32` reads a little-endian int32 and moves the position by 4. (`test_reader_i32_reads_little_endian_and_advances`) | none | the bytes of -2 and 0x01020304 | -2, then 0x01020304, and the position is 8 | REQ-SE-1 | None |
| SE-MODEL-2 | `R.u8`, `R.u16`, `R.u64`, and `R.f32` read the value at the position. (`test_reader_scalar_reads_value`) | none | the bytes of 1 value of each type, and no more bytes (the largest u8, a u64 above 2^63) | The value. The position is at the end of the bytes | REQ-SE-1 | None |
| SE-MODEL-3 | a read that uses all the remaining bytes succeeds (boundary: 0 bytes left after it). (`test_reader_need_exact_remaining_bytes_succeeds`) | none | 4 bytes, `R.i32` | the value 7, and no error | REQ-SE-1 | None |
| SE-MODEL-4 | a read after the end gives `ParseError` (boundary: 1 byte less than necessary, and no bytes). (`test_reader_i32_past_end_raises_parse_error`) | none | 0 bytes and 3 bytes, `R.i32` | `ParseError` with `'read past end'` | REQ-SE-1 | None |
| SE-MODEL-5 | the end argument limits the reads, also when the buffer has more bytes. (`test_reader_end_limit_is_respected`) | none | 8 bytes, `end=6`, 2 reads of int32 | the first read succeeds, the second gives `ParseError` | REQ-SE-1 | None |
| SE-MODEL-6 | `R.boolean` returns 0 and 1 (the 2 values of the correct class). (`test_reader_boolean_valid_value_returned`) | none | int32 0 and int32 1 | the same value | REQ-SE-2 | None |
| SE-MODEL-7 | `R.boolean` gives `ParseError` for each value that is not 0 or 1. (`test_reader_boolean_other_value_raises_parse_error`) | none | -1 and 2 (the boundaries next to the correct class), 26 (the value of the 0x34 defect), and the largest int32 | `ParseError` with `'bad bool'` and the position `s1+0x0` | REQ-SE-2 | None |
| SE-MODEL-8 | an FString with length 0 is the empty string. (`test_reader_fstr_zero_length_is_empty`) | none | int32 0 | `''` and the position is 4 | REQ-SE-3 | None |
| SE-MODEL-9 | `R.fstr` decodes a positive length as Latin-1 and a negative length as UTF-16LE. (`test_reader_fstr_ascii_and_utf16_decoded`) | none | `'ABC'` (length 4 with NUL), then `'Ä€'` (length -3 with NUL) | `'ABC'`, then `'Ä€'`, and the position is at the end of the bytes | REQ-SE-3 | None |
| SE-MODEL-10 | an FString with the largest length (0x10000) is accepted (boundary, correct side). (`test_reader_fstr_max_length_accepted`) | none | length 0x10000, 0xFFFF letters `'A'`, NUL | a string of 0xFFFF letters | REQ-SE-3 | None |
| SE-MODEL-11 | an FString length above 0x10000 (positive or negative) gives `ParseError` (boundary, bad side). (`test_reader_fstr_length_above_limit_raises`) | none | the length field 0x10001 and -0x10001 | `ParseError` with `'bad string length'` | REQ-SE-3 | None |
| SE-MODEL-12 | a positive-length FString that does not have a NUL at the end gives `ParseError`. (`test_reader_fstr_without_nul_raises`) | none | length 3, bytes `'ABC'` | `ParseError` with `'unterminated string'` | REQ-SE-3 | None |
| SE-MODEL-13 | `R.count` returns counts from 0 to the limit (the 2 boundaries of the correct class). (`test_reader_count_inside_limits_returned`) | none | 0 and 10 with limit 10 | the same count | REQ-SE-4 | None |
| SE-MODEL-14 | `R.count` gives `ParseError` for -1 and for limit + 1 (the boundaries of the bad classes). (`test_reader_count_outside_limits_raises`) | none | -1 and 11 with limit 10 | `ParseError` with `'bad count'` | REQ-SE-4 | None |
| SE-MODEL-15 | `model.fstring` encodes text that `R.fstr` reads back without change. (`test_fstring_round_trip_through_reader`) | none | an empty id, an ASCII id, Latin-1 text, and text not in Latin-1 | the same text. ASCII text gets a positive length, other text a negative length | REQ-SE-5 | None |
| SE-MODEL-16 | `_name_int_map` reads a TMap<FName, int32> and records where each value is. (`test_name_int_map_gives_entries_and_positions`) | none | a map with the entries `A=5` and `BB=-1` | The count position is 0. The 2 entries have the value positions 10 and 21. The end is at 25 | REQ-SE-4 | None |
| SE-MODEL-17 | the part walk reads the 0x34 layout to its end for the versions 0x34 and 0x38 (regression, 0x34 parse). (`test_skip_parts_old_layout_with_old_version_reaches_units`) | Synthetic `s1` bytes in the 0x34 layout. All lists are empty | Version 0x34 (a middle value of the previous class) and 0x38 (its top boundary) | `units_at` is the end of the bytes. The location data has the previous length. The map list has no `'unused A'` or `'unused B'` | REQ-SE-6 | None |
| SE-MODEL-18 | the part walk reads the 0x39 layout to its end for the versions 0x39 and 0x40. (`test_skip_parts_new_layout_with_new_version_reaches_units`) | Synthetic `s1` bytes in the 0x39 layout. All lists are empty | Version 0x39 (the bottom boundary of the new class) and 0x40 (a middle value) | `units_at` is the end of the bytes. The location data is 5 bytes longer than in the previous layout. The maps include `'unused A'` and `'unused B'` | REQ-SE-6 | None |
| SE-MODEL-19 | version 0x38 with the 0x39 layout does not walk to the unit array (the boundary is 0x38/0x39). (`test_skip_parts_new_layout_with_version_0x38_does_not_reach_units`) | Synthetic `s1` bytes in the 0x39 layout. The added bool is 1, and the added byte is 7 | version 0x38 | `ParseError`. Or, `units_at` is not the end of the bytes | REQ-SE-6 | None |
| SE-MODEL-20 | version 0x39 with the 0x34 layout does not walk to the unit array. (`test_skip_parts_old_layout_with_version_0x39_does_not_reach_units`) | synthetic `s1` bytes in the 0x34 layout | version 0x39 | `ParseError`, or a `units_at` that is not the end of the bytes | REQ-SE-6 | None |
| SE-MODEL-21 | a save without a checkpoint has nothing to undo or redo. (`test_save_fresh_has_no_undo_or_redo`) | a bare save | `can_undo`, `can_redo`, undo, redo | `False` for each, and the bytes do not change | REQ-SE-9 | None |
| SE-MODEL-22 | undo after a checkpoint gives back `s1`, the history length, the dirty flag, and the header. (`test_save_undo_restores_bytes_history_dirty_and_head`) | a bare save, not dirty | checkpoint, splice of 2 bytes, a header change, and undo | The initial `s1` and the initial header. An empty history, dirty `False`, and 1 redo step | REQ-SE-9 | None |
| SE-MODEL-23 | redo after undo gives back the changed bytes, the history, and the dirty flag. (`test_save_redo_applies_undone_change_again`) | a bare save with 1 checkpointed splice that is undone | redo | `s1` starts with `'XY'`. The save has 1 history line, dirty `True`, 1 undo step, and no redo step | REQ-SE-9 | None |
| SE-MODEL-24 | a new checkpoint removes the redo steps. (`test_save_checkpoint_clears_redo`) | a bare save with 1 undone change (1 redo step) | checkpoint | `can_redo` is `False` | REQ-SE-9 | None |
| SE-MODEL-25 | the undo list keeps the last 50 steps (boundaries 49, 50, and 51). The test uses only `can_undo` and `undo`. (`test_save_checkpoint_keeps_at_most_50_steps`) | a bare save | 49, 50, and 51 checkpoints, each before a 1-byte change. Then `undo` until `can_undo` is `False` | 49, 50, and 50 undo steps. After them, the first byte is `a` for 49 and 50, and 0 for 51 | REQ-SE-9 | None |
| SE-MODEL-26 | splice replaces the bytes, re-parses, sets dirty, and adds 1 history line. (`test_save_splice_sets_dirty_and_history`) | a bare save with a reparse counter | `splice(2, 4, b'1234')` | `s1` `'ab1234efgh'`, 1 reparse, dirty `True`, history [(`'what'`, `'risky'`)] | REQ-SE-8 | None |
| SE-MODEL-27 | if the re-parse is not satisfactory, `splice` gives `ParseError` and adds no history and no dirty flag. (`test_save_splice_parse_error_propagates_without_dirty`) | a bare save with a reparse that gives `ParseError` | `splice(0, 1, b'Q')` | `ParseError`, dirty `False`, empty history. (The rollback of the bytes is the task of `App.edit`.) | REQ-SE-8 | None |
| SE-MODEL-28 | `set_i32` writes the value as a little-endian int32 at the position. (`test_save_set_i32_writes_little_endian`) | a bare save of 8 bytes | -1, 0, and the largest int32 at position 4 | The bytes 4 to 8 are the int32. The first 4 bytes do not change | REQ-SE-8 | None |
| SE-MODEL-29 | a game save of version 0x34 and 0x39 parses, and an encode without changes gives the same bytes. (`test_save_parse_real_version_round_trips`) | a copy of a game save of the version (regression, 0x34 parse) | `model.Save(copy)`, then `encoded()` | The version, dirty `False`, an empty history, and units. `encoded()` is equal to the file bytes | REQ-SE-7 | saves |
| SE-MODEL-30 | the `s1` of a game 0x34 save does not parse with the walk of version 0x39. (`test_save_real_0x34_with_new_layout_walk_raises`) | a copy of a game 0x34 save | `_skip_parts_before_units(R(s1), 0x39)` | `ParseError` (the 0x34 saves do not have the 2 fields that version 0x39 adds) | REQ-SE-6, REQ-SE-7 | saves |
| SE-MODEL-31 | a gold change sets dirty, and the encoded file has the new gold. (`test_save_set_gold_marks_dirty_and_survives_encode`) | a copy of a game save | `set_i32(gold_at, gold + 1)`, encode to a new file, parse it | Dirty `True` and 1 history line. The new file has gold + 1 | REQ-SE-7, REQ-SE-8 | saves |
| SE-MODEL-32 | undo of a gold change on a game save gives back the previous gold and dirty `False`. (`test_save_undo_real_gold_change_restores_gold`) | a copy of a game save | checkpoint, set gold to the previous gold + 1000, undo | The previous gold and dirty `False`. The initial plaintext | REQ-SE-9 | saves |
| SE-MODEL-33 | a save with 1 changed byte in the encrypted blob gives `ParseError` (checksum). (`test_save_damaged_blob_raises_parse_error`) | a copy of a game save | 1 byte in the middle of the blob inverted | `ParseError` with `'checksum mismatch'` | REQ-SE-10 | saves |
| SE-MODEL-34 | `model.Save` gives `ParseError` for a file that is not a save (empty, or other bytes). (`test_save_not_gvas_file_raises_parse_error`) | a file in `tmp_path` with no GVAS header | `model.Save(path)` | `ParseError` | REQ-SE-10 | none (DEFECT-SE-1 is repaired) |
| SE-MODEL-35 | a UTF-16 FString with the length -0x10000 is accepted (boundary, correct side). (`test_reader_fstr_negative_max_length_accepted`) | none | length -0x10000, 0xFFFF letters `A`, NUL | 0xFFFF letters. The position is at the end | REQ-SE-3 | None |
| SE-MODEL-36 | `_find_sysvars` finds a table with the count 10 or 500. (`test_find_sysvars_count_inside_limits_found`) | none | a synthetic table (all values 0) with the count 10 and 500 | `count_at` is the count position. The table has n - 1 entries | REQ-SE-36 | None |
| SE-MODEL-37 | `_find_sysvars` does not accept the count 9 or 501. (`test_find_sysvars_count_outside_limits_not_found`) | none | a synthetic table with the count 9 and 501 | `ParseError` with `'script-variable table not found'` | REQ-SE-36 | None |
| SE-MODEL-38 | a call that is not in `App.edit` keeps the new bytes after a bad reparse (current behavior). (`test_direct_change_with_bad_reparse_keeps_changed_bytes`) | A bare save with 1 map entry and 1 unit record. The reparse gives `ParseError` | `set_map_value` (new key), `remove_map_entry`, `insert_unit_record` | `ParseError`. `s1` is changed. Dirty is `False`. There is no history line | REQ-SE-8 | None |
| SE-MODEL-39 | `set_unit_stat` writes an int stat. (`test_set_unit_stat_int_stat`) | a synthetic unit record with all stats 0 | level 37, hp 9999, mdf -1 | The value in `unit_info`. The other stats are 0. Dirty, 1 history line | REQ-SE-34 | None |
| SE-MODEL-40 | `set_unit_stat` writes `speed_f` and `tp_turn_f` as float32. (`test_set_unit_stat_float_stat`) | a synthetic unit record | 1.5 | `unit_info` gives 1.5 | REQ-SE-34 | None |
| SE-MODEL-41 | `set_unit_squad` accepts 0 and 3. (`test_set_unit_squad_inside_range`) | a synthetic unit record with squad 1 | 0 and 3 | `unit_squad` gives the value. The history line has the squad name | REQ-SE-34 | None |
| SE-MODEL-42 | `set_unit_squad` with 4 or -1 gives an error. (`test_set_unit_squad_outside_range_raises`) | a synthetic unit record with squad 1 | 4 and -1 | `IndexError` for 4, `ValueError` for -1. The same bytes. Dirty is `False` | REQ-SE-34 | None |
| SE-MODEL-43 | a record with no squad byte gives `ValueError`. (`test_set_unit_squad_record_without_squad_byte_raises`) | a synthetic unit record with the byte 4 at the squad position | `set_unit_squad` 1 | `unit_squad` is `None`. `ValueError` with `'no squad byte'`. The same bytes | REQ-SE-34 | None |
| SE-MODEL-44 | `add_learned` adds a move at the end. (`test_add_learned_appends_move`) | a synthetic unit record with the move A | `add_learned` B, passive 1 | The list `[(0, A), (1, B)]`. Dirty, 1 history line | REQ-SE-34 | None |
| SE-MODEL-45 | `add_learned` of a move that the unit has gives `ValueError`. (`test_add_learned_known_move_raises`) | a synthetic unit record with the move A | `add_learned` A | `ValueError` with `'already has'`. The same bytes | REQ-SE-34 | None |
| SE-MODEL-46 | `remove_learned` with 2 moves keeps 1 move. (`test_remove_learned_with_2_moves_leaves_1`) | a synthetic unit record with the moves A and B | `remove_learned` A | The list `[B]`. Dirty | REQ-SE-34 | None |
| SE-MODEL-47 | `remove_learned` of the only move gives `ValueError`. (`test_remove_learned_last_move_raises`) | a synthetic unit record with only the move A | `remove_learned` A | `ValueError` with `'only this one learned move'`. The same bytes. Dirty is `False` | REQ-SE-34 | None |
| SE-MODEL-48 | `remove_learned` of a move that the unit does not have gives `ValueError`. (`test_remove_learned_unknown_move_raises`) | a synthetic unit record with the moves A and B | `remove_learned` C | `ValueError` with `'does not have'`. The same bytes | REQ-SE-34 | None |
| SE-MODEL-49 | `remove_unit_record` removes the record and decreases the count. (`test_remove_unit_record_real_save`) | a copy of a game save | the last unit id | 1 unit less, dirty, 1 history line. The same units after an encode and a parse | REQ-SE-35 | saves |
| SE-MODEL-50 | `set_flag` changes 1 story flag. (`test_set_flag_real_save`) | a copy of a game save | the first flag, set to the opposite value | `flag()` gives the new value. Dirty. The same flag values after an encode and a parse | REQ-SE-35 | saves |
| SE-MODEL-51 | `set_sysvar` writes a string value of a different length. (`test_set_sysvar_string_value_changes_length`) | a copy of a game save with a string variable | the initial text + `_X` | The new text, dirty. The new text after an encode and a parse | REQ-SE-35 | saves |
| SE-MODEL-52 | `verify` gives `True` for a changed game save. (`test_verify_real_save_is_true`) | a copy of a game save | gold + 1, then `verify()` | `True` | REQ-SE-35 | saves |
| SE-MODEL-53 | `verify` gives `ParseError` when the bytes do not decrypt. (`test_verify_bad_reencryption_raises`) | A bare save. `encrypt_blob` and `decrypt_blob` are stubs. `decrypt_blob` gives ok `False` | `verify()` | `ParseError` with `'re-encryption check failed'` | REQ-SE-35 | None |
| SE-MODEL-54 | `tssave.parse` reads the header after `GVAS`. (`test_tssave_parse_reads_header_after_magic`) | none | a synthetic GVAS header (save version 3, package version 522) | `save_ver` 3, `pkg_ver` 522, the class, no properties | REQ-SE-40 | none (DEFECT-SE-4 is repaired) |
| SE-MODEL-55 | a value that looks like the count of a shorter table does not hide the variables before it (regression, DEFECT-SE-5). (`test_find_sysvars_value_that_looks_like_a_count`) | a synthetic table with the count 41 (40 int entries). The value of entry `i` is the number of the entries after it + 1 | `_find_sysvars`, `i` = 1, 15, 30 | `count_at` is the position of the first count, and the table has 40 entries | REQ-SE-42 | None |
| SE-MODEL-56 | a game save at the story point 20 (0x34) or 21 (0x39) opens with all its script variables (regression, DEFECT-SE-5). (`test_story_point_that_looks_like_a_count_real_save`) | a copy of a game save of the version | `SCENARIO_ANCHOR` = the value, encode, parse | the same variable names as before, and `SCENARIO_ANCHOR` has the value | REQ-SE-42 | saves |
| SE-MODEL-57 | a file with a correct checksum and a unit value that is not in the limits gives `ParseError`, not `SystemExit` (regression, DEFECT-SE-6). (`test_save_unit_values_outside_limits_raise_parse_error`) | a copy of a game save | the HP of the first unit = 10000 (written directly), encode, parse | `ParseError` with `records found` | REQ-SE-43 | saves |
| SE-MODEL-58 | `add_learned` does not accept an id that the learned list cannot give back (regression, DEFECT-SE-11). (`test_add_learned_bad_id_raises_and_keeps_the_list`) | a synthetic unit record with 1 learned move | no text, no name after the prefix, a different prefix, a space, and 1 character more than the limit | `ValueError` with `is not a move id`, and the same bytes | REQ-SE-48 | None |
| SE-MODEL-59 | `add_learned` accepts the longest id that the learned list can give back (boundary, correct side). (`test_add_learned_longest_id_can_be_read_back`) | a synthetic unit record with 1 learned move | the prefix and 63 characters | the list has 2 moves | REQ-SE-48 | None |
| SE-MODEL-60 | a negative stat of the last unit does not move the end of the unit array (regression, DEFECT-SE-19). (`test_negative_stat_of_the_last_unit_keeps_the_end_of_the_array`) | a copy of a game save of each version | each int stat without a limit = -1, -2, -10, -32, 1 at a time | the same gold and the same position of the gold. `unit_info` gives the value | REQ-SE-54 | saves |
| SE-STORY-1 | for version 0x38 and lower, the template has 5 bytes fewer (regression, template on 0x34). (`test_worldmap_location_old_version_removes_5_bytes`) | `story_data.json` | 0x34 (a middle value of the previous class) and 0x38 (its top boundary) | the full template without the bytes [-9:-4] (the bool and the byte of version 0x39) | REQ-SE-11 | None |
| SE-STORY-2 | for version 0x39 and higher, the template is the full data from `story_data.json`. (`test_worldmap_location_new_version_is_full_template`) | `story_data.json` | 0x39 (the bottom boundary of the new class) and 0x40 (a middle value) | the full template bytes | REQ-SE-11 | None |
| SE-STORY-3 | the location data for 0x38 and 0x39 is different only in the 5 bytes before the last int32. (`test_worldmap_location_boundary_pair_differs_by_bool_and_byte`) | `story_data.json` | 0x38 and 0x39 (the 2 sides of the boundary) | the same first bytes and the same last 4 bytes. The 0x39 data has 5 more bytes between them | REQ-SE-11 | None |
| SE-STORY-4 | `part_key` gives the chapter part of a story point. (`test_part_key_examples_from_docstring`) | none | A main-story point and an extra-story point. A story point without a part. A name without `'SA_'` | the key from the docstring, or the name without change | REQ-SE-14 | None |
| SE-STORY-5 | `roman_chapter` reads the Roman number of a chapter title, and gives None for other text. (`test_roman_chapter_reads_numbers`) | none | XVIII, IV (a subtraction), I (the smallest), no number, empty, None | 18, 4, 1, None, None, None | REQ-SE-14 | None |
| SE-STORY-6 | `is_target` is `False` below index 1 (index 0 is NONE). (`test_is_target_below_range_is_false`) | `story_data.json` | -1 and 0 | `False` | REQ-SE-14 | None |
| SE-STORY-7 | `is_target` is `False` for the first index after the list of story points (boundary). (`test_is_target_at_anchor_count_is_false`) | `story_data.json` | `len(anchors())` | `False`, and no `IndexError` | REQ-SE-14 | None |
| SE-STORY-8 | `describe` gives a clear text for an index that is not in the list of story points. (`test_describe_outside_range_says_not_a_story_point`) | `story_data.json` | -1 and `len(anchors())` | `'<n> (not a story point)'` | REQ-SE-14 | None |
| SE-STORY-9 | `recruit_candidates` lists only playable units (`P0xx`) with party value 0. (`test_recruit_candidates_only_never_joined_playable`) | A fake save with these party values: `P013` 0, `P014` 1, `P015` 2, an enemy unit 0, and `P100` 0 (3 digits after P0 do not agree with the pattern) |  | [`'UNIT_MASTER_CH_P013'`] | REQ-SE-13 | None |
| SE-STORY-10 | `recruit_now` without a level sets the party value 1, dirty `True`, and 1 history line (regression, dirty). (`test_recruit_now_without_level_sets_dirty`) | a fake save, not dirty, with `P013` party value 0 | `recruit_now(save, None, [P013], None, RISKY)` | `[(P013, 5, 5, None)]` and party value 1. Dirty `True`, and 1 history line with status `RISKY` | REQ-SE-13 | None |
| SE-STORY-11 | `recruit_now` returns [] and changes nothing when no unit has party value 0. (`test_recruit_now_unit_already_joined_or_left_returns_empty`) | a fake save with `P013` in the party (1) or gone (2) | `recruit_now` for `P013` | `[]`, the same party value, and dirty `False`. No history line and no reparse | REQ-SE-13 | None |
| SE-STORY-12 | `recruit_now` with no unit ids returns [] and changes nothing (the empty input class). (`test_recruit_now_empty_list_returns_empty`) | a fake save with 1 never-joined unit | `uids` [] | [], dirty `False`, no history line | REQ-SE-13 | None |
| SE-STORY-13 | `recruit_now` gives `KeyError` for a unit without a record. (`test_recruit_now_unknown_unit_raises_key_error`) | a fake save without `P099` | `uids` [`'UNIT_MASTER_CH_P099'`] | `KeyError` | REQ-SE-13 | None |
| SE-STORY-14 | `set_position` writes the world-map data of the version of the save, and the result round-trips. (`test_set_position_writes_template_for_version`) | A copy of a game save of version 0x34 or 0x39 (regression, template on 0x34) | `set_position` to the nearest marker point at or before the current point. Then an encode and a parse of the file | The location data is equal to `worldmap_location(version)`. The new file parses with the same `s1`. `SCENARIO_ANCHOR` is the target | REQ-SE-11, REQ-SE-12 | saves |
| SE-STORY-15 | `set_position` sets dirty and adds a `'story warp'` history line. (`test_set_position_sets_dirty_and_history`) | a copy of a game 0x39 save | `set_position` to a back target | dirty `True`, and the last history line starts with `'story warp to'` | REQ-SE-12 | saves |
| SE-STORY-16 | `set_position` to index 0 (not a marker point) gives `ValueError` and changes nothing. (`test_set_position_non_target_raises_value_error`) | a copy of a game save | index 0 | `ValueError`, the same plaintext, and dirty `False` | REQ-SE-12 | saves |
| SE-STORY-17 | `recruit_now` on a game save sets dirty, and the encoded file keeps party value 1. (`test_recruit_now_real_save_sets_dirty_and_round_trips`) | a copy of a game save with a never-joined unit | `recruit_now(save, None, [uid], None, RISKY)` | Dirty `True`. After an encode and a new parse, the party value is 1 | REQ-SE-13 | saves |
| SE-STORY-18 | `recruit_now` with a level increases the level of a lower unit to it (EXP 0), with the game tables. (`test_recruit_now_with_level_raises_level`) | the game tables, and a copy of a game save with a never-joined unit below level 50 | `recruit_now(save, T, [uid], 50, RISKY)` | 1 result with level 50 (the cap). The record has level 50 and EXP 0 | REQ-SE-13 | saves, gamedata |
| SE-STORY-19 | `is_target` at the first and the last marker. (`test_is_target_first_and_last_marker_index_true`) | `story_data.json` (index 2 is the first marker, the last story point is a marker) | 1, 2, the last index | `False`, `True`, `True` | REQ-SE-14 | None |
| SE-STORY-20 | `point_kind` for each type of point. (`test_point_kind_each_type`) | `story_data.json` | -1, 0, 1, 2, 3, 46, the number of story points | The text of each type. `no story data` for NONE and for an index that is not in the list | REQ-SE-39 | None |
| SE-STORY-21 | `chapter_no` gives the MS number. (`test_chapter_no_reads_main_story_number`) | none | MS01, MS17, an extra-story point, NONE | 1, 17, `None`, `None` | REQ-SE-39 | None |
| SE-STORY-22 | `recommended_level` of the part or of the part before it. (`test_recommended_level_own_or_earlier_part`) | `story_data.json` | a story point of `MS01_X01`, a story point of `MS03_H01`, NONE | 2, 3, `None` | REQ-SE-39 | None |
| SE-STORY-23 | `warp_plan` to the current point. (`test_warp_plan_current_point_is_same_point`) | a copy of a game save at a marker point | the current index | `same point`, Risky, the current story point. No change | REQ-SE-38 | saves |
| SE-STORY-24 | `warp_plan` to an earlier point. (`test_warp_plan_earlier_point_is_back`) | a copy of a game save with an earlier marker point | the nearest earlier marker index | `back`, Risky. No change | REQ-SE-38 | saves |
| SE-STORY-25 | `warp_plan` to a point that is not a marker. (`test_warp_plan_not_a_target_raises`) | a copy of a game save | 0 and the number of story points | `ValueError` with `'no world-map marker'` | REQ-SE-38 | saves |
| SE-STORY-26 | `forward_plan` to the next forward target. (`test_forward_plan_next_target_path_and_no_change`) | A copy of a game save. The next forward target has no necessary selection. | `forward_plan(save, target)` | The path starts at the current story point and stops at the target. No change | REQ-SE-38 | saves |
| SE-STORY-27 | `forward_plan` to an earlier point gives `ValueError`. (`test_forward_plan_earlier_target_raises`) | a copy of a game save with an earlier marker point | `forward_plan(save, earlier index)` | `ValueError`. No change | REQ-SE-38 | saves |
| SE-STORY-28 | `forward_jump` moves the save to the target. (`test_forward_jump_sets_anchor_and_round_trips`) | A copy of a game save. The next forward target has no necessary selection. | `forward_jump(save, target, {}, DANGER)` | `SCENARIO_ANCHOR` is the target, dirty, a `forward jump` history line. The same `SCENARIO_ANCHOR` after an encode and a parse | REQ-SE-38 | saves |
| SE-REC-1 | "Add TSMod recruits" writes records that parse again. (`test_add_recruits_round_trips`, versions `0x34` and `0x39`) | A copy of a save of the version, with no recruit records. The game tables with the TSMod pak. | the add of each recruit, an encode, a write, and a new parse | The unit count agrees. `tsunits` finds the same records. Each recruit has the same record bytes, its class, and its weapon. No new Dangerous result | REQ-SE-41 | saves, gamedata |
| SE-FEAT-1 | 2 equal saves give no difference. (`test_compare_same_save_is_empty`) | 2 saves from the same file | `compare` | [] | REQ-SE-50 | saves |
| SE-FEAT-2 | a different Golden Route regiment gives 1 row (regression, DEFECT-SE-13). (`test_compare_squad`) | 2 equal saves | a different squad for the first unit in the second save | 1 row with the 2 names | REQ-SE-50 | saves |
| SE-FEAT-3 | a different party state gives 1 row (regression, DEFECT-SE-13). (`test_compare_party_state`) | 2 equal saves | the party byte of the first unit = 2 (left), or 1 if it was 2 | 1 row for the party state of the unit | REQ-SE-50 | saves |
| SE-FEAT-4 | a different dialogue choice or story-chart value gives 1 row (regression, DEFECT-SE-13). (`test_compare_choices_and_chart`) | 2 equal saves with at least 1 entry in the part | the opposite value for the first entry | 1 row with the name of the entry | REQ-SE-50 | saves |
| SE-FEAT-5 | a different stock gives 1 row for each shop row, also if 2 rows have the same id (DEFECT-SE-13). (`test_compare_each_shop_row`) | 2 equal saves of version 0x34, with an id that is in 2 shop rows | stock + 1, first in 1 row, then in the 2 rows | 1 row, then 2 rows. The second one has `(entry 2)` | REQ-SE-50 | saves |
| SE-FEAT-6 | a difference that the list does not read gives a `Raw` row, not an empty list (DEFECT-SE-13). (`test_compare_other_bytes_give_a_raw_row`) | 2 equal saves | a different first conviction value of the second set (`b`), which has no row | 1 `Raw` row | REQ-SE-50 | saves |
| SE-TOOL-1 | `checked_out` replaces the output only if the block has no error (regression, DEFECT-SE-14). (`test_checked_out_replaces_only_after_the_checks`) | an output file with previous bytes | a block that writes and then gives an error, then a block without an error | the previous bytes, then the new bytes. No temporary file stays | REQ-SE-51 | None |
| SE-TOOL-2 | each command that writes a save refuses an output that is one of its inputs (DEFECT-SE-14). (`test_tools_refuse_an_input_as_output`) | a copy of a game save, and a second copy without the last unit for `inject` | each command with an input path (written in a different way) as the output | `SystemExit` with `is an input file`, and the bytes of the 2 files do not change | REQ-SE-51 | saves |
| SE-TOOL-3 | `set_level` accepts 1 to 99 only (regression, DEFECT-SE-14). (`test_set_level_range`) | a copy of a game save | 0, 1, 99, 100, and a new output path | for 1 and 99, the output has the level. For 0 and 100, `SystemExit` and no output file | REQ-SE-51 | saves |
| SE-TOOL-4 | `inject` gives back the initial game state when it adds the unit that was removed. (`test_inject_writes_the_missing_unit`) | a copy of a game save without its last unit | `inject` of that unit from the initial save | the `s1` bytes of the output are the bytes of the initial save | REQ-SE-51 | saves |
| SE-TOOL-5 | `tsshop` finds the shop, not the inventory entry of the medal (regression, DEFECT-SE-15). (`test_shop_table_when_the_player_owns_the_medal`) | a copy of a game save of the version that has `ITEM_CLASSMEDAL_MIDDLE` in its medals (the test adds it if necessary) | `table`, then `refill` with `ITEM_CLASSMEDAL_MIDDLE=50` | the rows of `features.shop`. After `refill`, the shop has 50, and the medals have the initial count | REQ-SE-52 | saves |
| SE-TOOL-6 | `table` stops when the longest run is too short to be the shop (DEFECT-SE-15). (`test_shop_table_too_short_stops`) | none | bytes with only 1 entry for `ITEM_CLASSMEDAL_MIDDLE` (an inventory entry) | `SystemExit` with `stock table not found` | REQ-SE-52 | None |
| SE-TOOL-7 | `tssave` `decrypt` and then `encrypt` give the bytes of the save. (`test_tssave_decrypt_and_encrypt_give_the_same_save`) | a copy of a game save of each version | `decrypt`, then `encrypt` with a new output path | the same bytes. No temporary file stays | REQ-SE-51 | saves |
| SE-TOOL-8 | `decrypt` and `encrypt` do not accept an input as the output (regression, DEFECT-SE-18). (`test_tssave_refuses_an_input_as_output`) | a copy of a game save and its plaintext | each command with an input path as the output | `SystemExit` with `is an input file`. The bytes of the 2 files do not change | REQ-SE-51 | saves |
| SE-TOOL-9 | `encrypt` stops for a file that is not a correct plaintext (regression, DEFECT-SE-18). (`test_tssave_encrypt_stops_for_a_bad_plaintext`) | a copy of a game save, its plaintext, and an output file with previous bytes | a plaintext that is cut, too short, or empty, a save that is not decrypted, 1 byte more, a different file kind | `SystemExit` with `is not the plaintext`. The previous bytes stay. No temporary file stays | REQ-SE-51 | saves |
| SE-SAFE-1 | backup makes a copy of each file of the save folder and writes a manifest with the SHA-256 of each. (`test_backup_copies_every_file_with_manifest`) | a save folder with 2 files | `backup(folder, 'reason')` | a folder with the 2 files (same bytes) and `manifest.json` with the cause and the hashes | REQ-SE-15 | None |
| SE-SAFE-2 | 2 backups in the same second go to 2 different folders. (`test_backup_twice_in_same_second_gives_2_folders`) | an empty backup folder | 2 calls of backup, one directly after the other | 2 different paths, and `list_backups` lists 2 | REQ-SE-15 | None |
| SE-SAFE-3 | a pinned backup has `'-pin'` in its name, and `list_backups` marks it pinned. (`test_backup_pinned_name_and_flag`) | none | `backup(folder, 'manual', pin=True)` | the name ends with `'-pin'` (or `'-pin_<n>'`), pinned `True` | REQ-SE-15 | None |
| SE-SAFE-4 | prune keeps the newest `KEEP_BACKUPS` unpinned backups (boundary: 1 below the limit, at the limit, and 1 above). (`test_prune_keeps_newest_unpinned`) | `KEEP_BACKUPS` = 2, with 1, 2, or 3 fake unpinned backups and 1 previous pinned backup | `prune()` | 1, 2, and 2 unpinned backups stay (the newest). The pinned backup stays | REQ-SE-16 | None |
| SE-SAFE-5 | prune does not delete the backup in `keep` (the source of a restore), also when it is the oldest backup. (`test_prune_never_deletes_keep_folder`) | `KEEP_BACKUPS` = 1, 3 fake unpinned backups | `prune(keep=<the oldest>)` | the oldest and the newest stay, the middle backup is deleted | REQ-SE-16 | None |
| SE-SAFE-6 | `is_locked` is `True` for the slot 1 file name only, also when the file is not there. (`test_is_locked_by_slot_name`) | no files | `SaveData_0`, `SaveData_1`, `SaveData_9` | `True`, `False`, `False` | REQ-SE-17 | None |
| SE-SAFE-7 | a byte copy of the save with protection is locked if its name is not a slot name. (`test_is_locked_copy_of_protected_save_outside_slots`) | a file `'backup.sav'` with the SHA-256 of the save with protection | `is_locked(path)` | `True` | REQ-SE-17 | None |
| SE-SAFE-8 | a copy of the save with protection in a different game slot is not locked (changes go there). (`test_is_locked_copy_of_protected_save_in_other_slot_is_not_locked`) | `SaveData_2` with the bytes of the save with protection | `is_locked(path)` | `False` | REQ-SE-17 | None |
| SE-SAFE-9 | a file with other bytes, or a missing file, with a name that is not a slot is not locked. (`test_is_locked_other_or_missing_file_is_not_locked`) | `'x.sav'` with other bytes, or no file | `is_locked(path)` | `False` | REQ-SE-17 | None |
| SE-SAFE-10 | `locked_reason` is `''` for a file that is not locked, and a text for slot 1. (`test_locked_reason_empty_for_unlocked_file`) | none | `SaveData_2` and `SaveData_0` | `''` and a text with `'Slot 1 is locked'` | REQ-SE-17 | None |
| SE-SAFE-11 | on Windows, `game_running` looks for the game in the `tasklist` output (uppercase or lowercase). (`test_game_running_windows_reads_tasklist`) | a stub for `subprocess.run` | A list without the game. A list with the .exe. A list with the shipping .exe in lowercase | `False`, `True`, `True` | REQ-SE-18 | Windows only |
| SE-SAFE-12 | if `tasklist` gives an error, `game_running` answers `True` (the safe side: writes stop). (`test_game_running_windows_check_fails_answers_true`) | a stub for `subprocess.run` that gives `OSError` | `game_running()` | `True` | REQ-SE-18 | Windows only |
| SE-SAFE-13 | on Linux, `game_running` looks for the game .exe in the command line of each process. (`test_game_running_proc_reads_command_lines`) | a fake `/proc` with 1 process | A shell, the .exe, and the shipping .exe. A name with the game name but not `'.EXE'` (the editor) | `False`, `True`, `True`, `False` | REQ-SE-18 | None |
| SE-SAFE-14 | `game_running` skips the process of the editor itself. (`test_game_running_proc_skips_own_process`) | a fake /proc where only the pid of the editor has the game .exe in its command line | `game_running(proc, force_linux=True)` | `False` | REQ-SE-18 | None |
| SE-SAFE-15 | if the /proc folder cannot be read, `game_running` answers `True`. (`test_game_running_proc_missing_answers_true`) | no folder | `game_running(proc=<missing>, force_linux=True)` | `True` | REQ-SE-18 | None |
| SE-SAFE-16 | restore writes the file from the backup, after a new backup of the current folder. (`test_restore_replaces_file_after_backup`) | the game is closed, 1 backup with other bytes for `SaveData_2` | `restore(backup, SaveData_2, folder)` | the file has the backup bytes. A new backup has the previous bytes of the file | REQ-SE-19, REQ-SE-15 | None |
| SE-SAFE-17 | restore while the game runs gives `RuntimeError`, and makes no change and no backup. (`test_restore_game_running_raises_and_changes_nothing`) | 1 backup, then the `game_running` stub answers `True` | restore | `RuntimeError`, the previous bytes, 1 backup | REQ-SE-19 | None |
| SE-SAFE-18 | restore into slot 1 without the unlock gives `PermissionError` and changes nothing. (`test_restore_locked_slot_without_unlock_raises`) | The game is closed. The slot 1 file is in the folder and in a backup | `restore(SaveData_0)` | `PermissionError`, and the previous bytes of slot 1 | REQ-SE-19, REQ-SE-17 | None |
| SE-SAFE-19 | with the unlock, restore into slot 1 succeeds, and the unlock is then off again. (`test_restore_unlock_is_for_one_attempt`) | the game is closed, `slot1_unlocked` `True` | `restore(SaveData_0)` | the backup bytes in slot 1, and `slot1_unlocked` `False` after the call | REQ-SE-19 | None |
| SE-SAFE-20 | the unlock is off also after a restore that is not satisfactory. (`test_restore_failure_also_resets_unlock`) | the game runs, `slot1_unlocked` `True` | restore | `RuntimeError`, `slot1_unlocked` `False` | REQ-SE-19 | None |
| SE-SAFE-21 | write while the game runs gives `RuntimeError`: no file change, no backup, no temp file. (`test_write_game_running_raises_and_changes_nothing`) | the game runs | `write(fake save, SaveData_2)` | `RuntimeError`, the previous bytes, no backup, no `'.tsmod_tmp'` file | REQ-SE-20 | None |
| SE-SAFE-22 | write into slot 1 without the unlock gives `PermissionError` and changes nothing. (`test_write_locked_slot_raises_permission_error`) | the game is closed, `SaveData_0` is there | `write(fake save, SaveData_0)` | `PermissionError`, the previous bytes, no backup | REQ-SE-20, REQ-SE-17 | None |
| SE-SAFE-23 | when the encoded bytes do not parse, write gives `ParseError` before the backup and the replace. (`test_write_unparsable_result_raises_and_removes_temp`) | the game is closed | a fake save with an `encoded()` that gives `'garbage'` | `ParseError`, the previous bytes, no backup, no temp file | REQ-SE-20 | None |
| SE-SAFE-24 | write of an changed game save makes a backup of the previous file first, then writes and does a check of the file. (`test_write_real_edit_backs_up_then_writes`) | The game is closed. A copy of a game save is in a tmp save folder | gold + 1, `write(save, same path)` | the returned backup has the previous bytes. The file parses with gold + 1 | REQ-SE-20, REQ-SE-15 | saves |
| SE-SAFE-25 | `is_game_save_location` is `True` for a game save name or a game SaveGames folder. (`test_is_game_save_location`) | `find_save_dirs` is a stub that gives no folder | 4 paths in `tmp_path` | `True`, `True`, `False`, `True` | REQ-SE-21 | None |
| SE-SAFE-26 | a path in a folder that `find_save_dirs` gives is a game save location. (`test_is_game_save_location_inside_found_save_dir`) | `find_save_dirs` is a stub that gives `tmp_path`/saves | `tmp_path`/saves/sub/copy.sav | `True` | REQ-SE-21 | None |
| SE-SAFE-27 | when the backup gives an error, `write` removes its temp file (regression, DEFECT-SE-2). (`test_write_backup_failure_removes_temp`) | The game is closed. `model.Save` is a stub. `backup` is a stub that gives `OSError` | `write(fake save, SaveData_2)` | `OSError`, the initial bytes, no `.tsmod_tmp` file, the unlock off | REQ-SE-31 | None |
| SE-SAFE-28 | a hash after the replace that does not agree gives `IOError`. (`test_write_hash_mismatch_after_replace_raises`) | The game is closed. `model.Save` is a stub. `safety.sha256` is a stub that always gives `F` * 64 | `write(fake save, SaveData_2)` | `IOError` with `'written file does not match'`. The backup has the initial bytes. The file has the new bytes. No temp file | REQ-SE-31 | None |
| SE-SAFE-29 | a copy that does not agree with its source gives `IOError`. (`test_backup_copy_mismatch_raises`) | `shutil.copy2` is a stub that writes other bytes | `backup(folder, 'reason')` | `IOError`. The save folder does not change. The backup folder is empty | REQ-SE-32, REQ-SE-46 | None |
| SE-SAFE-30 | a damaged backup file gives `IOError`, and nothing changes (regression, DEFECT-SE-3). (`test_restore_damaged_backup_raises_and_changes_nothing`) | The game is closed. 1 backup, then its copy of `SaveData_2` gets other bytes. The unlock is on | `restore(backup, SaveData_2, folder)` | `IOError`, the initial bytes, no new backup, no temp file, the unlock off | REQ-SE-30 | None |
| SE-SAFE-31 | a manifest with no hash for the file gives `IOError`, and nothing changes (regression, DEFECT-SE-3). (`test_restore_without_manifest_hash_raises_and_changes_nothing`) | The game is closed. 1 backup. The manifest has no entry for the file. Or, there is no manifest. Or, the manifest is not JSON. | `restore(backup, SaveData_2, folder)` | `IOError` with `'has no hash'`, the initial bytes, no new backup, the unlock off | REQ-SE-30 | None |
| SE-SAFE-32 | a file that is not in the backup gives `FileNotFoundError`. (`test_restore_missing_backup_file_raises_file_not_found`) | The game is closed. 1 backup without `missing.sav`. The unlock is on | `restore(backup, 'missing.sav', folder)` | `FileNotFoundError`, 1 backup, no new file, the unlock off | REQ-SE-30 | None |
| SE-SAFE-33 | `pin` changes the name of an unpinned backup. (`test_pin_renames_unpinned_backup`) | 1 unpinned backup | `pin(path)` | The path + `-pin`. The previous path is not there. The backup is pinned | REQ-SE-33 | None |
| SE-SAFE-34 | `pin` of a pinned backup changes nothing. (`test_pin_already_pinned_backup_changes_nothing`) | 1 pinned backup | `pin(path)` | The same path. The folder is there | REQ-SE-33 | None |
| SE-SAFE-35 | `slot_change` tells if the slot is not the file that was opened (regression, DEFECT-SE-7). (`test_slot_change_compares_the_file_with_the_opened_bytes`) | a save that was opened from the bytes `opened` | the same file, different bytes, no file | `''`, `changed`, `missing` | REQ-SE-44 | None |
| SE-SAFE-36 | the question before a write over a changed slot shows the save in the slot and the opened save. (`test_overwrite_question_shows_both_saves`) | none | `changed` and `missing`, with 1 line for each save | the `changed` text has the 2 lines and tells about the backup. The `missing` text has the opened line | REQ-SE-44 | None |
| SE-SAFE-37 | if the slot changes between the question and the replace, `write` replaces nothing. (`test_write_file_changed_after_the_question_raises`) | the game is closed, `model.Save` is a stub. The slot has different bytes than at the question, or there was no file at the question. The unlock is on | `write(fake save, SaveData_2, expect=<the hash at the question>)` | `RuntimeError` with `changed during the write`, the bytes of the slot stay, there is no temporary file, and the unlock is off | REQ-SE-44 | None |
| SE-SAFE-38 | with `pin=True`, the backup before the write is pinned and has the replaced bytes. (`test_write_over_newer_progress_keeps_a_pinned_backup`) | the game is closed, `model.Save` is a stub | `write` with the correct hash and `pin=True` | the slot has the new bytes. The backup is pinned and has the previous bytes | REQ-SE-44 | None |
| SE-SAFE-39 | `write_refusal` is `''` for a slot, and a text for a different file or a backup (DEFECT-SE-8). (`test_write_refusal_only_for_files_that_are_not_slots`) | 1 backup | `SaveData_2` in the save folder, `friend.sav`, and `SaveData_2` in the backup | `''`, a text with `not one of the game's save slots`, and a text with `backup folder` | REQ-SE-45 | None |
| SE-SAFE-40 | `write` and `restore` into a backup give `PermissionError` (regression, DEFECT-SE-8). (`test_write_and_restore_never_change_a_backup`) | the game is closed, 2 backups with different bytes | `write` and `restore` into a backup | `PermissionError`, the same bytes in that backup, and no more backups | REQ-SE-45 | None |
| SE-SAFE-41 | from a folder that is not a `SaveGames` folder, `backup` copies only the `.sav` files (DEFECT-SE-8). (`test_backup_of_other_folder_takes_only_saves`) | `find_save_dirs` gives no folder. A `Downloads` folder with a save, a `.SAV`, and a movie | `backup(Downloads)` | only the 2 saves are in the backup and in its manifest | REQ-SE-45 | None |
| SE-SAFE-42 | a damaged `manifest.json` does not stop `list_backups`, `backup`, or `prune` (DEFECT-SE-9). (`test_damaged_manifest_does_not_stop_the_editor`) | `KEEP_BACKUPS = 1`, 1 backup with a manifest that is empty, cut, full of NUL bytes, not an object, or not text | `list_backups`, then 2 more backups | the list shows it as damaged. After the 2 backups, the damaged backup and the newest backup stay | REQ-SE-46 | None |
| SE-SAFE-43 | if the write of the manifest stops, there is no backup with a manifest that is cut (DEFECT-SE-9). (`test_backup_stopped_during_the_manifest_leaves_no_folder`) | `json.dump` is a stub that writes a part of the text, then gives `OSError` (the disk is full) | `backup` | `OSError`, no new folder in the backup folder, and `list_backups` gives [] | REQ-SE-46 | None |
| SE-SAFE-44 | `tasklist_running` gives `False` only for a correct list without the game (DEFECT-SE-10). (`test_tasklist_running_needs_a_correct_list`) | none (the test runs on all systems) | an exit code and an output of `tasklist` | `True` for the game, an error code, an empty output, no output, and an output without process rows | REQ-SE-47 | None |
| SE-SAFE-45 | if a copy stops, `backup` removes its new folder. The other backups stay (regression, DEFECT-SE-16). (`test_backup_stopped_during_the_copies_leaves_no_folder`) | 1 good backup. The copy of `SaveData_2` is a stub that gives `OSError` | `backup`, 3 times | `OSError` each time. Only the good backup is in the backup folder | REQ-SE-46 | None |
| SE-SAFE-46 | `other_slots` gives all slots but the open one, for each spelling of its path (DEFECT-SE-17). (`test_other_slots_does_not_give_the_open_slot`) | a save folder with `SaveData_2` | the path of that file: the same text, with `./`, and through a link. A file in a different folder | all slot files without `SaveData_2`. For the file in the different folder, all slot files | REQ-SE-53 | None |
| SE-CHECK-1 | `gold_status` gives Dangerous below 0, Safe from 0 to 9,999,999, and Risky above. (`test_gold_status_boundaries`) | none | -1, 0, 5000, 9999999, 10000000, 2^31-1 | The status in the table. A message for each status that is not Safe | REQ-SE-22 | None |
| SE-CHECK-2 | `level_status`: Dangerous not in 1-99, Risky from 51 to 99 (above the cap 50), else Safe. (`test_level_status_boundaries`) | `LEVEL_CAP` is 50 | 0, 1, 25, 50, 51, 99, 100 | the status in the table | REQ-SE-22 | None |
| SE-CHECK-3 | `exp_status`: Safe from 0 to 99, Dangerous not in. (`test_exp_status_boundaries`) | none | -1, 0, 50, 99, 100 | the status in the table | REQ-SE-22 | None |
| SE-CHECK-4 | `count_status`: Dangerous below 0, Safe from 0 to 99, Risky above 99. (`test_count_status_boundaries`) | none | -1, 0, 99, 100 | the status in the table | REQ-SE-22 | None |
| SE-CHECK-5 | `stat_status`: Dangerous not in the record limits of hp and move and below 0, else Risky. Level is Safe (regression, DEFECT-SE-19). (`test_stat_status_record_limits`) | `RECORD_LIMITS` `hp` 1-9999, `move_x100` 100-1500 | The 2 sides of each limit. A stat without a limit (above 0, 0, and below 0), no value, and level | the status in the table | REQ-SE-22 | None |
| SE-CHECK-6 | `flag_status`: Risky for 0 and 1, Dangerous for the other values. (`test_flag_status_values`) | none | -1, 0, 1, 2 | the status in the table | REQ-SE-22 | None |
| SE-CHECK-7 | worst gives the most dangerous status, and Safe for an empty list. (`test_worst_gives_most_severe`) | none | an empty list, 1 item, 2 items, 3 items in mixed order | Safe, Safe, Risky, Dangerous | REQ-SE-23 | None |
| SE-CHECK-8 | worst accepts an iterator (it makes a list first). (`test_worst_accepts_generator`) | none | a generator of Risky and Safe | Risky | REQ-SE-23 | None |
| SE-CHECK-9 | `id_status`: Safe for a table id, Risky for a known vanilla orphan, Dangerous for other ids. (`test_id_status_known_orphan_unknown`) | a fake table with `BATTLE_JOB_A` | the 3 ids | Safe, Risky, Dangerous | REQ-SE-23 | None |
| SE-CHECK-10 | `unknown_ids` lists the ids that no table has, without orphans and drop or money items. (`test_unknown_ids_ignores_known_orphans_and_drops`) | a fake table with `ITEM_POTION` | Bytes with `ITEM_POTION`, `ITEM_DROP_X`, `ITEM_MONEY_Y`, and the known orphan. Also `BATTLE_JOB_NEW`, and an id in a longer word (`XBATTLE_JOB_Z`) | [`'BATTLE_JOB_NEW'`] | REQ-SE-23 | None |
| SE-CHECK-11 | `record_status` is Risky for a record with only known ids, and Dangerous when the unit id is unknown. (`test_record_status_unknown_unit_is_dangerous`) | a fake table with the ids of the test | `P001` and a record with `BATTLE_JOB_A` | Risky, then Dangerous | REQ-SE-23 | None |
| SE-CHECK-12 | `class_status`: Safe for a class of the unit, Risky for a different known class, Dangerous for an unknown id. (`test_class_status`) | a fake table where the unit has `BATTLE_JOB_OWN` | the 3 classes | Safe, Risky, Dangerous | REQ-SE-23 | None |
| SE-CHECK-13 | `new_findings` gives the results of `after` that `before` does not have. (`test_new_findings_only_new_ones`) | none | before = [A], after = [A (same fields), B] | [B] | REQ-SE-23 | None |
| SE-CHECK-14 | report on a game save gives results with the worst status first. (`test_report_real_save_sorted_worst_first`) | a copy of a game save, the game tables | `report(save, T)` | a list of `Finding` objects in the order Dangerous, Risky, Safe | REQ-SE-23 | saves, gamedata |
| SE-CHECK-15 | `ability_status` for each class of move. (`test_ability_status_kit_classes`) | A fake table. It has a class kit and a weapon tree. | 4 moves. A class move, a weapon move, a different known move, and an unknown id. | Safe, Safe, Risky, Dangerous | REQ-SE-37 | None |
| SE-CHECK-16 | `report` and the count of learned moves. (`test_report_learned_move_count_boundary`) | `SHOWN_LEARNED` is 7. A fake save with 1 unit | 7 and 8 learned moves | No Units result for 7. 1 Risky result `8 learned moves` for 8 | REQ-SE-37 | None |
| SE-CHECK-17 | `report` with no `SCENARIO_ANCHOR`. (`test_report_scenario_anchor_missing_is_dangerous`) | a fake save without the variable | `report` | 1 Dangerous Story result `missing` | REQ-SE-37 | None |
| SE-CHECK-18 | `report` and the range of `SCENARIO_ANCHOR`. (`test_report_scenario_anchor_range`) | `story_data.json` | -1, 0, the last index, the number of story points | A Dangerous result for -1 and for the number. No result for 0 and the last index | REQ-SE-37 | None |
| SE-CHECK-19 | `item_map_status` gives Dangerous for an item of another category (regression, DEFECT-SE-12). (`test_item_map_status_by_category`) | a fake with 1 medal and 1 material | the medal in the medals. The material in the medals: new, and already there. A category whose table did not load | Safe, Dangerous, Safe, Safe | REQ-SE-49 | None |
| SE-APP-1 | `edit` with no open save sets a status text, returns `False`, and does not call `fn`. (`test_edit_without_save_sets_status_and_returns_false`) | an App on an empty save folder (no save open) | `edit(SAFE, 'x', fn)` | `False`, the status `'No save is open...'`, `fn` not called, no message box | REQ-SE-24 | Tk |
| SE-APP-2 | a change that changes the save adds 1 undo step and sets dirty. (`test_edit_with_change_adds_one_undo_step`) | a game save open, no undo steps | `edit(SAFE, 'gold', gold + 1)` | `True`, 1 undo step, dirty `True`, gold + 1 | REQ-SE-25 | saves, Tk |
| SE-APP-3 | a change that changes nothing adds no undo step (regression, empty undo step). (`test_edit_without_change_adds_no_undo_step`) | a game save open with 1 change (1 undo step) | `edit(SAFE, 'none', a function that does nothing)` | `True`, 1 undo step, the same plaintext | REQ-SE-25 | saves, Tk |
| SE-APP-4 | a change that changes nothing keeps the redo steps (regression, empty undo step). (`test_edit_without_change_keeps_redo_steps`) | A game save open with 1 change. Then undo (1 redo step) | `edit` with a function that does nothing | 1 redo step. Redo gives back the change | REQ-SE-25 | saves, Tk |
| SE-APP-5 | when `fn` stops with an error after a part of its change, `edit` gives back the save as it was before. (`test_edit_failure_undoes_half_change`) | a game save open, not dirty | `fn` changes the gold, then gives `ValueError` | `False`, 1 error message, and the initial plaintext. Dirty `False`, no history, and no undo step | REQ-SE-26 | saves, Tk |
| SE-APP-6 | a `SystemExit` from `fn` (tsunits layout errors) is caught and rolled back like other errors. (`test_edit_failure_with_system_exit_is_caught`) | a game save open | `fn` changes the gold, then gives `SystemExit` | `False`, no `SystemExit` out of `edit`, the initial gold | REQ-SE-26 | saves, Tk |
| SE-APP-7 | a Dangerous change shows a question first. With No, `fn` is not called and no undo step is added. (`test_edit_dangerous_declined_does_nothing`) | a game save open, askyesno answers No | `edit(DANGER, 'x', fn)` | `False`, 1 question, `fn` not called, no undo step | REQ-SE-27 | saves, Tk |
| SE-APP-8 | a restore of the file that is open opens it again: the changes that are not written are gone. (`test_restore_open_file_reopens_it`) | A game save open with 1 change (dirty). A backup before the change | A restore of the open file from that backup | A new `Save` object, not dirty, the previous gold. The question told that the changes are discarded | REQ-SE-28 | saves, Tk |
| SE-APP-9 | a restore that stops before it changes the file (the game runs) keeps the open save and its changes. (`test_restore_failed_without_file_change_keeps_edits`) | A game save open with 1 change. The `game_running` stub answers `True` at the restore | restore | The same `Save` object, dirty. The last dialog is an error | REQ-SE-28 | saves, Tk |
| SE-APP-10 | when the file does not open after the restore, the App has no save and the tabs are empty. (`test_restore_failed_reopen_clears_view`) | A game save open with 1 unit selected. `model.Save` gives an error after the restore | restore | `save` is `None`. The status is `'could not be opened after the restore'`. No unit rows, no unit selection, and an empty variable list | REQ-SE-29 | saves, Tk |
| SE-APP-11 | after an unsatisfactory open, the selections are empty and no action handler gives an error. (`test_handlers_after_failed_open_raise_nothing`) | A game save open. 1 unit, flag, item, variable, order, and issue are selected. The add-item box has an id. The text dialogs are stubs. Then `save` is `None`, and `open_path` gives an error. | Each handler in `HANDLERS`. | No selection in the 6 trees. The issue list is empty, there is no `unit_sel`, and no exception occurs | REQ-SE-29 | saves, Tk |
| SE-APP-12 | `App.edit` gives back the save when the reparse is not satisfactory after a change of `s1` before the reparse. (`test_edit_bad_reparse_after_direct_change_restores_save`) | A game save open. The first reparse gives `ParseError`. The next reparses are correct. | 3 change functions in `App.edit`. These are `insert_unit_record`, `set_map_value` (new key), and `remove_map_entry`. | The result is `False`, with 1 error dialog. The save has the initial plaintext, dirty `False`, no history, and no undo step | REQ-SE-26 | saves, Tk |
| SE-APP-13 | a write to a slot that did not change since it was opened shows 1 question, as before. (`test_write_slot_not_changed_asks_1_time`) | a game save open with 1 change | `write_slot`, the answers are Yes | 1 question and 1 message. The file has the new gold. The backup is not pinned | REQ-SE-44 | saves, Tk |
| SE-APP-14 | if the slot changed since it was opened, `write_slot` first shows the 2 saves and asks (DEFECT-SE-7). (`test_write_slot_changed_since_open_asks_first`) | a game save open with 1 change. Then a different save goes into the slot | `write_slot` with No, and with Yes | the first question tells about the change. No: the slot keeps the newer save, and there is no backup. Yes: the slot has the change, and a pinned backup has the newer save | REQ-SE-44 | saves, Tk |
| SE-APP-15 | `write_slot` does not write to a backup or to a file that is not a slot (DEFECT-SE-8). (`test_write_slot_refuses_a_backup_and_other_files`) | 1 backup | open the save in the backup, change it, `write_slot`. The same with `friend.sav` | 1 message for each, no question, and the bytes of the 2 files do not change | REQ-SE-45 | saves, Tk |
| SE-APP-16 | a slot with a unit value that is not in the limits does not stop the editor (DEFECT-SE-6). (`test_slot_that_does_not_parse_stays_in_the_list`) | a game save open. A second slot with a correct checksum and HP 10000 | `refresh_slots`, "Add unit from another save", and "Compare" with that file | the list shows the slot with `cannot read`. The 2 other actions show an error. The open save stays | REQ-SE-43 | saves, Tk |
| SE-APP-17 | Learn with an empty box changes nothing (DEFECT-SE-11). (`test_learn_with_empty_box_does_nothing`) | a game save open, 1 unit selected, no text in the box | `learn` | no dialog, the save is not dirty | REQ-SE-48 | saves, Tk |
| SE-APP-18 | an item of another category is Dangerous, and a new category clears the box (DEFECT-SE-12). (`test_add_item_of_other_category`) | a game save open, fake tables with 1 medal and 1 material, the category Class medals, and the answer No | `add_item` with the material. Then `switch_items` | 1 question, the save is not dirty, and the box is empty | REQ-SE-49 | saves, Tk |
| SE-APP-19 | Copy to slot and Compare do not show the open slot, also if its path has a different spelling (regression, DEFECT-SE-17). (`test_slot_lists_do_not_show_the_open_slot`) | a slot opened with a path that has `./`. A stub records the lists | `copy_to_slot` and `compare_with('slot')`, no selection | no list has the name of the open slot. The list of Copy to slot has the 9 other slots | REQ-SE-53 | saves, Tk |
| SE-APP-20 | "Save copy as…" does not write in the backup folder (regression, DEFECT-SE-20). (`test_save_copy_refuses_the_backup_folder`) | a game save open, 1 backup | `save_copy` to a new name in the backup, to the backup folder, and to a different folder | 2 messages with `backup folder`, and the backup folder does not change. The copy in the different folder has the bytes of the save | REQ-SE-45 | saves, Tk |

### Traceability matrix

This table shows the tests for each requirement.

| Requirement | Tests |
|---|---|
| REQ-SE-1 | SE-MODEL-1, SE-MODEL-2, SE-MODEL-3, SE-MODEL-4, SE-MODEL-5 |
| REQ-SE-2 | SE-MODEL-6, SE-MODEL-7 |
| REQ-SE-3 | SE-MODEL-8, SE-MODEL-9, SE-MODEL-10, SE-MODEL-11, SE-MODEL-12, SE-MODEL-35 |
| REQ-SE-4 | SE-MODEL-13, SE-MODEL-14, SE-MODEL-16 |
| REQ-SE-5 | SE-MODEL-15 |
| REQ-SE-6 | SE-MODEL-17, SE-MODEL-18, SE-MODEL-19, SE-MODEL-20, SE-MODEL-30 |
| REQ-SE-7 | SE-MODEL-29, SE-MODEL-30, SE-MODEL-31 |
| REQ-SE-8 | SE-MODEL-26, SE-MODEL-27, SE-MODEL-28, SE-MODEL-31, SE-MODEL-38 |
| REQ-SE-9 | SE-MODEL-21, SE-MODEL-22, SE-MODEL-23, SE-MODEL-24, SE-MODEL-25, SE-MODEL-32 |
| REQ-SE-10 | SE-MODEL-33, SE-MODEL-34 |
| REQ-SE-11 | SE-STORY-1, SE-STORY-2, SE-STORY-3, SE-STORY-14 |
| REQ-SE-12 | SE-STORY-14, SE-STORY-15, SE-STORY-16 |
| REQ-SE-13 | SE-STORY-9, SE-STORY-10, SE-STORY-11, SE-STORY-12, SE-STORY-13, SE-STORY-17, SE-STORY-18 |
| REQ-SE-14 | SE-STORY-4, SE-STORY-5, SE-STORY-6, SE-STORY-7, SE-STORY-8, SE-STORY-19 |
| REQ-SE-15 | SE-SAFE-1, SE-SAFE-2, SE-SAFE-3, SE-SAFE-16, SE-SAFE-24 |
| REQ-SE-16 | SE-SAFE-4, SE-SAFE-5 |
| REQ-SE-17 | SE-SAFE-6, SE-SAFE-7, SE-SAFE-8, SE-SAFE-9, SE-SAFE-10, SE-SAFE-18, SE-SAFE-22 |
| REQ-SE-18 | SE-SAFE-11, SE-SAFE-12, SE-SAFE-13, SE-SAFE-14, SE-SAFE-15 |
| REQ-SE-19 | SE-SAFE-16, SE-SAFE-17, SE-SAFE-18, SE-SAFE-19, SE-SAFE-20 |
| REQ-SE-20 | SE-SAFE-21, SE-SAFE-22, SE-SAFE-23, SE-SAFE-24 |
| REQ-SE-21 | SE-SAFE-25, SE-SAFE-26 |
| REQ-SE-22 | SE-CHECK-1, SE-CHECK-2, SE-CHECK-3, SE-CHECK-4, SE-CHECK-5, SE-CHECK-6 |
| REQ-SE-23 | SE-CHECK-7, SE-CHECK-8, SE-CHECK-9, SE-CHECK-10, SE-CHECK-11, SE-CHECK-12, SE-CHECK-13, SE-CHECK-14 |
| REQ-SE-24 | SE-APP-1 |
| REQ-SE-25 | SE-APP-2, SE-APP-3, SE-APP-4 |
| REQ-SE-26 | SE-APP-5, SE-APP-6, SE-APP-12 |
| REQ-SE-27 | SE-APP-7 |
| REQ-SE-28 | SE-APP-8, SE-APP-9 |
| REQ-SE-29 | SE-APP-10, SE-APP-11 |
| REQ-SE-30 | SE-SAFE-30, SE-SAFE-31, SE-SAFE-32 |
| REQ-SE-31 | SE-SAFE-27, SE-SAFE-28 |
| REQ-SE-32 | SE-SAFE-29 |
| REQ-SE-33 | SE-SAFE-33, SE-SAFE-34 |
| REQ-SE-34 | SE-MODEL-39, SE-MODEL-40, SE-MODEL-41, SE-MODEL-42, SE-MODEL-43, SE-MODEL-44, SE-MODEL-45, SE-MODEL-46, SE-MODEL-47, SE-MODEL-48 |
| REQ-SE-35 | SE-MODEL-49, SE-MODEL-50, SE-MODEL-51, SE-MODEL-52, SE-MODEL-53 |
| REQ-SE-36 | SE-MODEL-36, SE-MODEL-37 |
| REQ-SE-37 | SE-CHECK-15, SE-CHECK-16, SE-CHECK-17, SE-CHECK-18 |
| REQ-SE-38 | SE-STORY-23, SE-STORY-24, SE-STORY-25, SE-STORY-26, SE-STORY-27, SE-STORY-28 |
| REQ-SE-39 | SE-STORY-20, SE-STORY-21, SE-STORY-22 |
| REQ-SE-40 | SE-MODEL-54 |
| REQ-SE-41 | SE-REC-1 |
| REQ-SE-42 | SE-MODEL-55, SE-MODEL-56 |
| REQ-SE-43 | SE-MODEL-57, SE-APP-16 |
| REQ-SE-44 | SE-SAFE-35, SE-SAFE-36, SE-SAFE-37, SE-SAFE-38, SE-APP-13, SE-APP-14 |
| REQ-SE-45 | SE-SAFE-39, SE-SAFE-40, SE-SAFE-41, SE-APP-15, SE-APP-20 |
| REQ-SE-46 | SE-SAFE-29, SE-SAFE-42, SE-SAFE-43, SE-SAFE-45 |
| REQ-SE-47 | SE-SAFE-44 |
| REQ-SE-48 | SE-MODEL-58, SE-MODEL-59, SE-APP-17 |
| REQ-SE-49 | SE-CHECK-19, SE-APP-18 |
| REQ-SE-50 | SE-FEAT-1, SE-FEAT-2, SE-FEAT-3, SE-FEAT-4, SE-FEAT-5, SE-FEAT-6 |
| REQ-SE-51 | SE-TOOL-1, SE-TOOL-2, SE-TOOL-3, SE-TOOL-4, SE-TOOL-7, SE-TOOL-8, SE-TOOL-9 |
| REQ-SE-52 | SE-TOOL-5, SE-TOOL-6 |
| REQ-SE-53 | SE-SAFE-46, SE-APP-19 |
| REQ-SE-54 | SE-MODEL-60, SE-CHECK-5 |

# Part 2: Lua hooks

### Lua hooks: stub-based unit tests

These tests examine the Lua hooks of 4 mods:

- `mods/dragan_trap/src/battlebase_append.lua` (Blasting Charge and Sticky Charge)
- `mods/landroi_heroic_end/src/battlebase_append.lua` (Heroic End)
- `mods/d_hooks/src/battlebase_append.lua` (the side of the units that Puppet Master and Pull Strings summon)
- `mods/b2_hooks/src/battlebase_append.lua` (only Winter's Touch)

The tests use a stub game environment (`tests/lua/stubs.lua`). Each test gets a new environment and a new copy of the mod. Thus, no test changes the result of a different test, and the sequence of the tests is not important. Each Lua test runs in a different Lua process. Pytest runs each Lua test as 1 pytest test (`tests/lua/test_lua_hooks.py`).

#### Requirements

The requirements come from the code comments and from the `note` of each `mod.json` file.

- REQ-LUA-1: When Dragan (`UNIT_MASTER_CH_N105`) uses Blasting Charge, the hook records a trap on the target tile.
- REQ-LUA-2: Each wrapper calls the initial function 1 time with the same arguments. It returns the value of the initial function. Heroic End is different (REQ-LUA-21).
- REQ-LUA-3: When a unit steps on a tile with a recorded trap, the trap blasts 1 time. Then the hook removes the record.
- REQ-LUA-4: The blast damages each living enemy at a distance of 0 or 1. The damage is 15% of the max HP, with a minimum of 1.
- REQ-LUA-5: The blast starts a fire on the trap tile and on its 4 neighbors.
- REQ-LUA-6: If the tile of the unit on the trap is not known (`nil` or an error), no blast occurs. No error goes to the game.
- REQ-LUA-7: The hooks ignore errors in single effect, damage, and fire calls.
- REQ-LUA-8: The hooks catch the other errors and write them to the release log. The game continues.
- REQ-LUA-9: When Dragan uses Sticky Charge, each living target with the `DELAY_DAMAGE` status (34) gets a mark. The mark has the tile and the HP of the unit. A target is on the target tile, or it is in `GetDamageInfo()`. The hook reads only status 34. If the status read gives an error, the unit gets no mark, and no error goes to the game.
- REQ-LUA-10: While the status is on the unit, the mark follows the tile and the HP of the unit. If the tile is `nil`, the mark keeps the last tile.
- REQ-LUA-11: If the status is gone and the unit is dead or has less HP, the charge detonated. The check starts a fire on the last tile and its 4 neighbors. Then it removes the mark.
- REQ-LUA-12: If the status is gone and the HP is equal or higher, the charge is defused. The check writes a log line, starts no fire, and removes the mark.
- REQ-LUA-13: An error does not remove a mark immediately. An error in the status read, the tile read, or the HP read is an error. After 3 errors in sequence, the check removes the mark and writes 1 log line. It starts no fire. A check without an error sets the count to 0.
- REQ-LUA-14: An error for 1 unit does not stop the check of the other units.
- REQ-LUA-15: The check runs after the initial function in 5 wrappers: `CheckTrapAndSlipAfterAction`, `AutoAttackImpl`, `DamageUnitsTrigger`, `OnPreStartActiveUnitCommandSelect`, and `OnEndActiveUnitTurn`.
- REQ-LUA-16: Heroic End starts only when the active unit is Landroi (`UNIT_MASTER_CH_N008`) and `InfoGopId` is `BATTLE_ABILITY_POWER_SHOOT_N008P`. Else the hook does nothing and returns the value of the initial function.
- REQ-LUA-17: First, the initial function runs. Then each living ally in team A gets the 2 buff sets, set A and then set B. Landroi gets no buffs.
- REQ-LUA-18: If Landroi is dead after the attack of the skill, the hook writes "fell from the attack of the skill". It does not do the fallback.
- REQ-LUA-19: If Landroi is alive, the hook applies damage equal to his current HP. It does this only when the HP is more than 0.
- REQ-LUA-20: After the fallback damage, if Landroi is dead, the hook calls `RequestUpdatePlayerInfo` and `CheckTriggerHPZeroFromSlipDamage`. If `CheckTriggerHPZeroFromSlipDamage` gives `false`, the hook calls `CheckHpZero`. If Landroi is alive, the hook writes a log line.
- REQ-LUA-21: When Heroic End starts, the hook returns 0. Thus, the turn of Landroi ends.
- REQ-LUA-22: The Heroic End hook catches each error and writes "heroic end: error" to the log. The error does not go to the game.
- REQ-LUA-23: The hooks write to the log through `TSMOD_RLOG` of their own environment. If `TSMOD_RLOG` is not there, the hooks write nothing. If `TSMOD_RLOG` gives an error, the error does not go to the game.
- REQ-LUA-24: Each `mods/*/src/*.lua` file compiles with Lua 5.1.
- REQ-LUA-25: The test tools find each Lua test. The test IDs that `CASE_RE` finds are equal to the test IDs that `runner.lua FILE list` gives, in the same sequence, with no duplicate. The mutation text occurs 1 time in the mod file, also with CRLF line ends.
- REQ-LUA-26: A unit that appears in the Puppet Master action of Idore, or in an action of the Hierophant of the player, goes to team A. The puppets of an enemy Hierophant stay in team B.
- REQ-LUA-27: The hook uses its list of units only for the action of the unit that started it. A Quietus of the Hierophant does not move new enemies to team A.
- REQ-LUA-28: After a resumed battle, the Lua state is new. The hook knows the Hierophant of the player from team A and the unit ID `UNIT_MASTER_CH_N201P`. An error in this read does not go to the game.
- REQ-LUA-29: Winter's Touch makes water and ice on the 13 squares at a distance of 0 to 2 from Plinius (`UNIT_MASTER_CH_M103`, the unit name or the unit ID). It does nothing at the end of an action of a different unit. An error in the read of the unit ID does not go to the game.

#### Equivalence classes and boundary values

This table gives the classes for each input. A boundary value is the last value of 1 class or the first value of the next class.

| Input | Classes | Boundary values in the tests |
|---|---|---|
| Error count of a mark | 0 to 2: keep. 3 or more: remove. A tile, HP, or status read error counts. | 2 (keep) and 3 (remove). Tile read: DT-31, DT-32. Status read: DT-45, DT-44. 1 is a value in the class. |
| HP after the status is gone | Less: detonated. Equal or more: defused. | 39 and 40 (HP at the mark is 40). 45 is a value in the class. |
| Unit condition | Dead, alive | Both |
| Status `DELAY_DAMAGE` | On the unit, gone, read error | All 3 |
| Status argument of `IsStatusEffectTriggered` | 34: the stub gives the status. Other values: the stub gives `false`. | 34 (DT-46) |
| Tile of a unit | `nil`, correct tile, read error | All 3 |
| Distance from the trap | 0 or 1: damage. 2 or more: no damage. | 1 and 2 (also the diagonal tile, distance 2) |
| Blast damage | Less than 1: 1. Else 15% of the max HP. | Max HP 5 (0.75, thus 1) and max HP 100 (15) |
| `PercentHp` | 0: no damage. More than 0: damage. | 0 |
| Active unit | Dragan or Landroi, a different unit | Both |
| `InfoGopId` | Correct value, a different value, `l_SelectedAttackInfo` is `nil` | All 3 |
| HP of Landroi before the fallback | 0: no damage. 1 or more: damage. | 0 and 1 |
| Status of Landroi | `nil`, correct | Both |
| Allies | Alive, dead, Landroi in the list, enemies | All 4 |
| Result of `CheckTriggerHPZeroFromSlipDamage` | `true`, `false` | Both |
| `TSMOD_RLOG` | Not there, there, gives an error, only in `_G` | All 4 |
| Stub game function | Gives a value, gives an error | Both |
| Unit that starts the action (Puppet Master hook) | Idore, the Hierophant of the player, an enemy Hierophant, a different unit | All 4 |
| Lua state (Puppet Master hook) | The same battle, a resumed battle | Both |

#### Tests

This table gives each test. "Pre" is the precondition. The initial `CheckTrapAndSlipAfterAction` function gives 7, and the initial `activationTrap` function gives 2.

| ID | Summary | Pre | Input | Expected | REQ |
|---|---|---|---|---|---|
| LUA-DT-1 | Record of a trap | No traps | Dragan, Blasting Charge, target (3, 4) | 1 trap at (3, 4), log line | 1 |
| LUA-DT-2 | Return value of the initial function | Initial function gives 7 | Dragan, Blasting Charge | 7, 1 call of the initial function | 2 |
| LUA-DT-3 | Wrong unit | No traps | A different unit | No trap, 7 | 1 |
| LUA-DT-4 | No attack information | `l_SelectedAttackInfo` is `nil` | Dragan | No trap, no log line, 7 | 1 |
| LUA-DT-5 | No target tile | Target is `nil` | Dragan, Blasting Charge | No trap, no error | 1 |
| LUA-DT-6 | Error in the target read | Target read gives an error | Dragan, Blasting Charge | Error log line, 7 | 2, 8 |
| LUA-DT-7 | Blast fire | Trap at (3, 4) | Step on (3, 4) | Fire on 5 tiles, trap removed | 3, 5 |
| LUA-DT-8 | No trap on the tile | Trap at (3, 4) | Step on (6, 6) | No fire, no damage, 2 | 2, 3 |
| LUA-DT-9 | Tile is `nil` | Trap at (3, 4) | Tile of the unit is `nil` | No fire, no error, trap stays | 6 |
| LUA-DT-10 | Error in the tile read | Trap at (3, 4) | Tile read gives an error | 2, no fire | 2, 6 |
| LUA-DT-11 | Damage quantity | Max HP 100 | Step on the trap | `ApplyDamage` with 15 | 4 |
| LUA-DT-12 | Distance boundary | Enemies at distance 0, 1, 2 | Step on the trap | Damage at distance 0 and 1 only | 4 |
| LUA-DT-13 | Dead enemy | Dead enemy at distance 1 | Step on the trap | No damage on the dead enemy | 4 |
| LUA-DT-14 | Minimum damage | Max HP 5 | Step on the trap | `ApplyDamage` with 1 | 4 |
| LUA-DT-15 | `PercentHp` is 0 | HP 0, `PercentHp` 0 | Step on the trap | No damage, fire, no error | 4, 8 |
| LUA-DT-16 | Error in 1 damage call | Damage gives an error for 1 unit | Step on the trap | Fire on 5 tiles, no error log | 7 |
| LUA-DT-17 | Trap blasts 1 time | Trap at (3, 4) | Step 2 times | 5 fire calls in total | 3 |
| LUA-DT-18 | Error in the blast | `GetUnitStatus` gives an error | Step on the trap | Error log line, 2 | 2, 8 |
| LUA-DT-19 | Mark on the target tile | Enemy with status, HP 40 | Dragan, Sticky Charge | Mark with tile and HP 40 | 9 |
| LUA-DT-20 | No status | Enemy without status | Dragan, Sticky Charge | No mark | 9 |
| LUA-DT-21 | Dead target | Dead enemy with status | Dragan, Sticky Charge | No mark | 9 |
| LUA-DT-22 | Target from damage information | Ally in `GetDamageInfo()` | Dragan, Sticky Charge | Mark at the tile of the ally | 9 |
| LUA-DT-23 | Wrong unit | Enemy with status | A different unit | No mark, 7 | 9 |
| LUA-DT-24 | Status on the unit | Unit moved, HP 35 | Check | Mark follows, `Err` 0, no fire | 10 |
| LUA-DT-25 | Detonated | Status gone | HP 39 (1 less) | Fire on 5 tiles, mark removed | 11 |
| LUA-DT-26 | Defused, equal HP | Status gone | HP 40 | Defuse log line, no fire | 12 |
| LUA-DT-27 | Defused, more HP | Status gone | HP 45 | Defuse log line, no fire | 12 |
| LUA-DT-28 | Dead unit | Unit dead, tile `nil` | Check | Fire on the last tile | 11 |
| LUA-DT-29 | Tile is `nil` | Status on the unit | Tile `nil` | Mark keeps the tile, `Err` 0 | 10 |
| LUA-DT-30 | 1 error | Tile read gives an error | 1 check | Mark stays, `Err` 1 | 13 |
| LUA-DT-31 | 2 errors | Tile read gives an error | 2 checks | Mark stays, `Err` 2 | 13 |
| LUA-DT-32 | 3 errors | Tile read gives an error | 3 checks | Mark removed, 1 log line | 13 |
| LUA-DT-33 | Count goes to 0 | Tile read gives an error | 2 errors, 1 good check, 2 errors | Mark stays, `Err` 2 | 13 |
| LUA-DT-34 | Errors stay with 1 unit | 2 marks. 1 tile read gives an error. | Check | Fire for the other unit. Its mark is removed. `Err` 1 for the unit with the error | 14 |
| LUA-DT-35 | Error in the status read | Status read gives an error | 1 check | Mark stays, `Err` 1, no defuse log line (regression, DEFECT-LUA-1) | 13 |
| LUA-DT-36 | `AutoAttackImpl` | Mark detonated | Call | 11, check after the initial function | 2, 15 |
| LUA-DT-37 | `DamageUnitsTrigger` | Mark detonated | Call with 2 arguments | 12, check after the initial function | 2, 15 |
| LUA-DT-38 | `OnPreStartActiveUnitCommandSelect` | Mark detonated | Call | 13, check after the initial function | 2, 15 |
| LUA-DT-39 | `OnEndActiveUnitTurn` | Mark detonated | Call | 14, check after the initial function | 2, 15 |
| LUA-DT-40 | `CheckTrapAndSlipAfterAction` | Mark detonated | Call | 7, check after the initial function | 2, 15 |
| LUA-DT-41 | No log function | `TSMOD_RLOG` is `nil` | Step on the trap | 2, fire on 5 tiles | 23 |
| LUA-DT-42 | Log function gives an error | `TSMOD_RLOG` gives an error | Step on the trap | 2, fire on 5 tiles | 23 |
| LUA-DT-43 | Log function only in `_G` | `TSMOD_RLOG` only in `_G` | Step on the trap | No call to the `_G` function | 23 |
| LUA-DT-44 | 3 errors in the status read (boundary: remove) | E1 has a mark with HP 40. The HP of E1 is 30. The status read gives an error. | 3 checks | Mark removed, 1 log line "unit removed: E1 boom", no fire, no defuse log line | 13 |
| LUA-DT-45 | 2 errors in the status read, then a good read (boundary: keep) | E1 has a mark with HP 40. The HP of E1 is 30. The status read gives an error. | 2 checks with an error. Then 1 check with the status. | Mark stays, `Err` 0, `Hp` 30, no fire, no log line | 13 |
| LUA-DT-46 | The hook reads only status 34 (mock: call record) | E1 on the target tile with the status | Dragan, Sticky Charge. Then 1 check. | E1 has a mark. Each `IsStatusEffectTriggered` call has E1 and 34. 2 calls or more | 9 |
| LUA-DT-47 | Error in the status read at the mark | E1 on the target tile with the status. Status read gives an error | Dragan, Sticky Charge | 7, no mark, no error log line, 1 status read | 9 |
| LUA-HE-1 | Wrong unit | Battle | A different unit | 7, no action | 16 |
| LUA-HE-2 | Wrong `InfoGopId` | Battle | Landroi, a different `InfoGopId` | 7, no action | 16 |
| LUA-HE-3 | No attack information | `l_SelectedAttackInfo` is `nil` | Landroi | 7, no action, no error | 16 |
| LUA-HE-4 | Return value 0 | Initial function gives 7 | Landroi, Heroic End | 0, 1 call of the initial function | 2, 21 |
| LUA-HE-5 | Initial function runs first | Battle | Landroi, Heroic End | Initial function before the buffs | 17 |
| LUA-HE-6 | Buffs on allies | 2 living allies | Landroi, Heroic End | Set A, then set B, on each ally | 17 |
| LUA-HE-7 | Dead ally | 1 ally dead | Landroi, Heroic End | No buffs on the dead ally | 17 |
| LUA-HE-8 | No buffs on Landroi | Only Landroi in team A | Landroi, Heroic End | No buffs | 17 |
| LUA-HE-9 | No buffs on enemies | 1 enemy | Landroi, Heroic End | No buffs on the enemy | 17 |
| LUA-HE-10 | Ally tile is `nil` | 1 ally without tile | Landroi, Heroic End | Buffs, 1 effect, no error | 7, 17 |
| LUA-HE-11 | Error in the effect | Effect call gives an error | Landroi, Heroic End | Buffs and KO continue | 7 |
| LUA-HE-12 | No unit list | `GetUnitNameList` gives `nil` | Landroi, Heroic End | No buffs, damage on Landroi, 0 | 17, 19 |
| LUA-HE-13 | Landroi fell from the attack | Landroi dead | Landroi, Heroic End | Log line, no fallback calls | 18 |
| LUA-HE-14 | Fallback damage | Landroi HP 30 | Landroi, Heroic End | `ApplyDamage` with 30 | 19 |
| LUA-HE-15 | HP 1 | Landroi HP 1 | Landroi, Heroic End | `ApplyDamage` with 1 | 19 |
| LUA-HE-16 | HP 0, not dead | Landroi HP 0 | Landroi, Heroic End | No damage, "alive" log line | 19, 20 |
| LUA-HE-17 | No status | `GetUnitStatus` gives `nil` | Landroi, Heroic End | No damage, no error, 0 | 19 |
| LUA-HE-18 | KO through `CheckHpZero` | `CheckTriggerHPZeroFromSlipDamage` gives `false` | Landroi, Heroic End | Down log line, `CheckHpZero` 1 time | 20 |
| LUA-HE-19 | KO through `CheckTriggerHPZeroFromSlipDamage` | `CheckTriggerHPZeroFromSlipDamage` gives `true` | Landroi, Heroic End | No `CheckHpZero` | 20 |
| LUA-HE-20 | Alive after the damage | Damage does not kill | Landroi, Heroic End | "alive" log line, 0 | 20 |
| LUA-HE-21 | Error in a buff | `AddBuffDebuffToUnit` gives an error | Landroi, Heroic End | 0, error log line | 22 |
| LUA-HE-22 | Error in the damage | `ApplyDamage` gives an error | Landroi, Heroic End | 0, error log line | 22 |
| LUA-HE-23 | No log function | `TSMOD_RLOG` is `nil` | Landroi, Heroic End | 0, buffs, KO | 23 |
| LUA-HE-24 | Log function gives an error | `TSMOD_RLOG` gives an error | Landroi, Heroic End | 0, buffs, KO | 23 |
| LUA-HE-25 | Error in the initial function | Initial function gives an error | Landroi, Heroic End | Error goes to the caller, no buffs | 2 |
| LUA-PM-1 | Puppet Master | Idore, 1 enemy | Puppet Master, the Hierophant appears | Hierophant in team A, enemy in team B, 15 and 7 | 2, 26 |
| LUA-PM-2 | Pull Strings | Hierophant in team A | A move of the Hierophant, a puppet appears | Puppet in team A | 26 |
| LUA-PM-3 | Quietus in the turn of the Hierophant | Hierophant in team A | Quietus, a new enemy appears, then an action of an enemy | New enemy stays in team B (regression, DEFECT-LUA-2) | 27 |
| LUA-PM-4 | Quietus, then a move | Hierophant in team A | Quietus, then a move, a puppet appears | Puppet in team A | 26, 27 |
| LUA-PM-5 | Resumed battle | New Lua state, Hierophant in team A | A move of the Hierophant, a puppet appears | Puppet in team A (regression, DEFECT-LUA-3) | 28 |
| LUA-PM-6 | Enemy Hierophant | 2 enemies, IDs `N201_2` and `N201P` | A move of each, a unit appears | New units stay in team B | 26 |
| LUA-PM-7 | Different unit in team A | 1 ally | A move, an enemy appears | Enemy stays in team B | 26 |
| LUA-PM-8 | Error in the team read | Hierophant in team A | `GetTeamId` gives an error | 15 and 7, no error to the game | 28 |
| LUA-PM-9 | Second summon with the same unit name | The first Hierophant fell and is not in the unit list | Puppet Master, a new unit with the same name appears | New unit in team A (regression, DEFECT-LUA-4) | 26 |
| LUA-PM-10 | Unit in team A that is new in the list | Hierophant in team A, not in the list at the start of the action | Puppet Master, the Hierophant is in the list again | No second call of `ChangeUnitFriendlyType` | 26 |
| LUA-WT-1 | Winter's Touch | Plinius at (5, 5) | The end of Winter's Touch | 13 squares with water and ice, 7 | 2, 29 |
| LUA-WT-2 | Different unit | 1 enemy, the game keeps the move of Plinius | The end of an action of the enemy | No water, no ice, 7 (regression, DEFECT-LUA-5) | 29 |
| LUA-WT-3 | Different unit name for Plinius | A unit with the unit ID of Plinius | The end of Winter's Touch | 13 squares with ice | 29 |
| LUA-WT-4 | Error in the read of the unit ID | 1 enemy, `GetUnitGopId` gives an error | The end of an action of the enemy | No ice, 7 | 29 |
| LUA-SYN-1 to LUA-SYN-75 | Syntax check | `luac5.1` next to `lua5.1`, or `luac5.1` on the PATH | `luac5.1 -p` on 1 file | Exit code 0 | 24 |
| `test_case_ids_match_runner[dragan]` | Test IDs of `test_dragan.lua` | Lua 5.1 | `runner.lua test_dragan.lua list` | Equal to the `CASE_RE` IDs, same sequence, no duplicate | 25 |
| `test_case_ids_match_runner[heroic_end]` | Test IDs of `test_heroic_end.lua` | Lua 5.1 | `runner.lua test_heroic_end.lua list` | Equal to the `CASE_RE` IDs, same sequence, no duplicate | 25 |
| `test_case_ids_match_runner[puppet_master]` | Test IDs of `test_puppet_master.lua` | Lua 5.1 | `runner.lua test_puppet_master.lua list` | Equal to the `CASE_RE` IDs, same sequence, no duplicate | 25 |
| `test_case_ids_match_runner[winters_touch]` | Test IDs of `test_winters_touch.lua` | Lua 5.1 | `runner.lua test_winters_touch.lua list` | Equal to the `CASE_RE` IDs, same sequence, no duplicate | 25 |
| `test_mutant_text_occurs_once[mutant-<case>-<n>]` | The mutation text occurs 1 time (1 test for each mutant, 21 tests) | No Lua is necessary | The mod file, with CRLF changed to LF | Count is 1 | 25 |

#### Traceability matrix

This matrix gives the tests for each requirement. Each requirement has a minimum of 1 test.

| Requirement | Tests |
|---|---|
| REQ-LUA-1 | DT-1, DT-3, DT-4, DT-5 |
| REQ-LUA-2 | DT-2, DT-6, DT-8, DT-10, DT-18, DT-36 to DT-40, HE-4, HE-25, PM-1 |
| REQ-LUA-3 | DT-7, DT-8, DT-17 |
| REQ-LUA-4 | DT-11, DT-12, DT-13, DT-14, DT-15 |
| REQ-LUA-5 | DT-7 |
| REQ-LUA-6 | DT-9, DT-10 |
| REQ-LUA-7 | DT-16, HE-10, HE-11 |
| REQ-LUA-8 | DT-6, DT-15, DT-18 |
| REQ-LUA-9 | DT-19, DT-20, DT-21, DT-22, DT-23, DT-46, DT-47 |
| REQ-LUA-10 | DT-24, DT-29 |
| REQ-LUA-11 | DT-25, DT-28 |
| REQ-LUA-12 | DT-26, DT-27 |
| REQ-LUA-13 | DT-30, DT-31, DT-32, DT-33, DT-35, DT-44, DT-45 |
| REQ-LUA-14 | DT-34 |
| REQ-LUA-15 | DT-36, DT-37, DT-38, DT-39, DT-40 |
| REQ-LUA-16 | HE-1, HE-2, HE-3 |
| REQ-LUA-17 | HE-5, HE-6, HE-7, HE-8, HE-9, HE-10, HE-12 |
| REQ-LUA-18 | HE-13 |
| REQ-LUA-19 | HE-12, HE-14, HE-15, HE-16, HE-17 |
| REQ-LUA-20 | HE-16, HE-18, HE-19, HE-20 |
| REQ-LUA-21 | HE-4 |
| REQ-LUA-22 | HE-21, HE-22 |
| REQ-LUA-23 | DT-41, DT-42, DT-43, HE-23, HE-24 |
| REQ-LUA-24 | SYN-1 to SYN-75 |
| REQ-LUA-25 | `test_case_ids_match_runner[dragan]`, `test_case_ids_match_runner[heroic_end]`, `test_case_ids_match_runner[puppet_master]`, `test_case_ids_match_runner[winters_touch]`, `test_mutant_text_occurs_once` |
| REQ-LUA-26 | PM-1, PM-2, PM-4, PM-6, PM-7, PM-9, PM-10 |
| REQ-LUA-27 | PM-3, PM-4 |
| REQ-LUA-28 | PM-5, PM-8 |
| REQ-LUA-29 | WT-1, WT-2, WT-3, WT-4 |

#### Mutation check

The mutation tests copy the mod file to a temporary folder and change 1 part. Each test in this list gives a FAIL result on its mutant. Thus, these tests are not tautological. The pytest ID of each mutant is `mutant-<case>-<n>`, because 1 test can have 2 mutants. Before the mutation test finds the text, it changes CRLF to LF.

| Test | Change in the copy |
|---|---|
| LUA-DT-32 | `TSMOD_SC_MAX_ERR = 3` changes to 4 |
| LUA-DT-31 | The limit changes to `TSMOD_SC_MAX_ERR - 1` |
| LUA-DT-9 | The `pos == nil` guard is removed |
| LUA-DT-29 | The `p ~= nil` guard is removed |
| LUA-DT-12 | The blast distance changes from 1 to 2 |
| LUA-DT-26 | `hp < m.Hp` changes to `hp <= m.Hp` |
| LUA-DT-35 | The DEFECT-LUA-1 repair is removed: a status read with an error gives "status gone" (`if not oks then s = false end`) |
| LUA-DT-44 | The same change as for LUA-DT-35 |
| LUA-DT-46 | The hook calls `IsStatusEffectTriggered` without the status argument |
| LUA-DT-46 | The status changes from 34 to 35 |
| LUA-HE-13 | The `return` after the "fell from the attack" log line is removed |
| LUA-HE-4 | `return 0` changes to `return r` |
| LUA-HE-8 | The `u ~= TSMOD_HE_UNIT` condition is removed |
| LUA-HE-15 | `st.Hp > 0` changes to `st.Hp > 1` |
| LUA-PM-3 | The DEFECT-LUA-2 repair is removed: the hook does not compare the unit |
| LUA-PM-5 | The DEFECT-LUA-3 repair is removed: the hook does not read the team and the unit ID |
| LUA-PM-6 | The hook reads only the unit ID, not the team |
| LUA-PM-9 | The DEFECT-LUA-4 repair is removed: the hook does not read the team of a unit name from before |
| LUA-PM-10 | The hook does not use its list of moved units |
| LUA-WT-2 | The DEFECT-LUA-5 repair is removed: the hook does not examine the unit |
| LUA-WT-3 | The hook reads only the unit name, not the unit ID |

#### Defects

DEFECT-LUA-1 was in `mods/dragan_trap/src/battlebase_append.lua:90-93`. The function `tsmod_sc_has()` changed an error of `IsStatusEffectTriggered` to "status gone". Thus, 1 status read with an error removed the Sticky Charge mark immediately. The repair adds `tsmod_sc_read()`, which returns the error. Thus, `tsmod_sc_check_one()` returns `false` and the error, and the check counts the error (REQ-LUA-13). At the mark, an error gives no mark (REQ-LUA-9). Thus, LUA-DT-35 has no `xfail` mark.

The `IsStatusEffectTriggered` stub gives the `sticky` field only when the status argument is 34 (`stubs.DELAY_DAMAGE`). For each other value, it gives `false`.

DEFECT-LUA-2 was in `mods/d_hooks/src/battlebase_append.lua`. When the summoned Hierophant used a Quietus, the hook kept a list of the units in the battle, and no function removed it. The next action of a different unit then moved each new enemy to the team of the player. The repair keeps the name of the unit with the list (REQ-LUA-27).

DEFECT-LUA-3 was in the same file. After a resumed battle, the hook did not know the Hierophant of the player, and her puppets were enemies. The repair reads the team and the unit ID (REQ-LUA-28).

DEFECT-LUA-4 was in the same file. When a new summon had the unit name of a summon that fell before in the same battle, it stayed an enemy. The repair reads the team of a unit with such a name (REQ-LUA-26). It is not known if the game uses a name again.

DEFECT-LUA-5 was in `mods/b2_hooks/src/battlebase_append.lua`. Winter's Touch did not examine the unit. If the game kept the move of Plinius until the action of a different unit, the ground around that unit froze. The repair reads the unit name and the unit ID (REQ-LUA-29). It is not known if this condition occurs in the game.

The repairs of DEFECT-LUA-2 to DEFECT-LUA-5 have only stub tests. No test in the game shows them (review, 2026-12-31).

# Part 3: build tools

The tests in `tests/tools/test_build_tools.py` examine the tools that build the mod and the release. Stubs replace the game pak, `luac5.1`, `repak`, and UAssetGUI. The tests write only in a temporary folder. The docstring of each test gives its ID, its input, and its result.

| Tool | Requirement | Tests |
|---|---|---|
| `tools/build_mod.py` | A build removes only its own files, and only after it finds each source file. It stops in a folder that is not for builds. | BT-1, BT-2, BT-3 |
| `tools/build_mod.py` | After an error of `repak`, the folder `stage` is there again. | BT-4 |
| `tools/build_mod.py` | A compiled script does not contain the folder of the person who builds. | BT-5 |
| `tools/build_mod.py` | The build reads `mod.json` as UTF-8. It writes each decimal value as a 32-bit float. | BT-6, BT-7 |
| `tools/build_mod.py`, `tools/char_sheet.py` | On Windows, a mod folder or a build on a different drive than the tools does not stop the tool. | BT-27, BT-28 |
| `tools/verify_stage.py`, `tools/kit_audit.py` | The exit code is 0 only if the tool examined tables and found no problem (`verify_stage.py`). No stage folder is an error. | BT-8, BT-9, BT-10, BT-11 |
| `tools/make_release.py` | The tool does not remove backups that the editor made in the release folder. It makes no release without a pak. | BT-12, BT-13, BT-14 |
| `mods/npc_prohibit/make_mod.py` | Without the decompiled scripts, the generator writes nothing. | BT-15, BT-16 |
| `tools/gen_recruit.py` | Each target of a tree ability is in a table or in the spec. | BT-17, BT-18 |
| `mods/cut_battles/maps/*.py` | An error of UAssetGUI stops the script. An old level is not a success. If `UAssetGUI.exe` is not there, no file changes. (`tools/make_trap_bomb.py` has the same repairs. BT-26 examines only the last one, because the tool reads files of the game.) | BT-19, BT-20, BT-24, BT-25, BT-26 |
| `tools/paths.py` | The tools find the saves if Windows keeps Documents in a different folder. | BT-21, BT-22 |
| `tools/wbmap.py` | A block that the tool cannot read does not stop the grid. | BT-23 |
