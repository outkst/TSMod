"""Tests of `saveeditor.features.compare`: each change of the game state must give a row.

Test IDs: SE-FEAT-<n>. The tests use copies of game saves.
"""
import struct

import pytest

from saveeditor import features, model

pytestmark = pytest.mark.saves


@pytest.fixture
def pair(any_save):
    """2 `Save` objects from the same file."""
    return model.Save(any_save), model.Save(any_save)


def test_compare_same_save_is_empty(pair):
    """SE-FEAT-1: 2 equal saves give no difference.

    Preconditions: 2 saves from the same file. Input: `compare`. Result: [].
    """
    assert features.compare(*pair) == []


def test_compare_squad(pair):
    """SE-FEAT-2: a different Golden Route regiment gives 1 row (regression, DEFECT-SE-13).

    Preconditions: 2 equal saves. Input: a different squad for the first unit in the second save.
    Result: 1 row with the 2 names.
    """
    a, b = pair
    uid = a.unit_ids()[0]
    old = a.unit_squad(uid)
    new = 3 if old != 3 else 1
    b.set_unit_squad(uid, new, 'risky')
    assert features.compare(a, b) == [('Units', f'{uid}: Golden Route regiment', a.SQUADS[old], a.SQUADS[new])]


def test_compare_party_state(pair):
    """SE-FEAT-3: a different party state gives 1 row (regression, DEFECT-SE-13).

    Preconditions: 2 equal saves. Input: the party byte of the first unit = 2 (left), or 1 if it was 2.
    Result: 1 row for the party state of the unit.
    """
    a, b = pair
    uid = a.unit_ids()[0]
    at = b.unit_record(uid)[1] - 7
    new = 1 if b.s1[at] == 2 else 2
    b.splice(at, at + 1, bytes([new]), 'party', 'risky')
    [row] = features.compare(a, b)
    assert row[:2] == ('Units', f'{uid}: party') and row[3] == features.PARTY[new]


@pytest.mark.parametrize('part, area', [('choices', 'Dialogue choices'), ('story_chart', 'Story chart')])
def test_compare_choices_and_chart(pair, part, area):
    """SE-FEAT-4: a different dialogue choice or story-chart value gives 1 row (regression, DEFECT-SE-13).

    Preconditions: 2 equal saves with at least 1 entry in the part. Input: the opposite value for the first entry.
    Result: 1 row with the name of the entry.
    """
    a, b = pair
    if not a.parts[part]:
        pytest.skip(f'the save has no {part}')
    key, v = next(iter(b.parts[part].items()))
    at, old = v[0] if isinstance(v, list) else v
    b.set_i32(at, 0 if old else 1, 'x', 'risky')
    [row] = features.compare(a, b)
    assert row[:2] == (area, key)


def test_compare_each_shop_row(save_of_version):
    """SE-FEAT-5: a different stock gives 1 row for each shop row, also if 2 rows have the same id (DEFECT-SE-13).

    Preconditions: 2 equal saves of version 0x34, with an id that is in 2 shop rows. Input: stock + 1, first in 1 row, then in the 2 rows.
    Result: 1 row, then 2 rows. The second one has `(entry 2)`.
    """
    path = save_of_version(0x34)
    a, b = model.Save(path), model.Save(path)
    rows = features.shop(a)
    ids = [r[0] for r in rows]
    sid = next((i for i in ids if ids.count(i) == 2), None)
    if sid is None:
        pytest.skip('the save has no double shop row')
    (_, at1, v1, _), (_, at2, v2, _) = [r for r in rows if r[0] == sid]
    b.set_i32(at1, v1 + 1, 'x', 'safe')
    assert features.compare(a, b) == [('Shop', sid, v1, v1 + 1)]
    b.set_i32(at2, v2 + 1, 'x', 'safe')
    assert features.compare(a, b) == [('Shop', sid, v1, v1 + 1), ('Shop', f'{sid} (entry 2)', v2, v2 + 1)]


def test_compare_other_bytes_give_a_raw_row(pair):
    """SE-FEAT-6: a difference that the list does not read gives a `Raw` row, not an empty list (DEFECT-SE-13).

    Preconditions: 2 equal saves. Input: a different first conviction value of the second set (`b`), which has no row.
    Result: 1 `Raw` row.
    """
    a, b = pair
    at, v = b.parts['convictions']['b'][0]
    struct.pack_into('<i', b.s1, at, v + 1)
    b.reparse()
    [row] = features.compare(a, b)
    assert row[0] == 'Raw' and 'byte(s) differ' in row[3]
