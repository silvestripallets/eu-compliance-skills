"""Run the example commands that the SKILL.md files promise, with a fixed date.

If a script flag or an example file drifts away from what a skill says, this test fails.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "core" / "scripts"
SKILLS = ROOT / "core" / "skills"
TODAY = "2026-02-01"


def run(script, *args):
    return subprocess.run(
        [sys.executable, "-I", str(SCRIPTS / script), *map(str, args)],
        cwd=str(ROOT), capture_output=True, text=True, timeout=60,
    )


def test_fact_states_example_passes():
    r = run("facts_check.py", SKILLS / "fact-states/examples/facts.csv", "--today", TODAY)
    assert r.returncode == 0, r.stdout + r.stderr


def test_fact_states_example_expires_later():
    r = run("facts_check.py", SKILLS / "fact-states/examples/facts.csv", "--today", "2027-02-01")
    assert r.returncode == 1 and "FACTS_EXPIRED" in r.stdout


def test_draft_gate_ok_example_passes():
    r = run(
        "draft_gate.py", SKILLS / "draft-gate/examples/draft-ok.txt",
        "--config", SKILLS / "draft-gate/examples/gate.yaml",
        "--facts", SKILLS / "fact-states/examples/facts.csv",
        "--attachments", SKILLS / "draft-gate/examples/attachments",
        "--today", TODAY,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert not [line for line in r.stdout.splitlines() if line.startswith("WARN ")]


def test_draft_gate_fail_example_fails():
    r = run(
        "draft_gate.py", SKILLS / "draft-gate/examples/draft-fail.txt",
        "--config", SKILLS / "draft-gate/examples/gate.yaml",
        "--today", TODAY,
    )
    assert r.returncode == 1
    for code in ("GATE_PROMISE", "GATE_PLACEHOLDER", "GATE_VERSION", "GATE_RECIPIENT_DENIED", "GATE_COMPLIANCE_NO_FACT"):
        assert code in r.stdout, code


def test_synthetic_examples_with_fixed_date():
    ok = run("draft_gate.py", ROOT / "examples/synthetic/draft.good.txt",
             "--config", ROOT / "examples/synthetic/gate.yaml",
             "--facts", ROOT / "examples/synthetic/facts.sample.csv", "--today", "2026-12-12")
    bad = run("draft_gate.py", ROOT / "examples/synthetic/draft.bad.txt",
              "--config", ROOT / "examples/synthetic/gate.yaml",
              "--facts", ROOT / "examples/synthetic/facts.sample.csv", "--today", "2026-12-12")
    assert ok.returncode == 0, ok.stdout
    assert bad.returncode == 1


# ------------------------------------------------- adversarial review additions
def _fenced_blocks(path):
    """Text of every ``` fenced block in a Markdown file."""
    blocks, cur = [], None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("```"):
            if cur is None:
                cur = []
            else:
                blocks.append("\n".join(cur) + "\n")
                cur = None
        elif cur is not None:
            cur.append(line)
    return blocks


def test_profile_shape_shown_in_the_intake_skill_passes_the_profile_check(tmp_path):
    """An agent that copies the profile shown in the skill must get a file the checker accepts."""
    skill = SKILLS / "profile-intake/SKILL.md"
    shapes = [b for b in _fenced_blocks(skill) if "\nproducts:" in "\n" + b or b.startswith("company")]
    assert len(shapes) == 1, "expected one profile.yaml example in the skill"
    p = tmp_path / "profile.yaml"
    p.write_text(shapes[0], encoding="utf-8", newline="")
    r = run("profile_check.py", p)
    assert r.returncode == 0, r.stdout + r.stderr


def test_intake_skill_names_every_required_profile_key():
    text = (SKILLS / "profile-intake/SKILL.md").read_text(encoding="utf-8")
    for key in ("sector", "size_class", "role_in_supply_chain", "erp", "output_formats", "countries", "products"):
        assert "`%s`" % key in text, key


def test_dossier_skill_shows_the_layout_the_script_really_writes(tmp_path):
    """dossier.py stores files directly under received/, processed/ and sent/: the skill must not
    promise dated subfolders that the script cannot create."""
    text = (SKILLS / "counterparty-dossier/SKILL.md").read_text(encoding="utf-8")
    assert "<YYYY-MM-DD>/" not in text
    assert "--as" in text
    src = tmp_path / "declaration.pdf"
    src.write_bytes(b"fictional")
    root = tmp_path / "dossiers"
    assert run("dossier.py", "init", root, "ACME-SUPPLIER-01").returncode == 0
    assert run("dossier.py", "add", root, "ACME-SUPPLIER-01", src, "--direction", "received").returncode == 0
    assert (root / "ACME-SUPPLIER-01" / "received" / "declaration.pdf").is_file()
    other = tmp_path / "other" / "declaration.pdf"
    other.parent.mkdir()
    other.write_bytes(b"another fictional file")
    assert run("dossier.py", "add", root, "ACME-SUPPLIER-01", other, "--direction", "received").returncode == 1
    r = run("dossier.py", "add", root, "ACME-SUPPLIER-01", other, "--direction", "received", "--as", "declaration-second.pdf")
    assert r.returncode == 0, r.stdout + r.stderr
