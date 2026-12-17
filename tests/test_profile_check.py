"""Tests for profile_check.py and for profile/schema.md (the doc and the checker must agree)."""
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "core" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import miniyaml  # noqa: E402
import profile_check as pc  # noqa: E402

GOOD = {
    "company_name": "Example Pallets Ltd", "sector": "wood_packaging", "size_class": "small",
    "role_in_supply_chain": "manufacturer", "erp": "none", "output_formats": ["csv", "pdf"],
    "countries": ["DE", "IT"], "products": ["ACME-001", "ACME-002"],
}


def run(*args):
    env = dict(os.environ, PYTHONUTF8="1")
    return subprocess.run([sys.executable, str(SCRIPTS / "profile_check.py"), *args], capture_output=True,
                          text=True, encoding="utf-8", env=env)


def codes(results, level="FAIL"):
    return {c for lv, c, _ in results if lv == level}


def variant(**kw):
    d = dict(GOOD)
    d.update(kw)
    return d


def test_good_profile_passes():
    res = pc.check_profile(GOOD)
    assert not codes(res) and "PROFILE" in codes(res, "PASS")


def test_synthetic_sample_profile_passes():
    res = pc.check_file(str(ROOT / "examples" / "synthetic" / "profile.sample.yaml"))
    assert not codes(res) and not codes(res, "WARN"), res


@pytest.mark.parametrize("key", pc.REQUIRED)
def test_each_required_field_must_be_present(key):
    d = dict(GOOD)
    d.pop(key)
    assert "MISSING_" + key.upper() in codes(pc.check_profile(d))


@pytest.mark.parametrize("key", pc.REQUIRED)
def test_each_required_field_must_not_be_empty(key):
    empty = [] if isinstance(GOOD[key], list) else None
    assert "MISSING_" + key.upper() in codes(pc.check_profile(variant(**{key: empty})))


@pytest.mark.parametrize("kw,code", [
    ({"size_class": "huge"}, "BAD_SIZE_CLASS"),
    ({"role_in_supply_chain": "wizard"}, "BAD_ROLE"),
    ({"role_in_supply_chain": ["manufacturer", "wizard"]}, "BAD_ROLE"),
    ({"output_formats": ["csv", "exe"]}, "BAD_FORMAT"),
    ({"countries": ["de"]}, "BAD_COUNTRY"),
    ({"countries": ["Germany"]}, "BAD_COUNTRY"),
    ({"countries": ["DEU"]}, "BAD_COUNTRY"),
    ({"products": ["ACME 001"]}, "BAD_PRODUCT"),
    ({"products": ["ACME-001", "acme-001"]}, "DUP_PRODUCT"),
    ({"products": ["ACME-001", ""]}, "BAD_ITEM"),
    ({"products": "ACME-001"}, "NOT_LIST_PRODUCTS"),
    ({"countries": "DE"}, "NOT_LIST_COUNTRIES"),
    ({"output_formats": "csv"}, "NOT_LIST_OUTPUT_FORMATS"),
    ({"size_class": ["small", "medium"]}, "NOT_SCALAR_SIZE_CLASS"),
    ({"erp": "TBD"}, "PLACEHOLDER"),
    ({"sector": "<sector>"}, "PLACEHOLDER"),
    ({"countries": ["DE", "TODO"]}, "PLACEHOLDER"),
    ({"sector": "Wood Packaging"}, "BAD_SECTOR"),
])
def test_invalid_values_fail(kw, code):
    assert code in codes(pc.check_profile(variant(**kw))), (kw, code)


def test_warnings_do_not_fail():
    res = pc.check_profile(variant(sector="pallet_pooling", contries=["DE"], countries=["DE", "DE"]))
    assert not codes(res)
    assert {"UNKNOWN_SECTOR", "UNKNOWN_KEY", "DUPLICATE"} <= codes(res, "WARN")


def test_not_a_mapping_fails():
    assert "NOT_MAPPING" in codes(pc.check_profile(["a", "b"]))


def write(tmp_path, text, name="profile.yaml"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_inline_list_gives_a_helpful_yaml_error(tmp_path):
    p = write(tmp_path, "sector: other\ncountries: [DE, IT]\n")
    res = pc.check_file(p)
    assert "YAML_SYNTAX" in codes(res)
    assert "flow" in " ".join(m for _, _, m in res).lower() or "list" in " ".join(m for _, _, m in res).lower()


def test_cli_exit_codes(tmp_path):
    good = write(tmp_path, (ROOT / "examples" / "synthetic" / "profile.sample.yaml").read_text(encoding="utf-8"))
    assert run(good).returncode == 0
    bad = write(tmp_path, "sector: wood_packaging\n", "bad.yaml")
    r = run(bad)
    assert r.returncode == 1 and "FAIL MISSING_SIZE_CLASS" in r.stdout
    warn = write(tmp_path, (ROOT / "examples" / "synthetic" / "profile.sample.yaml").read_text(encoding="utf-8")
                 + "typo_key: x\n", "warn.yaml")
    assert run(warn).returncode == 0
    assert run(warn, "--strict").returncode == 1
    assert run(str(tmp_path / "missing.yaml")).returncode == 2
    assert run().returncode == 2


def test_help_and_selftest():
    assert run("--help").returncode == 0
    r = run("--selftest")
    assert r.returncode == 0, r.stdout
    assert not any(l.startswith("FAIL") for l in r.stdout.splitlines())
    assert r.stdout.count("PASS SELFTEST") >= 15


# ---- the schema document and the checker must list the same allowed values ---------------------------
SCHEMA = (ROOT / "profile" / "schema.md").read_text(encoding="utf-8")


def allowed_in_doc(field):
    section = re.search(r"^### %s\n(.*?)(?=^###? |\Z)" % re.escape(field), SCHEMA, re.S | re.M)
    assert section, "schema.md has no section for %s" % field
    line = re.search(r"^- Allowed values: (.+)$", section.group(1), re.M)
    assert line, "schema.md section %s has no 'Allowed values' line" % field
    return re.findall(r"`([a-z0-9_]+)`", line.group(1))


@pytest.mark.parametrize("field,constant", [
    ("sector", pc.SECTORS), ("size_class", pc.SIZE_CLASSES),
    ("role_in_supply_chain", pc.ROLES), ("output_formats", pc.OUTPUT_FORMATS),
])
def test_schema_doc_matches_checker(field, constant):
    assert allowed_in_doc(field) == constant


def test_schema_doc_names_every_field():
    for field in pc.REQUIRED + pc.OPTIONAL:
        assert "`%s`" % field in SCHEMA or "### %s" % field in SCHEMA, field


def test_schema_doc_makes_no_legal_conclusions():
    # v0.1 ships labels only: no SME thresholds in the profile schema
    assert not re.search(r"\b\d+\s*(employees|staff|million|EUR|€)", SCHEMA, re.I)
