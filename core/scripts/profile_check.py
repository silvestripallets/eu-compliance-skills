#!/usr/bin/env python3
"""profile_check.py - validate a company profile (profile.yaml) against profile/schema.md.

Python 3.9+, standard library only. Not legal advice: the profile is a self-description
used to scope the work, it is not a legal classification of anything.

Usage:  profile_check.py PROFILE.yaml [--strict]
        profile_check.py --selftest

The profile is the restricted YAML subset read by miniyaml.py (key: value, one-level
lists written as "- item", # comments).  Fields:
  sector, size_class, role_in_supply_chain, erp, output_formats, countries, products
(plus the optional company_name, profile_version, notes).  Allowed labels live in the
constants below and are mirrored in profile/schema.md; tests keep the two in step.

Output lines: PASS|WARN|FAIL <CODE> <message>.   Exit: 0 ok, 1 FAIL, 2 usage/IO error.
"""
from __future__ import annotations

import argparse
import os
import re
import sys

REQUIRED = ["sector", "size_class", "role_in_supply_chain", "erp", "output_formats", "countries", "products"]
OPTIONAL = ["company_name", "profile_version", "notes"]
SECTORS = ["wood_packaging", "paper_packaging", "plastic_packaging", "metal_packaging", "glass_packaging",
           "textile", "furniture", "timber_trade", "food_beverage", "chemicals", "retail", "other"]
SIZE_CLASSES = ["micro", "small", "medium", "large"]
ROLES = ["manufacturer", "importer", "distributor", "retailer", "reseller", "trader", "packer_filler",
         "authorised_representative", "fulfilment_service", "supplier_of_materials", "other"]
OUTPUT_FORMATS = ["csv", "xlsx", "pdf", "docx", "md", "json"]
_COUNTRY = re.compile(r"^[A-Z]{2}$")
_PRODUCT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/\-]{0,63}$")
_PLACEHOLDER = re.compile(r"^(tbd|todo|changeme|change_me|xxx+|\?+|fixme|<.*>|\.\.\.|-+)$", re.IGNORECASE)


def _as_text(v):
    """Scalar -> trimmed string ('' for None). Lists and dicts return None (caller handles)."""
    if v is None:
        return ""
    if isinstance(v, (list, dict)):
        return None
    return str(v).strip()


def _fmt_choices(choices):
    return ", ".join(choices)


def check_profile(data):
    """Validate a parsed profile dict. Returns a list of (level, code, message)."""
    res = []
    if not isinstance(data, dict):
        return [("FAIL", "NOT_MAPPING", "profile must be a mapping of key: value")]

    for key in data:
        if key not in REQUIRED and key not in OPTIONAL:
            res.append(("WARN", "UNKNOWN_KEY", "unknown key %r (typo? known keys: %s)" % (key, ", ".join(REQUIRED + OPTIONAL))))
    for key in REQUIRED:
        if key not in data or data[key] is None or data[key] == [] or data[key] == "":
            res.append(("FAIL", "MISSING_" + key.upper(), "%s is required" % key))

    def scalar(key):
        v = data.get(key)
        if key not in data or v in (None, "", []):
            return None
        t = _as_text(v)
        if t is None:
            res.append(("FAIL", "NOT_SCALAR_" + key.upper(),
                        "%s must be a single value, not a list (write 'key: value')" % key))
            return None
        if _PLACEHOLDER.match(t):
            res.append(("FAIL", "PLACEHOLDER", "%s still holds a placeholder: %r" % (key, t)))
            return None
        return t

    def listing(key):
        v = data.get(key)
        if key not in data or v in (None, "", []):
            return None
        if not isinstance(v, list):
            res.append(("FAIL", "NOT_LIST_" + key.upper(),
                        "%s must be a list written as '- item' lines (flow lists like [a, b] are not supported)" % key))
            return None
        items = []
        for x in v:
            t = _as_text(x)
            if t is None or t == "":
                res.append(("FAIL", "BAD_ITEM", "%s has an empty or nested item" % key))
            elif _PLACEHOLDER.match(t):
                res.append(("FAIL", "PLACEHOLDER", "%s holds a placeholder item: %r" % (key, t)))
            else:
                items.append(t)
        return items

    sector = scalar("sector")
    if sector is not None and sector not in SECTORS:
        if re.match(r"^[a-z][a-z0-9_]{1,40}$", sector):
            res.append(("WARN", "UNKNOWN_SECTOR", "sector %r is not one of the listed labels (%s); accepted as a custom label"
                        % (sector, _fmt_choices(SECTORS))))
        else:
            res.append(("FAIL", "BAD_SECTOR", "sector %r must be a lower_snake_case label, e.g. one of: %s"
                        % (sector, _fmt_choices(SECTORS))))

    size = scalar("size_class")
    if size is not None and size not in SIZE_CLASSES:
        res.append(("FAIL", "BAD_SIZE_CLASS", "size_class %r must be one of: %s" % (size, _fmt_choices(SIZE_CLASSES))))

    role_raw = data.get("role_in_supply_chain")
    if isinstance(role_raw, list):
        roles = listing("role_in_supply_chain")
    else:
        r = scalar("role_in_supply_chain")
        roles = [r] if r is not None else None
    for r in roles or []:
        if r not in ROLES:
            res.append(("FAIL", "BAD_ROLE", "role_in_supply_chain %r must be one of: %s" % (r, _fmt_choices(ROLES))))
    if roles and len(set(roles)) != len(roles):
        res.append(("WARN", "DUPLICATE", "role_in_supply_chain lists the same role twice"))

    scalar("erp")   # free text ("none" means spreadsheets only); only emptiness and placeholders are checked

    fmts = listing("output_formats")
    for f in fmts or []:
        if f.lower() not in OUTPUT_FORMATS:
            res.append(("FAIL", "BAD_FORMAT", "output_formats %r must be one of: %s" % (f, _fmt_choices(OUTPUT_FORMATS))))
    if fmts and len({f.lower() for f in fmts}) != len(fmts):
        res.append(("WARN", "DUPLICATE", "output_formats lists a format twice"))

    countries = listing("countries")
    for c in countries or []:
        if not _COUNTRY.match(c):
            res.append(("FAIL", "BAD_COUNTRY", "countries item %r must be a two-letter uppercase country code (e.g. DE)" % c))
    if countries and len(set(countries)) != len(countries):
        res.append(("WARN", "DUPLICATE", "countries lists a code twice"))

    products = listing("products")
    seen = set()
    for p in products or []:
        if not _PRODUCT.match(p):
            res.append(("FAIL", "BAD_PRODUCT", "products item %r must be a product code (letters, digits, . _ / -; no spaces)" % p))
        if p.lower() in seen:
            res.append(("FAIL", "DUP_PRODUCT", "products lists %r twice" % p))
        seen.add(p.lower())

    ver = data.get("profile_version")
    if ver is not None and not isinstance(ver, (int, float, str)):
        res.append(("FAIL", "BAD_VERSION", "profile_version must be a number or short text"))

    if not any(r[0] == "FAIL" for r in res):
        res.append(("PASS", "PROFILE", "profile is valid (%d products, %d countries)" % (len(products or []), len(countries or []))))
    return res


def check_file(path):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import miniyaml
    try:
        data = miniyaml.load(path)
    except miniyaml.MiniYamlError as exc:
        return [("FAIL", "YAML_SYNTAX", "%s: %s" % (path, exc))]
    return check_profile(data)


_GOOD = {
    "company_name": "Example Pallets Ltd", "sector": "wood_packaging", "size_class": "small",
    "role_in_supply_chain": "manufacturer", "erp": "none", "output_formats": ["csv", "pdf"],
    "countries": ["DE", "IT"], "products": ["ACME-001", "ACME-002"],
}


def run_selftest():
    out = []

    def expect(name, data, level, code):
        res = check_profile(data)
        found = any(r[0] == level and r[1] == code for r in res)
        out.append(("PASS" if found else "FAIL", "SELFTEST",
                    "%s: %s" % (name, ("detected as %s %s" % (level, code)) if found else "NOT detected (planted defect missed)")))

    def without(key):
        d = dict(_GOOD)
        d.pop(key)
        return d

    def with_(**kw):
        d = dict(_GOOD)
        d.update(kw)
        return d

    res = check_profile(_GOOD)
    out.append(("PASS" if all(r[0] != "FAIL" for r in res) else "FAIL", "SELFTEST", "clean profile passes"))
    for key in REQUIRED:
        expect("missing %s" % key, without(key), "FAIL", "MISSING_" + key.upper())
    expect("size_class outside the list", with_(size_class="huge"), "FAIL", "BAD_SIZE_CLASS")
    expect("role outside the list", with_(role_in_supply_chain="wizard"), "FAIL", "BAD_ROLE")
    expect("output format outside the list", with_(output_formats=["csv", "exe"]), "FAIL", "BAD_FORMAT")
    expect("country code in lower case", with_(countries=["de"]), "FAIL", "BAD_COUNTRY")
    expect("country name instead of code", with_(countries=["Germany"]), "FAIL", "BAD_COUNTRY")
    expect("products as a single string", with_(products="ACME-001"), "FAIL", "NOT_LIST_PRODUCTS")
    expect("empty product code", with_(products=["ACME-001", ""]), "FAIL", "BAD_ITEM")
    expect("product code with a space", with_(products=["ACME 001"]), "FAIL", "BAD_PRODUCT")
    expect("duplicate product", with_(products=["ACME-001", "acme-001"]), "FAIL", "DUP_PRODUCT")
    expect("placeholder value", with_(erp="TBD"), "FAIL", "PLACEHOLDER")
    expect("placeholder list item", with_(countries=["DE", "TODO"]), "FAIL", "PLACEHOLDER")
    expect("list where a single value is expected", with_(size_class=["small", "medium"]), "FAIL", "NOT_SCALAR_SIZE_CLASS")
    expect("sector not snake_case", with_(sector="Wood Packaging"), "FAIL", "BAD_SECTOR")
    expect("custom sector label", with_(sector="pallet_pooling"), "WARN", "UNKNOWN_SECTOR")
    expect("unknown key (typo)", with_(contries=["DE"]), "WARN", "UNKNOWN_KEY")
    expect("not a mapping", ["a"], "FAIL", "NOT_MAPPING")
    return out


def _emit(results):
    for level, code, msg in results:
        sys.stdout.write("%s %s %s\n" % (level, code, msg))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        prog="profile_check.py",
        description="Validate a company profile.yaml against profile/schema.md. "
                    "Exit: 0 ok, 1 FAIL, 2 usage/IO error.")
    ap.add_argument("profile", nargs="?", help="profile YAML (restricted subset)")
    ap.add_argument("--strict", action="store_true", help="WARN lines also give exit code 1")
    ap.add_argument("--selftest", action="store_true", help="plant defects, exit 0 only if all are caught")
    args = ap.parse_args(argv)
    if args.selftest:
        res = run_selftest()
        _emit(res)
        ok = all(r[0] == "PASS" for r in res)
        print("%s SELFTEST %d checks" % ("PASS" if ok else "FAIL", len(res)))
        return 0 if ok else 1
    if not args.profile:
        ap.print_usage(sys.stderr)
        print("error: give PROFILE.yaml or --selftest", file=sys.stderr)
        return 2
    try:
        res = check_file(args.profile)
    except (OSError, UnicodeDecodeError, ImportError) as exc:
        print("cannot read %s: %s" % (args.profile, exc), file=sys.stderr)
        return 2
    _emit(res)
    if any(r[0] == "FAIL" for r in res) or (args.strict and any(r[0] == "WARN" for r in res)):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
