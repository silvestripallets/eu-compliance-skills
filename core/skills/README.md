# Core method skills

Eleven small skills that give an AI agent a method for running an EU compliance file: sourced facts, honest states, no promises, no silent sends, no overwritten history. They carry no regulation conclusions; regime guides live in `plugins/`.

This is a working method, not legal advice.

## Index
| Skill | One line |
|---|---|
| `fact-states` | Every fact is VERIFIED, INFERRED or MISSING, with source, excerpt hash and expiry in `facts.csv`. |
| `source-first` | Read own records and the official text before asking anyone; cite act, article, link and retrieval date. |
| `draft-gate` | Run the gate and paste its output before saying "ready"; no promises; draft, sent, received and read stay apart. |
| `human-release` | Software generates, AI proposes, a person releases; wire the send-blocking hook because a skill cannot enforce itself. |
| `append-only-registers` | Hash-chained registers, corrections as new rows, one register per purpose, path check after renames. |
| `locked-texts` | SHA-256 manifest for fixed declarations and templates, verified before use. |
| `counterparty-dossier` | received / processed / sent folders with a hashed manifest, a reading note per received document. |
| `open-items` | One list with owner, next step and due date; daily report shape with at most five yes/no questions. |
| `ask-only-what-they-know` | Ask suppliers and customers only what only they can know. |
| `technical-file-by-family` | One technical file per product family; declare only on verified evidence; certificates support, never substitute. |
| `profile-intake` | Seven questions that produce `profile.yaml`; what the firm does with each product and flow is recorded as facts. |

Skills call the scripts in `core/scripts/` (Python 3.9+, standard library only); paths in each SKILL.md are relative to the repo root.

## Install in Claude Code
Copy the skill folders you want into a skills folder, keeping each folder name:
- Per project: `<project>/.claude/skills/<skill>/SKILL.md`
- Per user: `~/.claude/skills/<skill>/SKILL.md`

Copy `core/scripts/` into the project too (for example `core/scripts/` at the same relative path, or edit the commands). Claude Code picks up each skill from its `name` and `description`. Then wire the hook from `human-release/references/hook-setup.md`.

## Install in other agents
Skills are plain Markdown plus optional files, so any agent that reads instructions can use them:
1. Copy `core/skills/` (and `core/scripts/`) into the repository or a shared folder.
2. In the agent's instruction file (`AGENTS.md`, or the tool's equivalent), add a pointer, for example:
   ```
   Method skills are in core/skills/<name>/SKILL.md. Before drafting, reporting or declaring anything, read
   fact-states, source-first, draft-gate and human-release. Run the scripts named in each skill's Check section.
   ```
3. If the agent does not load skills by itself, read the relevant SKILL.md at the start of the task.

## What each user should know first
Give this to every person who works with the agent, and record the date.
- The agent can be wrong and can invent a source. Only a person marks a fact VERIFIED.
- A passed gate means "checked for known faults", not "correct".
- The send-blocking hook misses things (docs/LIMITS.md). Do not give the agent tools that can send.
- Ask your firm what must not be given to the tool, and who releases each kind of draft.
- If a tool refuses an action, report it. Do not work around it.

Keep the record. The first call creates the file with its columns; later rows need only `--values`:
```
python core/scripts/register_append.py ai-training.csv --header "date,recorded_by,users,content,given_by,note" --values "2026-02-01,operator,office staff,core skills briefing,A. Sample,fictional example"
```

## What a skill cannot do
A SKILL.md suggests. Hooks, deny lists and CI enforce, and only if you enable them. Treat each rule in these skills as advice until the matching script runs in your workflow and the hook is wired.

## Corrections: propose, do not rewrite
Skills do not rewrite themselves. When you correct the agent, or like an output and want it repeated, the agent asks whether the point is worth keeping, and only after your yes does it write it down:
- If it is specific to your firm (a tone, a supplier habit, a house format), it goes into your own files: `profile.yaml`, your gate configuration or your dossier notes. Never into a copy of a skill.
- If it would help everyone (a wrong step, a missing check, an unclear sentence), the agent drafts the text of an issue for the "Skill feedback" form, with fictional examples only. A person reads it and opens it.

A SKILL.md never tells the agent to edit a skill. `tests/test_skills_do_not_self_edit.py` fails if one does.
