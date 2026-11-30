#!/usr/bin/env python3
"""Pointing-hand pointer over clickables (user 2026-11-30). Run with the TUI venv python so a
skip cannot read green:
  ~/.local/share/get-haiggoh/tui-venv/bin/python -m pytest tests/tui/test_pointer.py -rs -q

Asserts the OSC 22 escapes the App actually WRITES to the driver: a finger on rows with a
menu and on buttons, the normal pointer on no-menu rows and blank space, one escape per
change (never per mouse move), and a reset to the normal pointer when the app exits.
"""
import asyncio
import sys
import tempfile
import unittest
from pathlib import Path

import pytest

textual = pytest.importorskip("textual")  # venv run: 0 skipped is the receipt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_app_pilot import make_app  # noqa: E402
from textual.widgets import Button  # noqa: E402

FINGER, NORMAL = "\x1b]22;pointer\x07", "\x1b]22;default\x07"


def spy_driver(app):
    sent = []
    real = app._driver.write

    def write(data):
        if "\x1b]22;" in data:
            sent.append(data)
        return real(data)
    app._driver.write = write
    return sent


class PointerTests(unittest.TestCase):
    def test_finger_only_on_rows_that_open_something_and_reset_on_exit(self):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d)

            async def go():
                async with app.run_test(size=(110, 34)) as pilot:
                    await pilot.pause()
                    sent = spy_driver(app)
                    ol = app.screen.query_one("#rows")
                    seen = {True: 0, False: 0}
                    for y in range(ol.size.height):
                        await pilot.hover(ol, offset=(4, y))
                        await pilot.pause()
                        idx = ol._mouse_hovering_over
                        if idx is None:
                            continue
                        opt = ol.get_option_at_index(idx)
                        live = not opt.disabled and opt.id not in ol.nonlink_ids
                        seen[live] += 1
                        if live:
                            live_y = y
                        want = "pointer" if live else "default"
                        self.assertEqual(app.pointer_shape, want, f"line {y} option {opt.id}")
                    self.assertTrue(seen[True] and seen[False], f"fixture lacks both kinds: {seen}")
                    # one escape per CHANGE: hovering the same row twice sends nothing new
                    n = len(sent)
                    await pilot.hover(ol, offset=(4, y))
                    await pilot.pause()
                    self.assertEqual(len(sent), n, "escape re-sent without a shape change")
                    # exit WHILE the finger is showing: the reset must come from Unmount
                    await pilot.hover(ol, offset=(4, live_y))
                    await pilot.pause()
                    self.assertEqual(sent[-1], FINGER)
                    return sent
            sent = run(go())
            self.assertIn(FINGER, sent)
            self.assertEqual(sent[-1], NORMAL, f"finger not reset on exit: {sent[-3:]}")

    def test_buttons_ask_for_the_finger(self):
        with tempfile.TemporaryDirectory() as d:
            app = make_app(d)

            async def go():
                async with app.run_test(size=(110, 34)) as pilot:
                    await pilot.pause()
                    await pilot.press("u")  # update mode shows the action buttons
                    await pilot.pause()
                    btn = next(b for b in app.screen.query(Button) if b.display and not b.disabled)
                    await pilot.hover(btn)
                    await pilot.pause()
                    return app.pointer_shape, btn.id
            shape, bid = run(go())
            self.assertEqual(shape, "pointer", f"button {bid} shows no finger")


def run(coro):
    return asyncio.run(coro)


if __name__ == "__main__":
    unittest.main()
