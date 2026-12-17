#!/usr/bin/env python3
"""miniyaml - a tiny, strict parser/serialiser for a restricted YAML subset.

Python 3.9+, standard library only. Not legal advice; just a config reader.

Supported subset (see docs/DESIGN.md, "profile.yaml" / "gate.yaml"):

  * top-level ``key: value`` pairs (keys: letters, digits, ``_ . -``)
  * one-level lists: ``key:`` followed by ``- item`` lines
  * ``#`` comments (a whole line, or after whitespace outside quotes)
  * scalars: plain text, 'single quoted' ('' escapes a quote),
    "double quoted" (\\\\ \\" \\n \\t \\r escapes; any other backslash
    sequence is kept literally, so regexes such as "\\[x\\]" survive),
    ``true`` / ``false``, ``null`` / ``~``, integers, simple floats.
    Everything else is a string (so ``yes`` / ``no`` stay strings).
    Integers with a leading zero (``007``) stay strings.

Rejected with a line-numbered error (never silently misread):
  nesting / indented mappings, tabs, duplicate keys, anchors (&), aliases (*),
  tags (!), block scalars (| >), flow collections ([..] {..}), multi-document
  markers, mappings or nested lists inside a list item, text after a closing
  quote, unterminated quotes.  Quote a value to use these characters literally.

An empty value (``key:`` with no list after it) is ``None``.  Use
:func:`as_list` to treat ``None`` as an empty list.

CLI:  miniyaml.py FILE        parse FILE, print it as JSON (exit 1 on a syntax error)
      miniyaml.py --selftest  plant defects, exit 0 only if all are caught
Output lines: ``PASS|WARN|FAIL <CODE> <message>``.  Exit: 0 ok, 1 FAIL, 2 usage/IO.
"""
import argparse
import json
import re
import sys

__all__ = ["MiniYamlError", "loads", "load", "dumps", "dump", "as_list"]

_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.\-]*$")
_INT_RE = re.compile(r"^[+-]?(0|[1-9][0-9]*)$")
_FLOAT_RE = re.compile(r"^[+-]?(0|[1-9][0-9]*)\.[0-9]+$")
_RESERVED_START = {
    "&": "anchors are not supported",
    "*": "aliases are not supported",
    "!": "tags are not supported",
    "|": "block scalars are not supported",
    ">": "block scalars are not supported",
    "%": "directives are not supported",
    "@": "a plain value cannot start with '@' (quote it)",
    "`": "a plain value cannot start with a backtick (quote it)",
    "[": "flow lists are not supported; use '- item' lines or quote the value",
    "{": "flow mappings are not supported; quote the value",
}


class MiniYamlError(ValueError):
    """Syntax error in the restricted YAML subset, with a 1-based line number."""

    def __init__(self, message, line=None):
        self.message = message
        self.line = line
        super().__init__("line %d: %s" % (line, message) if line else message)


# --------------------------------------------------------------------------
# parsing
# --------------------------------------------------------------------------
def _parse_quoted(text, lineno):
    """text starts with a quote char. Return (value, remainder)."""
    q = text[0]
    out = []
    i = 1
    n = len(text)
    while i < n:
        c = text[i]
        if q == "'":
            if c == "'":
                if i + 1 < n and text[i + 1] == "'":
                    out.append("'")
                    i += 2
                    continue
                return "".join(out), text[i + 1:]
            out.append(c)
            i += 1
        else:
            if c == "\\":
                if i + 1 >= n:
                    break
                nxt = text[i + 1]
                mapping = {"\\": "\\", '"': '"', "n": "\n", "t": "\t", "r": "\r"}
                if nxt in mapping:
                    out.append(mapping[nxt])
                else:
                    out.append("\\" + nxt)  # keep unknown escapes literally
                i += 2
                continue
            if c == '"':
                return "".join(out), text[i + 1:]
            out.append(c)
            i += 1
    raise MiniYamlError("unterminated %s-quoted string" % ("single" if q == "'" else "double"), lineno)


def _strip_comment(text):
    m = re.search(r"(^|\s)#", text)
    return text[:m.start()] if m else text


def _typed_plain(text):
    if text in ("null", "~"):
        return None
    if text == "true":
        return True
    if text == "false":
        return False
    if _INT_RE.match(text):
        return int(text)
    if _FLOAT_RE.match(text):
        return float(text)
    return text


def _parse_scalar(text, lineno, in_list):
    text = text.strip()
    if text and text[0] in ("'", '"'):
        value, rest = _parse_quoted(text, lineno)
        rest = rest.strip()
        if rest and not rest.startswith("#"):
            raise MiniYamlError("unexpected text after closing quote: %r" % rest[:20], lineno)
        return value
    text = _strip_comment(text).strip()
    if text and text[0] in _RESERVED_START:
        raise MiniYamlError(_RESERVED_START[text[0]], lineno)
    if in_list:
        if text.startswith("- ") or text == "-":
            raise MiniYamlError("nested lists are not supported", lineno)
        if re.search(r":(\s|$)", text):
            raise MiniYamlError("mappings inside a list are not supported; quote the item", lineno)
    return _typed_plain(text) if text else None


def loads(text):
    """Parse restricted-YAML *text* into a dict. Raises MiniYamlError."""
    if text.startswith("\ufeff"):
        text = text[1:]
    result = {}
    open_key = None  # key whose value is still empty and may receive list items
    for lineno, raw in enumerate(text.splitlines(), 1):
        lead = raw[: len(raw) - len(raw.lstrip(" \t"))]
        if "\t" in lead:
            raise MiniYamlError("tab characters are not allowed for indentation", lineno)
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped in ("---", "...") or stripped.startswith("--- "):
            raise MiniYamlError("document markers are not supported", lineno)
        if stripped == "-" or stripped.startswith("- "):
            if open_key is None:
                raise MiniYamlError("list item without a preceding 'key:' line", lineno)
            item_text = stripped[1:].strip()
            if not item_text or item_text.startswith("#"):
                raise MiniYamlError("empty list item", lineno)
            item = _parse_scalar(item_text, lineno, in_list=True)
            if result[open_key] is None:
                result[open_key] = []
            result[open_key].append(item)
            continue
        if len(raw) - len(raw.lstrip(" ")) != 0:
            raise MiniYamlError("unexpected indentation (nesting is not supported)", lineno)
        m = re.match(r"^([^:]*):(\s+(.*))?$", raw)
        if not m:
            raise MiniYamlError("expected 'key: value' or '- item'", lineno)
        key = m.group(1)
        if not _KEY_RE.match(key):
            raise MiniYamlError("invalid key %r (use letters, digits, _ . -)" % key, lineno)
        if key in result:
            raise MiniYamlError("duplicate key %r" % key, lineno)
        rest = m.group(3) or ""
        has_value = bool(rest.strip()) and not rest.strip().startswith("#")
        result[key] = _parse_scalar(rest, lineno, in_list=False) if has_value else None
        open_key = None if has_value else key
    return result


def load(path):
    """Parse the UTF-8 file at *path* (BOM tolerated)."""
    with open(path, "r", encoding="utf-8-sig", newline=None) as fh:
        return loads(fh.read())


def as_list(value):
    """Return *value* as a list: None -> [], scalar -> [scalar], list -> list."""
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


# --------------------------------------------------------------------------
# serialising (for round-trip tests and for writing small config files)
# --------------------------------------------------------------------------
def _needs_quotes(s):
    if s == "" or s != s.strip():
        return True
    if s[0] in "-?:,[]{}#&*!|>'\"%@`":
        return True
    if re.search(r":(\s|$)", s) or re.search(r"\s#", s):
        return True
    if _typed_plain(s) != s:
        return True
    return False


def _dump_scalar(v):
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if not isinstance(v, str):
        raise MiniYamlError("cannot serialise %s" % type(v).__name__)
    if re.search(r"[\x00-\x1f\x7f]", v):
        esc = (v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
               .replace("\t", "\\t").replace("\r", "\\r"))
        if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", esc):
            raise MiniYamlError("control characters cannot be serialised")
        return '"%s"' % esc
    if _needs_quotes(v):
        return "'%s'" % v.replace("'", "''")
    return v


def dumps(data):
    """Serialise a dict of scalars / lists of scalars. Empty lists are rejected."""
    if not isinstance(data, dict):
        raise MiniYamlError("top level must be a mapping")
    lines = []
    for key, value in data.items():
        if not isinstance(key, str) or not _KEY_RE.match(key):
            raise MiniYamlError("invalid key %r" % (key,))
        if isinstance(value, list):
            if not value:
                raise MiniYamlError("empty list for %r cannot be represented; omit the key" % key)
            lines.append("%s:" % key)
            for item in value:
                if isinstance(item, (list, dict)):
                    raise MiniYamlError("nested collections are not supported (key %r)" % key)
                lines.append("  - %s" % _dump_scalar(item))
        elif isinstance(value, dict):
            raise MiniYamlError("nested mappings are not supported (key %r)" % key)
        else:
            lines.append("%s: %s" % (key, _dump_scalar(value)))
    return "\n".join(lines) + ("\n" if lines else "")


def dump(data, path):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(dumps(data))


# --------------------------------------------------------------------------
# selftest
# --------------------------------------------------------------------------
_GOOD = """\
# comment
name: Example Pallets Ltd   # trailing comment
count: 3
ratio: 0.5
flag: true
nothing: ~
quoted: 'it''s # not a comment'
dq: "tab\\there"
rx: '\\[MISSING\\]'
codes:
  - ACME-001
  - 'ACME: 002'   # quoted colon
  - "x # y"
    # comment inside list
  - 007
empty:
"""

# (name, text, expected line number of the error)
_BAD_CASES = [
    ("nested mapping", "a: 1\n  b: 2\n", 2),
    ("tab indentation", "a:\n\t- x\n", 2),
    ("duplicate key", "a: 1\nb: 2\na: 3\n", 3),
    ("anchor", "a: &x 1\n", 1),
    ("alias", "a: *x\n", 1),
    ("flow list", "a: [1, 2]\n", 1),
    ("flow mapping", "a: {b: 1}\n", 1),
    ("block scalar", "a: |\n  text\n", 1),
    ("unterminated quote", "a: 'oops\n", 1),
    ("unterminated double quote", 'a: "oops\n', 1),
    ("list item without key", "- x\n", 1),
    ("mapping inside list", "a:\n  - b: c\n", 2),
    ("nested list", "a:\n  - - x\n", 2),
    ("text after quote", "a: 'x' y\n", 1),
    ("line without colon", "a: 1\njust text\n", 2),
    ("bad key", "bad key: 1\n", 1),
    ("document marker", "---\na: 1\n", 1),
    ("empty list item", "a:\n  -\n", 2),
]


def run_selftest():
    """Return list of (level, code, message); all must be PASS for exit 0."""
    out = []
    try:
        d = loads(_GOOD)
        expected = {
            "name": "Example Pallets Ltd", "count": 3, "ratio": 0.5, "flag": True,
            "nothing": None, "quoted": "it's # not a comment", "dq": "tab\there",
            "rx": "\\[MISSING\\]",
            "codes": ["ACME-001", "ACME: 002", "x # y", "007"], "empty": None,
        }
        if d == expected:
            out.append(("PASS", "YAML_PARSE_OK", "valid subset parsed to the expected structure"))
        else:
            out.append(("FAIL", "YAML_PARSE_OK", "unexpected result: %r" % (d,)))
    except MiniYamlError as exc:
        out.append(("FAIL", "YAML_PARSE_OK", "valid input rejected: %s" % exc))
    tricky = ["a: b", "# not comment", "'quoted'", "x #y", "true", "123", "1.5", "null", "",
              "  spaced ", "line\nbreak", "it's", '"dq"', "[x]", "-dash", "\\[MISSING\\]",
              "tab\there", "end:", "~", "ünïcode Kürze"]
    data = {"k%d" % i: s for i, s in enumerate(tricky)}
    data.update({"lst": tricky, "n": 5, "b": False, "z": None})
    try:
        back = loads(dumps(data))
        if back == data:
            out.append(("PASS", "YAML_ROUNDTRIP", "dumps/loads round-trip is lossless (%d values)" % len(tricky)))
        else:
            bad = [k for k in data if back.get(k) != data[k]]
            out.append(("FAIL", "YAML_ROUNDTRIP", "round-trip differs for %s" % bad))
    except MiniYamlError as exc:
        out.append(("FAIL", "YAML_ROUNDTRIP", str(exc)))
    for name, text, line in _BAD_CASES:
        try:
            loads(text)
        except MiniYamlError as exc:
            if exc.line == line:
                out.append(("PASS", "YAML_REJECT", "%s: rejected at line %d" % (name, line)))
            else:
                out.append(("FAIL", "YAML_REJECT", "%s: rejected at line %s, expected %d" % (name, exc.line, line)))
        else:
            out.append(("FAIL", "YAML_REJECT", "%s: NOT rejected (planted defect missed)" % name))
    return out


def _emit(results):
    for level, code, msg in results:
        print("%s %s %s" % (level, code, msg))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        prog="miniyaml.py",
        description="Parse the restricted YAML subset used by profile.yaml / gate.yaml and print it as JSON; "
                    "or run --selftest. Exit: 0 ok, 1 syntax error / selftest failure, 2 usage or IO error.")
    ap.add_argument("file", nargs="?", help="YAML file to parse")
    ap.add_argument("--selftest", action="store_true", help="plant defects and check each is caught")
    args = ap.parse_args(argv)
    if args.selftest:
        res = run_selftest()
        _emit(res)
        ok = all(r[0] == "PASS" for r in res)
        print("%s YAML_SELFTEST %d checks" % ("PASS" if ok else "FAIL", len(res)))
        return 0 if ok else 1
    if not args.file:
        ap.print_usage(sys.stderr)
        print("error: give a FILE or --selftest", file=sys.stderr)
        return 2
    try:
        data = load(args.file)
    except MiniYamlError as exc:
        print("FAIL YAML_SYNTAX %s: %s" % (args.file, exc))
        return 1
    except (OSError, UnicodeDecodeError) as exc:
        print("cannot read %s: %s" % (args.file, exc), file=sys.stderr)
        return 2
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
