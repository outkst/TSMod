"""Unit tests for saveeditor.story: the world-map template, the story warp, and the recruits.

Test IDs: SE-STORY-<n>. The story data comes from `tools/saveeditor/story_data.json` (in git). Thus, the tests
without a marker do not use saves or game data.
"""
import pytest

from saveeditor import model, story
from saveeditor.checks import RISKY

FULL_LEN = len(bytes.fromhex(story._data()['worldmap_location_hex']))


# ------------------------------------------------------------------------------------------------ worldmap_location
@pytest.mark.parametrize('version', [0x34, 0x38])
def test_worldmap_location_old_version_removes_5_bytes(version):
    """SE-STORY-1: for version 0x38 and lower, the template has 5 bytes fewer (regression, template on 0x34).

    Preconditions: `story_data.json`. Input: 0x34 (a value in the lower class) and 0x38 (its top boundary).
    Result: the full template without the bytes `[-9:-4]` (the bool and the byte of version 0x39).
    """
    full = bytes.fromhex(story._data()['worldmap_location_hex'])
    assert story.worldmap_location(version) == full[:-9] + full[-4:]
    assert len(story.worldmap_location(version)) == FULL_LEN - 5


@pytest.mark.parametrize('version', [0x39, 0x40])
def test_worldmap_location_new_version_is_full_template(version):
    """SE-STORY-2: for version 0x39 and higher, the template is the full template from `story_data.json`.

    Preconditions: `story_data.json`.
    Input: 0x39 (the bottom boundary of the new class) and 0x40 (a value in that class).
    Result: the full template bytes.
    """
    assert story.worldmap_location(version) == bytes.fromhex(story._data()['worldmap_location_hex'])


def test_worldmap_location_boundary_pair_differs_by_bool_and_byte():
    """SE-STORY-3: the templates for 0x38 and 0x39 are different only in the 5 bytes before the last int32.

    Preconditions: `story_data.json`. Input: 0x38 and 0x39 (the 2 sides of the boundary).
    Result: the same first bytes and the same last 4 bytes. The 0x39 template has 5 more bytes between them.
    """
    old, new = story.worldmap_location(0x38), story.worldmap_location(0x39)
    assert len(new) - len(old) == 5
    assert new[:len(old) - 4] == old[:-4]
    assert new[-4:] == old[-4:]


# ------------------------------------------------------------------------------------------------ small helpers
@pytest.mark.parametrize('anchor, key', [
    ('SA_MS17_H01_HD010', 'MS17_H01'),
    ('SA_UPD01_H01_HD010', 'UPD01_H01'),
    ('SA_GAME_END', 'GAME_END'),
    ('NONE', 'NONE'),
])
def test_part_key_examples_from_docstring(anchor, key):
    """SE-STORY-4: `part_key` gives the chapter part of a point name.

    Preconditions: none. Input: a main-story point name, an extra-story point name, a point name without a part,
    and a name without `'SA_'`. Result: the key from the docstring, or the name without change.
    """
    assert story.part_key(anchor) == key


@pytest.mark.parametrize('title, n', [('Chapter XVIII, Part I', 18), ('Chapter IV', 4), ('Chapter I', 1),
                                      ('Prologue', None), ('', None), (None, None)])
def test_roman_chapter_reads_numbers(title, n):
    """SE-STORY-5: `roman_chapter` reads the Roman number of a chapter title, and gives `None` for other text.

    Preconditions: none. Input: XVIII, IV (a subtraction), I (the smallest), no number, empty, `None`.
    Result: 18, 4, 1, `None`, `None`, `None`.
    """
    assert story.roman_chapter(title) == n


@pytest.mark.parametrize('index', [-1, 0])
def test_is_target_below_range_is_false(index):
    """SE-STORY-6: `is_target` is `False` below index 1 (index 0 is `NONE`).

    Preconditions: `story_data.json`. Input: -1 and 0. Result: `False`.
    """
    assert story.is_target(index) is False


def test_is_target_at_anchor_count_is_false():
    """SE-STORY-7: `is_target` is `False` for the first index after the list of point names (boundary).

    Preconditions: `story_data.json`. Input: `len(anchors())`. Result: `False`, and no `IndexError`.
    """
    assert story.is_target(len(story.anchors())) is False


def test_describe_outside_range_says_not_a_story_point():
    """SE-STORY-8: `describe` gives a clear text for an index that is not in the list of point names.

    Preconditions: `story_data.json`. Input: -1 and `len(anchors())`. Result: `'<n> (not a story point)'`.
    """
    n = len(story.anchors())
    assert story.describe(-1) == '-1 (not a story point)'
    assert story.describe(n) == f'{n} (not a story point)'


# ------------------------------------------------------------------------------------------------ recruits (fake save)
def test_recruit_candidates_only_never_joined_playable(fake_save_factory):
    """SE-STORY-9: `recruit_candidates` gives only playable units (P0xx) with the party condition 0.

    Preconditions: a fake save with these units. P013, P014, and P015 have the party conditions 0, 1, and 2.
    An enemy unit has condition 0. P100 has condition 0 (the pattern accepts only 2 digits after P0).
    Result: `['UNIT_MASTER_CH_P013']`.
    """
    s = fake_save_factory([('UNIT_MASTER_CH_P013', 0, 5), ('UNIT_MASTER_CH_P014', 1, 5),
                           ('UNIT_MASTER_CH_P015', 2, 5), ('UNIT_MASTER_EN_P001', 0, 5),
                           ('UNIT_MASTER_CH_P100', 0, 5)])
    assert story.recruit_candidates(s) == ['UNIT_MASTER_CH_P013']


def test_recruit_now_without_level_sets_dirty(fake_save_factory):
    """SE-STORY-10: `recruit_now` without a level sets party condition 1, `dirty`, and 1 history line (regression).

    Preconditions: a fake save, not dirty, with P013 at condition 0.
    Input: `recruit_now(save, None, [P013], None, RISKY)`.
    Result: `[(P013, 5, 5, None)]`, party condition 1, `dirty` `True`, 1 history line with status `RISKY`.
    """
    s = fake_save_factory([('UNIT_MASTER_CH_P013', 0, 5)])
    out = story.recruit_now(s, None, ['UNIT_MASTER_CH_P013'], None, RISKY)
    assert out == [('UNIT_MASTER_CH_P013', 5, 5, None)]
    assert s.party_state('UNIT_MASTER_CH_P013') == 1
    assert s.dirty is True
    assert len(s.history) == 1 and s.history[0][1] == RISKY


@pytest.mark.parametrize('state', [1, 2])
def test_recruit_now_unit_already_joined_or_left_returns_empty(fake_save_factory, state):
    """SE-STORY-11: `recruit_now` returns `[]` and changes nothing when no unit has party condition 0.

    Preconditions: a fake save with P013 in the party (1) or gone (2). Input: `recruit_now` for P013.
    Result: `[]`, the same party condition, `dirty` `False`, no history line, and no reparse.
    """
    s = fake_save_factory([('UNIT_MASTER_CH_P013', state, 5)])
    before = bytes(s.s1)
    assert story.recruit_now(s, None, ['UNIT_MASTER_CH_P013'], None, RISKY) == []
    assert bytes(s.s1) == before
    assert (s.dirty, s.history, s.reparse_calls) == (False, [], 0)


def test_recruit_now_empty_list_returns_empty(fake_save_factory):
    """SE-STORY-12: `recruit_now` with no unit ids returns `[]` and changes nothing (the empty input class).

    Preconditions: a fake save with 1 unit at party condition 0. Input: `uids` `[]`.
    Result: `[]`, `dirty` `False`, no history line.
    """
    s = fake_save_factory([('UNIT_MASTER_CH_P013', 0, 5)])
    assert story.recruit_now(s, None, [], None, RISKY) == []
    assert (s.dirty, s.history) == (False, [])


def test_recruit_now_unknown_unit_raises_key_error(fake_save_factory):
    """SE-STORY-13: `recruit_now` gives a `KeyError` for a unit without a record.

    Preconditions: a fake save without P099. Input: `uids` `['UNIT_MASTER_CH_P099']`.
    Result: `KeyError`.
    """
    s = fake_save_factory([('UNIT_MASTER_CH_P013', 0, 5)])
    with pytest.raises(KeyError):
        story.recruit_now(s, None, ['UNIT_MASTER_CH_P099'], None, RISKY)


# ------------------------------------------------------------------------------------------------ game saves
def _back_target(s):
    """The nearest story point at or before the save's position that the warp can use."""
    cur = s.sysvar('SCENARIO_ANCHOR')['value']
    idx = next((i for i in range(cur, 0, -1) if story.is_target(i)), None)
    if idx is None:
        pytest.skip('the save has no warp target at or before its story point')
    return idx


@pytest.mark.saves
@pytest.mark.parametrize('version', [0x34, 0x39])
def test_set_position_writes_template_for_version(save_of_version, tmp_path, version):
    """SE-STORY-14: `set_position` writes the world-map template of the save version, and the result round-trips.

    Preconditions: a copy of a game save of version 0x34 or 0x39 (regression, template on 0x34).
    Input: `set_position` to the nearest marker point at or before the current point, an encode, and a file parse.
    Result: the location section is the same as `worldmap_location(version)`, the new file parses with the same
    `s1`, and `SCENARIO_ANCHOR` is the target.
    """
    s = model.Save(save_of_version(version))
    idx = _back_target(s)
    story.set_position(s, idx, RISKY)
    loc = s.parts['location']
    assert bytes(s.s1[loc['at']:loc['end']]) == story.worldmap_location(version)
    out = tmp_path / 'warped.sav'
    out.write_bytes(s.encoded())
    s2 = model.Save(str(out))
    assert s2.s1 == s.s1
    assert s2.sysvar('SCENARIO_ANCHOR')['value'] == idx


@pytest.mark.saves
def test_set_position_sets_dirty_and_history(save_of_version):
    """SE-STORY-15: `set_position` sets `dirty` and adds a 'story warp' history line.

    Preconditions: a copy of a game save of version 0x39. Input: `set_position` to a back target.
    Result: `dirty` `True`, and the last history line starts with 'story warp to'.
    """
    s = model.Save(save_of_version(0x39))
    story.set_position(s, _back_target(s), RISKY)
    assert s.dirty
    assert s.history[-1][0].startswith('story warp to')


@pytest.mark.saves
def test_set_position_non_target_raises_value_error(any_save):
    """SE-STORY-16: `set_position` to index 0 (not a marker point) gives a `ValueError` and changes nothing.

    Preconditions: a copy of a game save. Input: index 0.
    Result: `ValueError`, the same plaintext, and `dirty` `False`.
    """
    s = model.Save(any_save)
    plain = s.plaintext()
    with pytest.raises(ValueError, match='no world-map marker'):
        story.set_position(s, 0, RISKY)
    assert s.plaintext() == plain and not s.dirty


@pytest.mark.saves
def test_recruit_now_real_save_sets_dirty_and_round_trips(any_save, tmp_path):
    """SE-STORY-17: `recruit_now` on a game save sets `dirty`, and the encoded file keeps party condition 1.

    Preconditions: a copy of a game save with a unit at party condition 0.
    Input: `recruit_now(save, None, [uid], None, RISKY)`.
    Result: `dirty` `True`, and party condition 1 after an encode and a new parse.
    """
    s = model.Save(any_save)
    cand = story.recruit_candidates(s)
    if not cand:
        pytest.skip('the save has no never-joined unit')
    story.recruit_now(s, None, [cand[0]], None, RISKY)
    assert s.dirty
    out = tmp_path / 'recruited.sav'
    out.write_bytes(s.encoded())
    s2 = model.Save(str(out))
    assert s2.s1[s2.unit_record(cand[0])[1] + story.PARTY_STATE_AT] == 1


@pytest.mark.saves
@pytest.mark.gamedata
def test_recruit_now_with_level_raises_level(any_save, game_tables):
    """SE-STORY-18: `recruit_now` with a level increases a lower unit to that level (EXP 0), with the game tables.

    Preconditions: a copy of a game save with a unit at party condition 0 below level 50, and the game tables.
    Input: `recruit_now(save, T, [uid], 50, RISKY)`.
    Result: 1 result with new level 50 (the cap), and the record has level 50 and EXP 0.
    """
    s = model.Save(any_save)
    cand = [u for u in story.recruit_candidates(s) if s.unit_info(u)['stats']['level'] < 50]
    if not cand:
        pytest.skip('the save has no never-joined unit below level 50')
    out = story.recruit_now(s, game_tables, [cand[0]], 50, RISKY)
    assert len(out) == 1 and out[0][2] == 50
    st = s.unit_info(cand[0])['stats']
    assert (st['level'], st['exp']) == (50, 0)


# ------------------------------------------------------------------------------------------------ more helpers (story data)
def test_is_target_first_and_last_marker_index_true():
    """SE-STORY-19: `is_target` is `True` at the first marker index (2) and at the last index of the point names.

    Preconditions: `story_data.json`, where index 1 plays on its own, index 2 (`SA_MS01_X01_HD015`) is the first
    marker, and the last point name is a marker. Input: 1, 2, `len(anchors()) - 1`.
    Result: `False`, `True`, `True` (the 2 sides of the bottom end, and the top end in the range).
    """
    n = len(story.anchors())
    assert story.anchors()[2] == 'SA_MS01_X01_HD015'
    assert (story.is_target(1), story.is_target(2), story.is_target(n - 1)) == (False, True, True)


@pytest.mark.parametrize('index, kind', [
    (-1, 'no story data'),          # below the range
    (0, 'no story data'),           # NONE has no point data
    (1, 'plays on its own'),        # ANCHOR_AUTO_EVENT
    (2, 'map marker'),              # MARKER with icons
    (3, 'narration'),               # ANCHOR_NARRATION
    (46, 'no world map'),           # ANCHOR_NO_WORLD
    ('count', 'no story data'),     # the first index after the list
])
def test_point_kind_each_type(index, kind):
    """SE-STORY-20: `point_kind` gives the text for each point type, and 'no story data' for an index not in the list.

    Preconditions: `story_data.json`. Input: -1, 0, 1, 2, 3, 46, and `len(anchors())`.
    Result: the text in the table.
    """
    if index == 'count':
        index = len(story.anchors())
    assert story.point_kind(index) == kind


@pytest.mark.parametrize('anchor, n', [('SA_MS01_X01_HD015', 1), ('SA_MS17_H01_HD010', 17),
                                       ('SA_UPD01_H01_HD010', None), ('NONE', None)])
def test_chapter_no_reads_main_story_number(anchor, n):
    """SE-STORY-21: `chapter_no` gives the MS number of a main-story point name, and `None` for other point names.

    Preconditions: none. Input: MS01, MS17, an extra-story point name, and `NONE`. Result: 1, 17, `None`, `None`.
    """
    assert story.chapter_no(anchor) == n


@pytest.mark.parametrize('anchor, level', [
    ('SA_MS01_X01_HD015', 2),       # the part MS01_X01 has its own level
    ('SA_MS03_H01_HD010', 3),       # MS03_H01 has no level: the level of the part before it (MS02_X02)
    ('NONE', None),                 # no part before it
])
def test_recommended_level_own_or_earlier_part(anchor, level):
    """SE-STORY-22: `recommended_level` gives the level of the part, or of the nearest part before it, or `None`.

    Preconditions: `story_data.json` (`rec_level`: MS01_X01 = 2, MS02_X02 = 3, no MS03_H01).
    Input: a point name of MS01_X01, a point name of MS03_H01, and `NONE`. Result: 2, 3, `None`.
    """
    assert 'MS03_H01' not in story._fwd()['rec_level']
    assert story.recommended_level(anchor) == level


# ------------------------------------------------------------------------------------------------ plans (game saves)
def _current(s):
    cur = s.sysvar('SCENARIO_ANCHOR')['value']
    if not story.is_target(cur):
        pytest.skip('the save is not at a marker point')
    return cur


def _forward_target(s):
    """The first marker point after the save's position that `forward_plan` accepts without a selection."""
    cur = s.sysvar('SCENARIO_ANCHOR')['value']
    for i in range(cur + 1, min(cur + 40, len(story.anchors()))):
        if story.is_target(i):
            try:
                story.forward_plan(s, i)
                return i
            except ValueError:
                continue
    pytest.skip('no forward target without a choice in the next 40 points')


@pytest.mark.saves
def test_warp_plan_current_point_is_same_point(any_save):
    """SE-STORY-23: `warp_plan` to the current point gives the direction 'same point' and Risky, and changes nothing.

    Preconditions: a copy of a game save at a marker point. Input: `warp_plan(save, current index)`.
    Result: direction 'same point', status Risky, the target is the current point name, the same plaintext.
    """
    s = model.Save(any_save)
    cur = _current(s)
    plain = s.plaintext()
    plan = story.warp_plan(s, cur)
    assert (plan['direction'], plan['status'], plan['target']) == ('same point', RISKY, story.anchors()[cur])
    assert s.plaintext() == plain and not s.dirty


@pytest.mark.saves
def test_warp_plan_earlier_point_is_back(any_save):
    """SE-STORY-24: `warp_plan` to the nearest earlier marker point gives the direction 'back' and Risky.

    Preconditions: a copy of a game save at a marker point with an earlier marker point in the same run.
    Input: `warp_plan(save, the nearest earlier marker index)`.
    Result: direction 'back', status Risky, and the same plaintext.
    """
    s = model.Save(any_save)
    cur = _current(s)
    back = next((i for i in range(cur - 1, 0, -1) if story.is_target(i)), None)
    if back is None:
        pytest.skip('no earlier marker point')
    plain = s.plaintext()
    plan = story.warp_plan(s, back)
    assert (plan['direction'], plan['status']) == ('back', RISKY)
    assert s.plaintext() == plain


@pytest.mark.saves
@pytest.mark.parametrize('index', [0, 'count'])
def test_warp_plan_not_a_target_raises(any_save, index):
    """SE-STORY-25: `warp_plan` to an index that is not a marker point gives a `ValueError`.

    Preconditions: a copy of a game save. Input: 0 (`NONE`) and `len(anchors())` (after the list).
    Result: `ValueError` 'no world-map marker'.
    """
    s = model.Save(any_save)
    if index == 'count':
        index = len(story.anchors())
    with pytest.raises(ValueError, match='no world-map marker'):
        story.warp_plan(s, index)


@pytest.mark.saves
def test_forward_plan_next_target_path_and_no_change(any_save):
    """SE-STORY-26: `forward_plan` to the next forward target gives a path from the current point to the target,
    and does not change the save.

    Preconditions: a copy of a game save with a forward target without a selection.
    Input: `forward_plan(save, target)`.
    Result: `path[0]` is the current point name, `path[-1]` is the target, and the same plaintext.
    """
    s = model.Save(any_save)
    target = _forward_target(s)
    plain = s.plaintext()
    plan = story.forward_plan(s, target)
    cur = s.sysvar('SCENARIO_ANCHOR')['value']
    assert (plan['path'][0], plan['path'][-1]) == (story.anchors()[cur], story.anchors()[target])
    assert s.plaintext() == plain and not s.dirty


@pytest.mark.saves
def test_forward_plan_earlier_target_raises(any_save):
    """SE-STORY-27: `forward_plan` to an earlier marker point gives a `ValueError` and changes nothing.

    Preconditions: a copy of a game save with an earlier marker point. Input: `forward_plan(save, earlier index)`.
    Result: `ValueError` (the forward path cannot get to the target, or a branch on the forward path has a
    selection), and the same plaintext.
    """
    s = model.Save(any_save)
    cur = _current(s)
    back = next((i for i in range(cur - 1, 0, -1) if story.is_target(i)), None)
    if back is None:
        pytest.skip('no earlier marker point')
    plain = s.plaintext()
    with pytest.raises(ValueError):
        story.forward_plan(s, back)
    assert s.plaintext() == plain


@pytest.mark.saves
def test_forward_jump_sets_anchor_and_round_trips(any_save, tmp_path):
    """SE-STORY-28: `forward_jump` moves the save to the target, sets `dirty`, adds history, and the result parses.

    Preconditions: a copy of a game save with a forward target without a selection.
    Input: `forward_jump(save, target, {}, DANGER)`.
    Result: `SCENARIO_ANCHOR` is the target, `dirty` `True`, a 'forward jump' history line, and the same
    `SCENARIO_ANCHOR` after an encode and a new parse.
    """
    from saveeditor.checks import DANGER
    s = model.Save(any_save)
    target = _forward_target(s)
    story.forward_jump(s, target, {}, DANGER)
    assert s.sysvar('SCENARIO_ANCHOR')['value'] == target and s.dirty
    assert any(h[0].startswith('forward jump') for h in s.history)
    out = tmp_path / 'jumped.sav'
    out.write_bytes(s.encoded())
    assert model.Save(str(out)).sysvar('SCENARIO_ANCHOR')['value'] == target
