"""Tests for render_template.py: every FAIL and WARN code has a planted defect that must be caught."""
import csv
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
import render_template as rt  # noqa: E402

TEMPLATES = ROOT / "templates"
EXAMPLES = ROOT / "examples" / "synthetic" / "templates"

TPL = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{{doc_ref}}</title>
<style>:root{--accent:{{brand_accent}};--font:{{brand_font_stack}}}
@page{size:A4;margin:20mm;@top-left{content:"Ref {{doc_ref}}"}}</style></head>
<body><!-- a note for template authors: {{not_a_field}} -->{{brand_logo}}<p>{{brand_organisation}}</p><h1>{{title}}</h1>
<p>{{facts.n_verified}} verified, {{facts.n_inferred}} inferred, {{facts.n_missing}} missing, {{facts.count}} in all.</p>
<table><tbody>
<!-- repeat: facts states=status max=4 optional=note -->
<tr><th scope="row">{{row_no}}</th><td>{{claim}}</td><td class="st-{{status_class}}">{{status}}</td>
<td>{{source_url_link}}</td><td>{{locator}}</td><td>{{last_verified}}</td><td>{{verified_by}}</td><td>{{note}}</td></tr>
<!-- /repeat -->
</tbody></table></body></html>
"""

BRAND = {"organisation_name": "Example Pallets Ltd", "accent_colour": "#1f3a5f",
         "font_stack": ["Segoe UI", "Arial", "sans-serif"]}


def fields(**changes):
    f = {"doc_ref": "REQ-0001", "title": "Evidence request"}
    f.update(changes)
    return {k: v for k, v in f.items() if v is not None}


def rows():
    return [
        {"claim": "Pallet ACME-001 is 1200 mm long", "status": "VERIFIED", "source_url": "https://example.com/spec?a=1&b=2",
         "locator": "Section 2", "last_verified": "2026-11-20", "verified_by": "A. Sample", "note": "read in full"},
        {"claim": "ACME-002 is probably heat treated", "status": "inferred", "source_url": "not recorded",
         "locator": "not recorded", "last_verified": "not checked", "verified_by": "not checked", "note": ""},
        {"claim": "Origin of ACME-003", "status": "MISSING", "source_url": "not recorded",
         "locator": "not recorded", "last_verified": "not checked", "verified_by": "not checked", "note": ""},
    ]


def do(f=None, r="default", brand=None, template=TPL, blocks=None, base_dir=None, **kw):
    bres = rt.Result()
    b = rt.brand_fields(BRAND if brand is None else brand, str(base_dir or SCRIPTS), bres)
    if blocks is None:
        blocks = {"facts": rows() if r == "default" else r}
    out, res = rt.render(template, fields() if f is None else f, blocks, b, **kw)
    return out, rt.Result(bres + res)


def codes(res, level="FAIL"):
    return {c for lv, c, _ in res if lv == level}


def with_row(i, **changes):
    rs = rows()
    rs[i].update(changes)
    return rs


# --- clean render and output ------------------------------------------------------

def test_clean_render():
    out, res = do()
    assert out is not None, res
    assert codes(res, "FAIL") == set() and codes(res, "WARN") == set()
    assert "{{" not in out
    assert "1 verified, 1 inferred, 1 missing, 3 in all." in out
    assert 'class="st-verified">VERIFIED' in out and 'class="st-inferred">INFERRED' in out
    assert '<a href="https://example.com/spec?a=1&amp;b=2">https://example.com/spec?a=1&amp;b=2</a>' in out
    assert "<td>not recorded</td>" in out          # a non-https source stays plain text
    assert '<th scope="row">3</th>' in out          # row_no
    assert "not_a_field" not in out and "note for template authors" not in out
    assert "--accent:#1f3a5f" in out and '--font:"Segoe UI", Arial, sans-serif' in out
    assert ch.check_source(out, filled=True)[-1][1] == "HTML_OK"


def test_html_in_values_is_escaped():
    out, _ = do(fields(title='<script>alert(1)</script> & "q"'))
    assert "<script>" not in out
    assert "&lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;q&quot;" in out


def test_html_in_row_cells_is_escaped():
    out, _ = do(r=with_row(0, claim="<b>bold</b>"))
    assert "<b>bold</b>" not in out and "&lt;b&gt;bold&lt;/b&gt;" in out


def test_value_inside_style_is_css_escaped():
    out, _ = do(fields(doc_ref='R"1</style><script>'))
    assert 'content:"Ref R\\22 1\\3c /style\\3e \\3c script\\3e "' in out
    assert "<title>R&quot;1&lt;/style&gt;&lt;script&gt;</title>" in out
    assert out.count("</style>") == 1


def test_link_only_for_clean_https():
    assert rt.link_html("https://example.com/a") == '<a href="https://example.com/a">https://example.com/a</a>'
    assert rt.link_html('https://example.com/a" onclick="x') == "https://example.com/a&quot; onclick=&quot;x"
    assert rt.link_html("http://example.com/a") == "http://example.com/a"


def test_optional_column_may_be_empty_and_others_may_not():
    out, _ = do()
    assert out is not None  # rows 2 and 3 have an empty note
    _, res = do(r=with_row(1, locator=""))
    assert "EMPTY_VALUE" in codes(res)


def test_yaml_lists_print_joined():
    assert rt.to_text(["ACME-1", "ACME-2"]) == "ACME-1, ACME-2"


def test_allow_empty_renders_zero_rows():
    out, res = do(r=[], allow_empty=True)
    assert out is not None, res
    assert "0 verified, 0 inferred, 0 missing, 0 in all." in out
    assert "<tr>" not in out


def test_unknown_column_is_warn_with_allow_extra_columns():
    rs = rows()
    for r in rs:
        r["excerpt"] = "x"
    out, res = do(r=rs, allow_extra_columns=True)
    assert out is not None and "UNKNOWN_COLUMN" in codes(res, "WARN")


# --- planted defects: render() ---------------------------------------------------

RENDER_CASES = [
    ("unfilled", lambda: do(fields(title=None)), "UNFILLED"),
    ("unfilled-row-column", lambda: do(r=[{k: v for k, v in r.items() if k != "locator"} for r in rows()]), "UNFILLED"),
    ("unknown-field", lambda: do(fields(titel="typo")), "UNKNOWN_FIELD"),
    ("tbd", lambda: do(fields(title="TBD")), "PLACEHOLDER_VALUE"),
    ("italian-placeholder", lambda: do(fields(title="da definire")), "PLACEHOLDER_VALUE"),
    ("dash", lambda: do(fields(title="-")), "PLACEHOLDER_VALUE"),
    ("todo-in-cell", lambda: do(r=with_row(1, claim="TODO")), "PLACEHOLDER_VALUE"),
    ("blank", lambda: do(fields(title="   ")), "EMPTY_VALUE"),
    ("blank-cell", lambda: do(r=with_row(2, claim="")), "EMPTY_VALUE"),
    ("braces-in-value", lambda: do(fields(title="Request {{x}}")), "PLACEHOLDER_IN_VALUE"),
    ("bad-placeholder", lambda: do(template=TPL.replace("{{title}}", "{{ title name }}")), "BAD_PLACEHOLDER"),
    ("unclosed-block", lambda: do(template=TPL.replace("<!-- /repeat -->", "")), "BAD_BLOCK"),
    ("stray-close", lambda: do(template=TPL + "<!-- /repeat -->"), "BAD_BLOCK"),
    ("nested-block", lambda: do(template=TPL.replace("<!-- /repeat -->", "<!-- repeat: inner --><!-- /repeat --><!-- /repeat -->")),
     "BAD_BLOCK"),
    ("unknown-attribute", lambda: do(template=TPL.replace("max=4", "max=4 sort=claim")), "BAD_BLOCK"),
    ("max-not-a-number", lambda: do(template=TPL.replace("max=4", "max=many")), "BAD_BLOCK"),
    ("bad-state", lambda: do(r=with_row(1, status="PROBABLY")), "BAD_STATE"),
    ("state-column-missing", lambda: do(template=TPL.replace("states=status", "states=state")), "BAD_STATE"),
    ("verified-no-source", lambda: do(r=with_row(0, source_url="none recorded")), "VERIFIED_INCOMPLETE"),
    ("verified-http-source", lambda: do(r=with_row(0, source_url="http://example.com/spec")), "VERIFIED_INCOMPLETE"),
    ("verified-bad-date", lambda: do(r=with_row(0, last_verified="20/11/2026")), "VERIFIED_INCOMPLETE"),
    ("verified-no-checker", lambda: do(r=with_row(0, verified_by="not verified")), "VERIFIED_INCOMPLETE"),
    ("too-many-rows", lambda: do(r=rows() * 2), "TOO_MANY_ROWS"),
    ("unknown-column", lambda: do(r=[dict(r, extra="x") for r in rows()]), "UNKNOWN_COLUMN"),
    ("empty-block", lambda: do(r=[]), "EMPTY_BLOCK"),
    ("missing-rows", lambda: do(blocks={}), "MISSING_ROWS"),
    ("unknown-block", lambda: do(blocks={"facts": rows(), "other": rows()}), "UNKNOWN_BLOCK"),
    ("reserved-brand-field", lambda: do(fields(brand_organisation="X")), "RESERVED_FIELD"),
    ("reserved-row-no", lambda: do(fields(row_no="1")), "RESERVED_FIELD"),
    ("reserved-derived-column", lambda: do(r=[dict(r, row_no="9") for r in rows()],
                                           template=TPL.replace("<td>{{note}}", "<td>{{note}}{{row_no}}")), "RESERVED_FIELD"),
]


@pytest.mark.parametrize("make,code", [c[1:] for c in RENDER_CASES], ids=[c[0] for c in RENDER_CASES])
def test_render_defect_is_caught(make, code):
    out, res = make()
    assert code in codes(res), res
    assert out is None


# --- brand -------------------------------------------------------------------------

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 32
SVG_OK = b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="10" height="10"/></svg>'


def logo(tmp_path, name, data):
    (tmp_path / name).write_bytes(data)
    return dict(BRAND, logo_path=name)


BRAND_CASES = [
    ("unknown-key", lambda t: dict(BRAND, colour="#000000"), "BRAND_UNKNOWN_KEY"),
    ("no-organisation", lambda t: dict(BRAND, organisation_name=""), "BRAND_ORGANISATION"),
    ("placeholder-organisation", lambda t: dict(BRAND, organisation_name="TBD"), "BRAND_ORGANISATION"),
    ("accent-name", lambda t: dict(BRAND, accent_colour="navy"), "BRAND_ACCENT"),
    ("accent-short-hex", lambda t: dict(BRAND, accent_colour="#123"), "BRAND_ACCENT"),
    ("accent-css-injection", lambda t: dict(BRAND, accent_colour="#1f3a5f;}body{x:y"), "BRAND_ACCENT"),
    ("pale-accent", lambda t: dict(BRAND, accent_colour="#9ab8d6"), "BRAND_CONTRAST"),
    ("web-font", lambda t: dict(BRAND, font_stack=["Inter", "sans-serif"]), "BRAND_FONT"),
    ("no-fonts", lambda t: dict(BRAND, font_stack=[]), "BRAND_FONT"),
    ("logo-missing", lambda t: dict(BRAND, logo_path="no-such-logo.svg"), "BRAND_LOGO"),
    ("logo-gif", lambda t: logo(t, "logo.gif", b"GIF89a"), "BRAND_LOGO"),
    ("logo-too-big", lambda t: logo(t, "big.png", PNG + b"\0" * rt.LOGO_MAX_BYTES), "BRAND_LOGO"),
    ("logo-wrong-content", lambda t: logo(t, "fake.png", SVG_OK), "BRAND_LOGO"),
    ("svg-script", lambda t: logo(t, "s.svg", b"<svg><script>alert(1)</script></svg>"), "BRAND_LOGO"),
    ("svg-onload", lambda t: logo(t, "o.svg", b'<svg onload="x()"></svg>'), "BRAND_LOGO"),
    ("svg-external-image", lambda t: logo(t, "e.svg", b'<svg><image href="https://example.com/a.png"/></svg>'), "BRAND_LOGO"),
    ("svg-css-url", lambda t: logo(t, "u.svg", b"<svg><style>rect{fill:url(https://example.com/p)}</style></svg>"), "BRAND_LOGO"),
    ("svg-foreign-object", lambda t: logo(t, "f.svg", b"<svg><foreignObject></foreignObject></svg>"), "BRAND_LOGO"),
]


@pytest.mark.parametrize("make,code", [c[1:] for c in BRAND_CASES], ids=[c[0] for c in BRAND_CASES])
def test_brand_defect_is_caught(tmp_path, make, code):
    res = rt.Result()
    rt.brand_fields(make(tmp_path), str(tmp_path), res)
    assert code in codes(res), res


def test_brand_font_without_generic_family_warns():
    res = rt.Result()
    rt.brand_fields(dict(BRAND, font_stack=["Segoe UI", "Arial"]), str(SCRIPTS), res)
    assert codes(res) == set() and "BRAND_FONT_GENERIC" in codes(res, "WARN")


@pytest.mark.parametrize("name,data,mime", [("logo.svg", SVG_OK, "image/svg+xml"), ("logo.png", PNG, "image/png"),
                                             ("logo.jpg", b"\xff\xd8\xff" + b"\0" * 16, "image/jpeg")])
def test_logo_is_embedded_as_data_uri(tmp_path, name, data, mime):
    out, res = do(brand=logo(tmp_path, name, data), base_dir=tmp_path)
    assert out is not None, res
    assert '<img class="logo" src="data:%s;base64,' % mime in out
    assert 'alt="Logo of Example Pallets Ltd"' in out
    assert ch.check_source(out, filled=True)[-1][1] == "HTML_OK"


def test_load_brand_syntax_error(tmp_path):
    p = tmp_path / "brand.yaml"
    p.write_text("organisation_name: Example Pallets Ltd\n  bad indent: x\n", encoding="utf-8")
    res = rt.Result()
    rt.load_brand(str(p), res)
    assert "BRAND_SYNTAX" in codes(res)


def test_shipped_example_brand_is_valid_and_default_warns():
    res = rt.Result()
    f = rt.load_brand(rt.DEFAULT_BRAND, res, default_used=True)
    assert codes(res) == set()
    assert "BRAND_DEFAULT" in codes(res, "WARN")
    assert f["brand_accent"] == "#1f3a5f"


# --- command line ------------------------------------------------------------------

def cli(*args):
    env = dict(os.environ, PYTHONUTF8="1")
    return subprocess.run([sys.executable, str(SCRIPTS / "render_template.py"), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8", env=env)


def lines(r, level):
    return {ln.split(" ")[1] for ln in r.stdout.splitlines() if ln.startswith(level + " ")}


DOC_TPL = ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{{doc_ref}}</title></head>'
           "<body><main><h1>{{title}}</h1></main></body></html>\n")
FACTS_CSV = "claim,status,source_url,locator,last_verified,verified_by,note\n" + \
            "Pallet ACME-001 is 1200 mm long,VERIFIED,https://example.com/spec,Section 2,2026-11-20,A. Sample,read\n"


@pytest.fixture
def files(tmp_path):
    def put(name, text):
        p = tmp_path / name
        p.write_bytes(text.encode("utf-8"))
        return p
    brand = put("brand.yaml", "organisation_name: Example Pallets Ltd\naccent_colour: '#1f3a5f'\n"
                              "font_stack:\n  - Arial\n  - sans-serif\n")
    return {"put": put, "dir": tmp_path, "brand": brand, "doc": put("doc.html", DOC_TPL), "tpl": put("tpl.html", TPL),
            "yaml": put("f.yaml", "doc_ref: REQ-0001\ntitle: Evidence request\n"), "facts": put("facts.csv", FACTS_CSV)}


def test_cli_yaml_writes_output(files):
    out = files["dir"] / "out.html"
    r = cli(files["tpl"], "--yaml", files["yaml"], "--rows", "facts=%s" % files["facts"], "--brand", files["brand"], "--out", out)
    assert r.returncode == 0, r.stdout + r.stderr
    assert {"RENDERED", "WRITTEN"} <= lines(r, "PASS")
    assert out.read_bytes().count(b"\r\n") == 0
    assert "1 verified, 0 inferred, 0 missing, 1 in all." in out.read_text(encoding="utf-8")


def test_cli_dry_run_writes_nothing(files):
    r = cli(files["doc"], "--yaml", files["yaml"], "--brand", files["brand"])
    assert r.returncode == 0 and "DRY_RUN" in lines(r, "PASS")
    assert sorted(p.name for p in files["dir"].iterdir() if p.suffix == ".html") == ["doc.html", "tpl.html"]


def test_cli_csv_row(files):
    data = files["put"]("docs.csv", "doc_ref,title\nREQ-0001,First\nREQ-0002,Second\n")
    out = files["dir"] / "o.html"
    r = cli(files["doc"], "--csv", data, "--row", "2", "--brand", files["brand"], "--out", out)
    assert r.returncode == 0, r.stdout
    assert "<h1>Second</h1>" in out.read_text(encoding="utf-8")


def test_cli_default_brand_warns_and_strict_fails(files):
    r = cli(files["doc"], "--yaml", files["yaml"])
    assert r.returncode == 0 and "BRAND_DEFAULT" in lines(r, "WARN")
    assert cli(files["doc"], "--yaml", files["yaml"], "--strict").returncode == 1


def test_cli_fail_writes_nothing(files):
    out = files["dir"] / "o.html"
    data = files["put"]("bad.yaml", "doc_ref: REQ-0001\ntitle: TBD\n")
    r = cli(files["doc"], "--yaml", data, "--brand", files["brand"], "--out", out)
    assert r.returncode == 1 and "PLACEHOLDER_VALUE" in lines(r, "FAIL")
    assert not out.exists()


CLI_CASES = [
    ("yaml-syntax", lambda f: ["--yaml", f["put"]("s.yaml", "doc_ref: REQ-0001\n  title: x\n")], "YAML_SYNTAX"),
    ("yaml-float", lambda f: ["--yaml", f["put"]("v.yaml", "doc_ref: REQ-0001\ntitle: 1.10\n")], "YAML_TYPE"),
    ("yaml-bool", lambda f: ["--yaml", f["put"]("b.yaml", "doc_ref: REQ-0001\ntitle: true\n")], "YAML_TYPE"),
    ("csv-two-rows-no-row", lambda f: ["--csv", f["put"]("c.csv", "doc_ref,title\nA-1,One\nA-2,Two\n")], "ROW_NOT_CHOSEN"),
    ("csv-row-out-of-range", lambda f: ["--csv", f["put"]("c.csv", "doc_ref,title\nA-1,One\n"), "--row", "3"], "ROW_NOT_CHOSEN"),
    ("csv-empty", lambda f: ["--csv", f["put"]("e.csv", "\n")], "EMPTY_CSV"),
    ("csv-bad-column", lambda f: ["--csv", f["put"]("c.csv", "doc ref,title\nA-1,One\n")], "BAD_COLUMN"),
    ("csv-dup-column", lambda f: ["--csv", f["put"]("c.csv", "doc_ref,title,title\nA-1,One,Two\n")], "DUP_COLUMN"),
    ("csv-extra-cells", lambda f: ["--csv", f["put"]("c.csv", "doc_ref,title\nA-1,One,Two\n")], "BAD_ROW"),
    ("output-exists", lambda f: ["--yaml", f["yaml"], "--out", f["put"]("exists.html", "x")], "OUTPUT_EXISTS"),
    ("rows-for-missing-block", lambda f: ["--yaml", f["yaml"], "--rows", "facts=%s" % f["facts"]], "UNKNOWN_BLOCK"),
    ("brand-file-syntax", lambda f: ["--yaml", f["yaml"], "--brand", f["put"]("bb.yaml", "a: b\n  c: d\n")], "BRAND_SYNTAX"),
]


@pytest.mark.parametrize("make,code", [c[1:] for c in CLI_CASES], ids=[c[0] for c in CLI_CASES])
def test_cli_defect_is_caught(files, make, code):
    args = make(files)
    if "--brand" not in args:
        args += ["--brand", files["brand"]]
    r = cli(files["doc"], *args)
    assert r.returncode == 1, r.stdout + r.stderr
    assert code in lines(r, "FAIL"), r.stdout


def test_cli_missing_rows_for_block(files):
    r = cli(files["tpl"], "--yaml", files["yaml"], "--brand", files["brand"])
    assert r.returncode == 1 and "MISSING_ROWS" in lines(r, "FAIL")


def test_cli_usage_errors(files):
    assert cli().returncode == 2
    assert cli(files["dir"] / "missing.html", "--yaml", files["yaml"]).returncode == 2
    assert cli(files["doc"], "--yaml", files["yaml"], "--row", "1").returncode == 2  # --row needs --csv
    assert cli(files["tpl"], "--yaml", files["yaml"], "--rows", "facts").returncode == 2
    assert cli(files["doc"], "--yaml", files["dir"] / "missing.yaml").returncode == 2


def test_cli_help_and_selftest():
    h = cli("--help")
    assert h.returncode == 0
    for flag in ("--yaml", "--csv", "--row", "--rows", "--brand", "--out", "--force", "--allow-extra-columns",
                 "--allow-empty", "--strict", "--selftest"):
        assert flag in h.stdout
    s = cli("--selftest")
    assert s.returncode == 0
    assert s.stdout.strip().splitlines()[-1].startswith("PASS SELFTEST")


# --- every code has a case -----------------------------------------------------

def test_every_code_in_the_script_has_a_case():
    src = (SCRIPTS / "render_template.py").read_text(encoding="utf-8")
    in_script = set(re.findall(r'"(?:FAIL|WARN)",\s*"([A-Z0-9_]+)"', src)) - {"SELFTEST", "WARN", "FAIL", "PASS"}
    tested = {c[-1] for c in RENDER_CASES + BRAND_CASES + CLI_CASES}
    tested |= {"BRAND_FONT_GENERIC", "BRAND_DEFAULT", "MISSING_ROWS", "BRAND_SYNTAX", "EMPTY_VALUE"}  # tested above
    assert in_script - tested == set(), "codes without a must-fail test"


# --- repository templates and examples -----------------------------------------

EXPECTED_TEMPLATES = {"supplier-evidence-request.html", "technical-file-index.html", "open-items-report.html",
                      "counterparty-dossier-index.html", "sources-register.html", "daily-report.html",
                      "it/supplier-evidence-request.html"}


def test_template_set_has_no_declarations_or_certificates():
    found = {p.relative_to(TEMPLATES).as_posix() for p in TEMPLATES.rglob("*.html")}
    assert found == EXPECTED_TEMPLATES


def read(p):
    return Path(p).read_text(encoding="utf-8")


def test_base_block_is_identical_in_every_template():
    blocks = {}
    for name in EXPECTED_TEMPLATES:
        m = re.search(r"/\* BASE:START.*?/\* BASE:END \*/", read(TEMPLATES / name), re.S)
        assert m, name
        blocks[name] = m.group(0)
    assert len(set(blocks.values())) == 1


def test_italian_template_has_the_same_fields_and_blocks():
    en, it = read(TEMPLATES / "supplier-evidence-request.html"), read(TEMPLATES / "it" / "supplier-evidence-request.html")
    assert set(rt.placeholder_names(en)) == set(rt.placeholder_names(it))
    assert re.findall(r"<!-- repeat:[^>]*-->", en) == re.findall(r"<!-- repeat:[^>]*-->", it)
    assert '<html lang="it">' in it and '<html lang="en">' in en


def example_rows():
    with open(EXAMPLES / "examples.csv", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def render_args(r, out):
    args = [ROOT / r["template"], "--yaml", EXAMPLES / r["data"], "--brand", EXAMPLES / r["brand"], "--out", out]
    for spec in r["rows"].split():
        name, path = spec.split("=", 1)
        args += ["--rows", "%s=%s" % (name, EXAMPLES / path)]
    return args + r["options"].split()


@pytest.mark.parametrize("r", example_rows(), ids=[r["output"] for r in example_rows()])
def test_stored_example_matches_a_fresh_render(tmp_path, r):
    out = tmp_path / r["output"]
    res = cli(*render_args(r, out))
    assert res.returncode == 0, res.stdout + res.stderr
    assert read(out) == read(EXAMPLES / r["output"]), "re-render the example: the template or data changed"


def test_every_template_has_an_example():
    used = {r["template"] for r in example_rows()}
    assert used == {"templates/" + n for n in EXPECTED_TEMPLATES}


def test_open_items_template_accepts_the_skill_example_file(tmp_path):
    items = ROOT / "core" / "skills" / "open-items" / "examples" / "items.csv"
    if not items.exists():
        pytest.skip("open-items example not present")
    r = cli(TEMPLATES / "open-items-report.html", "--yaml", EXAMPLES / "open-items-report.yaml",
            "--rows", "items=%s" % items, "--brand", EXAMPLES / "brand.synthetic.yaml")
    assert r.returncode == 0, r.stdout


def test_sources_register_accepts_the_facts_sample(tmp_path):
    facts = ROOT / "examples" / "synthetic" / "facts.sample.csv"
    if not facts.exists():
        pytest.skip("facts sample not present")
    base = ["--yaml", EXAMPLES / "sources-register.yaml", "--rows", "facts=%s" % facts,
            "--brand", EXAMPLES / "brand.synthetic.yaml"]
    assert cli(TEMPLATES / "sources-register.html", *base, "--allow-extra-columns").returncode == 0
    strict = cli(TEMPLATES / "sources-register.html", *base)
    assert strict.returncode == 1 and "UNKNOWN_COLUMN" in lines(strict, "FAIL")
