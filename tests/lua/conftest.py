"""Pytest fixtures for the Lua 5.1 tests: they find the Lua interpreter and the Lua compiler.

The lookup uses this sequence:

1. The environment variable TSMOD_LUA51. The value "none" (or "off", or an empty value) turns the Lua tests off.
   A different value is the path of lua5.1. If that file does not exist, each Lua test fails with a clear
   error, because the value is incorrect. The lookup does not use the default paths.
2. tools/lua51/lua5.1.exe in the repository (not in git).
3. lua5.1 on the PATH.

If the lookup finds no interpreter, each Lua test skips with the cause.

The compiler luac5.1 is next to the interpreter, or on the PATH.
"""
import os
import shutil

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_LUA51 = os.path.join(REPO, 'tools', 'lua51', 'lua5.1.exe')
OFF_VALUES = ('', 'none', 'off')


class LuaPathError(Exception):
    """TSMOD_LUA51 names a file that does not exist."""


def find_lua51():
    """Finds the Lua 5.1 interpreter.

    Returns:
        A tuple (path, reason). path is the interpreter, or None. reason tells why path is None.

    Raises:
        LuaPathError: TSMOD_LUA51 names a file that does not exist.
    """
    value = os.environ.get('TSMOD_LUA51')
    if value is not None:
        if value.strip().lower() in OFF_VALUES:
            return None, 'TSMOD_LUA51=%r turns the Lua tests off' % value
        if os.path.isfile(value):
            return value, ''
        raise LuaPathError('TSMOD_LUA51=%r: that file does not exist. Set TSMOD_LUA51 to the path of '
                           'lua5.1, or to "none" to skip the Lua tests.' % value)
    if os.path.isfile(DEFAULT_LUA51):
        return DEFAULT_LUA51, ''
    found = shutil.which('lua5.1')
    if found:
        return found, ''
    return None, ('no Lua 5.1 interpreter: put it in tools/lua51/lua5.1.exe, '
                  'or set TSMOD_LUA51 to its path')


def find_luac51(lua):
    """Finds the Lua 5.1 compiler in the folder of the interpreter, or else on the PATH.

    Args:
        lua: the path of the Lua 5.1 interpreter.

    Returns:
        The path of luac5.1, or None.
    """
    folder = os.path.dirname(lua)
    ext = os.path.splitext(lua)[1]
    path = os.path.join(folder, 'luac5.1' + ext)
    if os.path.isfile(path):
        return path
    return shutil.which('luac5.1')


@pytest.fixture(scope='session')
def lua51():
    """Gives the path of the Lua 5.1 interpreter, or skips the test.

    If TSMOD_LUA51 names a file that does not exist, the test fails (an incorrect value must not hide the tests).
    """
    try:
        path, reason = find_lua51()
    except LuaPathError as e:
        pytest.fail(str(e), pytrace=False)
    if path is None:
        pytest.skip(reason)
    return path


@pytest.fixture(scope='session')
def luac51(lua51):
    """Gives the path of the Lua 5.1 compiler (next to lua5.1, or on the PATH), or skips the test."""
    path = find_luac51(lua51)
    if path is None:
        pytest.skip('no luac5.1 next to %s and no luac5.1 on the PATH' % lua51)
    return path
