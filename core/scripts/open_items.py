#!/usr/bin/env python3
"""open_items.py - check the open-items list: every item has an owner and a next step.

Python 3.9+, standard library only. Not legal advice.

Usage:  open_items.py ITEMS.csv [--today YYYY-MM-DD] [--strict]
        open_items.py --selftest

ITEMS.csv columns (header required): id,item,owner,next_step,due,status
  FAIL  MISSING_OWNER / MISSING_NEXT_STEP   empty, or a placeholder such as TBD, TODO, n/a, nobody, "-"
  FAIL  DUP_ID / MISSING_ID / MISSING_ITEM / BAD_DUE / BAD_COLUMNS
  WARN  OVERDUE (due date before --today, item not closed)   WARN NO_DUE   WARN BAD_STATUS
Closed items (status done, closed, cancelled, dropped) still need an owner but no next step.
``--strict`` turns WARN lines into exit code 1.

Output lines: PASS|WARN|FAIL <CODE> <message>.   Exit: 0 ok, 1 FAIL, 2 usage/IO error.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import re
import sys

COLUMNS = ["id", "item", "owner", "next_step", "due", "status"]
CLOSED = {"done", "closed", "cancelled", "canceled", "dropped"}
OPEN = {"open", "in_progress", "in progress", "waiting", "blocked", "new"}
_PLACEHOLDER = re.compile(
    r"^(tbd|tba|todo|to\s+be\s+(defined|decided|determined|assigned)|n/?a|none|nobody|no\s*one|nessuno|"
    r"unassigned|unknown|fixme|xxx+|\?+|\.\.\.|-+|_+|null)$", re.IGNORECASE)


def is_placeholder(value):
    v = (value or "").strip()
    return v == "" or bool(_PLACEHOLDER.match(v))


def parse_date(text):
    try:
        return datetime.date.fromisoformat(text.strip())
    except ValueError:
        return None


def check_items(header, rows, today):
    """header: list of column names; rows: list of lists. Returns (level, code, message) tuples."""
    res = []
    cols = [c.strip().lower() for c in header]
    missing = [c for c in COLUMNS if c not in cols]
    if missing:
        return [("FAIL", "BAD_COLUMNS", "missing column(s): %s (expected %s)" % (", ".join(missing), ",".join(COLUMNS)))]
    idx = {c: cols.index(c) for c in COLUMNS}
    seen = {}
    for n, row in enumerate(rows, start=2):
        def cell(name):
            i = idx[name]
            return row[i].strip() if i < len(row) else ""
        iid = cell("id")
        label = "row %d%s" % (n, " (%s)" % iid if iid else "")
        if not iid:
            res.append(("FAIL", "MISSING_ID", "%s: id is empty" % label))
        elif iid in seen:
            res.append(("FAIL", "DUP_ID", "%s: id %s already used in row %d" % (label, iid, seen[iid])))
        else:
            seen[iid] = n
        if not cell("item"):
            res.append(("FAIL", "MISSING_ITEM", "%s: item text is empty" % label))
        status = cell("status").lower()
        closed = status in CLOSED
        if status and status not in CLOSED and status not in OPEN:
            res.append(("WARN", "BAD_STATUS", "%s: unknown status %r (use open, waiting, blocked, done, closed...)" % (label, status)))
        if not status:
            res.append(("WARN", "BAD_STATUS", "%s: status is empty" % label))
        if is_placeholder(cell("owner")):
            res.append(("FAIL", "MISSING_OWNER", "%s: owner is empty or a placeholder (%r)" % (label, cell("owner"))))
        if closed:
            continue
        if is_placeholder(cell("next_step")):
            res.append(("FAIL", "MISSING_NEXT_STEP", "%s: next_step is empty or a placeholder (%r)" % (label, cell("next_step"))))
        due = cell("due")
        if not due:
            res.append(("WARN", "NO_DUE", "%s: no due date" % label))
        else:
            d = parse_date(due)
            if d is None:
                res.append(("FAIL", "BAD_DUE", "%s: due %r is not an ISO date (YYYY-MM-DD)" % (label, due)))
            elif d < today:
                res.append(("WARN", "OVERDUE", "%s: due %s is %d day(s) before %s" % (label, due, (today - d).days, today.isoformat())))
    if not any(r[0] == "FAIL" for r in res):
        res.append(("PASS", "ITEMS", "%d items checked" % len(rows)))
    return res


def check_file(path, today):
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        records = [r for r in csv.reader(fh) if r and any(c.strip() for c in r)]
    if not records:
        return [("FAIL", "BAD_COLUMNS", "file is empty (header required: %s)" % ",".join(COLUMNS))]
    return check_items(records[0], records[1:], today)


def run_selftest():
    out = []
    today = datetime.date(2026, 6, 1)
    good = [["OI-1", "Ask for the test report", "alice", "email the lab", "2026-07-01", "open"],
            ["OI-2", "Archive old file", "bob", "", "", "done"]]

    def expect(name, header, rows, level, code):
        res = check_items(header, rows, today)
        found = any(r[0] == level and r[1] == code for r in res)
        out.append(("PASS" if found else "FAIL", "SELFTEST",
                    "%s: %s" % (name, ("detected as %s %s" % (level, code)) if found else "NOT detected (planted defect missed)")))

    res = check_items(COLUMNS, good, today)
    out.append(("PASS" if all(r[0] != "FAIL" for r in res) and not any(r[0] == "WARN" for r in res) else "FAIL",
                "SELFTEST", "clean list passes without warnings"))

    def variant(**changes):
        row = list(good[0])
        for k, v in changes.items():
            row[COLUMNS.index(k)] = v
        return [row]

    expect("empty owner", COLUMNS, variant(owner=""), "FAIL", "MISSING_OWNER")
    expect("owner 'nobody'", COLUMNS, variant(owner="nobody"), "FAIL", "MISSING_OWNER")
    expect("owner 'TBD'", COLUMNS, variant(owner="TBD"), "FAIL", "MISSING_OWNER")
    expect("empty next_step", COLUMNS, variant(next_step=""), "FAIL", "MISSING_NEXT_STEP")
    expect("next_step 'TBD'", COLUMNS, variant(next_step="tbd"), "FAIL", "MISSING_NEXT_STEP")
    expect("next_step 'n/a'", COLUMNS, variant(next_step="n/a"), "FAIL", "MISSING_NEXT_STEP")
    expect("closed item without owner", COLUMNS, [["OI-9", "x", "", "", "", "closed"]], "FAIL", "MISSING_OWNER")
    expect("duplicate id", COLUMNS, good + [list(good[0])], "FAIL", "DUP_ID")
    expect("empty id", COLUMNS, variant(id=""), "FAIL", "MISSING_ID")
    expect("empty item text", COLUMNS, variant(item=""), "FAIL", "MISSING_ITEM")
    expect("bad due date", COLUMNS, variant(due="01/07/2026"), "FAIL", "BAD_DUE")
    expect("overdue item", COLUMNS, variant(due="2026-05-01"), "WARN", "OVERDUE")
    expect("no due date", COLUMNS, variant(due=""), "WARN", "NO_DUE")
    expect("unknown status", COLUMNS, variant(status="maybe"), "WARN", "BAD_STATUS")
    expect("missing column", ["id", "item", "owner", "due", "status"], [], "FAIL", "BAD_COLUMNS")
    expect("short row (columns cut off)", COLUMNS, [["OI-1", "x", "alice"]], "FAIL", "MISSING_NEXT_STEP")
    return out


def _emit(results):
    for level, code, msg in results:
        sys.stdout.write("%s %s %s\n" % (level, code, msg))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        prog="open_items.py",
        description="Check the open-items CSV (id,item,owner,next_step,due,status): FAIL on missing owner or "
                    "next step, WARN on overdue items. Exit: 0 ok, 1 FAIL, 2 usage/IO error.")
    ap.add_argument("items", nargs="?", help="open items CSV")
    ap.add_argument("--today", help="date used for the overdue check (YYYY-MM-DD, default: today)")
    ap.add_argument("--strict", action="store_true", help="WARN lines also give exit code 1")
    ap.add_argument("--selftest", action="store_true", help="plant defects, exit 0 only if all are caught")
    args = ap.parse_args(argv)
    if args.selftest:
        res = run_selftest()
        _emit(res)
        ok = all(r[0] == "PASS" for r in res)
        print("%s SELFTEST %d checks" % ("PASS" if ok else "FAIL", len(res)))
        return 0 if ok else 1
    if not args.items:
        ap.print_usage(sys.stderr)
        print("error: give ITEMS.csv or --selftest", file=sys.stderr)
        return 2
    today = datetime.date.today()
    if args.today:
        today = parse_date(args.today)
        if today is None:
            print("error: --today must be YYYY-MM-DD", file=sys.stderr)
            return 2
    try:
        res = check_file(args.items, today)
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        print("cannot read %s: %s" % (args.items, exc), file=sys.stderr)
        return 2
    _emit(res)
    if any(r[0] == "FAIL" for r in res) or (args.strict and any(r[0] == "WARN" for r in res)):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
