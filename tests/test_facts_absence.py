"""Tests for the 'absence' kind of fact in core/scripts/facts_check.py. All data is fictional.

An absence fact says "there is no X": a person declares it, with a scope and a date, and it expires on the short
(volatile) clock because a document may arrive tomorrow. It has no URL to point to, so source_url and locator are
optional; the quoted declaration and its hash are not.
"""
import os
import sys
from datetime import date

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "core", "scripts"))

import facts_check as fc  # noqa: E402

TODAY = date(2026, 6, 1)
HEADER = fc.FIELDS + ["kind", "scope"]
STATEMENT = ("Jane Example checked the report archive of Example Pallets Ltd on 2026-05-20: "
             "no third-party test report exists for pallet ACME-001.")


def absence(**over):
    row = {"id": "ABS-1", "claim": "No third-party test report exists for pallet ACME-001", "status": "VERIFIED",
           "source_url": "", "locator": "", "excerpt": STATEMENT, "excerpt_sha256": fc.excerpt_hash(STATEMENT),
           "last_verified": "2026-05-20", "verified_by": "Jane Example", "volatile": "yes", "publishable": "yes",
           "kind": "absence", "scope": "pallet ACME-001; report archive of Example Pallets Ltd; checked 2026-05-20"}
    row.update(over)
    return row


def run(*rows, header=HEADER, today=TODAY):
    return fc.analyze_text(fc._rows_to_text(list(rows), header=header), today)


def fail_codes(res):
    return {r.code for r in res if r.level == "FAIL"}


def test_a_complete_absence_fact_is_clean_and_citable():
    res, idx = run(absence())
    assert not [r for r in res if r.level in ("FAIL", "WARN")], res
    assert idx["ABS-1"].citable and idx["ABS-1"].kind == "absence"


def test_a_file_without_the_kind_and_scope_columns_still_works_and_is_all_facts():
    row = {k: v for k, v in absence().items() if k not in ("kind", "scope")}
    row.update(kind=None)
    ex = "Pallet ACME-001 meets Example Specification ES-1."
    row = {"id": "SPEC-1", "claim": "c", "status": "VERIFIED", "source_url": "https://example.com/x", "locator": "s1",
           "excerpt": ex, "excerpt_sha256": fc.excerpt_hash(ex), "last_verified": "2026-05-15",
           "verified_by": "Jane Example", "volatile": "no", "publishable": "yes"}
    res, idx = run(row, header=fc.FIELDS)
    assert not fail_codes(res) and not any(r.code == "FACTS_HEADER_EXTRA" for r in res)
    assert idx["SPEC-1"].kind == "fact" and idx["SPEC-1"].citable


def test_the_new_columns_are_known_columns_not_extras():
    res, _ = run(absence())
    assert not any(r.code == "FACTS_HEADER_EXTRA" for r in res)


def test_an_empty_kind_means_fact():
    ex = "Pallet ACME-001 meets Example Specification ES-1."
    row = {"id": "SPEC-1", "claim": "c", "status": "VERIFIED", "source_url": "https://example.com/x", "locator": "s1",
           "excerpt": ex, "excerpt_sha256": fc.excerpt_hash(ex), "last_verified": "2026-05-15",
           "verified_by": "Jane Example", "volatile": "no", "publishable": "yes", "kind": "", "scope": ""}
    _, idx = run(row)
    assert idx["SPEC-1"].kind == "fact" and idx["SPEC-1"].citable


def test_an_ordinary_fact_still_needs_its_source_and_locator():
    ex = "Pallet ACME-001 meets Example Specification ES-1."
    row = {"id": "SPEC-1", "claim": "c", "status": "VERIFIED", "source_url": "", "locator": "",
           "excerpt": ex, "excerpt_sha256": fc.excerpt_hash(ex), "last_verified": "2026-05-15",
           "verified_by": "Jane Example", "volatile": "no", "publishable": "yes", "kind": "fact", "scope": ""}
    res, idx = run(row)
    assert {"FACTS_SOURCE_URL", "FACTS_LOCATOR"} <= fail_codes(res)
    assert not idx["SPEC-1"].citable


@pytest.mark.parametrize("over,code", [
    ({"scope": ""}, "FACTS_SCOPE"),
    ({"claim": ""}, "FACTS_CLAIM_EMPTY"),
    ({"excerpt": ""}, "FACTS_EXCERPT"),
    ({"excerpt_sha256": ""}, "FACTS_HASH_MISSING"),
    ({"excerpt_sha256": "0" * 64}, "FACTS_HASH_MISMATCH"),
    ({"excerpt": "Edited after hashing."}, "FACTS_HASH_MISMATCH"),
    ({"verified_by": ""}, "FACTS_VERIFIER"),
    ({"verified_by": "Claude"}, "FACTS_VERIFIER"),
    ({"verified_by": "AI"}, "FACTS_VERIFIER"),
    ({"verified_by": "GPT-5"}, "FACTS_VERIFIER"),
    ({"last_verified": ""}, "FACTS_DATE"),
    ({"last_verified": "01/05/2026"}, "FACTS_DATE"),
    ({"last_verified": "2026-07-01"}, "FACTS_DATE_FUTURE"),
    ({"source_url": "http://example.com/x"}, "FACTS_SOURCE_URL"),
    ({"kind": "absense"}, "FACTS_KIND"),
    ({"kind": "ABSENCE"}, "FACTS_KIND"),
])
def test_an_absence_fact_with_a_defect_fails(over, code):
    res, idx = run(absence(**over))
    assert code in fail_codes(res), [(r.code, r.message) for r in res]
    assert not idx["ABS-1"].citable


def test_an_absence_fact_may_carry_an_https_source():
    res, idx = run(absence(source_url="https://example.com/archive/index"))
    assert not fail_codes(res) and idx["ABS-1"].citable


def test_an_absence_fact_expires_on_the_short_clock_even_when_volatile_is_no():
    ok, idx_ok = run(absence(last_verified="2026-04-02", volatile="no"))            # 60 days
    assert not fail_codes(ok) and idx_ok["ABS-1"].citable
    late, idx_late = run(absence(last_verified="2026-04-01", volatile="no"))        # 61 days
    assert "FACTS_EXPIRED" in fail_codes(late) and not idx_late["ABS-1"].citable


def test_an_inferred_absence_is_not_citable_and_not_publishable():
    res, idx = run(absence(status="INFERRED", verified_by="", publishable="yes"))
    assert "FACTS_INFERRED_PUBLISHABLE" in fail_codes(res)
    res, idx = run(absence(status="INFERRED", verified_by="", publishable="no"))
    assert not fail_codes(res) and not idx["ABS-1"].citable


def test_a_missing_absence_row_is_not_citable():
    res, idx = run(absence(status="MISSING", claim="", publishable="no", verified_by=""))
    assert not fail_codes(res) and not idx["ABS-1"].citable


def test_the_selftest_plants_absence_defects():
    out = fc.run_selftest()
    assert not [o for o in out if o[0] == "FAIL"], [o for o in out if o[0] == "FAIL"]
    assert any("absence" in o[2] for o in out)
