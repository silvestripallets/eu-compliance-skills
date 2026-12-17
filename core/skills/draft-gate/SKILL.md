---
name: draft-gate
description: Run the draft gate and paste its output before telling anyone a draft is ready; write message bodies without promises; keep draft, sent, received and read as four separate states. Use when you prepare any message or document for a customer, supplier, colleague or authority, or when you are about to write "ready", "done" or "sent".
---

# draft-gate

A draft is ready when the gate output says so, not when it reads well. The gate is read-only and sends nothing.

## When to use
- You prepared text or attachments for anyone outside your own team.
- You are about to say "ready for review", "ready to send" or "sent".
- You are reporting what happened to a message.

## The four states (never merge them)
| State | Proof |
|---|---|
| `draft` | The draft exists in the mail client or document system, in the right thread and sender. A text file on disk is only a draft text. |
| `sent` | A copy in the sent folder, or equivalent proof. No proof, not sent. |
| `received` | The counterparty's message or file is saved with a hash. Silence is not receipt. |
| `read` | A reading note exists saying what the document states and does not state. Received is not read. |

Record `sent` only with proof. Only a person sends (skill `human-release`).

## Steps
1. Collect what the message must answer: list every question or request in the incoming message and map each to a sentence or an attachment.
2. Look up what you would otherwise ask (skill `source-first`, `ask-only-what-they-know`).
3. Write the body:
   - Produce the document and attach it in the same message. If you cannot produce it, say in one concrete sentence what is missing. No dates you cannot keep.
   - No promises: not "in preparation", "we will send", "as soon as", "shortly", "to follow", in any language you write in. Do not reply at all with an acknowledgement that adds nothing.
   - One current version. Correct documents in place; no "Rev. 2", no "replaces the one dated", no "available on request".
   - Every compliance word (see `compliance_words` in `gate.yaml`) and every claim matched by `claim_patterns` ("deforestation-free", "complies with", "below applicable limits", "not intentionally added", "reasonably assumed", "available on request", a test report) is followed by `[fact:ID]` pointing at a `VERIFIED`, non-expired fact. The gate is a safety net that recognises known formulas; it does not prove that a text holds no unsupported statement. Every round of testing has found new formulas, so the patterns find wording, not meaning: a claim in other words still needs a fact, and a person rereads the draft before release. Every statement about the product carries a `[fact:ID]`, whether or not a pattern would have caught it. A sentence that says something is NOT available ("no third-party test report is available") is honest, but it needs a fact too: the `[fact:ID]` of an `absence` fact in `facts.csv` that a named person declared (scope, quoted declaration, date; 60-day expiry). An ordinary fact does not back it, and an absence fact backs nothing else. If no person has declared the absence, ask one, or say concretely what is missing without naming a document. Remove the tag from the final text only after the gate passes, if your process requires clean text.
   - No placeholders, `TODO`, or bracketed gaps left in.
4. Save as `DRAFT.txt` with header lines `To:`, `Cc:`, `Bcc:`, `Subject:`, then a blank line and the body. Put attachments in a folder.
5. Run the gate (below). Paste the full output into your report.
6. Any `FAIL`: the draft is not ready. Fix the text, not `gate.yaml`, and rerun. Read every `WARN` and answer it in the report.
7. Report with the output pasted, the four-state status, the attachments with hashes, and what a person must decide.

## Never
- Say "ready" without pasted gate output, or with a `FAIL`.
- Loosen `gate.yaml` or delete a finding to get a pass.
- Paraphrase a banned phrase to dodge the check; remove the promise.
- Put an internal address in `To`, `Cc` or `Bcc` if `deny_recipients` lists it.
- Describe a draft as sent, or a received file as read.

## Check
```
python core/scripts/draft_gate.py DRAFT.txt --config gate.yaml --facts facts.csv --attachments ./attachments [--strict]
```
Expected: `PASS` lines and exit 0 means the draft passed. Exit 1 means FAIL: not ready. Exit 2 means the gate did not run (bad path, bad config): fix and rerun; do not treat as a pass. Config keys: [references/gate-config.md](references/gate-config.md). Run `python core/scripts/draft_gate.py --selftest` after changing config or script; it must exit 0.

## Example
`examples/` holds `gate.yaml`, a clean draft and a draft with planted defects (fictional).
```
python core/scripts/draft_gate.py core/skills/draft-gate/examples/draft-ok.txt --config core/skills/draft-gate/examples/gate.yaml --facts core/skills/fact-states/examples/facts.csv --attachments core/skills/draft-gate/examples/attachments --today 2026-02-01
python core/scripts/draft_gate.py core/skills/draft-gate/examples/draft-fail.txt --config core/skills/draft-gate/examples/gate.yaml --today 2026-02-01
```
The first exits 0. The second exits 1 (promise, placeholder, banned recipient, compliance word without a fact tag, version wording). Fact F-001 carries a fixed verification date, so the example is run with `--today 2026-02-01`; without that flag the gate correctly reports the fact as expired once its window has passed. `tests/test_skill_examples.py` runs both commands on every CI run.
