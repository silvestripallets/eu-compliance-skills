"""Every script command quoted in a SKILL.md or guide must use only flags the script really has."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CMD = re.compile(r"python3? (?:\./)?core/scripts/(\w+)\.py([^`\n]*)")
FLAG = re.compile(r"(?<![\w-])(--[a-z][a-z-]*)")


PATTERNS = ("*.md", "core/skills/**/*.md", "plugins/**/*.md", "hooks/*.md", "adapters/**/*.md", "profile/*.md",
            "docs/*.md", "templates/**/*.md", "presets/**/*.md", "examples/**/*.md")


def _docs():
    for pattern in PATTERNS:
        yield from ROOT.glob(pattern)


SUBCOMMANDS = {"dossier": ("init", "add", "verify"), "lock_texts": ("lock", "verify"),
               "voice_file": ("check", "approve")}


def _help(script):
    """Help text of the script plus, for scripts with subcommands, the help of each subcommand."""
    path = str(ROOT / "core" / "scripts" / (script + ".py"))
    text = ""
    for sub in ((),) + tuple((s,) for s in SUBCOMMANDS.get(script, ())):
        r = subprocess.run([sys.executable, "-I", path, *sub, "--help"], capture_output=True, text=True, timeout=60)
        text += r.stdout + r.stderr
    return text


def _scan(docs, helps=None):
    """Return (number of quoted commands, list of problems) for the given Markdown files."""
    helps = {} if helps is None else helps
    problems = []
    seen = 0
    for doc in docs:
        name = doc.relative_to(ROOT) if ROOT in doc.parents else doc.name
        for line_no, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):
            for m in CMD.finditer(line):
                script, args = m.group(1), m.group(2)
                if not (ROOT / "core" / "scripts" / (script + ".py")).exists():
                    problems.append("%s:%d unknown script %s" % (name, line_no, script))
                    continue
                seen += 1
                if script not in helps:
                    helps[script] = _help(script)
                for flag in set(FLAG.findall(args)):
                    if flag not in helps[script]:
                        problems.append("%s:%d %s has no flag %s" % (name, line_no, script, flag))
    return seen, problems


def test_quoted_commands_use_existing_scripts_and_flags():
    seen, problems = _scan(sorted(set(_docs())))
    assert seen > 10, "expected the docs to quote script commands"
    assert not problems, "\n".join(problems)


def test_the_readmes_and_the_contributing_guide_are_scanned():
    docs = {d.relative_to(ROOT).as_posix() for d in _docs()}
    for name in ("README.md", "README.it.md", "CONTRIBUTING.md", "templates/README.md", "hooks/README.md",
                 "docs/VALIDATION.md"):
        assert name in docs, name + " is not covered by the command check"


def test_a_wrong_flag_or_script_in_a_document_is_caught(tmp_path):
    """Planted defects: a flag the script does not have, and a script that does not exist."""
    doc = tmp_path / "guide.md"
    doc.write_text("Run `python core/scripts/facts_check.py facts.csv --no-such-flag`.\n"
                   "Then `python core/scripts/no_such_script.py --help`.\n"
                   "And `python core/scripts/facts_check.py facts.csv --today 2026-01-01` is fine.\n", encoding="utf-8")
    seen, problems = _scan([doc])
    assert seen == 2
    assert any("has no flag --no-such-flag" in p for p in problems)
    assert any("unknown script no_such_script" in p for p in problems)
    assert len(problems) == 2
