"""Tests for open_items.py (id,item,owner,next_step,due,status)."""
import datetime
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "core" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import open_items as oi  # noqa: E402

TODAY = datetime.date(2026, 6, 1)
COLS = oi.COLUMNS
GOOD = ["OI-1", "Ask the lab for the test report", "alice", "email the lab", "2026-07-01", "open"]


def run(*args):
    env = dict(os.environ, PYTHONUTF8="1")
    return subprocess.run([sys.executable, str(SCRIPTS / "open_items.py"), *args], capture_output=True,
                          text=True, encoding="utf-8", env=env)


def row(**changes):
    r = list(GOOD)
    for k, v in changes.items():
        r[COLS.index(k)] = v
    return r


def codes(results, level="FAIL"):
    return {c for lv, c, _ in results if lv == level}


def check(rows, header=None):
    return oi.check_items(header or COLS, rows, TODAY)


def test_clean_list_passes_without_warnings():
    res = check([GOOD, ["OI-2", "Archive old file", "bob", "", "", "done"]])
    assert not codes(res) and not codes(res, "WARN") and "ITEMS" in codes(res, "PASS")


@pytest.mark.parametrize("owner", ["", "  ", "TBD", "tbd", "nobody", "Nessuno", "n/a", "-", "unassigned", "?"])
def test_missing_owner_fails(owner):
    assert "MISSING_OWNER" in codes(check([row(owner=owner)]))


@pytest.mark.parametrize("step", ["", "TBD", "TODO", "n/a", "none", "..."])
def test_missing_next_step_fails(step):
    assert "MISSING_NEXT_STEP" in codes(check([row(next_step=step)]))


def test_closed_item_needs_owner_but_not_next_step():
    assert not codes(check([row(status="closed", next_step="", due="")]))
    assert "MISSING_OWNER" in codes(check([row(status="closed", owner="")]))


def test_duplicate_and_empty_id_fail():
    assert "DUP_ID" in codes(check([GOOD, list(GOOD)]))
    assert "MISSING_ID" in codes(check([row(id="")]))


def test_empty_item_text_fails():
    assert "MISSING_ITEM" in codes(check([row(item="")]))


def test_bad_due_date_fails():
    assert "BAD_DUE" in codes(check([row(due="01/07/2026")]))
    assert "BAD_DUE" in codes(check([row(due="2026-13-40")]))


def test_overdue_warns_not_fails():
    res = check([row(due="2026-05-01")])
    assert "OVERDUE" in codes(res, "WARN") and not codes(res)


def test_due_today_is_not_overdue():
    assert "OVERDUE" not in codes(check([row(due="2026-06-01")]), "WARN")


def test_overdue_closed_item_is_ignored():
    assert "OVERDUE" not in codes(check([row(due="2026-05-01", status="done")]), "WARN")


def test_no_due_and_bad_status_warn():
    assert "NO_DUE" in codes(check([row(due="")]), "WARN")
    assert "BAD_STATUS" in codes(check([row(status="maybe")]), "WARN")
    assert "BAD_STATUS" in codes(check([row(status="")]), "WARN")


def test_missing_column_fails():
    assert "BAD_COLUMNS" in codes(check([], header=["id", "item", "owner", "due", "status"]))


def test_column_order_and_case_do_not_matter():
    header = ["Status", "Due", "Next_Step", "Owner", "Item", "ID"]
    assert not codes(check([["open", "2026-07-01", "call", "alice", "x", "OI-1"]], header=header))


def test_short_row_is_caught():
    assert "MISSING_NEXT_STEP" in codes(check([["OI-1", "x", "alice"]]))


def write_csv(path, rows, header=None):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(",".join(header or COLS) + "\n")
        for r in rows:
            fh.write(",".join(r) + "\n")


def test_cli_exit_codes_and_strict(tmp_path):
    p = tmp_path / "items.csv"
    write_csv(p, [row(due="2026-05-01")])
    r = run(str(p), "--today", "2026-06-01")
    assert r.returncode == 0 and "WARN OVERDUE" in r.stdout
    assert run(str(p), "--today", "2026-06-01", "--strict").returncode == 1
    write_csv(p, [row(owner="")])
    r = run(str(p), "--today", "2026-06-01")
    assert r.returncode == 1 and "FAIL MISSING_OWNER" in r.stdout


def test_cli_usage_and_io_errors(tmp_path):
    assert run().returncode == 2
    assert run(str(tmp_path / "missing.csv")).returncode == 2
    p = tmp_path / "i.csv"
    write_csv(p, [GOOD])
    assert run(str(p), "--today", "not-a-date").returncode == 2


def test_empty_file_fails(tmp_path):
    p = tmp_path / "empty.csv"
    p.write_text("", encoding="utf-8")
    assert run(str(p)).returncode == 1


def test_help_and_selftest():
    assert run("--help").returncode == 0
    r = run("--selftest")
    assert r.returncode == 0, r.stdout
    assert not any(l.startswith("FAIL") for l in r.stdout.splitlines()) and r.stdout.count("PASS SELFTEST") >= 10
