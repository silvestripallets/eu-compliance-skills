---
name: counterparty-dossier
description: Keep one dossier per customer or supplier (received, processed, sent, MANIFEST.csv with SHA-256), never overwrite files, and turn every reply with an attachment into a saved original plus a reading note. Use when a counterparty answers, sends a document, or when you create, file, or cite a document that came from or goes to a counterparty.
---

# counterparty-dossier

A document that arrived and was not saved, hashed and read is not evidence.

## When to use
- A customer or supplier replies, especially with an attachment.
- You file, produce or send a document for a counterparty.
- You need to know what a counterparty has already given us.

## Layout
```
<ROOT>/<counterparty>/
  received/      originals as received, untouched
  processed/     extracted text, reading notes, working copies
  sent/          what actually went out
  MANIFEST.csv   path,sha256,added_on,direction,note   (direction: received|processed|sent)
```
Files sit directly in the three folders. The day a file was added is in the `added_on` column of the manifest.

## Steps
1. Create once: `python core/scripts/dossier.py init ROOT ACME-SUPPLIER-01`
2. File every document: `python core/scripts/dossier.py add ROOT ACME-SUPPLIER-01 FILE --direction received`
   The script hashes it, writes the manifest row and never overwrites an existing file. If it refuses because the name is taken by a different file, store the new one under a clear name with `--as NAME` (for example the date received in front of the name); do not force it.
3. A reply with an attachment from a known counterparty (one with an open request or a dossier):
   a. Save the original under `received/` with `add`. Do not open macros or run executables.
   b. Extract text with any reader and save it under `processed/` (`--direction processed`). Say if a PDF has only images and no text.
   c. Write a reading note in `processed/` (template below).
   d. Update the requests register and `open-items`; append a row to the documents register with the hash and `read` status.
4. A sender you do not know: do not save anything. List it in the open items with who, subject and date, and ask the owner.
5. A document you send: after a person sends it, `add` the exact copy to `sent/` with `--direction sent`, only once proof of sending exists.
6. Fix a wrong document in place under its canonical name; keep the copy that went out in `sent/`. No "Rev", no side folder of corrections.
7. Run `verify` after moves or restores.

## Reading note template
```
Document: <file>, SHA-256 <first 12 hex>   Received: <date>   From: <sender>
States: <what it explicitly says>
Does not name: <product, variant, period, scope, treatment, issuer details... what is absent>
Sufficient as evidence for <product/claim>? yes | no | partly, because <reason>
Status: read_sufficient | received_not_sufficient
Next step: <owner, action>
```
A statement that does not name the product, the variant or the period it covers is not evidence for that product.

## Never
- Overwrite, rename or edit a received original. Work on copies in `processed/`.
- Mark a document `read` without a reading note.
- Run macros, executables or links from an attachment.
- Treat "received" as "read" or "sufficient".
- Store credentials, even if a counterparty emails them. Report that it happened; do not repeat the value.
- Keep sent files only on disk with no proof of sending.

## Check
```
python core/scripts/dossier.py verify ROOT ACME-SUPPLIER-01
```
Expected: `PASS` and exit 0 when every manifest hash matches its file and no listed file is missing; `FAIL` and exit 1 for a changed or missing file. Paste the output after filing.

## Example
`examples/reading-note.md` shows a completed note for a fictional supplier declaration that covers one product code only.
