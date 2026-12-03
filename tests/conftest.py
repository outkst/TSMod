"""Pytest setup for all tests: it puts `tools/` on the import path. Thus, the tests can import `saveeditor`."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(REPO, 'tools')
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
