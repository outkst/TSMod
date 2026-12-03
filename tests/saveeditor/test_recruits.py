"""Tests for "Add TSMod recruits" (features.add_recruit) on real saves.

Test IDs: SE-REC-<n>. The tests use copies of real saves and the game tables. If a save or the tables are not
there, pytest skips the test.
"""
import struct

import pytest

import tsunits
from saveeditor import checks, features, model


def _fresh_copy(save_of_version, version):
    """A parsed copy of a save of this version, with no TSMod recruit records.

    If the save has recruits, this function removes their records. Thus, the add has work to do.
    """
    s = model.Save(save_of_version(version))
    for uid in sorted(features.recruit_templates()):
        if uid in s.unit_ids():
            s.remove_unit_record(uid, checks.RISKY)
    return s


@pytest.mark.saves
@pytest.mark.gamedata
@pytest.mark.parametrize('version', [0x34, 0x39])
def test_add_recruits_round_trips(save_of_version, game_tables, tmp_path, version):
    """SE-REC-1: the recruits that the add writes are in the file after a new parse (regression, 0x34 saves).

    Preconditions: a copy of a save of the version, and the game tables with the TSMod pak.
    Input: the add for each recruit in `recruit_plan`, as the App does it. Then an encode, a write, and a new parse.
    Result: the unit count is correct. `tsunits` finds the same records. Each recruit has its record bytes, level 1
    or 2, its TSMod class and weapon, and the party value 0. The add adds no Dangerous finding.
    """
    T = game_tables
    if not T.mod_paks:
        pytest.skip('no TSMod pak is installed')
    s = _fresh_copy(save_of_version, version)
    before = {(f.area, f.item, f.message) for f in checks.report(s, T) if f.status == checks.DANGER}
    plan = features.recruit_plan(s, T)
    if not plan:
        pytest.skip('the installed TSMod has no recruit for this save')
    old_ids = s.unit_ids()
    for p in plan:
        features.add_recruit(s, T, p[0], checks.RISKY)
    added = {p[0]: bytes(s.s1[slice(*s.unit_record(p[0]))]) for p in plan}
    out = tmp_path / 'recruits.sav'
    out.write_bytes(s.encoded())

    s2 = model.Save(str(out))
    assert s2.version == version
    assert s2.unit_ids() == sorted(old_ids + list(added))
    assert struct.unpack_from('<i', s2.s1, s2.units_count_at)[0] == len(s2.unit_ids())
    _, recs, _ = tsunits.records(bytes(s2.s1))
    assert [r[0] for r in recs] == s2.unit_ids()
    for uid, rec in added.items():
        cid = uid[15:]
        start, end = s2.unit_record(uid)
        assert bytes(s2.s1[start:end]) == rec
        info = s2.unit_info(uid)
        assert info['stats']['level'] in (1, 2)
        assert info['jobs'] == [f'BATTLE_JOB_CH_{cid}P_1']
        assert info['weapons'] == [f'BATTLE_WEAPON_{cid}P']
        assert rec[-7] == 0
    after = {(f.area, f.item, f.message) for f in checks.report(s2, T) if f.status == checks.DANGER}
    assert after <= before
