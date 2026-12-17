#!/usr/bin/env python3
"""lock_texts.py - lock fixed texts (declarations, templates) with a SHA-256 manifest.

Python 3.9+, standard library only. Not legal advice.

  lock_texts.py lock   DIR MANIFEST [--update]   write MANIFEST (sha256sum format)
  lock_texts.py verify DIR MANIFEST [--strict]   check DIR against MANIFEST
  lock_texts.py --selftest

MANIFEST lines are ``<sha256>  <relative/posix/path>`` (two spaces, as sha256sum
writes them; ``<sha256> *<path>`` is also read).  ``lock`` refuses to overwrite an
existing manifest unless ``--update`` is given, and then prints every file that was
added, changed or removed: changing a locked text is a visible, deliberate act.

Line endings: for text files (.md .txt .csv .yaml .yml .json .html .xml ...) the
hash written by ``lock`` is that of the content with CRLF/CR turned into LF, so a
checkout on Windows (autocrlf) does not look like an edit.  For LF files this is the
plain sha256sum value.  ``verify`` accepts either the raw-bytes hash or the
LF-normalised hash.  Binary files are hashed byte for byte.

Files in DIR that are not in the manifest give WARN UNLISTED (FAIL with --strict).
The manifest file itself is never listed.

Output lines: PASS|WARN|FAIL <CODE> <message>.   Exit: 0 ok, 1 FAIL, 2 usage/IO error.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
import tempfile

TEXT_EXT = {".md", ".txt", ".csv", ".yaml", ".yml", ".json", ".html", ".htm", ".xml", ".tex",
            ".rst", ".cfg", ".ini", ".toml", ".tsv"}
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache"}
SKIP_FILES = {".DS_Store", "Thumbs.db", "desktop.ini"}
_LINE_RE = re.compile(r"^([0-9a-f]{64}) [ *](.+)$")


class Usage(Exception):
    """Usage or IO problem (exit 2)."""


def _read_bytes(path):
    with open(path, "rb") as fh:
        return fh.read()


def hashes_for(path):
    """Return (raw_sha, lock_sha). lock_sha is the LF-normalised hash for text files."""
    data = _read_bytes(path)
    raw = hashlib.sha256(data).hexdigest()
    if os.path.splitext(path)[1].lower() in TEXT_EXT:
        norm = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        return raw, hashlib.sha256(norm).hexdigest()
    return raw, raw


def _is_manifest(full, manifest_path, skip):
    if os.path.normcase(os.path.realpath(full)) == skip:
        return True
    try:
        return os.path.exists(manifest_path) and os.path.samefile(full, manifest_path)
    except OSError:
        return False


def list_files(directory, manifest_path=None):
    """Sorted relative POSIX paths of the files under *directory* (manifest excluded)."""
    # The manifest may sit inside DIRECTORY. Compare real, case-normalised paths, so that
    # LOCKS.sha256 and locks.sha256 are one file on a case-insensitive file system.
    skip = os.path.normcase(os.path.realpath(manifest_path)) if manifest_path else None
    found = []
    for root, dirs, files in os.walk(directory):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            if name in SKIP_FILES:
                continue
            full = os.path.join(root, name)
            if skip and _is_manifest(full, manifest_path, skip):
                continue
            found.append(os.path.relpath(full, directory).replace(os.sep, "/"))
    return sorted(found)


def _unsafe(rel):
    if not rel or rel.startswith("/") or "\\" in rel or re.match(r"^[A-Za-z]:", rel):
        return True
    return any(part in ("", ".", "..") for part in rel.split("/"))


def parse_manifest(text):
    """Return (entries, results). entries: list of (sha, relpath)."""
    entries, res, seen = [], [], set()
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip("\r")
        if not line.strip():
            continue
        m = _LINE_RE.match(line)
        if not m:
            res.append(("FAIL", "MALFORMED", "manifest line %d is not '<sha256>  <path>'" % n))
            continue
        sha, rel = m.group(1), m.group(2)
        if _unsafe(rel):
            res.append(("FAIL", "UNSAFE_PATH", "manifest line %d: path escapes the directory or is not relative: %s"
                        % (n, rel)))
            continue
        if rel in seen:
            res.append(("FAIL", "DUPLICATE", "manifest line %d: path listed twice: %s" % (n, rel)))
            continue
        seen.add(rel)
        entries.append((sha, rel))
    return entries, res


def lock(directory, manifest, update=False):
    if not os.path.isdir(directory):
        raise Usage("not a directory: %s" % directory)
    files = list_files(directory, manifest)
    if not files:
        return [("FAIL", "EMPTY", "no files to lock under %s" % directory)]
    old = {}
    if os.path.exists(manifest):
        if not update:
            return [("FAIL", "EXISTS", "manifest already exists: refusing to overwrite. Use --update to change a "
                     "locked text deliberately (changes are listed)")]
        with open(manifest, "r", encoding="utf-8") as fh:
            entries, bad = parse_manifest(fh.read())
        if bad:
            return bad + [("FAIL", "REFUSED", "existing manifest is damaged; repair or remove it first")]
        old = {rel: sha for sha, rel in entries}
    res, lines, new = [], [], {}
    for rel in files:
        _, sha = hashes_for(os.path.join(directory, *rel.split("/")))
        new[rel] = sha
        lines.append("%s  %s" % (sha, rel))
    if old:
        for rel in sorted(set(old) | set(new)):
            if rel not in old:
                res.append(("WARN", "ADDED", "now locked: %s" % rel))
            elif rel not in new:
                res.append(("WARN", "REMOVED", "no longer locked: %s" % rel))
            elif old[rel] != new[rel]:
                res.append(("WARN", "CHANGED", "locked text changed: %s (%s -> %s)" % (rel, old[rel][:12], new[rel][:12])))
    with open(manifest, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    res.append(("PASS", "LOCKED", "%d files written to %s" % (len(lines), os.path.basename(manifest))))
    return res


def verify(directory, manifest, strict=False):
    if not os.path.isdir(directory):
        raise Usage("not a directory: %s" % directory)
    if not os.path.isfile(manifest):
        raise Usage("manifest not found: %s" % manifest)
    with open(manifest, "r", encoding="utf-8-sig") as fh:
        entries, res = parse_manifest(fh.read())
    if not entries and not res:
        res.append(("FAIL", "EMPTY", "manifest lists no files"))
    listed = set()
    ok = 0
    for sha, rel in entries:
        listed.add(rel)
        path = os.path.join(directory, *rel.split("/"))
        if not os.path.isfile(path):
            res.append(("FAIL", "MISSING", "locked file is missing: %s" % rel))
            continue
        raw, norm = hashes_for(path)
        if sha in (raw, norm):
            ok += 1
        else:
            res.append(("FAIL", "MODIFIED", "locked text changed: %s (expected %s, found %s)" % (rel, sha[:12], norm[:12])))
    for rel in list_files(directory, manifest):
        if rel not in listed:
            res.append(("FAIL" if strict else "WARN", "UNLISTED", "file is not in the manifest: %s" % rel))
    if not any(r[0] == "FAIL" for r in res):
        res.append(("PASS", "VERIFIED", "%d locked files unchanged" % ok))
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
        d = os.path.join(tmp, "texts")
        man = os.path.join(tmp, "locks.sha256")
        write(os.path.join(d, "a.md"), b"Declaration text A\n")
        write(os.path.join(d, "sub", "b.txt"), b"Declaration text B\n")
        write(os.path.join(d, "logo.bin"), b"\x00\x01\x02")
        check("lock writes a manifest", has(lock(d, man), "PASS", "LOCKED"))
        check("clean verify passes", has(verify(d, man), "PASS", "VERIFIED"))
        check("lock refuses to overwrite a manifest", has(lock(d, man), "FAIL", "EXISTS"))

        # CRLF checkout of a text file is not an edit
        write(os.path.join(d, "a.md"), b"Declaration text A\r\n")
        check("CRLF re-checkout of a text file still verifies", has(verify(d, man), "PASS", "VERIFIED"))
        write(os.path.join(d, "a.md"), b"Declaration text A\n")

        write(os.path.join(d, "a.md"), b"Declaration text A, edited\n")
        check("modified text detected", has(verify(d, man), "FAIL", "MODIFIED"))
        write(os.path.join(d, "a.md"), b"Declaration text A\n")

        write(os.path.join(d, "logo.bin"), b"\x00\x01\x03")
        check("modified binary detected", has(verify(d, man), "FAIL", "MODIFIED"))
        write(os.path.join(d, "logo.bin"), b"\x00\x01\x02")

        os.remove(os.path.join(d, "sub", "b.txt"))
        check("deleted file detected", has(verify(d, man), "FAIL", "MISSING"))
        write(os.path.join(d, "sub", "b.txt"), b"Declaration text B\n")

        write(os.path.join(d, "extra.md"), b"smuggled\n")
        check("unlisted file warned", has(verify(d, man), "WARN", "UNLISTED"))
        check("unlisted file fails with --strict", has(verify(d, man, strict=True), "FAIL", "UNLISTED"))
        res = lock(d, man, update=True)
        check("--update lists what changed", has(res, "WARN", "ADDED") and has(res, "PASS", "LOCKED"))
        write(os.path.join(d, "a.md"), b"Declaration text A v2\n")
        res = lock(d, man, update=True)
        check("--update shows a changed text", has(res, "WARN", "CHANGED"))

        bad = os.path.join(tmp, "bad.sha256")
        with open(bad, "w", encoding="utf-8") as fh:
            fh.write("not a manifest line\n")
        check("malformed manifest detected", has(verify(d, bad), "FAIL", "MALFORMED"))
        with open(bad, "w", encoding="utf-8") as fh:
            fh.write("%s  ../outside.txt\n" % ("a" * 64))
        check("path traversal in manifest detected", has(verify(d, bad), "FAIL", "UNSAFE_PATH"))
        with open(bad, "w", encoding="utf-8") as fh:
            fh.write("%s  a.md\n%s  a.md\n" % ("a" * 64, "b" * 64))
        check("duplicate manifest entry detected", has(verify(d, bad), "FAIL", "DUPLICATE"))
        with open(bad, "w", encoding="utf-8") as fh:
            fh.write("")
        check("empty manifest detected", has(verify(d, bad), "FAIL", "EMPTY"))
        inner = os.path.join(d, "locks.sha256")
        lock(d, inner)
        alias = os.path.join(d, "LOCKS.SHA256")
        if not os.path.exists(alias):            # case-sensitive file system: use a path detour instead
            alias = os.path.join(d, "sub", "..", "locks.sha256")
        check("manifest inside the directory is never listed as a locked file",
              "locks.sha256" not in list_files(d, alias) and not has(verify(d, alias, strict=True), "FAIL", "UNLISTED"))
        os.remove(inner)
        empty = os.path.join(tmp, "emptydir")
        os.makedirs(empty)
        check("empty directory cannot be locked", has(lock(empty, os.path.join(tmp, "e.sha256")), "FAIL", "EMPTY"))
    return out


def _emit(results):
    for level, code, msg in results:
        sys.stdout.write("%s %s %s\n" % (level, code, msg))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        prog="lock_texts.py",
        description="Lock fixed texts with a SHA-256 manifest and verify them later. "
                    "Exit: 0 ok, 1 FAIL, 2 usage/IO error.")
    ap.add_argument("--selftest", action="store_true", help="plant defects, exit 0 only if all are caught")
    sub = ap.add_subparsers(dest="cmd")
    p_lock = sub.add_parser("lock", help="write the manifest for DIR")
    p_lock.add_argument("dir")
    p_lock.add_argument("manifest")
    p_lock.add_argument("--update", action="store_true", help="deliberately overwrite an existing manifest (lists changes)")
    p_ver = sub.add_parser("verify", help="check DIR against the manifest")
    p_ver.add_argument("dir")
    p_ver.add_argument("manifest")
    p_ver.add_argument("--strict", action="store_true", help="unlisted files and WARN lines give exit code 1")
    args = ap.parse_args(argv)
    if args.selftest:
        res = run_selftest()
        _emit(res)
        ok = all(r[0] == "PASS" for r in res)
        print("%s SELFTEST %d checks" % ("PASS" if ok else "FAIL", len(res)))
        return 0 if ok else 1
    if not args.cmd:
        ap.print_usage(sys.stderr)
        print("error: give a command (lock|verify) or --selftest", file=sys.stderr)
        return 2
    try:
        if args.cmd == "lock":
            res = lock(args.dir, args.manifest, args.update)
        else:
            res = verify(args.dir, args.manifest, args.strict)
    except (Usage, OSError, UnicodeDecodeError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    _emit(res)
    strict = getattr(args, "strict", False)
    if any(r[0] == "FAIL" for r in res) or (strict and any(r[0] == "WARN" for r in res)):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
