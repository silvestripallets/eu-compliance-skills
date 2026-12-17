"""outbound-voice.md: check and approve (phase 1 tests, written before the code, must fail first).

Fictional data only. Every check has a planted defect it must catch.
"""
import ast
import csv
import hashlib
from pathlib import Path

import pytest

import _voice_support as s
from _voice_support import APPROVER, TODAY, approve, check, codes, voice_text, write_bytes, write_voice

import register_append as ra  # noqa: E402  (path set by _voice_support)
import voice_file as vf  # noqa: E402

DAY = 24 * 3600


@pytest.fixture
def approved(tmp_path):
    """A voice file approved for 'it' on TODAY. Returns (file, register, head)."""
    f = write_voice(tmp_path / "outbound-voice.md")
    reg = tmp_path / "voice-register.csv"
    res, head = approve(f, reg)
    assert not codes(res), res
    return f, reg, head


def test_line1_is_the_exact_sentence_of_the_decision():
    assert vf.LINE1 == "Come questa azienda scrive le email in uscita. Solo tono, nessuna autorità."


def test_approved_file_passes(approved):
    f, reg, head = approved
    res = check(f, reg, expect_head=head, allow_unchecked_head=False)
    assert not codes(res), res
    assert any(r.level == "PASS" for r in res)


# ---- line 1 -------------------------------------------------------------
@pytest.mark.parametrize("line1", [
    "Come questa azienda scrive le email in uscita. Solo tono.",
    "Come questa azienda scrive le email in uscita. Solo tono, nessuna autorita'.",
    " " + vf.LINE1,
    vf.LINE1 + " ",
    "# " + vf.LINE1,
    "",
])
def test_changed_line_1_fails(tmp_path, approved, line1):
    f, reg, _ = approved
    write_voice(f, line1=line1)
    assert "VOICE_LINE1" in codes(check(f, reg))


def test_line_1_pushed_down_fails(tmp_path, approved):
    f, reg, _ = approved
    write_bytes(f, ("# Titolo\n" + voice_text()).encode("utf-8"))
    assert "VOICE_LINE1" in codes(check(f, reg))


# ---- encoding: checked on the raw bytes ----------------------------------
def test_bom_fails(tmp_path, approved):
    f, reg, _ = approved
    write_bytes(f, b"\xef\xbb\xbf" + voice_text().encode("utf-8"))
    assert "VOICE_ENCODING" in codes(check(f, reg))


def test_crlf_fails(tmp_path, approved):
    f, reg, _ = approved
    write_bytes(f, voice_text().replace("\n", "\r\n").encode("utf-8"))
    assert "VOICE_ENCODING" in codes(check(f, reg))


def test_lone_cr_fails(tmp_path, approved):
    f, reg, _ = approved
    write_bytes(f, voice_text().replace("\n", "\r").encode("utf-8"))
    assert "VOICE_ENCODING" in codes(check(f, reg))


def test_not_utf8_fails(tmp_path, approved):
    f, reg, _ = approved
    write_bytes(f, voice_text().encode("latin-1", errors="replace").replace(b"?", b"\xe0"))
    assert "VOICE_ENCODING" in codes(check(f, reg))


def test_missing_final_newline_fails(tmp_path, approved):
    f, reg, _ = approved
    write_bytes(f, voice_text().rstrip("\n").encode("utf-8"))
    assert "VOICE_ENCODING" in codes(check(f, reg))


def test_normalize_turns_bom_and_crlf_into_utf8_lf():
    raw = b"\xef\xbb\xbf" + "uno\r\ndue\rtre".encode("utf-8")
    assert vf.normalize(raw) == "uno\ndue\ntre\n".encode("utf-8")
    assert vf.normalize(vf.normalize(raw)) == vf.normalize(raw)


# ---- length and header -----------------------------------------------------
def _padded(n_lines):
    lines = s.voice_lines()
    while len(lines) < n_lines:
        lines.insert(len(lines) - 4, "- Una riga di tono in più.")
    return ("\n".join(lines) + "\n").encode("utf-8")


def test_80_lines_pass_and_81_fail(tmp_path):
    reg = tmp_path / "r.csv"
    f = tmp_path / "v.md"
    write_bytes(f, _padded(80))
    assert "VOICE_LENGTH" not in codes(check(f, reg))
    write_bytes(f, _padded(81))
    assert "VOICE_LENGTH" in codes(check(f, reg))


@pytest.mark.parametrize("key", ["knowledge_source: wiki", "visibility: public", "colour: blue"])
def test_unknown_header_keys_fail(tmp_path, key):
    f = write_voice(tmp_path / "v.md", header_extra=[key])
    assert "VOICE_KEY" in codes(check(f, tmp_path / "r.csv"))


def test_schema_version_must_be_1(tmp_path):
    for bad in ("schema_version: 2", "schema_version: one"):
        text = voice_text().replace("schema_version: 1", bad)
        f = tmp_path / "v.md"
        write_bytes(f, text.encode("utf-8"))
        assert "VOICE_SCHEMA" in codes(check(f, tmp_path / "r.csv")), bad
    write_bytes(tmp_path / "v.md", voice_text().replace("schema_version: 1\n", "").encode("utf-8"))
    assert "VOICE_SCHEMA" in codes(check(tmp_path / "v.md", tmp_path / "r.csv"))


def test_status_draft_fails_even_with_a_valid_row(tmp_path, approved):
    f, reg, _ = approved
    write_voice(f, status="draft")
    res = check(f, reg)
    assert "VOICE_STATUS" in codes(res)


def test_a_draft_cannot_be_approved(tmp_path):
    f = write_voice(tmp_path / "v.md", status="draft")
    before = f.read_bytes()
    reg = tmp_path / "r.csv"
    res, head = approve(f, reg)
    assert "VOICE_STATUS" in codes(res) and head is None
    assert not reg.exists() and f.read_bytes() == before


# ---- the register ------------------------------------------------------------
def test_missing_register_fails(tmp_path):
    f = write_voice(tmp_path / "v.md")
    assert "VOICE_REGISTER" in codes(check(f, tmp_path / "none.csv"))


def test_file_edited_after_approval_fails(tmp_path, approved):
    f, reg, _ = approved
    write_bytes(f, f.read_bytes().replace(b"Frasi brevi", b"Frasi lunghe"))
    assert "VOICE_HASH" in codes(check(f, reg))


def test_language_without_a_block_fails(tmp_path, approved):
    f, reg, _ = approved
    res = check(f, reg, lang="de")
    assert "VOICE_LANG_BLOCK" in codes(res)


def test_language_with_a_block_but_no_approved_row_fails(tmp_path):
    f = write_voice(tmp_path / "v.md", langs=("it", "de"))
    reg = tmp_path / "r.csv"
    res, _ = approve(f, reg, lang="it")
    assert not codes(res)
    assert not codes(check(f, reg, lang="it"))
    assert "VOICE_LANG_UNAPPROVED" in codes(check(f, reg, lang="de"))


def test_no_fallback_between_languages(tmp_path):
    f = write_voice(tmp_path / "v.md", langs=("it", "en"))
    reg = tmp_path / "r.csv"
    approve(f, reg, lang="it")
    res = check(f, reg, lang="en")
    assert "VOICE_LANG_UNAPPROVED" in codes(res)
    assert not any("translat" in r.message.lower() and r.level == "PASS" for r in res)


def test_invalid_language_code_is_refused(tmp_path):
    f = write_voice(tmp_path / "v.md")
    for bad in ("", "IT", "ita!", "../x"):
        assert "VOICE_LANG_BLOCK" in codes(check(f, tmp_path / "r.csv", lang=bad)) or \
            "VOICE_USAGE" in codes(check(f, tmp_path / "r.csv", lang=bad))


def test_approver_in_header_must_match_the_register(tmp_path, approved):
    f, reg, _ = approved
    write_voice(f, approved_by="Someone Else")
    res = check(f, reg)
    assert codes(res) & {"VOICE_APPROVER", "VOICE_HASH"}      # the header is part of the hash too
    assert "VOICE_APPROVER" in codes(check_with_forged_row(f, reg, "Someone Else", "Alex Example"))


def check_with_forged_row(f, reg, header_name, register_name):
    """A person re-signs under another name in the register while the header names someone else."""
    write_voice(f, approved_by=header_name)
    digest = vf.lang_digest(f.read_text(encoding="utf-8"), "it")
    ra.append_row(str(reg), ["2026-12-14", register_name, "it", digest, "2027-03-14"])
    return check(f, reg)


def test_an_approver_that_looks_like_an_agent_fails(tmp_path, approved):
    f, reg, _ = approved
    write_voice(f, approved_by="Claude Assistant")
    digest = vf.lang_digest(f.read_text(encoding="utf-8"), "it")
    ra.append_row(str(reg), ["2026-12-14", "Claude Assistant", "it", digest, "2027-03-14"])
    assert "VOICE_APPROVER_AGENT" in codes(check(f, reg))


def test_expiry_is_inclusive_and_then_fails(approved):
    f, reg, _ = approved
    last_day = TODAY.fromordinal(TODAY.toordinal() + 90)
    assert not codes(check(f, reg, today=last_day))
    res = check(f, reg, today=TODAY.fromordinal(TODAY.toordinal() + 91))
    assert "VOICE_EXPIRED" in codes(res)


def test_expiry_cannot_exceed_90_days(tmp_path):
    f = write_voice(tmp_path / "v.md")
    res, head = approve(f, tmp_path / "r.csv", expires_days=91)
    assert "VOICE_EXPIRES" in codes(res) and head is None and not (tmp_path / "r.csv").exists()
    res, head = approve(f, tmp_path / "r.csv", expires_days=30)
    assert not codes(res)
    rows = list(csv.reader((tmp_path / "r.csv").open(encoding="utf-8")))
    assert rows[-1][4] == "2027-01-13"


def test_a_row_written_by_hand_with_a_bad_hash_fails(tmp_path, approved):
    f, reg, _ = approved
    text = reg.read_text(encoding="utf-8")
    reg.write_text(text.replace(APPROVER, "Mallory Example"), encoding="utf-8", newline="")
    assert "VOICE_REGISTER" in codes(check(f, reg))


def test_a_row_with_a_sha_that_is_not_the_files_fails(tmp_path, approved):
    f, reg, _ = approved
    ra.append_row(str(reg), ["2026-12-14", APPROVER, "it", hashlib.sha256(b"other").hexdigest(), "2027-03-14"])
    assert "VOICE_HASH" in codes(check(f, reg))


def test_a_row_appended_by_the_agent_is_seen_by_the_recorded_head(tmp_path, approved):
    """The chain is valid after a re-computed append; only the head the person kept outside shows it."""
    f, reg, head = approved
    write_bytes(f, f.read_bytes().replace(b"Frasi brevi", b"Frasi brevissime"))
    digest = vf.lang_digest(f.read_text(encoding="utf-8"), "it")
    res = ra.append_row(str(reg), ["2026-12-14", APPROVER, "it", digest, "2027-03-14"])
    assert not any(r[0] == "FAIL" for r in res)
    assert not codes(check(f, reg))                                       # chain, hash and header all agree
    assert "VOICE_HEAD" in codes(check(f, reg, expect_head=head, allow_unchecked_head=False))


def test_without_a_recorded_head_the_check_fails_closed(approved):
    f, reg, head = approved
    res = check(f, reg, allow_unchecked_head=False)
    assert "VOICE_HEAD_UNCHECKED" in codes(res)
    res = check(f, reg)                                                    # explicit opt-out
    assert "VOICE_HEAD_UNCHECKED" in codes(res, "WARN") and not codes(res)


def test_head_of_a_removed_tail_row_fails(tmp_path):
    f = write_voice(tmp_path / "v.md", langs=("it", "en"))
    reg = tmp_path / "r.csv"
    approve(f, reg, lang="it")
    _, head2 = approve(f, reg, lang="en", name=s.SECOND_APPROVER)
    lines = reg.read_text(encoding="utf-8").splitlines(keepends=True)
    reg.write_text("".join(lines[:-1]), encoding="utf-8", newline="")
    res = check(f, reg, lang="it", expect_head=head2, allow_unchecked_head=False)
    assert "VOICE_HEAD" in codes(res)


# ---- several languages: what an approval covers ------------------------------
def test_approving_a_second_language_keeps_the_first_valid(tmp_path):
    f = write_voice(tmp_path / "v.md", langs=("it", "de"))
    reg = tmp_path / "r.csv"
    assert not codes(approve(f, reg, lang="it")[0])
    assert not codes(approve(f, reg, lang="de", name=s.SECOND_APPROVER)[0])
    assert not codes(check(f, reg, lang="it"))
    assert not codes(check(f, reg, lang="de"))


def test_editing_one_language_block_does_not_touch_the_others(tmp_path):
    f = write_voice(tmp_path / "v.md", langs=("it", "de"))
    reg = tmp_path / "r.csv"
    approve(f, reg, lang="it")
    approve(f, reg, lang="de", name=s.SECOND_APPROVER)
    write_bytes(f, f.read_bytes().replace("Guten Tag".encode(), "Hallo".encode()))
    assert not codes(check(f, reg, lang="it"))
    assert "VOICE_HASH" in codes(check(f, reg, lang="de"))


def test_editing_the_common_part_invalidates_every_language(tmp_path):
    f = write_voice(tmp_path / "v.md", langs=("it", "de"))
    reg = tmp_path / "r.csv"
    approve(f, reg, lang="it")
    approve(f, reg, lang="de", name=s.SECOND_APPROVER)
    write_bytes(f, f.read_bytes().replace(b"Una richiesta per messaggio", b"Due richieste per messaggio"))
    assert "VOICE_HASH" in codes(check(f, reg, lang="it"))
    assert "VOICE_HASH" in codes(check(f, reg, lang="de"))


def test_the_approver_of_each_language_is_only_in_the_register(tmp_path):
    f = write_voice(tmp_path / "v.md", langs=("it", "de"))
    reg = tmp_path / "r.csv"
    approve(f, reg, lang="it")
    approve(f, reg, lang="de", name=s.SECOND_APPROVER)
    assert s.SECOND_APPROVER not in f.read_text(encoding="utf-8")
    rows = list(csv.reader(reg.open(encoding="utf-8")))
    assert [r[1] for r in rows[1:]] == [APPROVER, s.SECOND_APPROVER]
    assert [r[2] for r in rows[1:]] == ["it", "de"]


def test_the_last_row_of_a_language_wins(tmp_path):
    f = write_voice(tmp_path / "v.md")
    reg = tmp_path / "r.csv"
    approve(f, reg)
    write_bytes(f, f.read_bytes().replace(b"Frasi brevi", b"Frasi chiare"))
    assert "VOICE_HASH" in codes(check(f, reg))
    res, head = approve(f, reg)                                  # the person approves again
    assert not codes(res)
    assert not codes(check(f, reg, expect_head=head, allow_unchecked_head=False))


# ---- approve -----------------------------------------------------------------
def test_approve_normalises_the_file_then_hashes_it(tmp_path):
    f = tmp_path / "v.md"
    write_bytes(f, b"\xef\xbb\xbf" + voice_text().replace("\n", "\r\n").encode("utf-8"))
    reg = tmp_path / "r.csv"
    res, head = approve(f, reg)
    assert not codes(res), res
    raw = f.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw
    assert not codes(check(f, reg, expect_head=head, allow_unchecked_head=False))


def test_approve_row_has_name_date_language_sha_and_the_previous_hash(tmp_path):
    f = write_voice(tmp_path / "v.md")
    reg = tmp_path / "r.csv"
    res, head = approve(f, reg)
    rows = list(csv.reader(reg.open(encoding="utf-8")))
    assert rows[0] == ["date", "approved_by", "lang", "voice_sha256", "expires", "prev_hash", "row_hash"]
    date_, name, lang, sha, expires, prev, row_hash = rows[1]
    assert (date_, name, lang) == ("2026-12-14", APPROVER, "it")
    assert sha == vf.lang_digest(f.read_text(encoding="utf-8"), "it")
    assert expires == "2027-03-14" and prev == "0" * 64 and row_hash == head
    approve(f, reg, lang="it")
    rows = list(csv.reader(reg.open(encoding="utf-8")))
    assert rows[2][5] == rows[1][6]


def test_approve_refuses_an_agent_name_and_writes_nothing(tmp_path):
    f = write_voice(tmp_path / "v.md", approved_by="Claude Assistant")
    res, head = approve(f, tmp_path / "r.csv", name="Claude Assistant")
    assert "VOICE_APPROVER_AGENT" in codes(res) and head is None
    assert not (tmp_path / "r.csv").exists()


def test_approve_of_the_default_language_needs_the_name_in_the_header(tmp_path):
    f = write_voice(tmp_path / "v.md", approved_by="Someone Else")
    res, head = approve(f, tmp_path / "r.csv", name=APPROVER)
    assert "VOICE_APPROVER" in codes(res) and head is None and not (tmp_path / "r.csv").exists()


def test_approve_refuses_a_missing_language_block(tmp_path):
    f = write_voice(tmp_path / "v.md")
    res, head = approve(f, tmp_path / "r.csv", lang="de")
    assert "VOICE_LANG_BLOCK" in codes(res) and head is None and not (tmp_path / "r.csv").exists()


def test_approve_refuses_a_changed_line_1_and_leaves_the_file_untouched(tmp_path):
    f = tmp_path / "v.md"
    raw = voice_text(line1="Come scriviamo. Tutto.").replace("\n", "\r\n").encode("utf-8")
    write_bytes(f, raw)
    res, head = approve(f, tmp_path / "r.csv")
    assert "VOICE_LINE1" in codes(res) and head is None
    assert f.read_bytes() == raw and not (tmp_path / "r.csv").exists()


def test_approve_refuses_to_append_to_a_broken_chain(tmp_path, approved):
    f, reg, _ = approved
    reg.write_text(reg.read_text(encoding="utf-8").replace(APPROVER, "Mallory Example"), encoding="utf-8", newline="")
    res, head = approve(f, reg)
    assert "VOICE_REGISTER" in codes(res) and head is None


def test_the_cli_refuses_to_approve_without_a_terminal(tmp_path):
    f = write_voice(tmp_path / "v.md")
    reg = tmp_path / "r.csv"
    r = s.run_cli("approve", str(f), "--register", str(reg), "--name", APPROVER, "--lang", "it",
                  "--today", "2026-12-14", stdin_text=APPROVER + "\n")
    assert r.returncode != 0
    assert "terminal" in (r.stdout + r.stderr).lower()
    assert not reg.exists()


def test_the_cli_has_no_flag_that_skips_the_terminal_check():
    r = s.run_cli("approve", "--help")
    text = (r.stdout + r.stderr).lower()
    assert r.returncode == 0
    for word in ("--yes", "--force", "--no-tty", "--non-interactive", "--assume-yes"):
        assert word not in text


def test_the_cli_check_prints_pass_and_fail_lines(tmp_path, approved):
    f, reg, head = approved
    r = s.run_cli("check", str(f), "--register", str(reg), "--lang", "it", "--today", "2026-12-14",
                  "--expect-head", head)
    assert r.returncode == 0, r.stdout + r.stderr
    assert all(line.split()[0] in ("PASS", "WARN", "FAIL") for line in r.stdout.strip().splitlines())
    write_bytes(f, f.read_bytes().replace(b"Frasi brevi", b"Frasi lunghe"))
    r = s.run_cli("check", str(f), "--register", str(reg), "--lang", "it", "--today", "2026-12-14",
                  "--expect-head", head)
    assert r.returncode == 1 and "FAIL VOICE_HASH" in r.stdout


def test_the_cli_check_without_a_head_fails_unless_told_otherwise(tmp_path, approved):
    f, reg, head = approved
    base = ["check", str(f), "--register", str(reg), "--lang", "it", "--today", "2026-12-14"]
    assert s.run_cli(*base).returncode == 1
    r = s.run_cli(*base, "--allow-unchecked-head")
    assert r.returncode == 0 and "WARN VOICE_HEAD_UNCHECKED" in r.stdout
    head_file = tmp_path / "head.txt"
    head_file.write_text(head + "\n", encoding="utf-8")
    assert s.run_cli(*base, "--head-file", str(head_file)).returncode == 0


def test_the_cli_reports_usage_errors_with_exit_2(tmp_path):
    assert s.run_cli("check", str(tmp_path / "nope.md"), "--register", "r.csv", "--lang", "it").returncode == 2
    assert s.run_cli().returncode == 2


def test_the_script_has_help_and_a_selftest_that_passes():
    assert s.run_cli("--help").returncode == 0
    r = s.run_cli("--selftest")
    assert r.returncode == 0, r.stdout + r.stderr
    lines = r.stdout.strip().splitlines()
    assert lines and all(ln.startswith("PASS") for ln in lines)


def test_a_broken_check_makes_the_selftest_fail(monkeypatch):
    monkeypatch.setattr(vf, "_check_line1", lambda lines: [], raising=True)
    assert any(r[0] == "FAIL" for r in vf.run_selftest())


def test_the_script_cannot_send_anything():
    """No network or mail module is imported by the script (AGENTS.md: never add a script that sends)."""
    tree = ast.parse((s.SCRIPTS / "voice_file.py").read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    banned = {"smtplib", "socket", "ssl", "urllib", "http", "ftplib", "imaplib", "poplib", "requests", "email",
              "webbrowser", "subprocess", "xmlrpc", "telnetlib"}
    assert not imported & banned, imported & banned
