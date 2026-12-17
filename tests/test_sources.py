"""Guards on plugins/*/sources.csv, the normative pointer tables.

Every row was proposed by an agent, so every row stays INFERRED: only a person may mark a
fact VERIFIED, with their name and the date they read the source (AGENTS.md). When a person
verifies a row, the same pull request names them and updates this test, README.md,
docs/LIMITS.md and docs/VALIDATION.md. Each pointer must also keep its link, locator, quoted
excerpt and the SHA-256 of that excerpt.
"""
import csv
import io
import re
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "core" / "scripts"))

import facts_check as fc  # noqa: E402

SOURCES = sorted(ROOT.glob("plugins/*/sources.csv"))
_SHA = re.compile(r"^[0-9a-f]{64}$")


def _rows(path):
    text = path.read_text(encoding="utf-8")
    return list(csv.DictReader(io.StringIO(text, newline="")))


def test_every_plugin_has_a_sources_table():
    plugins = sorted(p for p in (ROOT / "plugins").iterdir() if p.is_dir())
    assert plugins, "no plugins found"
    assert [p / "sources.csv" for p in plugins] == SOURCES


@pytest.mark.parametrize("path", SOURCES, ids=[p.parent.name for p in SOURCES])
def test_no_row_is_marked_verified(path):
    rows = _rows(path)
    assert rows, "empty table"
    for n, r in enumerate(rows, start=2):
        where = "%s line %d (%s)" % (path.relative_to(ROOT), n, r.get("id"))
        assert r["status"] == "INFERRED", where + ": only a person may mark a row VERIFIED (see module docstring)"
        assert r["verified_by"] == "", where + ": verified_by must stay empty on an INFERRED row"
        assert r["publishable"] == "no", where


@pytest.mark.parametrize("path", SOURCES, ids=[p.parent.name for p in SOURCES])
def test_every_pointer_keeps_link_locator_excerpt_and_hash(path):
    seen = set()
    for n, r in enumerate(_rows(path), start=2):
        where = "%s line %d (%s)" % (path.relative_to(ROOT), n, r.get("id"))
        assert r["id"] and r["id"] not in seen, where + ": id missing or repeated"
        seen.add(r["id"])
        assert r["source_url"].startswith("https://"), where
        assert r["locator"].strip(), where + ": no locator"
        assert r["excerpt"].strip(), where + ": no quoted excerpt"
        assert _SHA.match(r["excerpt_sha256"]), where + ": excerpt_sha256 is not 64 lowercase hex characters"
        assert r["excerpt_sha256"] == fc.excerpt_hash(r["excerpt"]), where + ": excerpt does not match its SHA-256"


@pytest.mark.parametrize("path", SOURCES, ids=[p.parent.name for p in SOURCES])
def test_facts_check_accepts_the_table(path):
    results, _states = fc.analyze_text(fc.load_facts_file(str(path)), date(2026, 1, 1))
    assert not [r for r in results if r.level == "FAIL"], results


def test_a_changed_excerpt_is_caught(tmp_path):
    """Planted defect: one character of a quoted excerpt changes, the stored hash does not."""
    src = SOURCES[0]
    rows = _rows(src)
    rows[0]["excerpt"] = rows[0]["excerpt"] + "x"
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    bad = tmp_path / "sources.csv"
    bad.write_text(buf.getvalue(), encoding="utf-8", newline="")
    results, _states = fc.analyze_text(fc.load_facts_file(str(bad)), date(2026, 1, 1))
    assert "FACTS_HASH_MISMATCH" in {r.code for r in results if r.level == "FAIL"}
