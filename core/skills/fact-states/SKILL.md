---
name: fact-states
description: Record every compliance fact with a state (VERIFIED, INFERRED, MISSING), a primary source, a quoted excerpt with its SHA-256, and an expiry, in facts.csv. Use whenever a legal, supplier, product or certificate fact will appear in a declaration, a draft to a third party, or a status report, and whenever you are about to write "confirmed", "compliant" or "valid".
---

# fact-states

Every fact that can reach a third party or a declaration carries one of three states. The state travels with the fact into every report and draft.

## When to use
- You are about to state a legal, supplier, product or certificate fact in outgoing text or in a document.
- You find a value in a customer form, a professional's post, an old file or your own memory.
- A fact was checked a while ago and you are about to reuse it.

## States
| State | Meaning | Who may set it |
|---|---|---|
| `VERIFIED` | Read in a primary source by a named person, with quoted excerpt, hash and date | A person only |
| `INFERRED` | Probably true: from a secondary source, a pattern, a calculation, an advisor, your own reading | Agent or person |
| `MISSING` | Needed, no value yet | Agent or person |

The agent never writes `VERIFIED`. It proposes `INFERRED` with the candidate source and the exact excerpt; a person opens the source, checks, and sets `VERIFIED` plus `verified_by`.

## Steps
1. Add one row per claim to `facts.csv` (header required, UTF-8):
   `id,claim,status,source_url,locator,excerpt,excerpt_sha256,last_verified,verified_by,volatile,publishable`
2. For a proposed fact: `status=INFERRED`, put the candidate `source_url`/`locator`/`excerpt` if you have them, leave `verified_by` empty, `publishable=no`.
3. For a missing value: `status=MISSING`, leave `claim` and every other field empty (the checker fails a MISSING row that carries a value). Write what is needed and who can supply it in the open-items list under the same id (skill `open-items`).
4. A person verifies: opens `source_url`, copies the excerpt verbatim, computes the hash, fills `last_verified` (ISO date) and `verified_by`, sets `VERIFIED`.
   Hash of the stripped UTF-8 excerpt:
   `python -c "import hashlib,sys;print(hashlib.sha256(sys.argv[1].strip().encode('utf-8')).hexdigest())" "EXCERPT"`
5. Set `volatile=yes` for anything that changes: certificate status, consolidated legal texts, guidance pages, supplier status. Volatile facts expire sooner.
6. Reference facts in drafts as `[fact:ID]` right after the claim (skill `draft-gate`).
7. Re-verify before expiry. Default expiry is 90 days, 60 for volatile facts. An expired fact is treated as not verified.
8. Never edit a `VERIFIED` row to change its meaning. Add a new row with a new id and say in `claim` which id it replaces.

## Absence facts (optional columns `kind` and `scope`)
Sometimes the honest sentence is "no third-party test report exists for this product". No source can prove that, so a person declares it. Add the two optional columns to the header (`...,publishable,kind,scope`) and set `kind=absence` on the row:
- `claim`: what is absent ("No third-party test report exists for pallet ACME-001").
- `scope`: what the declaration covers: the product, the archive or mailbox that was searched, the day. Required.
- `excerpt` and `excerpt_sha256`: the person's own declaration, as written ("Jane Example checked the report archive of Example Pallets Ltd on 2026-05-20: ..."). Required, hashed like any excerpt.
- `verified_by`, `last_verified`: a named person and the day, as for any fact. An agent never writes this row as `VERIFIED`; it can propose it as `INFERRED` ("I found no report in the folder") and ask a person.
- `source_url` and `locator` are optional (an absence has nothing to link to); a `source_url` that is given must be https.
- It always expires on the short clock (60 days by default), whatever `volatile` says: a document may arrive tomorrow.
`draft_gate.py` lets only an absence fact back a sentence that says something is not available, and never lets it back a positive claim. A column left out, or an empty `kind`, means an ordinary fact (`kind=fact`).

## Never
- Present `INFERRED` as verified, in any wording ("confirmed", "checked", "valid", "in line with").
- Mark `VERIFIED` yourself, or copy a verifier name from a previous row.
- Write a date, article number, threshold or identifier from memory; copy it from the source into `excerpt`.
- Keep a `VERIFIED` row past its expiry without re-checking.
- Treat a customer's form, a post, or another company's summary as a primary source.
- Set `publishable=yes` on anything that is not `VERIFIED`.

## Check
```
python core/scripts/facts_check.py facts.csv [--today YYYY-MM-DD] [--max-age 90] [--volatile-age 60] [--strict]
```
Expected: lines `PASS|WARN|FAIL <CODE> <message>`, exit 0 when no FAIL. A `VERIFIED` row with no source, locator, excerpt, matching hash, date or verifier, or one older than its limit, is FAIL (exit 1). In any state, an excerpt whose stored hash does not match it is FAIL. Exit 2 means usage or file error: fix the call, do not read it as a pass. Paste the full output into your report.

## Example
`examples/facts.csv` holds a verified row, an inferred row and a missing row (fictional data). Run it with a fixed date so the result is repeatable:
```
python core/scripts/facts_check.py core/skills/fact-states/examples/facts.csv --today 2026-02-01
```
Report line for an inferred value: "Supplier scope: INFERRED (F-002), from a supplier email, not yet checked against the declaration itself."
