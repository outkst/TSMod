# Save fixtures

This folder contains 2 Triangle Strategy saves for the tests and for CI:

| File | Format version | Source |
|---|---|---|
| `TRIANGLE_STRATEGY-SaveData_2.sav` | `0x34` | Slot 3, from an earlier version of the game. |
| `TRIANGLE_STRATEGY-SaveData_6.sav` | `0x39` | Slot 7, from the current version of the game. It has the 20 TSMod recruits in the party. |

The save editor tests read these saves when `TSMOD_TEST_SAVES` has no value. They also read the local copies in
`tests/saves/`. Each test changes a copy in a temporary folder. No test changes the files in this folder.

## License

These files are game data that a player made with the game. They are in the repository only for the tests. The MIT
license of the repository does not apply to them. Triangle Strategy is a trademark of Square Enix.

The files contain no personal data. A check of the decrypted data found no Steam ID, no user name, no path of a
computer, and no email address.

## Change a fixture

Before you replace a file, examine these points:

- The save must not be slot 1 (`SaveData_0`). The save editor puts a lock on that save.
- Keep 1 save of version `0x34` and 1 save of version `0x39`. Some tests must have each version.
- Each new file adds to the git history, and git keeps the previous files. Thus, replace a file only when it is
  necessary.
