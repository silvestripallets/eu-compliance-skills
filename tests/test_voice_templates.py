"""The model and the synthetic example of outbound-voice.md, and the pre-commit check on real data.

Fictional data only. The model must pass its own filter; the example must pass the check from a clean checkout.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

import _voice_support as s
from _voice_support import codes

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "profile" / "outbound-voice.template.md"
EXAMPLE = ROOT / "examples" / "synthetic" / "outbound-voice.md"
REGISTER = ROOT / "examples" / "synthetic" / "outbound-voice.register.csv"
HEAD = ROOT / "examples" / "synthetic" / "outbound-voice.head.txt"
PRECOMMIT = ROOT / "core" / "scripts" / "precommit_check.py"


def cli(*args):
    return s.run_cli(*[str(a) for a in args])


def test_the_model_passes_its_own_filter_and_has_at_most_80_lines():
    raw = MODEL.read_bytes()
    assert raw.count(b"\n") <= 80
    res, text = s.vf.structure_results(raw)
    assert text is not None
    assert not [r for r in res if r.code.startswith("VOICE_BODY") or r.code in ("VOICE_ENCODING", "VOICE_LINE1", "VOICE_LENGTH", "VOICE_KEY", "VOICE_SCHEMA")], res
    # the only thing between the model and an approval is a person: it is a draft, with no approver yet
    assert codes(res) == {"VOICE_STATUS"}


def test_the_model_cannot_be_approved_as_it_stands(tmp_path):
    f = tmp_path / "v.md"
    f.write_bytes(MODEL.read_bytes())
    res, head = s.approve(f, tmp_path / "r.csv", lang="en")
    assert head is None and "VOICE_STATUS" in codes(res) and not (tmp_path / "r.csv").exists()


def test_the_model_says_that_it_is_tone_only_and_points_at_the_hard_rules():
    text = MODEL.read_text(encoding="utf-8")
    assert text.splitlines()[0] == s.vf.LINE1
    for needle in ("tone only", "release layer", "draft-gate", "profile.yaml"):
        assert needle in text, needle


@pytest.mark.parametrize("lang", ["en", "it"])
def test_the_synthetic_example_passes_with_the_recorded_head(lang):
    r = cli("check", EXAMPLE, "--register", REGISTER, "--lang", lang, "--head-file", HEAD, "--today", "2026-12-14")
    assert r.returncode == 0, r.stdout
    assert "PASS VOICE_CHECK" in r.stdout


def test_the_synthetic_example_expires_after_90_days():
    r = cli("check", EXAMPLE, "--register", REGISTER, "--lang", "en", "--head-file", HEAD, "--today", "2027-03-15")
    assert r.returncode == 1 and "FAIL VOICE_EXPIRED" in r.stdout


def test_the_synthetic_example_fails_without_its_head_and_for_another_language():
    r = cli("check", EXAMPLE, "--register", REGISTER, "--lang", "en", "--today", "2026-12-14")
    assert "FAIL VOICE_HEAD_UNCHECKED" in r.stdout
    r = cli("check", EXAMPLE, "--register", REGISTER, "--lang", "de", "--head-file", HEAD, "--today", "2026-12-14")
    assert "FAIL VOICE_LANG_BLOCK" in r.stdout


def test_the_synthetic_example_has_lf_and_no_bom():
    raw = EXAMPLE.read_bytes()
    assert b"\r" not in raw and not raw.startswith(b"\xef\xbb\xbf")


def test_the_synthetic_example_with_a_planted_address_is_refused(tmp_path):
    f = tmp_path / "v.md"
    f.write_bytes(EXAMPLE.read_bytes().replace(b"Closings: ", ("Closings: " + "x" + "@" + "example.org ").encode("utf-8")))
    r = cli("check", f, "--register", REGISTER, "--lang", "en", "--head-file", HEAD, "--today", "2026-12-14")
    assert "FAIL VOICE_BODY_EMAIL" in r.stdout and "FAIL VOICE_HASH" in r.stdout


# ---- the pre-commit check ------------------------------------------------------------
def run_precommit(*args):
    env = dict(os.environ, PYTHONUTF8="1")
    return subprocess.run([sys.executable, str(PRECOMMIT), *args], capture_output=True, text=True, encoding="utf-8", env=env)


def test_precommit_check_runs_when_pytest_cannot_be_imported():
    """A maintainer's python may have no working pytest. The hook must still scan, not crash."""
    code = ("import sys, runpy; sys.modules['pytest'] = None; sys.argv = [sys.argv[1], '--staged', '--root', sys.argv[2]];"
            "runpy.run_path(sys.argv[0], run_name='__main__')")
    env = dict(os.environ, PYTHONUTF8="1")
    r = subprocess.run([sys.executable, "-c", code, str(PRECOMMIT), str(ROOT)], capture_output=True, text=True,
                       encoding="utf-8", env=env)
    assert "Traceback" not in r.stderr, r.stderr
    assert "PRIVACY_STAGED" in r.stdout, r.stdout + r.stderr


def test_precommit_check_has_help_and_a_selftest_that_passes():
    assert run_precommit("--help").returncode == 0
    r = run_precommit("--selftest")
    assert r.returncode == 0, r.stdout + r.stderr
    assert not [ln for ln in r.stdout.splitlines() if ln.startswith("FAIL")]


def test_precommit_selftest_covers_staged_files_history_and_identities():
    out = run_precommit("--selftest").stdout
    for needle in ("staged file", "denylist", "earlier commit", "no-reply"):
        assert needle in out, needle


def test_the_git_hook_runs_the_check_on_the_staged_changes():
    text = (ROOT / "hooks" / "git" / "pre-commit").read_text(encoding="utf-8")
    assert text.startswith("#!/bin/sh\n") and "\r" not in text
    assert "precommit_check.py" in text and "--staged" in text and "--gitleaks" in text
    assert "git config core.hooksPath hooks/git" in text


def test_this_repository_history_has_only_noreply_identities():
    if not (ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    r = run_precommit("--history")
    assert "PRIVACY_HISTORY_IDENTITY" not in r.stdout, r.stdout


# ---------------------------------------------------------------- the documents say what the gate does not do
@pytest.mark.parametrize("doc", ["README.md", "docs/LIMITS.md"])
def test_docs_say_the_gate_checks_text_drafts_only(doc):
    text = (ROOT / doc).read_text(encoding="utf-8").lower()
    assert "outlook, gmail or an erp" in text
    assert "does not check attachments" in text or "nothing checks the attachments" in text


def test_italian_readme_says_it_too():
    text = (ROOT / "README.it.md").read_text(encoding="utf-8").lower()
    assert "allegati" in text and "outlook" in text


def test_readme_check_on_the_example_pins_the_date():
    """The example approval expires, so the quoted command must not depend on the clock."""
    lines = [ln for ln in (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
             if "check examples/synthetic" in ln]
    assert lines and all("--today" in ln for ln in lines)
