#!/usr/bin/env python3
"""0.10.2 contract (user 2026-11-09): stray `p`, ⏳ loading frame, menu links that resolve,
browse/select modes, grouped rows, non-link hover, rounded info box near the buttons.

Run with the TUI venv python so a skip cannot read green:
  ~/.local/share/get-haiggoh/tui-venv/bin/python -m pytest tests/tui/test_tui_0102.py -rs -q
"""
import asyncio
import os
import pty
import select
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import pytest

textual = pytest.importorskip("textual")

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from get_haiggoh_tui import app as app_mod  # noqa: E402
from get_haiggoh_tui import menuspec as ms  # noqa: E402
from test_app_pilot import make_app, make_rows, row  # noqa: E402

MENU = {"argv": ["tool-cli"], "spec_min_version": None, "return_to_min_version": None}


def run(coro):
    return asyncio.run(coro)


def rendered(ol):
    """What Textual actually draws per option (markup applied), by option id."""
    return {o.id: ol._get_visual(o).plain for o in ol.options}


# --- 1. stray `p`: the Apple Terminal driver -----------------------------------------

class DriverTests(unittest.TestCase):
    def test_apple_terminal_gets_safe_driver_and_no_2048_query(self):
        with mock.patch.dict(os.environ, {"TERM_PROGRAM": "Apple_Terminal"}):
            cls = app_mod.get_driver_class()
            with tempfile.TemporaryDirectory() as d:
                inst = make_app(d)
            self.assertIs(inst.driver_class, cls)
            self.assertTrue(issubclass(cls, app_mod.AppleTerminalSafeDriver))
            written = []
            drv = cls.__new__(cls)
            drv.write = written.append
            drv._query_in_band_window_resize()
            self.assertEqual(written, [], "Apple Terminal must not get ?2048$p")

    def test_other_terminals_keep_the_query(self):
        with mock.patch.dict(os.environ, {"TERM_PROGRAM": "iTerm.app"}):
            cls = app_mod.get_driver_class()
            written = []
            drv = cls.__new__(cls)
            drv.write = written.append
            drv._query_in_band_window_resize()
            self.assertEqual(written, ["\x1b[?2048$p"])


# --- 2. ⏳ loading frame from the launcher, before anything else ---------------------

def _fake_venv(d):
    """A venv whose python is a stub, with a matching .req-sha, so the launcher execs it."""
    import hashlib
    venv = Path(d) / "venv"
    (venv / "bin").mkdir(parents=True)
    py = venv / "bin" / "python"
    py.write_text("#!/bin/sh\necho STUB-TUI\n")
    py.chmod(py.stat().st_mode | stat.S_IXUSR)
    sha = hashlib.sha256((ROOT / "tui-requirements.txt").read_bytes()).hexdigest()
    (venv / ".req-sha").write_text(sha + "\n")
    # every real venv has one; the launcher rejects a venv without a Python >= 3.10 in it
    (venv / "pyvenv.cfg").write_text("version_info = 3.13.1\n")
    return venv


def _pty_run(argv, env, timeout=10):
    pid, fd = pty.fork()
    if pid == 0:
        os.execvpe(argv[0], argv, env)
    out, end = b"", time.time() + timeout
    while time.time() < end:
        r, _, _ = select.select([fd], [], [], 0.2)
        if r:
            try:
                chunk = os.read(fd, 4096)
            except OSError:
                break
            if not chunk:
                break
            out += chunk
    os.waitpid(pid, 0)
    return out


class LoadingFrameTests(unittest.TestCase):
    def test_first_bytes_on_a_tty_are_the_loading_frame(self):
        with tempfile.TemporaryDirectory() as d:
            env = dict(os.environ, GET_HAIGGOH_TUI_VENV=str(_fake_venv(d)))
            out = _pty_run([sys.executable, str(ROOT / "bin" / "get-haiggoh-tui.py")], env)
            text = out.decode("utf-8", "replace")
            self.assertTrue(text.startswith("\x1b[?1049h"), repr(text[:40]))
            self.assertIn("⏳ loading ...", text)
            self.assertLess(text.index("⏳ loading ..."), text.index("STUB-TUI"))

    def test_pipe_gets_no_escape_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            env = dict(os.environ, GET_HAIGGOH_TUI_VENV=str(_fake_venv(d)))
            r = subprocess.run([sys.executable, str(ROOT / "bin" / "get-haiggoh-tui.py")],
                               env=env, capture_output=True, text=True, timeout=20)
            self.assertEqual(r.stdout, "STUB-TUI\n")


# --- 3. menu links resolve outside Claude's PATH ------------------------------------

class ResolveTests(unittest.TestCase):
    def _plugin(self, d, rel, executable):
        root = Path(d) / "cache" / "tool" / "1.0"
        p = root / rel
        p.parent.mkdir(parents=True)
        p.write_text("#!/usr/bin/env python3\n")
        if executable:
            p.chmod(p.stat().st_mode | stat.S_IXUSR)
        return root, p

    def test_plugin_bin_script_not_executable_runs_via_python3(self):
        with tempfile.TemporaryDirectory() as d:
            root, p = self._plugin(d, "bin/tool-cli.py", executable=False)
            r = row("tool", "current", menu={**MENU, "argv": ["tool-cli.py", "setup"]})
            kind, payload = ms.menu_for(r, installed={"tool": {"installPath": str(root)}},
                                        which=lambda n: "/usr/bin/python3" if n == "python3" else None)
            self.assertEqual((kind, payload), ("legacy", ["/usr/bin/python3", str(p), "setup"]))

    def test_plugin_root_script_executable_runs_directly(self):
        with tempfile.TemporaryDirectory() as d:
            root, p = self._plugin(d, "tool_menu.py", executable=True)
            r = row("tool", "current", menu={**MENU, "argv": ["tool_menu.py"]})
            kind, payload = ms.menu_for(r, installed={"tool": {"installPath": str(root)}},
                                        which=lambda n: None)
            self.assertEqual((kind, payload), ("legacy", [str(p)]))

    def test_on_path_wins(self):
        r = row("tool", "current", menu=MENU)
        kind, payload = ms.menu_for(r, installed={}, which=lambda n: "/x/bin/" + n)
        self.assertEqual((kind, payload), ("legacy", ["/x/bin/tool-cli"]))

    def test_unresolvable_is_missing_not_a_crash(self):
        r = row("tool", "current", menu=MENU)
        kind, payload = ms.menu_for(r, installed={}, which=lambda n: None)
        self.assertEqual(kind, "missing")
        self.assertIn("tool-cli", payload)

    def test_catalog_has_no_cwd_relative_argv(self):
        import json
        for f in ("plugin-extras.json", "related-tools.json"):
            data = json.loads((ROOT / "catalog" / f).read_text())
            items = data.values() if isinstance(data, dict) else data
            for it in items:
                m = isinstance(it, dict) and it.get("menu")
                if m:
                    if "argv" in m:  # app menus ({"app": ...}) have no argv
                        self.assertFalse(m["argv"][0].startswith("./"), (f, m))
                    else:
                        self.assertIn("app", m, (f, m))

    def test_enter_on_missing_exe_notifies_and_stays_alive(self):
        with tempfile.TemporaryDirectory() as d:
            notes = []
            app = make_app(d, menu_for=lambda r: ("missing", "tool-cli not found")
                           if r.name == "mac-claude-migration" else ("none", None))
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    app.notify = lambda msg, **kw: notes.append(msg)
                    ol = app.screen.query_one("#rows")
                    ol.highlighted = next(i for i, o in enumerate(ol.options)
                                          if o.id == "mac-claude-migration")
                    await pilot.press("enter")
                    await pilot.pause()
                    return type(app.screen).__name__
            self.assertEqual(run(go()), "MainScreen")
            self.assertTrue(any("tool-cli not found" in n for n in notes), notes)

    def test_oserror_from_runner_notifies_not_traceback(self):
        with tempfile.TemporaryDirectory() as d:
            notes = []
            def boom(argv):
                raise FileNotFoundError(2, "No such file or directory", argv[0])
            app = make_app(d, legacy_runner=boom,
                           menu_for=lambda r: ("legacy", ["nope"]) if r.name == "mac-claude-migration" else ("none", None),
                           suspend_fn=lambda: _NullSuspend())
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    app.notify = lambda msg, **kw: notes.append(msg)
                    ol = app.screen.query_one("#rows")
                    ol.highlighted = next(i for i, o in enumerate(ol.options)
                                          if o.id == "mac-claude-migration")
                    await pilot.press("enter")
                    await pilot.pause()
                    ids = [o.id for o in ol.options]
                    ol.highlighted = ids.index("sub:mac-claude-migration:launch")
                    await pilot.press("enter")  # the launch sub-option (2026-11-30)
                    await pilot.pause()
                    return type(app.screen).__name__
            self.assertEqual(run(go()), "MainScreen")
            self.assertTrue(any("nope" in n for n in notes), notes)


class _NullSuspend:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class CatalogMenuTests(unittest.TestCase):
    def _cat(self):
        import json
        extras = json.loads((ROOT / "catalog" / "plugin-extras.json").read_text())
        tools = {t["name"]: t for t in json.loads((ROOT / "catalog" / "related-tools.json").read_text())}
        return extras, tools

    def test_waypoints_opens_the_cli_menu_not_the_library_module(self):
        # waypoints_menu.py has no __main__: running it imports and exits 0 (user 2026-11-09)
        extras, _ = self._cat()
        self.assertEqual(extras["waypoints"]["menu"]["argv"], ["waypoints.py", "menu"])

    def test_human_shell_and_iphone_backup_launch_as_apps(self):
        _, tools = self._cat()
        self.assertEqual(tools["human-shell"]["menu"]["app"], "Human Shell")
        self.assertEqual(tools["mac-iphone-backup-cloudsync"]["menu"]["app"], "iPhone Backup")


class AppMenuTests(unittest.TestCase):
    def test_app_resolves_in_user_applications_first(self):
        with tempfile.TemporaryDirectory() as d:
            for base in ("home/Applications", "sys"):
                (Path(d) / base / "Human Shell.app").mkdir(parents=True)
            r = row("human-shell", "current", section="tool", menu={"app": "Human Shell"})
            kind, payload = ms.menu_for(r, app_dirs=[str(Path(d) / "home/Applications"), str(Path(d) / "sys")])
            self.assertEqual((kind, payload),
                             ("app", ["/usr/bin/open", str(Path(d) / "home/Applications/Human Shell.app")]))

    def test_missing_app_is_a_notice(self):
        with tempfile.TemporaryDirectory() as d:
            r = row("human-shell", "current", section="tool", menu={"app": "Human Shell"})
            kind, payload = ms.menu_for(r, app_dirs=[d])
            self.assertEqual(kind, "missing")
            self.assertIn("Human Shell.app", payload)

    def test_enter_on_app_row_opens_it_without_suspending(self):
        with tempfile.TemporaryDirectory() as d:
            opened, suspended = [], []
            rows = make_rows()
            for r in rows:
                if r.name == "human-shell":
                    r.menu = {"app": "Human Shell"}
            app = make_app(d, rows=rows,
                           menu_for=lambda r: ("app", ["/usr/bin/open", "/x/Human Shell.app"])
                           if r.name == "human-shell" else ("none", None),
                           suspend_fn=lambda: (suspended.append(1), _NullSuspend())[1])
            app.app_opener = lambda argv: opened.append(list(argv))
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    ol.highlighted = next(i for i, o in enumerate(ol.options) if o.id == "human-shell")
                    await pilot.press("enter")
                    await pilot.pause()
                    ids = [o.id for o in ol.options]
                    ol.highlighted = ids.index("sub:human-shell:launch")
                    await pilot.press("enter")  # the launch sub-option (2026-11-30)
                    await pilot.pause()
                    return type(app.screen).__name__
            self.assertEqual(run(go()), "MainScreen")
            self.assertEqual(opened, [["/usr/bin/open", "/x/Human Shell.app"]])
            self.assertEqual(suspended, [], "an app opens in its own window; the TUI stays up")


# --- 4. browse mode / select mode ---------------------------------------------------

def menu_rows():
    rows = make_rows()
    for r in rows:
        if r.name in ("waypoints", "free-agents"):
            r.menu = MENU
    return rows


class ModeTests(unittest.TestCase):
    def _go(self, d, script, rows=None):
        app = make_app(d, rows=rows or menu_rows())
        async def go():
            async with app.run_test() as pilot:
                await pilot.pause()
                return await script(app, pilot)
        return app, run(go())

    def test_browse_mode_has_no_checkboxes(self):
        with tempfile.TemporaryDirectory() as d:
            async def s(app, pilot):
                return rendered(app.screen.query_one("#rows"))
            _app, labels = self._go(d, s)
            for oid, text in labels.items():
                if oid and not oid.startswith(("section:", "gap:")):
                    self.assertFalse(text.startswith("["), (oid, text))

    def test_browse_groups_menu_rows_first_with_a_gap(self):
        with tempfile.TemporaryDirectory() as d:
            async def s(app, pilot):
                return [o.id for o in app.screen.query_one("#rows").options]
            _app, ids = self._go(d, s)
            plugin = ids[ids.index("section:plugin") + 1: ids.index("section:tool") - 2]
            self.assertEqual(plugin[0], "gap:head:plugin", "an empty row after every headline")
            self.assertEqual(plugin[1:3], ["free-agents", "waypoints"])  # LINK_ORDER
            self.assertEqual(plugin[3], "gap:plugin")
            self.assertEqual(set(plugin[4:]), {"get-haiggoh", "cost-tracker"})
            tool_head = ids.index("section:tool")
            self.assertEqual(ids[tool_head + 1], "gap:head:tool")
            # two empty rows set the related tools apart from the plugins (user 2026-11-09)
            self.assertEqual(ids[tool_head - 2: tool_head], ["gap:pre:tool:1", "gap:pre:tool:2"])
            self.assertNotEqual(ids[0], "gap:pre:plugin:1", "no padding above the first headline")

    def test_link_rows_follow_the_pinned_order(self):
        # user 2026-11-09: free-agents, waypoints, cost-tracker, check-code; unnamed menu
        # rows follow in their incoming (marketplace) order
        rows = [row(n, "current", menu=MENU) for n in
                ("check-code", "zeta-plugin", "waypoints", "lasting-plans", "free-agents", "cost-tracker")]
        rows.append(row("no-menu", "current"))
        with tempfile.TemporaryDirectory() as d:
            async def s(app, pilot):
                return [o.id for o in app.screen.query_one("#rows").options]
            _app, ids = self._go(d, s, rows=rows)
            links = ids[ids.index("gap:head:plugin") + 1: ids.index("gap:plugin")]
            self.assertEqual(links, ["free-agents", "waypoints", "cost-tracker", "check-code",
                                     "zeta-plugin", "lasting-plans"])

    def test_space_does_nothing_in_browse_mode(self):
        with tempfile.TemporaryDirectory() as d:
            async def s(app, pilot):
                app.ticks = set()
                ol = app.screen.query_one("#rows")
                ol.highlighted = next(i for i, o in enumerate(ol.options) if o.id == "waypoints")
                await pilot.press("space")
                await pilot.pause()
                return set(app.ticks)
            _app, ticks = self._go(d, s)
            self.assertEqual(ticks, set())

    def test_update_mode_ticks_eligible_and_shows_x(self):
        with tempfile.TemporaryDirectory() as d:
            async def s(app, pilot):
                await pilot.press("u")
                await pilot.pause()
                ol = app.screen.query_one("#rows")
                return app.mode, set(app.ticks), rendered(ol), {o.id: o.disabled for o in ol.options}
            _app, (mode, ticks, labels, disabled) = self._go(d, s)
            self.assertEqual(mode, "update")
            self.assertEqual(ticks, {"waypoints"})
            self.assertTrue(labels["waypoints"].startswith("[x] "), labels["waypoints"])
            self.assertFalse(disabled["waypoints"])
            # ineligible rows stay listed, greyed (disabled), with no box
            self.assertTrue(disabled["free-agents"])
            self.assertFalse(labels["free-agents"].lstrip().startswith("["))

    def test_select_all_puts_x_in_every_eligible_box(self):
        with tempfile.TemporaryDirectory() as d:
            async def s(app, pilot):
                await pilot.press("i")
                await pilot.press("n")
                await pilot.press("a")
                await pilot.pause()
                return set(app.ticks), rendered(app.screen.query_one("#rows"))
            _app, (ticks, labels) = self._go(d, s)
            self.assertEqual(ticks, {"cost-tracker", "human-shell"})
            for name in ticks:
                self.assertTrue(labels[name].startswith("[x] "), labels[name])

    def test_uninstall_mode_starts_unticked(self):
        with tempfile.TemporaryDirectory() as d:
            async def s(app, pilot):
                await pilot.press("x")
                await pilot.pause()
                return app.mode, set(app.ticks), rendered(app.screen.query_one("#rows"))
            _app, (mode, ticks, labels) = self._go(d, s)
            self.assertEqual((mode, ticks), ("uninstall", set()))
            self.assertTrue(labels["waypoints"].startswith("[ ] "))

    def test_escape_and_b_leave_mode(self):
        for key in ("escape", "b"):
            with tempfile.TemporaryDirectory() as d:
                async def s(app, pilot, key=key):
                    await pilot.press("u")
                    await pilot.press(key)
                    await pilot.pause()
                    return app.mode, rendered(app.screen.query_one("#rows"))
                _app, (mode, labels) = self._go(d, s)
                self.assertIsNone(mode, key)
                self.assertFalse(labels["waypoints"].startswith("["), key)

    def test_quit_is_its_own_action_row_after_the_list(self):
        # CSL parity (session_picker.py:1737 renders actions as "  Q) Quit"), user 2026-11-09
        for enter_mode in (False, True):
            with tempfile.TemporaryDirectory() as d:
                async def s(app, pilot, enter_mode=enter_mode):
                    if enter_mode:
                        await pilot.press("u")
                        await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    opts = list(ol.options)
                    last, before = opts[-1], opts[-2]
                    label = ol._get_visual(last).plain
                    ol.highlighted = len(opts) - 1
                    await pilot.press("enter")
                    await pilot.pause()
                    return last.id, last.disabled, before.id, label, app.is_running, app.runner.calls
                _app, (lid, ldis, bid, label, running, calls) = self._go(d, s)
                self.assertEqual(lid, "action:quit", enter_mode)
                self.assertFalse(ldis, enter_mode)
                self.assertEqual(bid, "gap:actions", "a blank row separates it from the repos")
                self.assertEqual(label.strip(), "Q) Quit")
                self.assertFalse(running, f"enter on Quit exits (mode={enter_mode})")
                self.assertEqual(calls, [], "quitting never runs the mode")

    def test_abort_button_leaves_mode_and_only_shows_in_a_mode(self):
        with tempfile.TemporaryDirectory() as d:
            async def s(app, pilot):
                btn = app.screen.query_one("#btn-abort")
                shown_browse = btn.display
                await pilot.press("i")
                await pilot.pause()
                shown_mode = btn.display
                await pilot.click("#btn-abort")
                await pilot.pause()
                return shown_browse, shown_mode, app.mode, set(app.ticks), app.runner.calls
            _app, (browse, mode_shown, mode, ticks, calls) = self._go(d, s)
            self.assertFalse(browse, "no Abort in browse mode")
            self.assertTrue(mode_shown)
            self.assertIsNone(mode)
            self.assertEqual((ticks, calls), (set(), []), "abort runs nothing")

    def test_same_key_again_runs(self):
        with tempfile.TemporaryDirectory() as d:
            async def s(app, pilot):
                await pilot.press("u")
                await pilot.pause()
                assert app.runner.calls == [], "first u only enters the mode"
                await pilot.press("u")
                await pilot.pause()
                return app.runner.calls
            _app, calls = self._go(d, s)
            self.assertEqual(calls, [["waypoints"]])

    def test_enter_ticks_in_mode_and_mode_key_runs(self):
        # user 2026-12-01: enter/click on a row in a mode TICKS it (the old enter ran the
        # mode with whatever was ticked, so clicking a row to tick it started a run);
        # the mode key again or the mode button runs
        with tempfile.TemporaryDirectory() as d:
            async def s(app, pilot):
                await pilot.press("i")
                await pilot.pause()
                ol = app.screen.query_one("#rows")
                ol.highlighted = next(i for i, o in enumerate(ol.options)
                                      if o.id == "cost-tracker")
                await pilot.press("enter")
                await pilot.pause()
                after_enter = (list(app.runner.calls), set(app.ticks))
                await pilot.press("i")  # same key again runs the mode
                await pilot.pause()
                return after_enter, app.runner.calls
            _app, (after_enter, calls) = self._go(d, s)
            self.assertEqual(after_enter[0], [], "enter in a mode must not run")
            self.assertEqual(after_enter[1], {"human-shell"}, "enter unticked cost-tracker")
            self.assertEqual(calls, [["human-shell"]], "the mode key runs what is ticked")

    def test_enter_on_no_menu_row_does_nothing_in_browse(self):
        with tempfile.TemporaryDirectory() as d:
            opened = []
            app = make_app(d, rows=menu_rows(),
                           menu_for=lambda r: (opened.append(r.name), ("none", None))[1])
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    ol.highlighted = next(i for i, o in enumerate(ol.options) if o.id == "cost-tracker")
                    await pilot.press("enter")
                    await pilot.pause()
                    return app.focused.id if app.focused else None
            focused = run(go())
            self.assertEqual(opened, [])
            self.assertEqual(focused, "rows", "a non-link row must not move focus")

    def test_non_link_row_hover_uses_non_link_style(self):
        with tempfile.TemporaryDirectory() as d:
            async def s(app, pilot):
                ol = app.screen.query_one("#rows")
                return ol.nonlink_ids, "option-list--option-nonlink" in type(ol).COMPONENT_CLASSES
            _app, (ids, has_class) = self._go(d, s)
            self.assertTrue(has_class)
            self.assertIn("cost-tracker", ids)
            self.assertNotIn("waypoints", ids)


class KeyboardNavTests(unittest.TestCase):
    def test_arrows_move_through_rows_from_start_and_after_a_button(self):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d, rows=menu_rows())
            async def go():
                async with app.run_test(size=(100, 40)) as pilot:
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    ids = []
                    for _ in range(2):
                        await pilot.press("down")
                        ids.append(ol.options[ol.highlighted].id)
                    await pilot.press("up")
                    ids.append(ol.options[ol.highlighted].id)
                    app.screen.query_one("#btn-update").focus()
                    await pilot.pause()
                    await pilot.press("down")
                    ids.append(ol.options[ol.highlighted].id)
                    return ids
            ids = run(go())
            real = [i for i in ids if not i.startswith(("section:", "gap:"))]
            self.assertEqual(real, ids, "arrows never stop on a header or gap")
            self.assertEqual(ids[0], ids[2])
            self.assertNotEqual(ids[0], ids[1])
            self.assertEqual(ids[3], ids[1], "arrows still drive the list after a button click")


class InfoEmojiTests(unittest.TestCase):
    """The title line carries the brand mark; the about text must not repeat an emoji —
    decided by the text's own leading characters, not by matching the mark, so a
    description that changes its emoji can't bring the duplicate back (user 2026-11-09)."""

    def test_strip_leading_emoji_cluster(self):
        from get_haiggoh_tui.app import strip_leading_emoji as f
        cases = {
            "👨🏻\u200d💻 Manage, install": "Manage, install",   # skin tone + ZWJ
            "👁️ Steers Claude": "Steers Claude",                  # VS16
            "🩻🔬 After each edit": "After each edit",            # two emoji
            "🚀 a different emoji than the mark": "a different emoji than the mark",
            "Two-way syncs": "Two-way syncs",                    # no emoji: untouched
            "“Quoted” start": "“Quoted” start",                  # punctuation is kept
            "🧭": "🧭",                                          # nothing left: keep it
        }
        for given, want in cases.items():
            self.assertEqual(f(given), want, repr(given))

    def test_info_box_shows_the_emoji_once(self):
        with tempfile.TemporaryDirectory() as d:
            rows = make_rows()
            for r in rows:
                if r.name == "waypoints":
                    r.description = "🧭 Surfaces your open items"
            app = make_app(d, rows=rows)
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    app.show_info_for("waypoints")
                    return app.info_text()
            text = run(go())
            self.assertEqual(text.count("🧭"), 1, text)
            self.assertIn("\nSurfaces your open items", text)


# --- 5. info box: CSL's rounded frame, just above the buttons -----------------------

class InfoBoxTests(unittest.TestCase):
    def test_info_box_rounded_and_directly_above_buttons(self):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d)
            async def go():
                async with app.run_test(size=(100, 40)) as pilot:
                    await pilot.pause()
                    app.show_info_for("waypoints")
                    await pilot.pause()
                    info = app.screen.query_one("#info")
                    buttons = app.screen.query_one("#buttons")
                    return (info.styles.border_top[0], info.region.bottom, buttons.region.y)
            edge, info_bottom, buttons_top = run(go())
            self.assertEqual(edge, "round")
            self.assertEqual(info_bottom, buttons_top, "info box must sit right on the buttons")


if __name__ == "__main__":
    unittest.main()
