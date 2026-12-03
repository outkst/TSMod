# Saves for the tests

Put copies of your Triangle Strategy saves in this folder. The save editor tests in `tests/saveeditor/` read
them, together with the 2 saves in `tests/fixtures/saves/`. Thus, all tests run without your saves. Your saves
give more test data.

Git ignores all files in this folder, but not this README. Thus, your saves do not go into the repository.

## Find your saves

The game keeps its saves in a `SaveGames` folder. The `<id>` folder in each path is a number, the Steam ID of your
account. Triangle Strategy is a Windows game. On Linux and macOS, it runs in a compatibility layer.
That layer keeps a Windows folder structure for the game.

| System | Folder |
|---|---|
| Windows | `%USERPROFILE%\Documents\My Games\TRIANGLE_STRATEGY\Steam\<id>\SaveGames` |
| Linux and Steam Deck (Proton) | `~/.local/share/Steam/steamapps/compatdata/1850510/pfx/drive_c/users/steamuser/Documents/My Games/TRIANGLE_STRATEGY/Steam/<id>/SaveGames` |
| Linux, Flatpak Steam | `~/.var/app/com.valvesoftware.Steam/.local/share/Steam/steamapps/compatdata/1850510/pfx/drive_c/users/steamuser/Documents/My Games/TRIANGLE_STRATEGY/Steam/<id>/SaveGames` |
| macOS, CrossOver | `~/Library/Application Support/CrossOver/Bottles/<bottle>/drive_c/users/crossover/Documents/My Games/TRIANGLE_STRATEGY/Steam/<id>/SaveGames` |

These notes apply to the table:

- On Windows, if OneDrive keeps your Documents folder, the folder can be in `%USERPROFILE%\OneDrive\Documents`.
- On Linux, the game can be in a different Steam library, for example on an SD card. Then change
  `~/.local/share/Steam` to the folder of that library. `1850510` is the Steam app ID of the game.
- On Linux, the folders that start with a `.` are hidden. In most file managers, Ctrl+H shows them.
- On macOS, other compatibility layers, for example Whisky, use a different bottle folder. Look for
  `drive_c/users/<user>/Documents/My Games/TRIANGLE_STRATEGY` in the bottle. The project has no test on macOS.

## Copy the saves

To copy the saves for the tests, do these steps:

1. Close the game.
2. Open the `SaveGames` folder.
3. Copy the `.sav` files into this folder. Do not move them.
4. In the root folder of the repository, type `python -m pytest`.

The saves have names such as `TRIANGLE_STRATEGY-SaveData_2.sav`. The tests use these rules:

- The tests do not use `TRIANGLE_STRATEGY-SaveData_0.sav` (slot 1) and `TRIANGLE_STRATEGY-SystemData.sav`.
- The tests find the format version of each save. Some tests must have a save of version `0x34` or `0x39`. If no
  save has that version, those tests do not run. Saves from an earlier version of the game have version `0x34`.
- The tests do not change the files in this folder. Each test changes a copy in a temporary folder.

To use a different folder, set the environment variable `TSMOD_TEST_SAVES` to that folder. Then the tests do not
read this folder.
