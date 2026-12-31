"""Unit tests for `saveeditor.checks`: the Safe / Risky / Dangerous ratings and their limits.

Test IDs: SE-CHECK-<n>. The table object is a fake with a small set of ids. Thus, only SE-CHECK-14 uses game data.
"""
import pytest

from saveeditor import checks
from saveeditor.checks import DANGER, RISKY, SAFE


class FakeTables:
    """A fake of `tables.Tables`: a set of ids and class lists that do not change."""

    def __init__(self, ids=(), classes=None):
        self.all_ids = set(ids)
        self.classes = classes or {}

    def unit_classes(self, uid):
        return set(self.classes.get(uid, ()))


@pytest.mark.parametrize('gold, status', [
    (-1, DANGER),            # the top of the negative class
    (0, SAFE),               # the bottom of the usual class
    (5000, SAFE),            # in the usual class
    (9999999, SAFE),         # the top of the usual class
    (10000000, RISKY),       # the bottom of the high class
    (2 ** 31 - 1, RISKY),    # the largest int32
])
def test_gold_status_boundaries(gold, status):
    """SE-CHECK-1: `gold_status` gives Dangerous below 0, Safe from 0 to 9,999,999, and Risky above.

    Preconditions: none. Input: -1, 0, 5000, 9999999, 10000000, 2^31-1.
    Result: the status in the table, and a message for each status that is not Safe.
    """
    s, m = checks.gold_status(gold)
    assert s == status
    assert bool(m) == (status != SAFE)


@pytest.mark.parametrize('level, status', [
    (0, DANGER), (1, SAFE), (25, SAFE), (50, SAFE), (51, RISKY), (99, RISKY), (100, DANGER),
])
def test_level_status_boundaries(level, status):
    """SE-CHECK-2: `level_status`: Dangerous below 1 and above 99, Risky from 51 to 99 (above the cap 50), Safe
    for the other values.

    Preconditions: `LEVEL_CAP` is 50. Input: 0, 1, 25, 50, 51, 99, 100. Result: the status in the table.
    """
    assert checks.level_status(level)[0] == status


@pytest.mark.parametrize('exp, status', [(-1, DANGER), (0, SAFE), (50, SAFE), (99, SAFE), (100, DANGER)])
def test_exp_status_boundaries(exp, status):
    """SE-CHECK-3: `exp_status`: Safe from 0 to 99, Dangerous for the other values.

    Preconditions: none. Input: -1, 0, 50, 99, 100. Result: the status in the table.
    """
    assert checks.exp_status(exp)[0] == status


@pytest.mark.parametrize('count, status', [(-1, DANGER), (0, SAFE), (99, SAFE), (100, RISKY)])
def test_count_status_boundaries(count, status):
    """SE-CHECK-4: `count_status`: Dangerous below 0, Safe from 0 to 99, Risky above 99.

    Preconditions: none. Input: -1, 0, 99, 100. Result: the status in the table.
    """
    assert checks.count_status(count)[0] == status


@pytest.mark.parametrize('stat, value, status', [
    ('hp', 0, DANGER), ('hp', 1, RISKY), ('hp', 9999, RISKY), ('hp', 10000, DANGER),
    ('move_x100', 99, DANGER), ('move_x100', 100, RISKY), ('move_x100', 1500, RISKY), ('move_x100', 1501, DANGER),
    ('str', 10 ** 6, RISKY),         # no record limit for this stat
    ('str', 0, RISKY), ('str', -1, DANGER), ('speed_f', -0.5, DANGER),
    ('hp', None, RISKY),             # no value given
    ('level', 500, SAFE),            # level has a different check (`level_status`)
])
def test_stat_status_record_limits(stat, value, status):
    """SE-CHECK-5: `stat_status`: Dangerous out of the record limits of hp and move and below 0, else Risky. Level is
    Safe (regression, DEFECT-SE-19).

    Preconditions: `RECORD_LIMITS` hp 1-9999, `move_x100` 100-1500. Input: the 2 sides of each limit, a stat
    without a limit (above 0, 0, and below 0), no value, and level. Result: the status in the table.
    """
    assert checks.stat_status(stat, value)[0] == status


@pytest.mark.parametrize('value, status', [(-1, DANGER), (0, RISKY), (1, RISKY), (2, DANGER)])
def test_flag_status_values(value, status):
    """SE-CHECK-6: `flag_status`: Risky for 0 and 1, Dangerous for the other values.

    Preconditions: none. Input: -1, 0, 1, 2. Result: the status in the table.
    """
    assert checks.flag_status(value)[0] == status


@pytest.mark.parametrize('statuses, result', [
    ([], SAFE), ([SAFE], SAFE), ([SAFE, RISKY], RISKY), ([RISKY, DANGER, SAFE], DANGER),
])
def test_worst_gives_most_severe(statuses, result):
    """SE-CHECK-7: `worst` gives the most dangerous status, and Safe for an empty list.

    Preconditions: none. Input: an empty list, 1 item, 2 items, 3 items in mixed order.
    Result: Safe, Safe, Risky, Dangerous.
    """
    assert checks.worst(statuses) == result


def test_worst_accepts_generator():
    """SE-CHECK-8: `worst` accepts an iterator (it makes a list first).

    Preconditions: none. Input: a generator of Risky and Safe. Result: Risky.
    """
    assert checks.worst(s for s in (RISKY, SAFE)) == RISKY


@pytest.mark.parametrize('rid, status', [
    ('BATTLE_JOB_A', SAFE),
    ('BATTLE_ABILITY_AUTO_HEAL_TOUGHNESS', RISKY),
    ('BATTLE_ABILITY_UNKNOWN', DANGER),
])
def test_id_status_known_orphan_unknown(rid, status):
    """SE-CHECK-9: `id_status`: Safe for a table id, Risky for a known vanilla orphan, Dangerous for other ids.

    Preconditions: a fake table with `BATTLE_JOB_A`. Input: the 3 ids. Result: Safe, Risky, Dangerous.
    """
    assert checks.id_status(FakeTables({'BATTLE_JOB_A'}), rid)[0] == status


def test_unknown_ids_ignores_known_orphans_and_drops():
    """SE-CHECK-10: `unknown_ids` lists the ids that no table has, without orphans and drop or money items.

    Preconditions: a fake table with `ITEM_POTION`. Input: bytes with `ITEM_POTION`, `ITEM_DROP_X`, `ITEM_MONEY_Y`,
    the known orphan, `BATTLE_JOB_NEW`, and an id in a longer word (`XBATTLE_JOB_Z`).
    Result: ['BATTLE_JOB_NEW'].
    """
    blob = (b'\x00ITEM_POTION\x00ITEM_DROP_X\x00ITEM_MONEY_Y\x00BATTLE_ABILITY_AUTO_HEAL_TOUGHNESS\x00'
            b'BATTLE_JOB_NEW\x00XBATTLE_JOB_Z\x00')
    assert checks.unknown_ids(FakeTables({'ITEM_POTION'}), blob) == ['BATTLE_JOB_NEW']


@pytest.mark.parametrize('known, status', [({'UNIT_MASTER_CH_P001', 'BATTLE_JOB_A'}, RISKY),
                                           ({'BATTLE_JOB_A'}, DANGER)])
def test_record_status_unknown_unit_is_dangerous(known, status):
    """SE-CHECK-11: `record_status` is Risky for a record with only known ids, and Dangerous if the unit id is unknown.

    Preconditions: a fake table with the ids of the parameter set. Input: P001 and a record with `BATTLE_JOB_A`.
    Result: Risky, then Dangerous.
    """
    assert checks.record_status(FakeTables(known), 'UNIT_MASTER_CH_P001', b'\x00BATTLE_JOB_A\x00')[0] == status


@pytest.mark.parametrize('job, status', [('BATTLE_JOB_OWN', SAFE), ('BATTLE_JOB_OTHER', RISKY),
                                         ('BATTLE_JOB_NONE', DANGER)])
def test_class_status(job, status):
    """SE-CHECK-12: `class_status`: Safe for a class of the unit, Risky for a different known class, Dangerous for an
    unknown id.

    Preconditions: a fake table where the unit has `BATTLE_JOB_OWN`. Input: the 3 classes.
    Result: Safe, Risky, Dangerous.
    """
    T = FakeTables({'BATTLE_JOB_OWN', 'BATTLE_JOB_OTHER'}, {'U': {'BATTLE_JOB_OWN'}})
    assert checks.class_status(T, 'U', job)[0] == status


def test_new_findings_only_new_ones():
    """SE-CHECK-13: `new_findings` gives the results of `after` that `before` does not have.

    Preconditions: none. Input: before = [A], after = [A (same fields), B].
    Result: [B].
    """
    a1 = checks.Finding(RISKY, 'Units', 'x', 'm')
    a2 = checks.Finding(RISKY, 'Units', 'x', 'm')
    b = checks.Finding(DANGER, 'Items', 'y', 'n')
    assert checks.new_findings([a1], [a2, b]) == [b]


@pytest.mark.saves
@pytest.mark.gamedata
def test_report_real_save_sorted_worst_first(any_save, game_tables):
    """SE-CHECK-14: `report` on a game save gives results with the worst status first.

    Preconditions: a copy of a game save, the game tables. Input: `report(save, T)`.
    Result: a list of `Finding` objects in the sequence Dangerous, Risky, Safe.
    """
    from saveeditor import model
    out = checks.report(model.Save(any_save), game_tables)
    order = [checks.ORDER[f.status] for f in out]
    assert order == sorted(order)


# ---------------------------------------------------------------------------------------- `ability_status` and `report`
class FakeKitTables(FakeTables):
    """`FakeTables` with class learn tables, weapon trees, names, and no mod pak.

    `ability_status` and `report` use it.
    """

    def __init__(self, ids=(), classes=None, learnables=(), weapon_moves=()):
        super().__init__(ids, classes)
        self.learnables = set(learnables)
        self.weapon_moves = set(weapon_moves)
        self.mod_paks = []

    def class_learnables(self, classes):
        return set(self.learnables)

    def weapon_line(self, weapon):
        return [], set(self.weapon_moves)

    def name_of(self, rid):
        return rid


@pytest.mark.parametrize('ability, status', [
    ('BATTLE_ABILITY_CLASS', SAFE),      # in the class learn table
    ('BATTLE_ABILITY_WEAPON', SAFE),     # in the weapon tree
    ('BATTLE_ABILITY_OTHER', RISKY),     # a known id, not in the kit of the unit
    ('BATTLE_ABILITY_NONE', DANGER),     # an id that no table has
])
def test_ability_status_kit_classes(ability, status):
    """SE-CHECK-15: `ability_status`: Safe for a move of the class or weapon kit, Risky for a different known move,
    Dangerous for an unknown id.

    Preconditions: a fake table with 3 known moves, a class kit, and a weapon tree. Input: the 4 moves.
    Result: Safe, Safe, Risky, Dangerous.
    """
    T = FakeKitTables({'BATTLE_ABILITY_CLASS', 'BATTLE_ABILITY_WEAPON', 'BATTLE_ABILITY_OTHER'},
                      learnables={'BATTLE_ABILITY_CLASS'}, weapon_moves={'BATTLE_ABILITY_WEAPON'})
    info = {'jobs': ['BATTLE_JOB_A'], 'weapons': ['BATTLE_WEAPON_A']}
    assert checks.ability_status(T, 'U', ability, info)[0] == status


class FakeReportSave:
    """A fake save for `checks.report`.

    It has 1 unit with n learned moves, gold 0, no maps, no flags, and a `SCENARIO_ANCHOR`.
    """

    def __init__(self, learned=1, anchor=1):
        self.uid = 'UNIT_MASTER_CH_P001'
        self.moves = [f'BATTLE_ABILITY_M{i}' for i in range(learned)]
        self.anchor = anchor
        self.gold = 0
        self.parts = {'maps': []}
        self.flags = {'entries': []}

    def unit_ids(self):
        return [self.uid]

    def unit_info(self, uid):
        return {'stats': {'level': 10}, 'params': [], 'jobs': [], 'weapons': [],
                'learned': [(0, m) for m in self.moves]}

    def sysvar(self, name):
        if name == 'SCENARIO_ANCHOR' and self.anchor is not None:
            return {'value': self.anchor}
        raise KeyError(name)

    def plaintext(self):
        return b''


def _report_tables(save):
    return FakeKitTables({save.uid, *save.moves}, learnables=set(save.moves))


def _findings(save, area, item=None):
    out = checks.report(save, _report_tables(save))
    return [f for f in out if f.area == area and (item is None or f.item == item)]


@pytest.mark.parametrize('learned, risky', [(7, False), (8, True)])
def test_report_learned_move_count_boundary(learned, risky):
    """SE-CHECK-16: `report` gives a Risky result if a unit has more than `SHOWN_LEARNED` (7) learned moves.

    Preconditions: `SHOWN_LEARNED` is 7. A fake save with 1 unit, all moves in its class kit. Input: 7 and 8 moves.
    Result: no Units result for 7. 1 Risky Units result with '8 learned moves' for 8.
    """
    units = _findings(FakeReportSave(learned=learned), 'Units')
    if risky:
        assert [(f.status, f.message.startswith('8 learned moves')) for f in units] == [(RISKY, True)]
    else:
        assert units == []


def test_report_scenario_anchor_missing_is_dangerous():
    """SE-CHECK-17: `report` gives a Dangerous result 'missing' if the save has no `SCENARIO_ANCHOR`.

    Preconditions: a fake save without the variable. Input: `report`. Result: 1 Dangerous Story result 'missing'.
    """
    story_f = _findings(FakeReportSave(anchor=None), 'Story', 'SCENARIO_ANCHOR')
    assert [(f.status, f.message) for f in story_f] == [(DANGER, 'missing')]


@pytest.mark.parametrize('where, dangerous', [('-1', True), ('0', False), ('last', False), ('count', True)])
def test_report_scenario_anchor_range(where, dangerous):
    """SE-CHECK-18: `report` gives a Dangerous result if `SCENARIO_ANCHOR` is not an index of the story points.

    Preconditions: `story_data.json`. Input: -1, 0, the last index, and the number of story points (the 2 sides
    of each end of the range).
    Result: a result 'is not a story point' for -1 and for the number. No result for 0 and the last index.
    """
    from saveeditor import story
    n = len(story.anchors())
    anchor = {'-1': -1, '0': 0, 'last': n - 1, 'count': n}[where]
    story_f = _findings(FakeReportSave(anchor=anchor), 'Story', 'SCENARIO_ANCHOR')
    if dangerous:
        assert [(f.status, f.message) for f in story_f] == [(DANGER, f'{anchor} is not a story point')]
    else:
        assert story_f == []


# ------------------------------------------------------------------------------------------------ item categories
class FakeRows:
    """A fake of the game tables: only the rows of each table."""
    rows = {'GOP_Item_ClassMedal': {'ITEM_MEDAL_A': {}}, 'GOP_Item_UpgradeMaterial': {'ITEM_MATERIAL_A': {}}}


@pytest.mark.parametrize('rid, tables, present, status', [
    ('ITEM_MEDAL_A', ['GOP_Item_ClassMedal'], (), SAFE),
    ('ITEM_MATERIAL_A', ['GOP_Item_ClassMedal'], (), DANGER),
    ('ITEM_MATERIAL_A', ['GOP_Item_ClassMedal'], ('ITEM_MATERIAL_A',), SAFE),
    ('ITEM_MATERIAL_A', ['NOT_LOADED'], (), SAFE),
])
def test_item_map_status_by_category(rid, tables, present, status):
    """SE-CHECK-19: `item_map_status` gives Dangerous for an item of another category (regression, DEFECT-SE-12).

    Preconditions: a fake with 1 medal and 1 material. Input: the medal in the medals. The material in the medals:
    new, and already there. A category whose table did not load.
    Result: Safe, Dangerous, Safe, Safe.
    """
    assert checks.item_map_status(FakeRows(), rid, tables, present)[0] == status
