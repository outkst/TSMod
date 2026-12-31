"""Tests of the command-line save tools: `tssave`, `tsshop`, and `tsunits`.

Test IDs: SE-TOOL-<n>. The tests use copies of game saves in `tmp_path`.
"""
import os
import runpy
import sys

import pytest

import tssave
import tsshop
import tsunits
from saveeditor import features, model


def test_checked_out_replaces_only_after_the_checks(tmp_path):
    """SE-TOOL-1: `checked_out` replaces the output only if the block has no error (regression, DEFECT-SE-14).

    Preconditions: an output file with previous bytes. Input: a block that writes and then gives an error, then a
    block without an error.
    Result: the previous bytes, then the new bytes. No temporary file stays.
    """
    src, out = tmp_path / 'in.sav', tmp_path / 'out.sav'
    src.write_bytes(b'in')
    out.write_bytes(b'previous')
    with pytest.raises(AssertionError):
        with tssave.checked_out(str(out), str(src)) as tmp:
            with open(tmp, 'wb') as f:
                f.write(b'bad')
            raise AssertionError('the check failed')
    assert out.read_bytes() == b'previous'
    with tssave.checked_out(str(out), str(src)) as tmp:
        with open(tmp, 'wb') as f:
            f.write(b'good')
    assert out.read_bytes() == b'good'
    assert sorted(os.listdir(tmp_path)) == ['in.sav', 'out.sav']


@pytest.mark.saves
@pytest.mark.parametrize('command', ['setlevel', 'setstr', 'inject target', 'inject template', 'refill'])
def test_tools_refuse_an_input_as_output(any_save, command):
    """SE-TOOL-2: each command that writes a save refuses an output that is one of its inputs (DEFECT-SE-14).

    Preconditions: a copy of a game save, and a second copy without the last unit for `inject`.
    Input: each command with an input path (written in a different way) as the output.
    Result: `SystemExit` with `is an input file`, and the bytes of the 2 files do not change.
    """
    s = model.Save(any_save)
    uid = s.unit_ids()[-1]
    weapon = s.unit_info(uid)['weapons'][0]
    folder = os.path.dirname(any_save)
    less = os.path.join(folder, 'less.sav')
    s.remove_unit_record(uid, 'risky')
    with open(less, 'wb') as f:
        f.write(s.encoded())
    before = [open(p, 'rb').read() for p in (any_save, less)]
    same = lambda p: os.path.join(folder, '.', os.path.basename(p))
    with pytest.raises(SystemExit, match='is an input file'):
        if command == 'setlevel':
            tsunits.set_level(any_save, uid, 30, same(any_save))
        elif command == 'setstr':
            tsunits.set_string(any_save, uid, weapon, weapon, same(any_save), first=True)
        elif command == 'inject target':
            tsunits.inject(less, any_save, uid, same(less))
        elif command == 'inject template':
            tsunits.inject(less, any_save, uid, same(any_save))
        else:
            tsshop.refill(any_save, same(any_save), [('.*', 50)])
    assert [open(p, 'rb').read() for p in (any_save, less)] == before


@pytest.mark.saves
@pytest.mark.parametrize('level, ok', [('0', False), ('1', True), ('99', True), ('100', False)])
def test_set_level_range(any_save, tmp_path, level, ok):
    """SE-TOOL-3: `set_level` accepts 1 to 99 only (regression, DEFECT-SE-14).

    Preconditions: a copy of a game save. Input: 0, 1, 99, 100, and a new output path.
    Result: for 1 and 99, the output has the level. For 0 and 100, `SystemExit` and no output file.
    """
    uid = model.Save(any_save).unit_ids()[0]
    out = str(tmp_path / 'out.sav')
    if not ok:
        with pytest.raises(SystemExit, match='outside 1-99'):
            tsunits.set_level(any_save, uid, level, out)
        assert not os.path.exists(out)
        return
    tsunits.set_level(any_save, uid, level, out)
    assert model.Save(out).unit_info(uid)['stats']['level'] == int(level)


@pytest.mark.saves
def test_inject_writes_the_missing_unit(any_save, tmp_path):
    """SE-TOOL-4: `inject` gives back the initial game state when it adds the unit that was removed.

    Preconditions: a copy of a game save without its last unit. Input: `inject` of that unit from the initial save.
    Result: the `s1` bytes of the output are the bytes of the initial save.
    """
    full = model.Save(any_save)
    uid = full.unit_ids()[-1]
    s = model.Save(any_save)
    s.remove_unit_record(uid, 'risky')
    less, out = tmp_path / 'less.sav', tmp_path / 'out.sav'
    less.write_bytes(s.encoded())
    tsunits.inject(str(less), any_save, uid, str(out))
    assert model.Save(str(out)).s1 == full.s1


@pytest.mark.saves
@pytest.mark.parametrize('version', [0x34, 0x39])
def test_shop_table_when_the_player_owns_the_medal(save_of_version, tmp_path, version):
    """SE-TOOL-5: `tsshop` finds the shop, not the inventory entry of the medal (regression, DEFECT-SE-15).

    Preconditions: a copy of a game save of the version that has `ITEM_CLASSMEDAL_MIDDLE` in its medals (the test adds
    it if necessary). Input: `table`, then `refill` with `ITEM_CLASSMEDAL_MIDDLE=50`.
    Result: the rows of `features.shop`. After `refill`, the shop has 50, and the medals have the initial count.
    """
    s = model.Save(save_of_version(version))
    s.set_map_value('medals', 'ITEM_CLASSMEDAL_MIDDLE', 5, 'safe')
    src, out = tmp_path / 'medal.sav', tmp_path / 'out.sav'
    src.write_bytes(s.encoded())
    rows = tsshop.table(bytes(s.s1))
    assert [r[:4] for r in rows] == features.shop(s)
    assert len(rows) >= tsshop.MIN_ROWS
    tsshop.refill(str(src), str(out), [('ITEM_CLASSMEDAL_MIDDLE', 50)])
    s2 = model.Save(str(out))
    assert {r[2] for r in features.shop(s2) if r[0] == 'ITEM_CLASSMEDAL_MIDDLE'} == {50}
    medals = {k: v for k, _, v in s2.map_by_label('medals')['entries']}
    assert medals['ITEM_CLASSMEDAL_MIDDLE'] == 5


def test_shop_table_too_short_stops():
    """SE-TOOL-6: `table` stops when the longest run is too short to be the shop (DEFECT-SE-15).

    Preconditions: none. Input: bytes with only 1 entry for `ITEM_CLASSMEDAL_MIDDLE` (an inventory entry).
    Result: `SystemExit` with `stock table not found`.
    """
    s1 = bytes(64) + model.fstring('ITEM_CLASSMEDAL_MIDDLE') + b'\x05\0\0\0' + bytes(64)
    with pytest.raises(SystemExit, match='stock table not found'):
        tsshop.table(s1)


# ------------------------------------------------------------------------------------------------ `tssave`
def _tssave(monkeypatch, *args):
    """Runs `python tssave.py <args>`."""
    monkeypatch.setattr(sys, 'argv', ['tssave.py', *map(str, args)])
    runpy.run_path(tssave.__file__, run_name='__main__')


@pytest.mark.saves
@pytest.mark.parametrize('version', [0x34, 0x39])
def test_tssave_decrypt_and_encrypt_give_the_same_save(save_of_version, tmp_path, monkeypatch, version):
    """SE-TOOL-7: `decrypt` and then `encrypt` give the bytes of the save.

    Preconditions: a copy of a game save of the version. Input: `decrypt`, then `encrypt` with a new output path.
    Result: the same bytes. No temporary file stays.
    """
    src, plain, out = save_of_version(version), tmp_path / 'plain.bin', tmp_path / 'out.sav'
    _tssave(monkeypatch, 'decrypt', src, plain)
    _tssave(monkeypatch, 'encrypt', src, plain, out)
    with open(src, 'rb') as f:
        assert out.read_bytes() == f.read()
    assert sorted(f for f in os.listdir(tmp_path) if os.path.isfile(tmp_path / f)) == ['out.sav', 'plain.bin']


@pytest.mark.saves
@pytest.mark.parametrize('command', ['decrypt', 'encrypt template', 'encrypt plain'])
def test_tssave_refuses_an_input_as_output(any_save, tmp_path, monkeypatch, command):
    """SE-TOOL-8: `decrypt` and `encrypt` do not accept an input as the output (regression, DEFECT-SE-18).

    Preconditions: a copy of a game save and its plaintext. Input: each command with an input path as the output.
    Result: `SystemExit` with `is an input file`, and the bytes of the 2 files do not change.
    """
    plain = tmp_path / 'plain.bin'
    _tssave(monkeypatch, 'decrypt', any_save, plain)
    before = [open(p, 'rb').read() for p in (any_save, plain)]
    args = {'decrypt': ('decrypt', any_save, any_save), 'encrypt template': ('encrypt', any_save, plain, any_save),
            'encrypt plain': ('encrypt', any_save, plain, plain)}[command]
    with pytest.raises(SystemExit, match='is an input file'):
        _tssave(monkeypatch, *args)
    assert [open(p, 'rb').read() for p in (any_save, plain)] == before


@pytest.mark.saves
@pytest.mark.parametrize('bad', ['cut', 'short', 'empty', 'a save', '1 byte more', 'other kind'])
def test_tssave_encrypt_stops_for_a_bad_plaintext(any_save, tmp_path, monkeypatch, bad):
    """SE-TOOL-9: `encrypt` stops for a file that is not a correct plaintext (regression, DEFECT-SE-18).

    Preconditions: a copy of a game save, its plaintext, and an output file with previous bytes. Input: a plaintext that
    is cut, too short, or empty, a save that is not decrypted, 1 byte more, and a different file kind.
    Result: `SystemExit` with `is not the plaintext`. The previous bytes stay. No temporary file stays.
    """
    plain, out = tmp_path / 'plain.bin', tmp_path / 'out.sav'
    _tssave(monkeypatch, 'decrypt', any_save, plain)
    data = plain.read_bytes()
    with open(any_save, 'rb') as f:
        save = f.read()
    plain.write_bytes({'cut': data[:200000], 'short': data[:30], 'empty': b'', 'a save': save,
                       '1 byte more': data[:-20] + b'x' + data[-20:],
                       'other kind': data[:8] + b'\0' + data[9:]}[bad])
    out.write_bytes(b'previous')
    with pytest.raises(SystemExit, match='is not the plaintext'):
        _tssave(monkeypatch, 'encrypt', any_save, plain, out)
    assert out.read_bytes() == b'previous'
    assert not os.path.exists(str(out) + '.tsmod_tmp')
