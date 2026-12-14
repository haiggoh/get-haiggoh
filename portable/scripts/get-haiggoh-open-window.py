#!/usr/bin/env python3
"""get-haiggoh-open-window — open the get-haiggoh TUI in its own native-surface window.

The open itself is the vendored spawn kit (lib/spawn/spawn.sh open --surface auto: Terminal
window, Herdr tab or Desktop draft per the parent surface, cwd realpath'd, pre-trust first);
this script resolves the kit, targets it at bin/get-haiggoh and keeps the session-identity
env scrub a cold-started Terminal.app requires.

Usage: get-haiggoh-open-window [--help]
Exit 0 = opened · 1 = the kit reported FAILED · 2 = bad args
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.dirname(HERE))          # get_haiggoh_core (repo root / portable root)
from get_haiggoh_core import scrubbed_env  # noqa: E402

KIT = os.path.join(HERE, "..", "lib", "spawn", "spawn.sh")


def main(argv):
    if "--help" in argv or "-h" in argv:
        print(__doc__.strip())
        return 0
    if argv:
        sys.stderr.write(f"get-haiggoh-open-window: unexpected argument: {argv[0]} "
                         f"(try --help)\n")
        return 2
    target = os.path.join(HERE, "get-haiggoh")
    if not (os.path.isfile(KIT) and os.access(KIT, os.X_OK)):
        # final review 2026-12-14: a kit that lost +x (bad archive extraction) must give the
        # one honest reason, not a traceback — same guard as the other consumers
        sys.stderr.write("get-haiggoh-open-window: the vendored spawn kit is missing or not "
                         f"executable at {KIT}\n")
        return 1
    # 0.13.4: a Terminal.app cold-started by this call keeps the caller's env and gives it to
    # EVERY later window; a Claude session's identity must never be that env (2026-12-01:
    # windows ran with transcript saving off — "inherited CLAUDE_CODE_CHILD_SESSION marker").
    r = subprocess.run(
        [KIT, "open", "--surface", "auto", "--cwd", os.getcwd(),
         "--title", "get-haiggoh", "--", target],
        capture_output=True, text=True, env=scrubbed_env())
    # final review 2026-12-14: FELL_BACK announcement lines precede the verdict — only the
    # FINAL non-empty stdout line decides (same rule as parse_spawn)
    lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
    if r.returncode != 0 or not (lines and lines[-1].startswith("SPAWNED")):
        sys.stderr.write(f"get-haiggoh-open-window: spawn kit failed: "
                         f"{(r.stderr.strip() or r.stdout.strip())}\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))