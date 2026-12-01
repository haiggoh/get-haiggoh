# Handoff: get-haiggoh 0.13.5 — CI gate on PRs + shipped-tree smoke test (Le Chonk successor)

## 1. Why this exists
The paid Opus session that built this work handed it to a free session on the user's request
(2026-12-01, `/free-agents:free-session-handover`). Nothing crashed. The branch had fallen behind
`main`: a concurrent session shipped **v0.13.4** (Terminal.app identity scrub) from main, so this
work was renumbered to **0.13.5** and `origin/main` was merged in (no rebase — the branch is public
on PR #4).

## 2. State (verified 2026-12-01 ~12:40 CET)
- Repo `~/ClaudeWorkspace/get-haiggoh`, **worktree** `~/ClaudeWorkspace/get-haiggoh/.wt/shipped-tree-ci`,
  branch `feat/shipped-tree-smoke-ci`, pushed, **PR #4** open (`haiggoh/get-haiggoh`).
- Commits on the branch (oldest first):
  - `686b2be` feat(ci): shipped-tree smoke test `tests/tui/test_shipped_tree.py` (git archive HEAD →
    start the TUI from there; planted negative = theme.tcss removed) + `.github/workflows/tests.yml`
    (runs `rtc-ship.json`'s `test_cmd` verbatim on PRs and pushes to main, macos-latest, py 3.15).
  - `476dcae` test: `tests/test_catalog_parity.py` no longer reads the private
    `~/.claude/plans/…approved-plugin-descriptions.json` (expected text = the catalog's own
    descriptions; 17/17 were identical).
  - `82d69b6` ci: CI checks out `haiggoh/claude-code-desktop-sync` at `v2.1.0` into `cds-src` and sets
    `CDS_SRC`, because the zero-skip TUI gate failed on `tests/tui/test_menuspec.py:168`'s skip.
    (This edit came from a concurrent session; verified correct before committing.)
  - `10e422f` merge origin/main; manifest + CHANGELOG top entry = **0.13.5**; main's released 0.13.4
    entry kept intact under it; `portable/` regenerated (`build-portable.py --check` ✓).
- Gate on the merged tree (local): part A `372 passed, 7 skipped` (the 7 = TUI files without
  textual, by design), part B `252 passed`, `EXIT:0`. `rtc-ship.sh --versions-only` ✓ (0.13.5).
- CI history on PR #4:
  1. run `46617815422` (first attempt): never ran — "The job was not acquired by Runner of type hosted"
     (GitHub macOS arm64 capacity). Re-run of the same id ran and failed on the private plans file
     → fixed by `476dcae`.
  2. run `46621270122` (`476dcae`): part A green (369 passed, 9 skipped), part B 251 passed + 1 skip
     (menuspec) → zero-skip gate red → fixed by `82d69b6`.
  3. **No CI result yet for head `10e422f`** — that is your first check.
- Open, NOT in scope: waypoint `get-haiggoh-is-codex-payload` (symlinked-HOME misclassification).
  Low-priority question: CI part A showed 9 skips vs 7 locally — with `CDS_SRC` now set, re-count;
  part A has no zero-skip rule, so it does not block.
- **Shipping depth: FULL loop** — merge, tag, GitHub release, refresh the installed plugin. The user
  chose "Smoke test + CI on PRs" for "shipped as 0.13.4" (now 0.13.5). Do not re-ask.

## 3. Goal (the user's words)
> "could a similar harness crash happen in a future real update and should we have a test to guard
> against it?" — then chose: **"Smoke test + CI on PRs"**.

## 4. Standing rules
1. Autonomous: decide and record instead of asking; stop only for forks that cannot be weighed.
2. Work only in the worktree above. Never switch the branch of `~/ClaudeWorkspace/get-haiggoh`
   (launchers resolve through it); run `rtc-ship.sh` FROM that canonical checkout's directory with the
   worktree path as its argument.
3. Commit milestones staged **by path** (never `git add -A`), with the running model's trailer (read
   memory `commit-attribution-by-model` first), and push. Shipping depth is decided: full loop (§2).
4. TDD every change; mutation-check each new guard; never weaken a test to get green.
5. Review each milestone with an independent dispatch (`~/ClaudeWorkspace/free-agents/bin/free-agent-tool.py`)
   and check every finding against the real code.
6. Resolve model/roster/tool facts when needed (e.g. rtc-ship = newest
   `~/.claude/plugins/cache/haiggoh/run-to-completion/*/bin/rtc-ship.sh` by version sort), never from memory.
7. Never run `remote-session.sh --stop`, never start another remote session, never kill anything on
   the proxy band (4141–4190).
8. Record progress in §6 of this doc at each milestone, in the same commit.
9. You ARE the successor this handoff launched — continue the work; never launch another session.
10. The branch is public (PR #4): bring `main` in by **merge**, never rebase + force-push.
11. Version tags are a shared namespace: right before shipping, `git ls-remote --tags origin 'v0.13*'`;
    if `v0.13.5` exists, take the next free patch version everywhere (manifest + CHANGELOG top entry +
    `build-portable.py`), commit, push, wait for CI again.
12. Waiting on CI = one `run_in_background` `gh run watch <id> -R haiggoh/get-haiggoh --exit-status`
    (note the `-R`); never a foreground sleep or a poll loop. Read a failure with
    `gh api repos/haiggoh/get-haiggoh/actions/jobs/<job>` + `--log-failed`; an EMPTY log with
    `steps: 0` means no runner was assigned (not a test failure).

## 5. Next action
1. Find the CI run for head `10e422f`:
   `gh run list -R haiggoh/get-haiggoh --branch feat/shipped-tree-smoke-ci --json databaseId,headSha,status`
   and watch it (rule 12). If "not acquired by Runner" twice in a row → change `runs-on` to
   `macos-15-intel` (comment why), commit, push, watch again. If red → fix (TDD), push, watch again.
2. When CI is green on the PR head: check the tag namespace (rule 11), then from
   `~/ClaudeWorkspace/get-haiggoh` run
   `<rtc-ship.sh> ~/ClaudeWorkspace/get-haiggoh/.wt/shipped-tree-ci 0.13.5 "Guard: the TUI must start from the committed tree; CI runs the gate on PRs"`
   in the background, redirected to a log ending with `SHIP_EXIT:$?`. (A successful ship REAPS this
   worktree — keep this doc's final progress line in the commit BEFORE shipping, then use `git -C`.)
3. Verify by outcome: `git ls-remote origin 'refs/tags/v0.13.5^{}' main` (same sha), `gh release view
   v0.13.5 -R haiggoh/get-haiggoh`, installed cache `~/.claude/plugins/cache/haiggoh/get-haiggoh/0.13.5/`
   contains `tests/tui/test_shipped_tree.py` and `.github/workflows/tests.yml`, and the push to `main`
   triggered a CI run (`gh run list -R haiggoh/get-haiggoh --branch main`) — watch it to green.
4. Dogfood from the installed copy: run its smoke test against itself:
   `cd ~/.claude/plugins/cache/haiggoh/get-haiggoh/0.13.5 && ~/.local/share/get-haiggoh/tui-venv/bin/python -m pytest -q tests/tui/test_shipped_tree.py -p no:cacheprovider`
   is NOT valid there (no git) — instead run it from the canonical checkout on `main` after the ship.
5. Report to the user: what shipped, CI status on PR #4 and on main, anything left open.

## 6. Progress log
- 2026-12-01 12:40 — handoff written by the Opus session at `10e422f` (merged, 0.13.5, gate green
  locally, CI for `10e422f` not yet run).
- 2026-12-01 ~14:05 CET — resumed in free session `9eb42395` (Le Chonk): successor pushed
  `6b2a9c2`, CI green on the PR head (run 46642554817). main has since shipped v0.13.5 (catalog
  release, tag taken), so merged origin/main here and renumbered this branch to **0.13.6**
  (manifest + CHANGELOG + portable/). Shipping via rtc-ship 1.7.11 after the local gate.
