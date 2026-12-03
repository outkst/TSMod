"""Tests of the App: edit with undo steps, restore of the open file, and the clear view after a failed open.

Test case IDs: SE-APP-<n>. The Tk root is hidden (withdraw). The message boxes and the pick dialog are stubs,
the process check is a stub, and the background load of the game tables does nothing (App.T stays None). The
environment variables point the App at a save folder and a data folder in tmp_path.
"""
import os
import tkinter as tk

import pytest

from saveeditor import app, checks, model, safety
from saveeditor.checks import DANGER, RISKY, SAFE

# The action handlers that a user can start from the tabs (the list of the clear_view fix).
HANDLERS = ('apply_unit_stats', 'apply_conv', 'apply_gold', 'learn', 'unlearn', 'toggle_flag', 'edit_item',
            'add_item', 'remove_item', 'edit_stock', 'restock_all', 'edit_order', 'learn_all', 'promote', 'demote',
            'export_unit', 'unbuy', 'set_story', 'edit_var', 'change_squad', 'fix_issue', 'write_slot')


class Dialogs:
    """Stubs for the message boxes. It records each call. askyesno gives `answer`."""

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

    Each test makes its own App on it (make_app), and the teardown removes the App's widgets and pending
    callbacks. A new tk.Tk() for each test sometimes fails on Windows (Tcl cannot read its library files).
    """
    try:
        root = tk.Tk()
    except tk.TclError as e:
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
    """Factory: make_app(save_dir) gives a new App on the hidden root. Its widgets are removed after the test."""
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
    """An App with a copy of a real save open."""
    a = make_app(os.path.dirname(any_save))
    a.open_path(any_save)
    assert a.save is not None
    return a


def _gold_edit(a, delta=1):
    """An edit function that changes the gold by delta."""
    return lambda: a.save.set_i32(a.save.gold_at, a.save.gold + delta, 'gold', SAFE)


# ------------------------------------------------------------------------------------------------ edit
def test_edit_without_save_sets_status_and_returns_false(make_app, tmp_path):
    """SE-APP-1: edit with no open save sets a status text, returns False, and does not call fn.

    Preconditions: an App on an empty save folder (no save open). Input: edit(SAFE, 'x', fn).
    Expected: False, the status 'No save is open...', fn not called, no message box.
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
    """SE-APP-2: an edit that changes the save adds 1 undo step and sets dirty.

    Preconditions: a real save open, no undo steps. Input: edit(SAFE, 'gold', gold + 1).
    Expected: True, 1 undo step, dirty True, gold + 1.
    """
    a = opened
    gold = a.save.gold
    assert a.edit(SAFE, 'gold', _gold_edit(a)) is True
    assert len(a.save._undo) == 1
    assert a.save.dirty and a.save.gold == gold + 1


@pytest.mark.saves
def test_edit_without_change_adds_no_undo_step(opened):
    """SE-APP-3: an edit that changes nothing adds no undo step (regression, empty undo step).

    Preconditions: a real save open with 1 edit (1 undo step). Input: edit(SAFE, 'none', a function that does nothing).
    Expected: True, still 1 undo step, the same plaintext.
    """
    a = opened
    a.edit(SAFE, 'gold', _gold_edit(a))
    plain = a.save.plaintext()
    assert a.edit(SAFE, 'none', lambda: None) is True
    assert len(a.save._undo) == 1
    assert a.save.plaintext() == plain


@pytest.mark.saves
def test_edit_without_change_keeps_redo_steps(opened):
    """SE-APP-4: an edit that changes nothing keeps the redo steps (regression, empty undo step).

    Preconditions: a real save open, 1 edit, then undo (1 redo step). Input: edit with a function that does nothing.
    Expected: 1 redo step, and redo gives back the edit.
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
    """SE-APP-5: when fn fails after a part of its change, edit gives back the save as it was before.

    Preconditions: a real save open, not dirty. Input: fn changes the gold, then raises ValueError.
    Expected: False, 1 error message, the original plaintext, dirty False, no history, no undo step.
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
    """SE-APP-6: a SystemExit from fn (tsunits layout errors) is caught and rolled back like other errors.

    Preconditions: a real save open. Input: fn changes the gold, then raises SystemExit.
    Expected: False, no SystemExit out of edit, the original gold.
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
    """SE-APP-7: a Dangerous edit asks first. With No, fn is not called and no undo step is added.

    Preconditions: a real save open, askyesno answers No. Input: edit(DANGER, 'x', fn).
    Expected: False, 1 question, fn not called, no undo step.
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
    """(App, restore function): the open App with 1 backup of its save folder, and a pick dialog stub.

    The restore function selects the backup and calls App.restore. The selection must be made directly before
    the call: each refresh_all rebuilds the backup list, and that removes the selection.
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
    """SE-APP-8: a restore of the file that is open opens it again: the edits that are not written are gone.

    Preconditions: a real save open with 1 edit (dirty), a backup of the folder before the edit.
    Input: restore of the open file from that backup.
    Expected: a new Save object, not dirty, the old gold. The question told that the edits are discarded.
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
    """SE-APP-9: a restore that stops before it changes the file (game running) keeps the open save and its edits.

    Preconditions: a real save open with 1 edit, the game-running stub answers True at the restore.
    Input: restore. Expected: the same Save object, still dirty, and the last dialog is an error message.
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
    """SE-APP-10: when the file does not open after the restore, the App has no save and the tabs are empty.

    Preconditions: a real save open, 1 unit selected, model.Save raises after the restore.
    Input: restore. Expected: save None, the status 'could not be opened after the restore', no unit rows,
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
    """Selects the row iid (or the first row) of a tree. If the tree has no row, it adds a test row first."""
    rows = tv.get_children()
    if iid is None or not tv.exists(iid):
        iid = rows[0] if rows else tv.insert('', 'end', iid='TEST_ROW', values=values)
    tv.selection_set(iid)
    return iid


@pytest.mark.saves
def test_handlers_after_failed_open_raise_nothing(opened, monkeypatch):
    """SE-APP-11: after a failed open clears the view, the selections are gone and no action handler raises an error.

    Preconditions: a real save open. 1 unit, 1 flag, 1 item, 1 script variable, 1 Quietus order, and 1 issue
    (a test row with a fix) are selected, and the add-item box has an id. Thus each handler can get to code that
    uses self.save. Then save None and an open_path that fails (model.Save raises). The text dialogs are stubs.
    Input: each handler in HANDLERS.
    Expected: no unit, flag, item, variable, order, or issue selection, an empty issue list, and no exception
    from any handler.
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
    """SE-APP-12: these 3 functions change s1 before the reparse. When the reparse gives an error, App.edit gives
    back the save as it was.

    Preconditions: a real save open, not dirty. The first reparse gives ParseError, and the next reparses are correct.
    Input: edit(RISKY, ...) with insert_unit_record (a copy of the first record with a new id),
    set_map_value('items', a new key, 1), or remove_map_entry('items', the first key).
    Expected: False, 1 error message, the bad reparse was called, the original plaintext, dirty False, no history,
    no undo step.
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
