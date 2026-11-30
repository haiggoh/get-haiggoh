# get-haiggoh TUI: dim behind the run-report popup + any-key confirm + accordion row menu

> **For agentic workers:** REQUIRED SUB-SKILL: use superpowers:executing-plans. Standing user
> decision (2026-11-05, memory plans-execute-native): plans execute NATIVE — the session that
> wrote this plan implements every task itself, plus one final whole-branch review.

**Status:** completed
> **Lasting Plans:** when every task below is done, set the Status line to `completed` by running
> `lasting-plans complete "<this file>"` as the closing step.

**Goal:** In the get-haiggoh TUI, (A) while the run report popup (`RunReportScreen`) is up, the
main screen behind it is dimmed and ANY key dismisses the popup (not only Done/enter/escape);
(B) activating a row that has a menu expands an inline accordion submenu (install if not
installed, update if outdated, launch in this window = current default, start in a new
terminal) instead of directly opening the menu.

**Architecture:** All changes in `get_haiggoh_tui/`. (A) Textual 3.7.1 `ModalScreen` dims via a
translucent `background: $background 60%`, but `&:ansi { background: transparent }` and this app
runs `ansi_color=True` (app.py:104), so modals paint nothing — the dim must come from the screen
BELOW: `MainScreen` toggles a `dimmed` class on `ScreenSuspend`/`ScreenResume` (posted by App,
verified app.py:2473/2485/2678/2742/2753), styled in `theme.tcss`. Any-key dismiss = an `on_key`
override on `RunReportScreen` with a guard flag (no wildcard binding exists in Textual 3.7.1 —
verified). (B) `MainScreen` keeps `expanded: str | None`; `action_open` toggles it (calling
`app.menu_for(row)` once per expansion, result cached) and `rebuild_rows` inserts `sub:<name>:<key>`
options after the expanded row; selection of a `sub:` option collapses and dispatches.

**Tech Stack:** Python 3.15, Textual 3.7.1 pinned in the private venv
`~/.local/share/get-haiggoh/tui-venv` (tui-requirements.txt), pytest + Textual Pilot
(tests/tui/). Gate command (rtc-ship.json test_cmd):
`pytest -q -n auto tests -p no:cacheprovider && GET_HAIGGOH_REQUIRE_TEXTUAL=1 "$HOME/.local/share/get-haiggoh/tui-venv/bin/python" -m pytest -q -rs tests/tui -p no:cacheprovider`

**Spec:** user request 2026-11-30 (session transcript): "1) while the popup window reports about
the installation success, everything behind it should be dimmed … pressing any key should work
to confirm the popup, not only clicking on done. 2) instead of directly opening an apps menu by
clicking on its action item row, expand a harmonica style menu with options such as 'install' if
not installed yet, 'update' if an update is available, 'launch' in the same window (as currently
default) and 'start in a new terminal'." In-repo context: docs/menu-spec.md, screens.py docstrings.

## Global Constraints
- Work ONLY in worktree `~/ClaudeWorkspace/get-haiggoh/.wt/tui-dim-accordion`, branch
  `feat/tui-report-dim-accordion-menu` (created from main @ 42e15bf). The canonical checkout
  stays on `main`; never switch its branch. Stage by path, never `git add -A`.
- TDD per task: failing test first, watch it fail, implement, watch it pass, mutation-check
  (remove the new code → red), commit per task.
- TUI tests assert computed style / widget classes / screen stack (memory: TUI tests need
  visible geometry + real assertions — a no-crash pilot is not a test).
- Every run of the TUI suite uses the tui-venv python with GET_HAIGGOH_REQUIRE_TEXTUAL=1
  (zero skips allowed — a skipped pilot is a failed receipt).
- No new dependencies; stdlib + Textual only. No real subprocess in tests (inject fakes, as
  `make_app` already does: rows_loader, runner, menu_for, legacy_runner, installer_runner,
  suspend_fn; this plan adds `term_opener`).
- Version surfaces move together: `.claude-plugin/plugin.json`, CHANGELOG.md top entry,
  `portable/` regenerated via `scripts/build-portable.py` (tests/test_portable.py pins it).

## Authority matrix
- Allowed now: edits in the worktree, tests, commits (by path), push of the feature branch.
- Allowed per flipped free-session default (memory free-session-release-default-flipped,
  2026-11-30): the ship loop — merge to main, tag, release, plugin refresh, dogfood — via
  `bin/rtc-ship.sh` from the worktree. Confirm the depth WITH THE USER at plan approval
  (one question, asked once, up front): through release, or push-only.
- Prohibited: force-push, moving a published tag, editing the installed plugin cache
  (`~/.claude/plugins/cache/...`) — change the source repo only. No kills of proxy/inference
  ports. No secrets in receipts.

## Phase 0 (forced preflight, read-only, before any mutation)
Write three sentences connecting Phase 0 to the final outcome, then verify live:
1. Worktree `.wt/tui-dim-accordion` exists, clean, on `feat/tui-report-dim-accordion-menu`;
   canonical checkout still on `main` and untouched (`git -C ~/ClaudeWorkspace/get-haiggoh
   status --porcelain` shows only the pre-existing untracked `.claude/` and `.wt/`).
2. Baseline gate green on the branch: run the rtc-ship.json test_cmd above; record N passed /
   0 skipped.
3. Verify in the venv (textual 3.7.1): (a) whether `text-style` inherits to child widgets
   (grep Styles/`_inherit` in textual/css/styles.py) — decides whether one
   `Screen.dimmed { text-style: dim; }` rule suffices or per-widget rules are needed;
   (b) the exact handler names for `events.ScreenSuspend`/`ScreenResume`
   (Message.handler_name) — expected `on_screen_suspend` / `on_screen_resume` on MainScreen;
   (c) whether App-level priority bindings (app.py:3888, `_check_bindings(priority=True)`)
   see only the CURRENT screen's chain — decides whether MainScreen's priority up/down
   bindings swallow arrows while the report is open (contingency in Task 3).

## Review Focus (inputs most likely to bite)
1. "Any key" must include arrows/space/digits — priority-binding order (app.py:3888) can
   swallow keys before the modal sees them → Task 3 tests press up/down/x/1/space too.
2. Dim must be visible in BOTH terminal themes (ansi mode) — assert computed `text_style`
   on `#rows` plus the `dimmed` class, not just "no crash" → Task 2.
3. Expansion while a bulk run is live must stay inert (B5: enter is inert during a run) —
   sub-options must not be inserted / selected during a run → Task 4 test.
4. A `missing` row whose menu command does not resolve (`menu_for` kind "missing") gets ONLY
   install/update sub-options → Task 4 test.
5. "New terminal" argv quoting: a command with spaces/quotes must stay one shell word
   (`shlex.join`) → Task 4 test with `["echo", "a b'c"]`-style argv.

## Preflight notes (recorded 2026-11-30, session of plan author)

The three sentences: this preflight hands Task 5 a green baseline and verified Textual facts; the
final outcome is a shipped 0.13.0 whose dim/any-key/accordion behaviours are proven by
failing-then-green tests; the ship runs through release via rtc-ship (user authorised "full
/ship release", 2026-11-30 20:39 CET).

1. Branch positions (verified live): worktree `feat/tui-report-dim-accordion-menu`, 0 dirty;
   canonical checkout `main`.
2. Baseline gate on the branch (both halves of rtc-ship.json test_cmd):
   half 1 `pytest -q -n auto tests -p no:cacheprovider` → **369 passed, 4 skipped, EXIT1:0** —
   the 4 skips are `tests/tui/*` modules' `importorskip("textual")` under the non-venv pytest
   (pre-existing by design; half 2 runs them for real);
   half 2 `GET_HAIGGOH_REQUIRE_TEXTUAL=1 tui-venv python -m pytest -q -rs tests/tui` →
   **210 passed, 0 skipped, EXIT2:0**.
3. Textual facts (venv 3.7.1, verified live):
   (a) `Screen.dimmed { text-style: dim; }` DOES reach OptionList rendered option strips
   (probe: strip styles "bold dim …" after class toggle) even though children's
   `styles.text_style` reads `none` — tests must assert the class plus rendered output
   (`rich_style` / `render_line` strips), never `styles.text_style`;
   (b) handler names: `on_screen_suspend` / `on_screen_resume` (`events.*.handler_name` printout);
   (c) `App._check_bindings(key, priority=True)` walks `reversed(self.screen._binding_chain)` —
   the CURRENT screen's chain only — and the non-priority pass uses `_modal_binding_chain`
   (truncated at the last modal), so MainScreen's priority arrows cannot swallow keys while
   RunReportScreen is current; the `on_key` catch-all alone is sufficient (Task 3's
   priority-binding contingency is not needed).

## Tasks

### Task 1: Phase 0 preflight (read-only receipts)

**Files:** none modified.

- [ ] **Step 1:** Write the three connecting sentences into the plan file (a `## Preflight notes`
  section): this preflight hands Task 5 a green baseline and verified Textual facts; the final
  outcome is a shipped 0.13.0 whose dim/any-key/accordion behaviours are proven by failing-then-red
  tests. Record each receipt verbatim below the sentences.
- [ ] **Step 2:** Verify the worktree and branch:
  `git -C ~/ClaudeWorkspace/get-haiggoh/.wt/tui-dim-accordion status --porcelain` (expect:
  empty) and `git branch --show-current` (expect: `feat/tui-report-dim-accordion-menu`);
  `git -C ~/ClaudeWorkspace/get-haiggoh branch --show-current` (expect: `main`).
- [ ] **Step 3:** Baseline gate on the branch — run the rtc-ship.json `test_cmd` above from the
  worktree. Receipt: the found counts (N passed, 0 failed, 0 skipped in BOTH halves). If the
  baseline is red, STOP and report — do not build on a red gate.
- [ ] **Step 4:** Textual facts (read-only, venv
  `~/.local/share/get-haiggoh/tui-venv/lib/python3.15/site-packages/textual`):
  (a) whether `text_style` is an inherited style (`grep -n "text_style\|INHERIT" css/styles.py
  css/_style_properties.py` — if not inherited, Task 2 writes per-widget rules, one line changed);
  (b) the handler names for `events.ScreenSuspend`/`events.ScreenResume`
  (`python3 -c "from textual import events; print(events.ScreenSuspend.handler_name)"` under the
  venv python);
  (c) `App.on_event`'s priority check (app.py:3888): confirm whether
  `self._check_bindings(event.key, priority=True)` can see MainScreen's priority bindings while
  the report is the current screen (grep `_modal_binding_chain`, app.py:3734). Record answers
  in Preflight notes.

### Task 2: Feature A — dim the main screen behind the report popup

**Files:**
- Modify: `get_haiggoh_tui/screens.py` — `MainScreen` (suspend/resume handlers, near
  `on_mount`, line 143)
- Modify: `get_haiggoh_tui/theme.tcss` — the RunReportScreen block (lines 31-38)
- Test: `tests/tui/test_live_run.py` — update
  `test_report_is_a_small_overlay_with_menu_visible_behind` (line 232, read it fresh first) and
  add `test_report_open_dims_main_screen` next to it

**Interfaces:**
- Consumes: `scr.RunReportScreen` (screens.py:622), existing pilot helpers in
  `tests/tui/test_live_run.py` (a finished run leaves the report pushed)
- Produces: `MainScreen` gains handlers for ScreenSuspend/ScreenResume (exact names from
  Phase 0) that set/remove the CSS class `dimmed`; theme.tcss gains `Screen.dimmed` dim rules.
  Task 3 depends on nothing here; Task 4's collapse logic reuses `self.expanded` state only.

- [ ] **Step 1: Write the failing tests.** `test_report_open_dims_main_screen`: run a bulk op
  to completion (as tests around line 89 do), then assert `app.screen` is `RunReportScreen`,
  the MainScreen in `app.screen_stack` has class `dimmed`, and
  `main.query_one("#rows", OptionList).styles.text_style == "dim"` (or the computed value the
  Phase-0 inheritance answer dictates — per-widget assertion if inheritance is off). Then
  `await pilot.press("escape")` and assert the class is gone. In the updated line-232 test keep
  its overlay/menu-visible intent but add: `#report-box` is on screen AND the MainScreen behind
  it is dimmed.
- [ ] **Step 2:** Run `GET_HAIGGOH_REQUIRE_TEXTUAL=1 <tui-venv-python> -m pytest -q tests/tui/test_live_run.py`
  and watch BOTH tests FAIL (no `dimmed` class exists yet).
- [ ] **Step 3:** Implement: on `MainScreen`, the suspend handler does
  `self.set_class(True, "dimmed")` and the resume handler `self.set_class(False, "dimmed")`
  (collapse of `self.expanded` belongs to Task 4). In theme.tcss add
  `Screen.dimmed { text-style: dim; }` (plus per-widget rules if Phase 0 says text_style does
  not inherit) and update the RunReportScreen comment to say the dim now comes from the screen
  below (ANSI modals paint no dim of their own — ModalScreen `&:ansi { background: transparent }`,
  textual screen.py:1851-1857).
- [ ] **Step 4:** Re-run the file's tests — both green; zero skips.
- [ ] **Step 5: Mutation check.** Comment out the suspend handler; rerun — the dim test must go
  RED; restore; rerun green. Commit (by path):
  `git add get_haiggoh_tui/screens.py get_haiggoh_tui/theme.tcss tests/tui/test_live_run.py`
  `git commit -m "feat(tui): dim the main screen behind modal screens (report popup)"`

### Task 3: Feature A — any key dismisses the report popup

**Files:**
- Modify: `get_haiggoh_tui/screens.py` — `RunReportScreen` (lines 622-669)
- Test: `tests/tui/test_live_run.py` — add `test_report_any_key_dismisses` (fresh report per key)

**Interfaces:**
- Consumes: Task 2's dim (no dependency — either order works)
- Produces: `RunReportScreen` dismisses on any unhandled key, exactly once per keypress, no
  second pop. Task 4's `sub:` dispatch keeps its own guards.

- [ ] **Step 1: Write the failing test.** Parametrised over keys `"x", "1", " ", "a", "up",
  "down", "enter", "escape"`: for each, get a finished run (report pushed), press the key once,
  assert `isinstance(app.screen, scr.MainScreen)` and that no exception surfaced; assert the
  next keypress still works on MainScreen (no phantom screen, no double pop). One extra
  assertion: pressing a key does NOT move the highlighted row behind the popup
  (MainScreen's priority up/down bindings must not swallow the key while the report is current
  — if the Phase-0 answer says they can, add `Binding("up"/"down", "dismiss", priority=True)`
  to RunReportScreen's BINDINGS in Step 3 instead of relying on on_key).
- [ ] **Step 2:** Run the file — the non-enter/escape keys must FAIL (only Done/enter/escape
  dismiss today).
- [ ] **Step 3:** Implement on `RunReportScreen`: keep the existing BINDINGS; add
  `def on_key(self, event) -> None: self.action_dismiss()` guarded by a `self._dismissed` flag
  (bindings may have already fired for enter/escape; the flag makes every path dismiss exactly
  once). If Task-3 Step 1's row-movement assertion was violated, add the priority bindings from
  its note. Comment the catch-all in one line: `# any key confirms — Done/enter/escape already dismiss`.
- [ ] **Step 4:** Run the file — green, zero skips.
- [ ] **Step 5: Mutation check.** Remove the `on_key` override → the test goes RED (x/1/space/a
  keys no longer dismiss); restore; green. Commit:
  `git add get_haiggoh_tui/screens.py tests/tui/test_live_run.py`
  `git commit -m "feat(tui): any key dismisses the run report popup"`

### Task 4: Feature B — accordion submenu on a row with a menu

**Files:**
- Modify: `get_haiggoh_tui/screens.py` — `MainScreen` (`action_open` 355-385,
  `on_option_list_option_selected` 264-277, `rebuild_rows` 185-237, `_row_at` 239-248,
  `action_back` 286-291, `apply_mode` 178-183, `_hint` 134-141) + import `resolve_argv`
- Modify: `get_haiggoh_tui/app.py` — `__init__` (line 95-103): add `term_opener=None` param and
  `self.term_opener` default; add module-level `new_terminal_argv(argv: list[str]) -> list[str]`
  (osascript builder, see below)
- Test: `tests/tui/test_app_pilot.py` (uses `row()` line 29, `make_app()` line 75, `run()` 95)

**Interfaces:**
- Consumes: `menuspec.menu_for(row)` (kinds `spec|legacy|app|missing|none`, payload),
  `menuspec.resolve_argv(row, argv)`, `ItemMenuScreen` (screens.py:672), `app.run_op(op)`,
  `app.app_opener`, `app.suspend_fn`, Row.status (`inventory.py:22`)
- Produces: `MainScreen.expanded: str | None` + `self._expanded: tuple[str, str, object] | None`
  = (row_name, menu kind, menu payload). Sub-option ids: `sub:<row>:install|update|launch|newterm`.
  `new_terminal_argv(argv)` builds `["osascript", "-e", 'tell application "Terminal" to
  activate', "-e", 'tell application "Terminal" to do script "<escaped>"']` where `<escaped>`
  = `shlex.join(argv)` with `\` → `\\` and `"` → `\"`. Task 5 needs the final hint text.

**Behaviour contract (pinned by tests):**
1. Browse mode, enter/click on a row WITH a menu → expands (does NOT open directly). Enter on
   the already-expanded row → collapses. Esc in browse mode collapses. Only one row expanded
   at a time. Entering/leaving a mode clears `expanded` (`apply_mode`).
2. Sub-options offered, in this order: `install` iff `row.status == "missing"`; `update` iff
   `"outdated"`; `launch in this window` iff kind in (spec, app, legacy); `start in a new
   terminal` iff kind in (spec, legacy) — never for kind `app` (a .app is not a terminal
   command) and never for kind `missing`. If the list would be empty (e.g. current row whose
   command vanished), do NOT expand — keep today's `notify(payload, severity="warning")`.
3. No sub-options while a run is active (B5).
4. Selecting a `sub:` option collapses first, then dispatches:
   - `install`/`update`: `app.ticks = {name}; app.run_op(key)` (brew gate + report popup apply).
   - `launch`: kind `spec` → `push_screen(ItemMenuScreen(row, payload))`; kind `app` →
     `app.app_opener(list(payload))` with the existing OSError notify; kind `legacy` → the
     existing suspend+run block from current `action_open`, then restore the highlight.
   - `newterm`: `argv = resolve_argv(row, list(row.menu.get("argv") or []))`; None → notify
     warning; else `app.term_opener(argv)` with OSError → error notify.
5. `_row_at` maps `sub:<name>:<key>` to the parent row (info box follows the parent).
6. `_hint` browse line: `enter open` → `enter menu`.

- [ ] **Step 1: Write the failing tests** in `tests/tui/test_app_pilot.py` (fake rows with
  statuses current/outdated/missing, `menu={"argv": ["tool-x"]}` / `{"app": "SomeApp"}`,
  fake `menu_for`, spy `runner`, fake `term_opener` recorded in the app):
  `test_enter_expands_row_with_conditional_options` (outdated+spec row → update+launch+newterm,
  no install; missing row → install only; app row → launch only, no newterm),
  `test_second_row_expands_and_collapses_first`, `test_esc_collapses`,
  `test_sub_install_runs_that_row` (runner spy sees op `install` with that step),
  `test_sub_launch_spec_pushes_item_menu`, `test_sub_newterm_calls_term_opener`
  (term_opener got the resolved argv), `test_new_terminal_argv_escapes` (unit: argv with spaces
  and a quote → single `do script` arg, escaped), `test_no_sub_options_during_run`,
  `test_hint_mentions_menu`.
- [ ] **Step 2:** Run the file under the venv python — the new tests FAIL (enter opens directly
  today, no `sub:` ids exist).
- [ ] **Step 3:** Implement per the contract above. `action_open` becomes: row without menu →
  return; compute sub-option list; empty → old notify; else toggle `expanded`/`_expanded`,
  `rebuild_rows()`. `rebuild_rows` inserts the sub options right after the row's option (id
  `sub:<name>:<key>`, prompt `Text(f"   ▸ {label}")`). Selection handler gets the `sub:`
  branch before the existing ones. `new_terminal_argv` in app.py next to the `term_opener`
  default.
- [ ] **Step 4:** Run `tests/tui/test_app_pilot.py` then the whole `tests/tui` — green, zero
  skips (`-rs`).
- [ ] **Step 5: Mutation check.** Restore direct-open in `action_open` (skip expansion) → the
  expansion tests go RED; also delete the `newterm` branch → its test RED; restore both; green.
  Commit: `git add get_haiggoh_tui/screens.py get_haiggoh_tui/app.py tests/tui/test_app_pilot.py`
  `git commit -m "feat(tui): accordion row menu (install/update/launch/new terminal)"`

### Task 5: Version bump, portable rebuild, full gate, push

**Files:**
- Modify: `.claude-plugin/plugin.json` (0.12.2 → 0.13.0), `CHANGELOG.md` (new top entry:
  dim-behind-report + any-key dismiss + accordion row menu, one line each)
- Regenerate: `portable/` via `python3 scripts/build-portable.py` (tests/test_portable.py pins
  it — a bump without the rebuild is RED)
- Test: full gate

- [ ] **Step 1:** Bump the version in plugin.json, add the CHANGELOG entry, run
  `python3 scripts/build-portable.py`, commit the three by path.
- [ ] **Step 2:** Run the full rtc-ship.json `test_cmd` from the worktree. Receipt: both halves
  green, zero skips. Any red: fix forward in this branch, never skip.
- [ ] **Step 3:** Commit the gate receipt note into the plan's Preflight notes (append, do not
  rewrite), then `git push -u origin feat/tui-report-dim-accordion-menu`.
- [ ] **Step 4 (ship decision — the ONE human gate):** per the flipped free-session default
  (memory free-session-release-default-flipped, 2026-11-30) the ship loop is authorised:
  `bin/rtc-ship.sh .wt/tui-dim-accordion 0.13.0 "<title>"` from the CANONICAL checkout (it must
  be on main — it is), which merges --no-ff to main, pushes, tags v0.13.0, creates the GitHub
  release, refreshes the installed plugin, dogfoods, and verifies tag visibility
  (`get-haiggoh plan` must show 0.13.0). If the user answered push-only at approval, stop
  after Step 3 and say so in the handoff. Never hand-edit the plugin cache; if the refresh
  reports the old version, the cause is a missing bump, not the sandbox.

### Task 6: Final review and close

- [ ] **Step 1:** One fresh whole-branch review of the diff vs main (use the `code-review`
  skill on the branch; on this free lane an out-of-family dispatch is the cross-check — see
  Milestone QC): every finding either fixed in a new commit or recorded as a pre-existing
  waypoint with file:line+symptom (never silently fixed, never dropped).
- [ ] **Step 2:** Re-run the full gate after any fix commit.
- [ ] **Step 3:** Close the plan: set `**Status:** completed` by running
  `lasting-plans complete "<this file>"` as the closing step. Per plan-airtight EOL for repo
  plans, the completion lives on the shipped branch; do NOT leave an unmerged docs-only branch.

## Milestone QC (mandatory — CLAUDE.md playbook Playbook-milestone-qc-offload-test-proof)

- **M1 receipt (after Task 3):** out-of-family dispatch (Laguna S 2.1 local, poolside family,
  avoid_family=mistral) on the 145-line feature-A diff → VERDICT: CHANGES REQUESTED with 10
  findings; triage: #1 (suspend/resume are app-level) DISPROVEN by venv source
  (app.py:2473 posts ScreenSuspend to the screen) + the mutation-red test; #2 (stop() leaks to
  app bindings) DISPROVEN by the any-key test catching the exact leak ("x"→uninstall mode)
  before the fix and passing after; #4/#6 (dim may not reach rendered text) ANSWERED by
  adding a rendered-strip assertion (`render_line(0)` strips carry "dim") to the dim test;
  #5 comment wording fixed; #3/#7/#8/#9/#10 not applicable or speculative (single UI thread;
  test change was the deliberate contract change; bindings still work — tested). Receipts:
  TUI suite 212 passed/0 skipped EXIT:0 (after strip-assertion strengthening: same suite
  green), mutation red checks done in-task.
- **M2 receipt (after Task 4):** second out-of-family dispatch (local model ladder, poolside
  family after mistral avoid) on the 556-line accordion diff → VERDICT: CHANGES REQUESTED,
  5 findings, ALL triaged and addressed (commit 089adeb): (A) `sub:` id parsing broke on row
  names containing `:` — VALID, fixed with `rsplit(":", 1)` in `_run_sub`/`_row_at` + a
  colon-row-name test; (B) `action_open` lacked a run_active short-circuit — VALID, guard
  added (UI-path analysis: unreachable during a run, but the invariant is now local);
  (C) the during-run test never reached `action_open` — VALID, test rewritten to expand
  first and start the run FROM the accordion; (D) a dead row left the previous accordion
  open — VALID, fixed + test now asserts ALL sub ids, not the current row's; (E) stale
  `_expanded_payload` after a background row refresh — VALID in part, fixed by clearing
  `expanded`/`_expanded_payload` in `_apply_rows` (launch/newterm source-of-truth split left
  as is: cached kind vs live menu argv is intentional, a re-probe per rebuild would re-pay
  the 5 s spec probe). Receipts after fixes: TUI suite 223 passed/0 skipped EXIT:0, full
  suite 369 passed/4 pre-existing skips; strengthened tests watched RED before the fixes.

At each named milestone, run ONE out-of-family stateless dispatch (free lane, $0) reviewing the
diff so far — `python3 ~/.claude/plugins/cache/haiggoh/free-agents/0.67.2/bin/free-agent-tool.py`
with `{"prompt": ..., "files": [changed paths], "role": "validator", "avoid_family":
"mistralai"}` (confirm the family name at dispatch time per the dispatch-interface memory).
Attach the changed files; the dispatch cannot read disk. Every proposed mutation in the
plan was already RED-checked in its task's Step 5; the dispatch re-verifies from a different
model family. Delivery-shaped receipt per milestone: dispatch verdict + the test command +
its counts, pasted into Preflight notes.
- **M1** after Task 3 (Feature A complete: dim + any-key).
- **M2** after Task 4 (Feature B complete: accordion).
- **M3** after Task 5 (bump + gate green + pushed/shipped).

## Whole-branch review receipt (Task 6 Step 1, code-review fork on the branch tip)

Reviewer: `/code-review` fork (this session's model, 111k tokens, ran the suites itself:
232 passed/1 skipped in its ad-hoc selection). Verdict: no important bugs — the real ones
were already fixed in `089adeb`. Nits triaged:
- FIXED: `portable/PORTABLE-BUILD.json` `source_commit` pointed at the pre-bump tree —
  re-ran `scripts/build-portable.py` at HEAD (`971cc51`), provenance now matches content.
- FIXED: a failing osascript used to fail silently (`check=False`) — default `term_opener`
  now `check=True` and `_run_sub` catches `CalledProcessError` with an "osascript exited N"
  notice; pinned by `test_newterm_failure_notifies_not_silent`.
- ACCEPTED AS INTENDED: `on_key` stopping every key means ctrl+q dismisses the report
  instead of quitting — that IS the requested "any key confirms" behavior.
- PRE-EXISTING, NO ACTION: `tests/test_portable.py` skips under the bare tui-venv python
  (no pyyaml there) — but the real gate runs it in the pipx half where pyyaml exists, so
  the gate never sees that skip (verified: the 4 skips in half 1 are exactly the four
  TUI importorskips).

## Side-effect classification
- Tests: fully faked (rows_loader, runner, menu_for, legacy_runner, installer_runner,
  suspend_fn, term_opener) — no network, no real brew/claude/osascript, no writes outside
  tmp_path. The only real-subprocess path is the DEFAULT `term_opener` (osascript), which no
  test invokes; it is unit-tested via `new_terminal_argv` only (string assertion).
- `scripts/build-portable.py` writes only `portable/` inside the repo.
- rtc-ship (Task 5 Step 4, only if authorised): merges/pushes/tags/releases on GitHub and runs
  `claude plugin update` — network + publish side effects, inside the authorised ship depth.
- No process kills, no proxy ports, no credential files touched.

## Adversarial review (tempting shortcut → false success → harm → rule → receipt)
1. Wrong checkout: editing the canonical checkout (on main) instead of the worktree → silent
   no-ship / dirty main. Rule: every `git` command runs with `-C` on `.wt/tui-dim-accordion`;
   Task 1 Step 2 receipts both branch positions.
2. Green-but-inert pilot: asserting "no crash" instead of computed style → a dim that paints
   nothing still passes. Rule: Task 2 asserts the `dimmed` class AND `text_style == "dim"`;
   mutation step removes the handler and watches RED.
3. Any-key that misses arrows: relying on `on_key` alone while App-level priority bindings
   (app.py:3888) swallow up/down first → arrows don't dismiss, user says "any key doesn't
   work". Rule: Task 3 Step 1 presses up/down; Phase 0 records the binding-chain answer; the
   priority-binding contingency is in the step.
4. Double dismiss: binding fires AND on_key fires → second `dismiss()` pops one screen too
   many. Rule: `_dismissed` guard; test asserts `app.screen` is exactly MainScreen after one
   keypress.
5. Expansion during a run / 5 s probe in rebuild: calling `menu_for` per rebuild would re-probe
   (5 s spec probe) on every repaint → frozen UI. Rule: `menu_for` is called ONCE per expansion
   and cached in `self._expanded`; sub-options are skipped while `run_active`; tests cover both.
6. `sub:` id collision: a row literally named with a colon would break parsing. Rule: parse with
   `split(":", 2)` and take the row by exact name lookup; a row name containing `:` cannot match
   a real row in `app.rows`, and `_row_at` falls back to None. (Catalog names are
   kebab-case; parity tests pin that.)
7. AppleScript injection via new-terminal: unescaped quotes in the shell command. Rule:
   `shlex.join` + `\`/`"` escaping in `new_terminal_argv`; unit test with a quote-bearing argv.
8. Version-surface drift: bump in plugin.json without CHANGELOG/portable → tag gate and
   test_portable go RED. Rule: Task 5 Step 1 commits all three together.

## Final delivery questions (answer in the closing handoff)
- What is implemented vs only planned? Which receipts actually ran (commands + counts)?
- Is the user's work preserved (canonical checkout untouched — only pre-existing untracked
  `.claude/` and `.wt/`)? Did the run stop at the authorised boundary (push-only vs through
  release — state which and why)? Any blocker, named plainly?

