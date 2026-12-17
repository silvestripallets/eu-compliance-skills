#!/usr/bin/env python3
"""check_html.py - check that a printable HTML document follows templates/STYLE.md.

Python 3.9+, standard library only. Not legal advice; it checks layout hygiene, not content.

Usage:  check_html.py PATH [PATH ...] [--filled] [--strict]
        check_html.py --selftest
PATH is an HTML file or a folder (every *.html below it is checked).

FAIL  EXT_URL            external URL in src / href / srcset / url() / image-set() / @import, or a
                         <link> element; also a CSS escape that hides url( or @import (u\72l(...))
      JS_URL             javascript: or vbscript: URL
      SCRIPT_TAG         <script> element
      EVENT_HANDLER      inline event handler attribute (onclick, onload, ...)
      ACTIVE_CONTENT     <iframe>, <object>, <embed>, <form>, <input>, <base>, meta refresh ...
      LANG_MISSING       <html> without a valid lang attribute
      NO_TITLE / NO_CHARSET
      PAGE_RULE_MISSING  no @page rule;  PAGE_SIZE  @page without size A4;  PAGE_MARGIN  @page without margin
      TABLE_NO_HEADER    table without <th> cells;  TH_NO_SCOPE  <th> without scope
      HEADING_SKIP / NO_H1
      FONT_NOT_IN_STACK  font family outside the system stack (see SYSTEM_FONTS);  FONT_FACE  @font-face
      IMG_NO_ALT
      GRADIENT / BACKDROP_FILTER / EMOJI / LOREM       banned generated-filler tells
      UNFILLED_PLACEHOLDER   a {{name}} is left (only with --filled)
WARN  SMALL_TEXT (font size under 9pt)   LOW_CONTRAST (under 4.5:1)   TABLE_NO_CAPTION   MULTIPLE_H1
      NO_MAIN   LINK_RELATIVE   SHADOW   ROUNDED_CORNERS
Plain <a href="https://..."> anchors in the body are allowed (links to official sources).
``--strict`` turns WARN lines into exit code 1.

Output lines: PASS|WARN|FAIL <CODE> <message>.   Exit: 0 ok, 1 FAIL, 2 usage/IO error.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from html.parser import HTMLParser

# --------------------------------------------------------------------------
# font allow-list (templates/STYLE.md section 2); lower case
# --------------------------------------------------------------------------
GENERIC_FONTS = {"serif", "sans-serif", "monospace", "system-ui", "ui-sans-serif", "ui-serif", "ui-monospace"}
SANS_FONTS = ["-apple-system", "blinkmacsystemfont", "segoe ui", "roboto", "helvetica neue", "helvetica", "arial",
              "noto sans", "liberation sans", "dejavu sans"]
MONO_FONTS = ["sf mono", "menlo", "consolas", "cascadia mono", "liberation mono", "dejavu sans mono", "courier new"]
SERIF_FONTS = ["georgia", "times new roman", "cambria", "liberation serif", "noto serif", "dejavu serif"]
SYSTEM_FONTS = set(GENERIC_FONTS) | set(SANS_FONTS) | set(MONO_FONTS) | set(SERIF_FONTS)
FONT_KEYWORDS = {"inherit", "initial", "unset", "revert", "revert-layer"}

_PH = "__PH__"
_PLACEHOLDER_RE = re.compile(r"\{\{\s*([^{}\n]*?)\s*\}\}")
# miscellaneous symbols, dingbats (ticks, crosses, stars), technical pictograms and the emoji planes.
# Arrows and geometric shapes are typographic and stay allowed.
_EMOJI_RE = re.compile("[☀-➿⌀-⏿⬀-⯿\U0001f000-\U0001faff️‍]")
_LOREM_RE = re.compile(r"lorem\s+ipsum|dolor\s+sit\s+amet", re.IGNORECASE)
_LANG_RE = re.compile(r"^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*$")
_ACTIVE_TAGS = {"iframe", "frame", "frameset", "object", "embed", "applet", "base", "form", "input", "button",
                "select", "textarea"}
_URL_ATTRS = {"src", "srcset", "poster", "data", "background", "action", "formaction", "manifest", "ping",
              "longdesc", "xlink:href", "codebase", "icon"}
_FONT_PROP_NAME = re.compile(r"font|mono|family|serif|sans")
_NAMED_COLORS = {"black": (0, 0, 0), "white": (255, 255, 255), "gray": (128, 128, 128), "grey": (128, 128, 128),
                 "red": (255, 0, 0), "green": (0, 128, 0), "blue": (0, 0, 255), "navy": (0, 0, 128),
                 "maroon": (128, 0, 0), "silver": (192, 192, 192)}


# --------------------------------------------------------------------------
# colour helpers (also used by render_template.py)
# --------------------------------------------------------------------------
def parse_color(text):
    """Return (r, g, b) for #rgb, #rrggbb, rgb(...) or a basic colour name; else None."""
    s = (text or "").strip().lower()
    m = re.match(r"^#([0-9a-f]{3})$", s)
    if m:
        return tuple(int(c * 2, 16) for c in m.group(1))
    m = re.match(r"^#([0-9a-f]{6})(?:[0-9a-f]{2})?$", s)
    if m:
        h = m.group(1)
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    m = re.match(r"^rgba?\(\s*(\d{1,3})\s*[, ]\s*(\d{1,3})\s*[, ]\s*(\d{1,3})\s*(?:[,/]\s*[\d.%]+\s*)?\)$", s)
    if m:
        return tuple(min(255, int(g)) for g in m.groups())
    return _NAMED_COLORS.get(s)


def relative_luminance(rgb):
    def chan(v):
        v = v / 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (chan(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(rgb1, rgb2):
    l1, l2 = relative_luminance(rgb1), relative_luminance(rgb2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


# --------------------------------------------------------------------------
# URL classification
# --------------------------------------------------------------------------
def classify_url(value):
    """-> 'empty' | 'fragment' | 'data' | 'js' | 'https' | 'external' | 'relative'"""
    u = re.sub(r"[\x00-\x20]+", "", value or "").lower()
    if not u:
        return "empty"
    if u.startswith("#"):
        return "fragment"
    if u.startswith("data:"):
        return "data"
    if u.startswith(("javascript:", "vbscript:")):
        return "js"
    if u.startswith("https://"):
        return "https"
    if u.startswith("//") or re.match(r"^[a-z][a-z0-9+.\-]*:", u):
        return "external"
    return "relative"


# --------------------------------------------------------------------------
# CSS helpers
# --------------------------------------------------------------------------
def _blank_comments(css):
    return re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group()), css, flags=re.S)


def _split_commas(text):
    parts, depth, quote, cur = [], 0, "", []
    for ch in text:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
            cur.append(ch)
        elif ch == "(":
            depth += 1
            cur.append(ch)
        elif ch == ")":
            depth -= 1
            cur.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    tail = "".join(cur).strip()
    if tail:
        parts.append(tail)
    return parts


_CSS_ESCAPE = re.compile(r"\\([0-9a-fA-F]{1,6})[ \t\r\n\f]?|\\([^\r\n\f0-9a-fA-F])")
_CSS_LOADER = re.compile(r"url\s*\(|@import\b|image-set\s*\(", re.I)


def _css_unescape(text):
    """Resolve CSS escapes (\\75 rl -> url) so a hidden url( or @import can be seen."""
    def one(m):
        if m.group(1):
            cp = int(m.group(1), 16)
            return chr(cp) if 0 < cp <= 0x10FFFF and not 0xD800 <= cp <= 0xDFFF else "\ufffd"
        return m.group(2)
    return _CSS_ESCAPE.sub(one, text)


def _paren_body(text, open_pos):
    """Text between the '(' at *open_pos* and its matching ')' (quotes respected)."""
    depth, quote = 0, ""
    for i in range(open_pos, len(text)):
        ch = text[i]
        if quote:
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return text[open_pos + 1:i]
    return text[open_pos + 1:]


def _match_brace(text, open_pos):
    depth = 0
    for i in range(open_pos, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    return len(text) - 1


def _to_pt(num, unit):
    return {"pt": 1.0, "px": 0.75, "mm": 72 / 25.4, "cm": 72 / 2.54, "in": 72.0, "pc": 12.0}[unit] * num


class _Css:
    """All CSS of a document (style elements and style attributes), analysed once."""

    def __init__(self):
        self.chunks = []        # (text, first_line)
        self.vars = {}

    def add(self, text, line):
        text = _blank_comments(_PLACEHOLDER_RE.sub(_PH, text))
        self.chunks.append((text, line))
        for m in re.finditer(r"(--[A-Za-z0-9_-]+)\s*:\s*([^;{}]+)(?=[;}]|$)", text):
            self.vars[m.group(1)] = m.group(2).strip()

    def resolve(self, value, depth=0):
        """Substitute var(--x) references; returns None if one cannot be resolved."""
        value = value.strip()
        if depth > 6:
            return None
        m = re.search(r"var\(\s*(--[A-Za-z0-9_-]+)\s*(?:,[^)]*)?\)", value)
        while m:
            inner = self.vars.get(m.group(1))
            if inner is None:
                return None
            inner = self.resolve(inner, depth + 1)
            if inner is None:
                return None
            value = value[:m.start()] + inner + value[m.end():]
            m = re.search(r"var\(\s*(--[A-Za-z0-9_-]+)\s*(?:,[^)]*)?\)", value)
        return value

    def line_of(self, chunk_index, pos):
        text, first = self.chunks[chunk_index]
        return first + text.count("\n", 0, pos)


class Checker:
    def __init__(self, source, filled=False):
        self.source = source
        self.filled = filled
        self.results = []

    # ---- reporting
    def add(self, level, code, message, line=None):
        self.results.append((level, code, message if line is None else "line %d: %s" % (line, message)))

    # ---- entry point
    def run(self):
        p = _Doc(self)
        try:
            p.feed(self.source)
            p.close()
        except Exception as exc:  # html.parser is tolerant; this is a safety net
            self.add("FAIL", "HTML_PARSE", "cannot parse the document: %s" % exc)
            return self.results
        p.finish()
        self.check_css(p.css)
        self.check_text()
        return self.results

    # ---- css
    def check_css(self, css):
        all_text = "\n".join(t for t, _ in css.chunks)
        if not re.search(r"@page\b", all_text):
            self.add("FAIL", "PAGE_RULE_MISSING", "no @page rule: declare size A4 and margins")
        else:
            decls = ""
            for m in re.finditer(r"@page\b[^{]*\{", all_text):
                start = m.end() - 1
                end = _match_brace(all_text, start)
                body = all_text[start + 1:end]
                while True:  # remove nested margin boxes
                    nm = re.search(r"@[a-z-]+\s*\{", body)
                    if not nm:
                        break
                    e = _match_brace(body, nm.end() - 1)
                    body = body[:nm.start()] + body[e + 1:]
                decls += ";" + body
            size = re.search(r"(?:^|[;\s])size\s*:\s*([^;]+)", decls)
            if not size or "a4" not in size.group(1).lower():
                self.add("FAIL", "PAGE_SIZE", "@page does not declare size: A4")
            if not re.search(r"(?:^|[;\s])margin(?:-[a-z]+)?\s*:", decls):
                self.add("FAIL", "PAGE_MARGIN", "@page does not declare margins")
        if re.search(r"-gradient\s*\(", all_text, re.I):
            self.add("FAIL", "GRADIENT", "gradient in CSS: banned in templates/STYLE.md section 8")
        if re.search(r"backdrop-filter|filter\s*:\s*blur", all_text, re.I):
            self.add("FAIL", "BACKDROP_FILTER", "blur or backdrop-filter (glass effect) is banned")
        if re.search(r"@font-face", all_text, re.I):
            self.add("FAIL", "FONT_FACE", "@font-face is not allowed: system fonts only")

        base_pt = 12.0
        for idx, (text, _first) in enumerate(css.chunks):
            plain = re.sub(r"url\(\s*(['\"]?)(.*?)\1\s*\)", "url()", text, flags=re.S)
            for m in re.finditer(r"@import\b", text, re.I):
                self.add("FAIL", "EXT_URL", "@import loads another file", css.line_of(idx, m.start()))
            for m in re.finditer(r"url\(\s*(['\"]?)(.*?)\1\s*\)", text, flags=re.S):
                kind = classify_url(m.group(2))
                if kind not in ("data", "fragment", "empty"):
                    self.add("FAIL", "EXT_URL", "url(%s) points outside the document" % m.group(2)[:60],
                             css.line_of(idx, m.start()))
            # image-set("file.png" 1x) loads a file without url()
            for m in re.finditer(r"image-set\s*\(", text, re.I):
                body = _paren_body(text, m.end() - 1)
                for sm in re.finditer(r"(['\"])(.*?)\1", body, flags=re.S):
                    if classify_url(sm.group(2)) not in ("data", "fragment", "empty"):
                        self.add("FAIL", "EXT_URL", "image-set(%s) points outside the document" % sm.group(2)[:60],
                                 css.line_of(idx, m.start()))
            # a CSS escape must not hide a loader: u\72l(...), @\69mport
            if "\\" in text and len(_CSS_LOADER.findall(_css_unescape(text))) > len(_CSS_LOADER.findall(text)):
                first = text.index("\\")
                self.add("FAIL", "EXT_URL", "a CSS escape hides url(, image-set( or @import", css.line_of(idx, first))
            # base font size from html/body/:root rules
            for rm in re.finditer(r"([^{}]+)\{([^{}]*)\}", plain):
                sel = rm.group(1).strip().lower()
                if sel in ("html", "body", ":root", "html, body", "body, html"):
                    fm = re.search(r"font-size\s*:\s*([^;]+)", rm.group(2))
                    if fm:
                        pt = self._size_to_pt(css, fm.group(1), base_pt, base_pt)
                        if pt:
                            base_pt = pt[0]
        for idx, (text, _first) in enumerate(css.chunks):
            plain = re.sub(r"url\(\s*(['\"]?)(.*?)\1\s*\)", "url()", text, flags=re.S)
            for m in re.finditer(r"(?P<prop>(?:--)?[A-Za-z][A-Za-z0-9_-]*)\s*:\s*(?P<val>[^;{}]+)(?=[;}])", plain):
                prop, val = m.group("prop").lower(), m.group("val").strip()
                line = css.line_of(idx, m.start())
                if _PH.lower() in val.lower():
                    continue
                if prop == "font-family" or (prop.startswith("--") and _FONT_PROP_NAME.search(prop)
                                             and not re.search(r"size|weight|style|variant", prop)):
                    self._check_families(css, val, line)
                elif prop == "font":
                    fm = re.search(r"(\d*\.?\d+(?:pt|px|mm|cm|in|pc|em|rem|%))(?:/[^\s,]+)?\s+(.+)$", val)
                    if fm:
                        self._check_families(css, fm.group(2), line)
                        self._check_size(css, fm.group(1), base_pt, line)
                elif prop == "font-size":
                    self._check_size(css, val, base_pt, line)
                elif prop in ("box-shadow", "text-shadow") and val.lower() not in ("none", "0"):
                    self.add("WARN", "SHADOW", "%s: shadows are not used in printed documents" % prop, line)
                elif prop == "border-radius" and not re.fullmatch(r"(0(px|mm|pt)?\s*)+|none", val.lower()):
                    self.add("WARN", "ROUNDED_CORNERS", "border-radius %s: corners are square in this style" % val, line)
            self._check_contrast(css, plain, idx)

    def _size_to_pt(self, css, value, base_pt, rem_pt):
        value = css.resolve(value) if "var(" in value else value
        if value is None:
            return None
        value = value.strip().lower()
        m = re.fullmatch(r"(\d*\.?\d+)\s*(pt|px|mm|cm|in|pc)", value)
        if m:
            return _to_pt(float(m.group(1)), m.group(2)), False
        m = re.fullmatch(r"(\d*\.?\d+)\s*(em|rem|%)", value)
        if m:
            n = float(m.group(1))
            return (n / 100.0 * base_pt if m.group(2) == "%" else n * base_pt), True
        if value in ("xx-small", "x-small"):
            return {"xx-small": 6.75, "x-small": 7.5}[value], False
        return None

    def _check_size(self, css, value, base_pt, line):
        res = self._size_to_pt(css, value, base_pt, base_pt)
        if res is None:
            return
        pt, approx = res
        if pt < 9.0 - 0.05:
            self.add("WARN", "SMALL_TEXT", "font-size %s is %.1fpt%s; the minimum is 9pt" % (
                value.strip(), pt, " (relative size, approximate)" if approx else ""), line)

    def _check_families(self, css, value, line):
        resolved = css.resolve(value)
        if resolved is None or _PH.lower() in resolved.lower():
            return
        for item in _split_commas(resolved):
            name = re.sub(r"\s+", " ", item.strip().strip("\"'")).lower()
            if not name or name in FONT_KEYWORDS:
                continue
            if name not in SYSTEM_FONTS:
                self.add("FAIL", "FONT_NOT_IN_STACK", "font family %r is not in the system stack" % item.strip(), line)

    def _check_contrast(self, css, plain, idx):
        for rm in re.finditer(r"([^{}]+)\{([^{}]*)\}", plain):
            decls = {}
            for dm in re.finditer(r"([A-Za-z-]+)\s*:\s*([^;]+)", rm.group(2)):
                decls[dm.group(1).lower()] = dm.group(2).strip()
            if "color" not in decls:
                continue
            fg = self._color(css, decls["color"])
            if fg is None:
                continue
            bg = (255, 255, 255)
            bgval = decls.get("background-color") or decls.get("background")
            if bgval:
                got = None
                for tok in re.split(r"\s+", css.resolve(bgval) or ""):
                    got = parse_color(tok) or got
                if got is None:
                    continue
                bg = got
            ratio = contrast_ratio(fg, bg)
            if ratio < 4.5:
                self.add("WARN", "LOW_CONTRAST", "text contrast %.1f:1 in rule '%s' (WCAG AA needs 4.5:1)" % (
                    ratio, rm.group(1).strip()[:40]), css.line_of(idx, rm.start()))

    @staticmethod
    def _color(css, value):
        resolved = css.resolve(value)
        return parse_color(resolved) if resolved else None

    # ---- whole-source text checks
    def check_text(self):
        src = self.source
        m = _EMOJI_RE.search(src)
        if m:
            self.add("FAIL", "EMOJI", "emoji or pictogram character U+%04X: icons are banned" % ord(m.group()),
                     src.count("\n", 0, m.start()) + 1)
        m = _LOREM_RE.search(src)
        if m:
            self.add("FAIL", "LOREM", "dummy text found", src.count("\n", 0, m.start()) + 1)
        if self.filled:
            names = []
            for m in _PLACEHOLDER_RE.finditer(src):
                if m.group(1) not in names:
                    names.append(m.group(1))
            if names:
                self.add("FAIL", "UNFILLED_PLACEHOLDER", "%d placeholder(s) left: %s" % (
                    len(names), ", ".join("{{%s}}" % n for n in names[:8]) + (" ..." if len(names) > 8 else "")))


class _Doc(HTMLParser):
    def __init__(self, checker):
        super().__init__(convert_charrefs=True)
        self.c = checker
        self.css = _Css()
        self.lang = None
        self.seen_html = False
        self.title = None
        self.in_title = False
        self.charset = False
        self.in_style = False
        self.style_buf = []
        self.style_line = 1
        self.headings = []
        self.tables = []          # stack of dicts while open; finished tables are checked at close
        self.in_body = False
        self.has_main = False

    # ---- helpers
    def _line(self):
        return self.getpos()[0]

    # ---- tags
    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_starttag(self, tag, attrs):
        a = {}
        for k, v in attrs:
            a[k.lower()] = v if v is not None else ""
        line = self._line()
        c = self.c
        if tag == "html":
            self.seen_html = True
            self.lang = a.get("lang")
        elif tag == "body":
            self.in_body = True
        elif tag == "main":
            self.has_main = True
        elif tag == "title":
            self.in_title = True
            self.title = ""
        elif tag == "meta":
            if "charset" in a or "charset" in (a.get("content") or "").lower():
                self.charset = True
            if a.get("http-equiv", "").lower() == "refresh":
                c.add("FAIL", "ACTIVE_CONTENT", "meta refresh redirects or reloads the page", line)
        elif tag == "style":
            self.in_style = True
            self.style_buf = []
            self.style_line = line
        elif tag == "script":
            c.add("FAIL", "SCRIPT_TAG", "<script> element: documents must not run code", line)
        elif tag == "link":
            c.add("FAIL", "EXT_URL", "<link> element loads a file (%s); inline it in <style>" % (a.get("href") or "")[:60], line)
        elif tag in _ACTIVE_TAGS:
            c.add("FAIL", "ACTIVE_CONTENT", "<%s> is not allowed in a printed document" % tag, line)
        elif tag == "img":
            if "alt" not in a:
                c.add("FAIL", "IMG_NO_ALT", "<img> without alt attribute", line)
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.headings.append((int(tag[1]), line))
        elif tag == "table":
            self.tables.append({"line": line, "th": 0, "bad_scope": 0, "caption": False})
        elif tag == "caption" and self.tables:
            self.tables[-1]["caption"] = True
        elif tag == "th" and self.tables:
            t = self.tables[-1]
            t["th"] += 1
            if a.get("scope", "").lower() not in ("col", "row", "colgroup", "rowgroup"):
                t["bad_scope"] += 1
        elif tag == "font" and "face" in a:
            self.css.add(" x{font-family:" + a["face"] + "} ", line)
        for name, value in a.items():
            if name.startswith("on") and len(name) > 2:
                c.add("FAIL", "EVENT_HANDLER", "inline event handler %s=" % name, line)
            elif name == "style":
                self.css.add(" x{" + value + "} ", line)
            elif name in ("href", "xlink:href"):
                self._href(tag, name, value, line)
            elif name in _URL_ATTRS:
                for url in (self._srcset(value) if name == "srcset" else [value]):
                    kind = classify_url(url)
                    if kind == "js":
                        c.add("FAIL", "JS_URL", "%s=%r runs script" % (name, url[:40]), line)
                    elif kind not in ("data", "fragment", "empty"):
                        c.add("FAIL", "EXT_URL", "%s=%r points outside the document (only data: URIs are allowed)" % (
                            name, url[:60]), line)

    @staticmethod
    def _srcset(value):
        return [part.strip().split(" ")[0] for part in value.split(",") if part.strip()]

    def _href(self, tag, name, value, line):
        kind = classify_url(value)
        if kind == "js":
            self.c.add("FAIL", "JS_URL", "%s=%r runs script" % (name, value[:40]), line)
        elif tag in ("a", "area"):
            if kind == "https":
                return
            if kind == "relative":
                self.c.add("WARN", "LINK_RELATIVE", "link to a relative path %r will break when the file moves" % value[:50], line)
            elif kind not in ("fragment", "empty"):
                self.c.add("FAIL", "EXT_URL", "link %r is not an https link to an official source" % value[:60], line)
        elif kind not in ("fragment", "empty"):
            self.c.add("FAIL", "EXT_URL", "<%s %s=%r> points outside the document" % (tag, name, value[:50]), line)

    def handle_endtag(self, tag):
        if tag == "style" and self.in_style:
            self.in_style = False
            self.css.add("".join(self.style_buf), self.style_line)
        elif tag == "title":
            self.in_title = False
        elif tag == "table" and self.tables:
            self._close_table(self.tables.pop())

    def handle_data(self, data):
        if self.in_style:
            self.style_buf.append(data)
        elif self.in_title:
            self.title += data

    def _close_table(self, t):
        c = self.c
        if t["th"] == 0:
            c.add("FAIL", "TABLE_NO_HEADER", "table has no <th> header cells", t["line"])
        elif t["bad_scope"]:
            c.add("FAIL", "TH_NO_SCOPE", "%d <th> cell(s) without scope=col|row" % t["bad_scope"], t["line"])
        if not t["caption"]:
            c.add("WARN", "TABLE_NO_CAPTION", "table has no <caption>", t["line"])

    # ---- end of document
    def finish(self):
        c = self.c
        if self.lang is None or not _LANG_RE.match(self.lang.strip() or "-"):
            c.add("FAIL", "LANG_MISSING", "<html> needs a lang attribute such as lang=\"en\"" +
                  ("" if self.lang is None else " (found %r)" % self.lang))
        if not (self.title or "").strip():
            c.add("FAIL", "NO_TITLE", "missing or empty <title>")
        if not self.charset:
            c.add("FAIL", "NO_CHARSET", "missing <meta charset=\"utf-8\">")
        if not self.has_main:
            c.add("WARN", "NO_MAIN", "no <main> landmark")
        h1s = [h for h in self.headings if h[0] == 1]
        if not h1s:
            c.add("FAIL", "NO_H1", "document has no <h1>")
        elif len(h1s) > 1:
            c.add("WARN", "MULTIPLE_H1", "%d <h1> elements; use one" % len(h1s), h1s[1][1])
        prev = 0
        for level, line in self.headings:
            if level > prev + 1:
                c.add("FAIL", "HEADING_SKIP", "<h%d> follows %s; do not skip heading levels" % (
                    level, "<h%d>" % prev if prev else "the start of the document"), line)
            prev = level


# --------------------------------------------------------------------------
# API
# --------------------------------------------------------------------------
def check_source(source, filled=False):
    """Return a list of (level, code, message) for an HTML string."""
    results = Checker(source, filled).run()
    if not any(r[0] == "FAIL" for r in results):
        results.append(("PASS", "HTML_OK", "no FAIL findings"))
    return results


def collect_files(paths):
    files = []
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, names in os.walk(p):
                dirs[:] = sorted(d for d in dirs if not d.startswith("."))
                files.extend(os.path.join(root, n) for n in sorted(names) if n.lower().endswith((".html", ".htm")))
        else:
            files.append(p)
    return files


# --------------------------------------------------------------------------
# selftest
# --------------------------------------------------------------------------
_CLEAN = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Sample document</title>
<style>
:root { --font: system-ui, "Segoe UI", Arial, sans-serif; --ink: #14181d; }
@page { size: A4; margin: 20mm 16mm 22mm; @bottom-right { content: "Page " counter(page); font-size: 9pt; } }
html { font-family: var(--font); font-size: 10pt; color: var(--ink); }
table { font-size: 9pt; }
.muted { color: #4a5360; }
</style>
</head>
<body>
<main>
<h1>Sample document</h1>
<h2>Section</h2>
<table>
<caption>Items</caption>
<thead><tr><th scope="col">Id</th><th scope="col">Item</th></tr></thead>
<tbody><tr><th scope="row">A-1</th><td>Example</td></tr></tbody>
</table>
<p>Read <a href="https://example.com/official">https://example.com/official</a> first.</p>
<img alt="Logo" src="data:image/png;base64,iVBORw0KGgo=">
</main>
</body>
</html>
"""

# (name, transform of the clean document, expected (level, code), filled flag)
def _repl(old, new):
    return lambda s: s.replace(old, new, 1)


_PLANTED = [
    ("script element", _repl("<main>", "<main><script>alert(1)</script>"), ("FAIL", "SCRIPT_TAG"), False),
    ("inline onclick", _repl("<p>", "<p onclick=\"x()\">"), ("FAIL", "EVENT_HANDLER"), False),
    ("external image", _repl("data:image/png;base64,iVBORw0KGgo=", "https://example.com/a.png"), ("FAIL", "EXT_URL"), False),
    ("protocol-relative image", _repl("data:image/png;base64,iVBORw0KGgo=", "//cdn.example.com/a.png"), ("FAIL", "EXT_URL"), False),
    ("stylesheet link", _repl("</head>", "<link rel=\"stylesheet\" href=\"s.css\"></head>"), ("FAIL", "EXT_URL"), False),
    ("css url()", _repl(".muted {", ".x { background: url(https://example.com/a.png); } .muted {"), ("FAIL", "EXT_URL"), False),
    ("css @import", _repl("<style>", "<style>@import url(x.css);"), ("FAIL", "EXT_URL"), False),
    ("css url() hidden by an escape", _repl(".muted {", ".x { background: u\\72l(https://example.com/a.png); } .muted {"),
     ("FAIL", "EXT_URL"), False),
    ("css image-set() with a file", _repl(".muted {", ".x { background-image: image-set(\"a.png\" 1x); } .muted {"),
     ("FAIL", "EXT_URL"), False),
    ("http anchor", _repl("https://example.com/official\"", "http://example.com/official\""), ("FAIL", "EXT_URL"), False),
    ("javascript anchor", _repl("https://example.com/official\"", "javascript:alert(1)\""), ("FAIL", "JS_URL"), False),
    ("iframe", _repl("<main>", "<main><iframe src=\"#a\"></iframe>"), ("FAIL", "ACTIVE_CONTENT"), False),
    ("missing lang", _repl(" lang=\"en\"", ""), ("FAIL", "LANG_MISSING"), False),
    ("missing @page", _repl("@page { size: A4; margin: 20mm 16mm 22mm; @bottom-right { content: \"Page \" counter(page); font-size: 9pt; } }", ""),
     ("FAIL", "PAGE_RULE_MISSING"), False),
    ("@page not A4", _repl("size: A4", "size: letter"), ("FAIL", "PAGE_SIZE"), False),
    ("@page without margin", _repl("margin: 20mm 16mm 22mm;", ""), ("FAIL", "PAGE_MARGIN"), False),
    ("table without header cells",
     lambda s: s.replace("<thead><tr><th scope=\"col\">Id</th><th scope=\"col\">Item</th></tr></thead>", "")
                .replace("<th scope=\"row\">A-1</th>", "<td>A-1</td>"), ("FAIL", "TABLE_NO_HEADER"), False),
    ("th without scope", _repl("<th scope=\"col\">Id</th>", "<th>Id</th>"), ("FAIL", "TH_NO_SCOPE"), False),
    ("heading level skipped", _repl("<h2>Section</h2>", "<h3>Section</h3>"), ("FAIL", "HEADING_SKIP"), False),
    ("no h1", _repl("<h1>Sample document</h1>", ""), ("FAIL", "NO_H1"), False),
    ("font outside the stack", _repl("sans-serif; --ink", "Inter, sans-serif; --ink"), ("FAIL", "FONT_NOT_IN_STACK"), False),
    ("font via font-family", _repl(".muted {", ".x { font-family: \"Comic Sans MS\", cursive; } .muted {"), ("FAIL", "FONT_NOT_IN_STACK"), False),
    ("font via font shorthand", _repl(".muted {", ".x { font: 10pt Papyrus, serif; } .muted {"), ("FAIL", "FONT_NOT_IN_STACK"), False),
    ("@font-face", _repl("<style>", "<style>@font-face { font-family: X; src: local(Arial); }"), ("FAIL", "FONT_FACE"), False),
    ("image without alt", _repl(" alt=\"Logo\"", ""), ("FAIL", "IMG_NO_ALT"), False),
    ("missing title", _repl("<title>Sample document</title>", ""), ("FAIL", "NO_TITLE"), False),
    ("missing charset", _repl("<meta charset=\"utf-8\">", ""), ("FAIL", "NO_CHARSET"), False),
    ("gradient", _repl(".muted {", ".x { background: linear-gradient(#fff, #eee); } .muted {"), ("FAIL", "GRADIENT"), False),
    ("backdrop filter", _repl(".muted {", ".x { backdrop-filter: blur(4px); } .muted {"), ("FAIL", "BACKDROP_FILTER"), False),
    ("emoji icon", _repl("<h2>Section</h2>", "<h2>Section \U0001f680</h2>"), ("FAIL", "EMOJI"), False),
    ("tick symbol", _repl("<td>Example</td>", "<td>✓ Example</td>"), ("FAIL", "EMOJI"), False),
    ("lorem ipsum", _repl("<td>Example</td>", "<td>Lorem ipsum dolor</td>"), ("FAIL", "LOREM"), False),
    ("placeholder left in a filled document", _repl("<td>Example</td>", "<td>{{supplier_name}}</td>"), ("FAIL", "UNFILLED_PLACEHOLDER"), True),
    ("text under 9pt", _repl("table { font-size: 9pt; }", "table { font-size: 8pt; }"), ("WARN", "SMALL_TEXT"), False),
    ("small text in px", _repl("table { font-size: 9pt; }", "table { font-size: 11px; }"), ("WARN", "SMALL_TEXT"), False),
    ("small text via variable", _repl("table { font-size: 9pt; }", "table { font-size: var(--s); } :root { --s: 7pt; }"), ("WARN", "SMALL_TEXT"), False),
    ("pale grey text", _repl("color: #4a5360", "color: #aaaaaa"), ("WARN", "LOW_CONTRAST"), False),
    ("table without caption", _repl("<caption>Items</caption>", ""), ("WARN", "TABLE_NO_CAPTION"), False),
    ("second h1", _repl("<h2>Section</h2>", "<h1>Again</h1>"), ("WARN", "MULTIPLE_H1"), False),
    ("shadow", _repl(".muted {", ".x { box-shadow: 0 2px 6px #999; } .muted {"), ("WARN", "SHADOW"), False),
]


def run_selftest():
    out = []
    clean = check_source(_CLEAN)
    ok = all(r[0] == "PASS" for r in clean)
    out.append(("PASS" if ok else "FAIL", "SELFTEST", "clean document passes without WARN or FAIL" if ok else
                "clean document was flagged: %r" % (clean,)))
    ok_https = not any(r[1] == "EXT_URL" for r in clean)
    out.append(("PASS" if ok_https else "FAIL", "SELFTEST", "https anchor and data: image are allowed"))
    for name, fn, (level, code), filled in _PLANTED:
        res = check_source(fn(_CLEAN), filled=filled)
        found = any(r[0] == level and r[1] == code for r in res)
        out.append(("PASS" if found else "FAIL", "SELFTEST", "%s: %s" % (
            name, ("detected as %s %s" % (level, code)) if found else "NOT detected (planted defect missed)")))
    return out


def _emit(results, prefix=""):
    for level, code, msg in results:
        sys.stdout.write("%s %s %s%s\n" % (level, code, prefix, msg))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        prog="check_html.py",
        description="Check printable HTML documents against templates/STYLE.md: FAIL on external URLs, scripts, "
                    "missing lang or @page, tables without header cells, skipped headings, fonts outside the system "
                    "stack; WARN on text under 9pt. Exit: 0 ok, 1 FAIL, 2 usage/IO error.")
    ap.add_argument("paths", nargs="*", help="HTML files or folders")
    ap.add_argument("--filled", action="store_true", help="also FAIL on any {{placeholder}} left in the document")
    ap.add_argument("--strict", action="store_true", help="WARN lines also give exit code 1")
    ap.add_argument("--selftest", action="store_true", help="plant defects, exit 0 only if all are caught")
    args = ap.parse_args(argv)
    if args.selftest:
        res = run_selftest()
        _emit(res)
        ok = all(r[0] == "PASS" for r in res)
        print("%s SELFTEST %d checks" % ("PASS" if ok else "FAIL", len(res)))
        return 0 if ok else 1
    if not args.paths:
        ap.print_usage(sys.stderr)
        print("error: give an HTML file or folder, or --selftest", file=sys.stderr)
        return 2
    files = collect_files(args.paths)
    if not files:
        print("error: no HTML files found", file=sys.stderr)
        return 2
    failed = warned = False
    for path in files:
        try:
            with open(path, "r", encoding="utf-8-sig", newline=None) as fh:
                source = fh.read()
        except (OSError, UnicodeDecodeError) as exc:
            print("cannot read %s: %s" % (path, exc), file=sys.stderr)
            return 2
        res = check_source(source, filled=args.filled)
        _emit(res, prefix=path.replace("\\", "/") + ": ")
        failed = failed or any(r[0] == "FAIL" for r in res)
        warned = warned or any(r[0] == "WARN" for r in res)
    return 1 if failed or (args.strict and warned) else 0


if __name__ == "__main__":
    sys.exit(main())
