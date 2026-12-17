---
name: locked-texts
description: Lock fixed texts (declaration templates, standard sentences, mail templates) with a SHA-256 manifest so any change is visible and deliberate, and verify the manifest before generating or sending anything that uses them. Use when you create or edit a template, generate a document from a template, or find the same legal-sounding sentence in several places.
---

# locked-texts

Standard sentences spread into many documents and messages without anyone approving them is a typical failure. The fix is a small set of locked files plus a hash check.

## When to use
- A text will be reused: declaration or statement template, standard paragraph, mail template.
- You are about to generate a document from a template.
- You want to edit a locked text, or you find a sentence copy-pasted across files.

## Steps
1. Put each reusable text in its own file in one folder, for example `texts/`. One concept per file; file name says what it is. Never paste the sentence elsewhere; documents include or reference the file.
2. A person reviews the files: content, sources cited, nothing stronger than the file demonstrates.
3. Lock:
   `python core/scripts/lock_texts.py lock texts/ locks.sha256`
   This writes lines `<sha256>  <relative path>` (sha256sum format). Commit the manifest with the texts.
4. Before generating or sending anything from a template:
   `python core/scripts/lock_texts.py verify texts/ locks.sha256`
   Stop on any failure.
5. To change a text on purpose: edit it, have a person re-review, run `lock` again, and append a row to the communications or documents register saying what changed, who approved, and the new hash.
6. The unit of release is the template file plus its hash, not the script that uses it. Generators call `verify` themselves and refuse to run on a mismatch.
7. Documents already generated from an older text are inventoried; correct them in place (one current version) and note it in the register.

## Never
- Run `lock` to silence a failing `verify` without a person reviewing what changed.
- Edit a locked text inline in a draft or a document; change the file.
- Let the agent approve a text: approval is the person's act (skill `human-release`).
- Lock a text you cannot support with a cited source; unsupported claims do not become safe by being locked.
- Add a new file to the folder and leave it out of the manifest.

## Check
```
python core/scripts/lock_texts.py verify texts/ locks.sha256
```
Expected: `PASS` and exit 0 when every listed hash matches. A changed or missing file gives `FAIL` and exit 1. Re-run `lock` after adding a file so it is listed. Paste the output before generating. `python core/scripts/lock_texts.py --selftest` must exit 0.

## Example
A template `texts/standard-closing.txt` is edited to add one sentence. `verify` returns FAIL for that file. The agent reports the diff, and a person decides: accept (re-lock and register the change) or revert.
