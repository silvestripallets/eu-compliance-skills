"""Tests for lock_texts.py. Files are created under tmp_path only (never committed fixtures),
so a Windows checkout with CRLF conversion cannot disturb them."""
import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "core" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import lock_texts as lt  # noqa: E402


def run(*args):
    env = dict(os.environ, PYTHONUTF8="1")
    return subprocess.run([sys.executable, str(SCRIPTS / "lock_texts.py"), *args], capture_output=True,
                          text=True, encoding="utf-8", env=env)


def codes(results, level="FAIL"):
    return {c for lv, c, _ in results if lv == level}


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


@pytest.fixture
def locked(tmp_path):
    d = tmp_path / "texts"
    put(d / "declaration.md", b"Declaration of Example Pallets Ltd\n")
    put(d / "sub" / "clause.txt", b"Clause 1\n")
    put(d / "logo.png", b"\x89PNG\x00\x01")
    manifest = tmp_path / "locks.sha256"
    assert not codes(lt.lock(str(d), str(manifest)))
    return d, manifest


def test_manifest_is_sha256sum_format(locked):
    d, manifest = locked
    lines = manifest.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 3
    sha = hashlib.sha256(b"Clause 1\n").hexdigest()
    assert "%s  sub/clause.txt" % sha in lines
    assert lines == sorted(lines, key=lambda l: l.split("  ", 1)[1])


def test_clean_verify_passes(locked):
    d, manifest = locked
    res = lt.verify(str(d), str(manifest))
    assert not codes(res) and "VERIFIED" in codes(res, "PASS")


def test_modified_text_detected(locked):
    d, manifest = locked
    put(d / "declaration.md", b"Declaration of Example Pallets Ltd, amended\n")
    assert "MODIFIED" in codes(lt.verify(str(d), str(manifest)))


def test_modified_binary_detected(locked):
    d, manifest = locked
    put(d / "logo.png", b"\x89PNG\x00\x02")
    assert "MODIFIED" in codes(lt.verify(str(d), str(manifest)))


def test_missing_file_detected(locked):
    d, manifest = locked
    (d / "sub" / "clause.txt").unlink()
    assert "MISSING" in codes(lt.verify(str(d), str(manifest)))


def test_unlisted_file_warns_and_fails_when_strict(locked):
    d, manifest = locked
    put(d / "extra.md", b"slipped in\n")
    assert "UNLISTED" in codes(lt.verify(str(d), str(manifest)), "WARN")
    assert "UNLISTED" in codes(lt.verify(str(d), str(manifest), strict=True))


def test_crlf_checkout_is_not_an_edit_but_binary_bytes_are_exact(locked):
    d, manifest = locked
    put(d / "declaration.md", b"Declaration of Example Pallets Ltd\r\n")
    assert not codes(lt.verify(str(d), str(manifest)))
    put(d / "logo.png", b"\x89PNG\x00\x01\r\n")
    assert "MODIFIED" in codes(lt.verify(str(d), str(manifest)))


def test_lock_refuses_to_overwrite_without_update(locked):
    d, manifest = locked
    before = manifest.read_bytes()
    put(d / "declaration.md", b"changed\n")
    assert "EXISTS" in codes(lt.lock(str(d), str(manifest)))
    assert manifest.read_bytes() == before


def test_update_lists_every_change(locked):
    d, manifest = locked
    put(d / "declaration.md", b"changed\n")
    put(d / "new.md", b"new\n")
    (d / "sub" / "clause.txt").unlink()
    res = lt.lock(str(d), str(manifest), update=True)
    warns = {(c, m.split(":")[-1].strip().split(" ")[0]) for lv, c, m in res if lv == "WARN"}
    assert ("CHANGED", "declaration.md") in warns
    assert ("ADDED", "new.md") in warns
    assert ("REMOVED", "sub/clause.txt") in warns
    assert not codes(lt.verify(str(d), str(manifest)))


def test_malformed_manifest_detected(locked, tmp_path):
    d, _ = locked
    bad = tmp_path / "bad.sha256"
    bad.write_text("this is not a manifest\n", encoding="utf-8")
    assert "MALFORMED" in codes(lt.verify(str(d), str(bad)))


@pytest.mark.parametrize("path", ["../outside.txt", "/etc/hosts", "C:/x.txt", "a/../../b.txt", "a\\b.txt"])
def test_unsafe_manifest_paths_detected(locked, tmp_path, path):
    d, _ = locked
    bad = tmp_path / "bad.sha256"
    bad.write_text("%s  %s\n" % ("a" * 64, path), encoding="utf-8")
    assert "UNSAFE_PATH" in codes(lt.verify(str(d), str(bad)))


def test_duplicate_entry_detected(locked, tmp_path):
    d, _ = locked
    bad = tmp_path / "bad.sha256"
    bad.write_text("%s  declaration.md\n%s  declaration.md\n" % ("a" * 64, "b" * 64), encoding="utf-8")
    assert "DUPLICATE" in codes(lt.verify(str(d), str(bad)))


def test_empty_manifest_and_empty_dir_fail(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    empty = tmp_path / "empty.sha256"
    empty.write_text("", encoding="utf-8")
    assert "EMPTY" in codes(lt.verify(str(d), str(empty)))
    assert "EMPTY" in codes(lt.lock(str(d), str(tmp_path / "m.sha256")))


def test_manifest_inside_the_directory_is_not_listed(tmp_path):
    d = tmp_path / "texts"
    put(d / "a.md", b"A\n")
    manifest = d / "locks.sha256"
    lt.lock(str(d), str(manifest))
    assert "locks.sha256" not in manifest.read_text(encoding="utf-8")
    assert not codes(lt.verify(str(d), str(manifest), strict=True))


def test_missing_directory_or_manifest_is_a_usage_error(tmp_path):
    with pytest.raises(lt.Usage):
        lt.verify(str(tmp_path / "nope"), str(tmp_path / "m"))
    with pytest.raises(lt.Usage):
        lt.verify(str(tmp_path), str(tmp_path / "nope.sha256"))


def test_cli_exit_codes(tmp_path):
    d = tmp_path / "t"
    put(d / "a.md", b"A\n")
    m = tmp_path / "m.sha256"
    assert run("lock", str(d), str(m)).returncode == 0
    assert run("verify", str(d), str(m)).returncode == 0
    assert run("lock", str(d), str(m)).returncode == 1          # refuses to overwrite
    put(d / "a.md", b"B\n")
    r = run("verify", str(d), str(m))
    assert r.returncode == 1 and "FAIL MODIFIED" in r.stdout
    assert run("verify", str(d), str(tmp_path / "nope")).returncode == 2
    assert run().returncode == 2


def test_help_and_selftest():
    assert run("--help").returncode == 0
    r = run("--selftest")
    assert r.returncode == 0, r.stdout
    assert not any(l.startswith("FAIL") for l in r.stdout.splitlines()) and r.stdout.count("PASS SELFTEST") >= 10


# ------------------------------------------------- adversarial review additions
def test_manifest_inside_the_directory_is_skipped_whatever_the_case_of_its_path(tmp_path):
    """On a case-insensitive file system LOCKS.sha256 and locks.sha256 are one file."""
    d = tmp_path / "texts"
    put(d / "declaration.md", b"Declaration of Example Pallets Ltd\n")
    manifest = d / "locks.sha256"
    assert not codes(lt.lock(str(d), str(manifest)))
    other = d / "LOCKS.SHA256"
    if not other.exists():
        pytest.skip("case-sensitive file system: the two names are different files")
    res = lt.verify(str(d), str(other), strict=True)
    assert not codes(res), res
    assert "locks.sha256" not in lt.list_files(str(d), str(other))
    assert not codes(lt.lock(str(d), str(other), update=True))
    assert "locks.sha256" not in manifest.read_text(encoding="utf-8").lower().replace("# ", "")


def test_manifest_given_through_a_relative_detour_is_still_skipped(tmp_path):
    d = tmp_path / "texts"
    put(d / "declaration.md", b"Declaration of Example Pallets Ltd\n")
    manifest = d / "locks.sha256"
    assert not codes(lt.lock(str(d), str(manifest)))
    detour = str(d / "sub" / ".." / "locks.sha256")
    assert lt.list_files(str(d), detour) == ["declaration.md"]
