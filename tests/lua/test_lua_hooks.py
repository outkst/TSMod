"""Pytest part of the stub-based Lua tests for the `BattleBase` hooks of TSMod.

Each Lua test (`LUA-DT-<n>`, `LUA-HE-<n>`, `LUA-PM-<n>`, `LUA-WT-<n>`) runs in a different Lua process: `lua5.1 runner.lua <file> <case>`.
The syntax tests (`LUA-SYN-<n>`) run `luac5.1 -p` on each `mods/*/src/*.lua` file.
The mutation tests copy a mod file to a temporary folder and change 1 part. Then they make sure that the result
of the Lua test is a failure.
The tests do not change the files in `mods/`.
"""
import glob
import os
import re
import subprocess

import pytest

pytestmark = pytest.mark.lua

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
RUNNER = os.path.join(HERE, 'runner.lua')
TIMEOUT_S = 30

DRAGAN_TESTS = os.path.join(HERE, 'test_dragan.lua')
HEROIC_TESTS = os.path.join(HERE, 'test_heroic_end.lua')
PUPPET_TESTS = os.path.join(HERE, 'test_puppet_master.lua')
WINTER_TESTS = os.path.join(HERE, 'test_winters_touch.lua')
DRAGAN_MOD = os.path.join(REPO, 'mods', 'dragan_trap', 'src', 'battlebase_append.lua')
HEROIC_MOD = os.path.join(REPO, 'mods', 'landroi_heroic_end', 'src', 'battlebase_append.lua')
PUPPET_MOD = os.path.join(REPO, 'mods', 'd_hooks', 'src', 'battlebase_append.lua')
WINTER_MOD = os.path.join(REPO, 'mods', 'b2_hooks', 'src', 'battlebase_append.lua')

# Lua tests that show a defect in `mods/`. Each one gets a strict `xfail` mark.
# DEFECT-LUA-1 (LUA-DT-35) is repaired: at this time, an error of `IsStatusEffectTriggered` counts as a check error.
DEFECTS = {}

# Mutants: (test ID, test file, mod file, initial text, new text). On the mutant, the test result must be a failure.
MUTANTS = [
    ('LUA-DT-32', DRAGAN_TESTS, DRAGAN_MOD,
     'local TSMOD_SC_MAX_ERR = 3', 'local TSMOD_SC_MAX_ERR = 4'),
    ('LUA-DT-31', DRAGAN_TESTS, DRAGAN_MOD,
     'm.Err >= TSMOD_SC_MAX_ERR', 'm.Err >= TSMOD_SC_MAX_ERR - 1'),
    ('LUA-DT-9', DRAGAN_TESTS, DRAGAN_MOD,
     '    if pos == nil then return end\n', ''),
    ('LUA-DT-29', DRAGAN_TESTS, DRAGAN_MOD,
     'if p ~= nil then m.X = p.X; m.Y = p.Y end', 'm.X = p.X; m.Y = p.Y'),
    ('LUA-DT-12', DRAGAN_TESTS, DRAGAN_MOD,
     '<= 1 and IsBattleUnitDead', '<= 2 and IsBattleUnitDead'),
    ('LUA-DT-26', DRAGAN_TESTS, DRAGAN_MOD,
     'hp < m.Hp', 'hp <= m.Hp'),
    # DEFECT-LUA-1 again: an error when the hook reads the status gives `status gone`.
    ('LUA-DT-35', DRAGAN_TESTS, DRAGAN_MOD,
     'if not oks then return false, s end', 'if not oks then s = false end'),
    ('LUA-DT-44', DRAGAN_TESTS, DRAGAN_MOD,
     'if not oks then return false, s end', 'if not oks then s = false end'),
    # The mod does not give the status argument.
    ('LUA-DT-46', DRAGAN_TESTS, DRAGAN_MOD,
     'pcall(IsStatusEffectTriggered, u, TSMOD_SC_STATUS)', 'pcall(IsStatusEffectTriggered, u)'),
    ('LUA-DT-46', DRAGAN_TESTS, DRAGAN_MOD,
     'local TSMOD_SC_STATUS = EStatusEffectDELAY_DAMAGE or 34', 'local TSMOD_SC_STATUS = EStatusEffectDELAY_DAMAGE or 35'),
    ('LUA-HE-13', HEROIC_TESTS, HEROIC_MOD,
     'fell from the attack of the skill")\n    return\n', 'fell from the attack of the skill")\n'),
    ('LUA-HE-4', HEROIC_TESTS, HEROIC_MOD,
     '    return 0\n', '    return r\n'),
    ('LUA-HE-8', HEROIC_TESTS, HEROIC_MOD,
     'if u ~= TSMOD_HE_UNIT and IsBattleUnitDead', 'if IsBattleUnitDead'),
    ('LUA-HE-15', HEROIC_TESTS, HEROIC_MOD,
     'st.Hp > 0', 'st.Hp > 1'),
    # DEFECT-LUA-2 again: the action of a different unit uses the old list of units.
    ('LUA-PM-3', PUPPET_TESTS, PUPPET_MOD,
     'if before == nil or activeUnit ~= tsmod_d_before_unit then', 'if before == nil then'),
    # DEFECT-LUA-3 again: after a resumed battle, the hook does not know the Hierophant of the player.
    ('LUA-PM-5', PUPPET_TESTS, PUPPET_MOD,
     'return ok and ours\n', 'return false\n'),
    ('LUA-PM-6', PUPPET_TESTS, PUPPET_MOD,
     'GetTeamId(activeUnit) == ETeamIdTEAM_A and ', ''),
    # DEFECT-LUA-4 again: a new unit with a name from before stays an enemy.
    ('LUA-PM-9', PUPPET_TESTS, PUPPET_MOD,
     '(TSMOD_D_FLIPPED[u] == nil or GetTeamId(u) ~= ETeamIdTEAM_A)', 'TSMOD_D_FLIPPED[u] == nil'),
    ('LUA-PM-10', PUPPET_TESTS, PUPPET_MOD,
     ' and (TSMOD_D_FLIPPED[u] == nil or GetTeamId(u) ~= ETeamIdTEAM_A)', ''),
    # DEFECT-LUA-5 again: the hook does not examine the unit.
    ('LUA-WT-2', WINTER_TESTS, WINTER_MOD,
     'gid == TSMOD_B2_WINTER and tsmod_b2_is_plinius(activeUnit)', 'gid == TSMOD_B2_WINTER'),
    ('LUA-WT-3', WINTER_TESTS, WINTER_MOD,
     'return ok and id == TSMOD_B2_PLINIUS', 'return false'),
]

# Finds only the tests that start at column 0. `test_case_ids_match_runner()` makes sure that it finds all of them.
CASE_RE = re.compile(r'^(?:case|wrapper_case)\("(LUA-[A-Z]+-\d+)"', re.MULTILINE)


def case_ids(test_file):
    """Reads the test IDs of a Lua test file, in the sequence of the file.

    Args:
        test_file: The path of a Lua test file, for example `test_dragan.lua`.

    Returns:
        A list of test IDs, for example `['LUA-DT-1', 'LUA-DT-2']`.
    """
    with open(test_file, encoding='utf-8') as f:
        return CASE_RE.findall(f.read())


def lua_params():
    """Gives 1 pytest parameter for each Lua test. A test for a defect gets a strict `xfail` mark."""
    params = []
    for test_file in (DRAGAN_TESTS, HEROIC_TESTS, PUPPET_TESTS, WINTER_TESTS):
        for cid in case_ids(test_file):
            marks = []
            if cid in DEFECTS:
                marks.append(pytest.mark.xfail(strict=True, reason=DEFECTS[cid]))
            params.append(pytest.param(test_file, cid, id=cid, marks=marks))
    return params


def read_source(path):
    """Reads a mod file with LF line ends. A checkout with `core.autocrlf=true` has CRLF line ends.

    Args:
        path: The path of the mod file.

    Returns:
        The text of the file, with each CRLF changed to LF.
    """
    with open(path, encoding='utf-8', newline='') as f:
        return f.read().replace('\r\n', '\n')


def run_case(lua, test_file, cid, mod_file=None):
    """Runs 1 Lua test in a new Lua process.

    Args:
        lua: The path of the Lua 5.1 interpreter.
        test_file: The Lua test file.
        cid: The test ID.
        mod_file: A different mod file (for a mutant), or `None` for the file in `mods/`.

    Returns:
        The `subprocess.CompletedProcess`. Its `stdout` has 1 line: `PASS <id>` or `FAIL <id>: <message>`.
    """
    args = [lua, RUNNER, test_file, cid]
    if mod_file is not None:
        args.append(mod_file)
    return subprocess.run(args, capture_output=True, text=True, timeout=TIMEOUT_S, cwd=REPO)


@pytest.mark.parametrize('test_file,cid', lua_params())
def test_lua_case(lua51, test_file, cid):
    """Runs 1 stub-based Lua test on the mod file in `mods/`."""
    proc = run_case(lua51, test_file, cid)
    out = (proc.stdout + proc.stderr).strip()
    assert proc.returncode == 0, out
    assert out == 'PASS ' + cid, out


@pytest.mark.parametrize('test_file', [DRAGAN_TESTS, HEROIC_TESTS, PUPPET_TESTS, WINTER_TESTS],
                         ids=['dragan', 'heroic_end', 'puppet_master', 'winters_touch'])
def test_case_ids_match_runner(lua51, test_file):
    """Makes sure that `CASE_RE` finds each test that the runner has, in the same sequence, and each ID 1 time."""
    proc = subprocess.run([lua51, RUNNER, test_file, 'list'], capture_output=True, text=True,
                          timeout=TIMEOUT_S, cwd=REPO)
    assert proc.returncode == 0, (proc.stdout + proc.stderr).strip()
    runner_ids = proc.stdout.split()
    found = case_ids(test_file)
    assert runner_ids, 'the runner lists no cases in %s' % test_file
    assert found == runner_ids, (
        'CASE_RE finds %d cases, the runner has %d. Only in the runner: %s. Only in CASE_RE: %s.'
        % (len(found), len(runner_ids), sorted(set(runner_ids) - set(found)),
           sorted(set(found) - set(runner_ids))))
    assert len(set(runner_ids)) == len(runner_ids), 'duplicate case IDs in %s' % test_file


MUTANT_PARAMS = [pytest.param(*m, id='mutant-%s-%d' % (m[0], n)) for n, m in enumerate(MUTANTS, 1)]


@pytest.mark.parametrize('cid,test_file,mod_file,old,new', MUTANT_PARAMS)
def test_mutant_text_occurs_once(cid, test_file, mod_file, old, new):
    """Makes sure that each mutant text occurs 1 time in the mod file. This test does not use Lua."""
    assert read_source(mod_file).count(old) == 1, 'the mutant text must occur 1 time in %s: %r' % (mod_file, old)


@pytest.mark.parametrize('cid,test_file,mod_file,old,new', MUTANT_PARAMS)
def test_case_kills_mutant(lua51, tmp_path, cid, test_file, mod_file, old, new):
    """Makes sure that the test result on a changed copy of the mod file is a failure."""
    text = read_source(mod_file)
    assert text.count(old) == 1, 'the mutant text must occur 1 time in %s: %r' % (mod_file, old)
    mutant = tmp_path / os.path.basename(mod_file)
    mutant.write_text(text.replace(old, new), encoding='utf-8', newline='')
    proc = run_case(lua51, test_file, cid, str(mutant))
    out = (proc.stdout + proc.stderr).strip()
    assert proc.returncode != 0, 'the case passed on the mutant: ' + out
    assert out.startswith('FAIL ' + cid + ':'), out


def syntax_params():
    """Gives 1 pytest parameter (`LUA-SYN-<n>`) for each `mods/*/src/*.lua` file, in alphabetical sequence."""
    files = sorted(glob.glob(os.path.join(REPO, 'mods', '*', 'src', '*.lua')))
    return [pytest.param(path, id='LUA-SYN-%d:%s' % (n, os.path.relpath(path, REPO).replace(os.sep, '/')))
            for n, path in enumerate(files, 1)]


@pytest.mark.parametrize('path', syntax_params())
def test_lua_syntax(luac51, path):
    """Runs `luac5.1 -p` (syntax check only, no output file) on 1 Lua file of a mod."""
    proc = subprocess.run([luac51, '-p', path], capture_output=True, text=True, timeout=TIMEOUT_S)
    assert proc.returncode == 0, (proc.stdout + proc.stderr).strip()
