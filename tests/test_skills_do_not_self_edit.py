"""No skill may tell an agent to rewrite a skill.

A correction from one user must not change the shared method. The agent drafts a proposal and a person
opens it. This test reads every SKILL.md and fails if one points at a skill-editing tool or tells the
agent to update a skill by itself.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FORBIDDEN = [
    (re.compile(r"skill-creator", re.I), "names a skill-editing tool"),
    (re.compile(r"skillopt", re.I), "names a skill-optimising tool"),
    (re.compile(r"(update|edit|rewrite|amend|improve)\s+(this|the|that|any)\s+skill\b", re.I),
     "tells the agent to change a skill"),
    (re.compile(r"permanent\s+update\s+to\s+(this|the)\s+skill", re.I), "asks for a permanent skill update"),
    (re.compile(r"self-improvement", re.I), "adds a self-improvement rule"),
]


def skill_files():
    return sorted(
        list((ROOT / "core" / "skills").glob("*/SKILL.md"))
        + list((ROOT / "plugins").glob("*/skills/*/SKILL.md"))
    )


def self_edit_problems(text):
    return [why for pattern, why in FORBIDDEN if pattern.search(text)]


def test_there_are_skills_to_check():
    assert len(skill_files()) >= 15


def test_no_skill_tells_the_agent_to_rewrite_a_skill():
    found = {}
    for path in skill_files():
        problems = self_edit_problems(path.read_text(encoding="utf-8"))
        if problems:
            found[str(path.relative_to(ROOT))] = problems
    assert not found, found


def test_planted_self_improvement_rule_is_caught():
    planted = (
        "## Self-Improvement Rule\n"
        "Any time the user corrects your output, ask whether that should become a permanent update "
        "to the skill, then use skill-creator to update the SKILL.md.\n"
    )
    problems = self_edit_problems(planted)
    assert "adds a self-improvement rule" in problems
    assert "names a skill-editing tool" in problems
    assert "asks for a permanent skill update" in problems


def test_a_plain_skill_text_is_not_flagged():
    plain = "Run the check, paste the output, and open an item for each answer nobody knows."
    assert self_edit_problems(plain) == []


def test_the_rule_is_written_down_where_users_and_contributors_read_it():
    skills_readme = (ROOT / "core" / "skills" / "README.md").read_text(encoding="utf-8")
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "do not rewrite themselves" in skills_readme
    assert "never edits a skill" in agents.lower() or "never edit a skill" in agents.lower()
