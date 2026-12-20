#!/usr/bin/env python3
"""Task 7 contract: Textual app pilot tests. Run with the TUI venv python so a skip
cannot read green:  ~/.local/share/get-haiggoh/tui-venv/bin/python -m pytest tests/tui/test_app_pilot.py -rs -q
(the module importorskips textual; under the venv there must be 0 skipped).

Usage: python3 -m pytest tests/tui/test_app_pilot.py -q
"""
import asyncio
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

import pytest

textual = pytest.importorskip("textual")  # venv run: 0 skipped is the receipt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from get_haiggoh_tui.app import GetHaiggohApp  # noqa: E402
from get_haiggoh_tui.inventory import Row  # noqa: E402
from get_haiggoh_tui.menuspec import BACK_LABEL  # noqa: E402
from get_haiggoh_tui.runner import StepResult  # noqa: E402
from get_haiggoh_tui import screens as scr  # noqa: E402


def row(name, status, section="plugin", installed=None, latest=None, tool=None, menu=None, mark="💸", adds="a", description="d"):
    if installed is None and status != "missing":
        installed = "1.0"
    if latest is None and status in ("current", "unverified"):
        latest = installed or "1.0"
    if status == "outdated" and latest is None:
        latest = "2.0"
    return Row(name=name, section=section, mark=mark, description=description, adds=adds,
               installed=installed, latest=latest, status=status, diagnostic=None,
               menu=menu, tool=tool)


HUMAN_SHELL = {"name": "human-shell", "repo": "haiggoh/human-shell",
               "formula": "haiggoh/tap/human-shell",
               "fallback": {"kind": "release-installer", "asset": "human-shell-installer-v*.zsh"},
               "without_brew_loses": "no Dock icon", "version_cmd": None, "menu": None}

SPEC = json.loads((ROOT / "tests" / "tui" / "fixtures" / "menu-spec-valid.json").read_text())


def _ids(ol):
    return [o.id for o in ol.options]


def _menu_row(name, status="current"):
    return row(name, status, menu={"argv": [name + "-cmd"], "spec_min_version": None,
                                   "return_to_min_version": None})


def make_rows():
    return [
        row("get-haiggoh", "current", installed="0.9.4", latest="0.9.4", mark="👨🏻‍💻", adds="manager"),
        row("waypoints", "outdated", installed="0.14.3", latest="0.15.0", mark="🧭", adds="1 skill · hook"),
        row("cost-tracker", "missing", mark="💸", adds="1 skill · SessionEnd hook"),
        row("free-agents", "unverified", installed="0.55.7", mark="📡🦾"),
        row("human-shell", "missing", section="tool", tool=HUMAN_SHELL, mark="🤝",
            adds="brew formula · Dock launchers", description="visible outcomes"),
        row("mac-claude-migration", "current", section="tool",
            tool={"name": "mac-claude-migration", "repo": "haiggoh/mac-claude-migration",
                  "formula": "haiggoh/tap/mac-claude-migration", "fallback": {"kind": "git"},
                  "without_brew_loses": None, "version_cmd": None,
                  "menu": {"argv": ["./backup.sh"], "spec_min_version": None, "return_to_min_version": None}},
            installed="0.1.5", latest="0.1.5", mark="📦", menu={"argv": ["./backup.sh"], "spec_min_version": None, "return_to_min_version": None}),
    ]


class FakeRunner:
    def __init__(self):
        self.calls = []

    def __call__(self, steps, **kw):
        self.calls.append([s.name for s in steps])
        return [StepResult(s, True, "ok") for s in steps]


def make_app(tmp, rows=None, brew_present=True, menu_for=None, legacy_runner=None,
             installer_runner=None, verify_installed=None, execv=None, runner=None,
             resume=False, suspend_fn=None, rows_loader=None, reread_one=None,
             term_opener=None):
    return GetHaiggohApp(
        rows_loader=rows_loader or (lambda cached: (rows if rows is not None else make_rows())),
        runner=runner or FakeRunner(),
        state_path=Path(tmp) / "state.json",
        pending_path=Path(tmp) / "pending.json",
        brew_present=brew_present,
        resume=resume,
        menu_for=menu_for or (lambda r: ("none", None)),
        legacy_runner=legacy_runner or (lambda argv: None),
        installer_runner=installer_runner or (lambda argv: 0),
        verify_installed=verify_installed or (lambda: True),
        execv=execv,
        suspend_fn=suspend_fn,
        reread_one=reread_one,
        term_opener=term_opener,
    )


def run(coro):
    return asyncio.run(coro)


class PilotTests(unittest.TestCase):
    def test_startup_is_browse_mode_with_no_ticks(self):
        # 0.10.2 (user 2026-11-09): no checkboxes until a mode is entered; ticks are
        # chosen per mode (test_tui_0102.ModeTests), never at startup
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d)
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    return app.mode, set(app.ticks)
            mode, ticks = run(go())
            self.assertIsNone(mode)
            self.assertEqual(ticks, set())
            # first run marked done after first paint
            from get_haiggoh_tui.selection import is_first_run
            self.assertFalse(is_first_run(Path(d) / "state.json"))

    def test_update_mode_ticks_only_outdated(self):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d)
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    await pilot.press("u")
                    await pilot.pause()
                    return set(app.ticks)
            self.assertEqual(run(go()), {"waypoints"})

    def test_row_label_has_mark_name_installed_status(self):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d)
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    idx = next(i for i in range(ol.option_count)
                               if "free-agents" in str(ol.get_option_at_index(i).prompt))
                    label = str(ol.get_option_at_index(idx).prompt)
                    app.show_info_for("free-agents")
                    await pilot.pause()
                    return label, app.info_text()
            label, info = run(go())
            self.assertIn("📡🦾", label)          # brand mark in the row
            self.assertIn("free-agents", label)
            self.assertIn("0.55.7", label)         # installed column
            self.assertIn("? unverified", label)   # status column
            self.assertTrue(info.startswith("📡🦾 free-agents"), info)

    def test_refresh_failure_shows_in_summary_not_crash(self):
        with tempfile.TemporaryDirectory() as d:
            def loader(cached):
                if cached:
                    return make_rows()
                raise RuntimeError("network down")
            app = make_app(d)
            app.rows_loader = loader
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    await pilot.pause()
                    return app.summary
            s = run(go())
            self.assertIn("couldn't check for updates", s)

    def test_summary_counts(self):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d)
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    return app.summary
            s = run(go())
            self.assertIn("1 updates available", s)
            self.assertIn("2 not installed", s)

    def test_unverified_row_shows_question_mark(self):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d)
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    labels = [str(app.screen.query_one("#rows").get_option_at_index(i).prompt)
                              for i in range(app.screen.query_one("#rows").option_count)]
                    return labels
            labels = run(go())
            self.assertTrue(any("? unverified" in lbl for lbl in labels), labels)

    def test_info_box_follows_highlight(self):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d)
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    idx = next(i for i in range(ol.option_count)
                               if "cost-tracker" in str(ol.get_option_at_index(i).prompt))
                    ol.highlighted = idx
                    ol.post_message(textual.widgets.OptionList.OptionHighlighted(
                        ol, ol.get_option_at_index(idx), idx))
                    await pilot.pause()
                    return app.info_text()
            text = run(go())
            self.assertIn("cost-tracker", text)
            self.assertIn("Adds:", text)

    def test_info_box_shows_route_when_missing(self):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d)
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    app.show_info_for("human-shell")
                    await pilot.pause()
                    return app.info_text()
            text = run(go())
            self.assertIn("Installs via", text)
            self.assertIn("brew", text)

    def test_install_button_count_follows_ticks(self):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d)
            async def go():
                async with app.run_test() as pilot:
                    await pilot.press("i")  # enter install mode
                    await pilot.pause()
                    b = app.screen.query_one("#btn-install")
                    first = str(b.label)
                    app.ticks.discard("cost-tracker")
                    app.refresh_buttons()
                    await pilot.pause()
                    return first, str(app.screen.query_one("#btn-install").label)
            first, second = run(go())
            self.assertIn("2", first)   # cost-tracker + human-shell ticked missing
            self.assertIn("1", second)

    def test_brew_notice_shown_only_when_needed(self):
        with tempfile.TemporaryDirectory() as d:
            # brew absent + a ticked brew-needing tool -> notice on install
            app = make_app(d, brew_present=False)
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    await pilot.press("i", "i")  # enter install mode, then run it
                    await pilot.pause()
                    return type(app.screen).__name__
            self.assertEqual(run(go()), "BrewNoticeScreen")
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d, brew_present=True)  # brew present -> no notice
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    await pilot.press("i", "i")  # enter install mode, then run it
                    await pilot.pause()
                    return type(app.screen).__name__
            self.assertNotEqual(run(go()), "BrewNoticeScreen")

    def test_decline_continues_with_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d, brew_present=False)
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    await pilot.press("i", "i")  # enter install mode, then run it
                    await pilot.pause()
                    assert isinstance(app.screen, scr.BrewNoticeScreen)
                    await pilot.press("c")  # Continue without Homebrew
                    await pilot.pause()
                    return app.decline_lines, type(app.screen).__name__
            lines, screen = run(go())
            self.assertTrue(any("human-shell" in ln and "no Dock icon" in ln for ln in lines), lines)
            self.assertNotEqual(screen, "BrewNoticeScreen")

    def test_brew_install_runs_suspended_then_verifies(self):
        with tempfile.TemporaryDirectory() as d:
            suspended = []
            app = make_app(d, brew_present=False, verify_installed=lambda: False,
                           suspend_fn=lambda: _Suspend(suspended))  # installer "fails"
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    await pilot.press("i", "i")  # enter install mode, then run it
                    await pilot.pause()
                    await pilot.press("enter")  # Install Homebrew
                    await pilot.pause()
                    return suspended, app.decline_lines, app.brew_present
            sus, lines, present = run(go())
            self.assertTrue(sus, "installer must run under App.suspend()")
            self.assertFalse(present, "verify_installed() False must NOT count as success")
            self.assertTrue(lines, "decline path after failed verify")

    def test_uninstall_confirm_lists_adds(self):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d)
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    await pilot.press("x")  # uninstall mode starts unticked
                    app.ticks = {"waypoints"}
                    await pilot.press("x")  # run it -> confirm
                    await pilot.pause()
                    return type(app.screen).__name__, app.screen.confirm_text
            name, text = run(go())
            self.assertEqual(name, "ConfirmScreen")
            self.assertIn("waypoints", text)
            self.assertIn("1 skill · hook", text)  # its adds

    def test_self_single_uninstall_extra_warning(self):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d)
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    await pilot.press("x")
                    app.ticks = {"get-haiggoh"}
                    await pilot.press("x")
                    await pilot.pause()
                    return type(app.screen).__name__, getattr(app.screen, "warning_text", "")
            name, text = run(go())
            self.assertIn("removes this manager", text)

    def test_leftover_pending_shows_resume_screen(self):
        with tempfile.TemporaryDirectory() as d:
            from get_haiggoh_tui.runner import write_pending
            write_pending(Path(d) / "pending.json", "update", ["waypoints"])
            app = make_app(d)
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    return type(app.screen).__name__
            self.assertEqual(run(go()), "ResumeScreen")

    def test_enter_legacy_suspends_and_returns_to_row(self):
        with tempfile.TemporaryDirectory() as d:
            ran = []
            suspended = []
            app = make_app(d, brew_present=True,
                           menu_for=lambda r: ("legacy", ["./backup.sh"]) if r.name == "mac-claude-migration" else ("none", None),
                           legacy_runner=lambda argv: ran.append(list(argv)),
                           suspend_fn=lambda: _Suspend(suspended))
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    idx = next(i for i in range(ol.option_count)
                               if "mac-claude-migration" in str(ol.get_option_at_index(i).prompt))
                    ol.highlighted = idx
                    await pilot.press("enter")
                    await pilot.pause()
                    ids = [o.id for o in ol.options]
                    expanded = "sub:mac-claude-migration:launch" in ids
                    ol.highlighted = ids.index("sub:mac-claude-migration:launch")
                    await pilot.press("enter")  # the launch sub-option
                    await pilot.pause()
                    return ran, ol.highlighted, idx, expanded
            ran, hl, idx, expanded = run(go())
            self.assertTrue(expanded, "2026-11-30: enter expands instead of opening directly")
            self.assertEqual(ran, [["./backup.sh"]])
            self.assertTrue(suspended, "legacy hand-off must run under App.suspend()")
            self.assertEqual(hl, idx, "return to the same highlighted row")

    def test_enter_spec_menu_back_is_last(self):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d, brew_present=True,
                           menu_for=lambda r: ("spec", SPEC) if r.name == "mac-claude-migration" else ("none", None))
            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    idx = next(i for i in range(ol.option_count)
                               if "mac-claude-migration" in str(ol.get_option_at_index(i).prompt))
                    ol.highlighted = idx
                    await pilot.press("enter")
                    await pilot.pause()
                    ids = [o.id for o in ol.options]
                    expanded = "sub:mac-claude-migration:launch" in ids
                    ol.highlighted = ids.index("sub:mac-claude-migration:launch")
                    await pilot.press("enter")  # the launch sub-option
                    await pilot.pause()
                    return app.screen, expanded
            screen, expanded = run(go())
            self.assertTrue(expanded, "2026-11-30: enter expands instead of opening directly")
            self.assertIsInstance(screen, scr.ItemMenuScreen)
            self.assertEqual(screen.actions[-1]["label"], BACK_LABEL)


    def test_enter_expands_conditional_accordion(self):
        # user 2026-11-30: enter expands a harmonica submenu instead of opening directly;
        # the options follow the row's state
        with tempfile.TemporaryDirectory() as d:
            rows = [_menu_row("sup", "outdated"), _menu_row("ctl", "missing"),
                    row("appy", "current", menu={"app": "SomeApp"}),
                    _menu_row("ghost")]  # current + dead command -> no submenu
            kinds = {"sup": ("legacy", ["sup-cmd"]),
                     "ctl": ("missing", "ctl-cmd not found"),
                     "appy": ("app", ["/usr/bin/open", "/Applications/SomeApp.app"]),
                     "ghost": ("missing", "ghost-cmd not found")}
            app = make_app(d, rows=rows,
                           menu_for=lambda r: kinds.get(r.name, ("none", None)))

            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    out = {}
                    for name in ("sup", "ctl", "appy", "ghost"):
                        ol.highlighted = _ids(ol).index(name)
                        await pilot.press("enter")
                        await pilot.pause()
                        out[name] = [i for i in _ids(ol) if i and i.startswith("sub:")]
                    return out
            subs = run(go())
            self.assertEqual(subs["sup"], ["sub:sup:update", "sub:sup:launch", "sub:sup:newterm"])
            self.assertEqual(subs["ctl"], ["sub:ctl:install"])
            self.assertEqual(subs["appy"], ["sub:appy:launch", "sub:appy:newterm"])
            self.assertEqual(subs["ghost"], [],
                             "dead row: no submenu AND the previous accordion collapsed")

    def test_enter_toggles_and_second_row_collapses_first(self):
        with tempfile.TemporaryDirectory() as d:
            rows = [_menu_row("sup"), _menu_row("way2")]
            app = make_app(d, rows=rows,
                           menu_for=lambda r: ("legacy", [r.name + "-cmd"]) if r.menu else ("none", None))

            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    ol.highlighted = _ids(ol).index("sup")
                    await pilot.press("enter")
                    await pilot.pause()
                    first = [i for i in _ids(ol) if i and i.startswith("sub:")]
                    ol.highlighted = _ids(ol).index("way2")
                    await pilot.press("enter")
                    await pilot.pause()
                    second = [i for i in _ids(ol) if i and i.startswith("sub:")]
                    await pilot.press("enter")  # toggle way2 off again
                    await pilot.pause()
                    third = [i for i in _ids(ol) if i and i.startswith("sub:")]
                    return first, second, third
            first, second, third = run(go())
            self.assertEqual(first, ["sub:sup:launch", "sub:sup:newterm"])  # current status
            self.assertEqual(second, ["sub:way2:launch", "sub:way2:newterm"])
            self.assertEqual(third, [], "enter on the expanded row collapses it")

    def test_esc_collapses_and_mode_clears_expansion(self):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d, rows=[_menu_row("sup")],
                           menu_for=lambda r: ("legacy", ["sup-cmd"]) if r.name == "sup" else ("none", None))

            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    ol.highlighted = _ids(ol).index("sup")
                    await pilot.press("enter")
                    await pilot.pause()
                    assert any(i and i.startswith("sub:") for i in _ids(ol))
                    await pilot.press("escape")
                    await pilot.pause()
                    after_esc = [i for i in _ids(ol) if i and i.startswith("sub:")]
                    await pilot.press("enter")
                    await pilot.pause()  # expand again
                    await pilot.press("u")  # enter update mode
                    await pilot.pause()
                    after_mode = [i for i in _ids(ol) if i and i.startswith("sub:")]
                    return after_esc, after_mode
            after_esc, after_mode = run(go())
            self.assertEqual(after_esc, [], "escape collapses the submenu in browse mode")
            self.assertEqual(after_mode, [], "entering a mode clears the expansion")

    def test_sub_install_runs_that_row(self):
        with tempfile.TemporaryDirectory() as d:
            runner = FakeRunner()
            app = make_app(d, rows=[_menu_row("ctl", "missing")], runner=runner,
                           menu_for=lambda r: ("missing", "ctl-cmd not found"))

            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    ol.highlighted = _ids(ol).index("ctl")
                    await pilot.press("enter")
                    await pilot.pause()
                    ol.highlighted = _ids(ol).index("sub:ctl:install")
                    await pilot.press("enter")
                    t0 = time.monotonic()
                    while app.run_active and time.monotonic() - t0 < 5:
                        await asyncio.sleep(0.02)
                    await pilot.pause()
                    return runner.calls
            self.assertEqual(run(go()), [["ctl"]], "install sub-option runs exactly that row")

    def test_sub_launch_spec_pushes_item_menu(self):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d, rows=[_menu_row("sup")],
                           menu_for=lambda r: ("spec", SPEC) if r.name == "sup" else ("none", None))

            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    ol.highlighted = _ids(ol).index("sup")
                    await pilot.press("enter")
                    await pilot.pause()
                    ol.highlighted = _ids(ol).index("sub:sup:launch")
                    await pilot.press("enter")
                    await pilot.pause()
                    return app.screen
            self.assertIsInstance(run(go()), scr.ItemMenuScreen)

    def test_sub_launch_app_opens_app(self):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d, rows=[row("appy", "current", menu={"app": "SomeApp"})],
                           menu_for=lambda r: ("app", ["/usr/bin/open", "/Applications/SomeApp.app"]))
            opened = []
            app.app_opener = lambda argv: opened.append(list(argv))

            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    ol.highlighted = _ids(ol).index("appy")
                    await pilot.press("enter")
                    await pilot.pause()
                    ol.highlighted = _ids(ol).index("sub:appy:launch")
                    await pilot.press("enter")
                    await pilot.pause()
                    return opened
            self.assertEqual(run(go()), [["/usr/bin/open", "/Applications/SomeApp.app"]])

    def test_sub_newterm_calls_term_opener(self):
        with tempfile.TemporaryDirectory() as d:
            r = row("sup", "current",
                    menu={"argv": ["echo", "hi there"], "spec_min_version": None,
                          "return_to_min_version": None})
            opened = []
            app = make_app(d, rows=[r], menu_for=lambda r: ("legacy", ["sup-cmd"]),
                           term_opener=lambda argv: opened.append(list(argv)))

            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    ol.highlighted = _ids(ol).index("sup")
                    await pilot.press("enter")
                    await pilot.pause()
                    ol.highlighted = _ids(ol).index("sub:sup:newterm")
                    await pilot.press("enter")
                    await pilot.pause()
                    return opened, type(app.screen).__name__
            opened, screen_name = run(go())
            self.assertEqual(len(opened), 1)
            self.assertTrue(opened[0][0].endswith("echo"), opened)
            self.assertEqual(opened[0][1:], ["hi there"])
            self.assertEqual(screen_name, "MainScreen", "stays in the TUI after launching")

    def test_new_terminal_argv_goes_through_spawn_kit(self):
        # K9: the new-terminal opener runs the vendored kit — surface auto, cwd realpath'd by it
        from get_haiggoh_tui.app import new_terminal_argv
        argv = new_terminal_argv(["echo", "a b'c"])
        self.assertTrue(argv[0].endswith(os.path.join("lib", "spawn", "spawn.sh")), argv)
        self.assertEqual(argv[1:4], ["open", "--surface", "auto"])
        self.assertIn("--cwd", argv)
        self.assertIn("--title", argv)
        self.assertEqual(argv[argv.index("--") + 1:], ["echo", "a b'c"])

    def test_new_terminal_seam_runs_the_real_kit_into_the_sink(self):
        # the spawn seam (rule test-the-spawn-seam): run the kit with the argv this module
        # builds — never a retyped copy; all drivers stubbed so a real open fails the test
        import subprocess
        from get_haiggoh_tui.app import new_terminal_argv
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        sink, drivers, dlog = tmp / "sink.jsonl", tmp / "drivers", tmp / "driver-calls.log"
        drivers.mkdir()
        # no hc stub: since spawn kit 1.19.0 an answering hc means "open a Herdr tab"; this case is
        # "Herdr not installed" (PATH is /usr/bin:/bin and HOME is tmp, so no real hc is reachable)
        for name in ("osascript", "open"):
            p = drivers / name
            p.write_text(f'#!/bin/sh\necho "{name} $*" >> "{dlog}"\nexit 0\n')
            p.chmod(0o755)
        (drivers / "launchctl").write_text("#!/bin/sh\necho Aqua\n")
        (drivers / "launchctl").chmod(0o755)
        env = {"PATH": f"{drivers}:/usr/bin:/bin", "HOME": str(tmp),
               "CLAUDE_CONFIG_DIR": str(tmp), "SPAWN_SINK": str(sink), "SPAWN_NOTIFY": "0"}
        argv = new_terminal_argv(["echo", "hi there"])
        r = subprocess.run(argv, capture_output=True, text=True, env=env,
                           stdin=subprocess.DEVNULL, timeout=90)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("SPAWNED terminal sink", r.stdout)
        recs = [json.loads(line) for line in sink.read_text().splitlines()]
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["surface"], "terminal")
        self.assertEqual(recs[0]["argv"][-2:], ["echo", "hi there"])
        self.assertEqual(recs[0]["cwd"], str(Path.cwd().resolve()))
        self.assertFalse(dlog.exists(), "a real driver was called: " +
                         (dlog.read_text() if dlog.exists() else ""))

    def test_default_term_opener_scrubs_session_identity(self):
        # the kit child must not inherit a Claude session's identity (cold-start env leak)
        from get_haiggoh_core import SESSION_IDENTITY_VARS
        from get_haiggoh_tui import app as app_mod
        seen = {}

        class R:
            returncode = 0

        def fake_run(argv, **kw):
            seen["argv"], seen["env"] = list(argv), kw.get("env")
            return R()

        real_run = app_mod.subprocess.run
        planted = {k: "planted" for k in SESSION_IDENTITY_VARS}
        old = {k: os.environ.get(k) for k in planted}
        os.environ.update(planted)
        app_mod.subprocess.run = fake_run
        try:
            app_mod.run_in_new_terminal(["echo", "hi"])
        finally:
            app_mod.subprocess.run = real_run
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        self.assertEqual(seen["argv"][1:4], ["open", "--surface", "auto"])
        self.assertIsNotNone(seen["env"], "the opener must pass a scrubbed env explicitly")
        leaked = set(SESSION_IDENTITY_VARS) & set(seen["env"])
        self.assertEqual(leaked, set(), f"session identity leaked to the spawn kit: {leaked}")
        self.assertIn("HOME", seen["env"])

    def test_no_sub_options_during_run(self):
        # expand first, then start the run FROM the accordion's update option: while the
        # run is live the list must show no sub-options (B5)
        from tests.tui.live_rig import GatedRunner
        with tempfile.TemporaryDirectory() as d:
            runner = GatedRunner()
            app = make_app(d, rows=[_menu_row("sup", "outdated")], runner=runner,
                           menu_for=lambda r: ("legacy", ["sup-cmd"]))

            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    ol.highlighted = _ids(ol).index("sup")
                    await pilot.press("enter")
                    await pilot.pause()
                    assert "sub:sup:update" in _ids(ol), "accordion expanded before the run"
                    ol.highlighted = _ids(ol).index("sub:sup:update")
                    await pilot.press("enter")  # starts the update run
                    t0 = time.monotonic()
                    while not runner.started.is_set() and time.monotonic() - t0 < 5:
                        await asyncio.sleep(0.02)
                    await pilot.pause()
                    subs = [i for i in _ids(ol) if i and i.startswith("sub:")]
                    runner.release.set()
                    return subs
            self.assertEqual(run(go()), [], "no accordion while a run is live (B5)")

    def test_sub_id_parses_colon_in_row_name(self):
        with tempfile.TemporaryDirectory() as d:
            ran = []
            app = make_app(d, rows=[_menu_row("we:ird")],
                           menu_for=lambda r: ("legacy", ["weird-cmd"]) if r.name == "we:ird" else ("none", None),
                           legacy_runner=lambda argv: ran.append(list(argv)),
                           suspend_fn=lambda: _Suspend([]))

            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    ol.highlighted = _ids(ol).index("we:ird")
                    await pilot.press("enter")
                    await pilot.pause()
                    ids = _ids(ol)
                    launch = next(i for i in ids if i and i.startswith("sub:we:ird:"))
                    ol.highlighted = ids.index(launch)
                    await pilot.press("enter")
                    await pilot.pause()
                    return ran
            self.assertEqual(run(go()), [["weird-cmd"]])

    def test_newterm_failure_notifies_not_silent(self):
        # a failing osascript must surface as a notice, never a silently missing Terminal
        import subprocess as sp
        with tempfile.TemporaryDirectory() as d:
            notes = []
            r = row("sup", "current",
                    menu={"argv": ["echo", "x"], "spec_min_version": None,
                          "return_to_min_version": None})

            def boom(argv):
                raise sp.CalledProcessError(1, argv)
            app = make_app(d, rows=[r], menu_for=lambda r: ("legacy", ["sup-cmd"]),
                           term_opener=boom)

            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    app.notify = lambda msg, **kw: notes.append(str(msg))
                    ol = app.screen.query_one("#rows")
                    ol.highlighted = _ids(ol).index("sup")
                    await pilot.press("enter")
                    await pilot.pause()
                    ol.highlighted = _ids(ol).index("sub:sup:newterm")
                    await pilot.press("enter")
                    await pilot.pause()
                    return type(app.screen).__name__
            self.assertEqual(run(go()), "MainScreen")
            self.assertTrue(any("spawn kit exited 1" in n for n in notes), notes)

    def test_space_ticks_a_row_in_uninstall_mode(self):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d)  # waypoints is outdated -> eligible for uninstall

            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    await pilot.press("x")  # uninstall mode
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    ol.highlighted = _ids(ol).index("waypoints")
                    await pilot.press("space")
                    await pilot.pause()
                    ticked = "waypoints" in app.ticks
                    await pilot.press("space")
                    await pilot.pause()
                    return ticked, "waypoints" not in app.ticks
            ticked, unticked = run(go())
            self.assertTrue(ticked, "space must tick the highlighted row in uninstall mode")
            self.assertTrue(unticked, "space again must untick")

    def test_space_ticks_even_when_a_button_has_focus(self):
        # the arrows are priority bindings for exactly this reason; space must be too,
        # or a clicked button swallows the tick key (user report 2026-12-01)
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d)

            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    await pilot.press("x")
                    await pilot.pause()
                    app.screen.query_one("#btn-abort").focus()
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    ol.highlighted = _ids(ol).index("waypoints")
                    await pilot.press("space")
                    await pilot.pause()
                    return "waypoints" in app.ticks
            self.assertTrue(run(go()), "space must tick even when a button has focus")

    def test_app_row_offers_new_terminal(self):
        # user report 2026-12-01: human-shell / iphone-cloudsync (app rows) must also get
        # "start in a new terminal" — it runs `open -a <App>` inside the new Terminal window
        with tempfile.TemporaryDirectory() as d:
            opened = []
            app = make_app(d, rows=[row("human-shell", "current", section="tool",
                                       menu={"app": "Human Shell"})],
                           menu_for=lambda r: ("app", ["/usr/bin/open", "/Applications/Human Shell.app"]),
                           term_opener=lambda argv: opened.append(list(argv)))

            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    ol.highlighted = _ids(ol).index("human-shell")
                    await pilot.press("enter")
                    await pilot.pause()
                    ids = _ids(ol)
                    if "sub:human-shell:newterm" in ids:
                        ol.highlighted = ids.index("sub:human-shell:newterm")
                        await pilot.press("enter")
                        await pilot.pause()
                    return ids, opened
            ids, opened = run(go())
            self.assertIn("sub:human-shell:newterm", ids)
            self.assertEqual(opened, [["/usr/bin/open", "-a", "Human Shell"]])

    def test_version_column_aligned_for_long_names(self):
        # user report 2026-12-01: names longer than the hardcoded 26-wide column shift the
        # version/status columns — the width must come from the longest row name
        with tempfile.TemporaryDirectory() as d:
            rows = [row("waypoints", "outdated", installed="0.14.3", latest="0.15.0"),
                    row("claude-code-transcript-distiller", "current",
                        installed="0.9.1", latest="0.9.1")]
            app = make_app(d, rows=rows)

            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    return {o.id: str(o.prompt) for o in ol.options
                            if o.id in ("waypoints", "claude-code-transcript-distiller")}
            labs = run(go())
            self.assertEqual(labs["waypoints"].index("0.14.3"),
                             labs["claude-code-transcript-distiller"].index("0.9.1"),
                             f"version column misaligned: {labs}")

    def test_hint_mentions_menu(self):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d)

            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    return str(app.screen.query_one("#hint").renderable)
            self.assertIn("enter menu", run(go()))


class DesignTests(unittest.TestCase):
    def test_theme_matches_csl_current_design(self):
        # user 2026-11-09: no grey PAINTED box (0.10.1); 0.10.2: CSL's rounded tooltip frame
        import re
        css = (ROOT / "get_haiggoh_tui" / "theme.tcss").read_text(encoding="utf-8")
        m = re.search(r"#info\s*\{([^}]*)\}", css)
        self.assertIsNotNone(m, "#info rule must exist")
        self.assertIn("border: round ansi_bright_black", m.group(1), "CSL's rounded frame")
        self.assertNotIn("background", m.group(1), "never a painted box")
        self.assertNotIn("ansi_bright_black", m.group(1).split("color")[-1] if "color" in m.group(1) else m.group(1))
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d)
            self.assertEqual(app.theme, "textual-ansi")
            self.assertTrue(app.ansi_color)


class _Suspend:
    def __init__(self, log):
        self.log = log

    def __enter__(self):
        self.log.append("suspend")
        return self

    def __exit__(self, *a):
        return False


if __name__ == "__main__":
    unittest.main()
