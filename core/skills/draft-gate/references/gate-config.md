# gate.yaml

Restricted YAML subset: `key: value`, one-level lists with `- item`, `#` comments. No nesting, no anchors.

| Key | Type | Used for |
|---|---|---|
| `forbidden_phrases` | list | Promise and wait phrases, in every language you write in. Keep the list wide: a false positive costs one line, a false negative costs a relationship. |
| `placeholder_patterns` | list of regex | Unfinished text: `TODO`, bracketed gaps, template markers. |
| `deny_recipients` | list | Addresses that must never appear in `To:`, `Cc:`, `Bcc:` (for example an internal mailbox). |
| `allow_recipient_domains` | list | If set, external recipients must belong to these domains (typically the counterparty's domain from the thread). |
| `compliance_words` | list | Words that assert conformity or validity. Each occurrence must be followed by `[fact:ID]`. |
| `claim_patterns` | list of regex | Claims a word list cannot hold, matched without regard to case: no deforestation, "complies with", limits and substances, "not intentionally added", "reasonably assumed", "available on request", a test report. The defaults cover English, Italian and German; a key in your file replaces them, so copy the defaults before you add to them. Each match must be followed by `[fact:ID]` in the same sentence. It matches patterns, not meaning. |
| `claim_exceptions` | list of regex | Wording that names a thing instead of claiming it. A hit wholly inside a match is dropped: a limit quoted as a datum, only as the subject at the start of its sentence ("the legal limit is 100 mg/kg"; after a verb it is a claim about the product), and the name of a document ("declaration of conformity"). The rest of the sentence is checked as before. Add an exception only for wording you have read in your own drafts and judged harmless; keep it narrow, because an exception can hide a claim. |
| `absence_patterns` | list of regex | Sentences that say something is not available ("no test report is available", "non è disponibile un rapporto di prova", "es liegt kein Prüfbericht vor"). A claim hit inside one needs `[fact:ID]` of a fact of kind `absence` (see the `fact-states` skill), and an absence fact backs only such a sentence. Only test reports are covered by the defaults. |
| `banned_version_words` | list | Wording that signals versioning or replacement of earlier documents. |

## Tuning rules
- Add phrases when a bad message gets through; never remove them to pass.
- Put the counterparty domain in `allow_recipient_domains` per draft, not globally.
- Keep one `gate.yaml` per project so every agent and person uses the same rules.
- After every change run `--selftest`.

## Known limits
The gate matches known phrases. It does not see implied promises, wrong facts without a tag, or a wrong attachment of the right name. A person reads the final text.
