"""Unit tests for `saveeditor.safety`: backups, restore, the slot 1 lock, the check for the game process, and write.

Test IDs: `SE-SAFE-<n>`. Each test uses a different `tmp_path` for the save folder and the data folder. The process
check is a stub (`monkeypatch`). Thus, no test calls `tasklist` or reads the /proc folder of the system.
"""
import hashlib
import json
import os
import subprocess

import pytest

from saveeditor import model, safety

SLOT0 = 'TRIANGLE_STRATEGY-SaveData_0.sav'
SLOT2 = 'TRIANGLE_STRATEGY-SaveData_2.sav'


def _sha(data):
    return hashlib.sha256(data).hexdigest().upper()


@pytest.fixture
def game_closed(monkeypatch):
    """Stub: the game is closed."""
    monkeypatch.setattr(safety, 'game_running', lambda *a, **k: False)


@pytest.fixture
def game_open(monkeypatch):
    """Stub: the game is open."""
    monkeypatch.setattr(safety, 'game_running', lambda *a, **k: True)


@pytest.fixture
def folders(tmp_path):
    """Gives a save folder with 2 small files, and a `Safety` object with its data folder in `tmp_path`."""
    saves = tmp_path / 'SaveGames'
    saves.mkdir()
    (saves / SLOT2).write_bytes(b'slot 3 old')
    (saves / 'other.txt').write_bytes(b'other')
    return saves, safety.Safety(str(tmp_path / 'data'), protected_sha='0' * 64)


def _backups(sf):
    return [b['path'] for b in sf.list_backups()]


# ------------------------------------------------------------------------------------------------ backups
def test_backup_copies_every_file_with_manifest(folders):
    """SE-SAFE-1: `backup` copies each file of the save folder and writes a manifest with the SHA-256 of each file.

    Preconditions: a save folder with 2 files. Input: `backup(folder, 'reason')`.
    Result: a folder with the 2 files (same bytes), and `manifest.json` with the `reason` value and the hashes.
    """
    saves, sf = folders
    dest = sf.backup(str(saves), 'reason')
    m = json.load(open(os.path.join(dest, 'manifest.json')))
    assert m['reason'] == 'reason'
    assert m['files'] == {SLOT2: _sha(b'slot 3 old'), 'other.txt': _sha(b'other')}
    assert open(os.path.join(dest, SLOT2), 'rb').read() == b'slot 3 old'


def test_backup_twice_in_same_second_gives_2_folders(folders):
    """SE-SAFE-2: 2 backups in the same second go to 2 different folders.

    Preconditions: an empty backup folder. Input: 2 calls of `backup`, 1 call directly after the other.
    Result: 2 different paths, and `list_backups` gives 2 backups.
    """
    saves, sf = folders
    a = sf.backup(str(saves), 'a')
    b = sf.backup(str(saves), 'b')
    assert a != b
    assert len(sf.list_backups()) == 2


def test_backup_pinned_name_and_flag(folders):
    """SE-SAFE-3: a pinned backup has `-pin` in its name, and `list_backups` shows it as pinned.

    Preconditions: none. Input: `backup(folder, 'manual', pin=True)`.
    Result: the name ends with `-pin` (or `-pin_<n>`), and `pinned` is `True`.
    """
    saves, sf = folders
    dest = sf.backup(str(saves), 'manual', pin=True)
    assert '-pin' in os.path.basename(dest)
    assert sf.list_backups()[0]['pinned'] is True


def _fake_backup(sf, name):
    """Makes a fake backup folder (a manifest only). Thus, the test controls the names and the sequence."""
    p = os.path.join(sf.backup_dir, name)
    os.makedirs(p)
    json.dump({'reason': name, 'from': '', 'files': {}}, open(os.path.join(p, 'manifest.json'), 'w'))
    return p


@pytest.mark.parametrize('count, kept', [(1, 1), (2, 2), (3, 2)])
def test_prune_keeps_newest_unpinned(folders, monkeypatch, count, kept):
    """SE-SAFE-4: `prune` keeps the newest `KEEP_BACKUPS` unpinned backups (limit: 1 below, equal, and 1 more).

    Preconditions: `KEEP_BACKUPS = 2`, 1, 2, or 3 fake unpinned backups, and 1 pinned backup from 2025.
    Input: `prune()`. Result: 1, 2, and 2 unpinned backups stay (the newest), and the pinned backup stays.
    """
    _, sf = folders
    monkeypatch.setattr(safety, 'KEEP_BACKUPS', 2)
    names = [f'2026010{i}-000000' for i in range(1, count + 1)]
    for n in names:
        _fake_backup(sf, n)
    pinned = _fake_backup(sf, '20250101-000000-pin')
    sf.prune()
    left = sorted(os.path.basename(p) for p in _backups(sf) if p != pinned)
    assert left == names[-kept:]
    assert os.path.isdir(pinned)


def test_prune_never_deletes_keep_folder(folders, monkeypatch):
    """SE-SAFE-5: `prune` does not delete the backup in `keep` (the source of a restore), also for the first backup.

    Preconditions: `KEEP_BACKUPS = 1`, 3 fake unpinned backups. Input: `prune(keep=<the oldest>)`.
    Result: the first and the last backups stay, and `prune` deletes the middle backup.
    """
    _, sf = folders
    monkeypatch.setattr(safety, 'KEEP_BACKUPS', 1)
    old, mid, new = (_fake_backup(sf, f'2026010{i}-000000') for i in (1, 2, 3))
    sf.prune(keep=old)
    assert (os.path.isdir(old), os.path.isdir(mid), os.path.isdir(new)) == (True, False, True)


# ------------------------------------------------------------------------------------------------ slot 1 lock
@pytest.mark.parametrize('name, locked', [
    (SLOT0, True),                                   # slot 1 by name
    ('TRIANGLE_STRATEGY-SaveData_1.sav', False),     # the next slot (boundary)
    ('TRIANGLE_STRATEGY-SaveData_9.sav', False),     # the last slot
])
def test_is_locked_by_slot_name(tmp_path, name, locked):
    """SE-SAFE-6: `is_locked` is `True` only for the file name of slot 1, also when the file is not there.

    Preconditions: no files. Input: `SaveData_0`, `SaveData_1`, `SaveData_9`.
    Result: `True`, `False`, `False`.
    """
    sf = safety.Safety(str(tmp_path / 'data'))
    assert sf.is_locked(str(tmp_path / name)) is locked


def test_is_locked_copy_of_protected_save_outside_slots(tmp_path):
    """SE-SAFE-7: a byte copy of the save with protection is locked when its name is not a slot name.

    Preconditions: a file `backup.sav` with the SHA-256 hash of the save with protection. Input: `is_locked(path)`.
    Result: `True`.
    """
    p = tmp_path / 'backup.sav'
    p.write_bytes(b'protected')
    sf = safety.Safety(str(tmp_path / 'data'), protected_sha=_sha(b'protected').lower())
    assert sf.is_locked(str(p)) is True


def test_is_locked_copy_of_protected_save_in_other_slot_is_not_locked(tmp_path):
    """SE-SAFE-8: a copy of the save with protection in a different game slot is not locked (changes go to that slot).

    Preconditions: `SaveData_2` with the bytes of the save with protection. Input: `is_locked(path)`.
    Result: `False`.
    """
    p = tmp_path / SLOT2
    p.write_bytes(b'protected')
    sf = safety.Safety(str(tmp_path / 'data'), protected_sha=_sha(b'protected'))
    assert sf.is_locked(str(p)) is False


@pytest.mark.parametrize('content', [b'different', None])
def test_is_locked_other_or_missing_file_is_not_locked(tmp_path, content):
    """SE-SAFE-9: a file with different bytes, or a missing file, is not locked when its name is not a slot name.

    Preconditions: `x.sav` with different bytes, or no file. Input: `is_locked(path)`. Result: `False`.
    """
    p = tmp_path / 'x.sav'
    if content is not None:
        p.write_bytes(content)
    sf = safety.Safety(str(tmp_path / 'data'), protected_sha=_sha(b'protected'))
    assert sf.is_locked(str(p)) is False


def test_locked_reason_empty_for_unlocked_file(tmp_path):
    """SE-SAFE-10: `locked_reason` is `''` for a file that is not locked, and a text for slot 1.

    Preconditions: none. Input: `SaveData_2` and `SaveData_0`. Result: `''`, and a text with `Slot 1 is locked`.
    """
    sf = safety.Safety(str(tmp_path / 'data'))
    assert sf.locked_reason(str(tmp_path / SLOT2)) == ''
    assert 'Slot 1 is locked' in sf.locked_reason(str(tmp_path / SLOT0))


# ------------------------------------------------------------------------------------------------ `game_running`
@pytest.mark.skipif(os.name != 'nt', reason='the tasklist branch runs only on Windows')
@pytest.mark.parametrize('listing, running', [
    ('"explorer.exe","1"\n', False),
    ('"TRIANGLE_STRATEGY.exe","42"\n', True),
    ('"triangle_strategy-win64-shipping.exe","43"\n', True),
])
def test_game_running_windows_reads_tasklist(monkeypatch, listing, running):
    """SE-SAFE-11: on Windows, `game_running` finds the game in the `tasklist` output (uppercase or lowercase).

    Preconditions: a stub for `subprocess.run`. Input: a list without the game, with the `.exe`, and with the
    shipping `.exe` in lowercase letters. Result: `False`, `True`, `True`.
    """
    monkeypatch.setattr(safety.subprocess, 'run',
                        lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=listing, stderr=''))
    assert safety.game_running() is running


@pytest.mark.skipif(os.name != 'nt', reason='the tasklist branch runs only on Windows')
def test_game_running_windows_check_fails_answers_true(monkeypatch):
    """SE-SAFE-12: if `tasklist` gives an error, `game_running` gives `True` (the safe result: the editor stops writes).

    Preconditions: a stub for `subprocess.run` that gives `OSError`. Input: `game_running()`. Result: `True`.
    """
    def boom(*a, **k):
        raise OSError('no tasklist')
    monkeypatch.setattr(safety.subprocess, 'run', boom)
    assert safety.game_running() is True


def _fake_proc(root, cmdlines):
    """Makes a fake /proc folder: `{pid: command line}` with `NUL` between the arguments."""
    for pid, cmd in cmdlines.items():
        d = root / str(pid)
        d.mkdir(parents=True)
        (d / 'cmdline').write_bytes(cmd.replace(' ', '\0').encode())
    (root / 'self').mkdir(exist_ok=True)               # not a digit: the function ignores it
    return str(root)


@pytest.mark.parametrize('cmd, running', [
    ('/usr/bin/bash', False),
    ('wine Z:/games/TRIANGLE_STRATEGY.exe', True),
    ('proton TRIANGLE_STRATEGY-Win64-Shipping.exe -x', True),
    ('python triangle_strategy_editor.py', False),
])
def test_game_running_proc_reads_command_lines(tmp_path, cmd, running):
    """SE-SAFE-13: on Linux, `game_running` examines the command line of each process for the game `.exe`.

    Preconditions: a fake /proc with 1 process. Input: a shell, the `.exe`, the shipping `.exe`, and a name
    that has the game name but not `.EXE` (the editor). Result: `False`, `True`, `True`, `False`.
    """
    proc = _fake_proc(tmp_path / 'proc', {99999: cmd})
    assert safety.game_running(proc=proc, force_linux=True) is running


def test_game_running_proc_skips_own_process(tmp_path):
    """SE-SAFE-14: `game_running` ignores the process of the editor.

    Preconditions: a fake /proc in which only the pid of the editor has the game `.exe` in its command line.
    Input: `game_running(proc, force_linux=True)`. Result: `False`.
    """
    proc = _fake_proc(tmp_path / 'proc', {os.getpid(): 'TRIANGLE_STRATEGY.exe'})
    assert safety.game_running(proc=proc, force_linux=True) is False


def test_game_running_proc_missing_answers_true(tmp_path):
    """SE-SAFE-15: if `game_running` cannot read the /proc folder, it gives `True`.

    Preconditions: no folder. Input: `game_running(proc=<missing>, force_linux=True)`. Result: `True`.
    """
    assert safety.game_running(proc=str(tmp_path / 'missing'), force_linux=True) is True


# ------------------------------------------------------------------------------------------------ restore
def _one_backup(saves, sf, content=b'slot 3 from backup'):
    """Makes a backup that has `SLOT2` with the given bytes. The save folder keeps its initial bytes."""
    old = (saves / SLOT2).read_bytes()
    (saves / SLOT2).write_bytes(content)
    bk = sf.backup(str(saves), 'test')
    (saves / SLOT2).write_bytes(old)
    return bk


def test_restore_replaces_file_after_backup(folders, game_closed):
    """SE-SAFE-16: `restore` copies the file from the backup, after a new backup of the current folder.

    Preconditions: the game is closed, 1 backup with different bytes for `SaveData_2`.
    Input: `restore(backup, SaveData_2, folder)`.
    Result: the file has the backup bytes. A new backup has the bytes of the file before the restore.
    """
    saves, sf = folders
    bk = _one_backup(saves, sf)
    sf.restore(bk, SLOT2, str(saves))
    assert (saves / SLOT2).read_bytes() == b'slot 3 from backup'
    newer = [b for b in sf.list_backups() if b['path'] != bk]
    assert len(newer) == 1
    assert open(os.path.join(newer[0]['path'], SLOT2), 'rb').read() == b'slot 3 old'


def test_restore_game_running_raises_and_changes_nothing(folders, game_closed, monkeypatch):
    """SE-SAFE-17: if the game is open, `restore` gives `RuntimeError`, and makes no change and no backup.

    Preconditions: 1 backup, then the stub of the game check gives `True`. Input: `restore`.
    Result: `RuntimeError`, the initial bytes, and only 1 backup.
    """
    saves, sf = folders
    bk = _one_backup(saves, sf)
    monkeypatch.setattr(safety, 'game_running', lambda *a, **k: True)
    with pytest.raises(RuntimeError, match='Close the game'):
        sf.restore(bk, SLOT2, str(saves))
    assert (saves / SLOT2).read_bytes() == b'slot 3 old'
    assert _backups(sf) == [bk]


def test_restore_locked_slot_without_unlock_raises(folders, game_closed):
    """SE-SAFE-18: `restore` into slot 1 without the unlock gives `PermissionError` and makes no change.

    Preconditions: the game is closed, the slot 1 file is in the folder and in a backup. Input: `restore(SaveData_0)`.
    Result: `PermissionError`, and the initial bytes of slot 1.
    """
    saves, sf = folders
    (saves / SLOT0).write_bytes(b'main backup')
    bk = sf.backup(str(saves), 'test')
    (saves / SLOT0).write_bytes(b'main now')
    with pytest.raises(PermissionError):
        sf.restore(bk, SLOT0, str(saves))
    assert (saves / SLOT0).read_bytes() == b'main now'


def test_restore_unlock_is_for_one_attempt(folders, game_closed):
    """SE-SAFE-19: with the unlock, `restore` into slot 1 is satisfactory, and then the unlock is off again.

    Preconditions: the game is closed, `slot1_unlocked` is `True`. Input: `restore(SaveData_0)`.
    Result: the backup bytes in slot 1, and `slot1_unlocked` is `False` after the call.
    """
    saves, sf = folders
    (saves / SLOT0).write_bytes(b'main backup')
    bk = sf.backup(str(saves), 'test')
    (saves / SLOT0).write_bytes(b'main now')
    sf.slot1_unlocked = True
    sf.restore(bk, SLOT0, str(saves))
    assert (saves / SLOT0).read_bytes() == b'main backup'
    assert sf.slot1_unlocked is False


def test_restore_failure_also_resets_unlock(folders, game_open):
    """SE-SAFE-20: the unlock is off also after a restore that is not satisfactory.

    Preconditions: the game is open, `slot1_unlocked` is `True`. Input: `restore`. Result: `RuntimeError`,
    and `slot1_unlocked` is `False`.
    """
    saves, sf = folders
    sf.slot1_unlocked = True
    with pytest.raises(RuntimeError):
        sf.restore(str(saves), SLOT2, str(saves))
    assert sf.slot1_unlocked is False


# ------------------------------------------------------------------------------------------------ write
class _FakeSave:
    """A fake save. Its `encoded()` function always gives the bytes in `blob`."""

    def __init__(self, blob):
        self.blob = blob

    def encoded(self):
        return self.blob


def test_write_game_running_raises_and_changes_nothing(folders, game_open):
    """SE-SAFE-21: if the game is open, `write` gives `RuntimeError`: no file change, no backup, no temporary file.

    Preconditions: the game is open. Input: `write(fake save, SaveData_2)`.
    Result: `RuntimeError`, the initial bytes, no backup, and no `.tsmod_tmp` file.
    """
    saves, sf = folders
    with pytest.raises(RuntimeError, match='game is running'):
        sf.write(_FakeSave(b'x'), str(saves / SLOT2))
    assert (saves / SLOT2).read_bytes() == b'slot 3 old'
    assert _backups(sf) == []
    assert not (saves / (SLOT2 + '.tsmod_tmp')).exists()


def test_write_locked_slot_raises_permission_error(folders, game_closed):
    """SE-SAFE-22: `write` into slot 1 without the unlock gives `PermissionError` and makes no change.

    Preconditions: the game is closed, `SaveData_0` is in the folder. Input: `write(fake save, SaveData_0)`.
    Result: `PermissionError`, the initial bytes, and no backup.
    """
    saves, sf = folders
    (saves / SLOT0).write_bytes(b'main')
    with pytest.raises(PermissionError):
        sf.write(_FakeSave(b'x'), str(saves / SLOT0))
    assert (saves / SLOT0).read_bytes() == b'main'
    assert _backups(sf) == []


def test_write_unparsable_result_raises_and_removes_temp(folders, game_closed):
    """SE-SAFE-23: if the parser cannot read the encoded bytes, `write` gives `ParseError` before the backup.

    Preconditions: the game is closed. Input: a fake save with an `encoded()` function that gives `garbage`.
    Result: `ParseError`, the initial bytes, no backup, and no temporary file.
    """
    saves, sf = folders
    with pytest.raises(model.ParseError, match='does not parse'):
        sf.write(_FakeSave(b'garbage'), str(saves / SLOT2))
    assert (saves / SLOT2).read_bytes() == b'slot 3 old'
    assert _backups(sf) == []
    assert not (saves / (SLOT2 + '.tsmod_tmp')).exists()


@pytest.mark.saves
def test_write_real_edit_backs_up_then_writes(any_save, tmp_path, game_closed):
    """SE-SAFE-24: `write` of a changed game save first makes a backup. Then it writes the file and makes sure.

    Preconditions: the game is closed, a copy of a game save in a temporary save folder.
    Input: gold + 1, `write(save, same path)`.
    Result: the backup that `write` gives has the initial bytes. The parser reads the file with gold + 1.
    """
    sf = safety.Safety(str(tmp_path / 'data'))
    old = open(any_save, 'rb').read()
    s = model.Save(any_save)
    s.set_i32(s.gold_at, s.gold + 1, 'gold', 'safe')
    bdir = sf.write(s, any_save)
    assert open(os.path.join(bdir, os.path.basename(any_save)), 'rb').read() == old
    assert model.Save(any_save).gold == s.gold


# ------------------------------------------------------------------------------------------------ save location
@pytest.mark.parametrize('rel, expected', [
    ('anywhere/TRIANGLE_STRATEGY-SaveData_3.sav', True),         # game save name
    ('anywhere/triangle_strategy-autosavedata.SAV', True),       # uppercase and lowercase letters
    ('anywhere/copy.sav', False),                                # different name and folder
    ('TRIANGLE_STRATEGY/Steam/1/SaveGames/copy.sav', True),      # a SaveGames folder of the game
])
def test_is_game_save_location(tmp_path, monkeypatch, rel, expected):
    """SE-SAFE-25: `is_game_save_location` is `True` for a game save name or a `SaveGames` folder of the game.

    Preconditions: `find_save_dirs` is a stub that gives no folder. Input: 4 paths in `tmp_path`.
    Result: `True`, `True`, `False`, `True`.
    """
    monkeypatch.setattr(safety, 'find_save_dirs', lambda: [])
    assert safety.Safety.is_game_save_location(str(tmp_path / rel)) is expected


def test_is_game_save_location_inside_found_save_dir(tmp_path, monkeypatch):
    """SE-SAFE-26: a path in a folder from `find_save_dirs` is a game save location.

    Preconditions: `find_save_dirs` is a stub that gives `tmp_path/saves`. Input: `tmp_path/saves/sub/copy.sav`.
    Result: `True`.
    """
    monkeypatch.setattr(safety, 'find_save_dirs', lambda: [str(tmp_path / 'saves')])
    assert safety.Safety.is_game_save_location(str(tmp_path / 'saves' / 'sub' / 'copy.sav')) is True


# ------------------------------------------------------------------------------------------------ backup and write failures
def test_write_backup_failure_removes_temp(folders, game_closed, monkeypatch):
    """SE-SAFE-27: if the backup gives an error, `write` removes its temporary file and keeps the save (DEFECT-SE-2).

    Preconditions: the game is closed, `model.Save` is a stub that accepts the bytes, and `backup` is a stub
    that gives `OSError`.
    Input: `write(fake save, SaveData_2)`.
    Result: `OSError`, the initial bytes, no `.tsmod_tmp` file, and `slot1_unlocked` is `False`.
    """
    saves, sf = folders
    monkeypatch.setattr(model, 'Save', lambda path: None)

    def no_backup(*a, **k):
        raise OSError('test: the disk is full')
    monkeypatch.setattr(sf, 'backup', no_backup)
    sf.slot1_unlocked = True
    with pytest.raises(OSError, match='disk is full'):
        sf.write(_FakeSave(b'new bytes'), str(saves / SLOT2))
    assert (saves / SLOT2).read_bytes() == b'slot 3 old'
    assert not (saves / (SLOT2 + '.tsmod_tmp')).exists()
    assert sf.slot1_unlocked is False


def test_write_hash_mismatch_after_replace_raises(folders, game_closed, monkeypatch):
    """SE-SAFE-28: if the file hash after the replacement is not the hash of the new bytes, `write` gives `IOError`.

    Preconditions: the game is closed, `model.Save` is a stub, `safety.sha256` is a stub that always gives `'F' * 64`.
    Thus, the 2 hashes of the backup agree, and the check after the replacement does not agree.
    Input: `write(fake save, SaveData_2)`.
    Result: `IOError` with `written file does not match`. The backup has the initial bytes. The file has the new
    bytes (the check is after the replacement), and there is no temporary file.
    """
    saves, sf = folders
    monkeypatch.setattr(model, 'Save', lambda path: None)
    monkeypatch.setattr(safety, 'sha256', lambda path: 'F' * 64)
    with pytest.raises(IOError, match='written file does not match'):
        sf.write(_FakeSave(b'new bytes'), str(saves / SLOT2))
    [bk] = _backups(sf)
    assert open(os.path.join(bk, SLOT2), 'rb').read() == b'slot 3 old'
    assert (saves / SLOT2).read_bytes() == b'new bytes'
    assert not (saves / (SLOT2 + '.tsmod_tmp')).exists()


def test_backup_copy_mismatch_raises(folders, monkeypatch):
    """SE-SAFE-29: if a copy in the backup has bytes that are different from its source, `backup` gives `IOError`.

    Preconditions: `shutil.copy2` is a stub that writes different bytes. Input: `backup(folder, 'reason')`.
    Result: `IOError` with `does not match`. The save folder does not change. The folder with the bad copy does not
    stay on the disk (DEFECT-SE-16).
    """
    saves, sf = folders

    def bad_copy(src, dst):
        with open(dst, 'wb') as f:
            f.write(b'other bytes')
    monkeypatch.setattr(safety.shutil, 'copy2', bad_copy)
    with pytest.raises(IOError, match='does not match'):
        sf.backup(str(saves), 'reason')
    assert (saves / SLOT2).read_bytes() == b'slot 3 old'
    assert os.listdir(sf.backup_dir) == []


# ------------------------------------------------------------------------------------------------ restore failures
def test_restore_damaged_backup_raises_and_changes_nothing(folders, game_closed):
    """SE-SAFE-30: if a backup file does not agree with the manifest, `restore` gives `IOError` (DEFECT-SE-3).

    Preconditions: the game is closed, 1 backup, then its `SaveData_2` copy gets different bytes. `slot1_unlocked`
    is `True`. Input: `restore(backup, SaveData_2, folder)`.
    Result: `IOError` with `does not match the hash in its manifest`, the initial bytes in the save folder, no new
    backup, no temporary file, and `slot1_unlocked` is `False`. The restore makes no change.
    """
    saves, sf = folders
    bk = _one_backup(saves, sf)
    with open(os.path.join(bk, SLOT2), 'wb') as f:
        f.write(b'damaged')
    sf.slot1_unlocked = True
    with pytest.raises(IOError, match='does not match the hash in its manifest'):
        sf.restore(bk, SLOT2, str(saves))
    assert (saves / SLOT2).read_bytes() == b'slot 3 old'
    assert _backups(sf) == [bk]
    assert not (saves / (SLOT2 + '.tsmod_tmp')).exists()
    assert sf.slot1_unlocked is False


@pytest.mark.parametrize('manifest', ['no entry', 'no file', 'not json'])
def test_restore_without_manifest_hash_raises_and_changes_nothing(folders, game_closed, manifest):
    """SE-SAFE-31: if the manifest has no hash for the file, `restore` gives `IOError` and no change (DEFECT-SE-3).

    Preconditions: the game is closed, 1 backup. Then the test removes the entry for `SaveData_2` from the
    manifest, deletes the manifest, or writes a manifest that is not JSON.
    Input: `restore(backup, SaveData_2, folder)`.
    Result: `IOError` with `has no hash`, the initial bytes, no new backup, and `slot1_unlocked` is `False`.
    """
    saves, sf = folders
    bk = _one_backup(saves, sf)
    mpath = os.path.join(bk, 'manifest.json')
    if manifest == 'no entry':
        m = json.load(open(mpath))
        del m['files'][SLOT2]
        with open(mpath, 'w') as f:
            json.dump(m, f)
    elif manifest == 'no file':
        os.remove(mpath)
    else:
        with open(mpath, 'w') as f:
            f.write('{not json')
    sf.slot1_unlocked = True
    with pytest.raises(IOError, match='has no hash'):
        sf.restore(bk, SLOT2, str(saves))
    assert (saves / SLOT2).read_bytes() == b'slot 3 old'
    assert len(os.listdir(sf.backup_dir)) == 1
    assert sf.slot1_unlocked is False


def test_restore_missing_backup_file_raises_file_not_found(folders, game_closed):
    """SE-SAFE-32: a file that is not in the backup gives `FileNotFoundError`: no new backup, and the unlock is off.

    Preconditions: the game is closed, 1 backup without the file `missing.sav`. `slot1_unlocked` is `True`.
    Input: `restore(backup, 'missing.sav', folder)`.
    Result: `FileNotFoundError`, only 1 backup, no `missing.sav` in the save folder, and `slot1_unlocked` is `False`.
    """
    saves, sf = folders
    bk = _one_backup(saves, sf)
    sf.slot1_unlocked = True
    with pytest.raises(FileNotFoundError):
        sf.restore(bk, 'missing.sav', str(saves))
    assert _backups(sf) == [bk]
    assert not (saves / 'missing.sav').exists()
    assert sf.slot1_unlocked is False


# ------------------------------------------------------------------------------------------------ pin
def test_pin_renames_unpinned_backup(folders):
    """SE-SAFE-33: `pin` adds `-pin` to the folder name of an unpinned backup, and `list_backups` shows it as pinned.

    Preconditions: 1 unpinned backup. Input: `pin(path)`.
    Result: `pin` gives `path + '-pin'`, the initial path is not there, and the backup is pinned.
    """
    saves, sf = folders
    bk = sf.backup(str(saves), 'test')
    new = sf.pin(bk)
    assert new == bk + '-pin'
    assert not os.path.exists(bk)
    assert [(b['path'], b['pinned']) for b in sf.list_backups()] == [(new, True)]


def test_pin_already_pinned_backup_changes_nothing(folders):
    """SE-SAFE-34: for a pinned backup, `pin` gives the same path and does not change the name of the folder.

    Preconditions: 1 pinned backup. Input: `pin(path)`. Result: the same path, and the folder is there.
    """
    saves, sf = folders
    bk = sf.backup(str(saves), 'test', pin=True)
    assert sf.pin(bk) == bk
    assert os.path.isdir(bk)


# ------------------------------------------------------------------------------------------------ slot changed since it was opened
class _OpenedSave(_FakeSave):
    """A fake save that also has the bytes of the file from which it was opened (`data`)."""

    def __init__(self, blob, data):
        super().__init__(blob)
        self.data = data


@pytest.mark.parametrize('content, change', [(b'opened', ''), (b'newer progress', 'changed'), (None, 'missing')])
def test_slot_change_compares_the_file_with_the_opened_bytes(folders, content, change):
    """SE-SAFE-35: `slot_change` tells if the slot is not the file that was opened (regression, DEFECT-SE-7).

    Preconditions: a save that was opened from the bytes `opened`. Input: the same file, different bytes, no file.
    Result: `''`, `changed`, `missing`.
    """
    saves, sf = folders
    (saves / SLOT2).unlink()
    if content is not None:
        (saves / SLOT2).write_bytes(content)
    assert sf.slot_change(_OpenedSave(b'x', b'opened'), str(saves / SLOT2)) == change


def test_overwrite_question_shows_both_saves():
    """SE-SAFE-36: the question before a write over a changed slot shows the save in the slot and the opened save.

    Preconditions: none. Input: `changed` and `missing`, with 1 line for each save.
    Result: the `changed` text has the 2 lines and tells about the backup. The `missing` text has the opened line.
    """
    q = safety.Safety.overwrite_question('changed', 'Slot 3', 'NOW LINE', 'OPENED LINE')
    assert 'CHANGED' in q and 'NOW LINE' in q and 'OPENED LINE' in q and 'pinned backup' in q
    q = safety.Safety.overwrite_question('missing', 'Slot 3', '', 'OPENED LINE')
    assert 'no longer in the save folder' in q and 'OPENED LINE' in q


@pytest.mark.parametrize('expected', [b'slot 3 at the question', None])
def test_write_file_changed_after_the_question_raises(folders, game_closed, monkeypatch, expected):
    """SE-SAFE-37: if the slot changes between the question and the replace, `write` replaces nothing.

    Preconditions: the game is closed, `model.Save` is a stub. The slot has different bytes than at the question, or
    there was no file at the question. The unlock is on.
    Input: `write(fake save, SaveData_2, expect=<the hash at the question>)`.
    Result: `RuntimeError` with `changed during the write`, the bytes of the slot stay, there is no temporary file,
    and the unlock is off.
    """
    saves, sf = folders
    monkeypatch.setattr(model, 'Save', lambda path: None)
    sf.slot1_unlocked = True
    with pytest.raises(RuntimeError, match='changed during the write'):
        sf.write(_FakeSave(b'new'), str(saves / SLOT2), expect=_sha(expected) if expected else '')
    assert (saves / SLOT2).read_bytes() == b'slot 3 old'
    assert not (saves / (SLOT2 + '.tsmod_tmp')).exists()
    assert sf.slot1_unlocked is False


def test_write_over_newer_progress_keeps_a_pinned_backup(folders, game_closed, monkeypatch):
    """SE-SAFE-38: with `pin=True`, the backup before the write is pinned and has the replaced bytes.

    Preconditions: the game is closed, `model.Save` is a stub. Input: `write` with the correct hash and `pin=True`.
    Result: the slot has the new bytes. The backup is pinned and has the previous bytes.
    """
    saves, sf = folders
    monkeypatch.setattr(model, 'Save', lambda path: None)
    sf.write(_FakeSave(b'new'), str(saves / SLOT2), expect=_sha(b'slot 3 old'), pin=True)
    assert (saves / SLOT2).read_bytes() == b'new'
    [bk] = sf.list_backups()
    assert bk['pinned'] is True
    assert open(os.path.join(bk['path'], SLOT2), 'rb').read() == b'slot 3 old'


# ------------------------------------------------------------------------------------------------ files that are not slots
def test_write_refusal_only_for_files_that_are_not_slots(folders):
    """SE-SAFE-39: `write_refusal` is `''` for a slot, and a text for a different file or a backup (DEFECT-SE-8).

    Preconditions: 1 backup. Input: `SaveData_2` in the save folder, `friend.sav`, and `SaveData_2` in the backup.
    Result: `''`, a text with `not one of the game's save slots`, and a text with `backup folder`.
    """
    saves, sf = folders
    bk = sf.backup(str(saves), 'test')
    assert sf.write_refusal(str(saves / SLOT2)) == ''
    assert "not one of the game's save slots" in sf.write_refusal(str(saves / 'friend.sav'))
    assert 'backup folder' in sf.write_refusal(os.path.join(bk, SLOT2))


@pytest.mark.parametrize('call', ['write', 'restore'])
def test_write_and_restore_never_change_a_backup(folders, game_closed, call):
    """SE-SAFE-40: `write` and `restore` into a backup give `PermissionError` (regression, DEFECT-SE-8).

    Preconditions: the game is closed, 2 backups with different bytes. Input: `write` and `restore` into a backup.
    Result: `PermissionError`, the same bytes in that backup, and no more backups.
    """
    saves, sf = folders
    a = _one_backup(saves, sf)
    b = sf.backup(str(saves), 'b')
    with pytest.raises(PermissionError):
        if call == 'write':
            sf.write(_FakeSave(b'x'), os.path.join(b, SLOT2))
        else:
            sf.restore(a, SLOT2, b)
    assert open(os.path.join(b, SLOT2), 'rb').read() == b'slot 3 old'
    assert len(_backups(sf)) == 2


def test_backup_of_other_folder_takes_only_saves(tmp_path, monkeypatch):
    """SE-SAFE-41: from a folder that is not a `SaveGames` folder, `backup` copies only the `.sav` files (DEFECT-SE-8).

    Preconditions: `find_save_dirs` gives no folder. A `Downloads` folder with a save, a `.SAV`, and a movie.
    Input: `backup(Downloads)`. Result: only the 2 saves are in the backup and in its manifest.
    """
    monkeypatch.setattr(safety, 'find_save_dirs', lambda: [])
    d = tmp_path / 'Downloads'
    d.mkdir()
    for name in ('friend.sav', 'B.SAV', 'movie.mkv'):
        (d / name).write_bytes(name.encode())
    sf = safety.Safety(str(tmp_path / 'data'))
    dest = sf.backup(str(d), 'test')
    assert sorted(os.listdir(dest)) == ['B.SAV', 'friend.sav', 'manifest.json']
    assert sorted(json.load(open(os.path.join(dest, 'manifest.json')))['files']) == ['B.SAV', 'friend.sav']


# ------------------------------------------------------------------------------------------------ damaged manifest
@pytest.mark.parametrize('content', [b'', b'{"reason": "x", "fi', b'\0' * 64, b'null', b'\xff\xfe'],
                         ids=['empty', 'cut', 'NUL bytes', 'not an object', 'not text'])
def test_damaged_manifest_does_not_stop_the_editor(folders, monkeypatch, content):
    """SE-SAFE-42: a damaged `manifest.json` does not stop `list_backups`, `backup`, or `prune` (DEFECT-SE-9).

    Preconditions: `KEEP_BACKUPS = 1`, 1 backup with a manifest that is empty, cut, full of NUL bytes, not an object,
    or not text. Input: `list_backups`, then 2 more backups.
    Result: the list shows it as damaged. After the 2 backups, the damaged backup and the newest backup stay.
    """
    saves, sf = folders
    monkeypatch.setattr(safety, 'KEEP_BACKUPS', 1)
    bad = _fake_backup(sf, '20260101-000000')
    with open(os.path.join(bad, 'manifest.json'), 'wb') as f:
        f.write(content)
    [b] = sf.list_backups()
    assert b['path'] == bad and b['damaged'] and 'damaged' in b['reason']
    sf.backup(str(saves), 'a')
    new = sf.backup(str(saves), 'b')
    assert sorted(_backups(sf)) == sorted([bad, new])


def test_backup_stopped_during_the_manifest_leaves_no_folder(folders, monkeypatch):
    """SE-SAFE-43: if the write of the manifest stops, there is no backup with a manifest that is cut (DEFECT-SE-9).

    Preconditions: `json.dump` is a stub that writes a part of the text, then gives `OSError` (the disk is full).
    Input: `backup`. Result: `OSError`, no new folder in the backup folder, and `list_backups` gives [].
    """
    saves, sf = folders

    def full(obj, f, **k):
        f.write('{"rea')
        raise OSError('test: the disk is full')
    monkeypatch.setattr(safety.json, 'dump', full)
    with pytest.raises(OSError, match='disk is full'):
        sf.backup(str(saves), 'x')
    assert os.listdir(sf.backup_dir) == []
    assert sf.list_backups() == []


def test_backup_stopped_during_the_copies_leaves_no_folder(folders, monkeypatch):
    """SE-SAFE-45: if a copy stops, `backup` removes its new folder. The other backups stay (regression, DEFECT-SE-16).

    Preconditions: 1 good backup. The copy of `SaveData_2` is a stub that gives `OSError` (the disk is full).
    Input: `backup`, 3 times. Result: `OSError` each time. Only the good backup is in the backup folder.
    """
    saves, sf = folders
    good = sf.backup(str(saves), 'good')
    copy2 = safety.shutil.copy2

    def full(src, dst):
        if src.endswith('SaveData_2.sav'):
            raise OSError('test: the disk is full')
        return copy2(src, dst)
    monkeypatch.setattr(safety.shutil, 'copy2', full)
    for _ in range(3):
        with pytest.raises(OSError, match='disk is full'):
            sf.backup(str(saves), 'x')
    assert os.listdir(sf.backup_dir) == [os.path.basename(good)]
    assert [b['reason'] for b in sf.list_backups()] == ['good']


# ------------------------------------------------------------------------------------------------ `tasklist` result
@pytest.mark.parametrize('code, out, running', [
    (0, '"explorer.exe","1"\n', False),
    (0, '"TRIANGLE_STRATEGY.exe","42"\n', True),
    (1, '', True),
    (1, '"explorer.exe","1"\n', True),
    (0, '', True),
    (0, None, True),
    (0, 'INFO: No tasks are running\n', True),
])
def test_tasklist_running_needs_a_correct_list(code, out, running):
    """SE-SAFE-44: `tasklist_running` gives `False` only for a correct list without the game (DEFECT-SE-10).

    Preconditions: none (the test runs on all systems). Input: an exit code and an output of `tasklist`.
    Result: `True` for the game, an error code, an empty output, no output, and an output without process rows.
    """
    assert safety.tasklist_running(code, out) is running


# ------------------------------------------------------------------------------------------------ the open slot
@pytest.mark.parametrize('spelling', ['same', 'dot', 'link', 'other file'])
def test_other_slots_does_not_give_the_open_slot(tmp_path, spelling):
    """SE-SAFE-46: `other_slots` gives all slots but the open one, for each spelling of its path (DEFECT-SE-17).

    Preconditions: a save folder with `SaveData_2`. Input: the path of that file: the same text, with `./`, and through
    a link to the folder. Then the path of a file in a different folder.
    Result: all slot files without `SaveData_2`. For the file in the different folder, all slot files.
    """
    name = 'TRIANGLE_STRATEGY-SaveData_2.sav'
    saves = tmp_path / 'SaveGames'
    saves.mkdir()
    (saves / name).write_bytes(b'x')
    path = {'same': saves / name, 'dot': f'{tmp_path}{os.sep}.{os.sep}SaveGames{os.sep}{name}',
            'link': tmp_path / 'link' / name, 'other file': tmp_path / name}[spelling]
    if spelling == 'link':
        try:
            os.symlink(saves, tmp_path / 'link', target_is_directory=True)
        except OSError:
            pytest.skip('no permission to make a link')
    expected = [fn for fn in model.SLOT_FILES if fn != name or spelling == 'other file']
    assert safety.other_slots(str(saves), str(path)) == expected
