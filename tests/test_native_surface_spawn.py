#!/usr/bin/env python3
"""tests/test_native_surface_spawn.py — K9: get-haiggoh adopts the vendored TLS + spawn kits
(plan 2026-12-12-native-surface-spawning; binding contract: lib/spawn/CONTRACT.md).

RED-first. Every opener runs the REAL vendored kit under SPAWN_SINK into a tmp file — no
real window/tab/draft is opened; pretrust always runs against a tmp CLAUDE_CONFIG_DIR; and
every driver (osascript/open/hc/launchctl) is stubbed first on PATH so a real call lands in
a log and fails the test (test-the-spawn-seam rule). lib/spawn and lib/tls are never edited.

Run: pytest tests/test_native_surface_spawn.py -q
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SPAWN_SH = REPO / "lib" / "spawn" / "spawn.sh"
TLS_TRUST = REPO / "lib" / "tls" / "tls_trust.py"
OPENWIN = REPO / "bin" / "get-haiggoh-open-window.py"   # the .py entry; the extensionless one is main's sh door wrapper

# The same set bin/get-haiggoh-open-window scrubs: a cold-started Terminal.app keeps its
# parent's env and hands it to EVERY later window, so a Claude session's identity must never
# reach the opener (2026-12-01: windows silently ran with transcripts off).
IDENTITY = ("CLAUDE_CODE_CHILD_SESSION", "CLAUDE_CODE_SESSION_ID", "CLAUDE_PID", "CLAUDECODE",
            "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_MESSAGING_SOCKET", "CLAUDE_CODE_MESSAGING_TOKEN",
            "CLAUDE_CODE_SESSION_ATTENDED", "CLAUDE_CODE_CHILD_NOTES_DIR", "CLAUDE_PROJECT_DIR",
            "CLAUDE_ENV_FILE")   # must equal get_haiggoh_core.SESSION_IDENTITY_VARS (M2 QC 2026-12-14)


def sink_records(sink):
    if not sink.exists():
        return []
    return [json.loads(ln) for ln in sink.read_text().splitlines() if ln.strip()]


def driver_stubs(tmp_path):
    """Fake every driver the kit can reach first on PATH; a real call lands in the log."""
    d = tmp_path / "drivers"
    d.mkdir(exist_ok=True)
    log = tmp_path / "driver-calls.log"
    # no hc here: since spawn kit 1.19.0 an installed, answering hc means "open a Herdr tab", so
    # the default fence is "Herdr not installed"; Herdr cases pass their own SPAWN_HC_BIN stub
    for name in ("osascript", "open"):
        p = d / name
        p.write_text(f'#!/bin/sh\necho "{name} $*" >> "{log}"\nexit 0\n')
        p.chmod(0o755)
    lc = d / "launchctl"
    lc.write_text('#!/bin/sh\necho Aqua\n')  # a GUI session, deterministically
    lc.chmod(0o755)
    return d, log


HC_LIVE_LOG_ENV = ('#!/bin/sh\n'
                   'if [ "$1" = "get" ]; then\n'
                   '  env | cut -d= -f1 | sort > "$HC_ENV_LOG"\n'
                   '  printf \'%s\\n\' \'{"state":"live","labels":{"herdr.space":"spK9"}}\'\n'
                   '  exit 0\nfi\nexit 0\n')


def opener_env(tmp_path, sink):
    """Hermetic env for the window opener: tmp HOME + CLAUDE_CONFIG_DIR (pretrust must
    never write the real ~/.claude.json), the sink fence, no surface hints of its own."""
    env = {"PATH": "/usr/bin:/bin",
           "HOME": str(tmp_path / "home"),
           "TMPDIR": str(tmp_path / "tmp"),
           "CLAUDE_CONFIG_DIR": str(tmp_path / "cfg"),
           "SPAWN_SINK": str(sink),
           "SPAWN_NOTIFY": "0"}
    for d in ("home", "tmp", "cfg"):
        (tmp_path / d).mkdir(exist_ok=True)
    return env


def run_openwin(tmp_path, sink, env, cwd):
    drivers, dlog = driver_stubs(tmp_path)
    env["PATH"] = f"{drivers}:{env['PATH']}"
    if "SPAWN_HC_BIN" not in env:  # planted: a "no Herdr" run must not reach any real hc
        assert shutil.which("hc", path=env["PATH"]) is None, "an hc is reachable in a no-Herdr fence"
    r = subprocess.run([sys.executable, str(OPENWIN)], capture_output=True, text=True,
                       env=env, cwd=str(cwd), stdin=subprocess.DEVNULL, timeout=90)
    assert r.returncode == 0, r.stderr + r.stdout
    assert not dlog.exists(), "a real driver was called: " + dlog.read_text()
    return sink_records(sink)


# ---- 2a: get_haiggoh_core routes TLS trust through the vendored tls kit -----------------

def test_core_injects_through_vendored_tls_trust():
    import get_haiggoh_core as c
    # prove it is the VENDORED module (not a second copy), then count its inject() calls
    assert c._tls_trust is not None, "core could not load the vendored lib/tls/tls_trust.py"
    assert Path(c._tls_trust.__file__).resolve() == TLS_TRUST.resolve()
    calls = []
    real_inject = c._tls_trust.inject
    c._tls_trust.inject = lambda: calls.append(real_inject()) or True
    try:
        c._truststore_tried = False
        c._inject_truststore()
        c._inject_truststore()  # a second fetch must not re-patch ssl
        assert len(calls) == 1, f"inject() called {len(calls)} times, expected exactly once"
        c._truststore_tried = True
    finally:
        c._tls_trust.inject = real_inject


def test_core_tls_injection_fails_open_without_truststore():
    """No truststore package -> no exception, no ssl patch, no crash in a hook context."""
    import get_haiggoh_core as c
    if real_truststore_importable():
        pytest.skip("the truststore package is importable here — the missing-package branch"
                    " is covered by the venv runs that lack it")
    c._truststore_tried = False
    c._inject_truststore()  # must not raise
    c._truststore_tried = True


def real_truststore_importable():
    try:
        import truststore  # noqa: F401
        return True
    except ImportError:
        return False


def test_core_no_truststore_env_skips_injection(monkeypatch):
    import get_haiggoh_core as c
    calls = []
    monkeypatch.setattr(c._tls_trust, "inject", lambda: calls.append(1) or False)
    monkeypatch.setenv("GET_HAIGGOH_NO_TRUSTSTORE", "1")
    c._truststore_tried = False
    c._inject_truststore()
    assert calls == []


def test_corrupt_vendored_kit_file_returns_none_not_a_crash(monkeypatch, tmp_path):
    """Review 2026-12-14 (driver): the module contract (line 6) says a corrupt/missing
    kit file must never crash a SessionStart hook. Missing -> None already; a present
    but corrupt lib/tls/tls_trust.py raised out of exec_module at import time."""
    import get_haiggoh_core as c
    bad = tmp_path / "lib" / "tls" / "tls_trust.py"
    bad.parent.mkdir(parents=True)
    bad.write_text("def broken(:\n")

    class FakePath:
        def __init__(self, p):
            pass

        def resolve(self):
            return self

        @property
        def parent(self):
            return tmp_path

    monkeypatch.setattr(c, "Path", lambda p: FakePath(p))
    assert c._load_vendored_tls() is None, "a corrupt vendored kit must load as None, not raise"


def test_raising_kit_inject_still_fails_open(monkeypatch):
    """Review 2026-12-14 (driver): the base code swallowed inject_into_ssl()
    unconditionally; a raising vendored inject() must not propagate into the
    fetch/hook path either."""
    import get_haiggoh_core as c

    class Boom:
        def inject(self):
            raise RuntimeError("boom")

    monkeypatch.setattr(c, "_tls_trust", Boom())
    monkeypatch.setattr(c, "_truststore_tried", False)
    c._inject_truststore()  # must not raise


# ---- 2b: bin/get-haiggoh-open-window opens through the vendored spawn kit --------------

def _openwin_with_fake_kit(root, kit_text, kit_mode=0o755):
    """Run the open-window script from a copied tree so its KIT resolves to a fake kit."""
    import subprocess as sp
    root = Path(root)
    bindir = root / "bin"
    bindir.mkdir(parents=True)
    script = bindir / "get-haiggoh-open-window.py"
    script.write_text((REPO / "bin" / "get-haiggoh-open-window.py").read_text(encoding="utf-8"))
    kitdir = root / "lib" / "spawn"
    kitdir.mkdir(parents=True)
    kit = kitdir / "spawn.sh"
    kit.write_text(kit_text)
    kit.chmod(kit_mode)
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO) + os.pathsep + env.get("PYTHONPATH", "")
    return sp.run([sys.executable, str(script)], capture_output=True, text=True, env=env, timeout=30)


def test_open_window_decides_on_the_final_kit_line_not_the_first(tmp_path):
    """Final review 2026-12-14: the kit prints FELL_BACK announcement lines BEFORE the
    verdict — a window that opened after a fallback must not be reported as failed."""
    fell_back_ok = '#!/bin/sh\nprintf "FELL_BACK herdr terminal stale-terminal-id\\nSPAWNED terminal sink\\n"\n'
    r = _openwin_with_fake_kit(tmp_path / "ok", fell_back_ok)
    assert r.returncode == 0, r.stderr + r.stdout
    fell_back_fail = '#!/bin/sh\nprintf "FELL_BACK herdr terminal stale-terminal-id\\nFAILED no GUI session\\n"\nexit 1\n'
    r = _openwin_with_fake_kit(tmp_path / "fail", fell_back_fail)
    assert r.returncode == 1 and "spawn kit failed" in r.stderr, r.stderr + r.stdout


def test_open_window_non_executable_kit_is_one_reason_not_a_traceback(tmp_path):
    """Final review 2026-12-14: a kit that lost +x must print the one honest reason and exit 1,
    not dump a PermissionError traceback (the repo's door rule)."""
    r = _openwin_with_fake_kit(tmp_path / "noexec", "#!/bin/sh\nexit 0\n", kit_mode=0o644)
    assert r.returncode == 1
    assert "missing or not executable" in r.stderr, r.stderr
    assert "Traceback" not in r.stderr, r.stderr


def test_open_window_from_plain_env_spawns_terminal(tmp_path):
    sink = tmp_path / "sink.jsonl"
    env = opener_env(tmp_path, sink)
    env.update({k: "planted" for k in IDENTITY})  # scrub must remove them (checked in herdr test)
    spaces = tmp_path / "my cwd with spaces"
    spaces.mkdir()
    real = tmp_path / "real dir"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    # run from the SYMLINK spelling of a cwd with spaces: the kit must realpath it
    recs = run_openwin(tmp_path, sink, env, cwd=link)
    assert len(recs) == 1, recs
    assert recs[0]["surface"] == "terminal", recs[0]
    assert recs[0]["cwd"] == str(real), "cwd must be the realpath, not the symlink spelling"
    assert recs[0]["argv"][-1].endswith(os.path.join("bin", "get-haiggoh")), recs[0]["argv"]


def test_open_window_from_herdr_env_spawns_herdr_and_scrubs_identity(tmp_path):
    sink = tmp_path / "sink.jsonl"
    env = opener_env(tmp_path, sink)
    env.update({k: "planted" for k in IDENTITY})
    drivers, _ = driver_stubs(tmp_path)
    hc = drivers / "hc"
    hc_env_log = tmp_path / "hc-env-names.txt"
    hc.write_text(HC_LIVE_LOG_ENV)
    hc.chmod(0o755)
    env["PATH"] = f"{drivers}:{env['PATH']}"
    env["SPAWN_HC_BIN"] = str(hc)
    env["HC_TERMINAL_ID"] = "tab-1"
    env["HC_ENV_LOG"] = str(hc_env_log)
    spaces = tmp_path / "herdr cwd"
    spaces.mkdir()
    r = subprocess.run([sys.executable, str(OPENWIN)], capture_output=True, text=True,
                       env=env, cwd=str(spaces), stdin=subprocess.DEVNULL, timeout=90)
    assert r.returncode == 0, r.stderr + r.stdout
    recs = sink_records(sink)
    assert len(recs) == 1, recs
    assert recs[0]["surface"] == "herdr", recs[0]
    assert "hc run" in recs[0]["command"], recs[0]["command"]
    assert recs[0]["cwd"] == str(spaces.resolve()), "cwd must round-trip real-pathed"
    # the scrub reaches the kit's own children: hc (called by detect) saw no identity vars
    assert hc_env_log.exists(), "the hc stub never ran — the test exercised nothing"
    names = set(hc_env_log.read_text().split())
    assert not (set(IDENTITY) & names), f"session identity leaked to the kit: {set(IDENTITY) & names}"
    assert "HOME" in names and "PATH" in names, "the scrub must keep HOME/PATH"


# ---- 2g: the release gate for both kits ------------------------------------------------

def _rtc_root():
    r = os.environ.get("RTC_ROOT")
    if r:
        return Path(r)
    out = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--path-format=absolute",
                          "--git-common-dir"], capture_output=True, text=True)
    common = out.stdout.strip() if out.returncode == 0 else ""
    if common and Path(common).name == ".git":
        return Path(common).resolve().parents[1] / "run-to-completion"
    return None


def test_ship_gate_wires_both_kits():
    pf = (REPO / ".rtc" / "pre-flight.sh").read_text(encoding="utf-8")
    assert re.search(r"for .* in spawn tls", pf), "pre-flight must loop over both kits"
    assert "door-kit" in pf and "--against" in pf and "RTC_ROOT" in pf
    ship = json.loads((REPO / "rtc-ship.json").read_text(encoding="utf-8"))
    assert any("door-kit" in str(v) for k, v in ship.items() if k.startswith("_comment")), \
        "rtc-ship.json must document the door-kit gate"
    # M2 QC 2026-12-14: a missing kit manifest must FAIL, never skip (a gate that covers
    # nothing looks identical to a clean gate) — no skip-when-absent wrapper remains
    assert "[ -f lib/spawn/door-kit.json ] || [ -f lib/tls/door-kit.json ]" not in pf
    assert 'if [ ! -f "lib/$_kit/door-kit.json" ]' in pf


def test_ship_gate_propagates_a_failing_door_kit_rc(tmp_path):
    """M2 QC 2026-12-14: the gate must exit with door-kit's rc — a fake RTC_ROOT whose
    door-kit exits 3 makes a swallowed rc observable without touching the vendored kit."""
    import subprocess as sp
    binp = tmp_path / "bin"
    binp.mkdir()
    dk = binp / "door-kit"
    dk.write_text("#!/bin/sh\nexit 3\n")
    dk.chmod(0o755)
    env = dict(os.environ)
    env["RTC_ROOT"] = str(tmp_path)
    r = sp.run(["bash", str(REPO / ".rtc" / "pre-flight.sh")], cwd=str(REPO), env=env,
               capture_output=True, text=True, timeout=60)
    assert r.returncode == 3, f"gate must exit with door-kit's rc 3, got {r.returncode}: {r.stderr}"


def test_identity_set_matches_the_plan_wide_eleven_vars():
    import get_haiggoh_core as c
    assert set(IDENTITY) == set(c.SESSION_IDENTITY_VARS), \
        "the test tuple and the core set must be the same 11 vars (M2 QC 2026-12-14)"
    assert "CLAUDE_ENV_FILE" in c.SESSION_IDENTITY_VARS


def test_door_kit_check_clean_against_rtc_source():
    root = _rtc_root()
    dk = root / "bin" / "door-kit" if root else None
    if dk is None or not dk.is_file():
        pytest.skip("run-to-completion source not found (RTC_ROOT unset, no sibling checkout)")
    for kit in ("spawn", "tls"):
        r = subprocess.run([str(dk), "check", "--kit", kit, "--against", str(root), "."],
                           cwd=str(REPO), capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, f"{kit}: rc={r.returncode} {r.stdout}{r.stderr}"


def test_portable_package_carries_both_kits():
    assert (REPO / "portable" / "lib" / "spawn" / "spawn.sh").is_file()
    assert (REPO / "portable" / "lib" / "tls" / "tls_trust.py").is_file()
    r = subprocess.run([sys.executable, str(REPO / "scripts" / "build-portable.py"), "--check"],
                       cwd=str(REPO), capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr