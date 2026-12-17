# Design and interface contract (v0.1)

This file is the contract every contributor and agent works against. It is public.

## What the repo is
Skills (SKILL.md) and small stdlib-only scripts that give an AI agent the **method** for running an EU compliance file without common failure modes: unsourced claims, stale dates, promises instead of work, silent sends, overwritten history. It starts from PPWR (Reg. (EU) 2025/40) and EUDR (Reg. (EU) 2023/1115) for manufacturers and primary-sector firms in Italy and the EU.

It is **not legal advice**. v0.1 ships **no dated legal conclusions** (no application dates, no scope verdicts, no thresholds). Regulation guides contain only: where to read (regulation, chapter, article pointers verified against the official text), what questions to ask, what evidence to collect. Every pointer carries a retrieval date.

## Principles (enforced by scripts and tests)
1. Every fact has a state: `VERIFIED`, `INFERRED`, `MISSING`. Only a human may mark `VERIFIED`. An inferred value is never presented as verified.
2. Every `VERIFIED` fact has a primary source URL, a locator (article/section), a quoted excerpt, the SHA-256 of that excerpt, a date and the name of the person who checked. It expires (default 90 days, volatile facts 60).
3. The software generates, the AI proposes, a person releases. No script sends, signs or releases anything. Drafts are never "sent" and never confused with sent or received.
4. Registers are append-only (hash chain). Corrections are new rows.
5. Fixed texts that a person has approved (declarations, adopted templates) are locked with SHA-256 manifests; changing them must be a visible, deliberate act. The templates shipped in `templates/` are starting points, not approved texts: lock your own copy after you adopt it.
6. Each counterparty has a dossier: `received/`, `processed/`, `sent/`, `MANIFEST.csv` with hashes. Files are never overwritten.
7. Open items list has an owner and a next step; no "TBD".
8. No promises in outgoing text ("in preparation", "we will send"): produce the document or say concretely what is missing.
9. Ask counterparties only what only they can know.
10. Read the official source first; do not ask consultants or suppliers what the law or the web already answers.

## Layout
```
core/skills/<skill>/SKILL.md      method skills
core/scripts/*.py                 Python 3.9+, stdlib only
plugins/<regime>/skills/<skill>/SKILL.md   regime guides (ppwr, eudr, ispm15-fitok, epr-conai, ai-act)
presets/<preset>/                 data scaffolding only (no conclusions)
profile/                          questionnaire + schema + sample profile
adapters/csv/                     the only adapter in v0.1
templates/                        printable A4 HTML templates + STYLE.md (neutral theme, no declarations)
examples/synthetic/templates/     the templates filled with fictional data
examples/synthetic/               fictional data and expected outputs
tests/                            pytest; "must fail" cases for every gate
.github/workflows/ci.yml
```

## Shared formats
- **facts.csv** (UTF-8, header required): `id,claim,status,source_url,locator,excerpt,excerpt_sha256,last_verified,verified_by,volatile,publishable`, plus the optional columns `kind` (`fact`, the default, or `absence`: a person's declaration that something does not exist) and `scope` (what an absence covers; required for one). An absence fact needs no URL, expires on the short clock and backs only a sentence that says something is not available.
  - `status` in VERIFIED|INFERRED|MISSING. `last_verified` ISO date. `volatile` yes|no. `publishable` yes|no.
  - `excerpt_sha256` = SHA-256 hex of the UTF-8 excerpt string (stripped of leading/trailing whitespace).
- **register.csv**: first columns are free (documented per register), last two are `prev_hash,row_hash`; `row_hash = sha256(prev_hash + "|" + all other fields joined by "|")`; first row prev_hash = `0`*64.
- **outbound-voice.md** (`profile/outbound-voice.template.md`, `examples/synthetic/outbound-voice.md`): one Markdown file per company that describes tone only. Line 1 is fixed. A short header (`schema_version: 1`, `status`, `owner`, `approved_by`, `default_lang`) ends at the first blank line, then one `## lang:<code>` block per language. At most 80 lines, UTF-8 without BOM, LF endings. The body holds no addresses, signature names, banned-phrase lists, customer names, prices, codes, quantities, paths or personal data (`voice_file.py check` looks for the patterns). `knowledge_source` and `visibility` are not part of version 1.
- **outbound-voice.register.csv**: a register with the columns `date,approved_by,lang,voice_sha256,expires,prev_hash,row_hash`, in the same chain as other registers. The fingerprint is the SHA-256 of the common part of the file (everything outside `## lang:` blocks) followed by one language block, with blank lines ignored. Approving a second language leaves the first valid. A row is added only by `voice_file.py approve`, run by a person at a terminal. The head of the chain is printed and the person keeps it outside the repository.
- **MANIFEST.csv** (dossier): `path,sha256,added_on,direction,note` where direction in received|processed|sent.
- **locks.sha256**: lines `<sha256>  <relative path>` (sha256sum format).
- **profile.yaml**: restricted YAML subset: `key: value` pairs, one-level lists (`- item`), `#` comments, no anchors, no nesting beyond one list level. Parsed by `core/scripts/miniyaml.py`.
- **gate.yaml**: same subset; keys: `forbidden_phrases` (list), `placeholder_patterns` (list of regex), `deny_recipients` (list), `allow_recipient_domains` (list), `compliance_words` (list), `claim_patterns` (list of regex, case-insensitive), `claim_exceptions` (list of regex: a hit wholly inside is dropped), `absence_patterns` (list of regex: a claim hit inside needs a fact of kind `absence`), `banned_version_words` (list).

## Script CLIs (exit codes: 0 pass, 1 FAIL, 2 usage/IO error; WARN lines never change the exit code unless `--strict`)
All scripts: `--help`, `--selftest` (runs built-in planted defects and exits 0 only if each defect is detected), output lines `PASS|WARN|FAIL <CODE> <message>`.

| Script | Purpose |
|---|---|
| `miniyaml.py` | module + `--selftest` |
| `facts_check.py FACTS.csv [--today YYYY-MM-DD] [--max-age 90] [--volatile-age 60] [--strict]` | validates facts rules above |
| `draft_gate.py DRAFT.txt [--config gate.yaml] [--facts facts.csv] [--attachments DIR] [--strict]` | checks a draft: promises, placeholders, unresolved TODOs, banned version words, recipients (header lines `To:`/`Cc:`/`Bcc:`), compliance words and claims matched by `claim_patterns` must be followed by `[fact:ID]` pointing at a VERIFIED non-expired fact, mentioned attachments exist |
| `register_append.py REGISTER.csv --values "a,b,c"` / `register_check.py REGISTER.csv` | append-only chain; check detects edits, deletions, reordering |
| `voice_file.py check FILE --register REG --lang CODE [--expect-head H \| --head-file F] [--today DATE] [--denylist FILE]` / `voice_file.py approve FILE --register REG --lang CODE --name NAME [--head-out F]` | `check` reports the state of the voice file for one language: line 1, encoding, structure, body filter, row in the register, fingerprint, approver, expiry, head. `approve` needs a terminal, asks the person to type a name, normalises the file and appends one register row. It sends nothing |
| `draft_gate.py ... --voice FILE --voice-register REG --voice-lang CODE (--voice-head H \| --voice-head-file F)` | optional group on the draft gate: the draft is refused when the voice file for that language is not approved, changed, expired or its head does not match. Without `--voice` nothing changes |
| `precommit_check.py [--staged \| --history] [--gitleaks] [--root DIR]` | looks for private-data patterns in staged changes (default) or in every added line of the history; `--history` also refuses author and committer addresses that are not noreply addresses; `hooks/git/pre-commit` runs `--staged --gitleaks` |
| `lock_texts.py lock DIR MANIFEST` / `lock_texts.py verify DIR MANIFEST` | SHA-256 manifest of locked texts |
| `dossier.py init ROOT COUNTERPARTY` / `dossier.py add ROOT COUNTERPARTY FILE --direction received\|processed\|sent` / `dossier.py verify ROOT COUNTERPARTY` | dossier with no-overwrite and hashes |
| `open_items.py ITEMS.csv [--today DATE]` | columns `id,item,owner,next_step,due,status`; FAIL on missing owner/next_step; WARN overdue |
| `block_send_hook.py` | Claude Code PreToolUse hook: reads hook JSON from stdin, exits 2 with a message when the tool name or command looks like a send (configurable patterns); exits 0 otherwise |
| `profile_check.py PROFILE.yaml` | validates the profile against `profile/schema.md` rules |
| `csv_adapter.py MAPPING.yaml INPUT.csv [--out OUT.csv]` | maps a company's CSV export to the normalized product-list CSV |
| `render_template.py` | fills a `templates/*.html` file from a CSV row or restricted YAML; HTML-escapes values; FAILS on any unfilled `{{placeholder}}` or unknown field |
| `check_html.py` | lints a template or a filled document: no external resources, no scripts, `lang`, `@page`, table headers, heading order |

Some scripts add flags beyond this table (for example `--today`, `--header`, `--expect-rows`); each script's `--help` is authoritative, and `tests/test_skill_commands.py` checks that the commands quoted in the docs only use flags that exist.

## What scripts cannot do
A SKILL.md suggests; hooks and CI enforce, and only if the user enables them. The README says so plainly.

## Privacy rules for contributors
No real company, customer, supplier, person, address, email, order or credential data. Examples are fictional (use company names like "Example Pallets Ltd", domains `example.com`/`example.org`, codes `ACME-001`). Run `gitleaks` and the repo's `tests/test_no_private_data.py` before every push.
