#!/usr/bin/env python3
"""facts_check - validate a facts.csv against the fact rules in docs/DESIGN.md (principle 2).

Python 3.9+, standard library only.  Not legal advice: this tool checks the
*form and provenance* of facts; it never decides what is legally true.

Columns (header required):
  id,claim,status,source_url,locator,excerpt,excerpt_sha256,last_verified,verified_by,volatile,publishable
Optional columns (may be absent from the header):
  kind    'fact' (the default when the column or the cell is empty) or 'absence'
  scope   what the absence covers: the product, the archive that was checked, the date (required for an absence)

Rules enforced
  all rows     id present, unique (case-insensitive), made of letters/digits/_ . -;
               status is VERIFIED|INFERRED|MISSING (upper case); volatile and
               publishable are yes|no; every row has the right number of columns.
  VERIFIED     claim, https source_url, locator and excerpt present;
               excerpt_sha256 == SHA-256 of the UTF-8 excerpt (stripped);
               last_verified is an ISO date, not in the future;
               verified_by is a named person: empty, 'ai', 'agent', 'claude', 'bot'
               (also 'assistant', 'llm' and any name containing the words agent,
               claude, bot, assistant, llm, gpt, chatgpt, copilot, codex, gemini)
               is a FAIL - only a human verifies.  The word list catches the
               common slip, not a determined one: it cannot tell who typed a name;
               expiry: age > --max-age days (default 90), or > --volatile-age days
               (default 60) when volatile=yes, is a FAIL (age == limit is still valid).
  absence      a VERIFIED row with kind=absence: a person declares that something does NOT exist ("no third-party test
               report for pallet X in our archive"). claim, scope, the quoted declaration (excerpt) and its hash,
               verified_by (a person) and last_verified are required; source_url and locator are not (there is
               nothing to link to), but a source_url that is given must be https. It expires on the short (volatile)
               clock whatever the volatile cell says, because a document may arrive tomorrow. draft_gate lets only
               an absence fact back a sentence that says something is not available, and never lets an absence fact
               back a positive claim.
  INFERRED     publishable=yes is a FAIL (an inferred value is never published).
  MISSING      a non-empty claim is a FAIL; publishable=yes is a FAIL.
  INFERRED and MISSING rows that carry both an excerpt and an excerpt_sha256 must
               also match (FACTS_HASH_MISMATCH): a quoted text is never edited silently.

A fact is *citable* (usable by draft_gate via [fact:ID]) only when it is VERIFIED
and its row has no FAIL at all. Its kind (fact or absence) travels with it.

Output lines: ``PASS|WARN|FAIL <CODE> <message>``.
Exit codes: 0 no FAIL (and no WARN with --strict), 1 any FAIL (or WARN with --strict),
2 usage / IO error.
"""
import argparse
import csv
import hashlib
import io
import re
import sys
from collections import namedtuple
from datetime import date, timedelta
from urllib.parse import urlparse

FIELDS = ["id", "claim", "status", "source_url", "locator", "excerpt", "excerpt_sha256",
          "last_verified", "verified_by", "volatile", "publishable"]
OPTIONAL_FIELDS = ["kind", "scope"]
KINDS = ("fact", "absence")
STATUSES = ("VERIFIED", "INFERRED", "MISSING")
DEFAULT_MAX_AGE = 90
DEFAULT_VOLATILE_AGE = 60
SOON_DAYS = 14
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]*$")
_AGENT_WORDS = {"agent", "claude", "bot", "assistant", "llm", "gpt", "chatgpt", "copilot", "codex", "gemini"}
_AGENT_TOKEN = re.compile(r"^(gpt|chatgpt|claude|gemini|copilot|codex)[0-9]+$")

Result = namedtuple("Result", "level code message fact_id")
Row = namedtuple("Row", "line fields")
FactState = namedtuple("FactState", "status citable publishable reasons kind", defaults=("fact",))


def excerpt_hash(excerpt):
    """SHA-256 hex of the UTF-8 excerpt, stripped of leading/trailing whitespace."""
    return hashlib.sha256(excerpt.strip().encode("utf-8")).hexdigest()


def is_agent_name(name):
    """True when *name* looks like an AI/agent/bot rather than a person."""
    norm = re.sub(r"[^a-z0-9]+", " ", name.casefold()).strip()
    if norm in ("", "ai"):
        return True
    words = norm.split()
    return bool(set(words) & _AGENT_WORDS) or any(_AGENT_TOKEN.match(w) for w in words)


def parse_date(text):
    """Strict YYYY-MM-DD (the same on every Python version); None when invalid."""
    if not isinstance(text, str) or not re.match(r"^\d{4}-\d{2}-\d{2}$", text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def parse_facts_text(text):
    """Parse CSV text. Return (rows, results); results hold file-level problems.

    Rows with a wrong column count are reported and dropped.
    """
    results = []
    rows = []
    if text.startswith("﻿"):
        text = text[1:]
    reader = csv.reader(io.StringIO(text, newline=""))
    header = None
    header_line = 0
    try:
        for record in reader:
            line = reader.line_num
            if not record or all(not c.strip() for c in record):
                continue
            if header is None:
                header = [c.strip() for c in record]
                header_line = line
                missing = [c for c in FIELDS if c not in header]
                extra = [c for c in header if c not in FIELDS and c not in OPTIONAL_FIELDS]
                if missing:
                    results.append(Result("FAIL", "FACTS_HEADER",
                                          "header (line %d) is missing column(s): %s" % (line, ", ".join(missing)), None))
                if extra:
                    results.append(Result("WARN", "FACTS_HEADER_EXTRA",
                                          "unknown column(s) ignored: %s" % ", ".join(extra), None))
                if len(set(header)) != len(header):
                    results.append(Result("FAIL", "FACTS_HEADER", "duplicate column names in header", None))
                    header = None
                    break
                continue
            if len(record) != len(header):
                results.append(Result("FAIL", "FACTS_ROW_SHAPE",
                                      "line %d: %d fields, header has %d (row skipped)" % (line, len(record), len(header)), None))
                continue
            rows.append(Row(line, {h: v.strip() for h, v in zip(header, record)}))
    except csv.Error as exc:
        results.append(Result("FAIL", "FACTS_CSV", "CSV syntax error: %s" % exc, None))
    if header is None and not any(r.code == "FACTS_HEADER" for r in results):
        results.append(Result("FAIL", "FACTS_HEADER", "no header row found", None))
    if any(r.code == "FACTS_HEADER" and r.level == "FAIL" for r in results):
        return [], results
    return rows, results


def _row_results(row, today, max_age, volatile_age):
    """All findings for one row (excluding duplicate-id handling)."""
    f = row.fields
    rid = f.get("id", "")
    out = []

    def add(level, code, msg):
        out.append(Result(level, code, "line %d (%s): %s" % (row.line, rid or "no id", msg), rid or None))

    if not rid:
        add("FAIL", "FACTS_ID_MISSING", "id is empty")
    elif not _ID_RE.match(rid):
        add("FAIL", "FACTS_ID_FORMAT", "id must use letters, digits, '_', '.', '-' only")
    status = f.get("status", "")
    if status not in STATUSES:
        add("FAIL", "FACTS_STATUS", "status %r must be one of %s (upper case)" % (status, "|".join(STATUSES)))
    for col in ("volatile", "publishable"):
        if f.get(col, "").casefold() not in ("yes", "no"):
            add("FAIL", "FACTS_FLAG", "%s %r must be yes or no" % (col, f.get(col, "")))
    volatile = f.get("volatile", "").casefold() == "yes"
    publishable = f.get("publishable", "").casefold() == "yes"
    claim = f.get("claim", "")

    if status != "VERIFIED":
        excerpt, digest = f.get("excerpt", ""), f.get("excerpt_sha256", "")
        if excerpt and digest and digest.casefold() != excerpt_hash(excerpt):
            add("FAIL", "FACTS_HASH_MISMATCH", "excerpt_sha256 does not match the SHA-256 of the excerpt")

    kind = f.get("kind", "") or "fact"
    if kind not in KINDS:
        add("FAIL", "FACTS_KIND", "kind %r must be one of %s (lower case) or empty" % (kind, "|".join(KINDS)))
    absence = kind == "absence"

    if status == "VERIFIED":
        if not claim:
            add("FAIL", "FACTS_CLAIM_EMPTY", "VERIFIED fact has an empty claim")
        url = f.get("source_url", "")
        parsed = urlparse(url) if url else None
        if not url:
            if not absence:
                add("FAIL", "FACTS_SOURCE_URL", "VERIFIED fact has no source_url")
        elif parsed.scheme != "https" or not parsed.netloc or re.search(r"\s", url):
            add("FAIL", "FACTS_SOURCE_URL", "source_url must be a valid https:// URL, got %r" % url)
        if not f.get("locator", "") and not absence:
            add("FAIL", "FACTS_LOCATOR", "VERIFIED fact has no locator (article/section)")
        if absence and not f.get("scope", ""):
            add("FAIL", "FACTS_SCOPE", "an absence fact needs a scope: what it covers, which archive was checked, when")
        excerpt = f.get("excerpt", "")
        if not excerpt:
            add("FAIL", "FACTS_EXCERPT", "VERIFIED fact has no quoted excerpt" +
                (" (for an absence: the declaration of the person who checked)" if absence else ""))
        digest = f.get("excerpt_sha256", "")
        if not digest:
            add("FAIL", "FACTS_HASH_MISSING", "VERIFIED fact has no excerpt_sha256")
        elif excerpt and digest.casefold() != excerpt_hash(excerpt):
            add("FAIL", "FACTS_HASH_MISMATCH", "excerpt_sha256 does not match the SHA-256 of the excerpt")
        who = f.get("verified_by", "")
        if not who:
            add("FAIL", "FACTS_VERIFIER", "VERIFIED fact has no verified_by (a person must verify)")
        elif is_agent_name(who):
            add("FAIL", "FACTS_VERIFIER", "verified_by %r is not a person; only a human may mark VERIFIED" % who)
        raw_date = f.get("last_verified", "")
        d = parse_date(raw_date)
        if d is None:
            add("FAIL", "FACTS_DATE", "last_verified %r is not an ISO date (YYYY-MM-DD)" % raw_date)
        else:
            age = (today - d).days
            short = volatile or absence     # an absence is always on the short clock
            limit = volatile_age if short else max_age
            if age < 0:
                add("FAIL", "FACTS_DATE_FUTURE", "last_verified %s is in the future" % raw_date)
            elif age > limit:
                add("FAIL", "FACTS_EXPIRED", "verified %d days ago, limit is %d days%s (expired %s)"
                    % (age, limit, " (%s)" % ("absence" if absence else "volatile") if short else "",
                       (d + timedelta(days=limit + 1)).isoformat()))
            elif limit - age <= SOON_DAYS:
                add("WARN", "FACTS_EXPIRING_SOON", "expires in %d day(s) (limit %d days)" % (limit - age, limit))
    elif status == "INFERRED":
        if publishable:
            add("FAIL", "FACTS_INFERRED_PUBLISHABLE", "an INFERRED fact must not be publishable=yes")
        if f.get("verified_by", ""):
            add("WARN", "FACTS_INFERRED_VERIFIER", "INFERRED fact carries verified_by; promote it to VERIFIED or clear it")
    elif status == "MISSING":
        if claim:
            add("FAIL", "FACTS_MISSING_HAS_VALUE", "MISSING fact must have an empty claim (found a value)")
        if publishable:
            add("FAIL", "FACTS_MISSING_PUBLISHABLE", "a MISSING fact must not be publishable=yes")
    return out


def analyze(rows, today, max_age=DEFAULT_MAX_AGE, volatile_age=DEFAULT_VOLATILE_AGE):
    """Check parsed rows. Return (results, index) where index maps id -> FactState."""
    results = []
    index = {}
    seen = {}
    dup_ids = set()
    for row in rows:
        key = row.fields.get("id", "").casefold()
        if key:
            if key in seen:
                dup_ids.add(key)
                results.append(Result("FAIL", "FACTS_DUP_ID",
                                      "line %d: duplicate id %r (first seen on line %d)" % (row.line, row.fields["id"], seen[key]),
                                      row.fields["id"]))
            else:
                seen[key] = row.line
    for row in rows:
        rr = _row_results(row, today, max_age, volatile_age)
        results.extend(rr)
        rid = row.fields.get("id", "")
        fails = [r for r in rr if r.level == "FAIL"]
        duplicate = rid.casefold() in dup_ids
        status = row.fields.get("status", "")
        kind = row.fields.get("kind", "") or "fact"
        citable = status == "VERIFIED" and not fails and not duplicate
        reasons = [r.code for r in fails]
        if duplicate:
            reasons.append("FACTS_DUP_ID")
        if rid and rid not in index:
            index[rid] = FactState(status, citable, row.fields.get("publishable", "").casefold() == "yes", reasons, kind)
        elif rid:
            index[rid] = FactState(status, False, False, reasons + ["FACTS_DUP_ID"], kind)
        if not rr:
            results.append(Result("PASS", "FACTS_ROW_OK", "line %d (%s): %s" % (row.line, rid, status or "?"), rid))
    return results, index


def analyze_text(text, today, max_age=DEFAULT_MAX_AGE, volatile_age=DEFAULT_VOLATILE_AGE):
    rows, file_results = parse_facts_text(text)
    results, index = analyze(rows, today, max_age, volatile_age)
    all_results = file_results + results
    if not rows and not any(r.level == "FAIL" for r in file_results):
        all_results.append(Result("WARN", "FACTS_EMPTY", "no fact rows found", None))
    return all_results, index


def load_facts_file(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        return fh.read()


# --------------------------------------------------------------------------
# selftest
# --------------------------------------------------------------------------
_TODAY = date(2026, 6, 1)


def _good_row(**over):
    excerpt = "Example Pallets Ltd makes pallet ACME-001 from untreated pine."
    row = {
        "id": "ACME-001-MAT", "claim": "Pallet ACME-001 is made of untreated pine",
        "status": "VERIFIED", "source_url": "https://example.com/specs/acme-001",
        "locator": "Section 2", "excerpt": excerpt, "excerpt_sha256": excerpt_hash(excerpt),
        "last_verified": "2026-05-01", "verified_by": "Jane Example", "volatile": "no", "publishable": "yes",
    }
    row.update(over)
    return row


def _rows_to_text(rows, header=None):
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header or FIELDS)
    for r in rows:
        w.writerow([r.get(c, "") for c in (header or FIELDS)])
    return buf.getvalue()


def _planted():
    """(name, rows, expected FAIL code, optional header)."""
    g = _good_row
    d = []
    d.append(("tampered excerpt / hash mismatch", [g(excerpt="Edited text after hashing.")], "FACTS_HASH_MISMATCH"))
    d.append(("missing hash", [g(excerpt_sha256="")], "FACTS_HASH_MISSING"))
    d.append(("http (not https) source", [g(source_url="http://example.com/x")], "FACTS_SOURCE_URL"))
    d.append(("missing source", [g(source_url="")], "FACTS_SOURCE_URL"))
    d.append(("missing locator", [g(locator="")], "FACTS_LOCATOR"))
    d.append(("verified_by 'AI'", [g(verified_by="AI")], "FACTS_VERIFIER"))
    d.append(("verified_by 'Claude'", [g(verified_by="claude")], "FACTS_VERIFIER"))
    d.append(("verified_by 'Bot'", [g(verified_by="Bot")], "FACTS_VERIFIER"))
    d.append(("verified_by 'agent'", [g(verified_by="Agent")], "FACTS_VERIFIER"))
    d.append(("verified_by 'GPT-5'", [g(verified_by="GPT-5")], "FACTS_VERIFIER"))
    d.append(("verified_by 'GitHub Copilot'", [g(verified_by="GitHub Copilot")], "FACTS_VERIFIER"))
    d.append(("verified_by empty", [g(verified_by="")], "FACTS_VERIFIER"))
    d.append(("expired (91 days, non-volatile)", [g(last_verified="2026-03-02")], "FACTS_EXPIRED"))
    d.append(("volatile expired (61 days)", [g(last_verified="2026-04-01", volatile="yes")], "FACTS_EXPIRED"))
    d.append(("INFERRED + publishable", [g(status="INFERRED", publishable="yes")], "FACTS_INFERRED_PUBLISHABLE"))
    d.append(("INFERRED row with an edited excerpt", [g(status="INFERRED", verified_by="", publishable="no",
                                                        excerpt="Edited text after hashing.")], "FACTS_HASH_MISMATCH"))
    d.append(("MISSING with a claim value", [g(status="MISSING", publishable="no")], "FACTS_MISSING_HAS_VALUE"))
    d.append(("duplicate ids", [g(), g(claim="Same id again")], "FACTS_DUP_ID"))
    d.append(("duplicate ids differing in case", [g(), g(id="acme-001-mat")], "FACTS_DUP_ID"))
    d.append(("bad status", [g(status="Verified")], "FACTS_STATUS"))
    d.append(("future date", [g(last_verified="2026-07-01")], "FACTS_DATE_FUTURE"))
    d.append(("non-ISO date", [g(last_verified="01/05/2026")], "FACTS_DATE"))
    d.append(("bad yes/no flag", [g(publishable="maybe")], "FACTS_FLAG"))
    d.append(("empty id", [g(id="")], "FACTS_ID_MISSING"))
    return d


_ABSENCE_STATEMENT = ("Jane Example checked the report archive of Example Pallets Ltd on 2026-05-20: "
                      "no third-party test report exists for pallet ACME-001.")


def _good_absence(**over):
    row = _good_row(id="ACME-001-NOREPORT", claim="No third-party test report exists for pallet ACME-001",
                    source_url="", locator="", excerpt=_ABSENCE_STATEMENT, excerpt_sha256=excerpt_hash(_ABSENCE_STATEMENT),
                    last_verified="2026-05-20", volatile="yes", kind="absence",
                    scope="pallet ACME-001; report archive of Example Pallets Ltd; checked 2026-05-20")
    row.update(over)
    return row


def _planted_absence():
    """(name, rows, expected FAIL code): defects of an absence fact; they need the kind and scope columns."""
    g = _good_absence
    return [
        ("absence without a scope", [g(scope="")], "FACTS_SCOPE"),
        ("absence without the quoted declaration", [g(excerpt="")], "FACTS_EXCERPT"),
        ("absence with a tampered declaration", [g(excerpt="Edited text after hashing.")], "FACTS_HASH_MISMATCH"),
        ("absence declared by 'Claude'", [g(verified_by="Claude")], "FACTS_VERIFIER"),
        ("absence declared by nobody", [g(verified_by="")], "FACTS_VERIFIER"),
        ("absence with an http source", [g(source_url="http://example.com/x")], "FACTS_SOURCE_URL"),
        ("absence 61 days old (short clock, volatile=no)", [g(last_verified="2026-04-01", volatile="no")], "FACTS_EXPIRED"),
        ("unknown kind", [g(kind="absense")], "FACTS_KIND"),
    ]


def run_selftest():
    out = []
    # clean case and boundaries must not FAIL
    good_cases = [
        ("clean VERIFIED row", [_good_row()]),
        ("exactly 90 days old (non-volatile)", [_good_row(last_verified="2026-03-03")]),
        ("exactly 60 days old (volatile)", [_good_row(last_verified="2026-04-02", volatile="yes")]),
        ("INFERRED, not publishable", [_good_row(id="ACME-002", status="INFERRED", publishable="no", verified_by="")]),
        ("MISSING with empty claim", [_good_row(id="ACME-003", status="MISSING", claim="", publishable="no")]),
    ]
    for name, rows in good_cases:
        res, _ = analyze_text(_rows_to_text(rows), _TODAY)
        fails = [r for r in res if r.level == "FAIL"]
        if fails:
            out.append(("FAIL", "SELFTEST_CLEAN", "%s: false FAIL %s" % (name, fails[0].code)))
        else:
            out.append(("PASS", "SELFTEST_CLEAN", "%s: no FAIL" % name))
    for name, rows, code in _planted():
        res, _ = analyze_text(_rows_to_text(rows), _TODAY)
        if any(r.level == "FAIL" and r.code == code for r in res):
            out.append(("PASS", "SELFTEST_CAUGHT", "%s -> %s" % (name, code)))
        else:
            out.append(("FAIL", "SELFTEST_MISSED", "%s: expected FAIL %s, got %s" % (
                name, code, sorted({r.code for r in res if r.level != "PASS"}) or "nothing")))
    both = FIELDS + OPTIONAL_FIELDS
    res, idx = analyze_text(_rows_to_text([_good_absence()], header=both), _TODAY)
    ok = not any(r.level == "FAIL" for r in res) and idx["ACME-001-NOREPORT"].citable and idx["ACME-001-NOREPORT"].kind == "absence"
    out.append(("PASS" if ok else "FAIL", "SELFTEST_CLEAN", "clean absence fact (no URL, with a scope): no FAIL, citable"))
    for name, rows, code in _planted_absence():
        res, idx = analyze_text(_rows_to_text(rows, header=both), _TODAY)
        if any(r.level == "FAIL" and r.code == code for r in res) and not idx[rows[0]["id"]].citable:
            out.append(("PASS", "SELFTEST_CAUGHT", "%s -> %s" % (name, code)))
        else:
            out.append(("FAIL", "SELFTEST_MISSED", "%s: expected FAIL %s, got %s" % (
                name, code, sorted({r.code for r in res if r.level != "PASS"}) or "nothing")))
    # file-level defects
    short_header = [c for c in FIELDS if c != "excerpt_sha256"]
    res, _ = analyze_text(_rows_to_text([_good_row()], header=short_header), _TODAY)
    ok = any(r.level == "FAIL" and r.code == "FACTS_HEADER" for r in res)
    out.append(("PASS" if ok else "FAIL", "SELFTEST_CAUGHT" if ok else "SELFTEST_MISSED", "header missing a column -> FACTS_HEADER"))
    res, _ = analyze_text(_rows_to_text([_good_row()]) + "ACME-9,only,three\n", _TODAY)
    ok = any(r.level == "FAIL" and r.code == "FACTS_ROW_SHAPE" for r in res)
    out.append(("PASS" if ok else "FAIL", "SELFTEST_CAUGHT" if ok else "SELFTEST_MISSED", "row with wrong column count -> FACTS_ROW_SHAPE"))
    # citable index: only the clean VERIFIED row is citable
    _, idx = analyze_text(_rows_to_text([_good_row(), _good_row(id="ACME-X", last_verified="2025-01-01")]), _TODAY)
    ok = idx["ACME-001-MAT"].citable and not idx["ACME-X"].citable
    out.append(("PASS" if ok else "FAIL", "SELFTEST_CITABLE", "only unexpired, valid VERIFIED facts are citable"))
    return out


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def _iso_date(text):
    d = parse_date(text)
    if d is None:
        raise argparse.ArgumentTypeError("%r is not an ISO date (YYYY-MM-DD)" % text)
    return d


def _non_negative(text):
    try:
        v = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError("%r is not an integer" % text)
    if v < 0:
        raise argparse.ArgumentTypeError("must be >= 0")
    return v


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        prog="facts_check.py",
        description="Validate facts.csv: VERIFIED facts need an https source, locator, excerpt, matching "
                    "excerpt_sha256, an ISO date, a human verifier and must not be expired; INFERRED facts "
                    "are never publishable; MISSING facts carry no value; ids are unique. "
                    "Exit: 0 pass, 1 FAIL (or WARN with --strict), 2 usage/IO error.")
    ap.add_argument("facts", nargs="?", help="path to facts.csv")
    ap.add_argument("--today", type=_iso_date, help="reference date YYYY-MM-DD (default: today)")
    ap.add_argument("--max-age", type=_non_negative, default=DEFAULT_MAX_AGE, help="days a VERIFIED fact stays valid (default 90)")
    ap.add_argument("--volatile-age", type=_non_negative, default=DEFAULT_VOLATILE_AGE, help="days for volatile=yes facts (default 60)")
    ap.add_argument("--strict", action="store_true", help="treat WARN as FAIL")
    ap.add_argument("--selftest", action="store_true", help="plant defects and check each is caught")
    args = ap.parse_args(argv)
    if args.selftest:
        res = run_selftest()
        for level, code, msg in res:
            print("%s %s %s" % (level, code, msg))
        ok = all(r[0] == "PASS" for r in res)
        print("%s FACTS_SELFTEST %d checks" % ("PASS" if ok else "FAIL", len(res)))
        return 0 if ok else 1
    if not args.facts:
        ap.print_usage(sys.stderr)
        print("error: give FACTS.csv or --selftest", file=sys.stderr)
        return 2
    try:
        text = load_facts_file(args.facts)
    except (OSError, UnicodeDecodeError) as exc:
        print("cannot read %s: %s" % (args.facts, exc), file=sys.stderr)
        return 2
    today = args.today or date.today()
    results, index = analyze_text(text, today, args.max_age, args.volatile_age)
    for r in results:
        print("%s %s %s" % (r.level, r.code, r.message))
    n_fail = sum(1 for r in results if r.level == "FAIL")
    n_warn = sum(1 for r in results if r.level == "WARN")
    citable = sum(1 for s in index.values() if s.citable)
    failed = n_fail > 0 or (args.strict and n_warn > 0)
    print("%s FACTS_SUMMARY %d fact(s), %d citable, %d FAIL, %d WARN (today=%s)"
          % ("FAIL" if failed else "PASS", len(index), citable, n_fail, n_warn, today.isoformat()))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
