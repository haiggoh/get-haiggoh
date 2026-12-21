# Changelog

## [0.14.6] — 2026-12-21 — fix: run-to-completion listing says /ship-it

### Fixed — the run-to-completion catalog entry still advertised `/ship`

- run-to-completion 1.18.0 renamed its ship skill to `ship-it`, because Claude Code's built-in
  `/ship` (push a PR, review it, watch it) took the name. The marketplace copy of rtc's
  description still said "the /ship and /ship-config skills", pointing users at the built-in.
  It is now synced verbatim from rtc's `plugin.json`; `bin/catalog-parity.py` reports the
  run-to-completion entry as matching again.

## [0.14.5] — 2026-12-20 — chore: spawn kit re-vendored to rtc 1.19.1

### Changed — vendored spawn kit updated to run-to-completion 1.19.1
- `lib/spawn/` is re-vendored from run-to-completion 1.19.1 (it was 1.17.7), so `door-kit check --kit spawn
  --against <rtc>` passes again.
- What a user sees: a macOS Automation denial (-1743) when opening a Terminal window now says what it is and
  how to fix it (System Settings > Privacy & Security > Automation, naming the app), and the kit reports
  `FAILED terminal automation-denied` instead of `osascript-failed` (rtc 1.17.10). With Herdr installed, the
  kit opens a Herdr tab whenever Herdr is available (rtc 1.19.0).

## [0.14.4] — 2026-12-15 — spawn and door kits from rtc 1.17.7

- `lib/spawn` and `lib/door` re-vendored from run-to-completion 1.17.7. The release gate had
  flagged both copies stale.
  - Spawn: a terminal window opens in the parent's own terminal app (`TERM_PROGRAM` = Apple
    Terminal, iTerm2 or WezTerm); any other value falls back to Terminal.app and says so.
  - Door: every refusal line now starts with `needs <dependency>:`, for example
    `needs python:`, so each one names what is missing.
- `tests/test_doors.py` now pins the dependency name `Python >= 3.9`, not the kit's exact
  wording, which the new door kit changed. `portable/` rebuilt.

## [0.14.3] — 2026-12-14 — marketplace catalog: sync 5 descriptions to their repos (catalog parity)

### Fixed
- **`catalog-parity.py` is green again.** The marketplace catalog's descriptions for claude-code-desktop-sync, check-code, run-to-completion, lasting-plans and watch-your-step had drifted from their repos' `plugin.json` (the repos evolved intentionally: 3P/`x-cds-profile` docs, linter count, reworded lasting-plans, extended rtc/wys). The 2026-10-31 approved set was re-approved to the current texts (user decision 2026-12-14) and the marketplace entries are synced to them — in-place value splices only, JSON validated. Checker now prints "all 17 catalog entries match their plugin.json; extras and marks complete" (exit 0).

## [0.14.2] — 2026-12-14 — final-review fixes in get-haiggoh-open-window

### Fixed — two defects in the spawn-kit opener (final cross-repo review, 2026-12-14)

- `bin/get-haiggoh-open-window.py` judged success on the kit's FIRST stdout line, but the
  kit prints `FELL_BACK` announcement lines before the verdict — a window that opened after
  a fallback was reported as failed (and a retrying caller would open a second window).
  The final non-empty line now decides, the same rule as `parse_spawn` (fake-kit tests:
  FELL_BACK+SPAWNED → exit 0, FELL_BACK+FAILED → exit 1).
- A `spawn.sh` that lost its +x (bad archive extraction) now prints the named one-reason
  line and exits 1 instead of a `PermissionError` traceback — the repo's door rule, same
  guard as claude-code-desktop-sync.

## [0.14.1] — 2026-12-14 — M2 QC fixes: hard-fail kit gate, 11-var identity set

### Fixed — two cross-repo QC findings (M2 dispatch 2026-12-14, verified against the code)

- **The release gate could silently skip when kit manifests were absent.**
  `.rtc/pre-flight.sh` wrapped the door-kit check in `if [ -f a ] || [ -f b ]` with a
  per-kit `continue`, so a missing manifest meant the gate checked nothing and exited 0 —
  a gate that covers nothing looks identical to a clean gate. Each manifest is now a hard
  precondition (exit 1), matching motion-pipeline's gate. Tests pin both the absent
  wrapper and rc propagation (fake RTC_ROOT with door-kit exit 3 → gate exit 3).
- **`SESSION_IDENTITY_VARS` now carries the plan-wide 11-var identity set** —
  `CLAUDE_ENV_FILE` was missing relative to motion-pipeline's `util.leaked_vars`, so a
  window opened from a session could share the parent's session env file. A test pins
  the core set and the test tuple to the same 11 vars.

## [0.14.0] — 2026-12-14 — native-surface spawning + TLS via the vendored kits (K9)

### Added — openers and TLS trust go through the vendored kits (plan 2026-12-12-native-surface-spawning, K9)

- `get_haiggoh_core._inject_truststore()` routes TLS trust through the vendored tls kit
  (`lib/tls/tls_trust.py`, vendored from run-to-completion 1.17.4 via door-kit, never
  hand-edited): `inject()` exactly once per process, fail-open when truststore is absent.
- `bin/get-haiggoh-open-window` and the TUI's `new_terminal_argv()` open through the
  vendored spawn kit (`lib/spawn/spawn.sh open --surface auto`) instead of hand-written
  osascript: a Herdr tab when the parent is a Herdr tab, Terminal otherwise. The
  session-identity env scrub (`SESSION_IDENTITY_VARS`, moved into the core and shared by
  both openers) still reaches the spawned child; the cwd is real-pathed.
- The release gate (`.rtc/pre-flight.sh`) re-checks both kits' checksums AND staleness
  against the rtc source (`door-kit check --kit spawn|tls --against "$RTC_ROOT" .`):
  exit 1 hand-edited/missing, 3 stale, 4 rtc source unavailable all FAIL the release.
  `scripts/build-portable.py` ships both kits in the portable package (`--check` gated).

### Fixed — two hook-path crashes found by the independent review (2026-12-14)

- A present-but-corrupt `lib/tls/tls_trust.py` raised out of `exec_module` at IMPORT time,
  crashing every SessionStart hook that imports core — the module's own contract (line 6)
  already promised corrupt/missing never crashes a hook. `_load_vendored_tls()` now returns
  None on any load error (red-first test `test_corrupt_vendored_kit_file_returns_none_not_a_crash`).
- A raising vendored `inject()` propagated into the fetch/hook path; the base code's
  try/except around `inject_into_ssl()` was lost in the rewire. `_inject_truststore()`
  fails open again (red-first test `test_raising_kit_inject_still_fails_open`).

### Verification

- Full suite: 380 passed / 8 skipped / 1 failed — the single failure
  (`test_menuspec … test_real_producer_spec_validates`) fails identically on the base
  commit (environmental). TUI stage 251 passed. `.rtc/pre-flight.sh` exits 0 with the rtc
  source present. Mutation proofs (realpath, env scrub, sink wiring) RED then restored
  cmp-identical. Independent validator dispatch (out-of-family) reviewed the diff.
## [0.13.7] — 2026-12-14 — floor doors: every entry works or fails with one root-free reason at the base floor

### Added
- **`bin/gh-door`** (POSIX sh, vendored `lib/door` kit from run-to-completion 1.17.4, `bin/door-kit`
  drift gate): the one door in front of every entry — hardened symlink chase (readlink with a
  builtin `ls -l` fallback, hop cap), a broken install prints `needs door-kit:` (REASON, never a
  crash), and `door_need_python 3.9` runs FIRST so Apple's `/usr/bin/python3` shim is never
  executed. The hook mode prints ONE reason once per session on stdout and exits 0 — a SessionStart
  hook never breaks a session; the CLI prints ONE reason on stderr and exits 1.
- **Floor tests**: `tests/test_doors.sh` (10 base-floor probes: hook + four doors + via-symlink +
  broken-install + bare-relative-link + generated-shim-via-door + shim-not-installed) and
  `tests/test_doors.py` (11 checks incl. the routing pin and the never-downloads stub-curl spawn
  seam); both wired into `rtc-ship.json`'s `test_cmd` and the floor gates
  (`python_floor 3.9`, `shell_floor 3.2`).
- **README `## Requirements and floor`** — the feature/needs/on-the-floor/root-free-route table.

### Changed
- Every user-facing entry routes through the door: `hooks/check-installed.py` via
  `sh gh-door --hook`, and the four extensionless commands `get-haiggoh`, `-menu`,
  `-open-window`, `-tui` are now sh wrappers on `gh-door`; the Python entries moved to
  `bin/get-haiggoh-{main,menu,open-window,tui}.py` (`bin/get-haiggoh.py` stays the CLI entry).
- The generated `~/.local/bin` PATH shims no longer need python3: they skip `/usr/bin/python3`
  while `xcode-select -p` fails and otherwise resolve the installed plugin with a pure-sh cache
  scan (`ls -v` + `test -x`); the not-installed line is `needs plugin: …` so it reads REASON,
  never CRASH 127.
- The portable package ships the door and the kit (`scripts/gh-door`, `lib/door/`,
  TRANSFORM_VERSION 2) so the portable hook is floor-safe too.

### Fixed
- On an untouched Mac (no Command Line Tools) every entry previously died
  `python3: command not found`; the hook died silently. All now print ONE reason naming the
  root-free route (`xcode-select --install`, or a one-confirmation private uv-fetched Python,
  ~20 MB, remembered, `--reask` resets).
## [0.13.6] — 2026-12-01 — Guard: the TUI must start from the committed tree; CI runs the gate on PRs

### Added
- **Shipped-tree smoke test** (`tests/tui/test_shipped_tree.py`): extracts `git archive HEAD` —
  exactly what a clone gets — and starts the TUI from there in a fresh interpreter. A runtime
  file that never reached git (stylesheet, catalog, branding marks, manifest) read green in a
  checkout but crashed every fresh install; it now fails the gate. A planted negative (the
  stylesheet removed) proves the check can fail.
- **CI** (`.github/workflows/tests.yml`): runs the ship gate — `rtc-ship.json`'s `test_cmd`,
  verbatim — on every pull request and every push to `main`, so a PR merged on GitHub is tested
  before fresh installs pick it up. CI checks out `claude-code-desktop-sync` (pinned `v2.1.0`,
  `CDS_SRC`) because the zero-skip TUI gate fails on the menu-spec test's skip without it.

### Fixed
- `tests/test_catalog_parity.py` read its expected descriptions from a private file on one
  machine (`~/.claude/plans/…`), so it errored at collection everywhere else — CI's first run
  found it. It now takes them from the catalog itself, which is what the script compares against.
- CI provides the `claude-code-desktop-sync` checkout that `tests/tui/test_menuspec.py`'s
  real-producer test shells out to (`CDS_SRC`, pinned at tag v2.1.0): on a runner the default
  sibling-checkout path does not exist, and any skip under the zero-skip gate fails the run
  (CI run 46621270122 ended 251 passed, 1 skipped → exit 1).

## [0.13.5] — 2026-12-01 — catalog: free-agents entry names all five CLI commands

- `catalog/plugin-extras.json`: the free-agents entry now lists `csl / free-agents /
  free-agent / lowkey / free-agent-tool.py` — matching the `shortcuts` file free-agents 0.68.0
  ships, so the shim installer covers the new alias names too. Hook-event count re-derived from
  the plugin's hooks.json (still 8). Menu argv stays `csl`.

## [0.13.4] — 2026-12-01 — the TUI window never hands Terminal.app a session's identity

### Fixed
- `get-haiggoh-open-window` runs `osascript` without the Claude session-identity set
  (`CLAUDE_CODE_CHILD_SESSION`, session id, pid, messaging socket/token, …). A Terminal.app
  that this call cold-starts keeps the caller's environment and gives it to every later window,
  where new Claude sessions then ran with transcript saving off. Pinned by a stub `osascript`
  recording env names with the identity planted (mutation RED).

## [0.13.3] — 2026-12-01 — TUI: report box shares one left edge, brand-mark parser and resumed-op fixes

### Fixed
- The run report's title, result lines and **Done** start at one left edge (they sat at three
  offsets).

### Changed
- The run report is 60 cells wide (was 72) and opens at row 15, over the list — 0.13.2's
  top-of-list position sat too high.
- The brand-mark parser no longer reads a note that wraps onto the next line of
  `docs/branding.md` as a mark (it produced a bogus `cap` → `warning)` entry).
- An unknown operation — possible from a hand-edited or stale resume file — now runs nothing
  instead of crashing (`KeyError`).

## [0.13.2] — 2026-12-01 — TUI: emoji columns line up in Apple Terminal, straight report outline, stronger dim

### Fixed
- **Columns line up in cells, in every terminal.** The brand marks are now centred in a fixed
  mark column (two-emoji marks like 📡🦾 are 4 cells, most are 2), so names, versions and ✓
  start in the same column on every row.
- **Apple Terminal draws what the layout planned.** It advances its cursor differently from
  Textual's layout for VS16 emoji (⚖️ ✍️ 👁️ ⚗️ 🖇️ 🖱️ ⬆️ 🗑️: 1 cell, not 2) and for the
  ZWJ 👨🏻‍💻 (7 cells, not 2) — measured in Terminal.app. The TUI's driver now sends the missing
  cell after a VS16 emoji, and the 👨🏻‍💻 mark reserves its 7 cells before layout, so the rest
  of each line — and the run report's outline composited onto it — no longer shifts. Apple
  Terminal only; the mark column is 11 cells there (every picture centred, 👨🏻‍💻 kept whole),
  4 elsewhere.
- The longest name (`claude-code-transcript-distiller`) keeps a 3-cell gap before its version.
- The headline's 👨🏻‍💻 sits in the rows' mark column (after the `[x]` box in a mode).

### Changed
- The screen behind the run report is dimmed much harder: every text colour turns grey on top of
  the faint style (emoji keep their colours).
- The run report opens over the top of the list instead of centred below it.

## [0.13.1] — 2026-12-01 — TUI fixes from dogfooding 0.13.0

### Fixed
- App rows (human-shell, mac-iphone-backup-cloudsync) now also offer **start in a new
  terminal** in the accordion — it runs `open -a <App>` inside the new Terminal window.
- In a select mode (install/update/uninstall), clicking or pressing enter on a row now
  **ticks** it instead of running the operation with the current ticks; the run goes
  through the mode key again or the mode button (hint updated).
- The version/status columns are aligned again: the name column width follows the longest
  row name (was a fixed 26) and the version column is left-aligned (was right-aligned).

## [0.13.0] — 2026-11-30 — TUI: dim behind the report popup, any-key confirm, accordion row menu

### Changed
- While the run report popup is up, the main list behind it is dimmed (ANSI modals paint no
  translucent dim of their own, so the screen below dims itself), and ANY key dismisses the
  popup — not only Done/enter/escape.
- Enter/click on a row with a menu now expands an inline accordion submenu instead of opening
  the menu directly: `install` (when not installed), `update` (when an update is available),
  `launch in this window` (the previous default) and `start in a new terminal` for command
  menus (opens the command in a new Terminal.app window).

## [0.12.2] — 2026-11-26 — motion-pipeline in the catalog + interactive menu

- `catalog/related-tools.json` now lists motion-pipeline (repo haiggoh/motion-pipeline, brew
  formula `haiggoh/tap/motion-pipeline`, `version_cmd: motion-pipeline --version`), so it
  appears in the get-haiggoh interactive menu as a runnable entry (menu argv `motion-pipeline`
  opens the project menu) once installed from the tap. Brand mark 🎬 added to
  docs/branding.md; spec tool order updated.


## [0.12.1] — 2026-11-26

### Added

- **clickable-links** 🖱️ joins the catalog: clickable URLs, file and folder paths (Finder),
  GitHub/GitLab `#123` refs and commit SHAs in Claude's replies and tool output.

## [0.12.0] — 2026-11-25

### Fixed — get-haiggoh works on a stock Mac (no Homebrew, no admin rights)

- **The TUI opens instead of falling back to the plain menu.** Its private venv was built
  from the first `python3` on PATH — macOS's own 3.9 — which cannot install the pinned TUI
  dependencies (they need Python >= 3.10), and the broken venv was reused on every later
  run. It is now built on the first Python >= 3.10 found (python3.N on PATH, Homebrew's
  when present); without one, get-haiggoh downloads a pinned, checksum-verified `uv` into
  `~/.local/share/get-haiggoh/tools` with the system `curl`, and `uv` fetches a standalone
  Python into your home directory. Nothing needs Homebrew or administrator rights. A venv
  left behind on 3.9 is rebuilt automatically.
- **`get-haiggoh` is on PATH in new terminals.** The shortcuts live in `~/.local/bin`, which
  stock macOS does not put on PATH. The SessionStart hook and `apply` now add one labelled
  block to your login shell's startup file (`~/.zprofile`, or the first existing bash
  profile) when that directory is missing, after backing the file up, and say so.
- **The plain menu now says why the TUI is unavailable.** When the bootstrap falls back,
  the reason is passed to the menu (`GET_HAIGGOH_TUI_FALLBACK_REASON`) and shown right under
  the menu banner as `⚠️ TUI unavailable: …` plus `details: get-haiggoh-tui --check`, instead
  of only the single stderr line, which the banner scrolls away (colleague feedback
  2026-11-25).
- **The manifest check no longer stalls on networks that black-hole IPv6** (corporate wifi).
  The urllib attempt in `fetch_url` now orders `getaddrinfo` IPv4-first, interleaved with
  IPv6 — folded in from free-agents' `remote_http.py`, where stock DNS order cost the full
  timeout per black-holed IPv6 address in SYN_SENT before IPv4 was tried. The curl fallback
  already fell back to IPv4 on its own; the TLS side of corporate wifi was already covered
  (`truststore` injection plus the system-curl route).
- **The portable package shipped two broken imports.** `get_haiggoh_pathrc.py` and
  `get_haiggoh_shims.py` were imported by the portable scripts/hook but missing from
  `COPY_FILES`, so Chat/Cowork installs crashed with ImportError on `shims` and the hook's
  PATH fix. Every root library module is now copied, pinned by a regression test that derives
  the list from the root glob (out-of-family review 2026-11-25, GLM 5.3 Flash).
- **The TUI bootstrap fallback chain no longer dead-ends on a broken uv.** A `uv` on PATH
  whose `venv` fails no longer blocks the pinned private-uv route (it exists precisely for
  machines without a local Python >= 3.10); when a stdlib venv was built, its own working
  `pip` is used for the install step instead of re-selecting the failed uv; the uv download
  is time-bounded (`--connect-timeout 10 --max-time 300`) so a stalled connection falls back
  to the plain menu instead of hanging; the interpreter probe rejects nonzero exits.
- **A truncated PATH-block append is repaired, not ignored.** If a previous append was cut
  short (BEGIN without END — an unclosed `case` would break the rc for every login),
  `ensure_on_path` now backs up and removes the wreckage and appends one whole block;
  `has_block` requires a complete block and `shims path --undo` cleans a truncated one.

### Added

- `get-haiggoh shims path` shows whether the shortcut dir is on PATH; `--undo` removes the
  block. Opt-outs: `GET_HAIGGOH_NO_PATH_EDIT=1` (never edit startup files),
  `GET_HAIGGOH_NO_UV_DOWNLOAD=1` (never download uv); `GET_HAIGGOH_TOOLS_DIR` moves the
  private uv.

## [0.11.2] — 2026-11-25

### Changed — docs only

- README rewritten for beginners: a three-step "Get started" (add the marketplace, install
  get-haiggoh, `/get-haiggoh`) comes first, then a key table for the menu and the terminal
  commands. Troubleshooting and plugin-author notes moved under a "Reference" heading. No
  code changes.

## [0.11.1] — 2026-11-25

### Fixed

- The completion report after a bulk run is now a small overlay box on top of the live
  menu instead of a full-screen modal, so the menu no longer looks like it disappeared
  mid-install (dogfood feedback 2026-11-25).
- Two-step items (plugin + brew, e.g. free-agents) are judged against the run-start row,
  so a fully successful update no longer reports the brew step as failed in the report.

## [0.11.0] — 2026-11-25

### Changed — the TUI no longer freezes during bulk runs

- Update / Install / Uninstall (also when get-haiggoh updates itself) now run on a worker
  thread: the list stays painted and fully interactive — hover, arrows and the info box keep
  working while a run is in progress. There is no modal lockout anymore.
- Runs are much faster: after each step only that item's installed state is re-checked
  locally (20 rows in 0.08 s) instead of re-checking every plugin online per step
  (measured 8.5–11.1 s per sweep, twice per step before).
- The currently running item's row shows a spinner and a per-item progress bar right after
  its name; a dim, self-refreshing status line sits one blank row under `Q) Quit` and shows
  the live output (or a heartbeat when the command is silent).
- Each row flips to `✓ <new version>` / `✗ <reason>` the moment its step finishes; a closing
  report modal lists every item with ✓/✗ and the first error line, and the list refreshes
  in the background afterwards.
- Esc cancels a run: a confirm dialog, then "finish current item, then stop" or "cancel and
  stop immediately" (with a warning about half-updated plugins / Homebrew locks); two Esc
  presses within 0.5 s stop immediately. `q` / ctrl+q no longer quit mid-run.
- `GET_HAIGGOH_STEP_TIMEOUT` sets seconds WITHOUT OUTPUT before a hung step is stopped and
  marked `✗ timed out` (default 600, `<= 0` disables); an invalid value refuses to run and
  says so.
- The ship gate now also runs the TUI pilot tests (under the TUI venv) and fails on any skip.

## [0.10.6] — 2026-11-17

- In native Codex sessions, check manual hook paths instead of changing Claude marketplace or shortcut state. Missing duplicates are removed only when native metadata verifies a trusted maintained equivalent; preserve an exact backup and reject concurrent edits.
- Recognize the local-agents to free-agents lineage during recovery. Unverified references stay visible; metadata discovery is bounded and makes no inference requests. Already loaded hooks may require a new chat.

## [0.10.5] — 2026-11-15

### Added — Wave D: committed portable package (COORDINATION C1/C2)

- New `scripts/build-portable.py` (from the reviewed pilot pattern) generates the committed
  `portable/` package: same-name manifest, the account-guide skill (this plugin's bin/ refs
  rewritten to scripts/, soft), the SessionStart hook, the six manager scripts at `scripts/`
  (byte-identical from bin/), and `get_haiggoh_core.py` at the portable ROOT (the scripts
  resolve it as dirname(dirname(__file__))). The manager itself is host-only (claude plugin,
  TUI/osascript) — components say `code: true` only; in Chat/Cowork the skill is the guide.
  The catalog/marketplace data stays user-level (read from the installed marketplace clone).
  Emits PORTABLE-BUILD.json + deterministic dist zip.
- tests pin freshness, same-name manifest, no bin/, the byte-identical move + doc rewrite,
  closure, C2 schema, zip, and a functional check that the portable manager prints its help
  from the portable root.

## [0.10.4] — 2026-11-13

### Fixed — run-to-completion catalog description matches its plugin.json

- The marketplace entry for run-to-completion still carried the pre-1.1 description and omitted
  the `/ship` and `/ship-config` skills, so `bin/catalog-parity.py` exited 1 with
  `MISMATCH: run-to-completion`. Synced to the plugin's own description (user-approved
  2026-11-13, recorded in ~/.claude/plans/2026-10-31-approved-plugin-descriptions.json);
  parity now reports all entries matching (exit 0). Rebased onto 0.10.3 and re-versioned
  0.10.4 (the 0.10.3 tag was taken by the desktop-sync menu entry).

## [0.10.3] — 2026-11-13

### Added — claude-code-desktop-sync's menu is reachable from get-haiggoh
- Catalog entry `claude-code-desktop-sync` now declares `"menu": {"argv": ["desktop-sync"],
  "spec_min_version": "2.0.1", "return_to_min_version": "2.0.1"}` and lists the new CLI + menu
  in "adds". 2.0.0 answered `--menu-spec` with rc 2, so below 2.0.1 it is never probed (pinned).
- `tests/tui/test_menuspec.py::DesktopSyncCatalogEntry` pins the entry, the no-probe gate, the
  `--menu-spec` probe argv, and validates the REAL producer's spec with this repo's validator
  (skips loudly without a ≥ 2.0.1 checkout; `CDS_SRC` points at one).

## [0.10.2] — 2026-11-09

### Fixed — stray `p` on Apple Terminal; `⏳ loading ...` is the first thing on screen

- The TUI passed no `driver_class`, so Textual 3.7.1's stock `LinuxDriver` sent the DECRQM
  query `ESC[?2048$p`. Apple Terminal doesn't consume that query and prints its trailing
  `p`. Fix ported from free-agents 0.22.0: `AppleTerminalSafeDriver` skips that query under
  `TERM_PROGRAM=Apple_Terminal` and is passed through `App.__init__`, because a
  class attribute gets overwritten there.
- `bin/get-haiggoh-tui` now writes the loading frame first (ported from free-agents
  0.22.1): it switches to the alternate screen, shows `⏳ loading ...` and hides the cursor,
  then Textual takes over that screen without a flash. Only on a terminal: pipes and
  `--help`/`--check` get no escape bytes. The plain-menu fallback restores the screen first.
- Verified in a PTY run as Apple Terminal: neither `?2048$p` nor `?2026$p` is sent, and
  the first bytes are the frame.

### Fixed — item menus open from a real terminal instead of crashing

- Catalog menu commands were bare names, which resolve only on Claude's Bash PATH. From
  the user's own shell, `check-code.py` and `waypoints_menu.py` resolved nowhere, and the
  TUI died with a `FileNotFoundError` traceback. `menu_for` now resolves `argv[0]` in this
  order: the user's PATH, then the installed plugin's `<installPath>/bin/` and
  `<installPath>/`. A script that isn't executable runs through `python3`/`sh` (the
  plugin cache keeps `check-code.py` at mode 0644).
- If nothing resolves, a warning names the command and the TUI stays up. An `OSError` from
  the launched program is reported the same way, never as a traceback.
- `mac-claude-migration`'s menu called `./backup.sh`, which only works from inside the
  repo. It now calls `mac-claude-backup`, the name the brew formula installs.
- Fixed: waypoints never opened. The catalog ran `waypoints_menu.py`, a library module with
  no `__main__`, so it imported and exited 0 having done nothing. It now runs
  `waypoints.py menu`, the CLI's own selector. Verified in a PTY: the menu draws its
  dashboard.
- **Human Shell** and **iPhone Backup** are now clickable. A new `{"app": "<Name>"}` menu
  kind finds `<Name>.app` in `~/Applications` (where both installers put it), then in
  `/Applications`, and launches it with `/usr/bin/open`. Each opens as its own app; the
  TUI stays up and isn't suspended. If the app isn't found, a notice says so.

### Changed — browse mode and select modes (user 2026-11-09)

- **Browse mode** (the default) has no checkboxes. Enter on an item with its own menu opens
  that menu. Items without a menu are not links: Enter does nothing, and they turn grey
  instead of cyan when highlighted or hovered. In each section, items with a menu come
  first, then a blank row, then the rest.
- **u / i / x** (or the Update / Install / Uninstall buttons) enter that mode. Every row
  stays listed: rows that can't take part are greyed with no box, and the rest get
  `[x]`/`[ ]`. Update and Install start with every eligible row ticked; Uninstall starts
  with none. **Enter, or the same key again,** runs the mode. **Esc** or **b** goes back to
  browse mode, and so does the **Abort** button. Select all / Unselect all / Abort only
  appear inside a mode, and Abort runs nothing.
- Every section headline is followed by an empty row, and two empty rows set each later
  group (Related tools) apart from the one above it.
- Menu rows lead in a fixed order: free-agents, waypoints, cost-tracker, check-code. Any
  other row with a menu follows in marketplace order.
- **Quit** is its own action row after the list, in its own group (`  Q) Quit`, as CSL
  renders actions). Enter on it quits from browse mode or from any mode, without running
  the mode.
- Fixed: Select all removed the boxes instead of filling them. Rows were markup strings,
  and Rich parses `[x]` as a style tag and drops it. Rows are now plain `Text`.
- ↑/↓ always move through the list, also after a button was clicked, and they skip
  section headers and the blank row.

### Changed — the info box gets CSL's rounded frame, right above the buttons

- `#info` uses CSL's tooltip frame (`border: round ansi_bright_black`,
  session_picker.py:801) and, as in CSL, is composed after the spacer, so it sits directly
  on the button row. It stays hidden until there is text to show. 0.10.1 removed the grey
  *painted* box; that stays removed (still no background).
- The emoji no longer appears twice. The title line carries the brand mark, so the about
  text drops a leading emoji cluster (symbol, skin tone, ZWJ, VS16) plus the spaces after
  it. The check reads the text's own leading characters and never compares them against
  the mark, which comes from a different file, so editing a description's emoji can't
  bring the duplicate back.

### Tests

- `tests/tui/test_tui_0102.py` (34 tests): driver and DECRQM, the PTY frame, the pipe
  staying clean, argv and app resolution, a notice instead of a crash, the modes and Abort,
  grouping and its order, the Quit row, the non-link style, arrow navigation, the emoji
  de-duplication, and the info box's frame and position. Pilot and menuspec tests were
  updated to the mode contract. Full suite 288 passed, 0 skipped (TUI venv). Fourteen
  mutations, one per fix, each turn the suite red.

## [0.10.1] — 2026-11-09

### Changed — TUI theme aligned with CSL's current design (user 2026-11-09: "no grey box")

- The info box loses its grey tooltip frame (`border: none`) and the app runs the
  `textual-ansi` theme with `ansi_color` — no painted background, so light/dark/custom
  terminal themes show through. Bold title, cyan subheadline, cyan highlight/hover,
  grey status line and an italic dim version footer pinned at the very bottom, matching
  the current session picker (free-agents/bin/session_picker.py, R5/R9).

## [0.10.0] — 2026-11-09

### Added — 👨🏻‍💻 interactive TUI (CSL-style)

- Bare `get-haiggoh` on a TTY now opens a Textual TUI (`bin/get-haiggoh-tui`, private
  venv at `~/.local/share/get-haiggoh/tui-venv` with the CSL pin set, req-sha stamped
  and rebuilt on pin change; any bootstrap failure prints one line and execs the plain
  menu). `--check` reports venv state, `--plain` forces the menu, `--resume` consumes a
  leftover pending bulk run exactly once. `bin/get-haiggoh-open-window` opens it in a
  Terminal.app window from inside Claude Code (`/get-haiggoh` with no task).
- The TUI lists all 16 haiggoh plugins + 4 related tools with Installed/Latest columns
  and status (`✓` / newer version / `not installed` / `? unverified`), tick boxes with
  select/unselect all, bulk Update/Install/Uninstall buttons, an info box (CSL `#info`
  frame + hover-following list, ported from session_picker.py) and per-item menus on
  Enter — menu-spec v1 (`docs/menu-spec.md`) when the installed version supports it,
  legacy suspend-and-run otherwise, Back always last.
- Pure-logic core in `get_haiggoh_tui/` (stdlib only; only app.py/screens.py import
  Textual): inventory, status (cached paint = zero network), selection, routes,
  brew gate, runner (ok from re-read state, never exit codes; self-update first +
  pending/resume), menuspec. Catalog data in `catalog/`; `bin/catalog-parity.py` now
  also fails when extras/marks lag the marketplace.

## [0.9.4] — 2026-11-03

### Changed — menu title in proper name (menu-restyle batch, user spec 2026-11-03)

- The menu header's title line reads `👨🏻‍💻 Get Haiggoh` (proper name, not
  kebab-case) per the 2026-11-03 menu spec; subtitle and fixed-width rule unchanged.
  Pin updated in `tests/test_branding.py`, mutation-checked, live-fired.

## [0.9.3] — 2026-10-31

### Changed — approved description text + catalog parity (rtc-1.0.0 plan, Part B3/B4)

- plugin.json description set to the user-approved text; ALL 16 marketplace.json
  descriptions set to the same approved set (2026-10-31-approved-plugin-descriptions.json)
  — watch-your-step's catalog entry now carries the user's 🛘🥾 prefix.
- New `bin/catalog-parity.py` (`--help`, `--repos-root DIR`, unknown flag → exit 2):
  exit 1 listing every mismatch, a missing checkout is a failure not a skip. Pinned by
  tests/test_catalog_parity.py (5 tests: help, unknown flag, missing-checkout known-bad,
  matching root → 0, mismatch listed).
- Version 0.9.2 → 0.9.3. Ships LAST (B4): the catalog advertises only released versions.

All notable changes to `get-haiggoh` are documented in this file.

## [0.9.2] - 2026-10-31

### Changed — credit-moment marks 👨🏻‍💻 (emoji branding rollout, Task 14)

- Update/shortcut notices now lead with the About mark: the SessionStart nudge
  (`format_nudge`: "new or updated…" and "could not verify…" lines), the shim note
  ("added PATH shortcuts: …"), the `get-haiggoh.py --help` banner, and the menu banner
  the `get-haiggoh.py --help` banner, and the menu banner. Usage-error lines (e.g. "menu
  needs a terminal") stay unbranded — not credit moments.
- User amendment 2026-10-31: interactive menus restyle to a branded title + subtitle
  (csl-style): the menu now prints `👨🏻‍💻 get-haiggoh` / tagline / fixed-width `=` rule.
  The rule is fixed-width, so the ZWJ mark needs no width correction (verified by
  live-fire eyeball, R4).
- plugin.json description and README h1 carry 👨🏻‍💻; SKILL.md gained the standard
  `## Branding (👨🏻‍💻)` section.
- New `docs/branding.md`: the credit-moment rule, the marks table, the three carriers,
  the never-brand list — the single spec doc future plugins adopt from. README links it.
- Tests: new tests/test_branding.py pins the exact first lines (nudge ×2, --help banner,
  menu banner); the shim test tightened to the exact branded string. RED 5/5 → GREEN;
  mutation-checked. R1: no live fleet parsers of the old strings (get-haiggoh-shortcuts
  is a separate archived checkout, not a consumer).
- Version 0.9.1 → 0.9.2. Ships with Task 22 (marketplace sync) — NOT shipped here.

## [0.9.1] - 2026-10-26

### Fixed — the version check no longer goes blind behind a TLS-intercepting proxy, and blindness is never reported as 'current'

Measured 2026-10-26 on a corporate network whose proxy re-signs HTTPS with a CA chain lacking
the Authority Key Identifier: Python rejected every manifest fetch (`CERTIFICATE_VERIFY_FAILED`)
while `curl` fetched the same URLs fine. Three releases that day (free-agents 0.46.1,
cost-tracker 0.20.1 and 0.20.2) were reported "(current)" at the OLD version, and rtc-ship's
refresh step ended red on a correct release.

- **One transport, two routes.** New `fetch_url` in core: urllib first (with the optional
  `truststore` package injected when importable), then system `curl`, which trusts the OS
  keychain and falls back to IPv4 where IPv6 is black-holed. The CLI and the SessionStart hook
  both use it — the hook had its own private `urlopen`, so a CLI-only fix would have left it
  blind. A test now fails if either grows a private network call again.
- **`(unverified)` is its own status.** `plan` used to print the ⚠ diagnosis and then list the
  same plugin under "Current" and exit 0; it now lists it as `? name X (unverified)` and exits 1.
- **`apply` shows the diagnosis too.** It had a separate copy of the status printout that never
  rendered diagnostics and could say "All haiggoh plugins are current." while a plugin was
  unverifiable; plan and apply now share one renderer, and an unverifiable plugin fails apply.
- **The hook no longer caches a blind day.** A sweep with any failed fetch is not stamped (it
  retries next session) and the banner names the plugins it could not verify; before, one
  failed morning sweep silenced update nudges until midnight.
- **Diagnoses name the cause.** A TLS rejection says so and gives the `curl` check and the
  `claude plugin update` workaround instead of "check connectivity".
- New env: `GET_HAIGGOH_CURL` (a set-but-invalid path is reported by name, never ignored),
  `GET_HAIGGOH_NO_TRUSTSTORE`; `--help` now documents exit statuses.

## [0.9.0] - 2026-10-14

### Added — a broken published manifest is DIAGNOSED, never silently 'current'

`plan` now renders a loud `⚠ <plugin>: CANNOT VERIFY THE PUBLISHED VERSION` block (fetched
url, problem, meaning, fix) whenever a plugin's HEAD manifest cannot be verified, and never
prints "All haiggoh plugins are current" while any plugin's published version is
unverifiable. Measured 2026-10-13/14: free-agents 0.33.0 was merged with a conflict-marker
manifest, the HEAD version fetch returned garbage, and the old silent fallback reported the
plugin 'current' — the update was hidden for hours.

- `diagnose_manifest` classifies the fetch: unresolved CONFLICT MARKERS, invalid JSON, a
  missing version key, or a fetch failure — each with deterministic fix instructions
  (align the version surfaces on the default branch; move the tag onto the corrected commit).
- New deterministic tag check: when the HEAD manifest agrees with the installed version but
  the repo's highest tag announces MORE, plan reports the mismatch ("the latest tag vX
  announces a newer version than the HEAD manifest publishes") — the tagged commit's
  manifest was not bumped, or the tag points at the wrong commit.
- `_remote_plugin_version` now returns `(version, diagnostic)`; the silent None-fallback
  that made failures read as 'current' is gone.

## [0.8.8] - 2026-10-05

### Added
- **get-haiggoh self-update**: get-haiggoh now includes itself in plan/apply output with version number and (current) marker
- **Self-update capability**: get-haiggoh can now update itself via plan/apply like all other haiggoh plugins
- **dryrun alias**: get-haiggoh dryrun accepted as alias for plan
- **Full status always shown**: get-haiggoh plan no longer silently returns 'Nothing to do' - always shows full status of all 13 plugins

### Changed
- get-haiggoh plan no longer silently returns 'Nothing to do' - always shows full status of all 13 plugins with versions
- cmd_apply shows same full status before applying

## [0.8.4] - 2026-10-05

### Added
- **cmd_plan** now shows all 13 haiggoh marketplace plugins with status:
  - missing plugins (not installed)
  - outdated plugins (version upgrade available)
  - current plugins with version number and '(current)' marker
  - unknown status plugins
- **dryrun** alias for plan accepted
- **cmd_apply** shows same full status before applying
- **get-haiggoh plan** no longer silently returns 'Nothing to do' - always shows full status

### Changed
- get-haiggoh plan no longer silently returns 'Nothing to do' - always shows full status
- cmd_apply shows same full status before applying

## [0.8.1] - 2026-10-04

### Fixed — Performance regression in `plan`/`apply`

- `get-haiggoh plan` and `apply` were fetching remote plugin versions **sequentially** (one HTTP request at a time) instead of in parallel. With 14 installed plugins this caused ~10s latency per call.
- Changed `_compute()` in `bin/get-haiggoh.py` to use `ThreadPoolExecutor` (max 8 workers), matching the pattern already used in `hooks/check-installed.py:_fetch_remote_versions`.
- `plan` now completes in ~0.25s instead of ~6-10s. The hook was already fast because it caches remote versions once/day.

## [0.8.0] - 2026-10-03

### Added — PATH shortcuts

- `get-haiggoh apply` (and the new `upgrade` alias) now puts every participating plugin's CLI
  on your shell PATH through version-independent shims in `~/.local/bin`. Plugins opt in with a
  `shortcuts` file at their root (one bare command name per line); get-haiggoh reads it from
  each installed plugin, so no plugin names are hardcoded here.
- `get-haiggoh shims [plan|apply] [--only ..] [--on-collision skip|overwrite|prefix]`. A bare
  `shims` is a dry run.
- A `get-haiggoh` command: no arguments opens the interactive menu, anything else goes to
  `get-haiggoh.py`. Without a terminal, a bare run exits 2 with a usage line instead of crashing.
- The SessionStart hook adds missing, non-colliding shortcuts and names them in its banner.

### Safety

- A name already taken by something that is not a haiggoh shim is **skipped and reported**;
  the report names the alternatives. `overwrite` records the old symlink target (or copies the
  old file) to `~/.local/state/get-haiggoh/shim-backups/` first, and replaces a symlink itself
  rather than writing through it. `prefix` installs `haiggoh-<name>`.
- A shim resolves the plugin from `installed_plugins.json` at run time, falling back to the
  highest numeric version directory, so plugin updates never break it.
- The hook never overwrites or prefixes. `GET_HAIGGOH_NO_SHIMS=1` disables shortcut creation in
  both `apply` and the hook.
- cost-tracker's own `install.sh` treats a haiggoh shim as a foreign file at
  `~/.local/bin/cost-tracker` and replaces it with its checkout link (after backing it up).
  Pick one mechanism per machine.

### Fixed

- `test_hook_never_shells_out_to_git_ls_remote` timed out at 10 s because the hook's daily
  version check made a real HTTP request. The test now skips it, and uses a fake `git` that
  records calls, since an absent `git` could never fail a hook that swallows exceptions.

## [0.7.0] - 2026-09-22

### Documented — the default-branch contract, and where dogfooding goes

`get-haiggoh` pulls every plugin from its repository's **default branch**, and its
outdated-detection reads the `version` in `.claude-plugin/plugin.json` at that branch's
HEAD. It cannot install from a feature branch. That was true before this release and is
now written down as the **contract** rather than left to be discovered: this is a
distribution tool, so what it fetches is defined to be what a consumer gets, and an update
reported from a branch only one person had pushed would describe a state nobody can reach.

The decision this release records is to **keep** that behaviour rather than teach the
catalog `ref`/`sha` pins. A marketplace plugin entry does support them, so this is a
choice, not a limitation. A pin lives in the published `marketplace.json` that every
consumer reads; it keeps resolving successfully after the branch stops mattering, and
removing it depends on someone remembering to. Pinning has one good use — holding
consumers at a known-good version after a bad release — which is deliberate, visible, and
has an obvious removal trigger. Using it to skip a merge trades a one-line merge for
silent, published, mutable state.

Two consequences now stated in both `README.md` and the skill, because both are invisible
from inside a branch:

- **Merging is part of shipping a plugin here.** A change is obtainable only once it is on
  the default branch with its version bumped.
- **A pushed-but-unmerged change makes `plan` correctly say "Nothing to do".** When an
  update is expected and the plan is empty, the likely cause is an unmerged branch, not a
  broken scan. The skill now says so, so that behaviour stops being read as a bug.

**Dogfooding does not require merging first — and the mechanics are now written down,
measured rather than inferred.** Merging *in order to test* makes the default branch the
place unverified work lands, so `README.md` and the skill now carry a step-by-step local
marketplace loop. Three findings drove the rewrite, each verified on a throwaway plugin and
marketplace on Claude Code 2.1.x (created, probed, then removed, with the plugin registries
diffed against a backup to confirm the machine was left unchanged):

1. **A marketplace directory is not the plugin checkout.** It is a separate directory holding
   `.claude-plugin/marketplace.json` whose entry points at the plugin by a `./` relative
   path. `marketplace add` aimed at a plugin repo does not work — a likely first attempt,
   and its failure is what sends people looking for workarounds.
2. **A relative-path source is COPIED into the version-keyed cache, not linked** (verified:
   different inodes). So a source edit does *not* appear in the installed copy, and neither
   `marketplace update` nor `plugin update` brings it over: `plugin update` compares versions
   and prints *"already at the latest version"* while leaving the stale copy in place. All
   three commands exit 0, so nothing reports that the edit did not land. Bumping the dev
   plugin's version does propagate (verified), and running the shipped script straight from
   the checkout is usually the faster loop.
3. **`mode: "link"` on a `command` source does load in place — but cannot be accepted from
   inside a Claude Code session.** The install refuses and directs you to a real terminal,
   because a marketplace-declared command needs human review. Worth knowing, not something
   an agent can set up unattended.

**Both documents now forbid editing `~/.claude/plugins/cache/` to test a change**, which is
the reflex that finding 2 provokes. Measured: a marker hand-written into the cache was gone
after the next `plugin update` — silently, no error. It is derived state, it cannot ship, and
a sandboxed session cannot write there at all (that refusal looks like a filesystem fault and
invites further workarounds). This is written as a prohibition with its reason attached,
because the behaviour it prevents has actually been observed in practice.

`apply` against the merged branch then answers the separate question *does it work the way a
consumer receives it*, through the real fetch and install path. Neither dogfood replaces the
other: only the second catches packaging-only failures.

### Tests

69 → 72. The three new cases pin the contract rather than restating the docs, and each was
mutation-tested: planting a `ref=` branch pin in `plugin_manifest_url` fails two of them
(plus two pre-existing URL tests), and breaking the version comparison fails the third.
One asserts the function's signature, so adding a ref parameter fails with a message
pointing at the docs that would need to change with it.

## [0.6.0] - 2026-09-20

### Fixed — sandbox cache denial detection + actionable hint

When running inside a sandboxed Claude Code session, `get-haiggoh apply` would fail silently with `Operation not permitted` / `permission denied` when trying to write to the plugin cache (`~/.claude/plugins/cache/`). This is a built-in Claude Code protection (`write.denyWithinAllow`), not a filesystem problem — the directory IS writable from an unsandboxed shell.

Added three functions to detect this specific failure mode and provide an actionable workaround:
- `_sandbox_denied()` — detects the characteristic error strings (`operation not permitted`, `permission denied`, `eperm`, `read-only file system`)
- `_cache_is_writable_but_denied()` — probes the cache directory to distinguish sandbox denial from genuine permission issues
- `_explain_if_sandboxed()` — prints a one-line hint: run the command OUTSIDE the sandbox by prefixing with `!` (e.g., `! python get-haiggoh.py apply`)

Integrated into `cmd_apply()` for both install and update failures. A remote session previously burned ~15 tool calls on read-only-filesystem/ACL/SIP theories before the user supplied the workaround; now the cause is named immediately.

## [Unreleased]

## [0.5.2] - 2026-09-16

### Fixed

- **The `0.5.1` mode fix did not actually ship.** `git update-index --chmod=+x` was run, but a later
  `git add -A` (staging the changelog in the same commit) re-read the file from the working tree,
  where the filesystem bit was still `644`, and silently reverted the staged mode. The commit landed,
  the release was cut, and the published tree was still `100644` — the version number said fixed while
  the artifact was unchanged.

  **The lesson, which generalises past this repo:** set the bit on the FILE (`chmod 755`), not only in
  the index. `git update-index --chmod` alone is undone by any subsequent `add` of that path. Verify
  with `git ls-files -s <path>` *after* staging everything else, and confirm the published result with
  `gh api "repos/OWNER/REPO/git/trees/HEAD?recursive=1"` rather than trusting the release.

## [0.5.1] - 2026-09-16

### Fixed

- **`bin/get-haiggoh.py` was committed non-executable (`100644`)**, so the bare `get-haiggoh.py plan`
  form the skill documents failed with `permission denied` on every install — while
  `bin/get-haiggoh-menu` beside it was correctly `100755`. The file has a `#!/usr/bin/env python3`
  shebang and Claude Code puts an enabled plugin's `bin/` on the Bash tool's `PATH`, so it is meant
  to be run directly. Mode changed to `100755`; no content change.

  The failure mode was quietly misleading: `permission denied` (not `command not found`) reads like a
  PATH-shadowing problem, so the obvious diagnosis is wrong. `which -a get-haiggoh.py` also reports
  `not found` in a login shell, because the plugin `bin/` directories are only on the *Bash tool's*
  PATH — which makes the file look absent rather than unexecutable.

## [0.5.0] - 2026-09-15

### Added
- Added `--help` support to `get-haiggoh.py` for proper usage information
- Added `get-haiggoh-menu` - a menu-driven interface for managing plugins
- Default action in menu is to install/update all plugins (press Enter or choose 2)
- Menu provides options to plan/apply all plugins or specific plugins (by name/category)

### Fixed
- Fixed `get-haiggoh.py` to show usage when called without valid arguments instead of exiting silently
- Maintained backward compatibility with existing usage patterns

### Documentation
- Updated README.md with comprehensive usage instructions for both direct and menu-driven interfaces
- Added examples for interactive menu usage