# AGENTS.md

Working rules for any coding agent that changes this repository. The repository itself is described in `docs/DESIGN.md`; read it first. These rules are for people and agents who work on the repo. They are not instructions for the agent of a company that uses the skills.

## Hard rules

- Write no real company, customer, supplier, person, address, email address, order, price or credential. Examples are fictional: "Example Pallets Ltd", `example.com`, `example.org`, codes like `ACME-001`.
- Write no dated legal conclusion. No application date, deadline, threshold, rate, sanction or verdict on scope, in any file, unless it is a VERIFIED fact (see below) and the pull request names the person who verified it.
- Never mark a fact VERIFIED yourself. An agent may propose a fact as INFERRED. Only a person marks it VERIFIED, with their name and the date they read the source.
- Never edit a locked text. A file listed in a `locks.sha256` manifest changes only when the task is to change that text. Then run `python core/scripts/lock_texts.py lock DIR MANIFEST --update`, and say in the pull request which text changed and why.
- Never copy the text of an EU or Italian act into the repository. Link it. Quote only a short excerpt, and store its SHA-256 with the link, the locator and the retrieval date.
- Never send, publish, sign or release anything. Do not add a script that does.

## Code rules

- Scripts use the Python standard library only, and must run on Python 3.9 and later, on Linux and Windows.
- Every script keeps `--help` and `--selftest`. The self-test plants defects and exits 0 only if each one is caught. Exit codes: 0 pass, 1 FAIL, 2 usage or I/O error. Output lines start with `PASS`, `WARN` or `FAIL` and a code.
- Every new check ships with a test that must fail: a planted defect the check has to catch. A test that only shows the happy path is not enough.
- Do not weaken a check to make a test pass. If a test and a rule disagree, say so in the pull request.
- Keep UTF-8 and LF line endings. Hashes depend on them.

## Content rules

- A SKILL.md only suggests. Do not write in a skill or in the README that it enforces something. Enforcement comes from hooks and CI, and only when the user enables them.
- A SKILL.md never edits a skill. Do not add a self-improvement rule or point to a tool that rewrites skills (`tests/test_skills_do_not_self_edit.py` fails). A user's correction becomes a proposal drafted by the agent and opened by a person; see `core/skills/README.md`.
- Every normative pointer carries: primary source link, locator, quoted excerpt, SHA-256 of the excerpt, retrieval date. Without all five, leave the row out or mark it MISSING. In `plugins/*/sources.csv` the retrieval date of the INFERRED rows is recorded once per file, in `references/pointers.md` and `docs/sources-log.md`; `last_verified` stays empty until a person has verified the row.
- Run the `humanizer` skill on prose you write (README, docs, SKILL.md bodies): plain sentences, no hype, no emoji, no em dashes.
- English is the base language. `README.it.md` is a natural Italian translation of the README; keep the two in step.

## Before you finish

1. `python -m pytest tests -q` passes.
2. For each script you touched: `python core/scripts/<script>.py --selftest` exits 0.
3. Privacy scan: `python -m pytest tests/test_no_private_data.py -q` passes. If `private/denylist.txt` exists locally (it is gitignored), the scan also uses it. Never commit that file.
4. Every command you quote in a document was run, and its flags were checked with `--help`.
5. `git status` shows only files the task allowed. Do not commit or push unless the task says so.

## Layout

See `docs/DESIGN.md`. In short: skills in `core/skills/` and `plugins/*/skills/`, scripts in `core/scripts/`, presets in `presets/`, fictional data in `examples/synthetic/`, tests in `tests/`.
