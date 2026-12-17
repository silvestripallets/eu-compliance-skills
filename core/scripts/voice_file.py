#!/usr/bin/env python3
"""voice_file - check and approve ``outbound-voice.md``, the file that says how a company writes e-mail.

Python 3.9+, standard library only.  This tool never sends, signs or releases anything and opens no
network connection.  A passing check means "the file is the one a named person approved, and it has not
expired".  It is not proof that a draft is correct, and the file it guards carries tone only: no authority,
no legal conclusion, no fact.

The file (see templates/outbound-voice.md)
  line 1       fixed sentence (LINE1); a different first line is refused
  header       ``key: value`` lines up to the first blank line.  Keys: schema_version (1), status
               (draft or approved), owner, approved_by, default_lang.  An agent writes ``status: draft``;
               a person sets ``approved`` and writes their own name in approved_by.
  body         at most 80 lines in all; tone only.  One ``## lang: xx`` block per language (openings and
               closings).  A language without an approved block cannot be used: there is no fallback.

The approval register is a hash-chained, append-only CSV (``register_append.py``).  Columns:
``date,approved_by,lang,voice_sha256,expires`` then ``prev_hash,row_hash``.  ``voice_sha256`` covers the
common part of the file plus the block of that language (blank lines ignored), so approving a second language
does not invalidate the first, and editing the common part invalidates all of them.

Commands
  check FILE --register R --lang xx [--today D] [--expect-head H | --head-file F | --allow-unchecked-head]
        Read-only.  FAIL codes: VOICE_ENCODING (BOM, CRLF, not UTF-8, no final newline), VOICE_LINE1,
        VOICE_LENGTH, VOICE_HEADER, VOICE_KEY, VOICE_SCHEMA, VOICE_STATUS, VOICE_LANG_BLOCK,
        VOICE_LANG_DUP, VOICE_REGISTER, VOICE_LANG_UNAPPROVED, VOICE_HASH, VOICE_APPROVER,
        VOICE_APPROVER_AGENT, VOICE_EXPIRED, VOICE_EXPIRES, VOICE_HEAD, VOICE_HEAD_UNCHECKED and the
        body-filter codes VOICE_BODY_*.  Without the head that the person kept outside the repository the
        check fails closed: a row appended by someone with write access is invisible without it.
  approve FILE --register R --name NAME --lang xx [--expires-days N] [--head-out F]
        Run by a person at a terminal (no terminal, no approval, and there is no flag that skips this).
        Normalises the file (UTF-8 without BOM, LF), appends one row to the register and prints the head of
        the chain.  It sends nothing: the person keeps the head somewhere outside the repository.

Output lines: ``PASS|WARN|FAIL <CODE> <message>``.  Exit: 0 no FAIL (and no WARN with --strict), 1 FAIL,
2 usage / IO error.
"""
import argparse
import os
import re
import sys
import tempfile
from collections import namedtuple
from datetime import date, timedelta
import hashlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import facts_check  # noqa: E402
import register_append as ra  # noqa: E402
import register_check as rc  # noqa: E402

Result = namedtuple("Result", "level code message")

LINE1 = "Come questa azienda scrive le email in uscita. Solo tono, nessuna autorità."
MAX_LINES = 80
MAX_EXPIRES_DAYS = 90
SCHEMA_VERSION = "1"
REGISTER_COLUMNS = ["date", "approved_by", "lang", "voice_sha256", "expires"]
HEADER_KEYS = ("schema_version", "status", "owner", "approved_by", "default_lang")
V2_KEYS = ("knowledge_source", "visibility")
STATUSES = ("draft", "approved")

_LANG_RE = re.compile(r"^[a-z]{2,3}(?:-[a-z0-9]{2,8})?$")
_BLOCK_RE = re.compile(r"^## lang: (\S+)[ \t]*$")
_HEADING_RE = re.compile(r"^#{1,6} ")
_KEY_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):[ \t]*(.*)$")


# --------------------------------------------------------------------------
# text handling
# --------------------------------------------------------------------------
def normalize(raw):
    """Bytes of a voice file -> UTF-8 bytes without BOM, LF line ends, one final newline.

    Raises ValueError when the bytes are not UTF-8."""
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("not valid UTF-8: %s" % exc)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if not text.endswith("\n"):
        text += "\n"
    return text.encode("utf-8")


def valid_lang(lang):
    return isinstance(lang, str) and bool(_LANG_RE.match(lang))


Parsed = namedtuple("Parsed", "lines header header_end blocks common_idx dup_langs")


def parse(text):
    """Split a normalised voice text into header, language blocks and the common part.

    header: list of (key, value, line_index).  blocks: lang -> (first, last+1) line indexes.
    common_idx: indexes of the lines that belong to no language block."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    header = []
    i = 1
    while i < len(lines) and lines[i].strip() != "":
        m = _KEY_RE.match(lines[i])
        header.append((m.group(1), m.group(2).strip(), i) if m else (None, lines[i], i))
        i += 1
    blocks = {}
    dups = []
    in_block = None
    start = 0
    in_block_idx = set()
    for idx in range(i, len(lines)):
        ln = lines[idx]
        m = _BLOCK_RE.match(ln)
        if m or _HEADING_RE.match(ln):
            if in_block is not None:
                blocks.setdefault(in_block, []).append((start, idx))
                in_block = None
            if m:
                lang = m.group(1)
                if lang in blocks:
                    dups.append(lang)
                in_block, start = lang, idx
        if in_block is not None:
            in_block_idx.add(idx)
    if in_block is not None:
        blocks.setdefault(in_block, []).append((start, len(lines)))
    merged = {lang: spans for lang, spans in blocks.items()}
    common_idx = [k for k in range(len(lines)) if k not in in_block_idx]
    return Parsed(lines, header, i, merged, common_idx, dups)


def lang_digest(text, lang):
    """SHA-256 of the common part plus the block of *lang* (blank lines and trailing spaces ignored).

    None when the file has no block for *lang*."""
    p = parse(text)
    if lang not in p.blocks:
        return None
    sig = lambda idxs: [p.lines[k].rstrip() for k in idxs if p.lines[k].strip()]  # noqa: E731
    block_idx = [k for a, b in p.blocks[lang] for k in range(a, b)]
    payload = "\n".join(sig(p.common_idx)) + "\n--lang:" + lang + "--\n" + "\n".join(sig(block_idx))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _header_dict(p):
    return {k: v for k, v, _ in p.header if k}


# --------------------------------------------------------------------------
# structural checks (no register involved)
# --------------------------------------------------------------------------
def _check_encoding(raw):
    res = []
    if raw.startswith(b"\xef\xbb\xbf"):
        res.append(Result("FAIL", "VOICE_ENCODING", "the file starts with a byte order mark; the approval hash needs UTF-8 without BOM"))
    try:
        raw.decode("utf-8")
    except UnicodeDecodeError:
        res.append(Result("FAIL", "VOICE_ENCODING", "the file is not valid UTF-8"))
        return res
    if b"\r" in raw:
        res.append(Result("FAIL", "VOICE_ENCODING", "the file has CR or CRLF line ends; the approval hash needs LF"))
    if raw and not raw.endswith(b"\n"):
        res.append(Result("FAIL", "VOICE_ENCODING", "the file does not end with a line feed"))
    return res


def _check_line1(lines):
    if not lines or lines[0] != LINE1:
        return [Result("FAIL", "VOICE_LINE1", "line 1 is not the fixed sentence: %r" % LINE1)]
    return []


def _check_length(lines):
    if len(lines) > MAX_LINES:
        return [Result("FAIL", "VOICE_LENGTH", "the file has %d lines; the limit is %d" % (len(lines), MAX_LINES))]
    return []


def _check_header(p):
    res = []
    seen = set()
    for key, value, idx in p.header:
        if key is None:
            res.append(Result("FAIL", "VOICE_HEADER", "line %d: the header holds only 'key: value' lines up to the first blank line" % (idx + 1)))
            continue
        if key in seen:
            res.append(Result("FAIL", "VOICE_KEY", "line %d: key %r appears twice" % (idx + 1, key)))
        seen.add(key)
        if key in V2_KEYS:
            res.append(Result("FAIL", "VOICE_KEY", "line %d: %r belongs to version 2 and is not accepted in schema 1" % (idx + 1, key)))
        elif key not in HEADER_KEYS:
            res.append(Result("FAIL", "VOICE_KEY", "line %d: unknown header key %r (allowed: %s)" % (idx + 1, key, ", ".join(HEADER_KEYS))))
    h = _header_dict(p)
    if h.get("schema_version") != SCHEMA_VERSION:
        res.append(Result("FAIL", "VOICE_SCHEMA", "schema_version must be %s" % SCHEMA_VERSION))
    status = h.get("status")
    if status == "draft":
        res.append(Result("FAIL", "VOICE_STATUS", "status is draft: a person must read the file and set approved"))
    elif status != "approved":
        res.append(Result("FAIL", "VOICE_STATUS", "status must be draft or approved"))
    default = h.get("default_lang", "")
    if not valid_lang(default):
        res.append(Result("FAIL", "VOICE_HEADER", "default_lang must be a language code such as it or en"))
    elif default not in p.blocks:
        res.append(Result("FAIL", "VOICE_LANG_BLOCK", "default_lang %r has no '## lang: %s' block" % (default, default)))
    approver = h.get("approved_by", "")
    if status == "approved":
        if not approver:
            res.append(Result("FAIL", "VOICE_APPROVER", "approved_by is empty: the approver writes their own name in the header"))
        elif facts_check.is_agent_name(approver):
            res.append(Result("FAIL", "VOICE_APPROVER_AGENT", "approved_by %r looks like an agent, not a person" % approver))
    for lang in p.dup_langs:
        res.append(Result("FAIL", "VOICE_LANG_DUP", "language %r has more than one block" % lang))
    return res


# ---- the body filter -------------------------------------------------------
# Patterns, not meaning.  The file is for tone: it must not hold an address, a name in a signature
# role, a list of banned phrases, a customer name, a price, a code or a quantity, a network path or
# personal data.  A finding names the line and the rule and never shows the text, because the output
# may end up in a public CI log.  What the patterns miss is listed in docs/LIMITS.md.
_CAP = r"[A-ZÀ-ÖØ-Þ]"
_NAME_WORD = _CAP + r"[\w'’.\-]*"
_NAME_2_4 = re.compile(r"^" + _NAME_WORD + r"(?:\s+" + _NAME_WORD + r"){1,3}$")
_NAME_1_4 = re.compile(r"^" + _NAME_WORD + r"(?:\s+" + _NAME_WORD + r"){0,3}$")
_SIGNOFF = (r"(?:cordiali\s+saluti|distinti\s+saluti|i\s+miei\s+saluti|saluti|kind\s+regards|best\s+regards|"
            r"warm\s+regards|regards|sincerely|yours\s+faithfully|yours\s+sincerely|mit\s+freundlichen\s+gr(?:ü|ue)(?:ß|ss)en|"
            r"freundliche\s+gr(?:ü|ue)(?:ß|ss)e|cordialement|atentamente|saludos)")
_SIGNOFF_RE = re.compile(r"(?i)\b" + _SIGNOFF + r"\b")
_SIGNOFF_NAME_SAME_LINE = re.compile(r"(?i)\b" + _SIGNOFF + r"[,;]?[ \t]+(" + _NAME_1_4.pattern[1:-1] + r")[ \t]*$")
_SIGNATURE_LABEL = re.compile(r"(?i)^\s*(?:[-*•]\s*)?(?:firma|firmatario|signature|signed\s+by|unterschrift|sign[- ]off\s+name)\s*:\s*(.+?)\s*$")
_PHRASELIST_LABEL = [re.compile(p) for p in (
    r"(?i)\b(?:frasi|parole|espressioni|formule|termini)\s+(?:vietat\w+|proibit\w+|bandit\w+|da\s+(?:non\s+usare|evitare))",
    r"(?i)\bparole\s+da\s+non\s+usare",
    r"(?i)\b(?:forbidden|banned|prohibited|blacklisted)\s+(?:phrases?|words?|terms?|expressions?)",
    r"(?i)\b(?:phrases?|words?|terms?)\s+to\s+(?:avoid|never\s+use)",
    r"(?i)\b(?:blacklist|blocklist|denylist|lista\s+nera)\b",
    r"(?i)\bverbotene\s+(?:phrasen|w(?:ö|oe)rter|ausdr(?:ü|ue)cke)",
)]
_QUOTED_BULLET = re.compile(r"^\s*[-*•]\s*[\"“«'‘].{1,70}[\"”»'’]\s*[.,;]?\s*$")
_LEGAL_FORMS = (r"(?:S\.?\s?r\.?\s?l\.?s?|S\.?\s?p\.?\s?A\.?|S\.?\s?n\.?\s?c\.?|S\.?\s?a\.?\s?s\.?|GmbH|AG|Ltd\.?|Limited|LLC|"
                r"Inc\.?|Corp\.?|B\.?V\.?|N\.?V\.?|SARL|S\.A\.|S\.L\.|Oy|AB)")
_COMPANY = re.compile(_CAP + r"[\w&'’\-]*(?:\s+" + _CAP + r"[\w&'’\-]*)*\s+" + _LEGAL_FORMS + r"(?![\w])")
_PARTY_LABEL = re.compile(r"(?i)^\s*(?:[-*•]\s*)?(?:clienti?|client|customer|fornitore|supplier|destinatario|recipient|azienda|company)\s*:\s*(.+?)\s*$")
_EMAIL_RE = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
_PRICE_RES = [re.compile(p) for p in (
    r"[€$£]\s*\d",
    r"\d[\d.,]*\s*[€$£]",
    r"(?i)\b\d[\d.,]*\s*(?:eur|euro|usd|gbp|chf)\b",
    r"(?i)\b(?:prezzo|prezzi|price|prices|preis|costo|cost|tariffa|listino)\b[^.\n]{0,20}?\d",
)]
_QUANTITY_RES = [re.compile(p) for p in (
    r"(?i)(?<![\w.,])\d[\d.,]*\s*(?:kg|mg|mm|cm|dm|km|m2|m²|m3|m³|ml|ppm|pz|pcs|pezzi|pieces|units|unità|bancali|pallets?|"
    r"tonnellate|tons?|litri|liters?|litres?)(?![\w])",
    r"(?<![\w.,])\d[\d.,]*\s*%",
)]
_CODE_RES = [re.compile(p) for p in (
    r"\b[A-Z]{2,6}[-_/]\d{1,}[A-Z0-9\-]*\b",
    r"(?<![\d\-])\d{4}[-/]\d{3,}\b",
    r"#\s?\d{3,}",
)]
_PATH_RES = [re.compile(p) for p in (
    r"\\\\[\w.$\-]+\\",
    r"\\\\\\\\[\w.$\-]+\\\\",
    r"(?<![\w])[A-Za-z]:[\\/]",
    r"(?i)\bfile://",
    r"(?i)\bhttps?://",
    r"(?i)\bwww\.\w",
    r"(?<![\w.])/(?:home|Users|srv|mnt|var|etc|opt|usr|data)/\w",
)]
_PERSONAL_RES = [re.compile(p) for p in (
    r"(?<![\w.])\+\d{1,3}[\s.\-()]*\d(?:[\s.\-()]*\d){6,}",
    r"(?<![\w.])00\d{2}[\s.\-]?\d(?:[\s.\-]?\d){6,}(?!\w)",
    r"(?<![0-9A-Za-z_.\-/])\d{9,}(?![0-9A-Za-z_])",
    r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b",
    r"\b[A-Z]{2}\d{2}(?: [A-Z0-9]{4}){3,7}(?: [A-Z0-9]{1,3})?\b",
    r"\bIT[ \-]?\d{11}\b",
    r"(?i)\b(?:p\.?\s*iva|partita\s+iva|vat(?:\s*(?:no\.?|number|id))?)\s*[:#.]?\s*(?:IT)?\s*\d{8,}",
    r"\b[A-Z]{6}\d{2}[A-EHLMPR-T]\d{2}[A-Z]\d{3}[A-Z]\b",
    r"(?i)\b(?:codice\s+fiscale|date\s+of\s+birth|data\s+di\s+nascita|nato\s+il|nata\s+il|born\s+on)\b",
)]


def _finding(code, line_no, what):
    return Result("FAIL", code, "line %d: %s (the text is not shown)" % (line_no, what))


def _body_findings(p, denylist):
    """Findings of the body filter.  The header is excluded, except that it may not hold an address or a path."""
    res = []
    for key, value, idx in p.header:
        if key and (_EMAIL_RE.search(value) or "://" in value or "\\" in value):
            res.append(Result("FAIL", "VOICE_HEADER", "line %d: the header names an owner and an approver only, no address or path "
                              "(the text is not shown)" % (idx + 1)))
    in_block = set()
    for spans in p.blocks.values():
        for a, b in spans:
            in_block.update(range(a, b))
    deny = [t for t in denylist if t]
    lines = p.lines
    quoted_run = 0
    for idx in range(p.header_end, min(len(lines), 400)):
        ln = lines[idx]
        n = idx + 1
        if not ln.strip():
            quoted_run = 0
            continue
        found = []
        if _EMAIL_RE.search(ln):
            found.append(("VOICE_BODY_EMAIL", "an e-mail address"))
        m = _SIGNATURE_LABEL.match(ln)
        if m and _NAME_1_4.match(m.group(1).rstrip(".")):
            found.append(("VOICE_BODY_SIGNATURE", "a name in a signature role"))
        elif _SIGNOFF_NAME_SAME_LINE.search(ln):
            found.append(("VOICE_BODY_SIGNATURE", "a name after a sign-off phrase"))
        elif _SIGNOFF_RE.search(ln):
            nxt = next((lines[k] for k in range(idx + 1, min(len(lines), idx + 4)) if lines[k].strip()), "")
            if nxt and not nxt.lstrip().startswith(("#", "-", "*", "•")) and _NAME_2_4.match(nxt.strip()):
                found.append(("VOICE_BODY_SIGNATURE", "a name on the line after a sign-off phrase"))
        if any(rx.search(ln) for rx in _PHRASELIST_LABEL):
            found.append(("VOICE_BODY_PHRASELIST", "a list of forbidden or banned phrases"))
        if idx not in in_block and _QUOTED_BULLET.match(ln):
            quoted_run += 1
            if quoted_run == 3:
                found.append(("VOICE_BODY_PHRASELIST", "a list of quoted phrases"))
        else:
            quoted_run = 0
        m = _PARTY_LABEL.match(ln)
        if _COMPANY.search(ln) or (m and (_NAME_1_4.match(m.group(1).rstrip(".")) or _COMPANY.search(m.group(1)))):
            found.append(("VOICE_BODY_NAME", "a customer or company name"))
        if any(rx.search(ln) for rx in _PRICE_RES):
            found.append(("VOICE_BODY_PRICE", "a price"))
        if any(rx.search(ln) for rx in _QUANTITY_RES):
            found.append(("VOICE_BODY_QUANTITY", "a quantity with a unit"))
        if any(rx.search(ln) for rx in _CODE_RES):
            found.append(("VOICE_BODY_CODE", "a product, order or document code"))
        if any(rx.search(ln) for rx in _PATH_RES):
            found.append(("VOICE_BODY_PATH", "a network path, a drive path or a web address"))
        if any(rx.search(ln) for rx in _PERSONAL_RES):
            found.append(("VOICE_BODY_PERSONAL", "personal or bank data"))
        low = ln.lower()
        for k, term in enumerate(deny, start=1):
            if term in low:
                found.append(("VOICE_BODY_DENYLIST", "a term from the local denylist (entry %d)" % k))
        res.extend(_finding(code, n, what) for code, what in found)
    return res


def structure_results(raw, denylist=()):
    """Everything that can be checked on the file alone.  Returns (results, normalised text or None)."""
    res = _check_encoding(raw)
    try:
        text = normalize(raw).decode("utf-8")
    except ValueError:
        return res, None
    lines = text.split("\n")[:-1]
    res += _check_line1(lines)
    res += _check_length(lines)
    p = parse(text)
    res += _check_header(p)
    res += _body_findings(p, denylist)
    return res, text


# --------------------------------------------------------------------------
# the register
# --------------------------------------------------------------------------
def _read_register(path):
    """Return (rows, results).  rows are the free-column lists plus the two hash columns."""
    res = []
    if not os.path.isfile(path):
        return None, [Result("FAIL", "VOICE_REGISTER", "approval register not found: %s" % path)]
    try:
        head_cols, rows = rc.read_register(path)
    except (OSError, UnicodeDecodeError) as exc:
        return None, [Result("FAIL", "VOICE_REGISTER", "cannot read the register: %s" % exc)]
    if not head_cols:
        return None, [Result("FAIL", "VOICE_REGISTER", "the register has no header row")]
    if head_cols[:-2] != REGISTER_COLUMNS:
        return None, [Result("FAIL", "VOICE_REGISTER", "register columns must be %s" % ",".join(REGISTER_COLUMNS + rc.HASH_COLUMNS))]
    for level, code, msg in rc.check_rows(head_cols, rows):
        if level == "FAIL":
            res.append(Result("FAIL", "VOICE_REGISTER", "%s: %s" % (code, msg)))
    return rows, res


def _head_of(rows):
    return rows[-1][-1] if rows else rc.ZERO


def _check_head(rows, expect_head, allow_unchecked):
    if expect_head:
        if _head_of(rows).lower() != expect_head.strip().lower():
            return [Result("FAIL", "VOICE_HEAD", "the head of the register differs from the one recorded outside the repository: "
                           "rows were added, removed or rewritten since then")]
        return [Result("PASS", "VOICE_HEAD", "the head of the register matches the recorded one")]
    if allow_unchecked:
        return [Result("WARN", "VOICE_HEAD_UNCHECKED", "the recorded head was not given: a row appended by someone with write access is not detected")]
    return [Result("FAIL", "VOICE_HEAD_UNCHECKED", "no recorded head given (--expect-head or --head-file): without it a row appended "
                   "by someone with write access cannot be seen")]


def _last_row(rows, lang):
    for r in reversed(rows):
        if r[2] == lang:
            return r
    return None


def check_voice(raw, register_path, lang, today=None, expect_head=None, allow_unchecked_head=False, denylist=()):
    """Run every check.  *raw* is the file as bytes.  Returns a list of Result."""
    today = today or date.today()
    res, text = structure_results(raw, denylist)
    if not valid_lang(lang):
        res.append(Result("FAIL", "VOICE_LANG_BLOCK", "%r is not a language code" % (lang,)))
        return res
    p = parse(text) if text is not None else None
    if p is not None and lang not in p.blocks:
        res.append(Result("FAIL", "VOICE_LANG_BLOCK", "the file has no '## lang: %s' block: the draft language has no approved "
                          "openings and closings (there is no fallback and no translation)" % lang))
    rows, reg_res = _read_register(register_path)
    res += reg_res
    if rows is None or any(r.level == "FAIL" for r in reg_res):
        return res
    res += _check_head(rows, expect_head, allow_unchecked_head)
    row = _last_row(rows, lang)
    if row is None:
        res.append(Result("FAIL", "VOICE_LANG_UNAPPROVED", "no approval row for language %r in the register" % lang))
        return res
    approved_on, approver, _l, sha, expires = row[:5]
    if facts_check.is_agent_name(approver):
        res.append(Result("FAIL", "VOICE_APPROVER_AGENT", "the register row of %r names %r, which looks like an agent" % (lang, approver)))
    d_on, d_exp = facts_check.parse_date(approved_on), facts_check.parse_date(expires)
    if d_on is None or d_exp is None:
        res.append(Result("FAIL", "VOICE_REGISTER", "the row of %r has a date that is not YYYY-MM-DD" % lang))
    else:
        if d_exp - d_on > timedelta(days=MAX_EXPIRES_DAYS) or d_exp < d_on:
            res.append(Result("FAIL", "VOICE_EXPIRES", "the approval of %r lasts more than %d days" % (lang, MAX_EXPIRES_DAYS)))
        if today > d_exp:
            res.append(Result("FAIL", "VOICE_EXPIRED", "the approval of %r expired on %s: a person must read the file and approve again" % (lang, expires)))
    if text is not None and lang in p.blocks:
        if lang_digest(text, lang) != sha:
            res.append(Result("FAIL", "VOICE_HASH", "the file (common part plus block %r) is not the one approved on %s" % (lang, approved_on)))
    if p is not None:
        header = _header_dict(p)
        default = header.get("default_lang", "")
        drow = _last_row(rows, default) if valid_lang(default) else None
        if drow is None or drow[1] != header.get("approved_by", ""):
            res.append(Result("FAIL", "VOICE_APPROVER", "approved_by in the header does not match the approver of the default language in the register"))
    if not any(r.level == "FAIL" for r in res):
        res.append(Result("PASS", "VOICE_CHECK", "language %r approved by %s on %s, valid until %s" % (lang, approver, approved_on, expires)))
    return res


# --------------------------------------------------------------------------
# approve
# --------------------------------------------------------------------------
def _atomic_write(path, data):
    d = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".voice-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def approve(path, register_path, name, lang, today=None, expires_days=MAX_EXPIRES_DAYS, denylist=(), dry_run=False):
    """Append one approval row.  Returns (results, head); head is None when nothing was written.

    This function does not ask for a person: the command line does (a terminal is required there).
    On any FAIL nothing is written, and the file is left as it was."""
    today = today or date.today()
    name = (name or "").strip()
    res = []
    if not name or facts_check.is_agent_name(name):
        res.append(Result("FAIL", "VOICE_APPROVER_AGENT", "the approver must be a named person, not %r" % name))
    if not valid_lang(lang):
        res.append(Result("FAIL", "VOICE_LANG_BLOCK", "%r is not a language code" % (lang,)))
    if not isinstance(expires_days, int) or not 1 <= expires_days <= MAX_EXPIRES_DAYS:
        res.append(Result("FAIL", "VOICE_EXPIRES", "the approval lasts between 1 and %d days" % MAX_EXPIRES_DAYS))
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError as exc:
        return res + [Result("FAIL", "VOICE_IO", "cannot read %s: %s" % (path, exc))], None
    sres, text = structure_results(raw, denylist)
    # a BOM, CRLF or a missing final newline is what approve repairs: only a file that is not UTF-8 stops here
    res += [r for r in sres if not (r.code == "VOICE_ENCODING" and text is not None)]
    if text is not None and valid_lang(lang):
        p = parse(text)
        if lang not in p.blocks:
            res.append(Result("FAIL", "VOICE_LANG_BLOCK", "the file has no '## lang: %s' block to approve" % lang))
        header = _header_dict(p)
        if lang == header.get("default_lang") and header.get("approved_by", "") != name:
            res.append(Result("FAIL", "VOICE_APPROVER", "approved_by in the header must be %r for the default language: write your name there first" % name))
    rows = []
    if os.path.exists(register_path):
        rows, reg_res = _read_register(register_path)
        res += reg_res
    if any(r.level == "FAIL" for r in res) or text is None:
        return res, None
    expires = (today + timedelta(days=expires_days)).isoformat()
    digest = lang_digest(text, lang)
    if dry_run:
        return res + [Result("PASS", "VOICE_DRY_RUN", "would approve language %r, sha256 %s, valid until %s" % (lang, digest, expires))], None
    new_bytes = text.encode("utf-8")
    if new_bytes != raw:
        _atomic_write(path, new_bytes)
        res.append(Result("PASS", "VOICE_NORMALISED", "the file was rewritten as UTF-8 without BOM, LF line ends"))
    values = [today.isoformat(), name, lang, digest, expires]
    header_arg = None if os.path.exists(register_path) else ",".join(REGISTER_COLUMNS)
    out = ra.append_row(register_path, values, header=header_arg, strict=True)
    if any(r[0] == "FAIL" for r in out):
        res += [Result("FAIL", "VOICE_REGISTER", "%s: %s" % (c, m)) for lv, c, m in out if lv == "FAIL"]
        return res, None
    _, rows2 = rc.read_register(register_path)
    head = _head_of(rows2)
    res.append(Result("PASS", "VOICE_APPROVED", "language %r approved by %s, valid until %s" % (lang, name, expires)))
    return res, head


# --------------------------------------------------------------------------
# selftest
# --------------------------------------------------------------------------
_ST_TONE = [
    "# Tono", "- Frasi brevi e dirette.", "- Una richiesta per messaggio.", "",
    "# Autorità", "Questo file descrive solo il tono. Le regole dure stanno nel livello di rilascio.", "",
    "# Firma", "Solo nome di battesimo.",
]
_ST_BLOCKS = {
    "it": ["## lang: it", 'Aperture: "Buongiorno,".', 'Chiusure: "Cordiali saluti,".'],
    "en": ["## lang: en", 'Openings: "Good morning,".', 'Closings: "Kind regards,".'],
}


def _st_text(status="approved", approver="Alex Example", langs=("it",), extra_header=(), line1=None, tone=None):
    head = [LINE1 if line1 is None else line1, "schema_version: 1", "status: " + status, "owner: Example Pallets Ltd",
            "approved_by: " + approver, "default_lang: it"] + list(extra_header)
    lines = head + [""] + list(_ST_TONE if tone is None else tone)
    for lang in langs:
        lines += [""] + _ST_BLOCKS[lang]
    return "\n".join(lines) + "\n"


def _st_tone_with(extra):
    return _ST_TONE[:3] + extra.split("\n") + _ST_TONE[3:]


def run_selftest():
    out = []
    today = date(2026, 12, 14)

    def setup(tmp, text=None, langs=("it",)):
        f, reg = os.path.join(tmp, "v.md"), os.path.join(tmp, "r.csv")
        with open(f, "wb") as fh:
            fh.write((text if text is not None else _st_text(langs=langs)).encode("utf-8"))
        return f, reg

    def approved(tmp, langs=("it",)):
        f, reg = setup(tmp, langs=langs)
        _, head = approve(f, reg, "Alex Example", "it", today=today)
        return f, reg, head

    def raw_of(f):
        with open(f, "rb") as fh:
            return fh.read()

    def d_clean(tmp):
        f, reg, head = approved(tmp)
        return check_voice(raw_of(f), reg, "it", today, expect_head=head)

    def d_text(text):
        def run(tmp):
            f, reg, head = approved(tmp)
            return check_voice(text.encode("utf-8"), reg, "it", today, allow_unchecked_head=True)
        return run

    def d_bytes(fn):
        def run(tmp):
            f, reg, head = approved(tmp)
            return check_voice(fn(raw_of(f)), reg, "it", today, allow_unchecked_head=True)
        return run

    def d_lang(lang):
        def run(tmp):
            f, reg, head = approved(tmp)
            return check_voice(raw_of(f), reg, lang, today, allow_unchecked_head=True)
        return run

    def d_unapproved_block(tmp):
        f, reg, head = approved(tmp)
        with open(f, "wb") as fh:
            fh.write(_st_text(langs=("it", "en")).encode("utf-8"))
        return check_voice(raw_of(f), reg, "en", today, allow_unchecked_head=True)

    def d_edited_after(tmp):
        f, reg, head = approved(tmp)
        return check_voice(raw_of(f).replace(b"Frasi brevi", b"Frasi lunghe"), reg, "it", today, allow_unchecked_head=True)

    def d_expired(tmp):
        f, reg, head = approved(tmp)
        return check_voice(raw_of(f), reg, "it", date(2027, 6, 1), allow_unchecked_head=True)

    def d_appended_row(tmp):
        f, reg, head = approved(tmp)
        new = raw_of(f).replace(b"Frasi brevi", b"Frasi brevissime")
        with open(f, "wb") as fh:
            fh.write(new)
        ra.append_row(reg, ["2026-12-14", "Alex Example", "it", lang_digest(new.decode("utf-8"), "it"), "2027-03-14"])
        return check_voice(new, reg, "it", today, expect_head=head)

    def d_no_head(tmp):
        f, reg, head = approved(tmp)
        return check_voice(raw_of(f), reg, "it", today)

    def d_edited_row(tmp):
        f, reg, head = approved(tmp)
        with open(reg, "rb") as fh:
            data = fh.read().replace(b"Alex Example", b"Mallory Example")
        with open(reg, "wb") as fh:
            fh.write(data)
        return check_voice(raw_of(f), reg, "it", today, allow_unchecked_head=True)

    def d_agent_row(tmp):
        text = _st_text(approver="Claude Assistant")
        f, reg = setup(tmp, text)
        ra.append_row(reg, ["2026-12-14", "Claude Assistant", "it", lang_digest(text, "it"), "2027-03-14"],
                      header=",".join(REGISTER_COLUMNS))
        return check_voice(raw_of(f), reg, "it", today, allow_unchecked_head=True)

    def d_header_mismatch(tmp):
        f, reg, head = approved(tmp)
        return check_voice(_st_text(approver="Someone Else").encode("utf-8"), reg, "it", today, allow_unchecked_head=True)

    def d_second_lang_edit(tmp):
        f, reg = setup(tmp, langs=("it", "en"))
        approve(f, reg, "Alex Example", "it", today=today)
        approve(f, reg, "Sam Sample", "en", today=today)
        return check_voice(raw_of(f).replace(b"Good morning", b"Hello"), reg, "en", today, allow_unchecked_head=True)

    padded = _st_text(tone=_ST_TONE + ["- una riga in più"] * 80)
    planted = [
        ("line 1 changed", d_text(_st_text(line1="Come scriviamo. Tutto.")), "VOICE_LINE1"),
        ("byte order mark", d_bytes(lambda b: b"\xef\xbb\xbf" + b), "VOICE_ENCODING"),
        ("CRLF line ends", d_bytes(lambda b: b.replace(b"\n", b"\r\n")), "VOICE_ENCODING"),
        ("not UTF-8", d_bytes(lambda b: b.replace(b"Frasi", b"Fr\xe0si")), "VOICE_ENCODING"),
        ("more than 80 lines", d_text(padded), "VOICE_LENGTH"),
        ("version 2 key in the header", d_text(_st_text(extra_header=["visibility: public"])), "VOICE_KEY"),
        ("wrong schema_version", d_bytes(lambda b: b.replace(b"schema_version: 1", b"schema_version: 2")), "VOICE_SCHEMA"),
        ("status draft", d_text(_st_text(status="draft")), "VOICE_STATUS"),
        ("language without a block", d_lang("de"), "VOICE_LANG_BLOCK"),
        ("block without an approved row", d_unapproved_block, "VOICE_LANG_UNAPPROVED"),
        ("file edited after approval", d_edited_after, "VOICE_HASH"),
        ("edit of another language's block", d_second_lang_edit, "VOICE_HASH"),
        ("approval expired", d_expired, "VOICE_EXPIRED"),
        ("row appended after the recorded head", d_appended_row, "VOICE_HEAD"),
        ("no recorded head given", d_no_head, "VOICE_HEAD_UNCHECKED"),
        ("register row edited by hand", d_edited_row, "VOICE_REGISTER"),
        ("approver that looks like an agent", d_agent_row, "VOICE_APPROVER_AGENT"),
        ("header names someone else", d_header_mismatch, "VOICE_APPROVER"),
    ]
    planted += _body_selftest_cases(_st_text, _st_tone_with, d_text)
    with tempfile.TemporaryDirectory() as tmp:
        sub = os.path.join(tmp, "clean")
        os.mkdir(sub)
        fails = [r for r in d_clean(sub) if r.level == "FAIL"]
        out.append(("FAIL", "SELFTEST_CLEAN", "an approved file produced FAIL %s" % fails[0].code) if fails
                   else ("PASS", "SELFTEST_CLEAN", "an approved file has no FAIL"))
        for n, (name, run, code) in enumerate(planted):
            sub = os.path.join(tmp, "case%d" % n)
            os.mkdir(sub)
            got = run(sub)
            if any(r.level == "FAIL" and r.code == code for r in got):
                out.append(("PASS", "SELFTEST_CAUGHT", "%s -> %s" % (name, code)))
            else:
                out.append(("FAIL", "SELFTEST_MISSED", "%s: expected FAIL %s, got %s" % (
                    name, code, sorted({r.code for r in got if r.level != "PASS"}) or "nothing")))
        # approve: a draft writes nothing and leaves the file alone
        sub = os.path.join(tmp, "approve")
        os.mkdir(sub)
        f, reg = setup(sub, _st_text(status="draft"))
        before = raw_of(f)
        res, head = approve(f, reg, "Alex Example", "it", today=today)
        ok = head is None and not os.path.exists(reg) and raw_of(f) == before and any(r.code == "VOICE_STATUS" for r in res)
        out.append(("PASS" if ok else "FAIL", "SELFTEST_CAUGHT" if ok else "SELFTEST_MISSED", "a draft cannot be approved -> VOICE_STATUS"))
    return out


def _body_selftest_cases(st_text, st_tone_with, d_text):
    """One planted defect per body-filter code.  Strings that look like private data are assembled at run time."""
    at = "@"
    unc = "\\\\" + "server01" + "\\" + "share"
    phone = " ".join(["+39", "0461", "123456"])
    cases = [
        ("an e-mail address in the body", "Scrivere a " + "info" + at + "example.com.", "VOICE_BODY_EMAIL"),
        ("a name in a signature role", "Firma: Mario Rossi", "VOICE_BODY_SIGNATURE"),
        ("a name under a sign-off phrase", 'Chiudere con "Cordiali saluti," e poi:\nMario Rossi', "VOICE_BODY_SIGNATURE"),
        ("a list of forbidden phrases", "Frasi vietate: a breve, prossimamente", "VOICE_BODY_PHRASELIST"),
        ("a company name", "Cliente: Bianchi Pallet S.r.l.", "VOICE_BODY_NAME"),
        ("a price", "Indicare 12,50 € al pezzo.", "VOICE_BODY_PRICE"),
        ("a quantity with a unit", "Ordini da 500 kg in su.", "VOICE_BODY_QUANTITY"),
        ("a product code", "Citare sempre ACME-001.", "VOICE_BODY_CODE"),
        ("a network path", "Le bozze stanno in " + unc, "VOICE_BODY_PATH"),
        ("a telephone number", "Telefono " + phone, "VOICE_BODY_PERSONAL"),
    ]
    out = [(name, d_text(st_text(tone=st_tone_with(line))), code) for name, line, code in cases]
    out.append(("an address in the header",
                d_text(st_text(approver="Maria Esempio m" + at + "example.com")), "VOICE_HEADER"))
    return out


# --------------------------------------------------------------------------
# command line
# --------------------------------------------------------------------------
def _iso_date(text):
    d = facts_check.parse_date(text)
    if d is None:
        raise argparse.ArgumentTypeError("%r is not an ISO date (YYYY-MM-DD)" % text)
    return d


def _read_head_file(path):
    with open(path, "r", encoding="utf-8") as fh:
        lines = [ln.strip() for ln in fh if ln.strip()]
    if not lines:
        raise ValueError("the head file is empty")
    token = lines[-1].split()[-1].lower()
    if not re.match(r"^[0-9a-f]{64}$", token):
        raise ValueError("the last line of the head file does not end with a SHA-256 hex value")
    return token


def _read_denylist(path):
    terms = []
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            t = raw.strip().lower()
            if t and not t.startswith("#"):
                terms.append(t)
    return tuple(terms)


def _print(results):
    for r in results:
        print("%s %s %s" % r)


def _inside_a_git_tree(path):
    d = os.path.dirname(os.path.abspath(path))
    while True:
        if os.path.exists(os.path.join(d, ".git")):
            return True
        parent = os.path.dirname(d)
        if parent == d:
            return False
        d = parent


def cmd_check(args):
    try:
        with open(args.file, "rb") as fh:
            raw = fh.read()
        expect = args.expect_head
        if args.head_file:
            expect = _read_head_file(args.head_file)
        deny = _read_denylist(args.denylist) if args.denylist else ()
    except (OSError, ValueError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    res = check_voice(raw, args.register, args.lang, args.today, expect_head=expect,
                      allow_unchecked_head=args.allow_unchecked_head, denylist=deny)
    _print(res)
    n_fail = sum(1 for r in res if r.level == "FAIL")
    n_warn = sum(1 for r in res if r.level == "WARN")
    failed = n_fail > 0 or (args.strict and n_warn > 0)
    print("%s VOICE_SUMMARY %d FAIL, %d WARN" % ("FAIL" if failed else "PASS", n_fail, n_warn))
    return 1 if failed else 0


def cmd_approve(args):
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("FAIL VOICE_TERMINAL approve is run by a person at a terminal: standard input and output must be a terminal. "
              "Nothing was written.")
        return 1
    try:
        deny = _read_denylist(args.denylist) if args.denylist else ()
    except OSError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    today = args.today or date.today()
    res, _ = approve(args.file, args.register, args.name, args.lang, today=today, expires_days=args.expires_days,
                     denylist=deny, dry_run=True)
    _print(res)
    if any(r.level == "FAIL" for r in res):
        print("FAIL VOICE_SUMMARY nothing was written")
        return 1
    print("You are about to approve %s for language %r, valid for %d days." % (args.file, args.lang, args.expires_days))
    typed = input("Type your full name (%s) to confirm that you have read the whole file: " % args.name)
    if typed.strip() != args.name.strip():
        print("FAIL VOICE_CONFIRM the name typed does not match --name. Nothing was written.")
        return 1
    res, head = approve(args.file, args.register, args.name, args.lang, today=today, expires_days=args.expires_days, denylist=deny)
    _print(res)
    if head is None:
        print("FAIL VOICE_SUMMARY nothing was approved")
        return 1
    print("HEAD %s" % head)
    print("Keep this value outside the repository (print it, or send it yourself): it is how a row added later by "
          "someone else is seen. This command sends nothing.")
    if args.head_out:
        try:
            with open(args.head_out, "a", encoding="utf-8", newline="") as fh:
                fh.write("%s %s %s\n" % (today.isoformat(), args.lang, head))
        except OSError as exc:
            print("error: cannot write %s: %s" % (args.head_out, exc), file=sys.stderr)
            return 2
        if _inside_a_git_tree(args.head_out):
            print("WARN VOICE_HEAD_OUT %s is inside a git working tree: a head kept next to the register protects nothing"
                  % args.head_out)
    print("PASS VOICE_SUMMARY approved")
    return 0


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        prog="voice_file.py",
        description="Check and approve outbound-voice.md, the tone file of a company's outgoing e-mail. Read-only except "
                    "approve, which a person runs at a terminal. Sends nothing. Exit: 0 pass, 1 FAIL, 2 usage/IO error.")
    ap.add_argument("--selftest", action="store_true", help="plant defects and check each is caught")
    sub = ap.add_subparsers(dest="cmd")
    c = sub.add_parser("check", help="check the file against the approval register (read-only)")
    c.add_argument("file")
    c.add_argument("--register", required=True, help="approval register (hash-chained CSV)")
    c.add_argument("--lang", required=True, help="language of the draft, for example it; never guessed")
    c.add_argument("--today", type=_iso_date, help="reference date (default: today)")
    g = c.add_mutually_exclusive_group()
    g.add_argument("--expect-head", help="head of the chain that the person recorded outside the repository")
    g.add_argument("--head-file", help="file whose last line ends with that head (as written by approve --head-out)")
    c.add_argument("--allow-unchecked-head", action="store_true", help="WARN instead of FAIL when no head is given")
    c.add_argument("--denylist", help="file with one private term per line (kept outside the repository)")
    c.add_argument("--strict", action="store_true", help="treat WARN as FAIL")
    a = sub.add_parser("approve", help="a person approves one language: normalise, append a register row, print the head")
    a.add_argument("file")
    a.add_argument("--register", required=True)
    a.add_argument("--name", required=True, help="full name of the person approving")
    a.add_argument("--lang", required=True)
    a.add_argument("--today", type=_iso_date, help="date of the approval (default: today)")
    a.add_argument("--expires-days", type=int, default=MAX_EXPIRES_DAYS,
                   help="validity in days, 1 to %d (default %d)" % (MAX_EXPIRES_DAYS, MAX_EXPIRES_DAYS))
    a.add_argument("--head-out", help="append 'date lang head' to this file (keep it outside the repository)")
    a.add_argument("--denylist", help="file with one private term per line (kept outside the repository)")
    args = ap.parse_args(argv)
    if args.selftest:
        res = run_selftest()
        for level, code, msg in res:
            print("%s %s %s" % (level, code, msg))
        ok = all(r[0] == "PASS" for r in res)
        print("%s VOICE_SELFTEST %d checks" % ("PASS" if ok else "FAIL", len(res)))
        return 0 if ok else 1
    if args.cmd == "check":
        return cmd_check(args)
    if args.cmd == "approve":
        return cmd_approve(args)
    ap.print_usage(sys.stderr)
    print("error: give a command (check or approve) or --selftest", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
