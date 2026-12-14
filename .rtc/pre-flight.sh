#!/usr/bin/env bash
# .rtc/pre-flight.sh — get-haiggoh's release gate (run by rtc-ship.sh before anything else).
#
# lib/spawn + lib/tls are vendored from run-to-completion with door-kit and are NEVER edited
# here (plan 2026-12-12-native-surface-spawning, Task K9). The gate re-checks the manifest
# checksums AND staleness against the rtc source (`door-kit check --kit <kit> --against
# "$RTC_ROOT" .`): exit 1 edited/missing, 3 stale, 4 rtc source unavailable. Inside a
# release the rtc source must exist — missing is a FAIL, never a skip. RTC_ROOT comes from
# the env or is self-discovered as the run-to-completion checkout next to this repo's
# canonical checkout (releases run from a git worktree on the dev Mac only, so no hardcoded
# path is needed).
#
# Usage: ./.rtc/pre-flight.sh [--help]     (run by rtc-ship.sh from the repo root)
# Env: RTC_ROOT   run-to-completion checkout (self-discovered when unset)
case "${1:-}" in
  -h|--help)
    printf 'Usage: bash %s [--help]\n\n%s\n' "$0" \
      ".rtc/pre-flight.sh — release gate for the vendored door kits (spawn, tls): door-kit check --against the run-to-completion source. Env: RTC_ROOT (self-discovered next to the canonical checkout when unset). A missing rtc source inside a release is a FAIL (exit 4 path), never a skip."
    exit 0 ;;
  "") ;;
  *) printf 'Usage: bash %s [--help]  (unknown argument: %s)\n' "$0" "$1" >&2; exit 2 ;;
esac

set -uo pipefail

# A missing kit manifest is a hard FAIL, never a skip (M2 QC 2026-12-14): a gate
# that covers nothing looks identical to a clean gate.
for _kit in spawn tls; do
  if [ ! -f "lib/$_kit/door-kit.json" ]; then
    echo "✖ lib/$_kit/door-kit.json is missing — the vendored kit must ship with the release; re-vendor with: \$RTC_ROOT/bin/door-kit vendor --kit $_kit ." >&2
    exit 1
  fi
done
RTC_ROOT="${RTC_ROOT:-}"
if [ -z "$RTC_ROOT" ]; then
  _common="$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null || true)"
  if [ -n "$_common" ] && [ "$(basename "$_common")" = ".git" ]; then
    RTC_ROOT="$(dirname "$(dirname "$_common")")/run-to-completion"
  fi
fi
if [ -z "$RTC_ROOT" ] || [ ! -x "$RTC_ROOT/bin/door-kit" ]; then
  echo "✖ the run-to-completion source is unavailable (RTC_ROOT=${RTC_ROOT:-<unresolved>}, no bin/door-kit) — FAIL (release gate; set RTC_ROOT to the run-to-completion checkout)" >&2
  exit 1
fi
_dk_rc=0
for _kit in spawn tls; do
  "$RTC_ROOT/bin/door-kit" check --kit "$_kit" --against "$RTC_ROOT" . || _dk_rc=$?
done
if [ "$_dk_rc" != 0 ]; then
  echo "✖ door-kit check FAILED (rc=$_dk_rc): a vendored lib/ kit was hand-edited, is stale vs $RTC_ROOT, or the rtc source is unavailable (exit 4) — re-vendor with: $RTC_ROOT/bin/door-kit vendor --kit spawn . && $RTC_ROOT/bin/door-kit vendor --kit tls ." >&2
  exit "$_dk_rc"
fi
echo "✓ door-kit check: lib/spawn + lib/tls clean and current vs $RTC_ROOT"
