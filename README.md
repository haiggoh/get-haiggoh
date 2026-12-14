# 👨🏻‍💻 get-haiggoh

**The front door to every haiggoh plugin for Claude Code.** One menu to browse them, install
the ones you want and keep them all up to date.

## Get started

Three steps, all typed **inside Claude Code**:

**1. Add the haiggoh marketplace**

```
/plugin marketplace add haiggoh/get-haiggoh
```

**2. Install get-haiggoh**

```
/plugin install get-haiggoh@haiggoh
/reload-plugins
```

**3. Open the menu**

```
/get-haiggoh
```

The menu opens in its own Terminal window. Every haiggoh plugin is listed there with what you
have installed and what is available.

That's all you need. Everything below is optional.

## Using the menu

| Key | What it does |
|---|---|
| `↑` `↓` | move between plugins (the box at the bottom explains the highlighted one) |
| `space` | tick or untick a plugin |
| `i` / `u` / `x` | install / update / uninstall the ticked plugins |
| `a` / `n` | tick all / untick all |
| `enter` | open the highlighted plugin's own menu |
| `q` | quit |

Besides the plugins, the menu also lists related haiggoh tools (transcript-distiller,
human-shell, mac-claude-migration, mac-iphone-backup-cloudsync, motion-pipeline — brew formula
`haiggoh/tap/motion-pipeline`, runnable from the menu via `motion-pipeline`).

You can also just ask Claude: *"update all my haiggoh plugins"* shows you what would change and
asks before it installs anything.

## From your own terminal

Once get-haiggoh is installed it puts a `get-haiggoh` command on your PATH (see
[PATH shortcuts](#path-shortcuts)), so the same tool works outside Claude Code:

```bash
get-haiggoh                              # open the menu
get-haiggoh plan                         # show what would be installed or updated (changes nothing)
get-haiggoh apply                        # install / update everything
get-haiggoh apply --only waypoints,video-use   # just these plugins
get-haiggoh apply --category utility     # just one category
get-haiggoh --help                       # every command and option
```

If the menu can't start (for example no usable Python yet), `get-haiggoh` falls back to a plain
numbered menu: press Enter to install/update everything. `get-haiggoh-tui --check` tells you why
the full menu is unavailable without changing anything, and `get-haiggoh-tui --plain` (or
`bin/get-haiggoh-menu`) opens the plain menu on purpose.

## PATH shortcuts

After `get-haiggoh apply` (or its alias `get-haiggoh upgrade`), plugin CLIs such as `waypoints`
are available by bare name in your own shell. `get-haiggoh` with no arguments opens the menu.

A plugin opts in by shipping a `shortcuts` file at its root, one command per line (`#` comments
allowed); each command must exist as an executable in that plugin's `bin/`. get-haiggoh writes a
small launcher for each into `~/.local/bin`. The launcher looks up the installed plugin version
each time it runs, so plugin updates never break it.

Stock macOS does not put `~/.local/bin` on PATH. When it is missing, `apply` and the
SessionStart hook add one labelled block to your login shell's startup file (`~/.zprofile` for
zsh, the first existing of `.bash_profile`/`.bash_login`/`.profile` for bash), back the file up
first, and tell you; open a new terminal afterwards. `get-haiggoh shims path` shows the state,
`get-haiggoh shims path --undo` removes the block, and `GET_HAIGGOH_NO_PATH_EDIT=1` turns it off.

The TUI needs Python >= 3.10 for its private venv. It uses one you already have (Homebrew's
counts); otherwise it downloads a pinned, checksum-verified `uv` into
`~/.local/share/get-haiggoh/tools`, which fetches a standalone Python into your home
directory. No Homebrew and no administrator rights are needed.

```bash
get-haiggoh shims                              # dry run: what would be created
get-haiggoh shims apply                        # create them (apply/upgrade also do this)
get-haiggoh shims apply --on-collision=prefix  # taken names become haiggoh-<name>
```

If a name is already taken by something that is not a haiggoh shim, the default is to **skip and
report** it. `--on-collision=overwrite` replaces it after recording the old symlink target (or a
copy of the old file) in `~/.local/state/get-haiggoh/shim-backups/`. To undo an overwritten link:

```bash
ln -sfn "$(cat ~/.local/state/get-haiggoh/shim-backups/<name>.<stamp>.link)" ~/.local/bin/<name>
```

The SessionStart hook also adds missing shortcuts, but only ones that collide with nothing.
Environment: `GET_HAIGGOH_NO_SHIMS=1` disables shortcut creation; `GET_HAIGGOH_SHIM_DIR` and
`GET_HAIGGOH_SHIM_BACKUP_DIR` move the two directories (`get-haiggoh --help` lists all).

---

# Reference

*You don't need anything below to use get-haiggoh. It covers troubleshooting and notes for
people who build haiggoh plugins.*

## Verifying versions on restrictive networks

`plan`, `apply` and the SessionStart hook compare each installed plugin against the version its
repo publishes at HEAD. Some networks (corporate proxies) re-sign HTTPS in a way Python's TLS
rejects while `curl` accepts it, so every fetch tries Python first and then the system `curl`;
the optional `truststore` package is used too when it is installed. When a version still cannot
be fetched, the plugin is listed as **`(unverified)`** with a `⚠ CANNOT VERIFY` diagnosis, never
as `(current)`, and `plan`/`apply` exit **1**. The hook names such plugins in its banner and
retries next session instead of caching a blind day.

## What it pulls: the default branch, on purpose

`get-haiggoh` resolves every plugin from its repository's **default branch**, and its
own outdated-detection reads the `version` in `.claude-plugin/plugin.json` at that
branch's HEAD. It cannot install from a feature branch, and that is the contract rather
than a missing feature: this is a *distribution* tool, so what it fetches is defined to
be what any consumer gets. A plan that reported an update available from a branch only
you had pushed would be describing a state nobody else could reach.

Two consequences worth stating, because both are invisible from inside a branch:

- **A pushed branch is not obtainable, so `plan` will not see it.** If you shipped a
  change and `plan` says "Nothing to do", the likely reason is that the change has not
  been merged — not that the scan failed. Merging is therefore a required step of
  shipping any plugin in this marketplace, not an optional tidy-up afterwards.
- **A same-version push is deliberately not reported either.** The install path is keyed
  on the version (`~/.claude/plugins/cache/<owner>/<name>/<version>/`), so an update that
  does not bump `plugin.json` has nowhere new to land.

### Dogfooding before you merge

Merging *in order to test* is the wrong way round — it makes the default branch the place
unverified work lands. But the local-marketplace route has a trap that costs more time than
the merge would, so the mechanics matter. **All of the following was measured on Claude Code
2.1.x, not inferred from the docs.**

**Never edit the installed copy under `~/.claude/plugins/cache/`.** It is a *copy*, not a
link to your checkout (verified: different inodes), and a hand-edit there is silently
discarded by the next update — measured, the marker written into the cache was simply gone
after `claude plugin update`, with no error and no warning. It is also the one path a
sandboxed session cannot write to. If you find yourself reaching for `sed` inside the cache,
the loop below is what you actually wanted.

**Step 1 — a marketplace directory is not your plugin checkout.** You need a *separate*
directory containing `.claude-plugin/marketplace.json`, whose entry points at the plugin by
relative path. Pointing `marketplace add` at a plugin repo does not work. Lay it out like
this, once:

```
~/dev-marketplace/
  .claude-plugin/marketplace.json     <- the catalog
  my-plugin/                          <- a symlink to your real checkout
```

```bash
mkdir -p ~/dev-marketplace/.claude-plugin
ln -s ~/ClaudeWorkspace/my-plugin ~/dev-marketplace/my-plugin
cat > ~/dev-marketplace/.claude-plugin/marketplace.json <<'JSON'
{
  "name": "dev",
  "owner": { "name": "you" },
  "plugins": [
    { "name": "my-plugin", "source": "./my-plugin",
      "description": "Local dev copy, loaded from a working checkout." }
  ]
}
JSON
```

The source must start with `./` and resolves against the marketplace root, not against
`.claude-plugin/`.

**Step 2 — add it and install:**

```bash
claude plugin marketplace add ~/dev-marketplace
claude plugin install my-plugin@dev
```

**Step 3 — know how to make an edit take effect.** This is the part that wastes time.
A relative-path source is **copied into the version-keyed cache**, so a source edit does
*not* appear in the installed copy on its own, and neither `marketplace update` nor
`plugin update` will bring it over: `plugin update` compares versions and reports *"already
at the latest version"* while leaving the stale copy in place. All three commands exit 0, so
nothing tells you the edit did not land.

Two ways forward, and it is worth choosing deliberately:

- **Bump the dev plugin's `version` for each round you need to see installed**, then
  `claude plugin marketplace update dev && claude plugin update my-plugin@dev`. Verified to
  propagate. Clunky, but it works unattended and from inside a Claude Code session.
- **Test the behaviour directly instead of through an install**, where the change is in a
  script or library the plugin ships — run it from the checkout. Usually the fastest loop,
  and for a hook or CLI it exercises the same code the installed copy would.

A `command` source with `mode: "link"` *does* load the directory in place without copying,
which would be the ideal dev loop — but **it cannot be accepted from inside a Claude Code
session**: the install refuses and tells you to run it from your own terminal, because a
marketplace-declared command needs a human to review it. Useful to know, not something an
agent can set up on its own.

**Step 4 — clean up**, so a dev marketplace does not linger and shadow the real one:

```bash
claude plugin uninstall my-plugin@dev
claude plugin marketplace remove dev
```

Then merge, and use `get-haiggoh apply` for the question only the published branch can
answer: does it work the way a consumer actually receives it, through the real fetch and
install path.

### Why entries are not pinned with `ref`

A marketplace plugin entry *can* carry `ref` (a branch or tag) or `sha`. The catalog here
deliberately does not use them for development. A pin lives in `marketplace.json`, which is
published and read by every consumer; it keeps resolving successfully long after the branch
stops being interesting, and removing it depends on someone remembering to. Pinning has one
good use — holding consumers at a known-good version after a bad release — which is a
deliberate, visible act with an obvious removal trigger. Reaching for it to avoid a merge
trades a one-line merge for silent, published, mutable state.

## Requirements and floor

Every door runs at the base floor of an untouched Mac (POSIX sh, bash 3.2, **no** Command
Line Tools — `/usr/bin/python3` is then only Apple's installer shim and is never executed):

| feature | needs | on the floor | root-free route |
|---|---|---|---|
| SessionStart hook (`hooks/check-installed.py` via `bin/gh-door --hook`) | Python ≥ 3.9, POSIX sh | no Python: ONE reason once per session on stdout, exit 0 (the session never breaks, never downloads); with Python: works | `xcode-select --install`, or run `get-haiggoh` once on a terminal to fetch a private Python via uv (~20 MB, no admin rights) |
| `get-haiggoh [plan|apply|shims|…]` (`bin/get-haiggoh` door → `bin/get-haiggoh-main.py` → `bin/get-haiggoh.py`) | Python ≥ 3.9, POSIX sh | no Python, no TTY: ONE reason on stderr, exit 1; on a TTY: offers the private-uv fetch once per session; with Python: full CLI | same as above |
| `get-haiggoh-menu` / `get-haiggoh-open-window` (doors → their `.py` entries) | Python ≥ 3.9, POSIX sh | same door contract | same as above |
| `get-haiggoh-tui` (door `--tui` → `bin/get-haiggoh-tui.py`) | Python ≥ 3.9 to start, ≥ 3.10 for the TUI venv, a terminal | no Python: ONE reason; non-TTY run: `needs terminal:` reason; on a TTY the private-venv bootstrap (pinned uv ~20 MB + pins) runs only after ONE confirmation per session (`--reask` resets it); `--help`/`--check` always work | CLT, or any Python ≥ 3.10, or the door's confirmed uv fetch (no admin rights) |
| generated PATH shims (`~/.local/bin/<cmd>`, from `get_haiggoh_shims.py`) | bash, ls, test — no python3 | resolve the installed plugin by a pure-sh cache scan and exec the plugin's door, which prints the reason above; plugin missing: `needs plugin:` reason — never CRASH 127 | `get-haiggoh apply` to install the plugin |

Full compatibility at the floor: **yes** — every door WORKs or prints ONE reason naming the
dependency and its root-free route (never SILENT, never CRASH). The vendored door kit
(`lib/door/`, checksum-pinned in `lib/door/door-kit.json`) makes the doors bash-3.2 / POSIX-sh
safe; `rtc-ship.json` declares `python_floor: "3.9"` and `shell_floor: "3.2"`, enforced by
`tests/test_doors.sh` (floor probes) and `tests/test_doors.py` (routing, reason paths,
never-downloads) at ship time.

## What's in this repo

- `bin/gh-door` — the shared floor door every entry routes through (`lib/door` kit)
- `bin/get-haiggoh` — the `get-haiggoh` command (sh door → `bin/get-haiggoh-main.py`)
- `bin/get-haiggoh-tui` — the full-screen menu (sh door → `bin/get-haiggoh-tui.py`; builds its
  own private Python environment on first run, after one confirmation on a terminal)
- `bin/get-haiggoh-menu` — the plain numbered menu it falls back to (sh door → `.py` entry)
- `bin/get-haiggoh.py` — the command-line engine behind all of them
- `.claude-plugin/marketplace.json` — the haiggoh marketplace catalog itself

The emoji-branding rules shared by the haiggoh plugins (credit moments, the marks table, the
never-brand list) live in [docs/branding.md](docs/branding.md).