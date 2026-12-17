#!/usr/bin/env python3
"""register_append.py - append one row to a hash-chained, append-only register.

Python 3.9+, standard library only. Not legal advice.

The register is a CSV whose last two columns are ``prev_hash,row_hash``
(see docs/DESIGN.md).  This script never edits or deletes an existing row: it
verifies the whole chain first (refusing to append to a broken one), computes the
new hash and writes one new line.  Corrections are new rows.

Usage:
  register_append.py REGISTER.csv --values "2026-01-01,alice,opened ACME-001"
  register_append.py NEW.csv --header "date,actor,action" --values "..."   # creates the register
Free fields must not contain '|' or line breaks.  Values are parsed as one CSV
line, so quote a field that contains a comma: --values '2026-01-01,alice,"a, b"'.
A value that a spreadsheet would run as a formula (it starts with = or @, or with
+ or - and is not a plain number) is written unchanged, because the hash covers the
exact text, and reported as WARN FORMULA: open the register as text.  With
--strict such a value is refused (FAIL FORMULA) and nothing is written, so exit 1
never leaves a row behind.

On success it prints the new head hash: store it outside the file (a ticket, a
signed email, a second register) and pass it to register_check.py --expect-head
to detect the removal of the last rows, which the chain alone cannot see.

Output lines: PASS|WARN|FAIL <CODE> <message>.   Exit: 0 ok, 1 FAIL, 2 usage/IO error.
"""
from __future__ import annotations

import argparse
import csv
import io
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import register_check as rc  # noqa: E402  (same folder)


def parse_values(text):
    rows = list(csv.reader(io.StringIO(text)))
    if len(rows) != 1:
        raise ValueError("--values must be a single CSV line")
    return rows[0]


_PLAIN_NUMBER = re.compile(r"^[+-]?\d[\d.,\s]*$")


def formula_like(value):
    """True when a spreadsheet would treat *value* as a formula (CSV formula injection)."""
    if not value:
        return False
    if value[0] in "=@\t":
        return True
    return value[0] in "+-" and not _PLAIN_NUMBER.match(value)


def _ends_with_newline(path):
    with open(path, "rb") as fh:
        fh.seek(0, os.SEEK_END)
        if fh.tell() == 0:
            return True
        fh.seek(-1, os.SEEK_END)
        return fh.read(1) in (b"\n", b"\r")


def append_row(path, values, header=None, strict=False):
    """Append *values* (list of str). Returns a list of (level, code, message).

    With *strict*, a formula-like value is refused before anything is written."""
    res = []
    for v in values:
        if "|" in v or "\n" in v or "\r" in v:
            return [("FAIL", "FIELD", "a value contains '|' or a line break (ambiguous hash input): %r" % v[:30])]
    if strict:
        for v in values:
            if formula_like(v):
                return [("FAIL", "FORMULA", "value %r starts like a spreadsheet formula: nothing was written "
                         "(--strict)" % v[:30])]
    if not os.path.exists(path):
        if not header:
            return [("FAIL", "NOHEADER", "register does not exist: pass --header \"col1,col2,...\" to create it")]
        cols = [c.strip() for c in parse_values(header)]
        if not cols or any(not c for c in cols) or any(c in rc.HASH_COLUMNS for c in cols):
            return [("FAIL", "HEADER", "--header needs non-empty free column names (not prev_hash/row_hash)")]
        if len(values) != len(cols):
            return [("FAIL", "VALUES", "got %d values, header has %d free columns" % (len(values), len(cols)))]
        with open(path, "w", encoding="utf-8", newline="") as fh:
            csv.writer(fh, lineterminator="\n").writerow(cols + rc.HASH_COLUMNS)
        res.append(("PASS", "CREATED", "new register with %d free columns" % len(cols)))
    elif header:
        return [("FAIL", "HEADER", "register already exists: do not pass --header")]

    head_cols, rows = rc.read_register(path)
    chain = rc.check_rows(head_cols, rows)
    if any(r[0] == "FAIL" for r in chain):
        return res + chain + [("FAIL", "REFUSED", "the existing chain is broken: nothing was appended")]
    n_free = len(head_cols) - 2
    if len(values) != n_free:
        return res + [("FAIL", "VALUES", "got %d values, the register has %d free columns (%s)"
                       % (len(values), n_free, ",".join(head_cols[:-2])))]
    prev = rows[-1][-1] if rows else rc.ZERO
    new_hash = rc.compute_row_hash(prev, values)
    lead = "" if _ends_with_newline(path) else "\n"
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerow(list(values) + [prev, new_hash])
    with open(path, "a", encoding="utf-8", newline="") as fh:
        fh.write(lead + buf.getvalue())
    for v in values:
        if formula_like(v):
            res.append(("WARN", "FORMULA", "value %r starts like a spreadsheet formula; written unchanged, "
                        "open the register as text" % v[:30]))
    res.append(("PASS", "APPENDED", "row %d written, head=%s" % (len(rows) + 1, new_hash)))
    return res


def run_selftest():
    out = []

    def check(name, cond, detail=""):
        out.append(("PASS" if cond else "FAIL", "SELFTEST", "%s%s" % (name, (": " + detail) if detail else "")))

    def failed(res, code):
        return any(r[0] == "FAIL" and r[1] == code for r in res)

    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "reg.csv")
        r = append_row(p, ["2026-01-01", "alice", "opened"], header="date,actor,action")
        check("create + first append", not failed(r, "HEADER") and os.path.exists(p)
              and any(x[1] == "APPENDED" for x in r))
        append_row(p, ["2026-01-02", "bob", "sent, with comma"])
        append_row(p, ["2026-01-03", "alice", "closed"])
        r = rc.check_file(p)
        check("chain of 3 rows verifies", all(x[0] != "FAIL" for x in r) and any(x[1] == "CHAIN" for x in r))

        check("wrong number of values refused", failed(append_row(p, ["only", "two"]), "VALUES"))
        check("pipe in a value refused", failed(append_row(p, ["a|b", "x", "y"]), "FIELD"))
        check("line break in a value refused", failed(append_row(p, ["a\nb", "x", "y"]), "FIELD"))
        r = append_row(p, ["2026-01-03", "alice", "=HYPERLINK(\"https://example.com\",\"x\")"])
        check("formula-like value is reported", any(x[0] == "WARN" and x[1] == "FORMULA" for x in r)
              and all(x[0] != "FAIL" for x in rc.check_file(p)))
        check("missing file without --header refused", failed(append_row(os.path.join(tmp, "none.csv"), ["a"]), "NOHEADER"))
        check("--header on an existing register refused", failed(append_row(p, ["a", "b", "c"], header="x,y,z"), "HEADER"))

        # tamper, then try to append: must refuse and not write
        with open(p, "r", encoding="utf-8", newline="") as fh:
            text = fh.read()
        tampered = os.path.join(tmp, "tampered.csv")
        with open(tampered, "w", encoding="utf-8", newline="") as fh:
            fh.write(text.replace("closed", "reopened", 1))
        size = os.path.getsize(tampered)
        r = append_row(tampered, ["2026-01-04", "eve", "x"])
        check("append to an edited register refused", failed(r, "REFUSED") and os.path.getsize(tampered) == size)

        lines = text.splitlines(True)
        deleted = os.path.join(tmp, "deleted.csv")
        with open(deleted, "w", encoding="utf-8", newline="") as fh:
            fh.write("".join(lines[:2] + lines[3:]))
        strict_reg = os.path.join(tmp, "strict.csv")
        r = append_row(strict_reg, ["2026-01-01", "alice", "=SUM(A1)"], header="date,actor,action", strict=True)
        check("strict refuses a formula-like value and writes nothing",
              failed(r, "FORMULA") and not os.path.exists(strict_reg))

        check("append to a register with a deleted row refused",
              failed(append_row(deleted, ["2026-01-04", "eve", "x"]), "REFUSED"))

        # file without trailing newline still appends cleanly
        nonl = os.path.join(tmp, "nonl.csv")
        with open(nonl, "w", encoding="utf-8", newline="") as fh:
            fh.write(text.rstrip("\r\n"))
        append_row(nonl, ["2026-01-09", "zed", "after no-newline"])
        check("append after missing trailing newline", all(x[0] != "FAIL" for x in rc.check_file(nonl)))
    return out


def _emit(results):
    for level, code, msg in results:
        sys.stdout.write("%s %s %s\n" % (level, code, msg))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        prog="register_append.py",
        description="Append one row to a hash-chained append-only register after verifying the chain. "
                    "Exit: 0 ok, 1 FAIL, 2 usage/IO error.")
    ap.add_argument("register", nargs="?", help="register CSV (last two columns prev_hash,row_hash)")
    ap.add_argument("--values", help='the free fields as one CSV line, e.g. "2026-01-01,alice,opened"')
    ap.add_argument("--header", help='create the register with these free columns, e.g. "date,actor,action"')
    ap.add_argument("--strict", action="store_true", help="WARN lines give exit 1; a formula-like value is refused and nothing is written")
    ap.add_argument("--selftest", action="store_true", help="plant defects, exit 0 only if all are caught")
    args = ap.parse_args(argv)
    if args.selftest:
        res = run_selftest()
        _emit(res)
        ok = all(r[0] == "PASS" for r in res)
        print("%s SELFTEST %d checks" % ("PASS" if ok else "FAIL", len(res)))
        return 0 if ok else 1
    if not args.register or args.values is None:
        ap.print_usage(sys.stderr)
        print("error: give REGISTER.csv and --values (or --selftest)", file=sys.stderr)
        return 2
    try:
        values = parse_values(args.values)
        res = append_row(args.register, values, args.header, strict=args.strict)
    except (OSError, UnicodeDecodeError, ValueError, csv.Error) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    _emit(res)
    return rc.exit_code(res, args.strict)


if __name__ == "__main__":
    sys.exit(main())
