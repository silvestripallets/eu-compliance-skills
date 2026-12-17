"""Tests for core/scripts/facts_check.py. All data is fictional."""
import csv
import hashlib
import io
import os
import subprocess
import sys
from datetime import date

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "core", "scripts")
sys.path.insert(0, SCRIPTS)

import facts_check as fc  # noqa: E402

SCRIPT = os.path.join(SCRIPTS, "facts_check.py")
TODAY = "2026-06-01"
EXCERPT = "Example Pallets Ltd makes pallet ACME-001 from untreated pine."


def good(**over):
    row = {
        "id": "ACME-001-MAT", "claim": "Pallet ACME-001 is made of untreated pine", "status": "VERIFIED",
        "source_url": "https://example.com/specs/acme-001", "locator": "Section 2", "excerpt": EXCERPT,
        "excerpt_sha256": hashlib.sha256(EXCERPT.encode("utf-8")).hexdigest(),
        "last_verified": "2026-05-01", "verified_by": "Jane Example", "volatile": "no", "publishable": "yes",
    }
    row.update(over)
    return row


def to_csv(rows, header=None):
    header = header or fc.FIELDS
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    for r in rows:
        w.writerow([r.get(c, "") for c in header])
    return buf.getvalue()


def write_csv(tmp_path, rows, name="facts.csv", header=None, extra=""):
    p = tmp_path / name
    write_raw(p, to_csv(rows, header) + extra)
    return str(p)


def write_raw(path, text):
    """Write text byte-for-byte (no newline translation); works on Python 3.9."""
    with open(str(path), "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def run_main(capsys, *argv):
    code = fc.main(list(argv))
    return code, capsys.readouterr().out


def run_cli(*args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, encoding="utf-8")


# ---------------------------------------------------------------- clean cases
def test_clean_file_passes(tmp_path, capsys):
    p = write_csv(tmp_path, [good(), good(id="ACME-002", status="INFERRED", verified_by="", publishable="no"),
                             good(id="ACME-003", status="MISSING", claim="", publishable="no")])
    code, out = run_main(capsys, p, "--today", TODAY)
    assert code == 0, out
    assert not [ln for ln in out.splitlines() if ln.startswith("FAIL")]
    assert "PASS FACTS_SUMMARY 3 fact(s), 1 citable" in out


def test_hash_ignores_surrounding_whitespace(tmp_path, capsys):
    p = write_csv(tmp_path, [good(excerpt="  " + EXCERPT + "\n")])
    assert run_main(capsys, p, "--today", TODAY)[0] == 0


def test_uppercase_hash_accepted(tmp_path, capsys):
    p = write_csv(tmp_path, [good(excerpt_sha256=good()["excerpt_sha256"].upper())])
    assert run_main(capsys, p, "--today", TODAY)[0] == 0


def test_bom_utf8_and_unicode_excerpt(tmp_path, capsys):
    ex = "Pallet ACME-001: Kürze – café"
    row = good(excerpt=ex, excerpt_sha256=hashlib.sha256(ex.encode("utf-8")).hexdigest())
    p = tmp_path / "f.csv"
    write_raw(p, "\ufeff" + to_csv([row]))
    assert run_main(capsys, str(p), "--today", TODAY)[0] == 0


def test_expiry_boundaries(tmp_path, capsys):
    ok90 = write_csv(tmp_path, [good(last_verified="2026-03-03")], "a.csv")      # exactly 90 days
    assert run_main(capsys, ok90, "--today", TODAY)[0] == 0
    ok60 = write_csv(tmp_path, [good(last_verified="2026-04-02", volatile="yes")], "b.csv")  # exactly 60 days
    assert run_main(capsys, ok60, "--today", TODAY)[0] == 0
    # a 61-day-old non-volatile fact is fine, a 61-day-old volatile one is not
    assert run_main(capsys, write_csv(tmp_path, [good(last_verified="2026-04-01")], "c.csv"), "--today", TODAY)[0] == 0
    assert run_main(capsys, write_csv(tmp_path, [good(last_verified="2026-04-01", volatile="yes")], "d.csv"), "--today", TODAY)[0] == 1


def test_custom_max_age(tmp_path, capsys):
    p = write_csv(tmp_path, [good(last_verified="2026-05-01")])   # 31 days old
    assert run_main(capsys, p, "--today", TODAY, "--max-age", "30")[0] == 1
    assert run_main(capsys, p, "--today", TODAY, "--max-age", "31")[0] == 0


# ------------------------------------------------- must fail: one per check
FAIL_CASES = [
    ("hash mismatch (excerpt edited)", [good(excerpt="Edited after hashing.")], "FACTS_HASH_MISMATCH"),
    ("hash is of another text", [good(excerpt_sha256="0" * 64)], "FACTS_HASH_MISMATCH"),
    ("hash is not hex", [good(excerpt_sha256="not-a-hash")], "FACTS_HASH_MISMATCH"),
    ("hash missing", [good(excerpt_sha256="")], "FACTS_HASH_MISSING"),
    ("excerpt missing", [good(excerpt="", excerpt_sha256="")], "FACTS_EXCERPT"),
    ("source http", [good(source_url="http://example.com/x")], "FACTS_SOURCE_URL"),
    ("source ftp", [good(source_url="ftp://example.com/x")], "FACTS_SOURCE_URL"),
    ("source without host", [good(source_url="https://")], "FACTS_SOURCE_URL"),
    ("source missing", [good(source_url="")], "FACTS_SOURCE_URL"),
    ("locator missing", [good(locator="")], "FACTS_LOCATOR"),
    ("claim empty on VERIFIED", [good(claim="")], "FACTS_CLAIM_EMPTY"),
    ("verified_by 'ai'", [good(verified_by="ai")], "FACTS_VERIFIER"),
    ("verified_by 'AI' upper", [good(verified_by="AI")], "FACTS_VERIFIER"),
    ("verified_by 'Agent'", [good(verified_by="Agent")], "FACTS_VERIFIER"),
    ("verified_by 'CLAUDE'", [good(verified_by="CLAUDE")], "FACTS_VERIFIER"),
    ("verified_by 'bot'", [good(verified_by="bot")], "FACTS_VERIFIER"),
    ("verified_by 'Claude Sonnet'", [good(verified_by="Claude Sonnet")], "FACTS_VERIFIER"),
    ("verified_by 'compliance-bot'", [good(verified_by="compliance-bot")], "FACTS_VERIFIER"),
    ("verified_by empty", [good(verified_by="")], "FACTS_VERIFIER"),
    ("expired, non-volatile (91 days)", [good(last_verified="2026-03-02")], "FACTS_EXPIRED"),
    ("expired, volatile (61 days)", [good(last_verified="2026-04-01", volatile="yes")], "FACTS_EXPIRED"),
    ("date in the future", [good(last_verified="2026-06-02")], "FACTS_DATE_FUTURE"),
    ("date not ISO", [good(last_verified="01/05/2026")], "FACTS_DATE"),
    ("date missing", [good(last_verified="")], "FACTS_DATE"),
    ("INFERRED + publishable=yes", [good(status="INFERRED", verified_by="")], "FACTS_INFERRED_PUBLISHABLE"),
    ("MISSING with a claim value", [good(status="MISSING", publishable="no")], "FACTS_MISSING_HAS_VALUE"),
    ("MISSING + publishable=yes", [good(status="MISSING", claim="")], "FACTS_MISSING_PUBLISHABLE"),
    ("duplicate id", [good(), good(claim="again")], "FACTS_DUP_ID"),
    ("duplicate id, different case", [good(), good(id="acme-001-mat")], "FACTS_DUP_ID"),
    ("status wrong case", [good(status="Verified")], "FACTS_STATUS"),
    ("status unknown", [good(status="CONFIRMED")], "FACTS_STATUS"),
    ("volatile not yes/no", [good(volatile="maybe")], "FACTS_FLAG"),
    ("publishable not yes/no", [good(publishable="true")], "FACTS_FLAG"),
    ("id empty", [good(id="")], "FACTS_ID_MISSING"),
    ("id with a space", [good(id="ACME 001")], "FACTS_ID_FORMAT"),
    ("id with brackets", [good(id="ACME]001")], "FACTS_ID_FORMAT"),
]


@pytest.mark.parametrize("name,rows,code", FAIL_CASES, ids=[c[0] for c in FAIL_CASES])
def test_must_fail(tmp_path, capsys, name, rows, code):
    p = write_csv(tmp_path, rows)
    exit_code, out = run_main(capsys, p, "--today", TODAY)
    assert exit_code == 1, out
    assert "FAIL %s" % code in out
    assert out.strip().splitlines()[-1].startswith("FAIL FACTS_SUMMARY")


def test_must_fail_header_missing_column(tmp_path, capsys):
    header = [c for c in fc.FIELDS if c != "excerpt_sha256"]
    code, out = run_main(capsys, write_csv(tmp_path, [good()], header=header), "--today", TODAY)
    assert code == 1
    assert "FAIL FACTS_HEADER" in out and "excerpt_sha256" in out


def test_must_fail_no_header_empty_file(tmp_path, capsys):
    p = tmp_path / "empty.csv"
    p.write_text("", encoding="utf-8")
    code, out = run_main(capsys, str(p), "--today", TODAY)
    assert code == 1
    assert "FAIL FACTS_HEADER" in out


def test_must_fail_row_with_wrong_column_count(tmp_path, capsys):
    p = write_csv(tmp_path, [good()], extra="ACME-9,too,few\n")
    code, out = run_main(capsys, p, "--today", TODAY)
    assert code == 1
    assert "FAIL FACTS_ROW_SHAPE" in out


def test_header_only_is_warn_not_fail(tmp_path, capsys):
    p = write_csv(tmp_path, [])
    code, out = run_main(capsys, p, "--today", TODAY)
    assert code == 0
    assert "WARN FACTS_EMPTY" in out
    assert run_main(capsys, p, "--today", TODAY, "--strict")[0] == 1


def test_warn_does_not_fail_unless_strict(tmp_path, capsys):
    p = write_csv(tmp_path, [good(last_verified="2026-03-10")])   # 83 days: expiring soon
    code, out = run_main(capsys, p, "--today", TODAY)
    assert code == 0 and "WARN FACTS_EXPIRING_SOON" in out
    code, out = run_main(capsys, p, "--today", TODAY, "--strict")
    assert code == 1 and "FAIL FACTS_SUMMARY" in out


def test_extra_column_is_warn(tmp_path, capsys):
    header = fc.FIELDS + ["notes"]
    p = write_csv(tmp_path, [dict(good(), notes="x")], header=header)
    code, out = run_main(capsys, p, "--today", TODAY)
    assert code == 0 and "WARN FACTS_HEADER_EXTRA" in out


# ---------------------------------------------------------------- citability
def test_citable_index(tmp_path):
    text = to_csv([good(), good(id="OLD", last_verified="2025-01-01"), good(id="INF", status="INFERRED", verified_by="", publishable="no"),
                   good(id="D", excerpt="x"), good(id="D", excerpt="y")])
    _res, idx = fc.analyze_text(text, date(2026, 6, 1))
    assert idx["ACME-001-MAT"].citable
    assert not idx["OLD"].citable and "FACTS_EXPIRED" in idx["OLD"].reasons
    assert not idx["INF"].citable
    assert not idx["D"].citable


def test_agent_name_detection():
    for bad in ("ai", "AI", " Ai ", "agent", "Claude", "bot", "AI Agent", "claude-3", "assistant", ""):
        assert fc.is_agent_name(bad), bad
    for ok in ("Jane Example", "Sam Sample", "Maria Botticelli", "Aiden Example"):
        assert not fc.is_agent_name(ok), ok


# ------------------------------------------------------------------- CLI
def test_cli_exit_codes_end_to_end(tmp_path):
    p_ok = write_csv(tmp_path, [good()], "ok.csv")
    p_bad = write_csv(tmp_path, [good(verified_by="Claude")], "bad.csv")
    assert run_cli(p_ok, "--today", TODAY).returncode == 0
    r = run_cli(p_bad, "--today", TODAY)
    assert r.returncode == 1 and "FAIL FACTS_VERIFIER" in r.stdout


def test_cli_usage_and_io_errors(tmp_path):
    assert run_cli().returncode == 2
    assert run_cli(str(tmp_path / "missing.csv")).returncode == 2
    assert run_cli(write_csv(tmp_path, [good()]), "--today", "not-a-date").returncode == 2
    assert run_cli(write_csv(tmp_path, [good()]), "--max-age", "-1").returncode == 2
    binary = tmp_path / "bin.csv"
    binary.write_bytes(b"\xff\xfe\x00bad")
    assert run_cli(str(binary)).returncode == 2


def test_date_format_is_strict_on_every_python():
    assert fc.parse_date("2026-05-01") == date(2026, 5, 1)
    for bad in ("20260501", "2026-5-1", "2026-05-01T00:00", "", "01/05/2026", "2026-02-30"):
        assert fc.parse_date(bad) is None, bad


def test_main_selftest_returns_1_when_a_check_is_disabled(monkeypatch, capsys):
    assert fc.main(["--selftest"]) == 0
    capsys.readouterr()
    monkeypatch.setattr(fc, "is_agent_name", lambda name: False)   # verifier check disabled
    assert fc.main(["--selftest"]) == 1
    assert "FAIL SELFTEST_MISSED" in capsys.readouterr().out


def test_cli_help_and_selftest():
    r = run_cli("--help")
    assert r.returncode == 0 and "--volatile-age" in r.stdout
    r = run_cli("--selftest")
    assert r.returncode == 0, r.stdout
    assert r.stdout.count("SELFTEST_CAUGHT") >= 8
    assert not [ln for ln in r.stdout.splitlines() if ln.startswith("FAIL")]


def test_selftest_detects_a_broken_checker(monkeypatch):
    """If the hash check is disabled, the selftest must flag the planted defect."""
    monkeypatch.setattr(fc, "excerpt_hash", lambda s: "0" * 64)  # makes every row 'mismatch'
    results = fc.run_selftest()
    assert any(level == "FAIL" for level, _c, _m in results)


def test_sample_facts_file_is_clean():
    sample = os.path.join(ROOT, "examples", "synthetic", "facts.sample.csv")
    r = run_cli(sample, "--today", "2026-12-12")
    assert r.returncode == 0, r.stdout
    assert "5 citable" in r.stdout


# ------------------------------------------------- adversarial review additions
@pytest.mark.parametrize("status,over", [
    ("INFERRED", {"verified_by": "", "publishable": "no"}),
    ("MISSING", {"claim": "", "verified_by": "", "publishable": "no"}),
])
def test_hash_mismatch_is_caught_on_rows_that_are_not_verified(tmp_path, capsys, status, over):
    """A pointer row proposed as INFERRED still carries a quoted excerpt: its hash must hold."""
    p = write_csv(tmp_path, [good(id="P-1", status=status, excerpt_sha256="0" * 64, **over)])
    code, out = run_main(capsys, p, "--today", TODAY)
    assert code == 1, out
    assert "FAIL FACTS_HASH_MISMATCH" in out


def test_inferred_row_with_matching_hash_or_no_excerpt_still_passes(tmp_path, capsys):
    p = write_csv(tmp_path, [good(id="P-1", status="INFERRED", verified_by="", publishable="no"),
                             good(id="P-2", status="INFERRED", verified_by="", publishable="no", excerpt="",
                                  excerpt_sha256="")])
    code, out = run_main(capsys, p, "--today", TODAY)
    assert code == 0, out


@pytest.mark.parametrize("name", ["GPT-5", "gpt4", "ChatGPT", "GitHub Copilot", "Codex", "Gemini 3", "claude-fable"])
def test_more_agent_names_are_not_people(name):
    assert fc.is_agent_name(name)


@pytest.mark.parametrize("name", ["Jane Example", "A. Reviewer", "Claudia Example", "Aidan Example"])
def test_people_are_not_taken_for_agents(name):
    assert not fc.is_agent_name(name)
