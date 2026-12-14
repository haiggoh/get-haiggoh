#!/usr/bin/env python3
"""get-haiggoh -- the command. No arguments on a terminal opens the interactive TUI
(via bin/get-haiggoh-tui, which bootstraps the private venv and falls back to the plain
menu on any failure); anything else is handed to get-haiggoh.py unchanged
(plan, apply, upgrade, shims, --help).

Env: GET_HAIGGOH_MENU_SCRIPT overrides the plain menu (used by tests);
     GET_HAIGGOH_TUI_SCRIPT overrides the TUI bootstrap (used by tests).
See `get-haiggoh --help` for every other variable."""
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))


def main(argv):
    if argv:
        script = os.path.join(HERE, "get-haiggoh.py")
        os.execv(sys.executable, [sys.executable, script] + argv)
    if not sys.stdin.isatty():
        # "needs terminal:" keeps the line on the floor probe's REASON regex
        print("get-haiggoh: needs terminal: the menu is interactive. "
              "Try: get-haiggoh plan | apply | upgrade | shims   (or --help)", file=sys.stderr)
        return 2
    menu = os.environ.get("GET_HAIGGOH_MENU_SCRIPT")
    if menu:
        os.execv(sys.executable, [sys.executable, menu])
    tui = os.environ.get("GET_HAIGGOH_TUI_SCRIPT")
    if tui:
        os.execv(sys.executable, [sys.executable, tui])
    # no override: go through the TUI door wrapper (bin/get-haiggoh-tui), so the floor check,
    # the terminal gate and the one-time bootstrap confirmation apply on this route too
    os.execv("/bin/sh", ["sh", os.path.join(HERE, "get-haiggoh-tui")])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
