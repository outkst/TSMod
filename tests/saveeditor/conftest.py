"""Fixtures for the save editor tests.

Game saves come from the folder in the `TSMOD_TEST_SAVES` environment variable. If the variable has no value, they
come from `tests/saves/` (see `tests/saves/README.md`). The tests do not write to that folder: a session fixture
reads each file 1 time, and each test gets a copy in its `tmp_path`. If the folder has no saves, pytest skips the
tests that use saves.

Game data (the pak files) comes from `TSMOD_EDITOR_PAKS` or from the installed game (`tools/local_paths.json`).
If there is no pak folder, pytest skips the tests that use game data.
"""
import os
import struct

import pytest

import tssave
from se_helpers import FakeSave

SLOT_0 = 'TRIANGLE_STRATEGY-SaveData_0.sav'
SYSTEM_DATA = 'TRIANGLE_STRATEGY-SystemData.sav'


class SaveFile:
    """A game save, read 1 time in each session. The tests copy it before they parse or change it."""

    def __init__(self, name, data, version):
        self.name = name
        self.data = data
        self.version = version

    def copy_to(self, folder, name=None):
        """Writes the bytes to `folder/name` and returns the path of the copy."""
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(str(folder), name or self.name)
        with open(path, 'wb') as f:
            f.write(self.data)
        return path


def _game_data_version(data):
    """The format version of a game-data save, or `None` for other files (system data and damaged files)."""
    try:
        _, props = tssave.parse(data)
        plain, ok = tssave.decrypt_blob(props[0]['data'])
    except Exception:                       # noqa: BLE001 - a file that is not a save
        return None
    if not ok or plain[8] != 1:
        return None
    return struct.unpack_from('<H', plain, 4)[0]


# The default save folder: tests/saves/. Git ignores the save files in it.
DEFAULT_SAVES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'saves')


def _test_saves_dir():
    """The folder in `TSMOD_TEST_SAVES`, else `tests/saves/`. An empty string if the folder is not there."""
    d = os.environ.get('TSMOD_TEST_SAVES', '') or DEFAULT_SAVES_DIR
    return d if os.path.isdir(d) else ''


@pytest.fixture(scope='session')
def save_catalog():
    """All game-data saves in the save folder (`TSMOD_TEST_SAVES` or `tests/saves/`), as `SaveFile` objects in the sequence of their names.

    The fixture only reads the game folder. The version comes from the decrypted header (`tssave`). It does not
    come from the file name or from `model.Save`, which parses the full file. Thus, a defect in the parser causes
    test failures, and does not remove the saves from the catalog. The catalog does not include slot 1
    (`SaveData_0`), because the tests must not change that save.
    If the folder has save files (not `SystemData`), but no file gives a version, the fixture gives a failure.
    A skip in that condition can hide a defect in the decrypt.
    """
    src = _test_saves_dir()
    if not src:
        pytest.skip('no save folder: put copies of saves in tests/saves/ or set TSMOD_TEST_SAVES')
    out = []
    candidates = []
    for name in sorted(os.listdir(src)):
        if not name.lower().endswith('.sav') or name == SLOT_0:
            continue
        if name.lower() != SYSTEM_DATA.lower():
            candidates.append(name)
        with open(os.path.join(src, name), 'rb') as f:
            data = f.read()
        version = _game_data_version(data)
        if version is not None:
            out.append(SaveFile(name, data, version))
    if not out and candidates:
        if not __debug__:
            # DEFECT-SE-4: with `python -O`, `tools/tssave.py:25` does not read the GVAS header (the code that
            # reads it is in an `assert` statement). Thus no save opens. SE-MODEL-54 shows this defect.
            pytest.skip('python -O: no save opens (DEFECT-SE-4, tools/tssave.py:25). SE-MODEL-54 shows the defect.')
        # The folder has save files, but no file gives a version. This is a defect in the decrypt or in this
        # fixture, not a missing save. Thus pytest must not skip the tests.
        pytest.fail(f'{len(candidates)} save file(s) in {src}, but no file gives a game-data version: '
                    f'{", ".join(candidates[:4])}', pytrace=False)
    if not out:
        pytest.skip(f'no game-data save found in {src}')
    return out


@pytest.fixture
def save_of_version(save_catalog, tmp_path):
    """Factory: `save_of_version(0x34)` copies the first save of that version to `tmp_path/saves`.

    Returns the path of the copy. If the folder has no save of that version, it skips the test. A slot file
    (`SaveData_N`) comes before the autosave files and the continue files.
    """
    def make(version, folder=None):
        found = [s for s in save_catalog if s.version == version]
        found.sort(key=lambda s: (not s.name.startswith('TRIANGLE_STRATEGY-SaveData_'), s.name))
        if not found:
            pytest.skip(f'no save of version {version:#x} in TSMOD_TEST_SAVES')
        return found[0].copy_to(folder or tmp_path / 'saves')
    return make


@pytest.fixture
def any_save(save_catalog, tmp_path):
    """The path of a copy of 1 slot save. The save with the highest version comes first."""
    slots = [s for s in save_catalog if s.name.startswith('TRIANGLE_STRATEGY-SaveData_')] or list(save_catalog)
    slots.sort(key=lambda s: (-s.version, s.name))
    return slots[0].copy_to(tmp_path / 'saves')


@pytest.fixture(scope='session')
def game_tables(tmp_path_factory):
    """The game tables (vanilla pak + installed TSMod pak), loaded 1 time into a session cache folder."""
    from saveeditor import safety, tables
    paks = os.environ.get('TSMOD_EDITOR_PAKS') or safety.find_paks_dir()
    if not paks or not os.path.isdir(paks):
        pytest.skip('no pak folder: set TSMOD_EDITOR_PAKS or install the game')
    # The pak folder is there. Thus an error in the load is a defect, and the tests must not skip it.
    try:
        return tables.Tables(paks, str(tmp_path_factory.mktemp('tables_cache')), lambda m: None).load()
    except Exception as e:
        pytest.fail(f'the game tables do not load from {paks}: {e}')


@pytest.fixture
def fake_save_factory():
    """Factory for `FakeSave` objects (a new object for each call)."""
    return FakeSave
