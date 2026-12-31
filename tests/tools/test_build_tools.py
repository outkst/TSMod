"""Tests of the tools that build the mod and the release (`tools/*.py` and the generators in `mods/`).

No game, no `luac5.1`, no `repak`, and no UAssetGUI is necessary. Stubs replace these programs and the game pak.
The tests write only in `tmp_path`.
"""
import collections
import importlib
import importlib.util
import json
import os
import re
import runpy
import shutil
import struct
import subprocess
import sys
import types
import zipfile

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TABLE = os.path.join(REPO, 'mods', 'dragan_trap', 'src', 'out', 'Data', 'DataTables', 'ActorAssetTable')
PAK_NAME = 'TRIANGLE_STRATEGY-WindowsNoEditor.pak'
LUA_HEADER = b'\x1bLua\x51\x00\x01\x04\x08\x04\x08\x00'


def write(path, data=''):
    """Writes a file (text or bytes) and its folders. Gives the path as text."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode('utf-8'))
    return str(path)


def load_script(*parts):
    """Imports a script of the repository from its path."""
    path = os.path.join(REPO, *parts)
    spec = importlib.util.spec_from_file_location('tool_' + os.path.basename(path)[:-3], path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def paks(tmp_path, monkeypatch):
    """A Paks folder with a fake game pak. The tools find it through `TS_PAKS_DIR`."""
    write(tmp_path / 'Paks' / PAK_NAME, b'game')
    monkeypatch.setenv('TS_PAKS_DIR', str(tmp_path / 'Paks'))
    return tmp_path / 'Paks'


# ------------------------------------------------------------------------------------------------ build_mod
class Build:
    """A mod with 1 Lua hook, and `build_mod` with stubs for luac and repak. `calls` has the arguments of each call."""

    def __init__(self, tmp, bm, monkeypatch):
        self.tmp, self.bm, self.calls, self.repak_fails = tmp, bm, [], False
        target = 'Newera_Handling/Battle/T'
        self.mod = tmp / 'mod'
        write(self.mod / 'mod.json', json.dumps({'name': 'M', 'lua_append': {'src/a.lua': target}}))
        write(self.mod / 'src' / 'a.lua', 'x = 1\n')
        write(tmp / 'decompiled' / (target + '.lua'), 'y = 1\n')
        write(tmp / 'orig' / (target + '.lub'), bm.lubcrypt.xor(LUA_HEADER + b'old', 5))
        self.lub = os.path.join('stage', 'TRIANGLE_STRATEGY', 'Content', 'LuaScriptBin', 'Src', *target.split('/')) + '.lub'
        monkeypatch.setattr(bm, 'DECOMPILED', str(tmp / 'decompiled'))
        monkeypatch.setattr(bm, 'ORIG', str(tmp / 'orig'))
        monkeypatch.setattr(bm, 'LUAC', write(tmp / 'luac'))
        monkeypatch.setattr(bm, 'REPAK', write(tmp / 'repak'))
        monkeypatch.setattr(bm, 'subprocess', types.SimpleNamespace(run=self.run))

    def run(self, cmd, check=False, cwd=None):
        """luac writes the header and the file name that it got, as Lua 5.1 does. repak writes a small file."""
        self.calls.append((cmd, cwd))
        if cmd[0] == self.bm.LUAC:
            out = os.path.join(cwd or '', cmd[2])
            assert os.path.isfile(os.path.join(cwd or '', cmd[3]))
            open(out, 'wb').write(LUA_HEADER + b'@' + cmd[3].encode())
        else:
            if self.repak_fails: raise subprocess.CalledProcessError(1, cmd)
            open(cmd[-1], 'wb').write(b'new pak')


@pytest.fixture
def build(tmp_path, paks, monkeypatch):
    monkeypatch.delitem(sys.modules, 'build_mod', raising=False)
    bm = importlib.import_module('build_mod')
    yield Build(tmp_path, bm, monkeypatch)
    sys.modules.pop('build_mod', None)


def test_build_keeps_other_files(build):
    """BT-1: a build replaces only its own files in the output folder. A different file stays."""
    out = build.tmp / 'out'
    write(out / 'README.txt', 'mine')
    write(out / 'Other_P.pak', b'other')
    write(out / 'stage' / 'TRIANGLE_STRATEGY' / 'old.uasset')
    write(out / 'M_P.pak', b'old pak')
    build.bm.main([str(build.mod)], None, str(out))
    assert (out / 'README.txt').read_text() == 'mine'
    assert (out / 'Other_P.pak').read_bytes() == b'other'
    assert (out / 'M_P.pak').read_bytes() == b'new pak'
    assert not (out / 'stage' / 'TRIANGLE_STRATEGY' / 'old.uasset').exists()
    assert (out / build.lub).is_file()


@pytest.mark.parametrize('extra', [PAK_NAME, 'mod.json', 'src/level.json', 'stage/notes.txt'])
def test_build_stops_in_a_wrong_folder(build, extra):
    """BT-2: the build stops, and removes nothing, if the output folder holds the game pak, is a mod folder, or has a
    `src` or `stage` folder that is not from a build."""
    out = build.tmp / 'out'
    write(out / extra, 'keep')
    write(out / 'M_P.pak', b'old pak')
    write(out / 'stage' / 'TRIANGLE_STRATEGY' / 'old.uasset')
    with pytest.raises(SystemExit):
        build.bm.main([str(build.mod)], None, str(out))
    assert (out / extra).read_text() == 'keep'
    assert (out / 'M_P.pak').read_bytes() == b'old pak'
    assert (out / 'stage' / 'TRIANGLE_STRATEGY' / 'old.uasset').exists()


@pytest.mark.parametrize('missing', ['mod/mod.json', 'mod/src/a.lua', 'decompiled/Newera_Handling/Battle/T.lua',
                                     'orig/Newera_Handling/Battle/T.lub', 'repak', 'luac'])
def test_missing_source_keeps_the_last_build(build, missing):
    """BT-3: if a source file or a program is missing, the build stops before it removes the last build."""
    out = build.tmp / 'out'
    write(out / 'M_P.pak', b'old pak')
    os.remove(build.tmp / missing)
    with pytest.raises((SystemExit, OSError)):
        build.bm.main([str(build.mod)], 'M', str(out))
    assert (out / 'M_P.pak').read_bytes() == b'old pak'


def test_repak_error_keeps_the_stage_folder(build):
    """BT-4: if repak fails, the build gives the error, and the folder has the name `stage` again. The next build runs."""
    out = build.tmp / 'out'
    build.repak_fails = True
    with pytest.raises(subprocess.CalledProcessError):
        build.bm.main([str(build.mod)], None, str(out))
    assert (out / build.lub).is_file()
    build.repak_fails = False
    build.bm.main([str(build.mod)], None, str(out))
    assert (out / 'M_P.pak').is_file()


def test_script_has_no_folder_of_the_builder(build):
    """BT-5: the compiled script has the relative file name, not the folder of the person who builds."""
    out = build.tmp / 'out'
    build.bm.main([str(build.mod)], None, str(out))
    data = (out / build.lub).read_bytes()
    plain = build.bm.lubcrypt.xor(data, build.bm.lubcrypt.find_offset(data))
    assert plain == LUA_HEADER + b'@Newera_Handling/Battle/T.lua'


def test_mod_json_is_utf8(build, monkeypatch):
    """BT-6: `collect` reads `mod.json` as UTF-8, also when the usual text encoding is cp1252 (Windows)."""
    text = 'Exharm\u00e9 \u2014 \u201cok\u201d'
    write(build.mod / 'mod.json', json.dumps({'name': 'M', 'dt_edits': [{'value': text}]}, ensure_ascii=False))
    monkeypatch.setattr(build.bm, 'open', lambda f, m='r', encoding='cp1252': open(f, m, encoding=encoding), raising=False)
    assert build.bm.collect([str(build.mod)])[2] == [{'value': text}]


def other_drive(path, start=None):
    """`os.path.relpath` as on Windows, when the 2 paths are on different drives."""
    raise ValueError("path is on mount 'C:', start on mount 'D:'")


def test_build_mod_folder_on_a_different_drive(build, monkeypatch):
    """BT-27: a mod folder on a different drive than the tools does not stop the build. The comment has the full path."""
    out = build.tmp / 'out'
    monkeypatch.setattr(os.path, 'relpath', other_drive)
    build.bm.main([str(build.mod)], None, str(out))
    assert (out / 'M_P.pak').read_bytes() == b'new pak'
    text = (out / 'src' / 'Newera_Handling' / 'Battle' / 'T.lua').read_text(encoding='utf-8')
    assert f"appended from {build.mod / 'src' / 'a.lua'} =" in text


def test_char_sheet_build_on_a_different_drive(tmp_path, monkeypatch):
    """BT-28: `char_sheet` writes its sheet for a build on a different drive (stub tables, no recruit)."""
    monkeypatch.setitem(sys.modules, 'npc_audit', types.SimpleNamespace(table=lambda n: {}))      # it reads the game
    monkeypatch.setitem(sys.modules, 'kit_gaps', types.SimpleNamespace(load=dict, specs=list))
    cs = load_script('tools', 'char_sheet.py')
    monkeypatch.setattr(cs, 'staged', lambda d: collections.defaultdict(dict))
    monkeypatch.setattr(cs, 'public_pages', lambda rows, c: None)      # it writes in the repository
    monkeypatch.setattr(cs, 'OUT', write(tmp_path / 'docs' / 'CHARACTERS.md'))
    monkeypatch.setattr(os.path, 'relpath', other_drive)
    cs.main(str(tmp_path / 'b'))
    text = (tmp_path / 'docs' / 'CHARACTERS.md').read_text(encoding='utf-8')
    assert str(tmp_path / 'b').replace(os.sep, '/') in text


@pytest.mark.parametrize('value', [100.1, 109.3, 0.15, 3000000.7, 5])
def test_float_edit(build, monkeypatch, value):
    """BT-7: a decimal value of each size goes into the table as a 32-bit float, and the read-back agrees."""
    import dtparse
    import tspak

    def rows(ua, ue):
        return [], {'R': {'fPower': {'t': 'FloatProperty', 'off': 0, 'size': 4, 'v': struct.unpack_from('<f', ue)[0]}}}
    monkeypatch.setattr(tspak, 'Pak', lambda p: types.SimpleNamespace(read=lambda k: b'\0' * 4))
    monkeypatch.setattr(dtparse, 'parse_bytes', rows)
    monkeypatch.setattr(dtparse, 'parse', lambda p: rows(b'', open(p[:-7] + '.uexp', 'rb').read()))
    build.bm.apply_dt_edits([{'table': 'T', 'row': 'R', 'field': 'fPower', 'value': value}], str(build.tmp / 'stage'))
    out = build.tmp / 'stage' / 'TRIANGLE_STRATEGY' / 'Content' / 'T.uexp'
    assert out.read_bytes() == struct.pack('<f', value)


# ------------------------------------------------------------------------------------------------ verify_stage, kit_audit
def run_verify(monkeypatch, folder):
    """Runs verify_stage.py. The game pak is a stub that gives the table of the repository as the vanilla table."""
    import tspak
    monkeypatch.setattr(tspak, 'Pak', lambda p: types.SimpleNamespace(
        read=lambda k: open(TABLE + os.path.splitext(k)[1], 'rb').read()))
    monkeypatch.setattr(sys, 'argv', ['verify_stage.py', str(folder)])
    with pytest.raises(SystemExit) as e:
        runpy.run_path(os.path.join(REPO, 'tools', 'verify_stage.py'), run_name='__main__')
    return e.value.code


def stage_table(folder, extra=b''):
    base = folder / 'stage' / 'TRIANGLE_STRATEGY' / 'Content' / 'Newera' / 'Data' / 'DataTables' / 'ActorAssetTable'
    for ext in ('.uasset', '.uexp'):
        write(base.with_suffix(ext), open(TABLE + ext, 'rb').read() + (extra if ext == '.uexp' else b''))


def test_verify_ok(tmp_path, paks, monkeypatch, capsys):
    """BT-8: a good table gives `ALL OK` and the exit code 0."""
    stage_table(tmp_path / 'b')
    assert run_verify(monkeypatch, tmp_path / 'b') == 0
    assert 'ALL OK' in capsys.readouterr().out


def test_verify_problem(tmp_path, paks, monkeypatch, capsys):
    """BT-9: a table with an incorrect size gives `PROBLEMS FOUND` and the exit code 1."""
    stage_table(tmp_path / 'b', extra=b'\0')
    assert run_verify(monkeypatch, tmp_path / 'b') == 1
    assert 'PROBLEMS FOUND' in capsys.readouterr().out


@pytest.mark.parametrize('make_stage', [False, True])
def test_verify_nothing_to_check(tmp_path, paks, monkeypatch, capsys, make_stage):
    """BT-10: no stage folder, or no table in it, gives an error, not `ALL OK`."""
    if make_stage: write(tmp_path / 'b' / 'stage' / 'x.lub')
    assert 'nothing was checked' in run_verify(monkeypatch, tmp_path / 'b')
    assert 'ALL OK' not in capsys.readouterr().out


def test_kit_audit_no_stage(tmp_path):
    """BT-11: `kit_audit` gives an error if the stage folder is not there."""
    import kit_audit
    with pytest.raises(SystemExit, match='nothing was checked'):
        kit_audit.main(str(tmp_path / 'no'))


# ------------------------------------------------------------------------------------------------ make_release
@pytest.fixture
def release(tmp_path, monkeypatch):
    """`make_release` with its release folder in `tmp_path`. Gives (the folder of version 9, a function that runs it)."""
    import make_release
    monkeypatch.setattr(make_release, 'RELEASE', str(tmp_path / 'release'))
    out = tmp_path / 'release' / 'TSMod_v9'
    write(out / 'README.txt', 'read me')

    def run(*args):
        monkeypatch.setattr(sys, 'argv', ['make_release.py', '--version', '9', *args])
        make_release.main()
    return out, run


def test_release_and_refresh(release, tmp_path):
    """BT-12: a release has the pak and the editor. A refresh with `--editor-only` keeps the pak. The cache is no obstacle."""
    out, run = release
    run('--pak', write(tmp_path / 'TSMod_P.pak', b'pak'))
    write(out / 'SaveEditor' / 'tools' / 'saveeditor' / 'editor_data' / 'cache' / 'tables.json')
    run('--editor-only')
    names = zipfile.ZipFile(str(out) + '.zip').namelist()
    assert 'TSMod_v9/TSMod_P.pak' in names and 'TSMod_v9/SaveEditor/tools/saveeditor/app.py' in names
    assert not [n for n in names if 'editor_data' in n]


@pytest.mark.parametrize('mode', ['pak', 'editor-only'])
@pytest.mark.parametrize('folder', ['backups/20260101-000000', 'recruit_backups'])
def test_release_keeps_save_backups(release, tmp_path, mode, folder):
    """BT-13: if the editor in the release folder has backups, the tool stops. The backups and the pak stay."""
    out, run = release
    run('--pak', write(tmp_path / 'TSMod_P.pak', b'pak'))
    kept = out / 'SaveEditor' / 'tools' / 'saveeditor' / 'editor_data' / folder / 'x.sav'
    write(kept, b'my save')
    args = ['--editor-only'] if mode == 'editor-only' else ['--pak', write(tmp_path / 'new.pak', b'new')]
    with pytest.raises(SystemExit, match='Nothing was changed'):
        run(*args)
    assert kept.read_bytes() == b'my save'
    assert (out / 'TSMod_P.pak').read_bytes() == b'pak'


def test_editor_only_without_pak(release):
    """BT-14: `--editor-only` in a folder without a pak stops, and makes no zip file."""
    out, run = release
    with pytest.raises(SystemExit, match='no TSMod_P.pak'):
        run('--editor-only')
    assert not os.path.exists(str(out) + '.zip')


# ------------------------------------------------------------------------------------------------ generators
def test_npc_prohibit_needs_the_scripts(tmp_path, monkeypatch):
    """BT-15: without the decompiled battle scripts, the generator stops and writes nothing."""
    mm = load_script('mods', 'npc_prohibit', 'make_mod.py')
    monkeypatch.setattr(mm, 'STORY', str(tmp_path / 'no'))
    monkeypatch.setattr(mm, 'HERE', str(tmp_path))
    with pytest.raises(SystemExit, match='Nothing was written'):
        mm.main()
    assert os.listdir(tmp_path) == []


def test_npc_prohibit_with_scripts(tmp_path, monkeypatch):
    """BT-16: with sufficient battle scripts (limit: 30), the scan gives these scripts and the cut battles."""
    mm = load_script('mods', 'npc_prohibit', 'make_mod.py')
    monkeypatch.setattr(mm, 'STORY', str(tmp_path))
    for i in range(30):
        write(tmp_path / f'b{i}' / 'battle.lua', 'SpawnUnit("U", "UNIT_MASTER_CH_N206", "P", 1)')
    out, _ = mm.scan()
    assert len(out) == 30 + len(mm.EXTRA)


class AllRows(dict):
    """A stub table: each vanilla id has the same row. An id with `TYPO` or with the form of a new id is not there."""
    ROW = dict({f: 10.0 for f in ('fMaxTacticalPoint', 'fUnitSpeed', 'fMaxHitPoint', 'fStrength', 'fIntelligence', 'fDefence',
                                  'fMagicDefence', 'fDexterity', 'fAgility')}, SelfId='S', iSortNumber=1, AbilityName='N',
               AbilityHelp='H', AttackParam='A', eFunctionIconType='X', RankUpMaterial1='None', WeaponAbilityMaterial='None',
               WeaponName='W', JobName='J')
    GROWTH = {k: v for k, v in ROW.items() if k == 'SelfId' or isinstance(v, float)}
    NEW = re.compile(r'TYPO|[NM]\d{3}P|(TIME_BREAK|ALL_OUT_ATTACK|CHARM)P$')

    def __contains__(self, k): return not self.NEW.search(k)

    def __getitem__(self, k):
        if k not in self: raise KeyError(k)
        return self.GROWTH if 'UNITGROWTH' in k else self.ROW

    def get(self, k, default=None): return self[k] if k in self else default


SPECS = sorted(d for d in os.listdir(os.path.join(REPO, 'mods')) if re.fullmatch('recruit_.*_full', d))


def gen(tmp_path, monkeypatch, folder, change=lambda s: None):
    """Runs `gen_recruit` on a copy of a spec. Gives the path of the new `mod.json`."""
    import gen_recruit
    monkeypatch.setattr(gen_recruit, 'load', lambda t: AllRows())
    spec = json.load(open(os.path.join(REPO, 'mods', folder, 'spec.json'), encoding='utf-8'))
    change(spec)
    write(tmp_path / 'spec.json', json.dumps(spec))
    gen_recruit.main(str(tmp_path))
    return tmp_path / 'mod.json'


@pytest.mark.parametrize('folder', SPECS)
def test_gen_recruit_accepts_each_spec(tmp_path, monkeypatch, folder):
    """BT-17: each spec of the repository is correct: each new id that it uses is in the spec."""
    assert gen(tmp_path, monkeypatch, folder).is_file()


@pytest.mark.parametrize('target', ['BATTLE_ABILITY_TYPO', 'BATTLE_BUFFEFFECTATK_TYPO', 'BATTLE_STATUSEFFECTATK_TYPO'])
def test_gen_recruit_target_typo(tmp_path, monkeypatch, target):
    """BT-18: a target of a tree ability that is in no table stops the generator before it writes `mod.json`."""
    def change(spec): spec['tree_abilities'][1]['targets'] = [target]
    with pytest.raises(SystemExit, match='missing id: ' + target):
        gen(tmp_path, monkeypatch, 'recruit_symon_full', change)
    assert not (tmp_path / 'mod.json').exists()


@pytest.mark.parametrize('code, new', [(131, False), (0, False), (131, True), (0, True)])
def test_fix_levels_write(tmp_path, monkeypatch, code, new):
    """BT-19: `write` gives the path only if UAssetGUI has the exit code 0 and wrote the files. An old level is no success."""
    fl = load_script('mods', 'cut_battles', 'maps', 'fix_levels.py')
    monkeypatch.setattr(fl, 'HERE', str(tmp_path))
    monkeypatch.setattr(fl, 'UAG', write(tmp_path / 'UAssetGUI.exe'))
    level = tmp_path / 'out' / 'Newera' / 'Map' / 'Story' / 'd' / 'lv.umap'
    write(level, b'old'); write(level.with_suffix('.uexp'), b'old')

    def run(cmd, **kw):
        if new: write(level, b'new'); write(level.with_suffix('.uexp'), b'new')
        return subprocess.CompletedProcess(cmd, code, '', 'no .NET')
    monkeypatch.setattr(fl.subprocess, 'run', run)
    if code == 0 and new:
        assert fl.write({}, 'lv', 'd') == str(level)
        assert level.read_bytes() == b'new'
    else:
        with pytest.raises(SystemExit, match='UAssetGUI failed'):
            fl.write({}, 'lv', 'd')
        assert not level.exists() or level.read_bytes() == b'new'


@pytest.mark.parametrize('name', ['x.umap', 'x.check.json'])
def test_clone_levels_uag(tmp_path, monkeypatch, name):
    """BT-20: `uag` stops if UAssetGUI fails, also when an old output file is there. With new files, it continues."""
    cl = load_script('mods', 'cut_battles', 'maps', 'clone_levels.py')
    monkeypatch.setattr(cl, 'UAG', write(tmp_path / 'UAssetGUI.exe'))
    out = tmp_path / name
    write(out, b'old'); write(tmp_path / 'x.uexp', b'old')
    monkeypatch.setattr(cl.subprocess, 'run', lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, '', 'error'))
    with pytest.raises(SystemExit, match='UAssetGUI fromjson failed'):
        cl.uag('fromjson', 'in', str(out))

    def good(cmd, **kw):
        write(out, b'new'); write(tmp_path / 'x.uexp', b'new')
        return subprocess.CompletedProcess(cmd, 0, '', '')
    monkeypatch.setattr(cl.subprocess, 'run', good)
    cl.uag('fromjson', 'in', str(out))
    assert out.read_bytes() == b'new'


@pytest.mark.parametrize('script', ['fix_levels.py', 'clone_levels.py'])
def test_map_scripts_without_uassetgui_keep_the_level(tmp_path, monkeypatch, script):
    """BT-24: without `UAssetGUI.exe`, the 2 map scripts stop with a message before they change a file."""
    m = load_script('mods', 'cut_battles', 'maps', script)
    monkeypatch.setattr(m, 'HERE', str(tmp_path))
    monkeypatch.setattr(m, 'UAG', str(tmp_path / 'UAssetGUI.exe'))
    level = tmp_path / 'out' / 'Newera' / 'Map' / 'Story' / 'd' / 'lv.umap'
    files = (level, level.with_suffix('.uexp'), tmp_path / 'out' / 'lv.json')
    for f in files: write(f, b'old')
    with pytest.raises(SystemExit, match='UAssetGUI.exe is not there'):
        if script == 'fix_levels.py': m.write({}, 'lv', 'd')
        else: m.uag('fromjson', str(files[2]), str(level))
    assert [f.read_bytes() for f in files] == [b'old'] * 3


@pytest.mark.parametrize('error', [subprocess.TimeoutExpired('UAssetGUI', 300), OSError('no permission')],
                         ids=['timeout', 'no start'])
@pytest.mark.parametrize('script', ['fix_levels.py', 'clone_levels.py'])
def test_map_scripts_uassetgui_no_result(tmp_path, monkeypatch, script, error):
    """BT-25: if UAssetGUI does not start or does not stop, the message tells how to get the old level back."""
    m = load_script('mods', 'cut_battles', 'maps', script)
    monkeypatch.setattr(m, 'HERE', str(tmp_path))
    monkeypatch.setattr(m, 'UAG', write(tmp_path / 'UAssetGUI.exe'))

    def run(cmd, **kw): raise error
    monkeypatch.setattr(m.subprocess, 'run', run)
    with pytest.raises(SystemExit, match='git checkout -- mods/cut_battles/maps/out') as e:
        if script == 'fix_levels.py': m.write({}, 'lv', 'd')
        else: m.uag('fromjson', 'in', str(tmp_path / 'lv.umap'))
    assert str(error) in str(e.value)


def test_make_trap_bomb_without_uassetgui(tmp_path, monkeypatch):
    """BT-26: without `UAssetGUI.exe`, `make_trap_bomb` stops before it reads or changes a file."""
    tb = load_script('tools', 'make_trap_bomb.py')
    monkeypatch.setattr(tb, 'UAG', str(tmp_path / 'UAssetGUI.exe'))
    monkeypatch.setattr(tb, 'SRC', str(tmp_path / 'not_there.json'))
    with pytest.raises(SystemExit, match='UAssetGUI.exe is not there'):
        tb.main()


# ------------------------------------------------------------------------------------------------ paths, wbmap
def test_save_roots_redirected_documents(tmp_path, monkeypatch):
    """BT-21: `save_roots` finds the saves in the Documents folder that Windows gives (OneDrive), and each folder 1 time."""
    import paths
    real = tmp_path / 'OneDrive' / 'Documents'
    (real / paths.SAVE_TAIL).mkdir(parents=True)
    monkeypatch.setattr(os.path, 'expanduser', lambda p: p.replace('~', str(tmp_path)))
    monkeypatch.setattr(paths, 'library_dirs', lambda: [])
    monkeypatch.setattr(paths, 'windows_documents', lambda: None)
    assert paths.save_roots() == []
    monkeypatch.setattr(paths, 'windows_documents', lambda: str(real))
    assert paths.save_roots() == [str(real / paths.SAVE_TAIL)]
    (tmp_path / 'Documents' / paths.SAVE_TAIL).mkdir(parents=True)
    monkeypatch.setattr(paths, 'windows_documents', lambda: str(tmp_path / 'Documents'))
    assert paths.save_roots() == [str(tmp_path / 'Documents' / paths.SAVE_TAIL)]


@pytest.mark.parametrize('value, expected', [('FOLDER', 'FOLDER'), ('', None), (None, None), (OSError(), None)])
def test_windows_documents(tmp_path, monkeypatch, value, expected):
    """BT-22: `windows_documents` reads the registry value `Personal`. No value, or an error, gives `None`."""
    import paths
    folder = str(tmp_path)

    class Key:
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def query(key, name):
        assert name == 'Personal'
        if isinstance(value, OSError): raise value
        return (folder if value == 'FOLDER' else value), 2
    monkeypatch.setitem(sys.modules, 'winreg', types.SimpleNamespace(
        HKEY_CURRENT_USER=1, OpenKey=lambda root, path: Key(), QueryValueEx=query))
    monkeypatch.setattr(paths, 'os', types.SimpleNamespace(name='nt', path=os.path))
    assert paths.windows_documents() == (folder if expected else None)


def test_wbmap_unreadable_block(monkeypatch, capsys):
    """BT-23: `wbmap` prints the grid of a map with 1 block that it cannot read, and gives the name of the block."""
    import dtparse
    blocks = [{'name': n, 'cls': -1, 'off': i} for i, n in enumerate(('B0', 'B1', 'BAD'))]

    class Parser:
        def __init__(self, names, ue): self.r = types.SimpleNamespace(p=0)

        def props(self):
            if self.r.p == 2: raise ValueError
            return {k: {'v': v} for k, v in (('MapPosX', self.r.p), ('MapAttribute', 'EMapAttribute::SOIL'), ('Height', 3))}
    monkeypatch.setattr(dtparse, 'read_exports', lambda ua: ([], [(0, 0, 0, 'BP_BaseBlock_C')], blocks, 0))
    monkeypatch.setattr(dtparse, 'Parser', Parser)
    monkeypatch.setattr(sys, 'argv', ['wbmap.py', TABLE + '.umap'])
    monkeypatch.setattr('builtins.open', lambda *a, **k: __import__('io').BytesIO(b''))
    runpy.run_path(os.path.join(REPO, 'tools', 'wbmap.py'), run_name='__main__')
    text = capsys.readouterr().out
    assert '1 block(s) could not be read' in text and 'BAD' in text
    assert text.splitlines()[-1].split() == ['0', 'o3', 'o3']
