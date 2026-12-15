#!/usr/bin/env python3
"""Door contracts for the floor rollout (Task 7): hooks.json routes through the gh-door
wrapper, and every door at a no-CLT base floor prints ONE reason (never SILENT, never a
download). Framework-free like tests/test_shortcuts.py; also pytest-collectable (each check
runs through an asserting test_ wrapper so a failing problem list fails BOTH ways).
Usage: python3 tests/test_doors.py
"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOOR = os.path.join(ROOT, "bin", "gh-door")
WRAPPERS = ["get-haiggoh", "get-haiggoh-menu", "get-haiggoh-open-window", "get-haiggoh-tui"]


def hooks_json_commands():
    with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
        doc = json.load(f)
    return [h["command"] for evs in doc["hooks"].values() for e in evs
            for h in e.get("hooks", [])]


def _no_python_env(home):
    """Worst spawner PATH: /usr/bin:/bin with DEVELOPER_DIR=/nonexistent makes
    /usr/bin/python3 fail (xcrun resolves DEVELOPER_DIR), which the door must detect
    instead of executing blindly; HOME is isolated so no private door-kit uv is found."""
    stub = os.path.join(home, "stub-bin")
    os.makedirs(stub, exist_ok=True)
    curl = os.path.join(stub, "curl")
    with open(curl, "w", encoding="utf-8") as f:
        f.write('#!/bin/sh\ntouch "$0.was-called"\n')
    os.chmod(curl, 0o755)
    env = {"PATH": stub + ":/usr/bin:/bin", "DEVELOPER_DIR": "/nonexistent",
           "HOME": home, "TMPDIR": home}
    return env, os.path.join(stub, "curl.was-called")


def _run(argv, env, stdin_text=None):
    return subprocess.run(argv, input=stdin_text, capture_output=True, text=True,
                          env=env, cwd=ROOT, timeout=60)


def _tokens(problems, text, where):
    # kit >= 1.17.5 words the token "needs python:" (lowercase, colon) — pin the
    # version-bearing dependency name, not the kit's exact token casing
    for needle in ("Python >= 3.9", "xcode-select --install"):
        if needle not in text:
            problems.append("%s must name the dependency and root-free route; missing %r "
                            "in %r" % (where, needle, text))


def check_hooks_json_routes_through_the_door():
    cmds = hooks_json_commands()
    if not cmds:
        return ["hooks.json registers no hook commands"]
    bad = [c for c in cmds if not c.startswith(
        'sh "${CLAUDE_PLUGIN_ROOT}/bin/gh-door" --hook hooks/check-installed.py')]
    if bad:
        return ["hooks.json commands must route through bin/gh-door --hook, got: %r" % bad]
    return []


def check_hook_door_reason_path():
    """Spawn seam (macOS): the exact hooks.json command under the worst spawner PATH —
    hook mode prints ONE reason on stdout, exit 0, and never downloads (Do-not 9)."""
    home = tempfile.mkdtemp()
    env, curl_flag = _no_python_env(home)
    cmd = hooks_json_commands()[0].replace("${CLAUDE_PLUGIN_ROOT}", ROOT)
    r = _run(["sh", "-c", cmd], env, stdin_text='{"session_id":"doors"}')
    problems = []
    if r.returncode != 0:
        problems.append("hook door rc=%d (must be 0); stderr=%r" % (r.returncode, r.stderr))
    lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
    if len(lines) != 1:
        problems.append("hook door must print exactly ONE reason line, got %d: %r"
                        % (len(lines), r.stdout))
    _tokens(problems, r.stdout, "hook door stdout")
    if os.path.exists(curl_flag):
        problems.append("the hook door must never download (curl stub was invoked)")
    return problems


def check_hook_door_reason_once_per_session():
    home = tempfile.mkdtemp()
    env, _ = _no_python_env(home)
    env["DOOR_SESSION"] = "doors-once-test"
    first = _run([DOOR, "--hook", "hooks/check-installed.py"], env,
                 stdin_text='{"session_id":"doors"}')
    second = _run([DOOR, "--hook", "hooks/check-installed.py"], env,
                  stdin_text='{"session_id":"doors"}')
    problems = []
    if first.returncode != 0 or not first.stdout.strip():
        problems.append("first hook run must print the reason once (rc=%d, out=%r)"
                        % (first.returncode, first.stdout))
    if second.returncode != 0 or second.stdout.strip():
        problems.append("second hook run in the same session must stay silent "
                        "(rc=%d, out=%r)" % (second.returncode, second.stdout))
    return problems


def check_cli_door_reason_path():
    """Every extensionless door (the four wrappers + the hook) at the floor without a TTY:
    ONE reason on stderr, exit 1; never a download attempt (Do-not 9)."""
    home = tempfile.mkdtemp()
    env, curl_flag = _no_python_env(home)
    problems = []
    for name in WRAPPERS:
        r = _run([os.path.join(ROOT, "bin", name), "--help"], env)
        if r.returncode != 1:
            problems.append("%s door rc=%d (must be 1 without an interpreter)"
                            % (name, r.returncode))
        _tokens(problems, r.stderr, "%s door stderr" % name)
        if r.stdout.strip():
            problems.append("%s door must not print to stdout on the reason path: %r"
                            % (name, r.stdout))
    if os.path.exists(curl_flag):
        problems.append("the cli doors must not download without a TTY yes")
    return problems


def check_door_execs_entry_when_python_present():
    """Happy path: with a Python on PATH the door finds it and door_execs the entry, which
    owns the parser — `--help` prints the CLI usage (pinned by test_portable too)."""
    r = _run([os.path.join(ROOT, "bin", "get-haiggoh"), "--help"], dict(os.environ))
    problems = []
    if r.returncode != 0:
        problems.append("door rc=%d with a python present; stderr=%r"
                        % (r.returncode, r.stderr))
    if "upgrade" not in r.stdout:
        problems.append("door must exec the real entry: --help usage missing (%r)"
                        % r.stdout[:200])
    return problems


def check_hook_mode_with_python_is_quiet():
    """The reason is ONLY for the missing-interpreter path: with a python present the hook
    door execs the entry, which stays silent when nothing is to report (its no-findings
    contract)."""
    home = tempfile.mkdtemp()
    env = dict(os.environ, HOME=home, TMPDIR=home)
    r = _run([DOOR, "--hook", "hooks/check-installed.py"], env,
             stdin_text='{"session_id":"doors","cwd":"%s"}' % home)
    problems = []
    if r.returncode != 0:
        problems.append("hook door rc=%d with a python present" % r.returncode)
    if r.stdout.strip():
        problems.append("hook door must stay quiet when nothing is to report: %r" % r.stdout)
    return problems


def check_broken_install_reasons():
    """A wrapper copy whose sibling gh-door (and the kit) is missing must print ONE reason
    (`needs door-kit:`, matching floor-sandbox's REASON regex), never the raw source crash."""
    home = tempfile.mkdtemp()
    broken = os.path.join(home, "broken")
    os.makedirs(broken)
    with open(os.path.join(ROOT, "bin", "get-haiggoh"), encoding="utf-8") as f:
        text = f.read()
    path = os.path.join(broken, "get-haiggoh")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    os.chmod(path, 0o755)
    r = _run([path, "--help"], dict(os.environ, HOME=home))
    problems = []
    if r.returncode != 1:
        problems.append("broken install rc=%d (must be 1)" % r.returncode)
    if "needs door-kit:" not in r.stderr:
        problems.append("broken install must print the needs door-kit: reason, got %r" % r.stderr)
    if "not found" in r.stderr:
        problems.append("broken install must not surface a raw shell lookup error: %r" % r.stderr)
    return problems


def check_wrapper_and_door_source_the_uv_library():
    # regression guard: door_need_uv lives in lib/door/door-uv.sh and is NOT defined by
    # door.sh — a door that forgets to source it breaks the private-uv route
    # ("door_need_uv: not found")
    for wrapper in ("bin/get-haiggoh", "bin/get-haiggoh-menu",
                    "bin/get-haiggoh-open-window", "bin/get-haiggoh-tui"):
        with open(os.path.join(ROOT, wrapper), encoding="utf-8") as f:
            if "gh-door" not in f.read():
                return ["%s must route through bin/gh-door" % wrapper]
    with open(DOOR, encoding="utf-8") as f:
        text = f.read()
    if "lib/door/door-uv.sh" not in text or "lib/door/door.sh" not in text:
        return ["gh-door must source both kit libraries"]
    r = _run(["sh", "-c",
              '. "$1/lib/door/door.sh"; . "$1/lib/door/door-uv.sh"; '
              'command -v door_need_uv >/dev/null && echo LOADED', "sh", ROOT],
             dict(os.environ))
    if r.returncode != 0 or "LOADED" not in r.stdout:
        return ["sourcing both kit libraries must define door_need_uv: %r"
                % (r.stdout + r.stderr)]
    return []


def check_shim_resolves_without_python3():
    """The generated PATH shim must resolve the plugin at the base floor (no python3 at all):
    a pure-sh cache scan (ls + test -x) — never a python3 call, never CRASH 127."""
    sys.path.insert(0, ROOT)
    import get_haiggoh_shims as s
    home = tempfile.mkdtemp()
    cache = os.path.join(home, "cache", "haiggoh", "get-haiggoh", "0.13.6", "bin")
    os.makedirs(cache)
    target = os.path.join(cache, "get-haiggoh")
    with open(target, "w", encoding="utf-8") as f:
        f.write('#!/bin/sh\necho RESOLVED\n')
    os.chmod(target, 0o755)
    stub = os.path.join(home, "stub-bin")
    os.makedirs(stub)
    for name in ("bash", "ls", "sh"):
        os.symlink(("/bin/bash" if name == "bash" else "/bin/" + name),
                    os.path.join(stub, name))
    shim = os.path.join(home, "shim")
    with open(shim, "w", encoding="utf-8") as f:
        f.write(s.render_shim("get-haiggoh", "get-haiggoh"))
    os.chmod(shim, 0o755)
    env = {"PATH": stub, "HOME": home, "TMPDIR": home,
           "GET_HAIGGOH_CACHE_DIR": os.path.join(home, "cache", "haiggoh")}
    r = _run([shim, "--help"], env)
    problems = []
    if r.returncode != 0 or "RESOLVED" not in r.stdout:
        problems.append("shim must resolve via the POSIX cache scan without python3 "
                        "(rc=%d, out=%r, err=%r)" % (r.returncode, r.stdout, r.stderr))
    return problems


def check_shim_never_runs_the_apple_python_shim():
    """The only python3 on PATH is the CLT-less /usr/bin/python3 (a stub xcode-select first
    on PATH fails -p, as on a base Mac): the shim must NOT execute it, and must still resolve
    the plugin by the pure-sh scan. Discriminator: a VALID record that would resolve to a
    different path — if the shim ran any python it would print FROM-RECORD instead of
    RESOLVED (scan path). (macOS-only: on Linux /usr/bin/python3 is a real interpreter.)"""
    sys.path.insert(0, ROOT)
    import get_haiggoh_shims as s
    home = tempfile.mkdtemp()
    stub = os.path.join(home, "stub-bin")
    os.makedirs(stub)
    with open(os.path.join(stub, "xcode-select"), "w", encoding="utf-8") as f:
        f.write('#!/bin/sh\nexit 1\n')         # no developer directory -> /usr/bin/python3 excluded
    os.chmod(os.path.join(stub, "xcode-select"), 0o755)
    os.symlink("/bin/ls", os.path.join(stub, "ls"))
    # the record fast path would resolve here if any python ran
    record_root = os.path.join(home, "record-install", "bin")
    os.makedirs(record_root)
    with open(os.path.join(record_root, "get-haiggoh"), "w", encoding="utf-8") as f:
        f.write('#!/bin/sh\necho FROM-RECORD\n')
    os.chmod(os.path.join(record_root, "get-haiggoh"), 0o755)
    record = os.path.join(home, "installed_plugins.json")
    with open(record, "w", encoding="utf-8") as f:
        json.dump({"plugins": {"get-haiggoh@haiggoh": [
            {"version": "0.13.6", "installPath": os.path.dirname(record_root)}]}}, f)
    # the POSIX scan would resolve here
    cache = os.path.join(home, "cache", "haiggoh", "get-haiggoh", "0.13.6", "bin")
    os.makedirs(cache)
    with open(os.path.join(cache, "get-haiggoh"), "w", encoding="utf-8") as f:
        f.write('#!/bin/sh\necho RESOLVED\n')
    os.chmod(os.path.join(cache, "get-haiggoh"), 0o755)
    shim = os.path.join(home, "shim")
    with open(shim, "w", encoding="utf-8") as f:
        f.write(s.render_shim("get-haiggoh", "get-haiggoh"))
    os.chmod(shim, 0o755)
    env = {"PATH": stub + ":/usr/bin:/bin", "HOME": home, "TMPDIR": home,
           "GET_HAIGGOH_INSTALLED_PLUGINS_FILE": record,
           "GET_HAIGGOH_CACHE_DIR": os.path.join(home, "cache", "haiggoh")}
    r = _run([shim, "--help"], env)
    problems = []
    if "RESOLVED" not in r.stdout:
        problems.append("shim must resolve via the POSIX cache scan (rc=%d, out=%r, err=%r)"
                        % (r.returncode, r.stdout, r.stderr))
    if "FROM-RECORD" in r.stdout:
        problems.append("the shim ran a python on the CLT-less machine (record fast path)")
    return problems


def check_shim_not_installed_reason():
    """No installed plugin: the shim's line must classify REASON (`needs plugin <name>:`),
    never a bare 127 the floor probe reads as CRASH."""
    sys.path.insert(0, ROOT)
    import get_haiggoh_shims as s
    home = tempfile.mkdtemp()
    stub = os.path.join(home, "stub-bin")
    os.makedirs(stub)
    for name in ("bash", "ls", "sh"):
        os.symlink(("/bin/bash" if name == "bash" else "/bin/" + name),
                    os.path.join(stub, name))
    shim = os.path.join(home, "shim")
    with open(shim, "w", encoding="utf-8") as f:
        f.write(s.render_shim("ghost", "ghost"))
    os.chmod(shim, 0o755)
    env = {"PATH": stub, "HOME": home, "TMPDIR": home,
           "GET_HAIGGOH_CACHE_DIR": os.path.join(home, "cache", "haiggoh")}
    r = _run([shim, "list"], env)
    problems = []
    if r.returncode != 127:
        problems.append("not-installed rc=%d (127 kept)" % r.returncode)
    if "needs plugin:" not in r.stderr or "ghost" not in r.stderr \
            or "get-haiggoh apply" not in r.stderr:
        problems.append("not-installed reason must name the plugin and the route: %r" % r.stderr)
    return problems


CHECKS = [
    ("hooks.json routes through gh-door --hook", check_hooks_json_routes_through_the_door),
    ("hook door reason path (no CLT, spawn seam)", check_hook_door_reason_path),
    ("hook door reason once per session", check_hook_door_reason_once_per_session),
    ("cli doors reason path (no CLT, no TTY)", check_cli_door_reason_path),
    ("door execs the entry when python is present", check_door_execs_entry_when_python_present),
    ("hook mode with python stays quiet", check_hook_mode_with_python_is_quiet),
    ("broken install reasons (needs door-kit:)", check_broken_install_reasons),
    ("wrapper and door source the uv library", check_wrapper_and_door_source_the_uv_library),
    ("shim resolves without python3", check_shim_resolves_without_python3),
    ("shim never runs the apple python shim", check_shim_never_runs_the_apple_python_shim),
    ("shim not-installed reason names the plugin", check_shim_not_installed_reason),
]

MACOS_ONLY = {"hook door reason path (no CLT, spawn seam)",
              "hook door reason once per session",
              "cli doors reason path (no CLT, no TTY)",
              "shim never runs the apple python shim"}


def main():
    failures = []
    for name, fn in CHECKS:
        if os.uname().sysname != "Darwin" and name in MACOS_ONLY:
            # the CLT-shim simulation is macOS-only; on Linux a real /usr/bin/python3 exists
            print("  SKIP: %s (the CLT-shim simulation is macOS-only)" % name)
            continue
        try:
            problems = fn()
        except Exception as exc:  # a check that cannot run is a failure, never a pass
            problems = ["%s: %s: %s" % (type(exc).__name__, exc,
                                      "".join(__import__("traceback").format_stack()[-2:-1]))]
        for p in problems:
            print("  FAIL: %s: %s" % (name, p))
        if not problems:
            print("  PASS: %s" % name)
        failures.extend(problems)
    return 1 if failures else 0


# --- pytest wrappers: a failing problem list must fail BOTH ways (never a silent return) ---
def _test_hooks_json_routes_through_the_door():
    assert not check_hooks_json_routes_through_the_door()
test_hooks_json_routes_through_the_door = _test_hooks_json_routes_through_the_door


def _test_hook_door_reason_path():
    if os.uname().sysname != "Darwin":
        return  # the CLT-shim simulation is macOS-only
    assert not check_hook_door_reason_path()
test_hook_door_reason_path = _test_hook_door_reason_path


def _test_hook_door_reason_once_per_session():
    assert not check_hook_door_reason_once_per_session()
test_hook_door_reason_once_per_session = _test_hook_door_reason_once_per_session


def _test_cli_door_reason_path():
    if os.uname().sysname != "Darwin":
        return  # the CLT-shim simulation is macOS-only
    assert not check_cli_door_reason_path()
test_cli_door_reason_path = _test_cli_door_reason_path


def _test_door_execs_entry_when_python_present():
    assert not check_door_execs_entry_when_python_present()
test_door_execs_entry_when_python_present = _test_door_execs_entry_when_python_present


def _test_hook_mode_with_python_is_quiet():
    assert not check_hook_mode_with_python_is_quiet()
test_hook_mode_with_python_is_quiet = _test_hook_mode_with_python_is_quiet


def _test_broken_install_reasons():
    assert not check_broken_install_reasons()
test_broken_install_reasons = _test_broken_install_reasons


def _test_wrapper_and_door_source_the_uv_library():
    assert not check_wrapper_and_door_source_the_uv_library()
test_wrapper_and_door_source_the_uv_library = _test_wrapper_and_door_source_the_uv_library


def _test_shim_resolves_without_python3():
    assert not check_shim_resolves_without_python3()
test_shim_resolves_without_python3 = _test_shim_resolves_without_python3


def _test_shim_never_runs_the_apple_python_shim():
    assert not check_shim_never_runs_the_apple_python_shim()
test_shim_never_runs_the_apple_python_shim = _test_shim_never_runs_the_apple_python_shim


def _test_shim_not_installed_reason():
    assert not check_shim_not_installed_reason()
test_shim_not_installed_reason = _test_shim_not_installed_reason


if __name__ == "__main__":
    sys.exit(main())