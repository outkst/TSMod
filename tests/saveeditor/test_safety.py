"""Unit tests for saveeditor.safety: backups, restore, the slot 1 lock, the game-running gate, and write.

Test case IDs: SE-SAFE-<n>. Each test uses its own tmp_path for the save folder and the data folder. The process
check is a stub (monkeypatch), so no test calls tasklist or reads the real /proc.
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
    """Stub: the game is not running."""
    monkeypatch.setattr(safety, 'game_running', lambda *a, **k: False)


@pytest.fixture
def game_open(monkeypatch):
    """Stub: the game is running."""
    monkeypatch.setattr(safety, 'game_running', lambda *a, **k: True)


@pytest.fixture
def folders(tmp_path):
    """(save folder with 2 small files, Safety object with its data folder). Both are in tmp_path."""
    saves = tmp_path / 'SaveGames'
    saves.mkdir()
    (saves / SLOT2).write_bytes(b'slot 3 old')
    (saves / 'other.txt').write_bytes(b'other')
    return saves, safety.Safety(str(tmp_path / 'data'), protected_sha='0' * 64)


def _backups(sf):
    return [b['path'] for b in sf.list_backups()]


# ------------------------------------------------------------------------------------------------ backups
def test_backup_copies_every_file_with_manifest(folders):
    """SE-SAFE-1: backup copies each file of the save folder and writes a manifest with the SHA-256 of each.

    Preconditions: a save folder with 2 files. Input: backup(folder, 'reason').
    Expected: a folder with the 2 files (same bytes) and manifest.json with the reason and the hashes.
    """
    saves, sf = folders
    dest = sf.backup(str(saves), 'reason')
    m = json.load(open(os.path.join(dest, 'manifest.json')))
    assert m['reason'] == 'reason'
    assert m['files'] == {SLOT2: _sha(b'slot 3 old'), 'other.txt': _sha(b'other')}
    assert open(os.path.join(dest, SLOT2), 'rb').read() == b'slot 3 old'


def test_backup_twice_in_same_second_gives_2_folders(folders):
    """SE-SAFE-2: 2 backups in the same second go to 2 different folders.

    Preconditions: an empty backup folder. Input: 2 calls of backup, one directly after the other.
    Expected: 2 different paths, and list_backups lists 2.
    """
    saves, sf = folders
    a = sf.backup(str(saves), 'a')
    b = sf.backup(str(saves), 'b')
    assert a != b
    assert len(sf.list_backups()) == 2


def test_backup_pinned_name_and_flag(folders):
    """SE-SAFE-3: a pinned backup has '-pin' in its name, and list_backups marks it pinned.

    Preconditions: none. Input: backup(folder, 'manual', pin=True).
    Expected: the name ends with '-pin' (or '-pin_<n>'), pinned True.
    """
    saves, sf = folders
    dest = sf.backup(str(saves), 'manual', pin=True)
    assert '-pin' in os.path.basename(dest)
    assert sf.list_backups()[0]['pinned'] is True


def _fake_backup(sf, name):
    """A fake backup folder (a manifest only), so that the test controls the names and the order."""
    p = os.path.join(sf.backup_dir, name)
    os.makedirs(p)
    json.dump({'reason': name, 'from': '', 'files': {}}, open(os.path.join(p, 'manifest.json'), 'w'))
    return p


@pytest.mark.parametrize('count, kept', [(1, 1), (2, 2), (3, 2)])
def test_prune_keeps_newest_unpinned(folders, monkeypatch, count, kept):
    """SE-SAFE-4: prune keeps the newest KEEP_BACKUPS unpinned backups (boundary: 1 below the limit, at it, 1 more).

    Preconditions: KEEP_BACKUPS = 2, 1, 2, or 3 fake unpinned backups and 1 old pinned backup.
    Input: prune(). Expected: 1, 2, and 2 unpinned backups stay (the newest), and the pinned backup stays.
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
    """SE-SAFE-5: prune does not delete the backup in `keep` (the source of a restore), also when it is old.

    Preconditions: KEEP_BACKUPS = 1, 3 fake unpinned backups. Input: prune(keep=<the oldest>).
    Expected: the oldest and the newest stay, the middle backup is deleted.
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
    """SE-SAFE-6: is_locked is True for the slot 1 file name only, also when the file does not exist.

    Preconditions: no files. Input: SaveData_0, SaveData_1, SaveData_9.
    Expected: True, False, False.
    """
    sf = safety.Safety(str(tmp_path / 'data'))
    assert sf.is_locked(str(tmp_path / name)) is locked


def test_is_locked_copy_of_protected_save_outside_slots(tmp_path):
    """SE-SAFE-7: a byte copy of the protected save with a name that is not a slot is locked.

    Preconditions: a file 'backup.sav' whose SHA-256 is the protected hash. Input: is_locked(path).
    Expected: True.
    """
    p = tmp_path / 'backup.sav'
    p.write_bytes(b'protected')
    sf = safety.Safety(str(tmp_path / 'data'), protected_sha=_sha(b'protected').lower())
    assert sf.is_locked(str(p)) is True


def test_is_locked_copy_of_protected_save_in_other_slot_is_not_locked(tmp_path):
    """SE-SAFE-8: a copy of the protected save in a different game slot is not locked (edits go there).

    Preconditions: SaveData_2 with the bytes of the protected save. Input: is_locked(path).
    Expected: False.
    """
    p = tmp_path / SLOT2
    p.write_bytes(b'protected')
    sf = safety.Safety(str(tmp_path / 'data'), protected_sha=_sha(b'protected'))
    assert sf.is_locked(str(p)) is False


@pytest.mark.parametrize('content', [b'different', None])
def test_is_locked_other_or_missing_file_is_not_locked(tmp_path, content):
    """SE-SAFE-9: a file with other bytes, or a missing file, with a name that is not a slot is not locked.

    Preconditions: 'x.sav' with other bytes, or no file. Input: is_locked(path). Expected: False.
    """
    p = tmp_path / 'x.sav'
    if content is not None:
        p.write_bytes(content)
    sf = safety.Safety(str(tmp_path / 'data'), protected_sha=_sha(b'protected'))
    assert sf.is_locked(str(p)) is False


def test_locked_reason_empty_for_unlocked_file(tmp_path):
    """SE-SAFE-10: locked_reason is '' for a file that is not locked, and a text for slot 1.

    Preconditions: none. Input: SaveData_2 and SaveData_0. Expected: '' and a text with 'Slot 1 is locked'.
    """
    sf = safety.Safety(str(tmp_path / 'data'))
    assert sf.locked_reason(str(tmp_path / SLOT2)) == ''
    assert 'Slot 1 is locked' in sf.locked_reason(str(tmp_path / SLOT0))


# ------------------------------------------------------------------------------------------------ game_running
@pytest.mark.skipif(os.name != 'nt', reason='the tasklist branch runs only on Windows')
@pytest.mark.parametrize('listing, running', [
    ('"explorer.exe","1"\n', False),
    ('"TRIANGLE_STRATEGY.exe","42"\n', True),
    ('"triangle_strategy-win64-shipping.exe","43"\n', True),
])
def test_game_running_windows_reads_tasklist(monkeypatch, listing, running):
    """SE-SAFE-11: on Windows, game_running looks for the game in the tasklist output (any case).

    Preconditions: a stub for subprocess.run. Input: a list without the game, with the .exe, and with the
    shipping .exe in lower case. Expected: False, True, True.
    """
    monkeypatch.setattr(safety.subprocess, 'run',
                        lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=listing, stderr=''))
    assert safety.game_running() is running


@pytest.mark.skipif(os.name != 'nt', reason='the tasklist branch runs only on Windows')
def test_game_running_windows_check_fails_answers_true(monkeypatch):
    """SE-SAFE-12: if tasklist fails, game_running answers True (the safe side: writes stop).

    Preconditions: a stub for subprocess.run that raises OSError. Input: game_running(). Expected: True.
    """
    def boom(*a, **k):
        raise OSError('no tasklist')
    monkeypatch.setattr(safety.subprocess, 'run', boom)
    assert safety.game_running() is True


def _fake_proc(root, cmdlines):
    """A fake /proc folder: {pid: command line} with NUL between the arguments."""
    for pid, cmd in cmdlines.items():
        d = root / str(pid)
        d.mkdir(parents=True)
        (d / 'cmdline').write_bytes(cmd.replace(' ', '\0').encode())
    (root / 'self').mkdir(exist_ok=True)               # not a digit: skipped
    return str(root)


@pytest.mark.parametrize('cmd, running', [
    ('/usr/bin/bash', False),
    ('wine Z:/games/TRIANGLE_STRATEGY.exe', True),
    ('proton TRIANGLE_STRATEGY-Win64-Shipping.exe -x', True),
    ('python triangle_strategy_editor.py', False),
])
def test_game_running_proc_reads_command_lines(tmp_path, cmd, running):
    """SE-SAFE-13: on Linux, game_running looks for the game .exe in the command line of each process.

    Preconditions: a fake /proc with 1 process. Input: a shell, the .exe, the shipping .exe, and a name
    that has the game name but not '.EXE' (the editor). Expected: False, True, True, False.
    """
    proc = _fake_proc(tmp_path / 'proc', {99999: cmd})
    assert safety.game_running(proc=proc, force_linux=True) is running


def test_game_running_proc_skips_own_process(tmp_path):
    """SE-SAFE-14: game_running skips the process of the editor itself.

    Preconditions: a fake /proc where only the editor's own pid has the game .exe in its command line.
    Input: game_running(proc, force_linux=True). Expected: False.
    """
    proc = _fake_proc(tmp_path / 'proc', {os.getpid(): 'TRIANGLE_STRATEGY.exe'})
    assert safety.game_running(proc=proc, force_linux=True) is False


def test_game_running_proc_missing_answers_true(tmp_path):
    """SE-SAFE-15: if the /proc folder cannot be read, game_running answers True.

    Preconditions: no folder. Input: game_running(proc=<missing>, force_linux=True). Expected: True.
    """
    assert safety.game_running(proc=str(tmp_path / 'missing'), force_linux=True) is True


# ------------------------------------------------------------------------------------------------ restore
def _one_backup(saves, sf, content=b'slot 3 from backup'):
    """A backup that has SLOT2 with the given bytes. The save folder keeps its own bytes."""
    old = (saves / SLOT2).read_bytes()
    (saves / SLOT2).write_bytes(content)
    bk = sf.backup(str(saves), 'test')
    (saves / SLOT2).write_bytes(old)
    return bk


def test_restore_replaces_file_after_backup(folders, game_closed):
    """SE-SAFE-16: restore copies the file from the backup, after a new backup of the current folder.

    Preconditions: the game is closed, 1 backup with other bytes for SaveData_2.
    Input: restore(backup, SaveData_2, folder).
    Expected: the file has the backup bytes. A new backup has the old bytes of the file.
    """
    saves, sf = folders
    bk = _one_backup(saves, sf)
    sf.restore(bk, SLOT2, str(saves))
    assert (saves / SLOT2).read_bytes() == b'slot 3 from backup'
    newer = [b for b in sf.list_backups() if b['path'] != bk]
    assert len(newer) == 1
    assert open(os.path.join(newer[0]['path'], SLOT2), 'rb').read() == b'slot 3 old'


def test_restore_game_running_raises_and_changes_nothing(folders, game_closed, monkeypatch):
    """SE-SAFE-17: restore while the game runs raises RuntimeError, and makes no change and no backup.

    Preconditions: 1 backup, then the game-running stub answers True. Input: restore.
    Expected: RuntimeError, the old bytes, still 1 backup.
    """
    saves, sf = folders
    bk = _one_backup(saves, sf)
    monkeypatch.setattr(safety, 'game_running', lambda *a, **k: True)
    with pytest.raises(RuntimeError, match='Close the game'):
        sf.restore(bk, SLOT2, str(saves))
    assert (saves / SLOT2).read_bytes() == b'slot 3 old'
    assert _backups(sf) == [bk]


def test_restore_locked_slot_without_unlock_raises(folders, game_closed):
    """SE-SAFE-18: restore into slot 1 without the unlock raises PermissionError and changes nothing.

    Preconditions: the game is closed, slot 1 file in the folder and in a backup. Input: restore(SaveData_0).
    Expected: PermissionError, the old bytes of slot 1.
    """
    saves, sf = folders
    (saves / SLOT0).write_bytes(b'main backup')
    bk = sf.backup(str(saves), 'test')
    (saves / SLOT0).write_bytes(b'main now')
    with pytest.raises(PermissionError):
        sf.restore(bk, SLOT0, str(saves))
    assert (saves / SLOT0).read_bytes() == b'main now'


def test_restore_unlock_is_for_one_attempt(folders, game_closed):
    """SE-SAFE-19: with the unlock, restore into slot 1 succeeds, and the unlock is then off again.

    Preconditions: the game is closed, slot1_unlocked True. Input: restore(SaveData_0).
    Expected: the backup bytes in slot 1, and slot1_unlocked False after the call.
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
    """SE-SAFE-20: the unlock is off also after a restore that fails.

    Preconditions: the game is running, slot1_unlocked True. Input: restore. Expected: RuntimeError,
    slot1_unlocked False.
    """
    saves, sf = folders
    sf.slot1_unlocked = True
    with pytest.raises(RuntimeError):
        sf.restore(str(saves), SLOT2, str(saves))
    assert sf.slot1_unlocked is False


# ------------------------------------------------------------------------------------------------ write
class _FakeSave:
    """A fake save whose encoded() gives fixed bytes."""

    def __init__(self, blob):
        self.blob = blob

    def encoded(self):
        return self.blob


def test_write_game_running_raises_and_changes_nothing(folders, game_open):
    """SE-SAFE-21: write while the game runs raises RuntimeError: no file change, no backup, no temp file.

    Preconditions: the game is running. Input: write(fake save, SaveData_2).
    Expected: RuntimeError, the old bytes, no backup, no '.tsmod_tmp' file.
    """
    saves, sf = folders
    with pytest.raises(RuntimeError, match='game is running'):
        sf.write(_FakeSave(b'x'), str(saves / SLOT2))
    assert (saves / SLOT2).read_bytes() == b'slot 3 old'
    assert _backups(sf) == []
    assert not (saves / (SLOT2 + '.tsmod_tmp')).exists()


def test_write_locked_slot_raises_permission_error(folders, game_closed):
    """SE-SAFE-22: write into slot 1 without the unlock raises PermissionError and changes nothing.

    Preconditions: the game is closed, SaveData_0 exists. Input: write(fake save, SaveData_0).
    Expected: PermissionError, the old bytes, no backup.
    """
    saves, sf = folders
    (saves / SLOT0).write_bytes(b'main')
    with pytest.raises(PermissionError):
        sf.write(_FakeSave(b'x'), str(saves / SLOT0))
    assert (saves / SLOT0).read_bytes() == b'main'
    assert _backups(sf) == []


def test_write_unparsable_result_raises_and_removes_temp(folders, game_closed):
    """SE-SAFE-23: when the encoded bytes do not parse, write raises ParseError before the backup and the replace.

    Preconditions: the game is closed. Input: a fake save whose encoded() gives 'garbage'.
    Expected: ParseError, the old bytes, no backup, no temp file.
    """
    saves, sf = folders
    with pytest.raises(model.ParseError, match='does not parse'):
        sf.write(_FakeSave(b'garbage'), str(saves / SLOT2))
    assert (saves / SLOT2).read_bytes() == b'slot 3 old'
    assert _backups(sf) == []
    assert not (saves / (SLOT2 + '.tsmod_tmp')).exists()


@pytest.mark.saves
def test_write_real_edit_backs_up_then_writes(any_save, tmp_path, game_closed):
    """SE-SAFE-24: write of an edited real save makes a backup of the old file first, then writes and verifies.

    Preconditions: the game is closed, a copy of a real save in a tmp save folder.
    Input: gold + 1, write(save, same path).
    Expected: the returned backup has the old bytes. The file parses with gold + 1.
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
    ('anywhere/triangle_strategy-autosavedata.SAV', True),       # any case
    ('anywhere/copy.sav', False),                                # other name, other folder
    ('TRIANGLE_STRATEGY/Steam/1/SaveGames/copy.sav', True),      # a SaveGames folder of the game
])
def test_is_game_save_location(tmp_path, monkeypatch, rel, expected):
    """SE-SAFE-25: is_game_save_location is True for a game save name or a game SaveGames folder.

    Preconditions: find_save_dirs is a stub that gives no folder. Input: 4 paths under tmp_path.
    Expected: True, True, False, True.
    """
    monkeypatch.setattr(safety, 'find_save_dirs', lambda: [])
    assert safety.Safety.is_game_save_location(str(tmp_path / rel)) is expected


def test_is_game_save_location_inside_found_save_dir(tmp_path, monkeypatch):
    """SE-SAFE-26: a path inside a folder that find_save_dirs gives is a game save location.

    Preconditions: find_save_dirs is a stub that gives tmp_path/saves. Input: tmp_path/saves/sub/copy.sav.
    Expected: True.
    """
    monkeypatch.setattr(safety, 'find_save_dirs', lambda: [str(tmp_path / 'saves')])
    assert safety.Safety.is_game_save_location(str(tmp_path / 'saves' / 'sub' / 'copy.sav')) is True


# ------------------------------------------------------------------------------------------------ backup and write failures
def test_write_backup_failure_removes_temp(folders, game_closed, monkeypatch):
    """SE-SAFE-27: when the backup gives an error, write removes its temp file and does not change the save (DEFECT-SE-2).

    Preconditions: the game is closed, model.Save is a stub that accepts the bytes, backup is a stub that gives OSError.
    Input: write(fake save, SaveData_2).
    Expected: OSError, the old bytes, no '.tsmod_tmp' file, slot1_unlocked False.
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
    """SE-SAFE-28: when the file hash after the replace is not the hash of the new bytes, write gives IOError.

    Preconditions: the game is closed, model.Save is a stub, safety.sha256 is a stub that always gives 'F' * 64
    (thus the 2 hashes of the backup agree, and the check after the replace does not agree).
    Input: write(fake save, SaveData_2).
    Expected: IOError 'written file does not match'. The backup has the original bytes. The file has the new
    bytes (the check is after the replace), and there is no temp file.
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
    """SE-SAFE-29: when a copy in the backup has other bytes than its source, backup gives IOError.

    Preconditions: shutil.copy2 is a stub that writes other bytes. Input: backup(folder, 'reason').
    Expected: IOError 'does not match'. The save folder does not change. A backup folder with the bad copy and
    no manifest.json stays on the disk (current behavior). list_backups does not show it, and prune never deletes it.
    """
    saves, sf = folders

    def bad_copy(src, dst):
        with open(dst, 'wb') as f:
            f.write(b'other bytes')
    monkeypatch.setattr(safety.shutil, 'copy2', bad_copy)
    with pytest.raises(IOError, match='does not match'):
        sf.backup(str(saves), 'reason')
    assert (saves / SLOT2).read_bytes() == b'slot 3 old'
    assert sf.list_backups() == []
    [left] = os.listdir(sf.backup_dir)
    assert not os.path.exists(os.path.join(sf.backup_dir, left, 'manifest.json'))


# ------------------------------------------------------------------------------------------------ restore failures
def test_restore_damaged_backup_raises_and_changes_nothing(folders, game_closed):
    """SE-SAFE-30: a backup file whose bytes do not agree with the manifest gives IOError, and nothing changes (DEFECT-SE-3).

    Preconditions: the game is closed, 1 backup, then its SaveData_2 copy gets other bytes. slot1_unlocked True.
    Input: restore(backup, SaveData_2, folder).
    Expected: IOError 'does not match the hash in its manifest', the old bytes in the save folder, no new backup,
    no temp file, slot1_unlocked False.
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
    """SE-SAFE-31: when the manifest has no hash for the file, restore gives IOError and changes nothing (DEFECT-SE-3).

    Preconditions: the game is closed, 1 backup. Then its manifest has no entry for SaveData_2, or the manifest
    is deleted, or the manifest is not JSON.
    Input: restore(backup, SaveData_2, folder).
    Expected: IOError 'has no hash', the old bytes, no new backup, slot1_unlocked False.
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
    """SE-SAFE-32: a file that the backup does not have gives FileNotFoundError: no new backup, the unlock is off.

    Preconditions: the game is closed, 1 backup without the file 'missing.sav'. slot1_unlocked True.
    Input: restore(backup, 'missing.sav', folder).
    Expected: FileNotFoundError, still 1 backup, no 'missing.sav' in the save folder, slot1_unlocked False.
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
    """SE-SAFE-33: pin adds '-pin' to the folder name of an unpinned backup, and list_backups shows it as pinned.

    Preconditions: 1 unpinned backup. Input: pin(path).
    Expected: the returned path is path + '-pin', the old path does not exist, and the backup is pinned.
    """
    saves, sf = folders
    bk = sf.backup(str(saves), 'test')
    new = sf.pin(bk)
    assert new == bk + '-pin'
    assert not os.path.exists(bk)
    assert [(b['path'], b['pinned']) for b in sf.list_backups()] == [(new, True)]


def test_pin_already_pinned_backup_changes_nothing(folders):
    """SE-SAFE-34: pin of a backup that is already pinned returns the same path and does not rename the folder.

    Preconditions: 1 pinned backup. Input: pin(path). Expected: the same path, and the folder exists.
    """
    saves, sf = folders
    bk = sf.backup(str(saves), 'test', pin=True)
    assert sf.pin(bk) == bk
    assert os.path.isdir(bk)
