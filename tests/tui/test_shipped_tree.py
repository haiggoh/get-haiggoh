#!/usr/bin/env python3
"""Shipped-tree smoke test (user 2026-12-01): the TUI must start from exactly what a clone gets.

Tests run in a checkout, which always holds MORE than ships (untracked and ignored files), so a
runtime file that never reached git — a stylesheet, a catalog, the branding marks — reads green
here and crashes every fresh install. This extracts `git archive HEAD` into a temp dir and starts
the app from THERE in a fresh interpreter: the theme, the catalog, the marks and the manifest all
come from the archive. A planted negative (theme.tcss removed) proves the check can fail.

Run with the TUI venv python so a skip cannot read green:
  ~/.local/share/get-haiggoh/tui-venv/bin/python -m pytest tests/tui/test_shipped_tree.py -rfEs -q
"""
import io
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

import pytest

textual = pytest.importorskip("textual")

ROOT = Path(__file__).resolve().parents[2]

SMOKE = r'''
import asyncio, sys, tempfile
from pathlib import Path
tree = Path(sys.argv[1]).resolve()
import get_haiggoh_tui
assert Path(get_haiggoh_tui.__file__).resolve().parents[1] == tree, get_haiggoh_tui.__file__
from get_haiggoh_tui import screens as scr, status
from get_haiggoh_tui.app import GetHaiggohApp
from get_haiggoh_tui.inventory import Row, load_catalog
plugins, tools, _extras = load_catalog(tree)
marks = status._marks()
rows = [Row(name=p["name"], section="plugin", mark=marks.get(p["name"], "-"), description="",
            adds="", installed="1.0", latest="1.0", status="current", diagnostic=None,
            menu=None, tool=None) for p in plugins]
rows += [Row(name=t["name"], section="tool", mark=marks.get(t["name"].lower(), "-"),
             description="", adds="", installed=None, latest=None, status="missing",
             diagnostic=None, menu=None, tool=t) for t in tools]
tmp = tempfile.mkdtemp()
app = GetHaiggohApp(rows_loader=lambda cached: rows, runner=lambda *a, **k: [],
                    state_path=f"{tmp}/state.json", pending_path=f"{tmp}/pending.json",
                    brew_present=True)
async def go():
    async with app.run_test() as pilot:
        await pilot.pause()
        app.push_screen(scr.RunReportScreen("update", []))
        await pilot.pause()
asyncio.run(go())
assert app.version != "?", "manifest .claude-plugin/plugin.json did not ship"
print(f"SMOKE OK {app.version} rows={len(rows)}")
'''


def shipped_tree(dest: Path) -> Path:
    """Extract `git archive HEAD` (what a clone of the committed tree contains) into dest."""
    archive = subprocess.run(["git", "-C", str(ROOT), "archive", "--format=tar", "HEAD"],
                             capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(dest, filter="data")
    return dest


def start_app(tree: Path, home: Path) -> subprocess.CompletedProcess:
    env = {"PATH": os.environ.get("PATH", ""), "HOME": str(home), "PYTHONPATH": str(tree),
           "PYTHONDONTWRITEBYTECODE": "1"}  # no TERM_PROGRAM: terminal-neutral widths
    return subprocess.run([sys.executable, "-c", SMOKE, str(tree)], cwd=tree, env=env,
                          capture_output=True, text=True, timeout=120)


class ShippedTreeTests(unittest.TestCase):
    def test_tui_starts_from_the_committed_tree(self):
        with tempfile.TemporaryDirectory() as d:
            tree = shipped_tree(Path(d) / "tree")
            r = start_app(tree, Path(d))
        self.assertEqual(r.returncode, 0,
                         "the TUI does not start from `git archive HEAD` — a file it needs at "
                         f"runtime is not committed (or is ignored):\n{r.stderr[-3000:]}")
        self.assertIn("SMOKE OK", r.stdout)

    def test_planted_missing_stylesheet_is_caught(self):
        # the negative control: without it a green smoke run proves nothing
        with tempfile.TemporaryDirectory() as d:
            tree = shipped_tree(Path(d) / "tree")
            (tree / "get_haiggoh_tui" / "theme.tcss").unlink()
            r = start_app(tree, Path(d))
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("theme.tcss", r.stderr)


if __name__ == "__main__":
    unittest.main()
