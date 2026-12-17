#!/usr/bin/env python3
"""csv_adapter.py - map a company's CSV export to the normalized product-list CSV.

Python 3.9+, standard library only. Not legal advice.

Usage:  csv_adapter.py MAPPING.yaml INPUT.csv [--out OUT.csv] [--strict]
        csv_adapter.py --selftest

Normalized columns (always written, in this order):
  product_code,description,material,quantity,unit,origin_country,supplier_code,hs_code

MAPPING.yaml (restricted YAML subset, see adapters/csv/README.md):
  delimiter: semicolon      # comma | semicolon | tab | pipe | a single character   (default comma)
  encoding: utf-8           # utf-8 | utf-8-sig | cp1252 | latin-1 | ...            (default utf-8)
  decimal: comma            # comma | dot (or , .): how numbers in the INPUT are written (default dot)
  product_code: Artikelnr   # normalized column: name of the source column that feeds it
  description: Bezeichnung
  ...                       # unmapped normalized columns are written empty (never invented)

Checks: a mapped source column that is not in the input FAILs; input columns that are not
mapped are reported (WARN UNMAPPED_COLUMN); an empty or duplicate product_code, a quantity that
is not a number, and a row with too many fields FAIL; a malformed country code or HS code
WARNs.  A cell that a spreadsheet would run as a formula (it starts with = or @, or with + or -
and is not a plain number) WARNs as FORMULA_CELL and is copied unchanged: read the output as
text, do not double-click it into a spreadsheet.  Nothing is guessed: an empty cell stays empty.
With FAIL nothing is written.  --out is refused (exit 2) when it names the input or the mapping.
Without --out the CSV goes to stdout and the PASS/WARN/FAIL lines go to stderr.

Exit: 0 ok, 1 FAIL, 2 usage/IO error.
"""
from __future__ import annotations

import argparse
import csv
import io
import os
import re
import sys

NORMALIZED = ["product_code", "description", "material", "quantity", "unit", "origin_country", "supplier_code", "hs_code"]
SETTINGS = ["delimiter", "encoding", "decimal"]
_DELIMS = {"comma": ",", "semicolon": ";", "tab": "\t", "pipe": "|", ",": ",", ";": ";", "|": "|", "\t": "\t", "\\t": "\t"}
_DECIMALS = {"comma": ",", "dot": ".", "point": ".", ",": ",", ".": "."}
_COUNTRY = re.compile(r"^[A-Z]{2}$")
_HS = re.compile(r"^\d{4,10}$")
_PLAIN_NUMBER = re.compile(r"^[+-]?\d[\d.,\s]*$")


def formula_like(value):
    """True when a spreadsheet would treat *value* as a formula (CSV formula injection)."""
    if not value:
        return False
    if value[0] in "=@\t\r":
        return True
    return value[0] in "+-" and not _PLAIN_NUMBER.match(value)


def same_file(a, b):
    """True when two paths name the same file (the second may not exist yet)."""
    try:
        if os.path.exists(a) and os.path.exists(b) and os.path.samefile(a, b):
            return True
    except OSError:
        pass
    norm = lambda p: os.path.normcase(os.path.realpath(p))   # noqa: E731
    return norm(a) == norm(b)


class MappingError(Exception):
    pass


def _text(v):
    if v is None:
        return ""
    return str(v).strip()


def parse_mapping(raw):
    """Validate a mapping dict (as loaded from YAML). Returns a dict with keys
    delimiter, encoding, decimal, columns {normalized: source}. Raises MappingError."""
    if not isinstance(raw, dict):
        raise MappingError("mapping must be a mapping of key: value")
    unknown = [k for k in raw if k not in NORMALIZED and k not in SETTINGS]
    if unknown:
        raise MappingError("unknown mapping key(s): %s (normalized columns: %s; settings: %s)"
                           % (", ".join(unknown), ",".join(NORMALIZED), ",".join(SETTINGS)))
    delim_txt = _text(raw.get("delimiter", "comma")) or "comma"
    if delim_txt.lower() in _DELIMS:
        delim = _DELIMS[delim_txt.lower()]
    elif len(delim_txt) == 1:
        delim = delim_txt
    else:
        raise MappingError("delimiter %r not understood (comma, semicolon, tab, pipe or one character)" % delim_txt)
    dec_txt = _text(raw.get("decimal", "dot")) or "dot"
    if dec_txt.lower() not in _DECIMALS:
        raise MappingError("decimal %r not understood (comma or dot)" % dec_txt)
    columns = {}
    for norm in NORMALIZED:
        if norm in raw and _text(raw[norm]):
            if isinstance(raw[norm], (list, dict)):
                raise MappingError("%s must name one source column" % norm)
            columns[norm] = _text(raw[norm])
    if "product_code" not in columns:
        raise MappingError("product_code must be mapped to a source column")
    sources = list(columns.values())
    dup = {s for s in sources if sources.count(s) > 1}
    if dup:
        raise MappingError("one source column feeds several normalized columns: %s" % ", ".join(sorted(dup)))
    if delim == _DECIMALS[dec_txt.lower()]:
        raise MappingError("delimiter and decimal separator cannot be the same character")
    return {"delimiter": delim, "encoding": _text(raw.get("encoding", "utf-8")) or "utf-8",
            "decimal": _DECIMALS[dec_txt.lower()], "columns": columns}


def normalise_number(text, decimal):
    """Return a canonical decimal string ('1234.5'), '' for an empty cell, or None if *text* is not a number.
    Thousands separators are accepted only in proper groups of three ("1.250,5" with decimal ',')."""
    t = text.strip().replace("\u00a0", " ")
    if not t:
        return ""
    t = t.replace(" ", "").replace("'", "")
    sign = ""
    if t[0] in "+-":
        sign, t = ("-" if t[0] == "-" else ""), t[1:]
    thousands = "." if decimal == "," else ","
    d, tr = re.escape(decimal), re.escape(thousands)
    if re.fullmatch(r"\d+(?:%s\d+)?" % d, t):
        pass
    elif re.fullmatch(r"\d{1,3}(?:%s\d{3})+(?:%s\d+)?" % (tr, d), t):
        t = t.replace(thousands, "")
    else:
        return None
    t = t.replace(decimal, ".")
    if "." in t:
        t = t.rstrip("0").rstrip(".") or "0"
    return sign + t if t != "0" else "0"


def convert(mapping, header, rows):
    """mapping: result of parse_mapping. header: list of input column names; rows: list of lists.
    Returns (out_rows, results) where out_rows is a list of lists in NORMALIZED order, or None on FAIL."""
    res = []
    cols = mapping["columns"]
    by_exact = {h.strip(): i for i, h in enumerate(header)}
    by_fold = {}
    for i, h in enumerate(header):
        by_fold.setdefault(h.strip().casefold(), []).append(i)
    pos = {}
    for norm, src in cols.items():
        if src in by_exact:
            pos[norm] = by_exact[src]
        elif len(by_fold.get(src.casefold(), [])) == 1:
            pos[norm] = by_fold[src.casefold()][0]
        else:
            res.append(("FAIL", "MISSING_SOURCE", "mapped source column %r (for %s) is not in the input; columns found: %s"
                        % (src, norm, ", ".join(h.strip() for h in header))))
    used = set(pos.values())
    unmapped = [h.strip() for i, h in enumerate(header) if i not in used]
    if unmapped:
        res.append(("WARN", "UNMAPPED_COLUMN", "input columns not mapped (ignored): %s" % ", ".join(unmapped)))
    notmapped = [n for n in NORMALIZED if n not in cols]
    if notmapped:
        res.append(("WARN", "EMPTY_TARGET", "normalized columns left empty (no mapping): %s" % ", ".join(notmapped)))
    if any(r[0] == "FAIL" for r in res):
        return None, res

    out, seen = [], {}
    n_fail_rows = 0
    for n, row in enumerate(rows, start=2):
        if len(row) > len(header):
            res.append(("FAIL", "ROW_LENGTH", "input line %d has %d fields, header has %d (wrong delimiter or unquoted text?)"
                        % (n, len(row), len(header))))
            continue
        row = list(row) + [""] * (len(header) - len(row))
        rec = {norm: row[pos[norm]].strip() if norm in pos else "" for norm in NORMALIZED}
        code = rec["product_code"]
        if not code:
            res.append(("FAIL", "EMPTY_CODE", "input line %d: product_code is empty" % n))
            continue
        if code.lower() in seen:
            res.append(("FAIL", "DUP_CODE", "input line %d: product_code %r already appears on line %d" % (n, code, seen[code.lower()])))
            continue
        seen[code.lower()] = n
        if rec["quantity"]:
            q = normalise_number(rec["quantity"], mapping["decimal"])
            if q is None:
                res.append(("FAIL", "BAD_QUANTITY", "input line %d (%s): quantity %r is not a number (decimal separator is %r)"
                            % (n, code, rec["quantity"], mapping["decimal"])))
                continue
            rec["quantity"] = q
        if rec["origin_country"]:
            c = rec["origin_country"].upper()
            rec["origin_country"] = c
            if not _COUNTRY.match(c):
                res.append(("WARN", "BAD_COUNTRY", "input line %d (%s): origin_country %r is not a two-letter code" % (n, code, c)))
        if rec["hs_code"]:
            digits = re.sub(r"[ .\-]", "", rec["hs_code"])
            rec["hs_code"] = digits
            if not _HS.match(digits):
                res.append(("WARN", "BAD_HS", "input line %d (%s): hs_code %r is not 4 to 10 digits" % (n, code, digits)))
        for c in NORMALIZED:
            if formula_like(rec[c]):
                res.append(("WARN", "FORMULA_CELL", "input line %d: %s starts like a spreadsheet formula (%r); "
                            "copied unchanged, open the output as text" % (n, c, rec[c][:40])))
        out.append([rec[c] for c in NORMALIZED])
    if not rows:
        res.append(("FAIL", "NO_ROWS", "input has a header but no data rows"))
    if any(r[0] == "FAIL" for r in res):
        return None, res
    empties = {c: sum(1 for r in out if not r[i]) for i, c in enumerate(NORMALIZED) if c in cols}
    missing = ["%s (%d)" % (c, k) for c, k in empties.items() if k and c != "product_code"]
    if missing:
        res.append(("WARN", "EMPTY_VALUES", "mapped columns with empty cells: %s" % ", ".join(missing)))
    res.append(("PASS", "MAPPED", "%d rows, %d of %d normalized columns mapped" % (len(out), len(cols), len(NORMALIZED))))
    return out, res


def read_input(path, mapping):
    """Return (header, rows) read with the mapping's encoding and delimiter."""
    enc = mapping["encoding"]
    if enc.lower().replace("_", "-") in ("utf-8", "utf8"):
        enc = "utf-8-sig"
    with open(path, "r", encoding=enc, newline="") as fh:
        text = fh.read()
    records = [r for r in csv.reader(io.StringIO(text, newline=""), delimiter=mapping["delimiter"]) if r and any(c.strip() for c in r)]
    if not records:
        return [], []
    return records[0], records[1:]


def write_csv(rows, stream_or_path):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(NORMALIZED)
    w.writerows(rows)
    if hasattr(stream_or_path, "write"):
        stream_or_path.write(buf.getvalue())
    else:
        with open(stream_or_path, "w", encoding="utf-8", newline="") as fh:
            fh.write(buf.getvalue())


def run_selftest():
    out = []
    base = {"delimiter": "semicolon", "decimal": "comma", "product_code": "Art", "description": "Desc",
            "quantity": "Qty", "unit": "Unit", "origin_country": "Origin", "hs_code": "HS"}
    header = ["Art", "Desc", "Qty", "Unit", "Origin", "HS", "Internal note"]
    good_rows = [["ACME-001", "Pallet", "1.250,5", "pcs", "de", "4415.20", "x"],
                 ["ACME-002", "Collar", "10", "pcs", "PL", "441520", ""]]

    def expect(name, level, code, raw=None, hdr=None, rows=None):
        try:
            m = parse_mapping(raw if raw is not None else base)
            _, res = convert(m, hdr if hdr is not None else header, rows if rows is not None else good_rows)
        except MappingError as exc:
            res = [("FAIL", "MAPPING", str(exc))]
        found = any(r[0] == level and r[1] == code for r in res)
        out.append(("PASS" if found else "FAIL", "SELFTEST",
                    "%s: %s" % (name, ("detected as %s %s" % (level, code)) if found else "NOT detected (planted defect missed)")))

    m = parse_mapping(base)
    rows, res = convert(m, header, good_rows)
    ok = rows is not None and rows[0] == ["ACME-001", "Pallet", "", "1250.5", "pcs", "DE", "", "441520"] \
        and rows[1][3] == "10" and not any(r[0] == "FAIL" for r in res)
    out.append(("PASS" if ok else "FAIL", "SELFTEST", "clean mapping: decimal comma, country upper-cased, HS dots removed"))
    out.append(("PASS" if any(r[1] == "UNMAPPED_COLUMN" and "Internal note" in r[2] for r in res) else "FAIL",
                "SELFTEST", "unmapped input column is reported"))
    expect("source column missing in the input", "FAIL", "MISSING_SOURCE", hdr=["Art", "Desc"])
    expect("duplicate product_code", "FAIL", "DUP_CODE", rows=good_rows + [list(good_rows[0])])
    expect("empty product_code", "FAIL", "EMPTY_CODE", rows=[["", "x", "1", "pcs", "DE", "4415", ""]])
    expect("quantity not a number", "FAIL", "BAD_QUANTITY", rows=[["ACME-001", "x", "ten", "pcs", "DE", "4415", ""]])
    expect("dot decimal read with a decimal-comma mapping", "FAIL", "BAD_QUANTITY",
           rows=[["ACME-001", "x", "1.5.5", "pcs", "DE", "4415", ""]])
    expect("row with too many fields (wrong delimiter)", "FAIL", "ROW_LENGTH", rows=[["ACME-001"] + ["x"] * 9])
    expect("no data rows", "FAIL", "NO_ROWS", rows=[])
    expect("bad country code", "WARN", "BAD_COUNTRY", rows=[["ACME-001", "x", "1", "pcs", "Germany", "4415", ""]])
    expect("bad HS code", "WARN", "BAD_HS", rows=[["ACME-001", "x", "1", "pcs", "DE", "44", ""]])
    expect("cell that a spreadsheet would run as a formula", "WARN", "FORMULA_CELL",
           rows=[["ACME-001", '=HYPERLINK("https://example.com","x")', "1", "pcs", "DE", "4415", ""]])
    out.append(("PASS" if formula_like("@SUM(A1)") and formula_like("-2+3") and not formula_like("-3,5")
                and not formula_like("Pallet") else "FAIL", "SELFTEST", "formula-like cells told apart from plain numbers"))
    expect("two normalized columns from one source column", "FAIL", "MAPPING", raw=dict(base, unit="Qty"))
    expect("product_code not mapped", "FAIL", "MAPPING", raw={"delimiter": "semicolon", "description": "Desc"})
    expect("unknown mapping key", "FAIL", "MAPPING", raw=dict(base, colour="Col"))
    expect("delimiter equal to decimal separator", "FAIL", "MAPPING", raw=dict(base, delimiter="comma"))
    expect("case-insensitive match of the header", "WARN", "EMPTY_TARGET", hdr=["art", "Desc", "Qty", "Unit", "Origin", "HS", "N"])
    for text, dec, want in (("1.234,50", ",", "1234.5"), ("1,234.50", ".", "1234.5"), ("0,5", ",", "0.5"),
                            ("1 000", ",", "1000"), ("-3", ".", "-3"), ("12abc", ",", None), ("1,2,3", ",", None)):
        got = normalise_number(text, dec)
        out.append(("PASS" if got == want else "FAIL", "SELFTEST", "number %r (decimal %r) -> %r" % (text, dec, got)))
    return out


def _emit(results, stream):
    for level, code, msg in results:
        stream.write("%s %s %s\n" % (level, code, msg))


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        prog="csv_adapter.py",
        description="Map a company's CSV export to the normalized product-list CSV "
                    "(%s). Exit: 0 ok, 1 FAIL, 2 usage/IO error." % ",".join(NORMALIZED))
    ap.add_argument("mapping", nargs="?", help="mapping YAML (restricted subset)")
    ap.add_argument("input", nargs="?", help="the export to convert")
    ap.add_argument("--out", help="output CSV (default: stdout, with the PASS/WARN/FAIL lines on stderr)")
    ap.add_argument("--strict", action="store_true", help="WARN lines also give exit code 1")
    ap.add_argument("--selftest", action="store_true", help="plant defects, exit 0 only if all are caught")
    args = ap.parse_args(argv)
    if args.selftest:
        res = run_selftest()
        _emit(res, sys.stdout)
        ok = all(r[0] == "PASS" for r in res)
        print("%s SELFTEST %d checks" % ("PASS" if ok else "FAIL", len(res)))
        return 0 if ok else 1
    if not args.mapping or not args.input:
        ap.print_usage(sys.stderr)
        print("error: give MAPPING.yaml and INPUT.csv (or --selftest)", file=sys.stderr)
        return 2
    if args.out:
        for label, path in (("input", args.input), ("mapping", args.mapping)):
            if same_file(args.out, path):
                print("error: --out names the %s file (%s); refusing to overwrite it" % (label, path), file=sys.stderr)
                return 2
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        import miniyaml
        raw = miniyaml.load(args.mapping)
        mapping = parse_mapping(raw)
        header, rows = read_input(args.input, mapping)
    except MappingError as exc:
        print("FAIL MAPPING %s" % exc, file=sys.stderr if not args.out else sys.stdout)
        return 1
    except ValueError as exc:   # includes miniyaml.MiniYamlError and UnicodeDecodeError
        if isinstance(exc, UnicodeDecodeError):
            print("FAIL ENCODING cannot decode %s: %s (set 'encoding:' in the mapping)" % (args.input, exc),
                  file=sys.stderr if not args.out else sys.stdout)
            return 1
        print("FAIL MAPPING_YAML %s: %s" % (args.mapping, exc), file=sys.stderr if not args.out else sys.stdout)
        return 1
    except (OSError, LookupError, ImportError) as exc:   # LookupError: unknown encoding name
        print("cannot read input: %s" % exc, file=sys.stderr)
        return 2
    if not header:
        print("FAIL NO_ROWS input file is empty", file=sys.stderr if not args.out else sys.stdout)
        return 1
    out_rows, res = convert(mapping, header, rows)
    diag = sys.stdout if args.out else sys.stderr
    _emit(res, diag)
    failed = out_rows is None
    if not failed:
        try:
            write_csv(out_rows, args.out if args.out else sys.stdout)
        except OSError as exc:
            print("cannot write output: %s" % exc, file=sys.stderr)
            return 2
        if args.out:
            print("PASS WRITTEN %s" % args.out)
    if failed or (args.strict and any(r[0] == "WARN" for r in res)):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
