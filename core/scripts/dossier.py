#!/usr/bin/env python3
"""dossier.py - one folder per counterparty, hashes recorded, files never overwritten.

Python 3.9+, standard library only. Not legal advice.

  dossier.py init   ROOT COUNTERPARTY
  dossier.py add    ROOT COUNTERPARTY FILE --direction received|processed|sent [--note TEXT] [--as NAME]
  dossier.py verify ROOT COUNTERPARTY [--strict]
  dossier.py --selftest

Layout:  ROOT/COUNTERPARTY/{received,processed,sent}/  and  ROOT/COUNTERPARTY/MANIFEST.csv
MANIFEST.csv columns: path,sha256,added_on,direction,note   (path is relative to the
counterparty folder, with forward slashes).

Rules enforced:
  * ``add`` copies FILE and never overwrites: adding a path that exists with different
    content FAILs (rename with --as); identical content is idempotent.
  * ``verify`` re-hashes every listed file: a changed or missing file FAILs.  Files on
    disk that are not in the manifest give WARN UNLISTED (FAIL with --strict).
  * COUNTERPARTY and file names must be a single safe path component (no separators,
    no '..', no leading dot).
  * The counterparty folder and its received/processed/sent folders must be real folders
    inside ROOT: a symbolic link or junction that leads elsewhere FAILs (LINK), so a
    file is never written or verified outside the dossier.
The manifest is only ever appended to by this script.  Anyone with file access can
still edit it by hand: keep the folder under version control or back it up.

Output lines: PASS|WARN|FAIL <CODE> <message>.   Exit: 0 ok, 1 FAIL, 2 usage/IO error.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import io
import os
import re
import sys
import tempfile

DIRECTIONS = ("received", "processed", "sent")
HEADER = ["path", "sha256", "added_on", "direction", "note"]
MANIFEST = "MANIFEST.csv"
_SHA_RE = re.compile(r"^[0-9a-f]{64}$")
_BAD_NAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WIN_RESERVED = {"con", "prn", "aux", "nul"} | {"com%d" % i for i in range(1, 10)} | {"lpt%d" % i for i in range(1, 10)}


class Usage(Exception):
    """Usage or IO problem (exit 2)."""


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_component(name):
    """Return an error text if *name* is not a safe single path component, else None."""
    if not name or name != name.strip():
        return "empty or padded with spaces"
    if name in (".", "..") or name.startswith("."):
        return "must not start with '.'"
    if _BAD_NAME_CHARS.search(name):
        return "contains a path separator or a character not allowed in file names"
    if name.endswith((".", " ")):
        return "must not end with '.' or a space"
    if name.split(".")[0].lower() in _WIN_RESERVED:
        return "reserved device name"
    return None


def dossier_dir(root, counterparty):
    err = safe_component(counterparty)
    if err:
        return None, [("FAIL", "BADNAME", "counterparty name %r: %s" % (counterparty, err))]
    return os.path.join(root, counterparty), []


def _read_manifest(cp_dir):
    """Return (rows, results). rows: list of dicts, with an added '_line'."""
    path = os.path.join(cp_dir, MANIFEST)
    if not os.path.isfile(path):
        return None, [("FAIL", "NOT_INITIALISED", "no %s in %s: run 'dossier.py init' first" % (MANIFEST, cp_dir))]
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        records = [r for r in csv.reader(fh) if r and any(c.strip() for c in r)]
    if not records or [c.strip() for c in records[0]] != HEADER:
        return None, [("FAIL", "MANIFEST_HEADER", "%s header must be %s" % (MANIFEST, ",".join(HEADER)))]
    rows, res = [], []
    for n, rec in enumerate(records[1:], start=2):
        if len(rec) != len(HEADER):
            res.append(("FAIL", "MANIFEST_ROW", "manifest record %d has %d fields, expected %d" % (n, len(rec), len(HEADER))))
            continue
        row = dict(zip(HEADER, rec))
        row["_line"] = n
        rows.append(row)
    return rows, res


def _append_manifest(cp_dir, row):
    path = os.path.join(cp_dir, MANIFEST)
    with open(path, "rb") as fh:
        data = fh.read()
    lead = "" if (not data or data.endswith(b"\n")) else "\n"
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerow([row[c] for c in HEADER])
    with open(path, "a", encoding="utf-8", newline="") as fh:
        fh.write(lead + buf.getvalue())


def _same_path(a, b):
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def link_escape(root, counterparty, directions=DIRECTIONS):
    """FAIL result when the counterparty folder or a direction folder is a link that leads elsewhere."""
    real_root = os.path.realpath(root)
    cp_real = os.path.realpath(os.path.join(root, counterparty))
    if not _same_path(cp_real, os.path.join(real_root, counterparty)):
        return [("FAIL", "LINK", "counterparty folder %r is a link that leads outside %s: nothing was read or written"
                 % (counterparty, root))]
    for d in directions:
        if not _same_path(os.path.realpath(os.path.join(cp_real, d)), os.path.join(cp_real, d)):
            return [("FAIL", "LINK", "folder %s/ is a link that leads outside the dossier: nothing was read or written" % d)]
    return []


def init(root, counterparty):
    cp_dir, bad = dossier_dir(root, counterparty)
    if bad:
        return bad
    bad = link_escape(root, counterparty)
    if bad:
        return bad
    created = not os.path.exists(cp_dir)
    for d in DIRECTIONS:
        os.makedirs(os.path.join(cp_dir, d), exist_ok=True)
    mpath = os.path.join(cp_dir, MANIFEST)
    if not os.path.exists(mpath):
        with open(mpath, "w", encoding="utf-8", newline="") as fh:
            csv.writer(fh, lineterminator="\n").writerow(HEADER)
        created = True
    return [("PASS", "INIT" if created else "ALREADY", "dossier ready: %s" % cp_dir)]


def add(root, counterparty, src, direction, note="", as_name=None, today=None):
    cp_dir, bad = dossier_dir(root, counterparty)
    if bad:
        return bad
    if direction not in DIRECTIONS:
        return [("FAIL", "DIRECTION", "direction must be one of %s" % ", ".join(DIRECTIONS))]
    if not os.path.isfile(src):
        raise Usage("source file not found: %s" % src)
    name = as_name or os.path.basename(src)
    err = safe_component(name)
    if err:
        return [("FAIL", "BADNAME", "file name %r: %s" % (name, err))]
    if name == MANIFEST:
        return [("FAIL", "BADNAME", "file name %r is reserved" % name)]
    bad = link_escape(root, counterparty, (direction,))
    if bad:
        return bad
    rows, res = _read_manifest(cp_dir)
    if rows is None:
        return res
    rel = "%s/%s" % (direction, name)
    dest = os.path.join(cp_dir, direction, name)
    src_sha = sha256_file(src)
    listed = [r for r in rows if r["path"] == rel]
    listed_shas = {r["sha256"] for r in listed}

    if os.path.exists(dest):
        dest_sha = sha256_file(dest)
        if dest_sha != src_sha:
            return [("FAIL", "EXISTS_DIFFERENT",
                     "%s already exists with different content: files are never overwritten "
                     "(use --as to store this one under another name)" % rel)]
        if src_sha in listed_shas:
            return [("PASS", "ALREADY", "%s already stored with the same content (nothing changed)" % rel)]
        if listed:
            return [("FAIL", "MANIFEST_MISMATCH",
                     "%s is on disk with the new content but the manifest records another hash: "
                     "the stored file was altered. Run verify" % rel)]
        row = {"path": rel, "sha256": src_sha, "added_on": today or datetime.date.today().isoformat(),
               "direction": direction, "note": note}
        _append_manifest(cp_dir, row)
        return [("WARN", "REGISTERED", "%s was on disk but not in the manifest; recorded it now" % rel)]

    if listed and src_sha not in listed_shas:
        return [("FAIL", "EXISTS_DIFFERENT",
                 "%s was recorded earlier with a different hash and the file is gone: never re-use a path" % rel)]
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    try:
        with open(src, "rb") as fin, open(dest, "xb") as fout:   # 'x': fails if it appeared meanwhile
            for chunk in iter(lambda: fin.read(1 << 20), b""):
                fout.write(chunk)
    except FileExistsError:
        return [("FAIL", "EXISTS_DIFFERENT", "%s appeared while copying: not overwritten" % rel)]
    if sha256_file(dest) != src_sha:
        os.remove(dest)
        return [("FAIL", "COPY", "copy of %s does not match the source hash; removed the copy" % rel)]
    if listed:
        return [("PASS", "RESTORED", "%s restored with the originally recorded content" % rel)]
    row = {"path": rel, "sha256": src_sha, "added_on": today or datetime.date.today().isoformat(),
           "direction": direction, "note": note}
    _append_manifest(cp_dir, row)
    return [("PASS", "ADDED", "%s stored, sha256=%s" % (rel, src_sha))]


def verify(root, counterparty, strict=False):
    cp_dir, bad = dossier_dir(root, counterparty)
    if bad:
        return bad
    if not os.path.isdir(cp_dir):
        raise Usage("no such dossier: %s" % cp_dir)
    bad = link_escape(root, counterparty)
    if bad:
        return bad
    rows, res = _read_manifest(cp_dir)
    if rows is None:
        return res
    seen = {}
    ok = 0
    for r in rows:
        rel, sha, direction = r["path"], r["sha256"], r["direction"]
        parts = rel.split("/")
        if (direction not in DIRECTIONS or len(parts) < 2 or parts[0] != direction
                or any(safe_component(p) for p in parts[1:]) or "\\" in rel):
            res.append(("FAIL", "MANIFEST_PATH", "manifest record %d: bad path or direction: %r / %r" % (r["_line"], rel, direction)))
            continue
        if not _SHA_RE.match(sha):
            res.append(("FAIL", "MANIFEST_HASH", "manifest record %d: sha256 is not 64 lowercase hex characters" % r["_line"]))
            continue
        if rel in seen:
            code = "DUPLICATE" if seen[rel] != sha else "DUP_ROW"
            res.append(("FAIL" if code == "DUPLICATE" else "WARN", code,
                        "%s is listed more than once%s" % (rel, " with different hashes" if code == "DUPLICATE" else "")))
            continue
        seen[rel] = sha
        full = os.path.join(cp_dir, *parts)
        if not os.path.isfile(full):
            res.append(("FAIL", "MISSING", "listed file is missing: %s" % rel))
            continue
        if sha256_file(full) != sha:
            res.append(("FAIL", "CHANGED", "file content changed since it was recorded: %s" % rel))
            continue
        ok += 1
    for d in DIRECTIONS:
        base = os.path.join(cp_dir, d)
        if not os.path.isdir(base):
            res.append(("FAIL", "NO_FOLDER", "folder %s/ is missing" % d))
            continue
        for walk_root, _dirs, files in os.walk(base):
            for fn in files:
                rel = os.path.relpath(os.path.join(walk_root, fn), cp_dir).replace(os.sep, "/")
                if rel not in seen:
                    res.append(("FAIL" if strict else "WARN", "UNLISTED", "file is not in the manifest: %s" % rel))
    if not any(r[0] == "FAIL" for r in res):
        res.append(("PASS", "VERIFIED", "%d files unchanged" % ok))
    return res


def run_selftest():
    out = []

    def check(name, cond):
        out.append(("PASS" if cond else "FAIL", "SELFTEST", name))

    def has(res, level, code):
        return any(r[0] == level and r[1] == code for r in res)

    def write(path, data):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)

    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(tmp, "dossiers")
        cp = "Supplier-X"
        src = os.path.join(tmp, "in", "declaration.pdf")
        write(src, b"original content")
        check("add before init refused", has(add(root, cp, src, "received"), "FAIL", "NOT_INITIALISED"))
        check("init creates the dossier", has(init(root, cp), "PASS", "INIT"))
        check("init is idempotent", has(init(root, cp), "PASS", "ALREADY"))
        check("add stores a file", has(add(root, cp, src, "received", "first", today="2026-01-02"), "PASS", "ADDED"))
        check("identical re-add is idempotent", has(add(root, cp, src, "received"), "PASS", "ALREADY"))
        with open(os.path.join(root, cp, MANIFEST), encoding="utf-8") as fh:
            check("idempotent add wrote no duplicate row", len(fh.read().strip().splitlines()) == 2)
        other = os.path.join(tmp, "in2", "declaration.pdf")
        write(other, b"different content, same name")
        res = add(root, cp, other, "received")
        check("same name, different content FAILs (no overwrite)", has(res, "FAIL", "EXISTS_DIFFERENT"))
        with open(os.path.join(root, cp, "received", "declaration.pdf"), "rb") as fh:
            check("the stored original is untouched", fh.read() == b"original content")
        check("--as stores the other version beside it", has(add(root, cp, other, "received", as_name="declaration-2.pdf"), "PASS", "ADDED"))
        check("verify passes on a healthy dossier", has(verify(root, cp), "PASS", "VERIFIED"))

        stored = os.path.join(root, cp, "received", "declaration.pdf")
        write(stored, b"tampered")
        check("changed file detected by verify", has(verify(root, cp), "FAIL", "CHANGED"))
        res = add(root, cp, src, "received")
        check("re-adding over a tampered file refused", has(res, "FAIL", "EXISTS_DIFFERENT"))
        write(stored, b"original content")
        os.remove(os.path.join(root, cp, "received", "declaration-2.pdf"))
        check("missing file detected by verify", has(verify(root, cp), "FAIL", "MISSING"))
        check("restoring the recorded content is allowed", has(add(root, cp, other, "received", as_name="declaration-2.pdf"), "PASS", "RESTORED"))
        write(os.path.join(root, cp, "sent", "stray.txt"), b"dropped in by hand")
        check("unlisted file warned", has(verify(root, cp), "WARN", "UNLISTED"))
        check("unlisted file fails with --strict", has(verify(root, cp, strict=True), "FAIL", "UNLISTED"))

        for bad_name in ("../escape", "a/b", "..", ".hidden", "", "con"):
            check("counterparty name %r refused" % bad_name, has(init(root, bad_name), "FAIL", "BADNAME"))
        check("file name with a separator refused", has(add(root, cp, src, "sent", as_name="../x.pdf"), "FAIL", "BADNAME"))
        check("unknown direction refused", has(add(root, cp, src, "archive"), "FAIL", "DIRECTION"))

        # tampered manifest
        mpath = os.path.join(root, cp, MANIFEST)
        with open(mpath, "r", encoding="utf-8", newline="") as fh:
            good = fh.read()
        with open(mpath, "w", encoding="utf-8", newline="") as fh:
            fh.write(good + "../../etc/passwd,%s,2026-01-01,received,\n" % ("a" * 64))
        check("manifest path traversal detected", has(verify(root, cp), "FAIL", "MANIFEST_PATH"))
        with open(mpath, "w", encoding="utf-8", newline="") as fh:
            fh.write(good + "received/declaration.pdf,%s,2026-01-01,received,\n" % ("b" * 64))
        check("manifest duplicate with another hash detected", has(verify(root, cp), "FAIL", "DUPLICATE"))
        with open(mpath, "w", encoding="utf-8", newline="") as fh:
            fh.write(good.replace(HEADER[1], "hash"))
        check("damaged manifest header detected", has(verify(root, cp), "FAIL", "MANIFEST_HEADER"))

        # a direction folder replaced by a link must not lead add or verify outside the dossier
        root2 = os.path.join(tmp, "dossiers2")
        init(root2, cp)
        outside = os.path.join(tmp, "outside")
        os.makedirs(outside)
        link = os.path.join(root2, cp, "received")
        os.rmdir(link)
        made = True
        try:
            os.symlink(outside, link, target_is_directory=True)
        except (OSError, NotImplementedError, AttributeError):
            try:
                import _winapi
                _winapi.CreateJunction(outside, link)
            except Exception:
                made = False
        if made:
            check("add through a linked folder refused", has(add(root2, cp, src, "received"), "FAIL", "LINK")
                  and not os.listdir(outside))
            check("verify through a linked folder refused", has(verify(root2, cp), "FAIL", "LINK"))
        else:
            out.append(("PASS", "SELFTEST", "linked folder check not exercised: this system cannot create a directory link"))
    return out


def _emit(results):
    for level, code, msg in results:
        sys.stdout.write("%s %s %s\n" % (level, code, msg))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        prog="dossier.py",
        description="Counterparty dossier with hashes; files are never overwritten. "
                    "Exit: 0 ok, 1 FAIL, 2 usage/IO error.")
    ap.add_argument("--selftest", action="store_true", help="plant defects, exit 0 only if all are caught")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("init", help="create ROOT/COUNTERPARTY with received/processed/sent and MANIFEST.csv")
    p.add_argument("root")
    p.add_argument("counterparty")
    p = sub.add_parser("add", help="copy FILE into the dossier and record its hash")
    p.add_argument("root")
    p.add_argument("counterparty")
    p.add_argument("file")
    p.add_argument("--direction", required=True, choices=DIRECTIONS)
    p.add_argument("--note", default="", help="free text recorded in the manifest")
    p.add_argument("--as", dest="as_name", help="store under this file name instead of the original name")
    p = sub.add_parser("verify", help="re-hash every listed file")
    p.add_argument("root")
    p.add_argument("counterparty")
    p.add_argument("--strict", action="store_true", help="unlisted files and WARN lines give exit code 1")
    args = ap.parse_args(argv)
    if args.selftest:
        res = run_selftest()
        _emit(res)
        ok = all(r[0] == "PASS" for r in res)
        print("%s SELFTEST %d checks" % ("PASS" if ok else "FAIL", len(res)))
        return 0 if ok else 1
    if not args.cmd:
        ap.print_usage(sys.stderr)
        print("error: give a command (init|add|verify) or --selftest", file=sys.stderr)
        return 2
    try:
        if args.cmd == "init":
            res = init(args.root, args.counterparty)
        elif args.cmd == "add":
            res = add(args.root, args.counterparty, args.file, args.direction, args.note, args.as_name)
        else:
            res = verify(args.root, args.counterparty, args.strict)
    except (Usage, OSError, UnicodeDecodeError, csv.Error) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    _emit(res)
    strict = getattr(args, "strict", False)
    if any(r[0] == "FAIL" for r in res) or (strict and any(r[0] == "WARN" for r in res)):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
