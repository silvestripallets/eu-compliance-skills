"""Tests for dossier.py: never overwrites, identical re-add is idempotent, verify detects
changed and missing files. Files live under tmp_path only."""
import csv
import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "core" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import dossier as ds  # noqa: E402

CP = "Supplier-X"


def run(*args):
    env = dict(os.environ, PYTHONUTF8="1")
    return subprocess.run([sys.executable, str(SCRIPTS / "dossier.py"), *args], capture_output=True,
                          text=True, encoding="utf-8", env=env)


def codes(results, level="FAIL"):
    return {c for lv, c, _ in results if lv == level}


def make_file(tmp_path, name, data, sub="in"):
    p = tmp_path / sub / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return str(p)


def manifest_rows(root):
    with open(os.path.join(root, CP, "MANIFEST.csv"), newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


@pytest.fixture
def root(tmp_path):
    r = str(tmp_path / "dossiers")
    assert not codes(ds.init(r, CP))
    return r


def test_init_creates_layout_and_is_idempotent(tmp_path):
    r = str(tmp_path / "d")
    assert "INIT" in codes(ds.init(r, CP), "PASS")
    for sub in ("received", "processed", "sent"):
        assert os.path.isdir(os.path.join(r, CP, sub))
    with open(os.path.join(r, CP, "MANIFEST.csv"), encoding="utf-8") as fh:
        assert fh.read().strip() == "path,sha256,added_on,direction,note"
    assert "ALREADY" in codes(ds.init(r, CP), "PASS")


def test_add_copies_file_and_records_hash(root, tmp_path):
    src = make_file(tmp_path, "declaration.pdf", b"content A")
    res = ds.add(root, CP, src, "received", note="first", today="2026-02-03")
    assert "ADDED" in codes(res, "PASS")
    rows = manifest_rows(root)
    assert rows == [{"path": "received/declaration.pdf", "sha256": hashlib.sha256(b"content A").hexdigest(),
                     "added_on": "2026-02-03", "direction": "received", "note": "first"}]
    assert (Path(root) / CP / "received" / "declaration.pdf").read_bytes() == b"content A"
    assert Path(src).exists()                      # the source is copied, not moved


def test_identical_re_add_is_idempotent(root, tmp_path):
    src = make_file(tmp_path, "declaration.pdf", b"content A")
    ds.add(root, CP, src, "received")
    res = ds.add(root, CP, src, "received")
    assert "ALREADY" in codes(res, "PASS")
    assert len(manifest_rows(root)) == 1


def test_same_name_different_content_fails_and_original_survives(root, tmp_path):
    ds.add(root, CP, make_file(tmp_path, "declaration.pdf", b"content A"), "received")
    other = make_file(tmp_path, "declaration.pdf", b"content B", sub="in2")
    res = ds.add(root, CP, other, "received")
    assert "EXISTS_DIFFERENT" in codes(res)
    assert (Path(root) / CP / "received" / "declaration.pdf").read_bytes() == b"content A"
    assert len(manifest_rows(root)) == 1


def test_as_name_stores_a_second_version_beside_the_first(root, tmp_path):
    ds.add(root, CP, make_file(tmp_path, "declaration.pdf", b"content A"), "received")
    other = make_file(tmp_path, "declaration.pdf", b"content B", sub="in2")
    assert "ADDED" in codes(ds.add(root, CP, other, "received", as_name="declaration-2026-02.pdf"), "PASS")
    assert not codes(ds.verify(root, CP))


def test_same_name_in_another_direction_is_a_different_path(root, tmp_path):
    ds.add(root, CP, make_file(tmp_path, "a.pdf", b"x"), "received")
    assert "ADDED" in codes(ds.add(root, CP, make_file(tmp_path, "a.pdf", b"y", sub="in2"), "sent"), "PASS")


def test_add_over_a_tampered_stored_file_is_refused(root, tmp_path):
    src = make_file(tmp_path, "a.pdf", b"original")
    ds.add(root, CP, src, "received")
    (Path(root) / CP / "received" / "a.pdf").write_bytes(b"tampered")
    assert "EXISTS_DIFFERENT" in codes(ds.add(root, CP, src, "received"))


def test_verify_clean(root, tmp_path):
    ds.add(root, CP, make_file(tmp_path, "a.pdf", b"x"), "received")
    ds.add(root, CP, make_file(tmp_path, "b.txt", b"y"), "processed")
    res = ds.verify(root, CP)
    assert not codes(res) and "VERIFIED" in codes(res, "PASS")


def test_verify_detects_changed_file(root, tmp_path):
    ds.add(root, CP, make_file(tmp_path, "a.pdf", b"x"), "received")
    (Path(root) / CP / "received" / "a.pdf").write_bytes(b"x edited")
    assert "CHANGED" in codes(ds.verify(root, CP))


def test_verify_detects_missing_file(root, tmp_path):
    ds.add(root, CP, make_file(tmp_path, "a.pdf", b"x"), "received")
    (Path(root) / CP / "received" / "a.pdf").unlink()
    assert "MISSING" in codes(ds.verify(root, CP))


def test_deleted_file_cannot_be_replaced_with_other_content(root, tmp_path):
    src = make_file(tmp_path, "a.pdf", b"x")
    ds.add(root, CP, src, "received")
    (Path(root) / CP / "received" / "a.pdf").unlink()
    other = make_file(tmp_path, "a.pdf", b"different", sub="in2")
    assert "EXISTS_DIFFERENT" in codes(ds.add(root, CP, other, "received"))
    assert "RESTORED" in codes(ds.add(root, CP, src, "received"), "PASS")


def test_unlisted_file_warns_and_fails_when_strict(root, tmp_path):
    (Path(root) / CP / "sent" / "stray.txt").write_bytes(b"dropped in by hand")
    assert "UNLISTED" in codes(ds.verify(root, CP), "WARN")
    assert "UNLISTED" in codes(ds.verify(root, CP, strict=True))


def test_add_before_init_fails(tmp_path):
    src = make_file(tmp_path, "a.pdf", b"x")
    assert "NOT_INITIALISED" in codes(ds.add(str(tmp_path / "d"), CP, src, "received"))


@pytest.mark.parametrize("name", ["../escape", "a/b", "a\\b", "..", ".hidden", "", " padded ", "con", "x:y", "name."])
def test_unsafe_counterparty_names_refused(tmp_path, name):
    assert "BADNAME" in codes(ds.init(str(tmp_path / "d"), name))


@pytest.mark.parametrize("name", ["../x.pdf", "sub/x.pdf", ".env", "MANIFEST.csv"])
def test_unsafe_file_names_refused(root, tmp_path, name):
    src = make_file(tmp_path, "a.pdf", b"x")
    assert "BADNAME" in codes(ds.add(root, CP, src, "received", as_name=name))


def test_unknown_direction_refused(root, tmp_path):
    assert "DIRECTION" in codes(ds.add(root, CP, make_file(tmp_path, "a.pdf", b"x"), "archive"))


def test_missing_source_is_a_usage_error(root, tmp_path):
    with pytest.raises(ds.Usage):
        ds.add(root, CP, str(tmp_path / "nope.pdf"), "received")


def _manifest_path(root):
    return os.path.join(root, CP, "MANIFEST.csv")


def _append(root, line):
    with open(_manifest_path(root), "a", encoding="utf-8", newline="") as fh:
        fh.write(line + "\n")


def test_manifest_with_path_traversal_detected(root):
    _append(root, "../../etc/passwd,%s,2026-01-01,received," % ("a" * 64))
    assert "MANIFEST_PATH" in codes(ds.verify(root, CP))


def test_manifest_with_direction_mismatch_detected(root):
    _append(root, "sent/x.pdf,%s,2026-01-01,received," % ("a" * 64))
    assert "MANIFEST_PATH" in codes(ds.verify(root, CP))


def test_manifest_with_bad_hash_detected(root):
    _append(root, "received/x.pdf,nothash,2026-01-01,received,")
    assert "MANIFEST_HASH" in codes(ds.verify(root, CP))


def test_manifest_duplicate_with_other_hash_detected(root, tmp_path):
    ds.add(root, CP, make_file(tmp_path, "a.pdf", b"x"), "received")
    _append(root, "received/a.pdf,%s,2026-01-01,received," % ("b" * 64))
    assert "DUPLICATE" in codes(ds.verify(root, CP))


def test_damaged_manifest_header_detected(root):
    with open(_manifest_path(root), "w", encoding="utf-8", newline="") as fh:
        fh.write("path,hash\n")
    assert "MANIFEST_HEADER" in codes(ds.verify(root, CP))


def test_cli_end_to_end(tmp_path):
    r = str(tmp_path / "d")
    src = make_file(tmp_path, "a.pdf", b"x")
    other = make_file(tmp_path, "a.pdf", b"y", sub="in2")
    assert run("init", r, CP).returncode == 0
    assert run("add", r, CP, src, "--direction", "received").returncode == 0
    assert run("add", r, CP, src, "--direction", "received").returncode == 0      # idempotent
    res = run("add", r, CP, other, "--direction", "received")
    assert res.returncode == 1 and "FAIL EXISTS_DIFFERENT" in res.stdout
    assert run("verify", r, CP).returncode == 0
    (Path(r) / CP / "received" / "a.pdf").write_bytes(b"changed")
    res = run("verify", r, CP)
    assert res.returncode == 1 and "FAIL CHANGED" in res.stdout
    assert run("add", r, CP, str(tmp_path / "nope"), "--direction", "sent").returncode == 2
    assert run("add", r, CP, src, "--direction", "bogus").returncode == 2
    assert run().returncode == 2


def test_help_and_selftest():
    assert run("--help").returncode == 0
    r = run("--selftest")
    assert r.returncode == 0, r.stdout
    assert not any(l.startswith("FAIL") for l in r.stdout.splitlines()) and r.stdout.count("PASS SELFTEST") >= 15


# ------------------------------------------------- adversarial review additions
def _link_dir(target, link):
    """Make *link* a directory link to *target*: symlink, or a junction on Windows. Skip if neither works."""
    try:
        os.symlink(target, link, target_is_directory=True)
        return
    except (OSError, NotImplementedError, AttributeError):
        pass
    try:
        import _winapi
        _winapi.CreateJunction(target, link)
    except Exception:
        pytest.skip("cannot create a directory link on this system")


def test_direction_folder_that_is_a_link_is_refused(root, tmp_path):
    """received/ replaced by a link must not make add write outside the dossier."""
    outside = tmp_path / "outside"
    outside.mkdir()
    received = Path(root) / CP / "received"
    received.rmdir()
    _link_dir(str(outside), str(received))
    src = make_file(tmp_path, "declaration.pdf", b"content A")
    res = ds.add(root, CP, src, "received")
    assert "LINK" in codes(res), res
    assert list(outside.iterdir()) == []
    assert manifest_rows(root) == []
    assert "LINK" in codes(ds.verify(root, CP))


def test_counterparty_folder_that_is_a_link_is_refused(tmp_path):
    outside = tmp_path / "elsewhere"
    assert not codes(ds.init(str(outside), CP))
    r = tmp_path / "dossiers"
    r.mkdir()
    _link_dir(str(outside / CP), str(r / CP))
    src = make_file(tmp_path, "declaration.pdf", b"content A")
    assert "LINK" in codes(ds.add(str(r), CP, src, "received"))
    assert not (outside / CP / "received" / "declaration.pdf").exists()
