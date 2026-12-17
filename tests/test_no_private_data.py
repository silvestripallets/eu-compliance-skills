"""Privacy gate for a public repository.

Walks the whole tree (except .git, caches and the gitignored private/ folder) and fails on:
  * email addresses outside example.com / example.org / example.net (the RFC 2606 reserved
    domains) and users.noreply.github.com
  * Windows drive paths and UNC network paths
  * IBAN-like numbers, Italian VAT-like numbers and codice-fiscale-like codes
  * phone-number-like digit sequences
  * any term listed in private/denylist.txt (a local, gitignored file; one term per line)

Findings are reported as file:line and rule only, never with the matched text, because CI logs of a
public repository are public. A line can opt out with the marker ``privacy-scan: ignore``; use it only
for text that is deliberately fictional and cannot be written another way.

Every rule has a 'must fail' test on temporary directories. Test strings are assembled from
fragments at run time so that this file does not contain a violation itself.
"""
import collections
import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".venv", "venv", "node_modules",
             "private", ".idea", ".vscode", ".tox"}
MAX_BYTES = 2000000
IGNORE_MARK = "privacy-scan: ignore"
ALLOWED_EMAIL_DOMAINS = {"example.com", "example.org", "example.net", "users.noreply.github.com"}

Finding = collections.namedtuple("Finding", "path line rule")

_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@([A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,})")
# An upper-case drive letter followed by a backslash is always flagged (covers the bare root and any folder name,
# with hyphens, punctuation or a single letter). A lower-case letter is also flagged when a folder name of 3+
# characters follows; shorter lower-case shapes are escaped newlines and tabs in source code.
_DRIVE = re.compile(r"(?<![A-Za-z0-9])(?:[A-Z]:\\|[a-z]:\\+[A-Za-z0-9_$!\-]{3,})")
_UNC = re.compile(r"(?<![\\\w:])\\\\[A-Za-z0-9_.\-]{2,}\\[A-Za-z0-9$_.\-]+")
_UNC_ESCAPED = re.compile(r"(?<![\\\w:])\\\\\\\\[A-Za-z0-9_.\-]{2,}\\\\[A-Za-z0-9$_.\-]+")
_IBAN_COMPACT = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b")
_IBAN_SPACED = re.compile(r"\b[A-Z]{2}\d{2}(?: [A-Z0-9]{4}){3,7}(?: [A-Z0-9]{1,3})?\b")
_VAT_PREFIX = re.compile(r"\bIT[ \-]?\d{11}\b")
_VAT_CONTEXT = re.compile(r"\b(?:p\.?\s*iva|partita\s+iva|vat(?:\s*(?:no\.?|number|id|reg\.?))?)\s*[:#.]?\s*(?:IT)?\s*\d{11}\b",
                          re.IGNORECASE)
_FISCAL_CODE = re.compile(r"\b[A-Z]{6}\d{2}[A-EHLMPR-T]\d{2}[A-Z]\d{3}[A-Z]\b")
_PHONE_INTL = re.compile(r"(?<![\w.])\+\d{1,3}[\s.\-()]*\d(?:[\s.\-()]*\d){6,}")
_PHONE_00 = re.compile(r"(?<![\w.])00\d{2}[\s.\-]?\d(?:[\s.\-]?\d){6,}(?!\w)")
_DIGIT_RUN = re.compile(r"(?<![0-9A-Za-z_.\-/])\d{9,}(?![0-9A-Za-z_])")
_DIGIT_GROUPS = re.compile(r"(?<![\w.\-/])\d{2,4}(?:[ .\-/]\d{2,4}){2,5}(?![\w])")
_ISO_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?\b")
_IPV4 = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")


def _email_findings(line):
    for m in _EMAIL.finditer(line):
        domain = m.group(1).lower()
        if domain in ALLOWED_EMAIL_DOMAINS:
            continue
        if any(domain.endswith("." + d) for d in ("example.com", "example.org", "example.net")):
            continue
        yield "email"


def scan_line(line, denylist=()):
    """Return the rule names that match one line of text."""
    if IGNORE_MARK in line:
        return []
    rules = list(_email_findings(line))
    if _DRIVE.search(line):
        rules.append("windows-drive-path")
    if _UNC.search(line) or _UNC_ESCAPED.search(line):
        rules.append("unc-path")
    for rx in (_IBAN_COMPACT, _IBAN_SPACED):
        if any(sum(c.isdigit() for c in m.group(0)) >= 6 for m in rx.finditer(line)):
            rules.append("iban-like")
            break
    if _VAT_PREFIX.search(line) or _VAT_CONTEXT.search(line):
        rules.append("italian-vat-like")
    if _FISCAL_CODE.search(line):
        rules.append("fiscal-code-like")
    phone = any(len(set(c for c in m.group(0) if c.isdigit())) > 1
                for rx in (_PHONE_INTL, _PHONE_00) for m in rx.finditer(line))
    if not phone:
        phone = any(len(set(m.group(0))) > 1 for m in _DIGIT_RUN.finditer(line))
    if not phone:
        no_dates = _ISO_DATE.sub(" ", line)
        for m in _DIGIT_GROUPS.finditer(no_dates):
            text = m.group(0)
            if sum(c.isdigit() for c in text) >= 9 and not _IPV4.match(text):
                phone = True
                break
    if phone:
        rules.append("phone-like")
    low = line.lower()
    for i, term in enumerate(denylist, start=1):
        if term in low:
            rules.append("denylist-term-%d" % i)
    return rules


def load_denylist(path):
    if not path.is_file():
        return []
    terms = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        t = raw.strip().lower()
        if t and not t.startswith("#"):
            terms.append(t)
    return terms


def scan_tree(root, denylist=()):
    root = Path(root)
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            path = Path(dirpath) / name
            rel = path.relative_to(root).as_posix()
            for rule in scan_line(rel, denylist):
                found.append(Finding(rel, 0, rule + " (in the file name)"))
            try:
                if path.stat().st_size > MAX_BYTES:
                    continue
                data = path.read_bytes()
            except OSError:
                continue
            if b"\x00" in data[:8192]:
                continue                                    # binary
            text = data.decode("utf-8", errors="replace")
            for n, line in enumerate(text.splitlines(), start=1):
                for rule in scan_line(line, denylist):
                    found.append(Finding(rel, n, rule))
    return found


def describe(findings):
    return "\n".join("%s:%d  %s" % f for f in findings)


# ------------------------------------------------------------------------------------------------
# the real gate
# ------------------------------------------------------------------------------------------------
def test_repository_contains_no_private_data():
    findings = scan_tree(ROOT, load_denylist(ROOT / "private" / "denylist.txt"))
    assert not findings, "possible private data (matched text is not shown on purpose):\n" + describe(findings)


# ------------------------------------------------------------------------------------------------
# must-fail tests on temporary trees. Violations are assembled from fragments.
# ------------------------------------------------------------------------------------------------
BS = chr(92)
VIOLATIONS = {
    "email": "contact: jane.doe" + "@" + "acme-corp.it",
    "email-subdomain-trick": "write to bob" + "@" + "example.com.evil.io",
    "windows-drive-path": "see Z" + ":" + BS + "Data" + BS + "file.txt",
    "windows-drive-root": "root is Z" + ":" + BS,
    "windows-drive-hyphen-folder": "see Z" + ":" + BS + "Team-Docs" + BS + "x",
    "windows-drive-punct-folder": "see Y" + ":" + BS + "! Inbox",
    "windows-drive-single-letter-folder": "see D" + ":" + BS + "a" + BS + "b",
    "windows-drive-lowercase": "see c" + ":" + BS + "temp" + BS + "x",
    "windows-drive-path-escaped": "path = \"C" + ":" + BS + BS + "Users" + BS + BS + "x\"",
    "unc-path": "open " + BS * 2 + "fileserver1" + BS + "share" + BS + "folder",
    "unc-path-escaped": "open " + BS * 4 + "fileserver1" + BS * 2 + "share",
    "iban-like": "pay to IT" + "60" + "X0542811101000000123456 today",
    "iban-like-spaced": "pay to DE" + " ".join(["89", "3704", "0044", "0532", "0130", "00"]),
    "italian-vat-like": "VAT " + "IT" + "123456" + "78901",
    "italian-vat-like-context": "P.IVA: " + "01234" + "567890",
    "fiscal-code-like": "tax id " + "RSSMRA" + "85T10A562S",
    "phone-like": "call +39 " + "333 123" + "4567",
    "phone-like-00": "call 0039 " + "333 123" + "4567",
    "phone-like-bare": "call 333" + "1234567",
    "phone-like-groups": "call " + " ".join(["0432", "123", "4567", "89"]),
}


@pytest.mark.parametrize("name", sorted(VIOLATIONS))
def test_each_rule_catches_its_violation(tmp_path, name):
    (tmp_path / "doc.md").write_text("line one\n" + VIOLATIONS[name] + "\nline three\n", encoding="utf-8")
    findings = scan_tree(tmp_path)
    assert findings, "rule %s missed its planted violation" % name
    assert all(f.path == "doc.md" and f.line == 2 for f in findings)


def test_violation_in_a_nested_file_is_found(tmp_path):
    (tmp_path / "a" / "b").mkdir(parents=True)
    (tmp_path / "a" / "b" / "deep.py").write_text("# " + VIOLATIONS["email"] + "\n", encoding="utf-8")
    assert [f.path for f in scan_tree(tmp_path)] == ["a/b/deep.py"]


def test_rule_names_match_the_violation_kinds(tmp_path):
    kinds = {"email": "email", "windows-drive-path": "windows-drive-path", "unc-path": "unc-path",
             "iban-like": "iban-like", "italian-vat-like": "italian-vat-like", "fiscal-code-like": "fiscal-code-like",
             "phone-like": "phone-like"}
    for key, rule in kinds.items():
        assert rule in scan_line(VIOLATIONS[key]), key


CLEAN = [
    "someone" + "@" + "example.com",
    "team" + "@" + "mail.example.org",
    "12345+user" + "@" + "users.noreply.github.com",
    "uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1  # v7.0.1",
    "uses: actions/setup-python@v7.1.0",
    "pip install pytest@latest",
    "@pytest.mark.parametrize('x', [1])",
    "date 2026-12-12 and 12/08/2026 and 2026/12/12",
    "sha256 " + "a3f5c1d2e4b6" * 5 + "abcd",
    "zero hash " + "0" * 64,
    "hash with digits 3d3c42e5aac5ba805825da76410c181273ba90b1",
    "regulation (EU) 2025/40 and 2023/1115, EN 13430:2004",
    "HS 4415.20 and 441520, quantity 1.250,5",
    "ip 192.168.100.100 and 127.0.0.1",
    "paths like C" + BS + " are not here, but a/b/c and ./x are",
    "version 3.14.1 and python 3.9",
    "ACME-001, ORD-0001, Example Pallets Ltd",
    "price 1,234,567.89 EUR",
    "a:\nb: c",
    "relative path .." + BS + "docs" + BS + "x.md",
]


@pytest.mark.parametrize("line", CLEAN)
def test_clean_lines_pass(line):
    assert scan_line(line) == [], line


def test_clean_tree_passes(tmp_path):
    (tmp_path / "README.md").write_text("\n".join(CLEAN) + "\n", encoding="utf-8")
    assert scan_tree(tmp_path) == []


def test_ignore_marker_skips_only_that_line(tmp_path):
    text = VIOLATIONS["email"] + "  # " + IGNORE_MARK + "\n" + VIOLATIONS["email"] + "\n"
    (tmp_path / "a.txt").write_text(text, encoding="utf-8")
    assert [(f.path, f.line) for f in scan_tree(tmp_path)] == [("a.txt", 2)]


def test_skipped_directories_are_not_scanned(tmp_path):
    for d in (".git", "__pycache__", ".pytest_cache", "private", "node_modules", ".venv"):
        (tmp_path / d).mkdir()
        (tmp_path / d / "x.txt").write_text(VIOLATIONS["email"] + "\n", encoding="utf-8")
    assert scan_tree(tmp_path) == []
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "x.txt").write_text(VIOLATIONS["email"] + "\n", encoding="utf-8")
    assert [f.path for f in scan_tree(tmp_path)] == ["docs/x.txt"]


def test_binary_and_oversized_files_are_skipped(tmp_path):
    (tmp_path / "img.bin").write_bytes(b"\x89PNG\x00\x00" + VIOLATIONS["email"].encode())
    big = tmp_path / "big.txt"
    big.write_bytes((VIOLATIONS["email"] + "\n").encode() + b"x" * (MAX_BYTES + 10))
    assert scan_tree(tmp_path) == []


def test_latin1_file_does_not_crash(tmp_path):
    (tmp_path / "old.txt").write_bytes("caf\xe9 ".encode("latin-1") + VIOLATIONS["email"].encode() + b"\n")
    assert [f.path for f in scan_tree(tmp_path)] == ["old.txt"]


def test_denylist_terms_are_caught_case_insensitively_and_never_echoed(tmp_path):
    term = "Zorbulon Trading"
    deny = tmp_path / "private" / "denylist.txt"
    deny.parent.mkdir()
    deny.write_text("# internal names\n\n%s\n" % term, encoding="utf-8")
    (tmp_path / "doc.md").write_text("we asked ZORBULON trading for a quote\n", encoding="utf-8")
    findings = scan_tree(tmp_path, load_denylist(deny))
    assert [(f.path, f.line, f.rule) for f in findings] == [("doc.md", 1, "denylist-term-1")]
    assert term.lower() not in describe(findings).lower()


def test_denylist_also_checks_file_names(tmp_path):
    (tmp_path / "zorbulon-notes.md").write_text("harmless\n", encoding="utf-8")
    findings = scan_tree(tmp_path, ["zorbulon"])
    assert findings and "file name" in findings[0].rule


def test_missing_or_empty_denylist_is_fine(tmp_path):
    assert load_denylist(tmp_path / "nope.txt") == []
    p = tmp_path / "d.txt"
    p.write_text("\n# only a comment\n", encoding="utf-8")
    assert load_denylist(p) == []


def test_findings_never_contain_the_matched_text(tmp_path):
    (tmp_path / "doc.md").write_text(VIOLATIONS["email"] + "\n", encoding="utf-8")
    shown = describe(scan_tree(tmp_path))
    assert "acme-corp" not in shown and "jane" not in shown
