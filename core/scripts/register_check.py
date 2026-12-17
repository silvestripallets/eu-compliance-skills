#!/usr/bin/env python3
"""register_check.py - verify an append-only, hash-chained register (CSV).

Python 3.9+, standard library only. Not legal advice.

Format (docs/DESIGN.md): the first columns are free, the last two columns are
``prev_hash,row_hash``.  ``row_hash = sha256(prev_hash + "|" + free fields joined
by "|")`` and the first row has ``prev_hash = "0" * 64``.

Detected: an edited row, a deleted row (anywhere except the tail), reordered
rows, inserted rows, removed or emptied or malformed hash columns, wrong column
counts, and a ``|`` or line break hidden inside a field.

NOT detected by the chain alone: removal of the *last* rows, or a complete
rewrite that recomputes every hash.  Record the head hash somewhere else (the
append script prints it) and pass it back with ``--expect-head`` / ``--expect-rows``.

Usage:  register_check.py REGISTER.csv [--expect-head HASH] [--expect-rows N] [--strict]
        register_check.py --selftest
Output lines: PASS|WARN|FAIL <CODE> <message>.   Exit: 0 ok, 1 FAIL, 2 usage/IO error.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import os
import re
import sys
import tempfile

ZERO = "0" * 64
HASH_COLUMNS = ["prev_hash", "row_hash"]
_HASH_RE = re.compile(r"^[0-9a-f]{64}$")


def compute_row_hash(prev_hash, free_fields):
    """sha256(prev_hash + '|' + free fields joined by '|'), hex digest."""
    payload = prev_hash + "|" + "|".join(free_fields)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def parse_csv_text(text):
    """Return (header, rows) from CSV text. Fully blank lines are skipped."""
    reader = csv.reader(io.StringIO(text, newline=""))
    records = [r for r in reader if r and any(c.strip() for c in r)]
    if not records:
        return [], []
    return [c.strip() for c in records[0]], records[1:]


def read_register(path):
    """Return (header, rows) for a register file (UTF-8, BOM tolerated)."""
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        return parse_csv_text(fh.read())


def check_rows(header, rows, expect_head=None, expect_rows=None):
    """Validate a register held in memory. Returns a list of (level, code, message)."""
    res = []
    if len(header) < 3 or header[-2:] != HASH_COLUMNS:
        res.append(("FAIL", "HEADER",
                    "header must end with the columns prev_hash,row_hash (and have at least one free column)"))
        return res
    width = len(header)
    prev_stored = ZERO
    failures = 0
    for i, row in enumerate(rows, start=1):
        where = "row %d" % i
        if len(row) < width:
            res.append(("FAIL", "HASHCOL",
                        "%s has %d fields, header has %d: hash columns missing or truncated"
                        % (where, len(row), width)))
            failures += 1
            prev_stored = ""
            continue
        if len(row) > width:
            res.append(("FAIL", "ROWLEN", "%s has %d fields, header has %d" % (where, len(row), width)))
            failures += 1
            prev_stored = ""
            continue
        free, prev, stored = row[:-2], row[-2], row[-1]
        if not _HASH_RE.match(prev) or not _HASH_RE.match(stored):
            res.append(("FAIL", "HASHCOL",
                        "%s: prev_hash/row_hash empty or not 64 lowercase hex characters (truncated or altered)"
                        % where))
            failures += 1
            prev_stored = stored if _HASH_RE.match(stored) else ""
            continue
        if any("|" in f or "\n" in f or "\r" in f for f in free):
            res.append(("FAIL", "FIELD", "%s: a field contains '|' or a line break (ambiguous hash input)" % where))
            failures += 1
        if prev != prev_stored:
            if i == 1:
                msg = "first row prev_hash must be 64 zeros (rows deleted from the start, or file rewritten)"
            else:
                msg = ("prev_hash does not match the previous row_hash "
                       "(a row was deleted, inserted or rows were reordered)")
            res.append(("FAIL", "PREV", "%s: %s" % (where, msg)))
            failures += 1
        if compute_row_hash(prev, free) != stored:
            res.append(("FAIL", "HASH", "%s: row_hash does not match the row content (row was edited)" % where))
            failures += 1
        prev_stored = stored
    head = prev_stored if _HASH_RE.match(prev_stored or "") else ""
    if failures == 0:
        res.append(("PASS", "CHAIN", "%d rows, head=%s" % (len(rows), head or ZERO)))
    if expect_rows is not None and len(rows) != expect_rows:
        res.append(("FAIL", "ROWS", "expected %d rows, found %d (rows added or removed since the head was recorded)"
                    % (expect_rows, len(rows))))
    if expect_head is not None:
        if head.lower() != expect_head.strip().lower():
            res.append(("FAIL", "HEAD", "head hash differs from the recorded one (tail rows removed or chain rewritten)"))
        else:
            res.append(("PASS", "HEAD", "head hash matches the recorded one"))
    return res


def check_file(path, expect_head=None, expect_rows=None):
    header, rows = read_register(path)
    if not header:
        return [("FAIL", "EMPTY", "file has no header row")]
    return check_rows(header, rows, expect_head, expect_rows)


# ---------------------------------------------------------------------------
# selftest
# ---------------------------------------------------------------------------
def _build(free_rows, header=("date", "actor", "action")):
    """Build a valid register in memory from lists of free fields."""
    rows, prev = [], ZERO
    for free in free_rows:
        h = compute_row_hash(prev, list(free))
        rows.append(list(free) + [prev, h])
        prev = h
    return list(header) + HASH_COLUMNS, rows


def run_selftest():
    out = []

    def expect_fail(name, header, rows, code, **kw):
        res = check_rows(header, rows, **kw)
        found = any(r[0] == "FAIL" and r[1] == code for r in res)
        out.append(("PASS" if found else "FAIL", "SELFTEST",
                    "%s: %s" % (name, "detected as %s" % code if found else "NOT detected (planted defect missed)")))

    data = [["2026-01-01", "alice", "opened ACME-001"], ["2026-01-02", "bob", "sent draft"],
            ["2026-01-03", "alice", "closed"], ["2026-01-04", "carol", "reopened"]]
    header, good = _build(data)
    res = check_rows(header, good)
    ok = all(r[0] != "FAIL" for r in res) and any(r[1] == "CHAIN" for r in res)
    out.append(("PASS" if ok else "FAIL", "SELFTEST", "clean register passes"))
    res = check_rows(header, [])
    out.append(("PASS" if all(r[0] != "FAIL" for r in res) else "FAIL", "SELFTEST", "empty register passes"))

    edited = [list(r) for r in good]
    edited[1][2] = "never sent"
    expect_fail("edited field", header, edited, "HASH")

    deleted_mid = [r for k, r in enumerate(good) if k != 1]
    expect_fail("deleted middle row", header, deleted_mid, "PREV")

    deleted_first = good[1:]
    expect_fail("deleted first row", header, deleted_first, "PREV")

    reordered = [good[0], good[2], good[1], good[3]]
    expect_fail("reordered rows", header, reordered, "PREV")

    truncated = [r[:-1] for r in good]
    expect_fail("hash column truncated (row_hash removed)", header, truncated, "HASHCOL")

    truncated2 = [r[:-2] for r in good]
    expect_fail("both hash columns removed", header, truncated2, "HASHCOL")

    emptied = [list(r) for r in good]
    emptied[2][-1] = ""
    expect_fail("row_hash emptied", header, emptied, "HASHCOL")

    upper = [list(r) for r in good]
    upper[0][-1] = upper[0][-1].upper()
    expect_fail("hash not lowercase hex", header, upper, "HASHCOL")

    inserted = list(good)
    forged_free = ["2026-01-05", "mallory", "backdated"]
    inserted.insert(2, forged_free + [good[0][-1], compute_row_hash(good[0][-1], forged_free)])
    expect_fail("forged row inserted", header, inserted, "PREV")

    extra = [list(r) + ["x"] for r in good]
    expect_fail("extra column", header, extra, "ROWLEN")

    expect_fail("wrong header", ["a", "b", "prev_hash"], good, "HEADER")

    pipe_rows = [list(r) for r in good]
    pipe_rows[0][1] = "ali|ce"
    expect_fail("pipe inside a field", header, pipe_rows, "FIELD")

    head = good[-1][-1]
    expect_fail("tail row removed (caught only with the recorded head)", header, good[:-1], "HEAD",
                expect_head=head)
    expect_fail("tail row removed (caught only with the recorded row count)", header, good[:-1], "ROWS",
                expect_rows=len(good))
    res = check_rows(header, good, expect_head=head, expect_rows=len(good))
    out.append(("PASS" if all(r[0] != "FAIL" for r in res) else "FAIL", "SELFTEST",
                "recorded head and row count accepted when unchanged"))

    # Documented limit: without a recorded head, tail deletion is NOT detectable.
    res = check_rows(header, good[:-1])
    silent = all(r[0] != "FAIL" for r in res)
    out.append(("PASS" if silent else "FAIL", "SELFTEST",
                "documented limit confirmed: tail deletion is invisible without --expect-head"))

    # file round trip including CRLF line endings and a BOM
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "r.csv")
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\r\n")
        w.writerow(header)
        w.writerows(good)
        with open(path, "w", encoding="utf-8-sig", newline="") as fh:
            fh.write(buf.getvalue())
        res = check_file(path)
        out.append(("PASS" if all(r[0] != "FAIL" for r in res) else "FAIL", "SELFTEST",
                    "CRLF + BOM file passes"))
    return out


def _emit(results, stream=None):
    stream = stream or sys.stdout
    for level, code, msg in results:
        stream.write("%s %s %s\n" % (level, code, msg))


def exit_code(results, strict=False):
    if any(r[0] == "FAIL" for r in results):
        return 1
    if strict and any(r[0] == "WARN" for r in results):
        return 1
    return 0


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        prog="register_check.py",
        description="Verify an append-only hash-chained register. Detects edits, deleted rows, reordering and "
                    "truncated hash columns. Tail deletion needs --expect-head or --expect-rows. "
                    "Exit: 0 ok, 1 FAIL, 2 usage/IO error.")
    ap.add_argument("register", nargs="?", help="register CSV (last two columns prev_hash,row_hash)")
    ap.add_argument("--expect-head", help="head (last row_hash) recorded elsewhere; detects removed tail rows")
    ap.add_argument("--expect-rows", type=int, help="number of data rows recorded elsewhere")
    ap.add_argument("--strict", action="store_true", help="WARN lines also give exit code 1")
    ap.add_argument("--selftest", action="store_true", help="plant defects, exit 0 only if all are caught")
    args = ap.parse_args(argv)
    if args.selftest:
        res = run_selftest()
        _emit(res)
        ok = all(r[0] == "PASS" for r in res)
        print("%s SELFTEST %d checks" % ("PASS" if ok else "FAIL", len(res)))
        return 0 if ok else 1
    if not args.register:
        ap.print_usage(sys.stderr)
        print("error: give a REGISTER.csv or --selftest", file=sys.stderr)
        return 2
    try:
        res = check_file(args.register, args.expect_head, args.expect_rows)
    except (OSError, UnicodeDecodeError) as exc:
        print("cannot read %s: %s" % (args.register, exc), file=sys.stderr)
        return 2
    _emit(res)
    return exit_code(res, args.strict)


if __name__ == "__main__":
    sys.exit(main())
