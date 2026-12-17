#!/usr/bin/env python3
"""render_template.py - fill a printable HTML template from a CSV row or a restricted-YAML file.

Python 3.9+, standard library only. Not legal advice. It fills fields; it never sends or releases anything.

Usage:
  render_template.py TEMPLATE.html (--yaml DATA.yaml | --csv DATA.csv [--row N])
                     [--rows NAME=ROWS.csv ...] [--brand BRAND.yaml] [--out OUT.html] [--force]
                     [--allow-extra-columns] [--allow-empty] [--strict]
  render_template.py --selftest

Template syntax (see templates/README.md):
  {{name}}                         a field; HTML-escaped (CSS-string-escaped inside <style>)
  <!-- repeat: NAME [states=COL] [max=N] [optional=COL+COL] -->  ...  <!-- /repeat -->
                                   repeated once per row of --rows NAME=FILE.csv; optional columns may be empty
  derived fields: {{NAME.count}}; with states=COL also {{NAME.n_verified}}, {{NAME.n_inferred}},
  {{NAME.n_missing}} and, per row, {{COL_class}}; per row {{row_no}}; for a column ending in _url,
  {{<column>_link}} (an <a> for https URLs, plain text otherwise).
  brand fields from --brand: {{brand_organisation}}, {{brand_accent}}, {{brand_font_stack}}, {{brand_logo}}.

FAIL  UNFILLED             a placeholder has no value (every one is listed)
      UNKNOWN_FIELD        a data field that no placeholder uses;  UNKNOWN_COLUMN  same for a row column
      EMPTY_VALUE / PLACEHOLDER_VALUE (TBD, TODO, n/a, ...) / PLACEHOLDER_IN_VALUE ({{x}} inside a value)
      BAD_PLACEHOLDER / BAD_BLOCK  malformed template;  MISSING_ROWS / UNKNOWN_BLOCK / EMPTY_BLOCK / TOO_MANY_ROWS
      BAD_STATE            state not VERIFIED, INFERRED or MISSING;  VERIFIED_INCOMPLETE  VERIFIED row without
                           claim, https source, locator, ISO date and checker
      BRAND_*              bad brand file (accent contrast under 4.5:1, font outside the system stack, logo ...)
      ROW_NOT_CHOSEN / RESERVED_FIELD / OUTPUT_EXISTS / YAML_SYNTAX / YAML_TYPE (unquoted 1.10 or true)
      DUP_COLUMN / BAD_COLUMN / BAD_ROW / EMPTY_CSV
WARN  BRAND_DEFAULT (no --brand given)   UNKNOWN_COLUMN with --allow-extra-columns
The output file is written only when there is no FAIL. ``--strict`` turns WARN lines into exit code 1.

Output lines: PASS|WARN|FAIL <CODE> <message>.   Exit: 0 ok, 1 FAIL, 2 usage/IO error.
"""
from __future__ import annotations

import argparse
import base64
import csv
import datetime
import html
import os
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import check_html  # noqa: E402
import miniyaml  # noqa: E402

DEFAULT_BRAND = os.path.join(os.path.dirname(os.path.dirname(_HERE)), "templates", "brand.example.yaml")
STATES = ("VERIFIED", "INFERRED", "MISSING")
VERIFIED_COLUMNS = ("claim", "source_url", "locator", "last_verified", "verified_by")
BRAND_KEYS = ("organisation_name", "accent_colour", "font_stack", "logo_path")
BRAND_FIELDS = ("brand_organisation", "brand_accent", "brand_font_stack", "brand_logo")
STYLE_RAW_FIELDS = {"brand_accent", "brand_font_stack"}  # validated, inserted as CSS
LOGO_MAX_BYTES = 200 * 1024

_NAME = r"[A-Za-z_][A-Za-z0-9_.]*"
_PH_RE = re.compile(r"\{\{\s*(" + _NAME + r")\s*\}\}")
_ANY_PH_RE = re.compile(r"\{\{[^{}\n]*\}\}")
_COMMENT_RE = re.compile(r"<!--(.*?)-->", re.S)
_OPEN_RE = re.compile(r"^\s*repeat\s*:\s*([a-z_][a-z0-9_]*)((?:\s+[a-z]+=[A-Za-z0-9_+]+)*)\s*$")
_CLOSE_RE = re.compile(r"^\s*/repeat\s*$")
_STYLE_RE = re.compile(r"(<style\b[^>]*>)(.*?)(</style\s*>)", re.S | re.I)
_FIELD_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_PLACEHOLDER_VALUE = re.compile(
    r"^(tbd|tba|tbc|todo|to\s*do|fixme|to\s+be\s+(defined|decided|determined|assigned|confirmed)|n/?a|xxx+|\?+|"
    r"\.\.\.+|…|-+|_+|null|nil|placeholder|da\s+definire|da\s+confermare|n\.?d\.?)$", re.IGNORECASE)


class Raw(str):
    """Trusted HTML built by this script (logo, links); inserted without escaping."""


class Result(list):
    def add(self, level, code, message):
        self.append((level, code, message))

    def failed(self):
        return any(r[0] == "FAIL" for r in self)


# --------------------------------------------------------------------------
# template parsing
# --------------------------------------------------------------------------
class Block:
    def __init__(self, name, attrs, body):
        self.name = name
        self.attrs = attrs
        self.body = body


def parse_template(text, res):
    """Split into a list of str and Block items; HTML comments other than repeat markers are dropped."""
    parts, pos, open_block = [], 0, None
    seen = set()
    for m in _COMMENT_RE.finditer(text):
        inner = m.group(1)
        om, cm = _OPEN_RE.match(inner), _CLOSE_RE.match(inner)
        chunk = text[pos:m.start()]
        pos = m.end()
        if open_block is not None:
            open_block["body"].append(chunk)
        else:
            parts.append(chunk)
        if om:
            if open_block is not None:
                res.add("FAIL", "BAD_BLOCK", "repeat block %r opened inside block %r (nesting is not supported)" % (
                    om.group(1), open_block["name"]))
                continue
            attrs = dict(a.split("=", 1) for a in om.group(2).split())
            for k in attrs:
                if k not in ("states", "max", "optional"):
                    res.add("FAIL", "BAD_BLOCK", "repeat block %r: unknown attribute %r (use states=, max= or optional=)" % (om.group(1), k))
            if "max" in attrs and not attrs["max"].isdigit():
                res.add("FAIL", "BAD_BLOCK", "repeat block %r: max must be a number" % om.group(1))
            if om.group(1) in seen:
                res.add("FAIL", "BAD_BLOCK", "repeat block %r is defined twice" % om.group(1))
            seen.add(om.group(1))
            open_block = {"name": om.group(1), "attrs": attrs, "body": []}
        elif cm:
            if open_block is None:
                res.add("FAIL", "BAD_BLOCK", "<!-- /repeat --> without a matching <!-- repeat: NAME -->")
                continue
            parts.append(Block(open_block["name"], open_block["attrs"], "".join(open_block["body"])))
            open_block = None
        elif re.match(r"^\s*/?repeat\b", inner):
            res.add("FAIL", "BAD_BLOCK", "malformed repeat marker <!--%s-->" % inner[:40])
    tail = text[pos:]
    if open_block is not None:
        res.add("FAIL", "BAD_BLOCK", "repeat block %r is never closed with <!-- /repeat -->" % open_block["name"])
        open_block["body"].append(tail)
        parts.append(Block(open_block["name"], open_block["attrs"], "".join(open_block["body"])))
    else:
        parts.append(tail)
    for item in parts:
        body = item.body if isinstance(item, Block) else item
        leftover = _PH_RE.sub("", body)
        for bm in re.finditer(r"\{\{[^\n]{0,30}", leftover):
            res.add("FAIL", "BAD_PLACEHOLDER", "malformed placeholder %r (use {{name}}: letters, digits, _ and .)" % bm.group(0))
    return parts


def placeholder_names(text):
    return [m.group(1) for m in _PH_RE.finditer(text)]


# --------------------------------------------------------------------------
# values
# --------------------------------------------------------------------------
def to_text(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        return ", ".join(to_text(v) for v in value)
    return str(value)


def check_value(label, value, res):
    v = value.strip()
    if not v:
        res.add("FAIL", "EMPTY_VALUE", "%s is empty; write an explicit value (for example 'none held')" % label)
    elif _PLACEHOLDER_VALUE.match(v):
        res.add("FAIL", "PLACEHOLDER_VALUE", "%s is a placeholder (%r), not a value" % (label, v))
    elif _ANY_PH_RE.search(v):
        res.add("FAIL", "PLACEHOLDER_IN_VALUE", "%s contains an unfilled placeholder %r" % (label, _ANY_PH_RE.search(v).group(0)))


def yaml_fields(data, res):
    """Refuse YAML values whose printed form could differ from what was typed (1.10 -> 1.1, yes/true)."""
    for key, value in data.items():
        for v in (value if isinstance(value, list) else [value]):
            if isinstance(v, (bool, float)):
                res.add("FAIL", "YAML_TYPE", "field %r: %r is read as a %s; quote it so it prints exactly as typed" % (
                    key, v, type(v).__name__))
    return data


def css_string_escape(value):
    out = []
    for ch in value:
        if ch in "\"'\\<>&" or ord(ch) < 0x20 or ord(ch) == 0x7f:
            out.append("\\%x " % ord(ch))
        else:
            out.append(ch)
    return "".join(out)


def link_html(value):
    v = value.strip()
    if v.lower().startswith("https://") and not re.search(r"[\s\"'<>]", v):
        e = html.escape(v, quote=True)
        return Raw('<a href="%s">%s</a>' % (e, e))
    return Raw(html.escape(v, quote=True))


# --------------------------------------------------------------------------
# brand
# --------------------------------------------------------------------------
def _quote_family(name):
    if name.lower() in check_html.GENERIC_FONTS or re.fullmatch(r"-?[A-Za-z][A-Za-z0-9-]*", name):
        return name
    return '"%s"' % name.replace('"', "")


def load_brand(path, res, default_used=False):
    """Return the four brand_* fields. Problems are added to res as FAIL BRAND_*."""
    fields = {k: "" for k in BRAND_FIELDS}
    try:
        data = miniyaml.load(path)
    except miniyaml.MiniYamlError as exc:
        res.add("FAIL", "BRAND_SYNTAX", "%s: %s" % (path, exc))
        return fields
    if default_used:
        res.add("WARN", "BRAND_DEFAULT", "no --brand given; using %s (organisation name is a placeholder)" % os.path.basename(path))
    return brand_fields(data, os.path.dirname(os.path.abspath(path)), res)


def brand_fields(data, base_dir, res):
    fields = {k: "" for k in BRAND_FIELDS}
    for k in data:
        if k not in BRAND_KEYS:
            res.add("FAIL", "BRAND_UNKNOWN_KEY", "brand key %r is not one of %s" % (k, ", ".join(BRAND_KEYS)))
    org = to_text(data.get("organisation_name")).strip()
    if not org or _PLACEHOLDER_VALUE.match(org):
        res.add("FAIL", "BRAND_ORGANISATION", "organisation_name is empty or a placeholder")
    fields["brand_organisation"] = org
    accent = to_text(data.get("accent_colour")).strip()
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", accent):
        res.add("FAIL", "BRAND_ACCENT", "accent_colour %r must be a hex colour such as '#1f3a5f'" % accent)
    else:
        ratio = check_html.contrast_ratio(check_html.parse_color(accent), (255, 255, 255))
        if ratio < 4.5:
            res.add("FAIL", "BRAND_CONTRAST", "accent_colour %s has %.2f:1 contrast against white; WCAG AA needs 4.5:1" % (accent, ratio))
        else:
            fields["brand_accent"] = accent.lower()
    stack = data.get("font_stack")
    stack = stack if isinstance(stack, list) else ([stack] if stack else [])
    names = [to_text(s).strip() for s in stack if to_text(s).strip()]
    if not names:
        res.add("FAIL", "BRAND_FONT", "font_stack is empty; list system fonts (templates/STYLE.md section 2)")
    bad = [n for n in names if n.lower() not in check_html.SYSTEM_FONTS]
    if bad:
        res.add("FAIL", "BRAND_FONT", "font(s) outside the system stack: %s" % ", ".join(bad))
    elif names:
        if names[-1].lower() not in check_html.GENERIC_FONTS:
            res.add("WARN", "BRAND_FONT_GENERIC", "font_stack should end with a generic family such as sans-serif")
        fields["brand_font_stack"] = ", ".join(_quote_family(n) for n in names)
    logo = to_text(data.get("logo_path")).strip()
    if logo:
        fields["brand_logo"] = logo_html(os.path.join(base_dir, logo), org, res)
    return fields


def logo_html(path, org, res):
    ext = os.path.splitext(path)[1].lower()
    mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml"}.get(ext)
    if mime is None:
        res.add("FAIL", "BRAND_LOGO", "logo %s: use a .png, .jpg or .svg file" % os.path.basename(path))
        return ""
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError as exc:
        res.add("FAIL", "BRAND_LOGO", "logo cannot be read: %s" % exc)
        return ""
    if len(data) > LOGO_MAX_BYTES:
        res.add("FAIL", "BRAND_LOGO", "logo is %d KB; the limit is %d KB" % (len(data) // 1024, LOGO_MAX_BYTES // 1024))
        return ""
    magic_ok = {"image/png": data.startswith(b"\x89PNG"), "image/jpeg": data.startswith(b"\xff\xd8"),
                "image/svg+xml": b"<svg" in data[:4096]}[mime]
    if not magic_ok:
        res.add("FAIL", "BRAND_LOGO", "logo %s does not look like a %s file" % (os.path.basename(path), mime))
        return ""
    if mime == "image/svg+xml":
        text = data.decode("utf-8", errors="replace").lower()
        if re.search(r"<script|<foreignobject|\son[a-z]+\s*=|href\s*=\s*[\"'](?!#)|url\(\s*[\"']?(?!#)|@import", text):
            res.add("FAIL", "BRAND_LOGO", "SVG logo contains scripts or external references")
            return ""
    uri = "data:%s;base64,%s" % (mime, base64.b64encode(data).decode("ascii"))
    return Raw('<img class="logo" src="%s" alt="%s">' % (uri, html.escape("Logo of " + org, quote=True)))


# --------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------
def render(template, fields, blocks, brand, allow_extra_columns=False, allow_empty=False):
    """Fill *template*.

    fields: dict name -> value (document level); blocks: dict block name -> list of row dicts;
    brand: dict of the four brand_* fields.  Returns (html or None, Result).
    """
    res = Result()
    parts = parse_template(template, res)
    tpl_blocks = {p.name: p for p in parts if isinstance(p, Block)}
    doc = {}
    for k, v in fields.items():
        if not _FIELD_NAME_RE.match(k) or k.startswith("brand_") or k == "row_no":
            res.add("FAIL", "RESERVED_FIELD", "field %r: use letters, digits and _ only; brand_* and row_no are reserved" % k)
            continue
        doc[k] = to_text(v)
    doc.update(brand)

    # ---- blocks: validate rows and compute derived fields
    rendered_rows = {}
    for name in blocks:
        if name not in tpl_blocks:
            res.add("FAIL", "UNKNOWN_BLOCK", "--rows %s: the template has no <!-- repeat: %s --> block" % (name, name))
    for name, blk in tpl_blocks.items():
        rows = blocks.get(name)
        if rows is None:
            res.add("FAIL", "MISSING_ROWS", "block %r has no data: pass --rows %s=FILE.csv" % (name, name))
            rows = []
        elif not rows and not allow_empty:
            res.add("FAIL", "EMPTY_BLOCK", "block %r has no rows (use --allow-empty if that is the true state)" % name)
        if "max" in blk.attrs and blk.attrs["max"].isdigit() and len(rows) > int(blk.attrs["max"]):
            res.add("FAIL", "TOO_MANY_ROWS", "block %r has %d rows; the template allows at most %s" % (name, len(rows), blk.attrs["max"]))
        doc[name + ".count"] = str(len(rows))
        state_col = blk.attrs.get("states")
        counts = dict.fromkeys(STATES, 0)
        out_rows = []
        for i, row in enumerate(rows, start=1):
            r = {k: to_text(v) for k, v in row.items()}
            r["row_no"] = str(i)
            for col in list(row):
                if col.endswith("_url"):
                    r[col + "_link"] = link_html(r[col])
            if state_col:
                st = r.get(state_col, "").strip().upper()
                if state_col not in row:
                    res.add("FAIL", "BAD_STATE", "block %r: column %r (states=) is missing" % (name, state_col))
                elif st not in STATES:
                    res.add("FAIL", "BAD_STATE", "block %r row %d: state %r is not VERIFIED, INFERRED or MISSING" % (name, i, r.get(state_col)))
                else:
                    counts[st] += 1
                    r[state_col] = st
                    r[state_col + "_class"] = st.lower()
                    if st == "VERIFIED":
                        _check_verified(name, i, r, res)
            out_rows.append(r)
        if state_col:
            for st in STATES:
                doc["%s.n_%s" % (name, st.lower())] = str(counts[st])
        rendered_rows[name] = out_rows

    # ---- which names are used where
    doc_text_names, block_names = [], {}
    for p in parts:
        if isinstance(p, Block):
            block_names[p.name] = placeholder_names(p.body)
        else:
            doc_text_names.extend(placeholder_names(p))
    used_doc = set(doc_text_names)
    for name, used in block_names.items():
        cols = set()
        for r in rendered_rows.get(name, []):
            cols.update(r)
        used_doc.update(n for n in used if n not in cols)

    unfilled = []
    for n in doc_text_names:
        if n not in doc and n not in unfilled:
            unfilled.append(n)
    for name, used in block_names.items():
        rows = rendered_rows.get(name) or []
        cols = set(rows[0]) if rows else set()
        for n in used:  # with zero rows nothing is rendered, so columns cannot be checked
            if rows and n not in doc and n not in cols and n not in unfilled:
                unfilled.append(n)
    for n in unfilled:
        res.add("FAIL", "UNFILLED", "{{%s}} has no value" % n)

    for k in fields:
        if k in doc and k not in used_doc:
            res.add("FAIL", "UNKNOWN_FIELD", "field %r is not used by the template (typo or wrong template?)" % k)
    for k in sorted(used_doc):
        if k in doc and k not in BRAND_FIELDS and "." not in k:
            check_value("field %r" % k, doc[k], res)
    for name, used in block_names.items():
        rows = blocks.get(name) or []
        if not rows:
            continue
        derived = {"row_no"} | {c + "_link" for c in rows[0] if c.endswith("_url")}
        state_col = tpl_blocks[name].attrs.get("states")
        if state_col:
            derived.add(state_col + "_class")
        used_cols = set(used)
        optional = set(tpl_blocks[name].attrs.get("optional", "").split("+")) - {""}
        for col in rows[0]:
            link_used = col.endswith("_url") and (col + "_link") in used_cols
            class_used = state_col == col and (col + "_class") in used_cols
            if col not in used_cols and not link_used and not class_used:
                level = "WARN" if allow_extra_columns else "FAIL"
                res.add(level, "UNKNOWN_COLUMN", "block %r: column %r is not used by the template" % (name, col))
            elif col in derived:
                res.add("FAIL", "RESERVED_FIELD", "block %r: column %r is a derived name" % (name, col))
        for i, row in enumerate(rendered_rows[name], start=1):
            for col in rows[0]:
                if col in used_cols or (col.endswith("_url") and col + "_link" in used_cols) or \
                        (state_col == col and col + "_class" in used_cols):
                    if col in optional and not row.get(col, "").strip():
                        continue
                    check_value("block %r row %d column %r" % (name, i, col), row.get(col, ""), res)

    if res.failed():
        return None, res

    # ---- substitute
    out = []
    for p in parts:
        if isinstance(p, Block):
            for r in rendered_rows[p.name]:
                scope = dict(doc)
                scope.update(r)
                out.append(_substitute(p.body, scope))
        else:
            out.append(_substitute(p, doc))
    result = "".join(out)
    res.add("PASS", "RENDERED", "%d placeholder(s) filled, %d block(s), %d row(s)" % (
        len(set(doc_text_names)) + sum(len(set(v)) for v in block_names.values()),
        len(tpl_blocks), sum(len(v) for v in rendered_rows.values())))
    return result, res


def _check_verified(name, i, r, res):
    problems = []
    for col in VERIFIED_COLUMNS:
        if col not in r:
            continue
        v = r[col].strip()
        if not v or _PLACEHOLDER_VALUE.match(v) or v.lower() in ("none", "not verified", "not recorded", "none recorded"):
            problems.append("%s is empty" % col)
        elif col == "source_url" and not v.lower().startswith("https://"):
            problems.append("source_url is not an https link")
        elif col == "last_verified":
            try:
                datetime.date.fromisoformat(v)
            except ValueError:
                problems.append("last_verified %r is not an ISO date" % v)
    if problems:
        res.add("FAIL", "VERIFIED_INCOMPLETE", "block %r row %d is VERIFIED but %s" % (name, i, "; ".join(problems)))


def _substitute(text, scope):
    def outside(segment):
        return _PH_RE.sub(lambda m: scope[m.group(1)] if isinstance(scope[m.group(1)], Raw)
                          else html.escape(scope[m.group(1)], quote=True), segment)

    def inside(segment):
        return _PH_RE.sub(lambda m: scope[m.group(1)] if m.group(1) in STYLE_RAW_FIELDS
                          else css_string_escape(scope[m.group(1)]), segment)

    pieces, pos = [], 0
    for m in _STYLE_RE.finditer(text):
        pieces.append(outside(text[pos:m.start()]))
        pieces.append(m.group(1) + inside(m.group(2)) + m.group(3))
        pos = m.end()
    pieces.append(outside(text[pos:]))
    return "".join(pieces)


# --------------------------------------------------------------------------
# data loading
# --------------------------------------------------------------------------
def read_csv(path, res, label):
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        records = [r for r in csv.reader(fh) if r and any(c.strip() for c in r)]
    if not records:
        res.add("FAIL", "EMPTY_CSV", "%s: no header row" % label)
        return []
    header = [h.strip() for h in records[0]]
    seen = set()
    for h in header:
        if not _FIELD_NAME_RE.match(h):
            res.add("FAIL", "BAD_COLUMN", "%s: column name %r (use letters, digits and _)" % (label, h))
        if h in seen:
            res.add("FAIL", "DUP_COLUMN", "%s: column %r appears twice" % (label, h))
        seen.add(h)
    rows = []
    for n, rec in enumerate(records[1:], start=2):
        if len(rec) > len(header):
            res.add("FAIL", "BAD_ROW", "%s line %d has %d cells for %d columns" % (label, n, len(rec), len(header)))
        rows.append({h: (rec[i] if i < len(rec) else "") for i, h in enumerate(header)})
    return rows


def run(args, res):
    """Returns exit code; fills res."""
    try:
        with open(args.template, "r", encoding="utf-8-sig", newline=None) as fh:
            template = fh.read()
    except (OSError, UnicodeDecodeError) as exc:
        print("cannot read template %s: %s" % (args.template, exc), file=sys.stderr)
        return 2
    fields = {}
    try:
        if args.yaml:
            try:
                data = miniyaml.load(args.yaml)
            except miniyaml.MiniYamlError as exc:
                res.add("FAIL", "YAML_SYNTAX", "%s: %s" % (args.yaml, exc))
                return 1
            fields = yaml_fields(data, res)
            if res.failed():
                return 1
        elif args.csv:
            rows = read_csv(args.csv, res, args.csv)
            if args.row is None and len(rows) > 1:
                res.add("FAIL", "ROW_NOT_CHOSEN", "%s has %d data rows; choose one with --row N" % (args.csv, len(rows)))
                return 1
            idx = (args.row or 1) - 1
            if not 0 <= idx < len(rows):
                res.add("FAIL", "ROW_NOT_CHOSEN", "%s has no data row %d" % (args.csv, idx + 1))
                return 1
            fields = rows[idx]
        blocks = {}
        for spec in args.rows or []:
            if "=" not in spec:
                print("error: --rows needs NAME=FILE.csv, got %r" % spec, file=sys.stderr)
                return 2
            name, path = spec.split("=", 1)
            if name in blocks:
                print("error: --rows %s given twice" % name, file=sys.stderr)
                return 2
            blocks[name] = read_csv(path, res, "--rows %s" % name)
        brand_path = args.brand or DEFAULT_BRAND
        brand = load_brand(brand_path, res, default_used=args.brand is None)
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        print("cannot read input: %s" % exc, file=sys.stderr)
        return 2
    if res.failed():
        return 1
    if args.out and os.path.exists(args.out) and not args.force:
        res.add("FAIL", "OUTPUT_EXISTS", "%s exists; pass --force to replace it" % args.out)
        return 1
    out, rres = render(template, fields, blocks, brand, args.allow_extra_columns, args.allow_empty)
    res.extend(rres)
    if out is None:
        return 1
    if args.out:
        try:
            with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(out)
        except OSError as exc:
            print("cannot write %s: %s" % (args.out, exc), file=sys.stderr)
            return 2
        res.add("PASS", "WRITTEN", args.out.replace("\\", "/"))
    else:
        res.add("PASS", "DRY_RUN", "no --out given; nothing written")
    return 0


# --------------------------------------------------------------------------
# selftest
# --------------------------------------------------------------------------
_ST_TEMPLATE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{{doc_ref}}</title>
<style>:root{--accent:{{brand_accent}};--font:{{brand_font_stack}}}
@page{size:A4;margin:20mm;@top-left{content:"Request, {{doc_ref}}"}}</style></head>
<body><!-- a comment with {{ignored}} -->{{brand_logo}}<p>{{brand_organisation}}</p><h1>{{title}}</h1>
<p>States: {{facts.n_verified}} verified, {{facts.n_missing}} missing, {{facts.count}} in all.</p>
<table><tbody>
<!-- repeat: facts states=status max=3 -->
<tr><th scope="row">{{row_no}}</th><td>{{claim}}</td><td class="st-{{status_class}}">{{status}}</td>
<td>{{source_url_link}}</td><td>{{verified_by}}</td><td>{{last_verified}}</td></tr>
<!-- /repeat -->
</tbody></table></body></html>
"""
_ST_BRAND = {"organisation_name": "Example Pallets Ltd", "accent_colour": "#1f3a5f",
             "font_stack": ["Segoe UI", "Arial", "sans-serif"]}


def _st_fields():
    return {"doc_ref": "REQ-0001", "title": "Evidence request"}


def _st_rows():
    return [{"claim": "Pallet length is 1200 mm", "status": "VERIFIED", "source_url": "https://example.com/spec",
             "verified_by": "A. Sample", "last_verified": "2026-11-02"},
            {"claim": "Supplier holds a treatment record", "status": "MISSING", "source_url": "none recorded",
             "verified_by": "not verified", "last_verified": "never"}]


def run_selftest():
    out = []

    def attempt(fields=None, rows=None, brand=None, template=_ST_TEMPLATE, **kw):
        bres = Result()
        b = brand_fields(brand if brand is not None else _ST_BRAND, _HERE, bres)
        blocks = {"facts": rows if rows is not None else _st_rows()}
        html_out, res = render(template, fields if fields is not None else _st_fields(), blocks, b, **kw)
        res = Result(bres + res)
        return html_out, res

    def expect(name, code, level="FAIL", **kw):
        _, res = attempt(**kw)
        found = any(r[0] == level and r[1] == code for r in res)
        out.append(("PASS" if found else "FAIL", "SELFTEST", "%s: %s" % (
            name, ("detected as %s %s" % (level, code)) if found else "NOT detected (planted defect missed)")))

    html_out, res = attempt()
    clean = html_out is not None and not any(r[0] in ("FAIL", "WARN") for r in res)
    out.append(("PASS" if clean else "FAIL", "SELFTEST", "clean data renders without WARN or FAIL" + ("" if clean else ": %r" % res)))
    if html_out:
        good = ("{{" not in html_out and "1 verified, 1 missing, 2 in all" in html_out
                and '<a href="https://example.com/spec">' in html_out and "st-verified" in html_out
                and "ignored" not in html_out)
        out.append(("PASS" if good else "FAIL", "SELFTEST", "derived counts, links, state classes and comment removal"))
        chk = check_html.check_source(html_out, filled=True)
        out.append(("PASS" if not any(r[1] == "UNFILLED_PLACEHOLDER" for r in chk) else "FAIL", "SELFTEST",
                    "rendered output has no placeholder left"))
    f = _st_fields()
    f["title"] = "<script>alert(1)</script> & \"x\""
    html_out, _ = attempt(fields=f)
    esc = html_out is not None and "<script>" not in html_out and "&lt;script&gt;" in html_out
    out.append(("PASS" if esc else "FAIL", "SELFTEST", "HTML in a value is escaped"))
    f = _st_fields()
    f["doc_ref"] = 'R"1</style><script>'
    html_out, _ = attempt(fields=f)
    css_ok = html_out is not None and '"Request, R\\22 1\\3c /style\\3e \\3c script\\3e "' in html_out
    out.append(("PASS" if css_ok else "FAIL", "SELFTEST", "a value inside <style> is CSS-escaped"))

    f = _st_fields()
    del f["title"]
    expect("unfilled placeholder", "UNFILLED", fields=f)
    expect("unknown field", "UNKNOWN_FIELD", fields=dict(_st_fields(), titel="typo"))
    expect("TBD value", "PLACEHOLDER_VALUE", fields=dict(_st_fields(), title="TBD"))
    expect("empty value", "EMPTY_VALUE", fields=dict(_st_fields(), title="  "))
    expect("placeholder inside a value", "PLACEHOLDER_IN_VALUE", fields=dict(_st_fields(), title="Request {{x}}"))
    expect("malformed placeholder", "BAD_PLACEHOLDER", template=_ST_TEMPLATE.replace("{{title}}", "{{ title name }}"))
    expect("unclosed repeat block", "BAD_BLOCK", template=_ST_TEMPLATE.replace("<!-- /repeat -->", ""))
    expect("nested repeat block", "BAD_BLOCK",
           template=_ST_TEMPLATE.replace("<!-- /repeat -->", "<!-- repeat: inner --><!-- /repeat --><!-- /repeat -->"))
    rows = _st_rows()
    rows[1]["status"] = "PROBABLY"
    expect("state outside VERIFIED/INFERRED/MISSING", "BAD_STATE", rows=rows)
    rows = _st_rows()
    rows[0]["source_url"] = "none recorded"
    expect("VERIFIED row without source", "VERIFIED_INCOMPLETE", rows=rows)
    expect("more rows than max=3", "TOO_MANY_ROWS", rows=_st_rows() * 2)
    rows = _st_rows()
    for r in rows:
        r["extra"] = "x"
    expect("unknown row column", "UNKNOWN_COLUMN", rows=rows)
    rows = _st_rows()
    rows[1]["claim"] = "TODO"
    expect("TODO in a row cell", "PLACEHOLDER_VALUE", rows=rows)
    expect("empty block", "EMPTY_BLOCK", rows=[])
    opt_tpl = _ST_TEMPLATE.replace("max=3", "max=3 optional=verified_by")
    rows = _st_rows()
    rows[1]["verified_by"] = ""
    html_out, res = attempt(template=opt_tpl, rows=rows)
    out.append(("PASS" if html_out is not None else "FAIL", "SELFTEST", "an optional= column may be empty"))
    rows = _st_rows()
    rows[1]["claim"] = ""
    expect("empty cell in a column that is not optional", "EMPTY_VALUE", template=opt_tpl, rows=rows)
    expect("pale accent colour", "BRAND_CONTRAST", brand=dict(_ST_BRAND, accent_colour="#9ab8d6"))
    expect("network font in brand", "BRAND_FONT", brand=dict(_ST_BRAND, font_stack=["Inter", "sans-serif"]))
    expect("missing logo file", "BRAND_LOGO", brand=dict(_ST_BRAND, logo_path="no-such-logo.svg"))
    return out


def _emit(results):
    for level, code, msg in results:
        sys.stdout.write("%s %s %s\n" % (level, code, msg))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        prog="render_template.py",
        description="Fill a printable HTML template from a restricted-YAML file or a CSV row, plus CSV files for "
                    "repeat blocks. FAIL lists every unfilled placeholder and every unknown field; the output is "
                    "written only when nothing fails. Exit: 0 ok, 1 FAIL, 2 usage/IO error.")
    ap.add_argument("template", nargs="?", help="template .html")
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--yaml", help="document fields, restricted YAML (key: value)")
    src.add_argument("--csv", help="document fields, one CSV row (header = field names)")
    ap.add_argument("--row", type=int, help="data row of --csv to use, 1 = first row after the header")
    ap.add_argument("--rows", action="append", metavar="NAME=FILE.csv", help="rows for the repeat block NAME (repeatable)")
    ap.add_argument("--brand", help="brand file (default: templates/brand.example.yaml, with a WARN)")
    ap.add_argument("--out", help="output .html; without it nothing is written (dry run)")
    ap.add_argument("--force", action="store_true", help="replace --out if it exists")
    ap.add_argument("--allow-extra-columns", action="store_true", help="unused row columns are WARN, not FAIL")
    ap.add_argument("--allow-empty", action="store_true", help="a repeat block may have zero rows")
    ap.add_argument("--strict", action="store_true", help="WARN lines also give exit code 1")
    ap.add_argument("--selftest", action="store_true", help="plant defects, exit 0 only if all are caught")
    args = ap.parse_args(argv)
    if args.selftest:
        res = run_selftest()
        _emit(res)
        ok = all(r[0] == "PASS" for r in res)
        print("%s SELFTEST %d checks" % ("PASS" if ok else "FAIL", len(res)))
        return 0 if ok else 1
    if not args.template:
        ap.print_usage(sys.stderr)
        print("error: give TEMPLATE.html or --selftest", file=sys.stderr)
        return 2
    if args.row is not None and not args.csv:
        print("error: --row needs --csv", file=sys.stderr)
        return 2
    res = Result()
    code = run(args, res)
    _emit(res)
    if code == 0 and args.strict and any(r[0] == "WARN" for r in res):
        return 1
    return code


if __name__ == "__main__":
    sys.exit(main())
