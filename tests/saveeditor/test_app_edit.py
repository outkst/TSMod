"""Tests of the App: a change with undo steps, a restore of the open file, and the clear view after an open error.

Test IDs: SE-APP-<n>. The Tk root is hidden (`withdraw`). The message boxes and the pick dialog are stubs.
The process check is also a stub. The background load of the game tables does nothing (`App.T` stays `None`). The
environment variables point the App at a save folder and a data folder in `tmp_path`.
"""
import os
import tkinter as tk

import pytest

from saveeditor import app, checks, model, safety
from saveeditor.checks import DANGER, RISKY, SAFE

# The action handlers that a user can start from the tabs (the list of the `clear_view` repair).
HANDLERS = ('apply_unit_stats', 'apply_conv', 'apply_gold', 'learn', 'unlearn', 'toggle_flag', 'edit_item',
            'add_item', 'remove_item', 'edit_stock', 'restock_all', 'edit_order', 'learn_all', 'promote', 'demote',
            'export_unit', 'unbuy', 'set_story', 'edit_var', 'change_squad', 'fix_issue', 'write_slot')


class Dialogs:
    """Stubs for the message boxes. It records each call. `askyesno` gives `answer`."""

    def __init__(self):
        self.calls = []
        self.answer = True

    def install(self, monkeypatch):
        mb = app.messagebox
        monkeypatch.setattr(mb, 'askyesno', lambda *a, **k: (self.calls.append(('ask', a[1:2])), self.answer)[1])
        monkeypatch.setattr(mb, 'showinfo', lambda *a, **k: self.calls.append(('info', a[1:2])))
        monkeypatch.setattr(mb, 'showerror', lambda *a, **k: self.calls.append(('error', a[1:2])))
        monkeypatch.setattr(mb, 'showwarning', lambda *a, **k: self.calls.append(('warning', a[1:2])))

    def kinds(self):
        return [k for k, _ in self.calls]


@pytest.fixture
def dialogs(monkeypatch):
    d = Dialogs()
    d.install(monkeypatch)
    return d


@pytest.fixture(scope='module')
def tk_root():
    """1 hidden Tk root for the module.

    Each test makes an App on it (`make_app`), and the teardown removes the widgets and the pending callbacks of the
    App. On Windows, a new `tk.Tk()` for each test is sometimes not satisfactory (Tcl cannot read its library files).
    If Tk has no display, the tests do not run. But if `TSMOD_REQUIRE_TK` has a value (not empty and not `0`), the
    fixture gives a failure. CI sets this value, because a skip in CI can hide a defect in the display setup.
    """
    try:
        root = tk.Tk()
    except tk.TclError as e:
        if os.environ.get('TSMOD_REQUIRE_TK', '') not in ('', '0'):
            pytest.fail(f'no Tk display, and TSMOD_REQUIRE_TK is set: {e}', pytrace=False)
        pytest.skip(f'no Tk display: {e}')
    root.withdraw()
    yield root
    root.destroy()


def _reset_root(root):
    """Removes the widgets and the pending 'after' callbacks of the previous App."""
    for after_id in root.tk.splitlist(root.tk.call('after', 'info')):
        root.after_cancel(after_id)
    for w in root.winfo_children():
        w.destroy()


@pytest.fixture
def make_app(tmp_path, monkeypatch, dialogs, tk_root):
    """Factory: `make_app(save_dir)` gives a new App on the hidden root. The teardown removes its widgets."""
    def make(save_dir):
        monkeypatch.setenv('TSMOD_EDITOR_SAVEDIR', str(save_dir))
        monkeypatch.setenv('TSMOD_EDITOR_DATA', str(tmp_path / 'editor_data'))
        monkeypatch.setenv('TSMOD_EDITOR_PAKS', str(tmp_path / 'no_paks'))
        monkeypatch.setattr(safety, 'game_running', lambda *a, **k: False)
        monkeypatch.setattr(app.App, '_load_tables', lambda self: None)
        return app.App(tk_root)

    yield make
    _reset_root(tk_root)


@pytest.fixture
def opened(make_app, any_save):
    """An App with a copy of a game save open."""
    a = make_app(os.path.dirname(any_save))
    a.open_path(any_save)
    assert a.save is not None
    return a


def _gold_edit(a, delta=1):
    """A change function that changes the gold by `delta`."""
    return lambda: a.save.set_i32(a.save.gold_at, a.save.gold + delta, 'gold', SAFE)


# ------------------------------------------------------------------------------------------------ `edit`
def test_edit_without_save_sets_status_and_returns_false(make_app, tmp_path):
    """SE-APP-1: `edit` with no open save sets a status text, returns `False`, and does not call `fn`.

    Preconditions: an App on an empty save folder (no save open). Input: `edit(SAFE, 'x', fn)`.
    Result: `False`, the status 'No save is open...', `fn` not called, no message box.
    """
    empty = tmp_path / 'empty'
    empty.mkdir()
    a = make_app(empty)
    called = []
    assert a.edit(SAFE, 'x', lambda: called.append(1)) is False
    assert called == []
    assert 'No save is open' in a.status.cget('text')


@pytest.mark.saves
def test_edit_with_change_adds_one_undo_step(opened):
    """SE-APP-2: a change to the save adds 1 undo step and sets `dirty`.

    Preconditions: a game save open, no undo steps. Input: `edit(SAFE, 'gold', gold + 1)`.
    Result: `True`, 1 undo step, `dirty` is `True`, gold + 1.
    """
    a = opened
    gold = a.save.gold
    assert a.edit(SAFE, 'gold', _gold_edit(a)) is True
    assert len(a.save._undo) == 1
    assert a.save.dirty and a.save.gold == gold + 1


@pytest.mark.saves
def test_edit_without_change_adds_no_undo_step(opened):
    """SE-APP-3: an `edit` call that changes nothing adds no undo step (regression, empty undo step).

    Preconditions: a game save open with 1 change (1 undo step).
    Input: `edit(SAFE, 'none', ...)` with an empty function.
    Result: `True`, 1 undo step at this time, the same plaintext.
    """
    a = opened
    a.edit(SAFE, 'gold', _gold_edit(a))
    plain = a.save.plaintext()
    assert a.edit(SAFE, 'none', lambda: None) is True
    assert len(a.save._undo) == 1
    assert a.save.plaintext() == plain


@pytest.mark.saves
def test_edit_without_change_keeps_redo_steps(opened):
    """SE-APP-4: an `edit` call that changes nothing keeps the redo steps (regression, empty undo step).

    Preconditions: a game save open, 1 change, then undo (1 redo step). Input: `edit` with an empty function.
    Result: 1 redo step, and redo gives back the change.
    """
    a = opened
    gold = a.save.gold
    a.edit(SAFE, 'gold', _gold_edit(a))
    a.undo()
    a.edit(SAFE, 'none', lambda: None)
    assert len(a.save._redo) == 1
    a.redo()
    assert a.save.gold == gold + 1


@pytest.mark.saves
def test_edit_failure_undoes_half_change(opened, dialogs):
    """SE-APP-5: if `fn` stops after a part of its change, `edit` gives back the save as it was before.

    Preconditions: a game save open, not dirty. Input: `fn` changes the gold, then gives a `ValueError`.
    Result: `False`, 1 error message, the initial plaintext, `dirty` is `False`, no history, no undo step.
    """
    a = opened
    plain = a.save.plaintext()

    def half():
        _gold_edit(a, 500)()
        raise ValueError('second step failed')

    assert a.edit(RISKY, 'half', half) is False
    assert dialogs.kinds() == ['error']
    assert a.save.plaintext() == plain
    assert (a.save.dirty, a.save.history, len(a.save._undo)) == (False, [], 0)


@pytest.mark.saves
def test_edit_failure_with_system_exit_is_caught(opened, dialogs):
    """SE-APP-6: `edit` catches a `SystemExit` from `fn` (`tsunits` layout errors) and undoes it, as for other errors.

    Preconditions: a game save open. Input: `fn` changes the gold, then gives a `SystemExit`.
    Result: `False`, no `SystemExit` out of `edit`, the initial gold.
    """
    a = opened
    gold = a.save.gold

    def stop():
        _gold_edit(a, 7)()
        raise SystemExit('layout problem')

    assert a.edit(RISKY, 'stop', stop) is False
    assert a.save.gold == gold


@pytest.mark.saves
def test_edit_dangerous_declined_does_nothing(opened, dialogs):
    """SE-APP-7: a Dangerous change shows a question first. With No, `fn` is not called and no undo step is added.

    Preconditions: a game save open, `askyesno` answers No. Input: `edit(DANGER, 'x', fn)`.
    Result: `False`, 1 question, `fn` not called, no undo step.
    """
    a = opened
    dialogs.answer = False
    called = []
    assert a.edit(DANGER, 'x', lambda: called.append(1)) is False
    assert dialogs.kinds() == ['ask'] and called == []
    assert not a.save.can_undo()


# ------------------------------------------------------------------------------------------------ restore
@pytest.fixture
def restore_ready(opened, monkeypatch):
    """(App, restore function): the open App with 1 backup of its save folder, and a stub for the pick dialog.

    The restore function selects the backup and calls `App.restore`. Select the backup directly before the call.
    Each `refresh_all` call makes the backup list again, and that removes the selection.
    """
    a = opened
    a.backup_now()
    bk = a.safety.list_backups()[0]['path']
    fn = os.path.basename(a.path)
    files = [f for f in sorted(os.listdir(bk)) if f.endswith('.sav') and f in model.SLOT_FILES]
    files += [f for f in sorted(os.listdir(bk)) if f.endswith('.sav') and f not in files]

    class FakePick:
        def __init__(self, *args, **kwargs):
            self.result = files.index(fn)

    monkeypatch.setattr(app, 'PickDialog', FakePick)

    def do_restore():
        a.bk_tv.selection_set(bk)
        a.restore()

    return a, do_restore


@pytest.mark.saves
def test_restore_open_file_reopens_it(restore_ready, dialogs):
    """SE-APP-8: a restore of the open file opens it again. The changes that are not written are gone.

    Preconditions: a game save open with 1 change (dirty), a backup of the folder before the change.
    Input: restore of the open file from that backup.
    Result: a new `Save` object, not dirty, the gold from before the change. The question told that the changes
    will be discarded.
    """
    a, do_restore = restore_ready
    gold = a.save.gold
    a.edit(SAFE, 'gold', _gold_edit(a, 100))
    old = a.save
    do_restore()
    assert a.save is not old
    assert not a.save.dirty and a.save.gold == gold
    asked = [t[0] for k, t in dialogs.calls if k == 'ask' and t]
    assert any('will be discarded' in q for q in asked)


@pytest.mark.saves
def test_restore_failed_without_file_change_keeps_edits(restore_ready, monkeypatch, dialogs):
    """SE-APP-9: a restore that stops before it changes the file (the game is on) keeps the open save and its changes.

    Preconditions: a game save open with 1 change. At the restore, the `game_running` stub gives `True`.
    Input: restore. Result: the same `Save` object, dirty at this time, and the last dialog is an error message.
    """
    a, do_restore = restore_ready
    a.edit(SAFE, 'gold', _gold_edit(a, 100))
    old = a.save
    monkeypatch.setattr(safety, 'game_running', lambda *x, **k: True)
    do_restore()
    assert a.save is old and a.save.dirty
    assert dialogs.kinds()[-1] == 'error'


@pytest.mark.saves
def test_restore_failed_reopen_clears_view(restore_ready, monkeypatch):
    """SE-APP-10: if the file does not open after the restore, the App has no save and the tabs are empty.

    Preconditions: a game save open, 1 unit selected, `model.Save` gives an error after the restore.
    Input: restore. Result: save `None`, the status 'could not be opened after the restore', no unit rows,
    no unit selection, and an empty variable list.
    """
    a, do_restore = restore_ready
    uid = a.save.unit_ids()[0]
    a.unit_tv.selection_set(uid)
    a.show_unit()
    assert a.unit_sel == uid

    def boom(path):
        raise ValueError('test: cannot parse')

    monkeypatch.setattr(model, 'Save', boom)
    do_restore()
    assert a.save is None
    assert 'could not be opened after the restore' in a.status.cget('text')
    assert a.unit_sel is None
    assert not a.unit_tv.get_children() and not a.var_tv.get_children()


def _select_row(tv, iid=None, values=()):
    """Selects the row `iid` (or the first row) of a tree. If the tree has no row, it adds a test row first."""
    rows = tv.get_children()
    if iid is None or not tv.exists(iid):
        iid = rows[0] if rows else tv.insert('', 'end', iid='TEST_ROW', values=values)
    tv.selection_set(iid)
    return iid


@pytest.mark.saves
def test_handlers_after_failed_open_raise_nothing(opened, monkeypatch):
    """SE-APP-11: after an open error clears the view, the selections are gone and no action handler gives an error.

    Preconditions: a game save open. These items are selected: 1 unit, 1 flag, 1 item, 1 script variable,
    1 Quietus order, and 1 issue (a test row with a repair). The add-item box has an id. Thus each handler can
    get to code that uses `self.save`. Then save is `None`, and `open_path` is not satisfactory (`model.Save`
    gives an error). The text dialogs are stubs. Input: each handler in `HANDLERS`.
    Result: no unit, flag, item, variable, order, or issue selection, an empty issue list, and no exception
    from the handlers.
    """
    a = opened
    path = a.path
    monkeypatch.setattr(app.simpledialog, 'askstring', lambda *x, **k: None)
    monkeypatch.setattr(app.simpledialog, 'askinteger', lambda *x, **k: None)
    a.unit_tv.selection_set(a.save.unit_ids()[0])
    a.show_unit()
    assert a.unit_sel is not None
    _select_row(a.flag_tv, a.save.flags['entries'][0][0])
    _select_row(a.item_tv, values=('', 'x', 'ITEM_TEST', 1))
    _select_row(a.var_tv)
    _select_row(a.ord_tv, values=('', 'x', 'BATTLE_ORDER_TEST', 'yes', 1, 0))
    a.issues = [checks.Finding(DANGER, 'Units', 'x', 'test', lambda: a.save.set_i32(a.save.gold_at, 1, 'g', SAFE), 'Fix')]
    a.iss_tv.insert('', 'end', iid='0', values=('', '', '', '', ''))
    a.iss_tv.selection_set('0')
    a.add_item_var.set('ITEM_TEST')
    trees = (a.unit_tv, a.flag_tv, a.item_tv, a.var_tv, a.ord_tv, a.iss_tv)
    assert all(tv.selection() for tv in trees)

    def boom(p):
        raise ValueError('test: cannot parse')

    monkeypatch.setattr(model, 'Save', boom)
    a.save = None
    a.open_path(path)
    assert a.unit_sel is None
    assert [tv.selection() for tv in trees] == [()] * len(trees)
    assert a.issues == []
    errors = []
    for name in HANDLERS:
        try:
            getattr(a, name)()
        except Exception as e:      # noqa: BLE001 - the test lists each error
            errors.append(f'{name}: {type(e).__name__}: {e}')
    assert errors == []


@pytest.mark.saves
@pytest.mark.parametrize('call', ['insert_unit_record', 'set_map_value', 'remove_map_entry'])
def test_edit_bad_reparse_after_direct_change_restores_save(opened, dialogs, monkeypatch, call):
    """SE-APP-12: these 3 functions change `s1` before the reparse. If the reparse gives an error, `App.edit` gives
    back the save as it was.

    Preconditions: a game save open, not dirty. The first reparse gives `ParseError`, and the next reparses are correct.
    Input: `edit(RISKY, ...)` with `insert_unit_record` (a copy of the first record with a new id),
    `set_map_value('items', a new key, 1)`, or `remove_map_entry('items', the first key)`.
    Result: `False`, 1 error message, the bad reparse was called, the initial plaintext, `dirty` is `False`,
    no history, no undo step.
    """
    a = opened
    s = a.save
    if call == 'remove_map_entry' and not s.map_by_label('items')['entries']:
        pytest.skip('the save has no items')
    plain = s.plaintext()
    real = s.reparse
    bad = []

    def flaky():
        if not bad:
            bad.append(1)
            raise model.ParseError('test: broken')
        real()
    monkeypatch.setattr(s, 'reparse', flaky)
    if call == 'insert_unit_record':
        st, en = s.unit_record(s.unit_ids()[0])
        rec = bytes(s.s1[st:en])
        fn = lambda: s.insert_unit_record('UNIT_MASTER_CH_P999', rec, RISKY)
    elif call == 'set_map_value':
        fn = lambda: s.set_map_value('items', 'ITEM_TEST_NEW', 1, RISKY)
    else:
        key = s.map_by_label('items')['entries'][0][0]
        fn = lambda: s.remove_map_entry('items', key, RISKY)
    assert a.edit(RISKY, call, fn) is False
    assert dialogs.kinds() == ['error'] and bad == [1]
    assert s.plaintext() == plain
    assert (s.dirty, s.history, len(s._undo)) == (False, [], 0)


# ------------------------------------------------------------------------------------------------ write to a slot
def _write_ready(a, monkeypatch):
    """1 change in the open save. `find_save_dirs` gives no folder. Returns the bytes that were opened."""
    monkeypatch.setattr(safety, 'find_save_dirs', lambda: [])
    assert a.edit(SAFE, 'gold', _gold_edit(a))
    return a.save.data


def _newer_save(a):
    """Puts a different save (gold + 1000) in the slot, as the game or Steam Cloud does. Returns its bytes."""
    s = model.Save(a.path)
    s.set_i32(s.gold_at, s.gold + 1000, 'gold', SAFE)
    with open(a.path, 'wb') as f:
        f.write(s.encoded())
    return s.encoded()


@pytest.mark.saves
def test_write_slot_not_changed_asks_1_time(opened, dialogs, monkeypatch):
    """SE-APP-13: a write to a slot that did not change since it was opened shows 1 question, as before.

    Preconditions: a game save open with 1 change. Input: `write_slot`, the answers are Yes.
    Result: 1 question and 1 message. The file has the new gold. The backup is not pinned.
    """
    a = opened
    _write_ready(a, monkeypatch)
    gold = a.save.gold
    a.write_slot()
    assert dialogs.kinds() == ['ask', 'info']
    assert model.Save(a.path).gold == gold
    assert [b['pinned'] for b in a.safety.list_backups()] == [False]


@pytest.mark.saves
@pytest.mark.parametrize('answer', [False, True])
def test_write_slot_changed_since_open_asks_first(opened, dialogs, monkeypatch, answer):
    """SE-APP-14: if the slot changed since it was opened, `write_slot` first shows the 2 saves and asks (DEFECT-SE-7).

    Preconditions: a game save open with 1 change. Then a different save goes into the slot. Input: `write_slot` with
    No, and with Yes.
    Result: the first question tells about the change. No: the slot keeps the newer save, and there is no backup.
    Yes: the slot has the change, and a pinned backup has the newer save.
    """
    a = opened
    _write_ready(a, monkeypatch)
    gold = a.save.gold
    newer = _newer_save(a)
    dialogs.answer = answer
    a.write_slot()
    assert 'CHANGED' in dialogs.calls[0][1][0] and 'In the slot now:' in dialogs.calls[0][1][0]
    if not answer:
        assert dialogs.kinds() == ['ask']
        assert open(a.path, 'rb').read() == newer and a.safety.list_backups() == []
        assert a.save.dirty
        return
    assert model.Save(a.path).gold == gold
    [b] = a.safety.list_backups()
    assert b['pinned']
    assert open(os.path.join(b['path'], os.path.basename(a.path)), 'rb').read() == newer


@pytest.mark.saves
def test_write_slot_refuses_a_backup_and_other_files(opened, dialogs, monkeypatch, tmp_path):
    """SE-APP-15: `write_slot` does not write to a backup or to a file that is not a slot (DEFECT-SE-8).

    Preconditions: 1 backup. Input: open the save in the backup, change it, `write_slot`. The same with `friend.sav`.
    Result: 1 message for each, no question, and the bytes of the 2 files do not change.
    """
    a = opened
    a.backup_now()
    data = a.save.data
    friend = tmp_path / 'friend.sav'
    friend.write_bytes(data)
    for path in (os.path.join(a.safety.list_backups()[0]['path'], os.path.basename(a.path)), str(friend)):
        a.save = None
        a.open_path(path)
        _write_ready(a, monkeypatch)
        dialogs.calls.clear()
        a.write_slot()
        assert dialogs.kinds() == ['info']
        assert open(path, 'rb').read() == data


# ------------------------------------------------------------------------------------------------ files that do not parse
@pytest.mark.saves
def test_slot_that_does_not_parse_stays_in_the_list(opened, dialogs, monkeypatch):
    """SE-APP-16: a slot with a unit value that is not in the limits does not stop the editor (DEFECT-SE-6).

    Preconditions: a game save open. A second slot with a correct checksum and HP 10000. Input: `refresh_slots`,
    "Add unit from another save", and "Compare" with that file.
    Result: the list shows the slot with `cannot read`. The 2 other actions show an error. The open save stays.
    """
    a = opened
    s = model.Save(a.path)
    start, _ = s.unit_record(s.unit_ids()[0])
    s.s1[start + 84 + 20:start + 84 + 24] = (10000).to_bytes(4, 'little')
    bad = os.path.join(os.path.dirname(a.path), 'TRIANGLE_STRATEGY-SaveData_9.sav')
    with open(bad, 'wb') as f:
        f.write(s.encoded())
    a.refresh_slots()
    assert any('cannot read' in x for x in a.slot_box['values'])
    monkeypatch.setattr(app.filedialog, 'askopenfilename', lambda *x, **k: bad)
    a.inject_unit()
    a.compare_with('file')
    assert dialogs.kinds() == ['error', 'error'] and a.save is not None


# ------------------------------------------------------------------------------------------------ learn and items
@pytest.mark.saves
def test_learn_with_empty_box_does_nothing(opened, dialogs):
    """SE-APP-17: Learn with an empty box changes nothing (DEFECT-SE-11).

    Preconditions: a game save open, 1 unit selected, no text in the box. Input: `learn`.
    Result: no dialog, the save is not dirty.
    """
    a = opened
    a.unit_tv.selection_set(a.save.unit_ids()[0])
    a.show_unit()
    a.learn_var.set('')
    a.learn()
    assert dialogs.calls == [] and not a.save.dirty


@pytest.mark.saves
def test_add_item_of_other_category(opened, dialogs):
    """SE-APP-18: an item of another category is Dangerous, and a new category clears the box (DEFECT-SE-12).

    Preconditions: a game save open, fake tables with 1 medal and 1 material, the category Class medals, and the
    answer No. Input: `add_item` with the material. Then `switch_items`.
    Result: 1 question, the save is not dirty, and the box is empty.
    """
    a = opened

    class Tables:
        rows = {'GOP_Item_ClassMedal': {'ITEM_MEDAL_T': {}}, 'GOP_Item_UpgradeMaterial': {'ITEM_MATERIAL_T': {}}}
        all_ids = {'ITEM_MEDAL_T', 'ITEM_MATERIAL_T'}
        name_of = staticmethod(lambda rid: rid)

    a.T = Tables()
    dialogs.answer = False
    a.item_map.set('Class medals')
    a.add_item_var.set('ITEM_MATERIAL_T')
    a.add_item()
    assert dialogs.kinds() == ['ask'] and 'Dangerous' in dialogs.calls[0][1][0]
    assert not a.save.dirty
    a.switch_items()
    assert a.add_item_var.get() == ''


# ------------------------------------------------------------------------------------------------ the open slot
@pytest.mark.saves
def test_slot_lists_do_not_show_the_open_slot(opened, monkeypatch):
    """SE-APP-19: Copy to slot and Compare do not show the open slot, also if its path has a different spelling
    (regression, DEFECT-SE-17).

    Preconditions: a slot of the save folder opened with a path that has `./` (as "Open file..." gives a different
    spelling on Windows). A stub records the lists. Input: `copy_to_slot` and `compare_with('slot')`, no selection.
    Result: no list has the name of the open slot. The 9 other slots are in the list of Copy to slot.
    """
    a = opened
    folder, name = os.path.split(a.path)
    a.save = None
    a.open_path(os.path.join(os.path.dirname(folder), '.', os.path.basename(folder), name))
    assert a.save is not None
    lists = []

    class FakePick:
        def __init__(self, root, title, options):
            lists.append(options)
            self.result = None
    monkeypatch.setattr(app, 'PickDialog', FakePick)
    monkeypatch.setattr(a, 'pick', lambda title, options: lists.append(options))
    a.copy_to_slot()
    a.compare_with('slot')
    label = model.SLOT_FILES[name]
    assert len(lists[0]) == 9 and len(lists) == 2
    assert not [x for options in lists for x in options if x == label or x.startswith(label + ' ')]


@pytest.mark.saves
def test_save_copy_refuses_the_backup_folder(opened, dialogs, monkeypatch, tmp_path):
    """SE-APP-20: "Save copy as..." does not write in the backup folder, because `prune` deletes old backups
    (regression, DEFECT-SE-20).

    Preconditions: a game save open, 1 backup. Input: `save_copy` to a new name in the backup, to the backup folder, and
    to a different folder.
    Result: 2 messages with `backup folder`, and the backup folder does not change. The copy in the different folder has
    the bytes of the save.
    """
    a = opened
    a.backup_now()
    dialogs.calls.clear()
    bk = a.safety.list_backups()[0]['path']
    before = sorted(os.listdir(bk)), os.listdir(a.safety.backup_dir)
    copy = tmp_path / 'edited_copy.sav'
    for path in (os.path.join(bk, copy.name), os.path.join(a.safety.backup_dir, copy.name), str(copy)):
        monkeypatch.setattr(app.filedialog, 'asksaveasfilename', lambda path=path, **k: path)
        a.save_copy()
    assert dialogs.kinds() == ['error', 'error', 'info']
    assert all('backup folder' in c[1][0] for c in dialogs.calls[:2])
    assert (sorted(os.listdir(bk)), os.listdir(a.safety.backup_dir)) == before
    assert copy.read_bytes() == a.save.encoded()
