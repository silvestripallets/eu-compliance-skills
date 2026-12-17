# Installation

Three ways to use the repository. All need Python 3.9 or later for the scripts (standard library only). The tests need `pytest`.

Which level of use you reach depends on what you wire up: the skills alone only suggest; the scripts, the hook and CI enforce. See "Four levels of use" in the [README](../README.md).

## 1. Claude Code (marketplace)

```
/plugin marketplace add silvestripallets/eu-compliance-skills
/plugin install core@eu-compliance-skills
```

Regime guides are separate plugins. Install the ones you need:

```
/plugin install ppwr@eu-compliance-skills
/plugin install eudr@eu-compliance-skills
/plugin install ispm15-fitok@eu-compliance-skills
/plugin install epr-conai@eu-compliance-skills
/plugin install ai-act@eu-compliance-skills
```

The skills run the scripts with commands such as `python core/scripts/draft_gate.py ...`, relative to the root of your project. A plugin install does not put `core/scripts/` into your project. Clone the repository, or copy the folder `core/scripts/` into your project at the same relative path, or change the commands. The skills are written for the first.

Then wire the hook: copy the entry from `hooks/claude-settings.example.json` into your project's `.claude/settings.json` and test it as described in `hooks/README.md`. Do not skip the live test.

## 2. Other agents: copy the skills

1. Copy each folder of `core/skills/` into your agent's skills folder, keeping the folder names. For a regime guide, copy `plugins/<regime>/skills/<regime>-guide/` the same way.
2. Copy `core/scripts/` into your project.
3. If the agent does not load skills by itself, add a pointer to your own `AGENTS.md` (or the tool's equivalent instruction file):

```
Method skills are in core/skills/<name>/SKILL.md. Before drafting, reporting or declaring anything,
read fact-states, source-first, draft-gate and human-release. Run the scripts named in each skill.
```

The `AGENTS.md` at the root of this repository is for people who change the repository. Do not copy it into your project as is.

## 3. Scripts without an agent

Clone the repository and run the scripts from its root. Each has `--help` and `--selftest`.

```
git clone https://github.com/silvestripallets/eu-compliance-skills.git
cd eu-compliance-skills
python core/scripts/facts_check.py examples/synthetic/facts.sample.csv --today 2026-12-12
python core/scripts/draft_gate.py examples/synthetic/draft.good.txt --config examples/synthetic/gate.yaml --facts examples/synthetic/facts.sample.csv --today 2026-12-12
```

To run the repository's own tests:

```
python -m pip install pytest
python -m pytest tests -q
```

## Notes for Linux and macOS

- Use `python3` if `python` is not on your path, in every command and in the hook settings (`"command": "python3"`).
- Scripts are plain Python files; no executable bit is needed.

## Notes for Windows

- Use `py` or `python`, whichever works in your shell. In the hook settings use the same command.
- The scripts read and write UTF-8. If you see garbled accents in the console, set `PYTHONUTF8=1` (PowerShell: `$env:PYTHONUTF8 = "1"`). CI sets it too.
- Keep the repository on a local drive. Hash manifests and registers use LF line endings; `.gitattributes` makes git check files out that way. If an editor converts them to CRLF, `lock_texts.py verify` and the register check will report a change.
- Paths in the skills use forward slashes. They work in PowerShell and in `cmd`.
- Python 3.9 is the lowest tested version; CI runs 3.9 and 3.13 on Ubuntu and Windows.

## Update

For the marketplace install, update the plugins from Claude Code's plugin manager. For a clone, `git pull` and run the tests. Read the [CHANGELOG](../CHANGELOG.md) first: a new version may change a file format.

## Remove

Uninstall the plugins from Claude Code, remove the copied skill folders and the hook entry from `.claude/settings.json`.
