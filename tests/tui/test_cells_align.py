#!/usr/bin/env python3
"""0.13.2 contract (user 2026-12-01): columns line up in CELLS, in Textual's layout AND in
Apple Terminal, whose cursor advances differ from Rich's for VS16 and ZWJ emoji; marks are
centred in their column; the longest name keeps a gap before the version; the screen behind
a popup is dimmed hard (grey + faint).

Run with the TUI venv python so a skip cannot read green:
  ~/.local/share/get-haiggoh/tui-venv/bin/python -m pytest tests/tui/test_cells_align.py -rfEs -q
"""
import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

import pytest

textual = pytest.importorskip("textual")

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from rich.cells import cell_len  # noqa: E402

from get_haiggoh_tui import app as app_mod  # noqa: E402
from get_haiggoh_tui import cells  # noqa: E402
from get_haiggoh_tui import screens as scr  # noqa: E402
from test_app_pilot import make_app, row  # noqa: E402

APPLE = {"TERM_PROGRAM": "Apple_Terminal"}
LONG = "claude-code-transcript-distiller"


def mixed_rows():
    """Every mark shape the catalog has: plain, pair, VS16 on a narrow base, ZWJ + tone."""
    return [row("get-haiggoh", "current", installed="0.13.1", latest="0.13.1", mark="👨🏻‍💻"),
            row("cost-tracker", "missing", mark="💸"),
            row("free-agents", "unverified", installed="0.67.9", mark="📡🦾"),
            row("measure-twice", "outdated", installed="0.3.1", latest="0.4.0", mark="⚖️"),
            row(LONG, "current", installed="0.9.3", latest="0.9.3", mark="⚗️"),
            row("clickable-links", "current", installed="0.1.3", latest="0.1.3", mark="🖱️")]


def labels(env):
    with mock.patch.dict(os.environ, env):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d, rows=mixed_rows())

            async def go():
                async with app.run_test(size=(110, 40)) as pilot:
                    await pilot.pause()
                    ol = app.screen.query_one("#rows")
                    return {o.id: ol._get_visual(o).plain for o in ol.options
                            if o.id in {r.name for r in mixed_rows()}}
            return asyncio.run(go())


def column(line, needle, advance):
    """Cell column where `needle` starts, measured by `advance` (Rich or Apple Terminal)."""
    return advance(line[:line.index(needle)])


def at(line):
    """Apple Terminal's advance for what the driver actually sends."""
    return cells.at_advance(cells.to_apple_terminal(line))


class MeasuredAppleTerminalTests(unittest.TestCase):
    def test_at_advance_matches_terminal_measurements(self):
        # measured 2026-12-01 in Terminal.app (CPR ESC[6n after each glyph, TERM_PROGRAM=
        # Apple_Terminal): the emulator must reproduce every one of them
        measured = {"🧭": 2, "📡🦾": 4, "✍️": 1, "⚖️": 1, "👁️": 1, "⚡️": 2, "👨🏻‍💻": 7,
                    "⚗️": 1, "🖇️": 1, "🖱️": 1, "⬆️": 1, "📥": 2, "🗑️": 1, "✓": 1, "—": 1,
                    "│": 1, "👨": 2, "🏻": 2, "‍": 1, "👨🏻": 4, "👨💻": 4, "🧑‍💻": 5}
        self.assertEqual({g: cells.at_advance(g) for g in measured}, measured)

    def test_driver_gives_vs16_on_narrow_base_its_second_cell(self):
        self.assertEqual(cells.to_apple_terminal("⚖️ x"), "⚖️  x")
        self.assertEqual(cells.to_apple_terminal("⬆️ Update"), "⬆️  Update")
        self.assertEqual(cells.to_apple_terminal("⚡️ x"), "⚡️ x")      # wide base: agrees already
        self.assertEqual(cells.to_apple_terminal("1️⃣"), "1️⃣")            # keycap stays one cluster
        self.assertEqual(cells.to_apple_terminal("a" + cells.PAD * 3 + "b"), "ab")

    def test_fit_reserves_zwj_cells_only_on_apple_terminal(self):
        with mock.patch.dict(os.environ, APPLE):
            self.assertEqual(cell_len(cells.fit("👨🏻‍💻")), 7)
            self.assertEqual(cells.fit("💸 ⚖️"), "💸 ⚖️")
        with mock.patch.dict(os.environ, {"TERM_PROGRAM": "ghostty"}):
            self.assertEqual(cells.fit("👨🏻‍💻"), "👨🏻‍💻")

    def test_driver_write_translates_only_on_apple_terminal(self):
        sent = []
        with mock.patch.object(app_mod.LinuxDriver, "write", lambda self, data: sent.append(data)):
            drv = app_mod.AppleTerminalSafeDriver.__new__(app_mod.AppleTerminalSafeDriver)
            with mock.patch.dict(os.environ, APPLE):
                drv.write("⚖️ a" + cells.PAD)
            with mock.patch.dict(os.environ, {"TERM_PROGRAM": "iTerm.app"}):
                drv.write("⚖️ a")
        self.assertEqual(sent, ["⚖️  a", "⚖️ a"])


class ColumnTests(unittest.TestCase):
    def _assert_aligned(self, labs, advance):
        name_cols = {n: column(t, n, advance) for n, t in labs.items()}
        self.assertEqual(len(set(name_cols.values())), 1, f"names misaligned: {name_cols}")
        ver = {"get-haiggoh": "0.13.1", "cost-tracker": "—", "free-agents": "0.67.9",
               "measure-twice": "0.3.1", LONG: "0.9.3", "clickable-links": "0.1.3"}
        ver_cols = {n: advance(t[:t.index(" " + ver[n], t.index(n) + len(n)) + 1])
                    for n, t in labs.items()}
        self.assertEqual(len(set(ver_cols.values())), 1, f"versions misaligned: {ver_cols}")
        # the status column (✓ / latest / not installed) starts 2 cells after the version field
        st = {"get-haiggoh": "✓", "cost-tracker": "not installed", "free-agents": "? unverified",
              "measure-twice": "0.4.0", LONG: "✓", "clickable-links": "✓"}
        st_cols = {n: advance(t[:t.rindex(st[n])]) for n, t in labs.items()}
        self.assertEqual(len(set(st_cols.values())), 1, f"status misaligned: {st_cols}")

    def test_columns_align_in_rich_cells(self):
        self._assert_aligned(labels({"TERM_PROGRAM": "ghostty"}), cell_len)

    def test_columns_align_in_apple_terminal_cells(self):
        self._assert_aligned(labels(APPLE), at)

    def test_marks_are_centred_apple_terminal_slot_11(self):
        # user 2026-12-01: centred, every picture INCLUDING get-haiggoh's — Apple Terminal paints
        # the 7-cell ZWJ run's picture in its first 2 cells, so the slot is 11, odd cell right
        labs = labels(APPLE)
        lead = {n: len(t) - len(t.lstrip(" ")) for n, t in labs.items()}
        self.assertEqual(lead["get-haiggoh"], 4, labs["get-haiggoh"])
        self.assertEqual(lead["cost-tracker"], 4, labs["cost-tracker"])
        self.assertEqual(lead["measure-twice"], 4, labs["measure-twice"])
        self.assertEqual(lead["free-agents"], 3, labs["free-agents"])
        self.assertEqual(column(labs["cost-tracker"], "cost-tracker", at), 12)

    def test_marks_are_centred_elsewhere_slot_4(self):
        labs = labels({"TERM_PROGRAM": "ghostty"})
        lead = {n: len(t) - len(t.lstrip(" ")) for n, t in labs.items()}
        self.assertEqual(lead["cost-tracker"], 1)
        self.assertEqual(lead["get-haiggoh"], 1)
        self.assertEqual(lead["free-agents"], 0)
        self.assertEqual(column(labs["cost-tracker"], "cost-tracker", cell_len), 5)

    def test_longest_name_keeps_a_gap_before_the_version(self):
        # user 2026-12-01: the transcript distiller sat 1 space from its version
        t = labels({"TERM_PROGRAM": "ghostty"})[LONG]
        after = t[t.index(LONG) + len(LONG):]
        self.assertTrue(after.startswith("   0.9.3"), repr(after))


class ScreenLineTests(unittest.TestCase):
    """Every composited screen line must advance Apple Terminal exactly as far as Textual laid
    it out — else the rest of that line shifts, popup borders composited onto it included."""

    def _lines(self, with_report):
        with mock.patch.dict(os.environ, APPLE):
            with tempfile.TemporaryDirectory() as d:
                app = make_app(d, rows=mixed_rows())

                async def go():
                    async with app.run_test(size=(100, 34)) as pilot:
                        await pilot.pause()
                        app.show_info_for("get-haiggoh")
                        await pilot.pause()
                        if with_report:
                            res = [NS(ok=True, outcome="ok", output="", step=NS(name="waypoints", route="brew")),
                                   NS(ok=False, outcome="failed", output="boom\n",
                                      step=NS(name="cost-tracker", route="plugin"))]
                            app.push_screen(scr.RunReportScreen("update", res))
                            await pilot.pause()
                            await pilot.pause()
                        return [s.text for s in app.screen._compositor.render_strips()]
                return asyncio.run(go())

    def _assert_agree(self, lines):
        bad = {i: (cell_len(t), at(t), t) for i, t in enumerate(lines) if at(t) != cell_len(t)}
        self.assertEqual(bad, {}, "lines Apple Terminal draws wider/narrower than the layout")

    def test_main_screen_lines_agree(self):
        lines = self._lines(with_report=False)
        self.assertTrue(any("👨🏻‍💻 Get Haiggoh" in cells.to_apple_terminal(t) for t in lines),
                        "the title SENT to the terminal must keep its mark")
        self._assert_agree(lines)

    def test_report_popup_lines_agree(self):
        lines = self._lines(with_report=True)
        self.assertTrue(any("Update report" in t for t in lines))
        self._assert_agree(lines)


class HeadlineAndReportPlacementTests(unittest.TestCase):
    """user 2026-12-01: the headline's 👨🏻‍💻 sits in the rows' mark column, and the report popup
    opens over the rows (top of the list), not centred below them."""

    def _screen(self, env, mode_key=None, report=False):
        with mock.patch.dict(os.environ, env):
            with tempfile.TemporaryDirectory() as d:
                app = make_app(d, rows=mixed_rows())

                async def go():
                    async with app.run_test(size=(110, 40)) as pilot:
                        await pilot.pause()
                        main = app.screen
                        if mode_key:
                            await pilot.press(mode_key)
                            await pilot.pause()
                        if report:
                            app.push_screen(scr.RunReportScreen("update", []))
                            await pilot.pause()
                            await pilot.pause()
                            return (app.screen.query_one("#report-box").region.y,
                                    main.query_one("#rows").region.y)
                        return [s.text for s in app.screen._compositor.render_strips()]
                return asyncio.run(go())

    def _assert_mark_columns_match(self, lines, advance):
        title = lines[0]
        row_line = next(t for t in lines if "get-haiggoh" in t)
        self.assertIn("👨", title, title)
        self.assertEqual(advance(title[:title.index("👨")]), advance(row_line[:row_line.index("👨")]),
                         f"headline mark not in the row mark column:\n{title!r}\n{row_line!r}")

    def test_headline_mark_in_row_mark_column(self):
        self._assert_mark_columns_match(self._screen({"TERM_PROGRAM": "ghostty"}), cell_len)

    def test_headline_mark_in_row_mark_column_apple_terminal(self):
        self._assert_mark_columns_match(self._screen(APPLE), at)

    def test_headline_mark_follows_the_tick_box_in_a_mode(self):
        self._assert_mark_columns_match(self._screen({"TERM_PROGRAM": "ghostty"}, mode_key="u"), cell_len)

    def test_report_lines_share_one_left_edge_and_are_60_cells(self):
        # 2026-12-01: title, result lines and Done started at 3 different x offsets; the user
        # tried the box live and chose 60 cells (72 was too wide)
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d, rows=mixed_rows())

            async def go():
                async with app.run_test(size=(110, 40)) as pilot:
                    await pilot.pause()
                    res = [NS(ok=True, outcome="ok", output="", step=NS(name="waypoints", route="brew")),
                           NS(ok=False, outcome="failed", output="boom\n",
                              step=NS(name="measure-twice", route="plugin"))]
                    app.push_screen(scr.RunReportScreen("update", res))
                    await pilot.pause()
                    await pilot.pause()
                    box = app.screen.query_one("#report-box").region
                    lines = [s.text for s in app.screen._compositor.render_strips()]
                    return box, lines
            box, lines = asyncio.run(go())
        self.assertEqual(box.width, 60)
        starts = {}
        for needle in ("Update report", "✓ waypoints", "✗ measure-twice", "Done"):
            t = next(t for t in lines if needle in t)
            first = t.index(needle) if needle != "Update report" else t.index("⬆")
            starts[needle] = cell_len(t[:first])
        self.assertEqual(len(set(starts.values())), 1, f"report lines start at {starts}")

    def test_report_opens_over_the_list_at_row_15(self):
        # user 2026-12-01, tried live: row 4 (list top) too high, centred (row 27 of 62) too low
        box_y, rows_y = self._screen({"TERM_PROGRAM": "ghostty"}, report=True)
        self.assertEqual((box_y, rows_y), (15, 4), "report box must open at row 15, over the list")


class RunOpGuardTests(unittest.TestCase):
    def test_unknown_op_runs_nothing(self):
        # 2026-12-01: run_op also takes op from a resumed pending.json (data, not a key press);
        # an unknown op matched none of plan_steps' filters, so every ticked row got a step
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d, rows=mixed_rows())

            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    app.ticks = {r.name for r in app.rows}
                    app.run_op("bogus")
                    await pilot.pause()
                    return app.runner.calls, app.run_active
            calls, active = asyncio.run(go())
        self.assertEqual((calls, active), ([], False))


class StrongDimTests(unittest.TestCase):
    def test_screen_behind_popup_is_grey_and_faint(self):
        # user 2026-12-01: "the dimming wasn't quite as intense as I'd hoped" — faint alone is
        # weak on ANSI themes, so the dimmed screen also turns every text colour grey
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d)

            async def go():
                async with app.run_test() as pilot:
                    await pilot.pause()
                    main = app.screen
                    app.push_screen(scr.RunReportScreen("update", []))
                    await pilot.pause()
                    await pilot.pause()
                    ol = main.query_one("#rows")
                    hl = ol._lines.index(next(x for x in ol._lines if x[0] == ol.highlighted))
                    strips = {"subtitle": main.query_one("#subtitle").render_line(0),
                              "highlighted": ol.render_line(hl),
                              "row": ol.render_line(hl + 1)}
                    return {k: [s.style for s in v if s.text.strip() and not s.control]
                            for k, v in strips.items()}
            styles = asyncio.run(go())
            for name, segs in styles.items():
                self.assertTrue(segs, f"{name}: nothing rendered")
                for st in segs:
                    self.assertTrue(st.dim, f"{name}: not faint: {st!r}")
                    # ANSI bright black = standard colour 8 (Rich names it "color(8)")
                    self.assertEqual(st.color.number if st.color else None, 8,
                                     f"{name}: not grey: {st!r}")


if __name__ == "__main__":
    unittest.main()
