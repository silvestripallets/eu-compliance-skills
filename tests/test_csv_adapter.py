"""Tests for csv_adapter.py (column mapping, delimiter/encoding, decimal comma, unmapped columns)."""
import csv
import io
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "core" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import csv_adapter as ca  # noqa: E402

BASE = {"delimiter": "semicolon", "decimal": "comma", "product_code": "Art", "description": "Desc",
        "quantity": "Qty", "unit": "Unit", "origin_country": "Origin", "hs_code": "HS"}
HEADER = ["Art", "Desc", "Qty", "Unit", "Origin", "HS", "Internal note"]
ROWS = [["ACME-001", "Pallet", "1.250,5", "pcs", "de", "4415.20", "x"],
        ["ACME-002", "Collar", "10", "pcs", "PL", "441520", ""]]


def run(*args):
    env = dict(os.environ, PYTHONUTF8="1")
    return subprocess.run([sys.executable, str(SCRIPTS / "csv_adapter.py"), *args], capture_output=True,
                          text=True, encoding="utf-8", env=env)


def codes(results, level="FAIL"):
    return {c for lv, c, _ in results if lv == level}


def conv(mapping=None, header=None, rows=None):
    m = ca.parse_mapping(mapping or BASE)
    return ca.convert(m, header or HEADER, ROWS if rows is None else rows)


def test_maps_columns_normalises_values_and_orders_output():
    out, res = conv()
    assert not codes(res)
    assert out[0] == ["ACME-001", "Pallet", "", "1250.5", "pcs", "DE", "", "441520"]
    assert out[1] == ["ACME-002", "Collar", "", "10", "pcs", "PL", "", "441520"]
    assert ca.NORMALIZED == ["product_code", "description", "material", "quantity", "unit", "origin_country",
                             "supplier_code", "hs_code"]


def test_unmapped_input_columns_are_reported():
    _, res = conv()
    msgs = [m for lv, c, m in res if c == "UNMAPPED_COLUMN"]
    assert msgs and "Internal note" in msgs[0]


def test_unmapped_normalized_columns_are_reported_and_left_empty():
    out, res = conv()
    assert "EMPTY_TARGET" in codes(res, "WARN")
    assert all(r[2] == "" and r[6] == "" for r in out)


def test_missing_source_column_fails():
    out, res = conv(header=["Art", "Desc"])
    assert out is None and "MISSING_SOURCE" in codes(res)


def test_header_match_ignores_case_and_padding_when_unambiguous():
    out, res = conv(header=[" art ", "DESC", "qty", "unit", "origin", "hs", "n"])
    assert out is not None and not codes(res)


def test_ambiguous_case_insensitive_match_fails():
    out, res = conv(header=["art", "ART", "Desc", "Qty", "Unit", "Origin", "HS"])
    assert out is None and "MISSING_SOURCE" in codes(res)


def test_duplicate_product_code_fails():
    out, res = conv(rows=ROWS + [list(ROWS[0])])
    assert out is None and "DUP_CODE" in codes(res)
    out, res = conv(rows=ROWS + [["acme-001", "x", "1", "pcs", "DE", "4415", ""]])      # case-insensitive
    assert "DUP_CODE" in codes(res)


def test_empty_product_code_fails():
    assert "EMPTY_CODE" in codes(conv(rows=[["", "x", "1", "pcs", "DE", "4415", ""]])[1])


@pytest.mark.parametrize("qty", ["ten", "12abc", "1,2,3", "1.5.5", "1,23,456", "--3", "1e5"])
def test_bad_quantity_fails_with_decimal_comma(qty):
    out, res = conv(rows=[["ACME-001", "x", qty, "pcs", "DE", "4415", ""]])
    assert out is None and "BAD_QUANTITY" in codes(res), qty


@pytest.mark.parametrize("text,decimal,want", [
    ("1.234,50", ",", "1234.5"), ("0,5", ",", "0.5"), ("1 000", ",", "1000"), ("12", ",", "12"),
    ("-3,25", ",", "-3.25"), ("1,234.50", ".", "1234.5"), ("1234.5", ".", "1234.5"), ("1.5", ".", "1.5"),
    ("1,5", ".", None),                      # a comma in the wrong place is not silently read as thousands
    ("", ",", ""), ("0", ".", "0"), ("0,00", ",", "0"),
])
def test_normalise_number(text, decimal, want):
    assert ca.normalise_number(text, decimal) == want


def test_row_with_too_many_fields_fails():
    out, res = conv(rows=[["ACME-001"] + ["x"] * 9])
    assert out is None and "ROW_LENGTH" in codes(res)


def test_short_row_is_padded_and_reported_as_empty_values():
    out, res = conv(rows=[["ACME-001", "Pallet"]])
    assert out is not None and "EMPTY_VALUES" in codes(res, "WARN")


def test_no_data_rows_fails():
    out, res = conv(rows=[])
    assert out is None and "NO_ROWS" in codes(res)


def test_bad_country_and_hs_warn_but_pass_through():
    out, res = conv(rows=[["ACME-001", "x", "1", "pcs", "Germany", "44", ""]])
    assert out is not None and {"BAD_COUNTRY", "BAD_HS"} <= codes(res, "WARN")
    assert out[0][5] == "GERMANY" and out[0][7] == "44"


def test_empty_cells_stay_empty():
    out, res = conv(rows=[["ACME-001", "", "", "", "", "", ""]])
    assert out[0] == ["ACME-001", "", "", "", "", "", "", ""]
    assert "EMPTY_VALUES" in codes(res, "WARN")


@pytest.mark.parametrize("raw", [
    dict(BASE, unit="Qty"),                           # one source column feeds two targets
    {"delimiter": "semicolon", "description": "Desc"},  # product_code not mapped
    dict(BASE, colour="Col"),                          # unknown key
    dict(BASE, delimiter="comma"),                     # delimiter == decimal separator
    dict(BASE, delimiter="semi"),                      # unknown delimiter name
    dict(BASE, decimal="semicolon"),                   # unknown decimal
    ["not", "a", "mapping"],
])
def test_bad_mappings_rejected(raw):
    with pytest.raises(ca.MappingError):
        ca.parse_mapping(raw)


def test_mapping_accepts_names_characters_and_typed_yaml_values():
    m = ca.parse_mapping({"delimiter": ";", "decimal": ",", "product_code": 123, "encoding": "cp1252"})
    assert m["delimiter"] == ";" and m["decimal"] == "," and m["columns"]["product_code"] == "123"
    assert ca.parse_mapping({"delimiter": "tab", "product_code": "A"})["delimiter"] == "\t"


# ---- files and CLI --------------------------------------------------------------------------------
def write_export(path, header=HEADER, rows=ROWS, delimiter=";", encoding="utf-8"):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=delimiter, lineterminator="\r\n")
    w.writerow(header)
    w.writerows(rows)
    with open(path, "w", encoding=encoding, newline="") as fh:
        fh.write(buf.getvalue())


def write_mapping(path, extra=""):
    lines = ["delimiter: semicolon", "decimal: comma", "encoding: utf-8"]
    lines += ["%s: %s" % (k, v) for k, v in BASE.items() if k not in ("delimiter", "decimal")]
    path.write_text("\n".join(lines) + "\n" + extra, encoding="utf-8")


def test_cli_writes_normalized_csv(tmp_path):
    write_export(tmp_path / "in.csv")
    write_mapping(tmp_path / "map.yaml")
    r = run(str(tmp_path / "map.yaml"), str(tmp_path / "in.csv"), "--out", str(tmp_path / "out.csv"))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "WARN UNMAPPED_COLUMN" in r.stdout and "PASS MAPPED" in r.stdout
    with open(tmp_path / "out.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    assert rows[0] == ca.NORMALIZED and rows[1][3] == "1250.5"


def test_cli_stdout_mode_keeps_csv_clean_and_diagnostics_on_stderr(tmp_path):
    write_export(tmp_path / "in.csv")
    write_mapping(tmp_path / "map.yaml")
    r = run(str(tmp_path / "map.yaml"), str(tmp_path / "in.csv"))
    assert r.returncode == 0
    assert r.stdout.splitlines()[0] == ",".join(ca.NORMALIZED)
    assert "WARN UNMAPPED_COLUMN" in r.stderr


def test_cli_writes_nothing_on_fail(tmp_path):
    write_export(tmp_path / "in.csv", rows=ROWS + [list(ROWS[0])])
    write_mapping(tmp_path / "map.yaml")
    out = tmp_path / "out.csv"
    r = run(str(tmp_path / "map.yaml"), str(tmp_path / "in.csv"), "--out", str(out))
    assert r.returncode == 1 and "FAIL DUP_CODE" in r.stdout and not out.exists()


def test_cli_strict_turns_warnings_into_failure(tmp_path):
    write_export(tmp_path / "in.csv")
    write_mapping(tmp_path / "map.yaml")
    r = run(str(tmp_path / "map.yaml"), str(tmp_path / "in.csv"), "--out", str(tmp_path / "o.csv"), "--strict")
    assert r.returncode == 1


def test_cli_cp1252_export_with_umlauts(tmp_path):
    rows = [["ACME-001", "Pallet groß", "5", "pcs", "DE", "4415", ""]]
    write_export(tmp_path / "in.csv", rows=rows, encoding="cp1252")
    write_mapping(tmp_path / "map.yaml")
    (tmp_path / "map.yaml").write_text((tmp_path / "map.yaml").read_text(encoding="utf-8").replace("utf-8", "cp1252"),
                                       encoding="utf-8")
    out = tmp_path / "o.csv"
    r = run(str(tmp_path / "map.yaml"), str(tmp_path / "in.csv"), "--out", str(out))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "groß" in out.read_text(encoding="utf-8")


def test_cli_wrong_encoding_fails_cleanly(tmp_path):
    write_export(tmp_path / "in.csv", rows=[["ACME-001", "groß", "5", "pcs", "DE", "4415", ""]], encoding="cp1252")
    write_mapping(tmp_path / "map.yaml")        # says utf-8
    r = run(str(tmp_path / "map.yaml"), str(tmp_path / "in.csv"), "--out", str(tmp_path / "o.csv"))
    assert r.returncode == 1 and "FAIL ENCODING" in r.stdout


def test_cli_utf8_bom_export(tmp_path):
    write_export(tmp_path / "in.csv", encoding="utf-8-sig")
    write_mapping(tmp_path / "map.yaml")
    assert run(str(tmp_path / "map.yaml"), str(tmp_path / "in.csv"), "--out", str(tmp_path / "o.csv")).returncode == 0


def test_cli_wrong_delimiter_is_detected(tmp_path):
    write_export(tmp_path / "in.csv", delimiter=",")
    write_mapping(tmp_path / "map.yaml")
    r = run(str(tmp_path / "map.yaml"), str(tmp_path / "in.csv"), "--out", str(tmp_path / "o.csv"))
    assert r.returncode == 1


def test_cli_bad_mapping_file(tmp_path):
    write_export(tmp_path / "in.csv")
    (tmp_path / "map.yaml").write_text("product_code: [a, b]\n", encoding="utf-8")
    r = run(str(tmp_path / "map.yaml"), str(tmp_path / "in.csv"), "--out", str(tmp_path / "o.csv"))
    assert r.returncode == 1 and "MAPPING" in r.stdout


def test_cli_io_and_usage_errors(tmp_path):
    write_mapping(tmp_path / "map.yaml")
    assert run(str(tmp_path / "map.yaml"), str(tmp_path / "missing.csv")).returncode == 2
    assert run(str(tmp_path / "missing.yaml"), str(tmp_path / "x.csv")).returncode == 2
    assert run().returncode == 2


def test_cli_empty_input_fails(tmp_path):
    (tmp_path / "in.csv").write_text("", encoding="utf-8")
    write_mapping(tmp_path / "map.yaml")
    assert run(str(tmp_path / "map.yaml"), str(tmp_path / "in.csv"), "--out", str(tmp_path / "o.csv")).returncode == 1


def test_example_mapping_converts_the_synthetic_sample(tmp_path):
    out = tmp_path / "normalized.csv"
    r = run(str(ROOT / "adapters" / "csv" / "mapping.example.yaml"),
            str(ROOT / "examples" / "synthetic" / "products.sample.csv"), "--out", str(out))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "WARN UNMAPPED_COLUMN" in r.stdout and "Interne Notiz" in r.stdout
    with open(out, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert [x["product_code"] for x in rows] == ["ACME-001", "ACME-002", "ACME-003", "ACME-004", "ACME-005", "ACME-006"]
    assert rows[0]["quantity"] == "1250" and rows[3]["quantity"] == "12.5" and rows[3]["origin_country"] == ""
    assert rows[0]["hs_code"] == "441520"
    assert list(rows[0]) == ca.NORMALIZED


def test_help_and_selftest():
    assert run("--help").returncode == 0
    r = run("--selftest")
    assert r.returncode == 0, r.stdout
    assert not any(l.startswith("FAIL") for l in r.stdout.splitlines())
    assert r.stdout.count("PASS SELFTEST") >= 15


# ------------------------------------------------- adversarial review additions
def _mapping_and_export(tmp_path):
    mp = tmp_path / "map.yaml"
    mp.write_text("\n".join("%s: %s" % kv for kv in BASE.items()) + "\n", encoding="utf-8")
    exp = tmp_path / "export.csv"
    buf = io.StringIO(newline="")
    w = csv.writer(buf, delimiter=";", lineterminator="\n")
    w.writerow(HEADER)
    w.writerows(ROWS)
    exp.write_text(buf.getvalue(), encoding="utf-8", newline="")
    return mp, exp


def test_out_equal_to_input_is_refused_and_the_export_is_untouched(tmp_path):
    mp, exp = _mapping_and_export(tmp_path)
    before = exp.read_bytes()
    r = run(str(mp), str(exp), "--out", str(exp))
    assert r.returncode == 2, r.stdout + r.stderr
    assert exp.read_bytes() == before
    r = run(str(mp), str(exp), "--out", str(tmp_path / "sub" / ".." / "export.csv"))
    assert r.returncode == 2
    assert exp.read_bytes() == before


def test_out_equal_to_mapping_is_refused(tmp_path):
    mp, exp = _mapping_and_export(tmp_path)
    before = mp.read_bytes()
    r = run(str(mp), str(exp), "--out", str(mp))
    assert r.returncode == 2
    assert mp.read_bytes() == before


@pytest.mark.parametrize("cell", ['=HYPERLINK("https://example.com","x")', "@SUM(A1)", "+cmd|' /C calc'!A0", "-2+3"])
def test_formula_like_cell_gives_a_warning_and_is_not_changed(cell):
    rows = [["ACME-001", cell, "10", "pcs", "DE", "441520", ""]]
    out, res = conv(rows=rows)
    assert "FORMULA_CELL" in codes(res, "WARN")
    assert out[0][1] == cell


def test_plain_negative_number_is_not_a_formula():
    rows = [["ACME-001", "Pallet", "-5", "pcs", "DE", "441520", ""]]
    out, res = conv(rows=rows)
    assert "FORMULA_CELL" not in codes(res, "WARN")
