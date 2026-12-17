"""Tests for register_append.py and register_check.py (append-only hash chain).

Fictional data only. Every check has a 'must fail' test.
"""
import csv
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "core" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import register_append as ra  # noqa: E402
import register_check as rc  # noqa: E402

HEADER = "date,actor,action"
ROWS = [
    ["2026-01-01", "alice", "opened ACME-001"],
    ["2026-01-02", "bob", "draft created for Example Pallets Ltd"],
    ["2026-01-03", "alice", "document received"],
    ["2026-01-04", "carol", "closed"],
]


def run(script, *args):
    env = dict(os.environ, PYTHONUTF8="1")
    return subprocess.run([sys.executable, str(SCRIPTS / script), *args], capture_output=True,
                          text=True, encoding="utf-8", env=env)


def codes(results, level="FAIL"):
    return {c for lv, c, _ in results if lv == level}


@pytest.fixture
def reg(tmp_path):
    path = tmp_path / "register.csv"
    first = True
    for row in ROWS:
        res = ra.append_row(str(path), row, header=HEADER if first else None)
        assert not codes(res), res
        first = False
    return path


def write_text(path, text):
    with open(path, "w", encoding="utf-8", newline="") as fh:   # Path.write_text(newline=) needs Python 3.10
        fh.write(text)


def rewrite(path, fn):
    """Read the register as a list of lines, let fn change it, write it back."""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    write_text(path, "".join(fn(lines)))


def test_clean_chain_passes(reg):
    res = rc.check_file(str(reg))
    assert not codes(res)
    assert any(c == "CHAIN" and "4 rows" in m for _, c, m in res)


def test_first_row_uses_zero_prev_hash(reg):
    header, rows = rc.read_register(str(reg))
    assert header == ["date", "actor", "action", "prev_hash", "row_hash"]
    assert rows[0][3] == "0" * 64
    assert rows[1][3] == rows[0][4]


def test_row_hash_formula(reg):
    _, rows = rc.read_register(str(reg))
    import hashlib
    expected = hashlib.sha256(("0" * 64 + "|" + "|".join(ROWS[0])).encode()).hexdigest()
    assert rows[0][4] == expected


def test_edit_detected(reg):
    rewrite(reg, lambda ls: [l.replace("document received", "document never received") for l in ls])
    assert "HASH" in codes(rc.check_file(str(reg)))


def test_deleted_middle_row_detected(reg):
    rewrite(reg, lambda ls: ls[:2] + ls[3:])
    assert "PREV" in codes(rc.check_file(str(reg)))


def test_deleted_first_row_detected(reg):
    rewrite(reg, lambda ls: ls[:1] + ls[2:])
    assert "PREV" in codes(rc.check_file(str(reg)))


def test_reordered_rows_detected(reg):
    rewrite(reg, lambda ls: [ls[0], ls[2], ls[1], ls[3], ls[4]])
    assert "PREV" in codes(rc.check_file(str(reg)))


def test_truncated_hash_columns_detected(reg):
    def cut(lines):
        out = [lines[0]]
        for l in lines[1:]:
            out.append(l.rstrip("\r\n").rsplit(",", 1)[0] + "\n")   # drop row_hash
        return out
    rewrite(reg, cut)
    assert "HASHCOL" in codes(rc.check_file(str(reg)))


def test_hash_columns_removed_from_header_detected(reg):
    rewrite(reg, lambda ls: [ls[0].replace(",prev_hash,row_hash", "")] + ls[1:])
    assert "HEADER" in codes(rc.check_file(str(reg)))


def test_emptied_row_hash_detected(reg):
    def empty(lines):
        parts = lines[2].rstrip("\r\n").rsplit(",", 1)
        return lines[:2] + [parts[0] + ",\n"] + lines[3:]
    rewrite(reg, empty)
    assert "HASHCOL" in codes(rc.check_file(str(reg)))


def test_forged_insert_detected(reg):
    free = ["2026-01-02", "mallory", "backdated"]
    _, rows = rc.read_register(str(reg))
    forged = free + [rows[0][4], rc.compute_row_hash(rows[0][4], free)]
    line = ",".join(forged) + "\n"
    rewrite(reg, lambda ls: ls[:2] + [line] + ls[2:])
    assert "PREV" in codes(rc.check_file(str(reg)))


def test_pipe_in_field_detected(reg):
    rewrite(reg, lambda ls: [l.replace("alice", "ali|ce", 1) for l in ls])
    assert "FIELD" in codes(rc.check_file(str(reg)))


def test_tail_deletion_only_caught_with_recorded_head(reg):
    _, rows = rc.read_register(str(reg))
    head = rows[-1][4]
    rewrite(reg, lambda ls: ls[:-1])
    # the limit of a pure hash chain: nothing looks wrong by itself ...
    assert not codes(rc.check_file(str(reg)))
    # ... unless the head (or row count) was recorded elsewhere
    assert "HEAD" in codes(rc.check_file(str(reg), expect_head=head))
    assert "ROWS" in codes(rc.check_file(str(reg), expect_rows=4))


def test_recorded_head_accepted_when_unchanged(reg):
    _, rows = rc.read_register(str(reg))
    res = rc.check_file(str(reg), expect_head=rows[-1][4].upper(), expect_rows=4)
    assert not codes(res)


def test_crlf_and_bom_register_still_verifies(reg):
    text = reg.read_text(encoding="utf-8").replace("\n", "\r\n")
    reg.write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))
    assert not codes(rc.check_file(str(reg)))


def test_append_refuses_broken_chain_and_writes_nothing(reg):
    rewrite(reg, lambda ls: [l.replace("closed", "reopened") for l in ls])
    before = reg.read_bytes()
    res = ra.append_row(str(reg), ["2026-01-05", "eve", "x"])
    assert "REFUSED" in codes(res)
    assert reg.read_bytes() == before


def test_append_wrong_value_count_refused(reg):
    assert "VALUES" in codes(ra.append_row(str(reg), ["only", "two"]))


def test_append_value_with_pipe_or_newline_refused(reg):
    assert "FIELD" in codes(ra.append_row(str(reg), ["a|b", "x", "y"]))
    assert "FIELD" in codes(ra.append_row(str(reg), ["a\nb", "x", "y"]))


def test_append_missing_register_needs_header(tmp_path):
    assert "NOHEADER" in codes(ra.append_row(str(tmp_path / "none.csv"), ["a"]))


def test_append_header_on_existing_register_refused(reg):
    assert "HEADER" in codes(ra.append_row(str(reg), ["a", "b", "c"], header="x,y,z"))


def test_append_header_may_not_use_hash_column_names(tmp_path):
    assert "HEADER" in codes(ra.append_row(str(tmp_path / "n.csv"), ["a", "b"], header="prev_hash,row_hash"))


def test_append_value_with_comma_is_quoted(tmp_path):
    p = tmp_path / "r.csv"
    ra.append_row(str(p), ["2026-01-01", "alice", "sent, with comma"], header=HEADER)
    with open(p, newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    assert rows[1][2] == "sent, with comma"
    assert not codes(rc.check_file(str(p)))


def test_append_to_file_without_trailing_newline(reg):
    reg.write_bytes(reg.read_bytes().rstrip(b"\r\n"))
    ra.append_row(str(reg), ["2026-01-09", "zed", "after"])
    assert not codes(rc.check_file(str(reg)))
    assert len(rc.read_register(str(reg))[1]) == 5


def test_cli_roundtrip_and_exit_codes(tmp_path):
    p = tmp_path / "cli.csv"
    r = run("register_append.py", str(p), "--header", HEADER, "--values", "2026-01-01,alice,opened")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "PASS APPENDED" in r.stdout
    r = run("register_append.py", str(p), "--values", "2026-01-02,bob,sent")
    assert r.returncode == 0
    r = run("register_check.py", str(p))
    assert r.returncode == 0 and "PASS CHAIN" in r.stdout
    head = r.stdout.split("head=")[1].split()[0]
    assert run("register_check.py", str(p), "--expect-head", head).returncode == 0
    assert run("register_check.py", str(p), "--expect-head", "0" * 64).returncode == 1
    write_text(p, p.read_text(encoding="utf-8").replace("opened", "deleted"))
    r = run("register_check.py", str(p))
    assert r.returncode == 1 and "FAIL HASH" in r.stdout
    r = run("register_append.py", str(p), "--values", "2026-01-03,eve,x")
    assert r.returncode == 1 and "REFUSED" in r.stdout


def test_cli_usage_and_io_errors_exit_2(tmp_path):
    assert run("register_check.py").returncode == 2
    assert run("register_check.py", str(tmp_path / "missing.csv")).returncode == 2
    assert run("register_append.py", str(tmp_path / "x.csv")).returncode == 2


@pytest.mark.parametrize("script", ["register_check.py", "register_append.py"])
def test_help_and_selftest(script):
    assert run(script, "--help").returncode == 0
    r = run(script, "--selftest")
    assert r.returncode == 0, r.stdout
    assert not any(l.startswith("FAIL") for l in r.stdout.splitlines())
    assert r.stdout.count("PASS SELFTEST") >= 7


# ------------------------------------------------- adversarial review additions
def test_formula_like_value_is_appended_with_a_warning(tmp_path):
    """A value a spreadsheet would run (=HYPERLINK...) is written unchanged, hashed, and flagged."""
    p = str(tmp_path / "reg.csv")
    res = ra.append_row(p, ["2026-01-01", "alex", '=HYPERLINK("https://example.com","open")'], header="date,actor,action")
    assert any(r[0] == "WARN" and r[1] == "FORMULA" for r in res), res
    assert any(r[1] == "APPENDED" for r in res)
    assert not [r for r in rc.check_file(p) if r[0] == "FAIL"]
    res = ra.append_row(p, ["2026-01-02", "alex", "-5"])
    assert not any(r[1] == "FORMULA" for r in res)
    res = ra.append_row(p, ["2026-01-03", "@alex", "plain note"])
    assert any(r[0] == "WARN" and r[1] == "FORMULA" for r in res)


def test_strict_refuses_a_formula_like_value_before_writing(tmp_path):
    """With --strict a WARN gives exit 1. A failed exit must mean that nothing was written:
    otherwise a retry would put the same row in an append-only register twice."""
    p = tmp_path / "reg.csv"
    r = run("register_append.py", str(p), "--header", "date,actor,action",
            "--values", "2026-01-01,alex,=SUM(A1)", "--strict")
    assert r.returncode == 1 and "FAIL FORMULA" in r.stdout, r.stdout
    assert not p.exists(), "a refused first row must not create the register"
    assert run("register_append.py", str(p), "--header", "date,actor,action",
               "--values", "2026-01-01,alex,opened", "--strict").returncode == 0
    before = p.read_bytes()
    r = run("register_append.py", str(p), "--values", "2026-01-02,alex,=SUM(A1)", "--strict")
    assert r.returncode == 1 and "FAIL FORMULA" in r.stdout and "APPENDED" not in r.stdout, r.stdout
    assert p.read_bytes() == before
    # without --strict the row is written, with a warning and exit 0
    r = run("register_append.py", str(p), "--values", "2026-01-02,alex,=SUM(A1)")
    assert r.returncode == 0 and "WARN FORMULA" in r.stdout and "PASS APPENDED" in r.stdout
