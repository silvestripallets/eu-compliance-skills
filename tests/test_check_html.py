"""Tests for check_html.py: every FAIL and WARN code has a planted defect that must be caught."""
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "core" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import check_html as ch  # noqa: E402

TEMPLATES = ROOT / "templates"
EXAMPLES = ROOT / "examples" / "synthetic" / "templates"

CLEAN = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Test document</title>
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
<h1>Test document</h1>
<h2>Section</h2>
<table>
<caption>Rows</caption>
<thead><tr><th scope="col">Id</th><th scope="col">Item</th></tr></thead>
<tbody><tr><th scope="row">ACME-001</th><td>Example row</td></tr></tbody>
</table>
<p>Read <a href="https://example.com/source">https://example.com/source</a> first.</p>
<img alt="Logo" src="data:image/png;base64,iVBORw0KGgo=">
</main>
</body>
</html>
"""

STYLE_HOOK = ".muted {"


def css(rule):
    """Insert a CSS rule before the .muted rule."""
    return CLEAN.replace(STYLE_HOOK, rule + " " + STYLE_HOOK, 1)


def sub(old, new):
    assert old in CLEAN, old
    return CLEAN.replace(old, new, 1)


# (case id, document, expected level, expected code, filled)
CASES = [
    ("script", sub("<main>", "<main><script>x()</script>"), "FAIL", "SCRIPT_TAG", False),
    ("onclick", sub("<p>", '<p onclick="x()">'), "FAIL", "EVENT_HANDLER", False),
    ("onload-body", sub("<body>", '<body onload="x()">'), "FAIL", "EVENT_HANDLER", False),
    ("img-https", sub("data:image/png;base64,iVBORw0KGgo=", "https://example.com/a.png"), "FAIL", "EXT_URL", False),
    ("img-relative", sub("data:image/png;base64,iVBORw0KGgo=", "logo.png"), "FAIL", "EXT_URL", False),
    ("img-protocol-relative", sub("data:image/png;base64,iVBORw0KGgo=", "//example.com/a.png"), "FAIL", "EXT_URL", False),
    ("srcset", sub('<img alt="Logo"', '<img alt="Logo" srcset="data:image/png;base64,AA 1x, https://example.com/b.png 2x"'),
     "FAIL", "EXT_URL", False),
    ("link-stylesheet", sub("</head>", '<link rel="stylesheet" href="s.css"></head>'), "FAIL", "EXT_URL", False),
    ("css-url", css(".x { background: url(https://example.com/a.png); }"), "FAIL", "EXT_URL", False),
    ("css-url-in-style-attr", sub("<h2>", '<h2 style="background:url(a.png)">'), "FAIL", "EXT_URL", False),
    ("css-import", sub("<style>", "<style>@import url(x.css);"), "FAIL", "EXT_URL", False),
    ("css-url-escaped", css(".x { background: u\\72l(https://example.com/a.png); }"), "FAIL", "EXT_URL", False),
    ("css-url-escaped-space", css(".x { background: \\75 rl(a.png); }"), "FAIL", "EXT_URL", False),
    ("css-import-escaped", sub("<style>", "<style>@\\69mport 'x.css';"), "FAIL", "EXT_URL", False),
    ("css-image-set", css('.x { background-image: image-set("https://example.com/a.png" 1x); }'), "FAIL", "EXT_URL", False),
    ("css-webkit-image-set", css(".x { background-image: -webkit-image-set('a.png' 1x, 'b.png' 2x); }"), "FAIL", "EXT_URL", False),
    ("anchor-http", sub('href="https://example.com/source"', 'href="http://example.com/source"'), "FAIL", "EXT_URL", False),
    ("anchor-mailto", sub('href="https://example.com/source"', 'href="mailto:a@example.com"'), "FAIL", "EXT_URL", False),
    ("anchor-javascript", sub('href="https://example.com/source"', 'href="javascript:x()"'), "FAIL", "JS_URL", False),
    ("img-javascript", sub("data:image/png;base64,iVBORw0KGgo=", "javascript:x()"), "FAIL", "JS_URL", False),
    ("iframe", sub("<main>", '<main><iframe src="#a"></iframe>'), "FAIL", "ACTIVE_CONTENT", False),
    ("form", sub("<main>", "<main><form></form>"), "FAIL", "ACTIVE_CONTENT", False),
    ("no-lang", sub(' lang="en"', ""), "FAIL", "LANG_MISSING", False),
    ("bad-lang", sub('lang="en"', 'lang="english language"'), "FAIL", "LANG_MISSING", False),
    ("no-title", sub("<title>Test document</title>", ""), "FAIL", "NO_TITLE", False),
    ("no-charset", sub('<meta charset="utf-8">', ""), "FAIL", "NO_CHARSET", False),
    ("no-page", sub('@page { size: A4; margin: 20mm 16mm 22mm; @bottom-right { content: "Page " counter(page); '
                    "font-size: 9pt; } }", ""), "FAIL", "PAGE_RULE_MISSING", False),
    ("page-letter", sub("size: A4", "size: letter"), "FAIL", "PAGE_SIZE", False),
    ("page-no-margin", sub("margin: 20mm 16mm 22mm;", ""), "FAIL", "PAGE_MARGIN", False),
    ("table-no-th", CLEAN.replace('<thead><tr><th scope="col">Id</th><th scope="col">Item</th></tr></thead>', "")
     .replace('<th scope="row">ACME-001</th>', "<td>ACME-001</td>"), "FAIL", "TABLE_NO_HEADER", False),
    ("th-no-scope", sub('<th scope="col">Id</th>', "<th>Id</th>"), "FAIL", "TH_NO_SCOPE", False),
    ("heading-skip", sub("<h2>Section</h2>", "<h3>Section</h3>"), "FAIL", "HEADING_SKIP", False),
    ("no-h1", sub("<h1>Test document</h1>", ""), "FAIL", "NO_H1", False),
    ("font-var", sub("sans-serif; --ink", "Inter, sans-serif; --ink"), "FAIL", "FONT_NOT_IN_STACK", False),
    ("font-family", css('.x { font-family: "Comic Sans MS", cursive; }'), "FAIL", "FONT_NOT_IN_STACK", False),
    ("font-shorthand", css(".x { font: 10pt Papyrus, serif; }"), "FAIL", "FONT_NOT_IN_STACK", False),
    ("font-style-attr", sub("<h2>", '<h2 style="font-family: Lobster">'), "FAIL", "FONT_NOT_IN_STACK", False),
    ("font-element", sub("<h2>Section</h2>", '<h2><font face="Lobster">Section</font></h2>'), "FAIL",
     "FONT_NOT_IN_STACK", False),
    ("font-face", sub("<style>", "<style>@font-face { font-family: X; src: local(Arial); }"), "FAIL", "FONT_FACE", False),
    ("img-no-alt", sub(' alt="Logo"', ""), "FAIL", "IMG_NO_ALT", False),
    ("gradient", css(".x { background: linear-gradient(#fff, #eee); }"), "FAIL", "GRADIENT", False),
    ("backdrop", css(".x { backdrop-filter: blur(4px); }"), "FAIL", "BACKDROP_FILTER", False),
    ("emoji", sub("<h2>Section</h2>", "<h2>Section \U0001f680</h2>"), "FAIL", "EMOJI", False),
    ("tick-mark", sub("<td>Example row</td>", "<td>✓ Example row</td>"), "FAIL", "EMOJI", False),
    ("lorem", sub("<td>Example row</td>", "<td>Lorem ipsum dolor</td>"), "FAIL", "LOREM", False),
    ("unfilled", sub("<td>Example row</td>", "<td>{{supplier_name}}</td>"), "FAIL", "UNFILLED_PLACEHOLDER", True),
    ("small-pt", sub("table { font-size: 9pt; }", "table { font-size: 8pt; }"), "WARN", "SMALL_TEXT", False),
    ("small-px", sub("table { font-size: 9pt; }", "table { font-size: 11px; }"), "WARN", "SMALL_TEXT", False),
    ("small-var", sub("table { font-size: 9pt; }", "table { font-size: var(--s); } :root { --s: 7pt; }"),
     "WARN", "SMALL_TEXT", False),
    ("low-contrast", sub("color: #4a5360", "color: #aaaaaa"), "WARN", "LOW_CONTRAST", False),
    ("no-caption", sub("<caption>Rows</caption>", ""), "WARN", "TABLE_NO_CAPTION", False),
    ("two-h1", sub("<h2>Section</h2>", "<h1>Again</h1>"), "WARN", "MULTIPLE_H1", False),
    ("no-main", CLEAN.replace("<main>", "<div>").replace("</main>", "</div>"), "WARN", "NO_MAIN", False),
    ("relative-link", sub('href="https://example.com/source"', 'href="annex/a.pdf"'), "WARN", "LINK_RELATIVE", False),
    ("shadow", css(".x { box-shadow: 0 2px 6px #999; }"), "WARN", "SHADOW", False),
    ("text-shadow", css(".x { text-shadow: 1px 1px #999; }"), "WARN", "SHADOW", False),
    ("radius", css(".x { border-radius: 6px; }"), "WARN", "ROUNDED_CORNERS", False),
]

# Codes that no planted document can reach: the parser safety net and the selftest's own summary code.
UNREACHABLE = {"HTML_PARSE", "SELFTEST"}


def codes(results, level):
    return {c for lv, c, _ in results if lv == level}


def test_clean_document_has_no_findings():
    res = ch.check_source(CLEAN)
    assert [r for r in res if r[0] != "PASS"] == []
    assert ("PASS", "HTML_OK") in {(r[0], r[1]) for r in res}


def test_clean_document_passes_filled_mode():
    assert codes(ch.check_source(CLEAN, filled=True), "FAIL") == set()


@pytest.mark.parametrize("doc,level,code,filled", [c[1:] for c in CASES], ids=[c[0] for c in CASES])
def test_planted_defect_is_caught(doc, level, code, filled):
    res = ch.check_source(doc, filled=filled)
    assert code in codes(res, level), res
    if level == "FAIL":
        assert ("PASS", "HTML_OK") not in {(r[0], r[1]) for r in res}


def test_placeholder_allowed_in_unfilled_template():
    doc = sub("<td>Example row</td>", "<td>{{supplier_name}}</td>")
    assert codes(ch.check_source(doc), "FAIL") == set()


def test_placeholder_in_css_is_not_read_as_a_font():
    doc = sub("Arial, sans-serif", "{{brand_font_stack}}")
    res = ch.check_source(doc)
    assert "FONT_NOT_IN_STACK" not in codes(res, "FAIL")


def test_https_anchor_fragment_and_data_uri_are_allowed():
    doc = sub("<h2>Section</h2>", '<h2 id="s">Section</h2><p><a href="#s">back</a></p>')
    assert codes(ch.check_source(doc), "FAIL") == set()


def test_every_code_in_the_script_has_a_case():
    src = (SCRIPTS / "check_html.py").read_text(encoding="utf-8")
    in_script = set(re.findall(r'"(?:FAIL|WARN)",\s*"([A-Z0-9_]+)"', src)) - UNREACHABLE
    tested = {c[3] for c in CASES}
    assert in_script - tested == set(), "codes without a must-fail test"
    assert tested - in_script == set(), "tests name codes the script no longer has"


def test_contrast_helpers():
    assert ch.parse_color("#fff") == (255, 255, 255)
    assert ch.parse_color("#1f3a5f") == (31, 58, 95)
    assert round(ch.contrast_ratio((0, 0, 0), (255, 255, 255)), 1) == 21.0
    assert ch.contrast_ratio((170, 170, 170), (255, 255, 255)) < 4.5


@pytest.mark.parametrize("url,kind", [
    ("https://example.com/a", "https"), ("http://example.com/a", "external"), ("#top", "fragment"),
    ("data:image/png;base64,AA", "data"), ("javascript:x()", "js"), ("a/b.pdf", "relative"),
])
def test_classify_url(url, kind):
    assert ch.classify_url(url) == kind


# --- repository files -----------------------------------------------------------

def html_files(folder):
    return sorted(p for p in folder.rglob("*.html"))


TEMPLATE_FILES = html_files(TEMPLATES)
EXAMPLE_FILES = html_files(EXAMPLES)


def test_repo_has_templates_and_examples():
    assert len(TEMPLATE_FILES) == 7
    assert len(EXAMPLE_FILES) == 7


@pytest.mark.parametrize("path", TEMPLATE_FILES, ids=[p.relative_to(TEMPLATES).as_posix() for p in TEMPLATE_FILES])
def test_template_is_clean(path):
    res = ch.check_source(path.read_text(encoding="utf-8"))
    assert [r for r in res if r[0] != "PASS"] == []


@pytest.mark.parametrize("path", EXAMPLE_FILES, ids=[p.name for p in EXAMPLE_FILES])
def test_filled_example_is_clean(path):
    res = ch.check_source(path.read_text(encoding="utf-8"), filled=True)
    assert [r for r in res if r[0] != "PASS"] == []


# --- command line ---------------------------------------------------------------

def run(*args):
    env = dict(os.environ, PYTHONUTF8="1")
    return subprocess.run([sys.executable, str(SCRIPTS / "check_html.py"), *args], capture_output=True,
                          text=True, encoding="utf-8", env=env)


def write(tmp_path, name, text):
    p = tmp_path / name
    p.write_bytes(text.encode("utf-8"))
    return str(p)


def test_cli_clean_exits_0(tmp_path):
    r = run(write(tmp_path, "ok.html", CLEAN))
    assert r.returncode == 0
    assert r.stdout.startswith("PASS HTML_OK")


def test_cli_fail_exits_1_and_names_the_file(tmp_path):
    p = write(tmp_path, "bad.html", sub("<main>", "<main><script>x()</script>"))
    r = run(p)
    assert r.returncode == 1
    line = next(ln for ln in r.stdout.splitlines() if ln.startswith("FAIL SCRIPT_TAG"))
    assert "bad.html: line" in line


def test_cli_warn_exit_0_unless_strict(tmp_path):
    p = write(tmp_path, "warn.html", sub("<caption>Rows</caption>", ""))
    assert run(p).returncode == 0
    assert run("--strict", p).returncode == 1


def test_cli_filled_flag(tmp_path):
    p = write(tmp_path, "ph.html", sub("<td>Example row</td>", "<td>{{x}}</td>"))
    assert run(p).returncode == 0
    assert run("--filled", p).returncode == 1


def test_cli_walks_folders(tmp_path):
    sub_dir = tmp_path / "a" / "b"
    sub_dir.mkdir(parents=True)
    write(sub_dir, "x.html", sub(' lang="en"', ""))
    r = run(str(tmp_path))
    assert r.returncode == 1
    assert "LANG_MISSING" in r.stdout


def test_cli_usage_and_io_errors(tmp_path):
    assert run().returncode == 2
    assert run(str(tmp_path / "missing.html")).returncode == 2
    assert run(str(tmp_path)).returncode == 2  # folder with no HTML files


def test_cli_help_and_selftest():
    h = run("--help")
    assert h.returncode == 0 and "--filled" in h.stdout and "--strict" in h.stdout
    s = run("--selftest")
    assert s.returncode == 0
    assert s.stdout.strip().splitlines()[-1].startswith("PASS SELFTEST")
    assert all(ln.split(" ", 1)[0] in ("PASS", "WARN", "FAIL") for ln in s.stdout.splitlines())
