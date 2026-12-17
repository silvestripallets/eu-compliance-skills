"""Tests for core/scripts/draft_gate.py. All data is fictional."""
import csv
import hashlib
import io
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "core", "scripts")
sys.path.insert(0, SCRIPTS)

import draft_gate as dg  # noqa: E402
import facts_check as fc  # noqa: E402

SCRIPT = os.path.join(SCRIPTS, "draft_gate.py")
EXAMPLES = os.path.join(ROOT, "examples", "synthetic")
TODAY = "2026-06-01"

CLEAN = """\
From: sender@example.com
To: buyer@example.org
Cc: colleague@example.com
Subject: Product data for pallet ACME-001

Dear Buyer,

Pallet ACME-001 is compliant with Example Specification ES-1 [fact:SPEC-1].
The drawing is attached.
Attached: drawing.pdf

Kind regards,
Example Pallets Ltd
"""

GATE_YAML = """\
deny_recipients:
  - internal@example.com
allow_recipient_domains:
  - example.com
  - example.org
"""


def write_raw(path, text):
    """Write text byte-for-byte (no newline translation); works on Python 3.9."""
    with open(str(path), "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def fact_row(rid, **over):
    ex = "Pallet ACME-001 meets Example Specification ES-1."
    row = {"id": rid, "claim": "ACME-001 meets ES-1", "status": "VERIFIED", "source_url": "https://example.com/es-1",
           "locator": "Clause 4", "excerpt": ex, "excerpt_sha256": hashlib.sha256(ex.encode()).hexdigest(),
           "last_verified": "2026-05-15", "verified_by": "Jane Example", "volatile": "no", "publishable": "yes"}
    row.update(over)
    return row


FACT_ROWS = [
    fact_row("SPEC-1"),
    fact_row("SPEC-OLD", last_verified="2025-01-01"),
    fact_row("SPEC-VOL", volatile="yes", last_verified="2026-03-01"),          # 92 days, volatile -> expired
    fact_row("SPEC-INF", status="INFERRED", verified_by="", publishable="no"),
    fact_row("SPEC-MISS", status="MISSING", claim="", publishable="no"),
    fact_row("SPEC-BOT", verified_by="Claude"),
    fact_row("SPEC-HTTP", source_url="http://example.com/es-1"),
    fact_row("SPEC-HASH", excerpt_sha256="0" * 64),
    fact_row("SPEC-INT", publishable="no"),
]


@pytest.fixture
def env(tmp_path):
    """A working directory with a config, a facts file and an attachments folder."""
    facts = tmp_path / "facts.csv"
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(fc.FIELDS)
    for r in FACT_ROWS:
        w.writerow([r[c] for c in fc.FIELDS])
    write_raw(facts, buf.getvalue())
    cfg = tmp_path / "gate.yaml"
    cfg.write_text(GATE_YAML, encoding="utf-8")
    att = tmp_path / "attachments"
    att.mkdir()
    (att / "drawing.pdf").write_bytes(b"%PDF-1.4 synthetic")
    (att / "drawing_Rev01.pdf").write_bytes(b"%PDF-1.4 synthetic")
    (att / "notes.draft.txt").write_bytes(b"x")

    class Env:
        pass

    e = Env()
    e.dir = tmp_path
    e.facts, e.cfg, e.att = str(facts), str(cfg), str(att)

    def run(text, *extra, name="draft.txt", capsys=None, facts=True, att=True, cfg=True):
        d = tmp_path / name
        write_raw(d, text)
        argv = [str(d), "--today", TODAY]
        if cfg:
            argv += ["--config", e.cfg]
        if facts:
            argv += ["--facts", e.facts]
        if att:
            argv += ["--attachments", e.att]
        argv += list(extra)
        code = dg.main(argv)
        return code, capsys.readouterr().out if capsys else ""

    e.run = run
    return e


def sub(old, new, text=CLEAN):
    assert old in text, old
    return text.replace(old, new)


# ------------------------------------------------------------- the clean draft
def test_clean_draft_passes(env, capsys):
    code, out = env.run(CLEAN, capsys=capsys)
    assert code == 0, out
    assert out.strip().splitlines()[-1].startswith("PASS GATE_SUMMARY")
    assert not [ln for ln in out.splitlines() if ln.startswith(("FAIL", "WARN"))]


def test_example_good_draft_passes_and_bad_draft_fails():
    base = [sys.executable, SCRIPT]
    common = ["--config", os.path.join(EXAMPLES, "gate.yaml"), "--facts", os.path.join(EXAMPLES, "facts.sample.csv"),
              "--today", "2026-12-12"]
    good = subprocess.run(base + [os.path.join(EXAMPLES, "draft.good.txt")] + common, capture_output=True, text=True, encoding="utf-8")
    assert good.returncode == 0, good.stdout
    bad = subprocess.run(base + [os.path.join(EXAMPLES, "draft.bad.txt")] + common, capture_output=True, text=True, encoding="utf-8")
    assert bad.returncode == 1
    for code in ("GATE_PROMISE", "GATE_PLACEHOLDER", "GATE_VERSION", "GATE_RECIPIENT_DENIED", "GATE_DOMAIN_NOT_ALLOWED",
                 "GATE_COMPLIANCE_NO_FACT", "GATE_COMPLIANCE_FACT_INVALID", "GATE_ATTACH_UNVERIFIED"):
        assert "FAIL " + code in bad.stdout, code


# ------------------------------------------------- must fail: one per check
def mut(old, new):
    return lambda: sub(old, new)


DEFECTS = [
    # promises (English)
    ("EN will send", mut("The drawing is attached.", "We will send the drawing."), "GATE_PROMISE"),
    ("EN will be sent", mut("The drawing is attached.", "It will be sent tomorrow."), "GATE_PROMISE"),
    ("EN in preparation", mut("The drawing is attached.", "The drawing is in preparation."), "GATE_PROMISE"),
    ("EN soon", mut("The drawing is attached.", "More follows soon."), "GATE_PROMISE"),
    ("EN as soon as", mut("The drawing is attached.", "We reply as soon as we can."), "GATE_PROMISE"),
    ("EN curly apostrophe", mut("The drawing is attached.", "We’ll send the drawing."), "GATE_PROMISE"),
    ("EN shortly", mut("The drawing is attached.", "We will revert shortly."), "GATE_PROMISE"),
    ("EN phrase wrapped over lines", mut("The drawing is attached.", "We will\nsend the drawing."), "GATE_PROMISE"),
    # promises (Italian, German, French, Spanish)
    ("IT stiamo preparando", mut("The drawing is attached.", "Stiamo preparando il disegno."), "GATE_PROMISE"),
    ("IT appena pronto", mut("The drawing is attached.", "Arriva appena pronto."), "GATE_PROMISE"),
    ("IT vi invieremo", mut("The drawing is attached.", "Vi invieremo il disegno."), "GATE_PROMISE"),
    ("IT a breve", mut("The drawing is attached.", "Il disegno arriva a breve."), "GATE_PROMISE"),
    ("IT in preparazione", mut("The drawing is attached.", "Il documento e' in preparazione."), "GATE_PROMISE"),
    ("DE in Kuerze (umlaut)", mut("The drawing is attached.", "Die Zeichnung folgt in Kürze."), "GATE_PROMISE"),
    ("FR bientot", mut("The drawing is attached.", "Le dessin suit bientôt."), "GATE_PROMISE"),
    ("ES proximamente", mut("The drawing is attached.", "Llegará próximamente."), "GATE_PROMISE"),
    # placeholders
    ("placeholder [MISSING]", mut("Dear Buyer,", "Dear [MISSING],"), "GATE_PLACEHOLDER"),
    ("placeholder [missing] lowercase", mut("Dear Buyer,", "Dear [missing],"), "GATE_PLACEHOLDER"),
    ("placeholder TODO", mut("Dear Buyer,", "Dear Buyer, TODO check"), "GATE_PLACEHOLDER"),
    ("placeholder {{name}}", mut("Dear Buyer,", "Dear {{buyer_name}},"), "GATE_PLACEHOLDER"),
    ("placeholder XXX", mut("Dear Buyer,", "Dear XXX,"), "GATE_PLACEHOLDER"),
    ("placeholder TBD", mut("Dear Buyer,", "Dear Buyer, price TBD"), "GATE_PLACEHOLDER"),
    ("placeholder in subject", mut("Product data for", "[MISSING] Product data for"), "GATE_PLACEHOLDER"),
    # banned version words
    ("version Rev.", mut("Product data for", "Rev. 1 Product data for"), "GATE_VERSION"),
    ("version Revision 01", mut("Kind regards,", "Revision 01\nKind regards,"), "GATE_VERSION"),
    ("version Revisione", mut("Kind regards,", "Revisione 2\nKind regards,"), "GATE_VERSION"),
    ("version Rev01 glued", mut("Kind regards,", "Rev01\nKind regards,"), "GATE_VERSION"),
    ("version supersedes", mut("Kind regards,", "This supersedes the earlier text.\nKind regards,"), "GATE_VERSION"),
    ("attachment name with Rev", mut("Attached: drawing.pdf", "Attached: drawing_Rev01.pdf"), "GATE_VERSION"),
    # recipients
    ("deny list in To", mut("To: buyer@example.org", "To: internal@example.com"), "GATE_RECIPIENT_DENIED"),
    ("deny list in Cc", mut("Cc: colleague@example.com", "Cc: internal@example.com"), "GATE_RECIPIENT_DENIED"),
    ("deny list in Bcc", mut("Cc: colleague@example.com", "Bcc: internal@example.com"), "GATE_RECIPIENT_DENIED"),
    ("deny list, display-name form", mut("Cc: colleague@example.com", 'Cc: "Info Desk" <INTERNAL@example.com>'), "GATE_RECIPIENT_DENIED"),
    ("domain not allowed in To", mut("To: buyer@example.org", "To: buyer@example.net"), "GATE_DOMAIN_NOT_ALLOWED"),
    ("domain not allowed in Bcc", mut("Cc: colleague@example.com", "Bcc: x@example.net"), "GATE_DOMAIN_NOT_ALLOWED"),
    ("lookalike domain not allowed", mut("To: buyer@example.org", "To: buyer@bad" "example.org"), "GATE_DOMAIN_NOT_ALLOWED"),
    ("recipient is a bare name", mut("To: buyer@example.org", "To: John Buyer"), "GATE_RECIPIENT_UNRESOLVED"),
    ("no To header", mut("To: buyer@example.org\n", ""), "GATE_NO_RECIPIENT"),
    ("no headers at all", lambda: CLEAN.split("\n\n", 1)[1], "GATE_NO_RECIPIENT"),
    ("deny list after a semicolon", mut("Cc: colleague@example.com", "Cc: colleague@example.com; internal@example.com"), "GATE_RECIPIENT_DENIED"),
    ("deny list after trailing comma", mut("Cc: colleague@example.com", "Cc: colleague@example.com, internal@example.com,"), "GATE_RECIPIENT_DENIED"),
    ("deny list with a comment in parentheses", mut("Cc: colleague@example.com", "Cc: internal@example.com (a, b)"), "GATE_RECIPIENT_DENIED"),
    ("deny list in angle brackets with a comma in the name", mut("Cc: colleague@example.com", 'Cc: "Desk, Info" <internal@example.com>'), "GATE_RECIPIENT_DENIED"),
    ("two addresses separated by a space only", mut("Cc: colleague@example.com", "Cc: colleague@example.com internal@example.com"), "GATE_RECIPIENT_DENIED"),
    ("domain not allowed after semicolon", mut("Cc: colleague@example.com", "Cc: colleague@example.com; x@example.net"), "GATE_DOMAIN_NOT_ALLOWED"),
    ("unresolved name next to a good address", mut("Cc: colleague@example.com", "Cc: colleague@example.com; John Buyer"), "GATE_RECIPIENT_UNRESOLVED"),
    ("unbalanced quote in a recipient header", mut("Cc: colleague@example.com", 'Cc: "colleague@example.com'), "GATE_RECIPIENT_UNRESOLVED"),
    ("unbalanced angle bracket", mut("Cc: colleague@example.com", "Cc: <colleague@example.com"), "GATE_RECIPIENT_UNRESOLVED"),
    ("mixed markers: unknown then good", mut("[fact:SPEC-1]", "[fact:NOPE] [fact:SPEC-1]"), "GATE_COMPLIANCE_FACT_INVALID"),
    ("mixed markers: good then unknown", mut("[fact:SPEC-1]", "[fact:SPEC-1] [fact:NOPE]"), "GATE_COMPLIANCE_FACT_INVALID"),
    ("mixed markers: good then expired", mut("[fact:SPEC-1]", "[fact:SPEC-1] [fact:SPEC-OLD]"), "GATE_COMPLIANCE_FACT_INVALID"),
    ("second compliance word has no marker after it",
     mut("Specification ES-1 [fact:SPEC-1].", "Specification ES-1 [fact:SPEC-1] and conforme."), "GATE_COMPLIANCE_NO_FACT"),
    # compliance words need a citable fact
    ("compliant without fact", mut(" [fact:SPEC-1]", ""), "GATE_COMPLIANCE_NO_FACT"),
    ("conforme without fact", mut("The drawing is attached.", "Il prodotto e' conforme."), "GATE_COMPLIANCE_NO_FACT"),
    ("in conformity without fact", mut("The drawing is attached.", "It is in conformity with the file."), "GATE_COMPLIANCE_NO_FACT"),
    ("fact marker in the NEXT sentence does not count",
     mut("Specification ES-1 [fact:SPEC-1].", "Specification ES-1. It is documented [fact:SPEC-1]."), "GATE_COMPLIANCE_NO_FACT"),
    ("fact marker BEFORE the word does not count",
     mut("Pallet ACME-001 is compliant with Example Specification ES-1 [fact:SPEC-1].",
         "[fact:SPEC-1] Pallet ACME-001 is compliant with Example Specification ES-1."), "GATE_COMPLIANCE_NO_FACT"),
    ("fact id unknown", mut("[fact:SPEC-1]", "[fact:NOPE]"), "GATE_COMPLIANCE_FACT_INVALID"),
    ("fact expired", mut("[fact:SPEC-1]", "[fact:SPEC-OLD]"), "GATE_COMPLIANCE_FACT_INVALID"),
    ("fact volatile and expired", mut("[fact:SPEC-1]", "[fact:SPEC-VOL]"), "GATE_COMPLIANCE_FACT_INVALID"),
    ("fact INFERRED", mut("[fact:SPEC-1]", "[fact:SPEC-INF]"), "GATE_COMPLIANCE_FACT_INVALID"),
    ("fact MISSING", mut("[fact:SPEC-1]", "[fact:SPEC-MISS]"), "GATE_COMPLIANCE_FACT_INVALID"),
    ("fact verified by a bot", mut("[fact:SPEC-1]", "[fact:SPEC-BOT]"), "GATE_COMPLIANCE_FACT_INVALID"),
    ("fact with http source", mut("[fact:SPEC-1]", "[fact:SPEC-HTTP]"), "GATE_COMPLIANCE_FACT_INVALID"),
    ("fact with hash mismatch", mut("[fact:SPEC-1]", "[fact:SPEC-HASH]"), "GATE_COMPLIANCE_FACT_INVALID"),
    ("fact id case differs", mut("[fact:SPEC-1]", "[fact:spec-1]"), "GATE_COMPLIANCE_FACT_INVALID"),
    ("stray fact reference, unknown id", mut("Kind regards,", "See [fact:GHOST].\nKind regards,"), "GATE_FACT_REF"),
    ("stray fact reference, expired", mut("Kind regards,", "Material is documented [fact:SPEC-OLD].\nKind regards,"), "GATE_FACT_REF"),
    # attachments
    ("attachment missing from folder", mut("Attached: drawing.pdf", "Attached: drawing.pdf, sheet.pdf"), "GATE_ATTACH_MISSING"),
    ("Italian 'In allegato:' missing", mut("Attached: drawing.pdf", "In allegato: nonexistent.pdf"), "GATE_ATTACH_MISSING"),
    ("Italian Allegato: missing", mut("Attached: drawing.pdf", "Allegato: nonexistent.pdf"), "GATE_ATTACH_MISSING"),
    ("attachment path instead of name", mut("Attached: drawing.pdf", "Attached: ../drawing.pdf"), "GATE_ATTACH_NAME"),
]


@pytest.mark.parametrize("name,make,code", DEFECTS, ids=[d[0] for d in DEFECTS])
def test_must_fail(env, capsys, name, make, code):
    text = make()
    assert text != CLEAN
    exit_code, out = env.run(text, capsys=capsys)
    assert exit_code == 1, out
    assert "FAIL %s" % code in out
    assert out.strip().splitlines()[-1].startswith("FAIL GATE_SUMMARY")


def test_fails_closed_without_facts_file(env, capsys):
    code, out = env.run(CLEAN, capsys=capsys, facts=False)
    assert code == 1
    assert "FAIL GATE_COMPLIANCE_FACT_INVALID" in out and "no --facts file" in out


def test_fails_closed_without_attachments_dir(env, capsys):
    code, out = env.run(CLEAN, capsys=capsys, att=False)
    assert code == 1
    assert "FAIL GATE_ATTACH_UNVERIFIED" in out


def test_fails_closed_on_broken_facts_file(env, capsys, tmp_path):
    bad = tmp_path / "broken.csv"
    bad.write_text("id,claim\nSPEC-1,x\n", encoding="utf-8")
    d = tmp_path / "d.txt"
    d.write_text(CLEAN, encoding="utf-8")
    code = dg.main([str(d), "--facts", str(bad), "--attachments", env.att, "--config", env.cfg, "--today", TODAY])
    out = capsys.readouterr().out
    assert code == 1
    assert "FAIL GATE_FACTS_FILE_INVALID" in out


def test_fact_expiry_follows_today(env, capsys):
    ok, _ = env.run(CLEAN, capsys=capsys)
    assert ok == 0
    code, out = env.run(CLEAN, "--today", "2027-06-01", capsys=capsys)   # later --today wins (argparse keeps the last)
    assert code == 1 and "GATE_COMPLIANCE_FACT_INVALID" in out and "FACTS_EXPIRED" in out


# ----------------------------------------------------- things that must pass
@pytest.mark.parametrize("text", [
    sub("Dear Buyer,", "Dear Buyer, the Preview and Revenue pages are attached."),   # not version labels
    sub("The drawing is attached.", "The drawing is attached. We also keep a copy of the wooden crate.") ,
    sub("The drawing is attached.", "> We will send it soon [MISSING] Rev. 1\nThe drawing is attached."),   # quoted history
    sub("The drawing is attached.", "Sooner or later is not a promise."),
    sub("Pallet ACME-001 is compliant", "Pallet ACME-001 is\ncompliant"),
    sub("To: buyer@example.org", "To: Jane Buyer <buyer@example.org>"),
    sub("To: buyer@example.org", "To: buyer@mail.example.org"),        # subdomain of an allowed domain
    sub("To: buyer@example.org", "To: buyer@example.org,\n  second@example.org"),   # continued header line
    sub("Pallet ACME-001 is compliant with Example Specification ES-1 [fact:SPEC-1].",
        "- Pallet ACME-001 is compliant [fact:SPEC-1]\n- It has two boards"),
], ids=["preview-revenue", "plain-text", "quoted-history", "sooner", "wrapped-compliant", "display-name",
        "subdomain", "continued-header", "bullet-list"])
def test_must_pass(env, capsys, text):
    code, out = env.run(text, capsys=capsys)
    assert code == 0, out


def test_attachment_mentioned_but_not_listed_is_a_warning(env, capsys):
    text = sub("Attached: drawing.pdf\n", "")
    code, out = env.run(text, capsys=capsys)
    assert code == 0 and "WARN GATE_ATTACH_MENTION" in out
    assert env.run(text, "--strict", capsys=capsys)[0] == 1


def test_bcc_and_draft_named_attachment_are_warnings(env, capsys):
    text = sub("Cc: colleague@example.com", "Bcc: colleague@example.com")
    code, out = env.run(text, capsys=capsys)
    assert code == 0 and "WARN GATE_BCC" in out
    assert env.run(text, "--strict", capsys=capsys)[0] == 1
    text2 = sub("Attached: drawing.pdf", "Attached: notes.draft.txt")
    code, out = env.run(text2, capsys=capsys)
    assert code == 0 and "WARN GATE_ATTACH_DRAFT_NAME" in out


def test_publishable_no_fact_is_a_warning(env, capsys):
    text = sub("[fact:SPEC-1]", "[fact:SPEC-INT]")
    code, out = env.run(text, capsys=capsys)
    assert code == 0 and "WARN GATE_FACT_NOT_PUBLISHABLE" in out
    assert env.run(text, "--strict", capsys=capsys)[0] == 1


def test_line_numbers_are_reported(env, capsys):
    text = sub("Kind regards,", "We will send it.\nKind regards,")
    _code, out = env.run(text, capsys=capsys)
    line = text.split("\n").index("We will send it.") + 1
    assert "FAIL GATE_PROMISE line %d:" % line in out


# --------------------------------------------------------------- config
def test_config_replaces_lists_and_defaults_remain(env, capsys, tmp_path):
    cfg = tmp_path / "mine.yaml"
    cfg.write_text("forbidden_phrases:\n  - 'banana'\n", encoding="utf-8")
    d = tmp_path / "d.txt"
    d.write_text(sub("The drawing is attached.", "We will send it. Banana."), encoding="utf-8")
    code = dg.main([str(d), "--config", str(cfg), "--facts", env.facts, "--attachments", env.att, "--today", TODAY])
    out = capsys.readouterr().out
    assert code == 1
    assert "'Banana'" in out and "'will send'" not in out        # replaced, so 'will send' is no longer a promise
    d.write_text(sub("Dear Buyer,", "Dear [MISSING],"), encoding="utf-8")
    code = dg.main([str(d), "--config", str(cfg), "--facts", env.facts, "--attachments", env.att, "--today", TODAY])
    assert code == 1 and "GATE_PLACEHOLDER" in capsys.readouterr().out    # absent key keeps the default


def test_unknown_config_key_warns(env, capsys, tmp_path):
    cfg = tmp_path / "w.yaml"
    cfg.write_text(GATE_YAML + "surprise:\n  - x\n", encoding="utf-8")
    d = tmp_path / "d.txt"
    d.write_text(CLEAN, encoding="utf-8")
    argv = [str(d), "--config", str(cfg), "--facts", env.facts, "--attachments", env.att, "--today", TODAY]
    code = dg.main(argv)
    assert code == 0 and "WARN GATE_CONFIG_KEY" in capsys.readouterr().out
    assert dg.main(argv + ["--strict"]) == 1


def test_bad_config_is_exit_2(env, capsys, tmp_path):
    d = tmp_path / "d.txt"
    d.write_text(CLEAN, encoding="utf-8")
    for body in ("deny_recipients: [a, b]\n", "forbidden_phrases:\n  - 5\n", "placeholder_patterns:\n  - '('\n", "a: 1\na: 2\n"):
        cfg = tmp_path / "bad.yaml"
        cfg.write_text(body, encoding="utf-8")
        assert dg.main([str(d), "--config", str(cfg)]) == 2, body
    capsys.readouterr()


def test_shipped_gate_yaml_matches_defaults():
    import miniyaml
    data = miniyaml.load(os.path.join(EXAMPLES, "gate.yaml"))
    assert set(data) == set(dg.CONFIG_KEYS)
    for key in ("forbidden_phrases", "placeholder_patterns", "compliance_words", "banned_version_words"):
        assert data[key] == dg.DEFAULT_CONFIG[key], key
    assert data["deny_recipients"] and data["allow_recipient_domains"]


def test_domain_and_address_matching():
    assert dg._addr_matches("a@example.com", "A@Example.com")
    assert not dg._addr_matches("a@example.com", "b@example.com")
    assert dg._addr_matches("@example.com", "x@example.com")
    assert dg._addr_matches("example.com", "x@sub.example.com")
    assert not dg._addr_matches("example.com", "x@not" "example.com")
    assert dg._domain_allowed("Mail.Example.org", ["example.org"])
    assert not dg._domain_allowed("badexample.org", ["example.org"])


# ------------------------------------------------------------------- CLI
def run_cli(*args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, encoding="utf-8")


def test_cli_exit_codes(tmp_path):
    good = tmp_path / "g.txt"
    bad = tmp_path / "b.txt"
    cfg = tmp_path / "gate.yaml"
    cfg.write_text(GATE_YAML, encoding="utf-8")
    plain = sub("Pallet ACME-001 is compliant with Example Specification ES-1 [fact:SPEC-1].",
                "Pallet ACME-001 is made of pine.").replace("The drawing is attached.\nAttached: drawing.pdf\n", "")
    good.write_text(plain, encoding="utf-8")
    bad.write_text(plain.replace("Kind regards,", "We will send it soon.\nKind regards,"), encoding="utf-8")
    assert run_cli(str(good), "--config", str(cfg)).returncode == 0
    r = run_cli(str(bad), "--config", str(cfg))
    assert r.returncode == 1 and "FAIL GATE_PROMISE" in r.stdout


def test_cli_usage_and_io_errors(tmp_path):
    assert run_cli().returncode == 2
    assert run_cli(str(tmp_path / "missing.txt")).returncode == 2
    d = tmp_path / "d.txt"
    d.write_text(CLEAN, encoding="utf-8")
    assert run_cli(str(d), "--facts", str(tmp_path / "nofacts.csv")).returncode == 2
    assert run_cli(str(d), "--attachments", str(tmp_path / "nodir")).returncode == 2
    assert run_cli(str(d), "--config", str(tmp_path / "nocfg.yaml")).returncode == 2
    assert run_cli(str(d), "--today", "tomorrow").returncode == 2
    bin_ = tmp_path / "bin.txt"
    bin_.write_bytes(b"\xff\xfe\x00\x00bad")
    assert run_cli(str(bin_)).returncode == 2


def test_recipient_splitting_helpers():
    chunks, ok = dg.split_recipients('a@example.com; "Desk, Info" <b@example.com>, c@example.com (x, y),')
    assert ok and chunks == ['a@example.com', '"Desk, Info" <b@example.com>', 'c@example.com (x, y)']
    assert dg.split_recipients('"open')[1] is False
    assert dg.extract_addresses("Jane <j@example.com>")[0] == ["j@example.com"]
    assert dg.extract_addresses("John Buyer")[0] == []


def test_main_selftest_returns_1_when_a_check_is_disabled(monkeypatch, capsys):
    assert dg.main(["--selftest"]) == 0
    capsys.readouterr()
    monkeypatch.setitem(dg.DEFAULT_CONFIG, "placeholder_patterns", [])
    assert dg.main(["--selftest"]) == 1
    assert "FAIL SELFTEST_MISSED" in capsys.readouterr().out


def test_cli_help():
    r = run_cli("--help")
    assert r.returncode == 0 and "--attachments" in r.stdout and "--strict" in r.stdout


def test_cli_selftest_passes():
    r = run_cli("--selftest")
    assert r.returncode == 0, r.stdout
    assert r.stdout.count("SELFTEST_CAUGHT") >= 8
    assert not [ln for ln in r.stdout.splitlines() if ln.startswith("FAIL")]


def test_selftest_detects_a_broken_gate(monkeypatch):
    """If the promise check stops working, the selftest must report FAIL (exit 1 in the CLI)."""
    monkeypatch.setitem(dg.DEFAULT_CONFIG, "forbidden_phrases", [])
    results = dg.run_selftest()
    assert any(level == "FAIL" and "promise" in msg.lower() for level, _c, msg in results)


# ------------------------------------------------- adversarial review additions
@pytest.mark.parametrize("entry,addr", [
    ("example.net", "a@example.net."),
    ("@example.net", "a@sub.example.net."),
    ("boss@example.org", "boss@example.org."),
    ("example.net.", "a@example.net"),
])
def test_deny_entry_matches_a_domain_written_with_a_trailing_dot(entry, addr):
    assert dg._addr_matches(entry, addr)


def test_allowed_domain_with_trailing_dot_is_the_same_domain():
    assert dg._domain_allowed("example.org.", ["example.org"])
    assert not dg._domain_allowed("example.org.evil.example.", ["example.org"])


def test_deny_list_is_not_bypassed_by_a_trailing_dot():
    cfg, _ = dg.build_config({"deny_recipients": ["example.net"]})
    text = CLEAN.replace("To: buyer@example.org", "To: buyer@example.net.")
    res = dg.check_draft(text, cfg=cfg)
    assert "GATE_RECIPIENT_DENIED" in {r.code for r in res if r.level == "FAIL"}


@pytest.mark.parametrize("name", ["C:drawing.pdf", "drawing.pdf:hidden", "c:drawing.pdf"])
def test_attachment_name_with_a_colon_is_not_a_plain_file_name(env, capsys, name):
    code, out = env.run(sub("Attached: drawing.pdf", "Attached: " + name), capsys=capsys)
    assert code == 1
    assert "FAIL GATE_ATTACH_NAME" in out


@pytest.mark.parametrize("piece,times", [("[fact:", 20000), ("compliant ", 15000)], ids=["open-markers", "compliance-words"])
def test_gate_time_stays_linear_on_repeated_markers_or_words(piece, times):
    """Before the fix each occurrence rescanned the rest of the text: tens of seconds on 250 KB."""
    import time
    cfg, _ = dg.build_config({})
    text = CLEAN.replace("Kind regards,", piece * times + "\nKind regards,")
    t = time.perf_counter()
    dg.check_draft(text, cfg=cfg)
    assert time.perf_counter() - t < 5.0


@pytest.mark.parametrize("broken", ["See [fact:ACME-001-MAT for details.", "See [fact:A[x] here.", "See [fact: ] here."],
                         ids=["unterminated", "bracket-in-id", "empty-id"])
def test_malformed_fact_reference_is_a_fail(env, capsys, broken):
    code, out = env.run(sub("Kind regards,", broken + "\nKind regards,"), capsys=capsys)
    assert code == 1
    assert "FAIL GATE_FACT_REF" in out
