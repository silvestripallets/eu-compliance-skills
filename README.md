# eu-compliance-skills

Skills and small scripts that give an AI agent a method for running an EU compliance file: every fact has a source, claims expire, drafts are checked before anyone calls them ready, and a person releases whatever leaves the company. It starts with packaging (PPWR), deforestation due diligence (EUDR), wood packaging marking (ISPM 15 / FITOK) and Italian packaging EPR and the CONAI contribution. A fifth guide covers the EU AI Act, for a firm that uses AI tools for this or any other work.

Italian version: [README.it.md](README.it.md). Version 0.1.0, not yet tagged. Not legal advice.

## Who it is for

Manufacturers and primary-sector firms in Italy and the EU that already use an AI agent (Claude Code or a similar tool) for compliance paperwork: supplier declarations, customer questionnaires, technical files, registers. Someone in the firm owns the file and signs off. The repo gives that person's agent a fixed way of working, so that mistakes already known are easier to catch.

## What it is not

- It is not legal advice and does not replace a lawyer, a consultant or the authority.
- Version 0.1 contains no dated legal conclusions: no application dates, thresholds or sanctions, and no verdict on whether a regime covers your product. The regime guides say where to read, what to ask and what evidence to collect. The answers come from the official text, read by a person.
- It does not decide scope for you. A guide never says "this applies to you" or "this does not".
- It does not tell you whether the EU AI Act concerns your firm. A firm that uses an AI agent for its paperwork may have duties of its own under [Regulation (EU) 2024/1689](https://eur-lex.europa.eu/eli/reg/2024/1689/oj/eng), which has since been [amended](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng). The `ai-act` guide says where to read, what to ask and what to record. Whether there are duties, and which, is for the firm to read in the official text and for a lawyer to confirm.
- It does not send, sign or declare anything. [docs/LIMITS.md](docs/LIMITS.md) lists everything it cannot do.

## No warranty, and who checks

This is free material, given as it is. Its text and code were written with an AI agent. The authors do not warrant that it is correct, complete, current or fit for your case. The pointers were collected by an AI agent and no person has verified them. Before you rely on anything, a person in your firm reads the official text and decides. To the extent the law allows, the authors are not liable for loss arising from the use of this repository. This does not limit liability for wilful misconduct or gross negligence, or any other liability that the law does not allow to be excluded.

## Failure modes it targets

The first three examples run on the fictional data in `examples/synthetic/`. The last two use a tool name and a throwaway register, shown below. The dates are pinned with `--today` so the output is the same when you run it.

### Unsourced claims

A draft says the pallet is "in conformity with the standard" and cites a fact that is only a guess. The gate refuses it, because only a VERIFIED fact can back a compliance word. The command is the third one under Quick start (`draft.bad.txt`):

```
FAIL GATE_COMPLIANCE_NO_FACT line 11: compliance word 'compliant' without a following [fact:ID] in the same sentence
FAIL GATE_COMPLIANCE_FACT_INVALID line 14: compliance word 'in conformity' is cited with unusable fact(s): [fact:ACME-003-TREAT] fact is INFERRED, not VERIFIED
```

### Stale dates

A fact checked in November is still in the file in March. Verified facts expire (90 days, 60 for volatile ones):

```
python core/scripts/facts_check.py examples/synthetic/facts.sample.csv --today 2027-03-01
FAIL FACTS_EXPIRED line 2 (ACME-001-MAT): verified 101 days ago, limit is 90 days (expired 2027-02-19)
```

### Promises instead of work

"The declaration is in preparation and we will send it as soon as possible" tells the customer nothing. The same gate run flags it, in English and in Italian, and expects the document or a concrete statement of what is missing:

```
FAIL GATE_PROMISE line 16: promise/waiting phrase 'in preparation' - produce the document or say concretely what is missing
FAIL GATE_PROMISE line 17: promise/waiting phrase 'vi invieremo' - produce the document or say concretely what is missing
```

### Silent sends

A hook for Claude Code refuses tools that send or publish and lets draft-creation tools through. It is a safety net, not a security boundary ([hooks/README.md](hooks/README.md) says where it leaks):

```
python core/scripts/block_send_hook.py --check mcp__mail__send_draft
FAIL BLOCK tool name 'mcp__mail__send_draft' looks like a send ((^|_)send(?!er|_as(_|$)))
```

### Overwritten history

Registers are CSV files with a hash chain, and corrections are new rows. Create a register, add a second row, edit the first row by hand, then check it:

```
python core/scripts/register_append.py comms.csv --header "date,actor,action" --values "2026-12-01,alex,draft saved"
python core/scripts/register_append.py comms.csv --values "2026-12-02,alex,sent by jane"
python core/scripts/register_check.py comms.csv
FAIL HASH row 1: row_hash does not match the row content (row was edited)
```

The last line is what the check prints after the edit. Before the edit it prints `PASS CHAIN 2 rows` and the head hash.

## Install

### Claude Code

```
/plugin marketplace add silvestripallets/eu-compliance-skills
/plugin install core@eu-compliance-skills
```

Add a regime guide when you need one: `ppwr`, `eudr`, `ispm15-fitok`, `epr-conai` or `ai-act`, for example `/plugin install ppwr@eu-compliance-skills`.

The skills call the scripts by the path `core/scripts/...`. Clone this repository, or copy `core/scripts/` into your project, so those commands resolve. The hook needs one more step: [hooks/README.md](hooks/README.md).

### Other agents

Copy the folders in `core/skills/` into your agent's skills folder, keeping the folder names, and copy `core/scripts/` next to your project. If the agent does not load skills by itself, add a pointer to your own `AGENTS.md` (or the tool's equivalent):

```
Method skills are in core/skills/<name>/SKILL.md. Before drafting, reporting or declaring anything,
read fact-states, source-first, draft-gate and human-release. Run the scripts named in each skill.
```

The `AGENTS.md` in this repository is for people who work on the repo, not for your project. More detail, with Windows and Linux notes: [docs/INSTALL.md](docs/INSTALL.md).

## Quick start

Python 3.9 or later, standard library only. From the repository root:

```
python core/scripts/facts_check.py examples/synthetic/facts.sample.csv --today 2026-12-12
python core/scripts/draft_gate.py examples/synthetic/draft.good.txt --config examples/synthetic/gate.yaml --facts examples/synthetic/facts.sample.csv --today 2026-12-12
python core/scripts/draft_gate.py examples/synthetic/draft.bad.txt --config examples/synthetic/gate.yaml --facts examples/synthetic/facts.sample.csv --attachments examples/synthetic --today 2026-12-12
```

The first two exit with 0. The third lists 22 failures, ends with a summary line and exits with 1, which is what a bad draft should do. Every script has `--help` and `--selftest`; the self-test plants defects and exits 0 only if each one is caught.

Without `--today` the scripts use the current date, and the sample facts will expire in 2027.

### On your own file

The commands above run on fictional data. For your own file, start your agent in your project and ask it to run the `profile-intake` skill. It first asks what reached your desk (a customer request, a letter from an authority, your own audit), then seven short questions, and writes `profile.yaml`, which `profile_check.py` checks. The skills never send, sign or publish anything.

Skills do not rewrite themselves. If you correct the agent, it can draft a note for the "Skill feedback" form, and a person decides whether to open it. See [core/skills/README.md](core/skills/README.md).

## Four levels of use

| Level | What you do | What you get |
|---|---|---|
| 0 Read | Install the skills. The agent reads them. | A better method on paper. Nothing is enforced. |
| 1 Check | Run the scripts at the end of each task and paste the output into the report. | Known defect patterns caught before a draft goes out. |
| 2 Fit | Fill in your `profile.yaml`, pick or write a preset, map your ERP export with the CSV adapter, keep registers, dossiers and locked texts. | The method works on your own products and counterparties. |
| 3 Enforce | Wire the send-blocking hook, deny send-capable tools in your permissions, run the tests and the privacy scan in CI. | Checks that run outside the model. |

A SKILL.md only suggests. Levels 1 to 3 add checks that do not depend on the agent remembering. Even at level 3 the hook is a safety net that an agent allowed to edit your settings can switch off, so the safest setup gives the agent no send-capable tools at all.

## Tone of outgoing e-mail (optional)

A company can keep one file, `outbound-voice.md`, that says how it writes e-mail: register, length, how it says no, and the openings and closings of each language. It holds tone only. The hard rules (promises, version labels, claims of conformity, who signs, which mailbox is used, open commitments) stay in the release layer, that is the draft gate, the hook and `profile.yaml`, and they win over the file. The file is not proof of conformity and gives nobody authority.

1. Copy [profile/outbound-voice.template.md](profile/outbound-voice.template.md), fill it in (at most 80 lines, about twenty minutes) and keep `status: draft`. An agent may write a draft of it. It may not approve it.
2. A person reads the whole file, sets `status: approved`, writes their own name in `approved_by` and runs the approve command at a terminal. The command rewrites the file as UTF-8 without BOM and with LF line ends, adds one row to a hash-chained register and prints the head of the chain. It sends nothing. Keep that head outside the repository: print it, or send it to yourself by hand.
3. Before a draft goes out, run the check. Without the head you kept, the check fails on purpose, because a row added to the register by someone with write access cannot be seen without it.

```
python core/scripts/voice_file.py approve outbound-voice.md --register outbound-voice.register.csv --name "Alex Example" --lang en --head-out ../private-notes/outbound-voice.head.txt
python core/scripts/voice_file.py check examples/synthetic/outbound-voice.md --register examples/synthetic/outbound-voice.register.csv --lang en --head-file examples/synthetic/outbound-voice.head.txt --today 2026-12-14
python core/scripts/draft_gate.py DRAFT.txt --voice outbound-voice.md --voice-register outbound-voice.register.csv --voice-lang en --voice-head-file ../private-notes/outbound-voice.head.txt
```

Each language has its own block and its own approval row. A draft in a language without an approved block is refused: there is no fallback and no machine translation, and the language is never guessed from the text. An approval lasts at most 90 days. The check also refuses a file with a changed first line, a BOM or CRLF, more than 80 lines, an address, a name in a signature role, a list of banned phrases, a customer name, a price, a code or quantity with a unit, a network path or personal data in its body. Those are patterns, not meaning.

Read [docs/LIMITS.md](docs/LIMITS.md) before you rely on it. In short: the gate checks a text draft. It does not stop a message from being sent from Outlook, Gmail or an ERP, and it does not check attachments. The path in this version is to copy the approved draft into your mail program. The scripts keep no credentials for mail or ERP systems and open no connection.

## Use case: a fictional wooden packaging maker

This case is invented. Example Pallets Ltd does not exist, and its data is in `examples/synthetic/`. It is not a customer and no real company is described.

Example Pallets Ltd makes pallets, collars and crates in softwood and plywood, and buys boards from four suppliers. An office employee uses an agent to answer a customer's product questionnaire and to start files for the packaging and wood regimes.

1. The agent runs the seven-question intake and writes `profile.yaml` (checked by `profile_check.py`). What the firm does with each product is recorded per product, as facts, and no legal role is decided for the company as a whole.
2. The ERP export (semicolon-separated, German column names) goes through `csv_adapter.py` and becomes the normalized product list. The adapter reports the column it did not map and the product whose origin country is empty.
3. For each regime the agent opens the guide, reads the official text it points to, and records what it learned in `facts.csv` as INFERRED, with the link, the locator and the quoted excerpt.
4. The customer asks whether pallet ACME-001 meets a specification. A person opens the source, reads the clause and marks that fact VERIFIED with their own name.
5. The agent drafts the answer. The gate passes it only because each claim cites a VERIFIED fact. The country of origin is missing, so the draft says what is missing and who can supply it.
6. A person reads the draft and sends it. The agent never sends.

## Validation

The tests and the self-tests of every script run in CI on Linux and Windows with Python 3.9 and 3.13. Every gate has tests that must fail on a planted defect. A weekly job re-runs the facts check on the pointer tables of the plugins and probes that their links still answer.

These runs document behaviour on synthetic cases. They do not show that your own file is correct: that needs your own verification, against the official text, by a person. No independent legal review and no third-party evaluation exist yet. What is tested, what is not, and how to add a case: [docs/VALIDATION.md](docs/VALIDATION.md).

## Status and roadmap

Version 0.1.0 is method only: eleven core skills, five regime guides with article pointers (all INFERRED, none verified by a person), a wood-pallet preset, a profile questionnaire, one CSV adapter, printable HTML templates for reports and requests (`templates/`) and the scripts.

- v0.2: a pilot with outside companies, and a memo of verified claims before any dated calendar is published. A date, a threshold or a scope statement enters the repo only as a VERIFIED fact with a person's name on it.
- Later: an MCP server or API, only if there is real demand. 0.1 has none.

## Report a wrong or stale source

A pointer that no longer matches the official text is the most useful issue you can open. Use the form "Wrong or stale source" at https://github.com/silvestripallets/eu-compliance-skills/issues/new/choose and give the file, the claim, the primary source link, what the text actually says and the date you read it. For leaked private data, or a flaw in a script or hook, follow [SECURITY.md](SECURITY.md) instead.

## Contributing and licences

See [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md). Code is Apache-2.0 ([LICENSE](LICENSE)); content is CC-BY-4.0 ([LICENSE-CONTENT](LICENSE-CONTENT)); [LICENSES.md](LICENSES.md) says which path is which. EU and Italian legal texts are linked, never copied.
