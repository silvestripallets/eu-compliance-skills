"""Tests for core/scripts/miniyaml.py (restricted YAML subset)."""
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "core", "scripts")
sys.path.insert(0, SCRIPTS)

import miniyaml  # noqa: E402
from miniyaml import MiniYamlError, as_list, dumps, load, loads  # noqa: E402

SCRIPT = os.path.join(SCRIPTS, "miniyaml.py")


def run_cli(*args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, encoding="utf-8")


def test_scalars_and_types():
    d = loads("a: hello world\nb: 12\nc: 1.5\nd: true\ne: false\nf: null\ng: ~\nh: yes\ni: 007\nj:\n")
    assert d == {"a": "hello world", "b": 12, "c": 1.5, "d": True, "e": False, "f": None, "g": None,
                 "h": "yes", "i": "007", "j": None}


def test_quotes_and_escapes():
    d = loads("a: 'it''s'\nb: \"x\\ty\\\\z\"\nc: '\\[MISSING\\]'\nd: \"\\[kept\\]\"\ne: 'a: b'\n")
    assert d["a"] == "it's"
    assert d["b"] == "x\ty\\z"
    assert d["c"] == "\\[MISSING\\]"
    assert d["d"] == "\\[kept\\]"  # unknown escapes stay literal so regexes survive
    assert d["e"] == "a: b"


def test_comments():
    d = loads("# top\na: 1  # trailing\nb: 'x # y'  # real comment\nc: x#y\nitems:\n  # inside\n  - one  # c\n  - 'two # not'\n")
    assert d == {"a": 1, "b": "x # y", "c": "x#y", "items": ["one", "two # not"]}


def test_lists_indented_or_not():
    d = loads("a:\n- x\n- y\nb:\n    - z\n")
    assert d == {"a": ["x", "y"], "b": ["z"]}


def test_bom_and_crlf():
    assert loads("\ufeffa: 1\r\nb:\r\n  - x\r\n") == {"a": 1, "b": ["x"]}


def test_as_list():
    assert as_list(None) == []
    assert as_list("x") == ["x"]
    assert as_list(["x", "y"]) == ["x", "y"]


TRICKY = ["a: b", "# not comment", "'quoted'", "x #y", "true", "123", "1.5", "null", "", "  spaced ",
          "line\nbreak", "it's", '"dq"', "[x]", "{y}", "-dash", "\\[MISSING\\]", "tab\there", "end:", "~",
          "\u00fcn\u00efcode K\u00fcrze", "@at", "`tick", "007", "- item"]


def test_round_trip_scalars_and_lists():
    data = {"k%d" % i: s for i, s in enumerate(TRICKY)}
    data["lst"] = list(TRICKY)
    data.update({"n": 5, "f": 2.5, "b": False, "t": True, "z": None})
    assert loads(dumps(data)) == data


def test_round_trip_file(tmp_path):
    p = tmp_path / "x.yaml"
    data = {"name": "Example Pallets Ltd", "codes": ["ACME-001", "ACME: 002"]}
    miniyaml.dump(data, str(p))
    assert load(str(p)) == data


def test_dumps_rejects_what_it_cannot_represent():
    with pytest.raises(MiniYamlError):
        dumps({"a": []})
    with pytest.raises(MiniYamlError):
        dumps({"a": {"b": 1}})
    with pytest.raises(MiniYamlError):
        dumps({"bad key": 1})
    with pytest.raises(MiniYamlError):
        dumps({"a": [["nested"]]})


# ---- must fail: every rejected construct, with the right line number -------
BAD = [
    ("nested mapping", "a: 1\n  b: 2\n", 2),
    ("tab indentation", "a:\n\t- x\n", 2),
    ("duplicate key", "a: 1\nb: 2\na: 3\n", 3),
    ("anchor", "a: &x 1\n", 1),
    ("alias", "a: *x\n", 1),
    ("tag", "a: !!str 1\n", 1),
    ("flow list", "a: [1, 2]\n", 1),
    ("flow mapping", "a: {b: 1}\n", 1),
    ("block scalar", "a: |\n  text\n", 1),
    ("folded scalar", "a: >\n  text\n", 1),
    ("unterminated single quote", "a: 'oops\n", 1),
    ("unterminated double quote", 'a: "oops\n', 1),
    ("list item without key", "- x\n", 1),
    ("list item after blank start", "\n\n- x\n", 3),
    ("mapping inside list", "a:\n  - b: c\n", 2),
    ("nested list", "a:\n  - - x\n", 2),
    ("text after closing quote", "a: 'x' y\n", 1),
    ("line without colon", "a: 1\njust text\n", 2),
    ("colon glued to value", "a:b\n", 1),
    ("bad key", "bad key: 1\n", 1),
    ("document marker", "---\na: 1\n", 1),
    ("empty list item", "a:\n  -\n", 2),
    ("list item after scalar value", "a: 1\n  - x\n", 2),
    ("flow list as list item", "a:\n  - [x]\n", 2),
]


@pytest.mark.parametrize("name,text,line", BAD, ids=[b[0] for b in BAD])
def test_must_fail_rejects_with_line_number(name, text, line):
    with pytest.raises(MiniYamlError) as ei:
        loads(text)
    assert ei.value.line == line
    assert str(ei.value).startswith("line %d:" % line)


def test_cli_parses_file(tmp_path):
    p = tmp_path / "p.yaml"
    p.write_text("name: Example Pallets Ltd\ncodes:\n  - ACME-001\n", encoding="utf-8")
    r = run_cli(str(p))
    assert r.returncode == 0
    assert '"ACME-001"' in r.stdout


def test_cli_must_fail_on_syntax_error(tmp_path):
    p = tmp_path / "bad.yaml"
    p.write_text("a: 1\na: 2\n", encoding="utf-8")
    r = run_cli(str(p))
    assert r.returncode == 1
    assert r.stdout.startswith("FAIL YAML_SYNTAX")
    assert "line 2" in r.stdout


def test_cli_usage_and_io_errors(tmp_path):
    assert run_cli().returncode == 2
    assert run_cli(str(tmp_path / "missing.yaml")).returncode == 2


def test_cli_help():
    r = run_cli("--help")
    assert r.returncode == 0
    assert "--selftest" in r.stdout


def test_selftest_passes():
    r = run_cli("--selftest")
    assert r.returncode == 0, r.stdout
    assert "FAIL" not in r.stdout
    assert r.stdout.count("YAML_REJECT") >= 8


def test_selftest_detects_a_broken_parser(monkeypatch):
    """The selftest must report FAIL if the parser stops rejecting a planted defect."""
    original = miniyaml.loads

    def lax(text):
        if "&x" in text:  # pretend anchors are silently accepted
            return {}
        return original(text)

    monkeypatch.setattr(miniyaml, "loads", lax)
    results = miniyaml.run_selftest()
    assert any(level == "FAIL" and "anchor" in msg for level, _c, msg in results)


def test_main_selftest_returns_1_when_a_check_is_disabled(monkeypatch, capsys):
    assert miniyaml.main(["--selftest"]) == 0
    capsys.readouterr()
    original = miniyaml.loads
    monkeypatch.setattr(miniyaml, "loads", lambda t: {} if "*x" in t else original(t))   # aliases accepted
    assert miniyaml.main(["--selftest"]) == 1
    assert "FAIL YAML_REJECT alias" in capsys.readouterr().out
