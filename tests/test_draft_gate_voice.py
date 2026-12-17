"""draft_gate.py with --voice: the draft is refused when the voice file of its language is not approved.

The voice check is off unless --voice is given, so every existing use of the gate is unchanged. Fictional data.
"""
import subprocess
import sys

import pytest

import _voice_support as s
from _voice_support import APPROVER, approve, write_bytes, write_voice

GATE = s.SCRIPTS / "draft_gate.py"
DRAFT = """\
From: sender@example.com
To: buyer@example.org
Subject: Question about a delivery

Buongiorno,

could you confirm the delivery address?

Cordiali saluti,
Alex
"""


def gate(tmp_path, *args):
    draft = tmp_path / "draft.txt"
    write_bytes(draft, DRAFT.encode("utf-8"))
    r = subprocess.run([sys.executable, str(GATE), str(draft), "--today", "2026-12-14", *args],
                       capture_output=True, text=True, encoding="utf-8")
    return r


@pytest.fixture
def approved(tmp_path):
    f = write_voice(tmp_path / "outbound-voice.md", langs=("it", "de"))
    reg = tmp_path / "reg.csv"
    approve(f, reg, lang="it")
    _, head = approve(f, reg, lang="de", name=s.SECOND_APPROVER)
    return f, reg, head


def voice_args(f, reg, lang, head=None):
    a = ["--voice", str(f), "--voice-register", str(reg), "--voice-lang", lang]
    return a + (["--voice-head", head] if head else ["--voice-allow-unchecked-head"])


def test_the_gate_is_unchanged_without_the_voice_option(tmp_path):
    r = gate(tmp_path)
    assert r.returncode == 0 and "VOICE" not in r.stdout


def test_a_draft_in_an_approved_language_passes(tmp_path, approved):
    f, reg, head = approved
    r = gate(tmp_path, *voice_args(f, reg, "it", head))
    assert r.returncode == 0, r.stdout
    assert "PASS GATE_VOICE" in r.stdout


def test_a_language_without_an_approved_block_is_refused(tmp_path, approved):
    f, reg, head = approved
    r = gate(tmp_path, *voice_args(f, reg, "en", head))
    assert r.returncode == 1
    assert "FAIL GATE_VOICE_LANG_BLOCK" in r.stdout


def test_a_block_without_a_row_is_refused(tmp_path):
    f = write_voice(tmp_path / "outbound-voice.md", langs=("it", "de"))
    reg = tmp_path / "reg.csv"
    _, head = approve(f, reg, lang="it")
    r = gate(tmp_path, *voice_args(f, reg, "de", head))
    assert r.returncode == 1 and "FAIL GATE_VOICE_LANG_UNAPPROVED" in r.stdout


def test_a_file_edited_after_approval_is_refused(tmp_path, approved):
    f, reg, head = approved
    write_bytes(f, f.read_bytes().replace(b"Frasi brevi", b"Frasi lunghe"))
    r = gate(tmp_path, *voice_args(f, reg, "it", head))
    assert r.returncode == 1 and "FAIL GATE_VOICE_HASH" in r.stdout


def test_an_expired_file_is_refused(tmp_path, approved):
    f, reg, head = approved
    draft = tmp_path / "draft.txt"
    write_bytes(draft, DRAFT.encode("utf-8"))
    r = subprocess.run([sys.executable, str(GATE), str(draft), "--today", "2027-06-01", *voice_args(f, reg, "it", head)],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 1 and "FAIL GATE_VOICE_EXPIRED" in r.stdout


def test_a_wrong_recorded_head_is_refused(tmp_path, approved):
    f, reg, head = approved
    r = gate(tmp_path, *voice_args(f, reg, "it", "0" * 64))
    assert r.returncode == 1 and "FAIL GATE_VOICE_HEAD" in r.stdout


def test_without_a_recorded_head_the_gate_fails_closed(tmp_path, approved):
    f, reg, _ = approved
    r = gate(tmp_path, "--voice", str(f), "--voice-register", str(reg), "--voice-lang", "it")
    assert r.returncode == 1 and "FAIL GATE_VOICE_HEAD_UNCHECKED" in r.stdout


def test_voice_needs_its_register_and_language(tmp_path, approved):
    f, reg, _ = approved
    assert gate(tmp_path, "--voice", str(f)).returncode == 2
    assert gate(tmp_path, "--voice", str(f), "--voice-register", str(reg)).returncode == 2
    assert gate(tmp_path, "--voice-lang", "it").returncode == 2


def test_the_gate_does_not_guess_the_language(tmp_path, approved):
    """A draft written in German is not checked against the Italian block: the language is always given."""
    f, reg, head = approved
    r = gate(tmp_path, "--voice", str(f), "--voice-register", str(reg), "--voice-head", head)
    assert r.returncode == 2


def test_the_gate_has_no_voice_option_that_passes_a_draft_without_a_block(tmp_path, approved):
    f, reg, head = approved
    r = subprocess.run([sys.executable, str(GATE), "--help"], capture_output=True, text=True, encoding="utf-8")
    assert "--voice-lang" in r.stdout
    for word in ("--voice-fallback", "--voice-translate", "--voice-skip"):
        assert word not in r.stdout
