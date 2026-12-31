"""Unit tests for saveeditor.model: the reader primitives, the part walk, the save object, and undo/redo.

Test IDs: SE-MODEL-<n>. The plan (requirements, classes, and traceability) is in tests/TEST_PLAN.md.
"""
import struct

import pytest

from saveeditor import model
from se_helpers import build_s1_parts, i32


# ------------------------------------------------------------------------------------------------ R primitives
def test_reader_i32_reads_little_endian_and_advances():
    """SE-MODEL-1: R.i32 reads a little-endian int32 and moves the position by 4.

    Preconditions: none. Input: the bytes of -2 and 0x01020304.
    Result: -2, then 0x01020304, and the position is 8.
    """
    r = model.R(i32(-2) + i32(0x01020304))
    assert r.i32() == -2
    assert r.i32() == 0x01020304
    assert r.p == 8


@pytest.mark.parametrize('method, data, expected', [
    ('u8', b'\xff', 255),
    ('u16', b'\x34\x12', 0x1234),
    ('u64', struct.pack('<Q', 2 ** 63 + 5), 2 ** 63 + 5),
    ('f32', struct.pack('<f', 1.5), 1.5),
])
def test_reader_scalar_reads_value(method, data, expected):
    """SE-MODEL-2: R.u8, R.u16, R.u64, and R.f32 read the value at the position.

    Preconditions: none. Input: only the bytes of 1 value of each type (the largest u8, a u64 above 2^63).
    Result: the value, and the position is at the end of the bytes.
    """
    r = model.R(data)
    assert getattr(r, method)() == expected
    assert r.p == len(data)


def test_reader_need_exact_remaining_bytes_succeeds():
    """SE-MODEL-3: a read that uses all the remaining bytes succeeds (boundary: 0 bytes left after it).

    Preconditions: none. Input: 4 bytes, R.i32.
    Result: the value 7, and no error.
    """
    assert model.R(i32(7)).i32() == 7


@pytest.mark.parametrize('data', [b'', b'\x01\x02\x03'])
def test_reader_i32_past_end_raises_parse_error(data):
    """SE-MODEL-4: a read after the end gives `ParseError` (boundary: 1 byte less than necessary, and no bytes).

    Preconditions: none. Input: 0 bytes and 3 bytes, R.i32.
    Result: `ParseError` with `'read past end'`.
    """
    with pytest.raises(model.ParseError, match='read past end'):
        model.R(data).i32()


def test_reader_end_limit_is_respected():
    """SE-MODEL-5: the end argument limits the reads, also when the buffer has more bytes.

    Preconditions: none. Input: 8 bytes, end=6, 2 reads of int32.
    Result: the first read succeeds, and the second read gives `ParseError`.
    """
    r = model.R(i32(1) + i32(2), 0, 6)
    assert r.i32() == 1
    with pytest.raises(model.ParseError):
        r.i32()


@pytest.mark.parametrize('value', [0, 1])
def test_reader_boolean_valid_value_returned(value):
    """SE-MODEL-6: R.boolean returns 0 and 1 (the 2 values of the correct class).

    Preconditions: none. Input: int32 0 and int32 1.
    Result: the same value.
    """
    assert model.R(i32(value)).boolean() == value


@pytest.mark.parametrize('value', [-1, 2, 26, 0x7FFFFFFF])
def test_reader_boolean_other_value_raises_parse_error(value):
    """SE-MODEL-7: R.boolean gives `ParseError` for each value that is not 0 or 1.

    Preconditions: none. Input: -1 and 2 (the boundaries next to the correct class), 26 (the value of the
    0x34 defect), and the largest int32.
    Result: ParseError with 'bad bool' and the position s1+0x0.
    """
    with pytest.raises(model.ParseError, match=r'bad bool .* at s1\+0x0'):
        model.R(i32(value)).boolean()


def test_reader_fstr_zero_length_is_empty():
    """SE-MODEL-8: an FString with length 0 is the empty string.

    Preconditions: none. Input: int32 0.
    Result: '' and the position is 4.
    """
    r = model.R(i32(0))
    assert r.fstr() == ''
    assert r.p == 4


def test_reader_fstr_ascii_and_utf16_decoded():
    """SE-MODEL-9: R.fstr decodes a positive length as Latin-1 and a negative length as UTF-16LE.

    Preconditions: none. Input: 'ABC' (length 4 with NUL), then 'Ä€' (length -3 with NUL).
    Result: 'ABC', then 'Ä€', and the position is at the end of the bytes.
    """
    data = i32(4) + b'ABC\x00' + i32(-3) + 'Ä€'.encode('utf-16le') + b'\x00\x00'
    r = model.R(data)
    assert r.fstr() == 'ABC'
    assert r.fstr() == 'Ä€'
    assert r.p == len(data)


def test_reader_fstr_max_length_accepted():
    """SE-MODEL-10: an FString with the largest length (0x10000) is accepted (boundary, correct side).

    Preconditions: none. Input: length 0x10000, 0xFFFF letters 'A', NUL.
    Result: a string of 0xFFFF letters.
    """
    assert model.R(i32(0x10000) + b'A' * 0xFFFF + b'\x00').fstr() == 'A' * 0xFFFF


@pytest.mark.parametrize('length', [0x10001, -0x10001])
def test_reader_fstr_length_above_limit_raises(length):
    """SE-MODEL-11: an FString length above 0x10000 (positive or negative) gives `ParseError` (boundary, bad side).

    Preconditions: none. Input: the length field 0x10001 and -0x10001.
    Result: ParseError with 'bad string length'.
    """
    with pytest.raises(model.ParseError, match='bad string length'):
        model.R(i32(length) + b'\x00' * 16).fstr()


def test_reader_fstr_without_nul_raises():
    """SE-MODEL-12: a positive-length FString that does not end with NUL gives `ParseError`.

    Preconditions: none. Input: length 3, bytes 'ABC'.
    Result: ParseError with 'unterminated string'.
    """
    with pytest.raises(model.ParseError, match='unterminated string'):
        model.R(i32(3) + b'ABC').fstr()


@pytest.mark.parametrize('n, limit', [(0, 10), (10, 10)])
def test_reader_count_inside_limits_returned(n, limit):
    """SE-MODEL-13: R.count returns counts from 0 to the limit (the 2 boundaries of the correct class).

    Preconditions: none. Input: 0 and 10 with limit 10.
    Result: the same count.
    """
    assert model.R(i32(n)).count(limit) == n


@pytest.mark.parametrize('n, limit', [(-1, 10), (11, 10)])
def test_reader_count_outside_limits_raises(n, limit):
    """SE-MODEL-14: R.count gives `ParseError` for -1 and for limit + 1 (the boundaries of the bad classes).

    Preconditions: none. Input: -1 and 11 with limit 10.
    Result: ParseError with 'bad count'.
    """
    with pytest.raises(model.ParseError, match='bad count'):
        model.R(i32(n)).count(limit)


@pytest.mark.parametrize('text', ['', 'ITEM_POTION', 'Zoë', 'Ä€'])
def test_fstring_round_trip_through_reader(text):
    """SE-MODEL-15: model.fstring encodes text that R.fstr reads back without change.

    Preconditions: none. Input: an empty id, an ASCII id, Latin-1 text, and text that is not Latin-1.
    Result: the same text. ASCII text gets a positive length, other text a negative length.
    """
    b = model.fstring(text)
    assert model.R(b).fstr() == text
    length = struct.unpack_from('<i', b)[0]
    assert (length > 0) == text.isascii()


def test_name_int_map_gives_entries_and_positions():
    """SE-MODEL-16: _name_int_map reads a TMap<FName, int32> and records where each value is.

    Preconditions: none. Input: a map with the entries A=5 and BB=-1.
    Result: the count position 0, the 2 entries with value positions 10 and 21, and the end at 25.
    """
    data = i32(2) + model.fstring('A') + i32(5) + model.fstring('BB') + i32(-1)
    m = model._name_int_map(model.R(data), 'test')
    assert m == {'label': 'test', 'count_at': 0, 'end': len(data), 'entries': [('A', 10, 5), ('BB', 21, -1)]}


# ------------------------------------------------------------------------------------------------ part walk
@pytest.mark.parametrize('version', [0x34, 0x38])
def test_skip_parts_old_layout_with_old_version_reaches_units(version):
    """SE-MODEL-17: the part walk reads the 0x34 layout to its end for the versions 0x34 and 0x38 (regression, 0x34 parse).

    Preconditions: synthetic s1 bytes in the 0x34 layout, all lists empty.
    Input: version 0x34 (a value in the 0x34 class) and 0x38 (the top boundary of the 0x34 class).
    Result: units_at is the end of the bytes, and the location section has the length of the 0x34 layout.
    The map list does not have `'unused A'` or `'unused B'`.
    """
    s1, loc_len = build_s1_parts(new_layout=False)
    parts = model._skip_parts_before_units(model.R(s1), version)
    assert parts['units_at'] == len(s1)
    assert parts['location']['end'] - parts['location']['at'] == loc_len
    assert [m['label'] for m in parts['maps']][:3] == ['place names', 'unit data A', 'unit data B']
    assert 'unused A' not in [m['label'] for m in parts['maps']]


@pytest.mark.parametrize('version', [0x39, 0x40])
def test_skip_parts_new_layout_with_new_version_reaches_units(version):
    """SE-MODEL-18: the part walk reads the 0x39 layout to its end for the versions 0x39 and 0x40.

    Preconditions: synthetic s1 bytes in the 0x39 layout, all lists empty.
    Input: version 0x39 (the bottom boundary of the new class) and 0x40 (a value in the new class).
    Result: units_at is the end of the bytes, and the location section is 5 bytes longer than in the 0x34
    layout. The maps include `'unused A'` and `'unused B'`.
    """
    s1, loc_len = build_s1_parts(new_layout=True)
    _, old_len = build_s1_parts(new_layout=False)
    parts = model._skip_parts_before_units(model.R(s1), version)
    assert parts['units_at'] == len(s1)
    assert loc_len == old_len + 5
    assert parts['location']['end'] - parts['location']['at'] == loc_len
    assert {'unused A', 'unused B'} <= {m['label'] for m in parts['maps']}


def test_skip_parts_new_layout_with_version_0x38_does_not_reach_units():
    """SE-MODEL-19: version 0x38 with the 0x39 layout does not walk to the unit array (the boundary is 0x38/0x39).

    Preconditions: synthetic s1 bytes in the 0x39 layout, the added bool is 1 and the added byte is 7.
    Input: version 0x38.
    Result: ParseError, or a units_at that is not the end of the bytes.
    """
    s1, _ = build_s1_parts(new_layout=True)
    try:
        parts = model._skip_parts_before_units(model.R(s1), 0x38)
    except model.ParseError:
        return
    assert parts['units_at'] != len(s1)


def test_skip_parts_old_layout_with_version_0x39_does_not_reach_units():
    """SE-MODEL-20: version 0x39 with the 0x34 layout does not walk to the unit array.

    Preconditions: synthetic s1 bytes in the 0x34 layout. Input: version 0x39.
    Result: ParseError, or a units_at that is not the end of the bytes.
    """
    s1, _ = build_s1_parts(new_layout=False)
    try:
        parts = model._skip_parts_before_units(model.R(s1), 0x39)
    except model.ParseError:
        return
    assert parts['units_at'] != len(s1)


# ------------------------------------------------------------------------------------------------ undo / redo / splice
def _bare_save(s1=b'abcdefgh', reparse=None):
    """A model.Save without a file: the constructor is skipped, and reparse is a stub."""
    s = model.Save.__new__(model.Save)
    s.s1 = bytearray(s1)
    s.head = b'HEAD'
    s.history = []
    s.dirty = False
    s.reparse = reparse or (lambda: None)
    return s


def test_save_fresh_has_no_undo_or_redo():
    """SE-MODEL-21: a save without a checkpoint has nothing to undo or redo.

    Preconditions: a bare save. Input: can_undo, can_redo, undo, redo.
    Result: `False` for each, and the bytes do not change.
    """
    s = _bare_save()
    assert (s.can_undo(), s.can_redo(), s.undo(), s.redo()) == (False, False, False, False)
    assert s.s1 == bytearray(b'abcdefgh')


def test_save_undo_restores_bytes_history_dirty_and_head():
    """SE-MODEL-22: undo after a checkpoint gives back s1, the history length, the dirty flag, and the header.

    Preconditions: a bare save, not dirty. Input: checkpoint, splice of 2 bytes, a header change, undo.
    Result: the initial s1, the initial header, an empty history, dirty `False`, and 1 redo step.
    """
    s = _bare_save()
    s.checkpoint()
    s.splice(0, 2, b'XY', 'change', 'safe')
    s.head = b'NEWHEAD'
    assert s.undo() is True
    assert (bytes(s.s1), s.head, s.history, s.dirty) == (b'abcdefgh', b'HEAD', [], False)
    assert s.can_redo() and not s.can_undo()


def test_save_redo_applies_undone_change_again():
    """SE-MODEL-23: redo after undo gives back the changed bytes, the history, and the dirty flag.

    Preconditions: a bare save with 1 checkpointed splice that is undone. Input: redo.
    Result: s1 starts with 'XY', 1 history line, dirty `True`, 1 undo step, and no redo step.
    """
    s = _bare_save()
    s.checkpoint()
    s.splice(0, 2, b'XY', 'change', 'safe')
    s.undo()
    assert s.redo() is True
    assert (bytes(s.s1[:2]), len(s.history), s.dirty) == (b'XY', 1, True)
    assert s.can_undo() and not s.can_redo()


def test_save_checkpoint_clears_redo():
    """SE-MODEL-24: a new checkpoint removes the redo steps.

    Preconditions: a bare save with 1 undone change (1 redo step). Input: checkpoint.
    Result: can_redo is `False`.
    """
    s = _bare_save()
    s.checkpoint()
    s.splice(0, 1, b'Z', 'change', 'safe')
    s.undo()
    s.checkpoint()
    assert not s.can_redo()


@pytest.mark.parametrize('checkpoints, kept', [(49, 49), (50, 50), (51, 50)])
def test_save_checkpoint_keeps_at_most_50_steps(checkpoints, kept):
    """SE-MODEL-25: the undo list keeps the last 50 steps (boundaries 49, 50, and 51), through the public API.

    Preconditions: a bare save. Input: 49, 50, and 51 checkpoints, each before a 1-byte change. Then undo
    until can_undo is `False` (no more steps).
    Result: 49, 50, and 50 undo calls that return `True`. After them, the first byte is b'a' (the first
    condition) for 49 and 50. For 51, the first condition is not in the list, and the first byte is 0 (the
    condition after the first change).
    """
    s = _bare_save()
    for k in range(checkpoints):
        s.checkpoint()
        s.s1[0] = k
    undone = 0
    while s.can_undo():
        assert s.undo() is True
        undone += 1
    assert undone == kept
    assert s.s1[0] == (ord('a') if checkpoints <= 50 else 0)


def test_save_splice_sets_dirty_and_history():
    """SE-MODEL-26: splice replaces the bytes, re-parses, sets dirty, and adds 1 history line.

    Preconditions: a bare save with a reparse counter. Input: splice(2, 4, b'1234').
    Result: s1 'ab1234efgh', 1 reparse, dirty `True`, history [('what', 'risky')].
    """
    calls = []
    s = _bare_save(reparse=lambda: calls.append(1))
    s.splice(2, 4, b'1234', 'what', 'risky')
    assert bytes(s.s1) == b'ab1234efgh'
    assert len(calls) == 1
    assert s.dirty is True
    assert s.history == [('what', 'risky')]


def test_save_splice_parse_error_propagates_without_dirty():
    """SE-MODEL-27: if the re-parse gives an error, splice gives `ParseError` and adds no history and no dirty flag.

    Preconditions: a bare save with a reparse that gives `ParseError`. Input: splice(0, 1, b'Q').
    Result: `ParseError`, dirty `False`, empty history. (The rollback of the bytes is the task of `App.edit`.)
    """
    def bad():
        raise model.ParseError('broken')
    s = _bare_save(reparse=bad)
    with pytest.raises(model.ParseError):
        s.splice(0, 1, b'Q', 'what', 'safe')
    assert s.dirty is False
    assert s.history == []


@pytest.mark.parametrize('value', [-1, 0, 2 ** 31 - 1])
def test_save_set_i32_writes_little_endian(value):
    """SE-MODEL-28: set_i32 writes the value as a little-endian int32 at the position.

    Preconditions: a bare save of 8 bytes. Input: -1, 0, and the largest int32 at position 4.
    Result: the bytes 4 to 8 are the int32, and the first 4 bytes do not change.
    """
    s = _bare_save()
    s.set_i32(4, value, 'v', 'safe')
    assert bytes(s.s1) == b'abcd' + struct.pack('<i', value)


# ------------------------------------------------------------------------------------------------ game saves
@pytest.mark.saves
@pytest.mark.parametrize('version', [0x34, 0x39])
def test_save_parse_real_version_round_trips(save_of_version, version):
    """SE-MODEL-29: a game save of version 0x34 and 0x39 parses, and an encode without changes gives the same bytes.

    Preconditions: a copy of a game save of the version (regression, 0x34 parse).
    Input: model.Save(copy), then encoded().
    Result: the version, dirty `False`, an empty history, units, and encoded() equal to the file bytes.
    """
    path = save_of_version(version)
    s = model.Save(path)
    assert s.version == version
    assert s.dirty is False and s.history == []
    assert len(s.unit_recs) > 0
    assert s.encoded() == open(path, 'rb').read()


@pytest.mark.saves
def test_save_real_0x34_with_new_layout_walk_raises(save_of_version):
    """SE-MODEL-30: the s1 of a 0x34 game save does not parse with the walk of version 0x39.

    Preconditions: a copy of a 0x34 game save. Input: _skip_parts_before_units(R(s1), 0x39).
    Result: ParseError (the 0x34 saves do not have the 2 fields that version 0x39 adds).
    """
    s = model.Save(save_of_version(0x34))
    with pytest.raises(model.ParseError):
        model._skip_parts_before_units(model.R(bytes(s.s1)), 0x39)


@pytest.mark.saves
def test_save_set_gold_marks_dirty_and_survives_encode(any_save, tmp_path):
    """SE-MODEL-31: a gold change sets dirty, and the encoded file has the new gold.

    Preconditions: a copy of a game save. Input: set_i32(gold_at, gold + 1), encode to a new file, parse it.
    Result: dirty `True`, 1 history line, and gold + 1 in the new file.
    """
    s = model.Save(any_save)
    new = s.gold + 1
    s.set_i32(s.gold_at, new, 'gold', 'safe')
    assert s.dirty and len(s.history) == 1 and s.gold == new
    out = tmp_path / 'out.sav'
    out.write_bytes(s.encoded())
    assert model.Save(str(out)).gold == new


@pytest.mark.saves
def test_save_undo_real_gold_change_restores_gold(any_save):
    """SE-MODEL-32: undo of a gold change on a game save gives back the initial gold and dirty `False`.

    Preconditions: a copy of a game save. Input: checkpoint, set the gold to the initial gold + 1000, undo.
    Result: the initial gold, dirty `False`, and the initial plaintext.
    """
    s = model.Save(any_save)
    old, plain = s.gold, s.plaintext()
    s.checkpoint()
    s.set_i32(s.gold_at, old + 1000, 'gold', 'safe')
    s.undo()
    assert (s.gold, s.dirty, s.plaintext()) == (old, False, plain)


@pytest.mark.saves
def test_save_damaged_blob_raises_parse_error(any_save):
    """SE-MODEL-33: a save with 1 changed byte in the encrypted blob gives `ParseError` (checksum).

    Preconditions: a copy of a game save. Input: 1 byte in the middle of the blob inverted.
    Result: ParseError with 'checksum mismatch'.
    """
    s = model.Save(any_save)
    data = bytearray(open(any_save, 'rb').read())
    off = s.props[0]['data_off'] + len(s.props[0]['data']) // 2
    data[off] ^= 0xFF
    with open(any_save, 'wb') as f:
        f.write(data)
    with pytest.raises(model.ParseError, match='checksum mismatch'):
        model.Save(any_save)


@pytest.mark.parametrize('content', [b'', b'not a save file at all'])
def test_save_not_gvas_file_raises_parse_error(tmp_path, content):
    """SE-MODEL-34: model.Save gives `ParseError` for a file that is not a save (empty, or other bytes).

    Preconditions: a file in tmp_path with no GVAS header. Input: model.Save(path).
    Result: ParseError, as for the other bad files ('the file is damaged or not a game save').
    This test found DEFECT-SE-1 (an assert in `tools/tssave.py` gave `AssertionError`). The defect is repaired.
    """
    p = tmp_path / 'x.sav'
    p.write_bytes(content)
    with pytest.raises(model.ParseError):
        model.Save(str(p))


# ------------------------------------------------------------------------------------------------ more boundaries
def test_reader_fstr_negative_max_length_accepted():
    """SE-MODEL-35: a UTF-16 FString with the length -0x10000 is accepted (boundary, correct side of -0x10001).

    Preconditions: none. Input: length -0x10000, 0xFFFF letters 'A' in UTF-16LE, a 2-byte NUL.
    Result: a string of 0xFFFF letters, and the position is at the end of the bytes.
    """
    data = i32(-0x10000) + 'A'.encode('utf-16le') * 0xFFFF + b'\x00\x00'
    r = model.R(data)
    assert r.fstr() == 'A' * 0xFFFF
    assert r.p == len(data)


def _sysvar_table(n):
    """Synthetic s1 bytes: 16 zero bytes, a script-variable table with the count n (n - 1 int entries), and
    then the position of the flag table. Returns (bytes, position of the count, position of the flag table).

    Each value is 0. SE-MODEL-55 tests a value that looks like the count of a shorter table.
    """
    body = b''.join(model.fstring(f'VAR_{i:04d}') + i32(0) + i32(0) for i in range(1, n))
    s1 = bytes(16) + i32(n) + body
    return s1, 16, len(s1)


@pytest.mark.parametrize('n', [10, 500])
def test_find_sysvars_count_inside_limits_found(n):
    """SE-MODEL-36: _find_sysvars finds a table with the count 10 or 500 (the 2 boundaries of the correct class).

    Preconditions: none. Input: a synthetic table with the count 10, and with the count 500.
    Result: count_at is the position of the count, and the table has n - 1 entries.
    """
    s1, at, flag_at = _sysvar_table(n)
    t = model._find_sysvars(s1, flag_at)
    assert t['count_at'] == at
    assert len(t['entries']) == n - 1


@pytest.mark.parametrize('n', [9, 501])
def test_find_sysvars_count_outside_limits_not_found(n):
    """SE-MODEL-37: _find_sysvars does not accept a table with the count 9 or 501 (the boundaries of the bad classes).

    Preconditions: none. Input: a synthetic table with the count 9, and with the count 501.
    Result: ParseError 'script-variable table not found'.
    """
    s1, _, flag_at = _sysvar_table(n)
    with pytest.raises(model.ParseError, match='script-variable table not found'):
        model._find_sysvars(s1, flag_at)


# ------------------------------------------------------------------------------------------------ no `App.edit`, bad reparse
def _bad_reparse():
    raise model.ParseError('test: broken')


def _direct_map_save():
    """A bare save with 1 map 'items' (1 entry K=5), 1 unit record 'U', and a reparse that gives `ParseError`."""
    s = _bare_save(i32(1) + model.fstring('K') + i32(5) + b'UNITREC', reparse=_bad_reparse)
    s.parts = {'maps': [{'label': 'items', 'count_at': 0, 'end': 14, 'entries': [('K', 10, 5)]}]}
    s.units_count_at, s.units_end, s.unit_recs = 0, len(s.s1), [('U', 14, len(s.s1))]
    return s


@pytest.mark.parametrize('call', ['set_map_value', 'remove_map_entry', 'insert_unit_record'])
def test_direct_change_with_bad_reparse_keeps_changed_bytes(call):
    """SE-MODEL-38: `set_map_value` (new key), `remove_map_entry`, and `insert_unit_record` change s1 before the reparse.
    When a test calls them without `App.edit` and the reparse gives an error, the new bytes stay (current behavior).

    Preconditions: a bare save with 1 map entry and 1 unit record, and a reparse that gives `ParseError`.
    Input: `set_map_value('items', 'NEW', 1)`, `remove_map_entry('items', 'K')`, `insert_unit_record('V', b'R')`.
    Result: `ParseError`, s1 is not the same as before, dirty `False`, no history line. The rollback is the
    task of `App.edit` (SE-APP-12).
    """
    s = _direct_map_save()
    before = bytes(s.s1)
    with pytest.raises(model.ParseError):
        if call == 'set_map_value':
            s.set_map_value('items', 'NEW', 1, 'safe')
        elif call == 'remove_map_entry':
            s.remove_map_entry('items', 'K', 'safe')
        else:
            s.insert_unit_record('V', b'R', 'safe')
    assert bytes(s.s1) != before
    assert (s.dirty, s.history) == (False, [])


# ------------------------------------------------------------------------------------------------ unit records (synthetic)
STATS_AT = 84                                   # the position of the stats in a unit record (unit_info)


def _learned_bytes(names):
    """A learned list: int32 count, then for each move [int32 flag][int32 0][u8 0][FString]."""
    return i32(len(names)) + b''.join(i32(0) + i32(0) + b'\x00' + model.fstring(n) for n in names)


def _unit_save(learned=('BATTLE_ABILITY_TEST_A',), squad=0):
    """A bare save with 1 unit record 'U': zero bytes and the stats, a learned list, and 8 more bytes.

    The squad byte is at the record end - 6. The reparse stub keeps unit_recs at the full length of s1.
    """
    tail = bytearray(8)
    tail[-6] = squad
    s = _bare_save(bytes(STATS_AT + 64) + _learned_bytes(learned) + bytes(tail))
    s.unit_recs = [('U', 0, len(s.s1))]

    def reparse():
        s.unit_recs = [('U', 0, len(s.s1))]
    s.reparse = reparse
    return s


@pytest.mark.parametrize('stat, value', [('level', 37), ('hp', 9999), ('mdf', -1)])
def test_set_unit_stat_int_stat(stat, value):
    """SE-MODEL-39: set_unit_stat writes an int stat, and unit_info reads the same value back.

    Preconditions: a synthetic unit record with all stats 0. Input: level 37, hp 9999, mdf -1 (the last stat).
    Result: the value in unit_info, the other stats 0, dirty `True`, 1 history line.
    """
    s = _unit_save()
    s.set_unit_stat('U', stat, value, 'risky')
    stats = s.unit_info('U')['stats']
    assert stats[stat] == value
    assert all(v == 0 for k, v in stats.items() if k != stat)
    assert s.dirty and len(s.history) == 1


@pytest.mark.parametrize('stat', ['speed_f', 'tp_turn_f'])
def test_set_unit_stat_float_stat(stat):
    """SE-MODEL-40: set_unit_stat writes speed_f and tp_turn_f as float32, not as int32.

    Preconditions: a synthetic unit record. Input: the value 1.5.
    Result: unit_info gives the float 1.5 (an int32 1 can give a different value).
    """
    s = _unit_save()
    s.set_unit_stat('U', stat, 1.5, 'risky')
    assert s.unit_info('U')['stats'][stat] == 1.5


@pytest.mark.parametrize('value', [0, 3])
def test_set_unit_squad_inside_range(value):
    """SE-MODEL-41: set_unit_squad accepts 0 and 3 (the 2 boundaries of the correct class).

    Preconditions: a synthetic unit record with squad 1. Input: 0 and 3.
    Result: unit_squad gives the value, and the history line has the squad name.
    """
    s = _unit_save(squad=1)
    s.set_unit_squad('U', value, 'risky')
    assert s.unit_squad('U') == value
    assert s.history[-1][0].endswith(model.Save.SQUADS[value])


@pytest.mark.parametrize('value, error', [(4, IndexError), (-1, ValueError)])
def test_set_unit_squad_outside_range_raises(value, error):
    """SE-MODEL-42: set_unit_squad with 4 or -1 gives an error and changes nothing (the boundaries of the bad classes).

    Preconditions: a synthetic unit record with squad 1. Input: 4 and -1.
    Result: IndexError for 4 (no squad name), ValueError for -1 (not a byte), the same bytes, dirty `False`.
    """
    s = _unit_save(squad=1)
    before = bytes(s.s1)
    with pytest.raises(error):
        s.set_unit_squad('U', value, 'risky')
    assert bytes(s.s1) == before and not s.dirty


def test_set_unit_squad_record_without_squad_byte_raises():
    """SE-MODEL-43: set_unit_squad gives ValueError when the squad byte of the record is not 0 to 3.

    Preconditions: a synthetic unit record with the byte 4 at the squad position. Input: set_unit_squad 1.
    Result: unit_squad `None`, ValueError 'no squad byte', the same bytes.
    """
    s = _unit_save(squad=4)
    before = bytes(s.s1)
    assert s.unit_squad('U') is None
    with pytest.raises(ValueError, match='no squad byte'):
        s.set_unit_squad('U', 1, 'risky')
    assert bytes(s.s1) == before


def _learned_names(s):
    return [nm for _, nm in s.unit_info('U')['learned']]


def test_add_learned_appends_move():
    """SE-MODEL-44: add_learned adds a move at the end of the learned list.

    Preconditions: a synthetic unit record with 1 learned move A. Input: add_learned('U', B, passive=1).
    Result: the learned list [(0, A), (1, B)], dirty `True`, 1 history line.
    """
    s = _unit_save(['BATTLE_ABILITY_TEST_A'])
    s.add_learned('U', 'BATTLE_ABILITY_TEST_B', 1, 'risky')
    assert s.unit_info('U')['learned'] == [(0, 'BATTLE_ABILITY_TEST_A'), (1, 'BATTLE_ABILITY_TEST_B')]
    assert s.dirty and len(s.history) == 1


def test_add_learned_known_move_raises():
    """SE-MODEL-45: add_learned of a move that the unit has gives ValueError and changes nothing.

    Preconditions: a synthetic unit record with the move A. Input: add_learned A.
    Result: ValueError `'already has'`, the same bytes.
    """
    s = _unit_save(['BATTLE_ABILITY_TEST_A'])
    before = bytes(s.s1)
    with pytest.raises(ValueError, match='already has'):
        s.add_learned('U', 'BATTLE_ABILITY_TEST_A', 0, 'risky')
    assert bytes(s.s1) == before


def test_remove_learned_with_2_moves_leaves_1():
    """SE-MODEL-46: remove_learned with 2 moves removes the move (boundary: 2 moves, the smallest correct count).

    Preconditions: a synthetic unit record with the moves A and B. Input: remove_learned A.
    Result: the learned list [B], dirty `True`.
    """
    s = _unit_save(['BATTLE_ABILITY_TEST_A', 'BATTLE_ABILITY_TEST_B'])
    s.remove_learned('U', 'BATTLE_ABILITY_TEST_A', 'safe')
    assert _learned_names(s) == ['BATTLE_ABILITY_TEST_B']
    assert s.dirty


def test_remove_learned_last_move_raises():
    """SE-MODEL-47: remove_learned of the only move gives ValueError and changes nothing (the 1-move guard).

    Preconditions: a synthetic unit record with only the move A. Input: remove_learned A.
    Result: ValueError 'only this one learned move', the same bytes, dirty `False`.
    """
    s = _unit_save(['BATTLE_ABILITY_TEST_A'])
    before = bytes(s.s1)
    with pytest.raises(ValueError, match='only this one learned move'):
        s.remove_learned('U', 'BATTLE_ABILITY_TEST_A', 'safe')
    assert bytes(s.s1) == before and not s.dirty


def test_remove_learned_unknown_move_raises():
    """SE-MODEL-48: remove_learned of a move that the unit does not have gives ValueError.

    Preconditions: a synthetic unit record with the moves A and B. Input: remove_learned C.
    Result: ValueError 'does not have', the same bytes.
    """
    s = _unit_save(['BATTLE_ABILITY_TEST_A', 'BATTLE_ABILITY_TEST_B'])
    before = bytes(s.s1)
    with pytest.raises(ValueError, match='does not have'):
        s.remove_learned('U', 'BATTLE_ABILITY_TEST_C', 'safe')
    assert bytes(s.s1) == before


# ------------------------------------------------------------------------------------------------ game saves: more changes
def _round_trip(s, tmp_path):
    """Encodes the save to a new file in tmp_path and parses it."""
    out = tmp_path / 'round_trip.sav'
    out.write_bytes(s.encoded())
    return model.Save(str(out))


@pytest.mark.saves
def test_remove_unit_record_real_save(any_save, tmp_path):
    """SE-MODEL-49: remove_unit_record removes the record and lowers the count. The result parses again.

    Preconditions: a copy of a game save. Input: remove_unit_record(last unit id).
    Result: 1 unit less, the id is not in unit_ids, dirty `True`, and 1 history line. After an encode and
    a new parse, the units are the same.
    """
    s = model.Save(any_save)
    ids = s.unit_ids()
    s.remove_unit_record(ids[-1], 'danger')
    assert s.unit_ids() == ids[:-1]
    assert s.dirty and len(s.history) == 1
    assert _round_trip(s, tmp_path).unit_ids() == ids[:-1]


@pytest.mark.saves
def test_set_flag_real_save(any_save, tmp_path):
    """SE-MODEL-50: set_flag writes the value of 1 story flag, and the other flags do not change.

    Preconditions: a copy of a game save. Input: the first flag set to the opposite value (0 or 1).
    Result: flag() gives the new value, dirty `True`, the same values for the other flags after an encode and a parse.
    """
    s = model.Save(any_save)
    name, _, old = s.flags['entries'][0]
    s.set_flag(name, 0 if old else 1, 'risky')
    assert s.flag(name)[1] == (0 if old else 1) and s.dirty
    s2 = _round_trip(s, tmp_path)
    assert [(n, v) for n, _, v in s2.flags['entries']] == [(n, v) for n, _, v in s.flags['entries']]


@pytest.mark.saves
def test_set_sysvar_string_value_changes_length(any_save, tmp_path):
    """SE-MODEL-51: set_sysvar of a string variable writes the new text, also when its length changes.

    Preconditions: a copy of a game save with a string variable. Input: the initial text + '_X'.
    Result: the new text, dirty `True`, and the new text after an encode and a new parse.
    """
    s = model.Save(any_save)
    e = next((e for e in s.sysvars['entries'] if e['is_str']), None)
    if e is None:
        pytest.skip('the save has no string variable')
    new = e['value'] + '_X'
    s.set_sysvar(e['name'], new, 'risky')
    assert s.sysvar(e['name'])['value'] == new and s.dirty
    assert _round_trip(s, tmp_path).sysvar(e['name'])['value'] == new


@pytest.mark.saves
def test_verify_real_save_is_true(any_save):
    """SE-MODEL-52: `verify` gives `True` for a game save after a change.

    Preconditions: a copy of a game save. Input: gold + 1, then a `verify()` call.
    Result: `True`.
    """
    s = model.Save(any_save)
    s.set_i32(s.gold_at, s.gold + 1, 'gold', 'safe')
    assert s.verify() is True


def test_verify_bad_reencryption_raises(monkeypatch):
    """SE-MODEL-53: `verify` gives `ParseError` when the encrypted bytes do not decrypt correctly.

    Preconditions: a bare save, tssave.encrypt_blob and tssave.decrypt_blob are stubs, and decrypt_blob gives
    ok `False`. Input: the `verify()` call.
    Result: `ParseError` `'re-encryption check failed'`.
    """
    s = _bare_save()
    s.rest = b''
    monkeypatch.setattr(model.tssave, 'encrypt_blob', lambda plain: plain)
    monkeypatch.setattr(model.tssave, 'decrypt_blob', lambda blob: (blob, False))
    with pytest.raises(model.ParseError, match='re-encryption check failed'):
        s.verify()


def _gvas_header(save_ver=3, pkg_ver=522):
    """The bytes of a small GVAS header with no custom versions and no properties."""
    return (b'GVAS' + i32(save_ver) + i32(pkg_ver) + struct.pack('<HHHI', 4, 27, 2, 0) + model.fstring('branch')
            + i32(3) + i32(0) + model.fstring('/Script/Test') + model.fstring('None'))


def test_tssave_parse_reads_header_after_magic():
    """SE-MODEL-54: tssave.parse reads the header fields after the 4 bytes 'GVAS' (also with python -O).

    Preconditions: none. Input: a synthetic GVAS header (save version 3, package version 522) with no properties.
    Result: save_ver 3, pkg_ver 522, the class '/Script/Test', and no properties.
    This test found DEFECT-SE-4 (with python -O, the read of the 4 bytes was in an assert that did not run).
    The defect is repaired.
    """
    hdr, props = model.tssave.parse(_gvas_header())
    assert (hdr['save_ver'], hdr['pkg_ver'], hdr['class'], props) == (3, 522, '/Script/Test', [])


# ------------------------------------------------------------------------------------------------ parse defects (review)
@pytest.mark.parametrize('i', [1, 15, 30])
def test_find_sysvars_value_that_looks_like_a_count(i):
    """SE-MODEL-55: a value that looks like the count of a shorter table does not hide the variables before it
    (regression, DEFECT-SE-5).

    Preconditions: a synthetic table with the count 41 (40 int entries). The value of entry `i` is the number of
    the entries after it + 1. Input: `_find_sysvars`, `i` = 1, 15, 30.
    Result: `count_at` is the position of the first count, and the table has 40 entries.
    """
    s1, at, flag_at = _sysvar_table(41)
    e = model._find_sysvars(s1, flag_at)['entries'][i - 1]
    s1 = s1[:e['at']] + i32(40 - i + 1) + s1[e['at'] + 4:]
    t = model._find_sysvars(s1, flag_at)
    assert t['count_at'] == at
    assert len(t['entries']) == 40


@pytest.mark.saves
@pytest.mark.parametrize('version, value', [(0x34, 20), (0x39, 21)])
def test_story_point_that_looks_like_a_count_real_save(save_of_version, tmp_path, version, value):
    """SE-MODEL-56: a game save at the story point 20 (0x34) or 21 (0x39) opens with all its script variables
    (regression, DEFECT-SE-5).

    Preconditions: a copy of a game save of the version. Input: `SCENARIO_ANCHOR` = the value, encode, parse.
    Result: the same variable names as before, and `SCENARIO_ANCHOR` has the value.
    """
    s = model.Save(save_of_version(version))
    names = [e['name'] for e in s.sysvars['entries']]
    s.set_sysvar('SCENARIO_ANCHOR', value, 'risky')
    out = tmp_path / 'out.sav'
    out.write_bytes(s.encoded())
    s2 = model.Save(str(out))
    assert [e['name'] for e in s2.sysvars['entries']] == names
    assert s2.sysvar('SCENARIO_ANCHOR')['value'] == value


@pytest.mark.saves
def test_save_unit_values_outside_limits_raise_parse_error(any_save, tmp_path):
    """SE-MODEL-57: a file with a correct checksum and a unit value that is not in the limits gives `ParseError`, not
    `SystemExit` (regression, DEFECT-SE-6).

    Preconditions: a copy of a game save. Input: the HP of the first unit = 10000 (written directly), encode, parse.
    Result: `ParseError` with `records found`.
    """
    s = model.Save(any_save)
    start, _ = s.unit_record(s.unit_ids()[0])
    struct.pack_into('<i', s.s1, start + 84 + 5 * 4, 10000)
    out = tmp_path / 'hp.sav'
    out.write_bytes(s.encoded())
    with pytest.raises(model.ParseError, match='records found'):
        model.Save(str(out))


@pytest.mark.parametrize('ability', ['', 'BATTLE_ABILITY_', 'ITEM_X', 'BATTLE_ABILITY_A B', 'BATTLE_ABILITY_' + 'A' * 64],
                         ids=['no text', 'no name', 'other prefix', 'space', 'too long'])
def test_add_learned_bad_id_raises_and_keeps_the_list(ability):
    """SE-MODEL-58: `add_learned` does not accept an id that the learned list cannot give back (regression,
    DEFECT-SE-11).

    Preconditions: a synthetic unit record with 1 learned move. Input: no text, no name after the prefix, a different
    prefix, a space, and 1 character more than the limit.
    Result: `ValueError` with `is not a move id`, and the same bytes.
    """
    s = _unit_save(['BATTLE_ABILITY_TEST_A'])
    before = bytes(s.s1)
    with pytest.raises(ValueError, match='is not a move id'):
        s.add_learned('U', ability, 0, 'risky')
    assert bytes(s.s1) == before


def test_add_learned_longest_id_can_be_read_back():
    """SE-MODEL-59: `add_learned` accepts the longest id that the learned list can give back (boundary, correct side).

    Preconditions: a synthetic unit record with 1 learned move. Input: the prefix and 63 characters.
    Result: the list has 2 moves.
    """
    s = _unit_save(['BATTLE_ABILITY_TEST_A'])
    s.add_learned('U', 'BATTLE_ABILITY_' + 'A' * 63, 0, 'risky')
    assert _learned_names(s) == ['BATTLE_ABILITY_TEST_A', 'BATTLE_ABILITY_' + 'A' * 63]


@pytest.mark.saves
@pytest.mark.parametrize('version', [0x34, 0x39])
@pytest.mark.parametrize('value', [-1, -2, -10, -32])
def test_negative_stat_of_the_last_unit_keeps_the_end_of_the_array(save_of_version, version, value):
    """SE-MODEL-60: a negative stat of the last unit does not move the end of the unit array (regression, DEFECT-SE-19).

    Preconditions: a copy of a game save of the version. Input: each int stat without a limit = the value, 1 at a time.
    Result: the same gold, the same position of the gold, and `unit_info` gives the value.
    """
    s = model.Save(save_of_version(version))
    uid = s.unit_ids()[-1]
    gold, at = s.gold, s.gold_at
    for stat in ('jump_up', 'jump_down', 'tp', 'str', 'int', 'dex', 'agi', 'luk', 'def', 'mdf'):
        old = s.unit_info(uid)['stats'][stat]
        s.set_unit_stat(uid, stat, value, 'danger')
        assert (s.gold, s.gold_at) == (gold, at), stat
        assert s.unit_info(uid)['stats'][stat] == value
        s.set_unit_stat(uid, stat, old, 'risky')
