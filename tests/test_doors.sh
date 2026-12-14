#!/bin/sh
# test_doors.sh — every door must probe WORKS or REASON at the base floor (never CRASH, never
# SILENT). Run: sh tests/test_doors.sh  (macOS; the base-floor simulation is macOS-only)
# The probe classifier (floor-sandbox.sh): WORKS = exit 0 + stdout; REASON = non-zero + a
# stderr line naming the dependency or an install command; SILENT/CRASH fail here.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/.." && pwd)
fail=0
STEPS=$(mktemp)
T=$(mktemp -d)
trap 'rm -f "$STEPS"; rm -rf "$T"; rm -f "$ROOT/bin/.t-door-link"' EXIT
printf 'true\n' > "$STEPS"

probe() { # <name> <expected-grep> <cmd>  (expected-grep matched against the verdict line)
  name=$1 want=$2 cmd=$3
  out=$(floor-sandbox.sh macos "$STEPS" --probe "$cmd" 2>/dev/null | tail -1)
  case $out in
    WORKS*|REASON*)
      case $out in
        *"$want"*) printf 'ok   %s: %s\n' "$name" "$out" ;;
        *) printf 'FAIL %s: expected %s in the verdict: %s\n' "$name" "$want" "$out"; fail=1 ;;
      esac ;;
    *) printf 'FAIL %s: %s\n' "$name" "$out"; fail=1 ;;
  esac
}

# the hook door (hooks.json SessionStart): base floor -> ONE reason on stdout, exit 0
# (no DOOR_SESSION pin: each probe run is its own session — a pinned key would leave its
# once-per-session marker in /tmp and every later run would read SILENT). The hook reason
# goes to STDOUT at exit 0, which the classifier reads as WORKS — never SILENT, never CRASH.
probe hook-door 'WORKS' "printf '%s' '{\"session_id\":\"floor-doors\"}' | sh '$ROOT/bin/gh-door' --hook hooks/check-installed.py"
# the CLI doors (README + SKILL.md document these routes): base floor, no TTY -> ONE reason on stderr
probe cli-door 'REASON' "sh '$ROOT/bin/get-haiggoh' --help"
probe cli-entry-door 'REASON' "sh '$ROOT/bin/get-haiggoh-menu' --help"
probe open-window-door 'REASON' "sh '$ROOT/bin/get-haiggoh-open-window' --help"
probe tui-door 'REASON' "sh '$ROOT/bin/get-haiggoh-tui' --help"

# Installed-route door: reached through a SYMLINK with a readlink-less PATH, the chase must
# fall back to `ls -l` (joyia-keyswitch 0.5.2 measured the CRASH here). Through the symlink
# the door must print the same REASON as the direct route, never CRASH.
ln -s "$ROOT/bin/get-haiggoh" "$T/get-haiggoh-link"
probe via-symlink 'REASON' "sh '$T/get-haiggoh-link' --help"

# Broken-install guard: a wrapper copy whose sibling gh-door (and the kit) is missing must
# print ONE reason (`needs door-kit:` — matches floor-sandbox's classifier regex), never the
# raw source crash (CRASH). Planted negative for the wrapper guard.
mkdir -p "$T/broken"
cp "$ROOT/bin/get-haiggoh" "$T/broken/get-haiggoh"
probe broken-install 'needs door-kit' "sh '$T/broken/get-haiggoh' --help"

# Bare RELATIVE symlink target: a link in the door's own dir pointing at the real wrapper by
# bare name (`ln -s get-haiggoh .t-door-link`), invoked by ABSOLUTE path. The chase must join
# the link's directory; dropping it made ROOT come from the caller's CWD and a valid install
# degrade to the guard reason. A valid install must print the PYTHON reason, not the guard's.
ln -s get-haiggoh "$ROOT/bin/.t-door-link"
probe bare-rel-link 'REASON' "sh '$ROOT/bin/.t-door-link' --help"

# Generated PATH shim (~/.local/bin/get-haiggoh, waypoint get-haiggoh-path-shims-need): at the
# base floor it must resolve the plugin by the pure-sh cache scan (ls + test -x) and exec the
# real door, which prints the Python REASON — never CRASH 127 (python3: command not found).
python3 -c "import sys; sys.path.insert(0,'$ROOT'); import get_haiggoh_shims as s; sys.stdout.write(s.render_shim('get-haiggoh','get-haiggoh'))" > "$T/shim"
CV=test-install   # synthetic cache dir name (not a real version pin)
probe shim-via-door 'REASON' "cp -R '$ROOT' \"\$HOME/plugin\" && mkdir -p \"\$HOME/.claude/plugins/cache/haiggoh/get-haiggoh/$CV/bin\" && ln -s \"\$HOME/plugin/bin/get-haiggoh\" \"\$HOME/.claude/plugins/cache/haiggoh/get-haiggoh/$CV/bin/get-haiggoh\" && cp '$T/shim' \"\$HOME/get-haiggoh\" && chmod +x \"\$HOME/get-haiggoh\" && \"\$HOME/get-haiggoh\" --help"
# ... and with nothing installed, the shim's OWN line must classify REASON (needs plugin),
# not the bare 127 the classifier reads as CRASH.
probe shim-not-installed 'needs plugin' "cp '$T/shim' \"\$HOME/get-haiggoh\" && chmod +x \"\$HOME/get-haiggoh\" && \"\$HOME/get-haiggoh\" --help"

if [ "$fail" -eq 0 ]; then
  echo "all doors WORKS/REASON at the base floor"
fi
exit "$fail"