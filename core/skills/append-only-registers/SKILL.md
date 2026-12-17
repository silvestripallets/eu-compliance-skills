---
name: append-only-registers
description: Keep compliance registers (communications, documents, requests, closed items) as append-only CSV files with a hash chain; correct mistakes by adding rows; one register per purpose; check paths after any rename. Use when you log a sent message, a received document or a decision, when a register row is wrong, or before renaming or moving files that registers refer to.
---

# append-only-registers

A register is evidence. Evidence is never rewritten; it is extended.

## When to use
- You record an event: message sent, document received, release, decision.
- A row is wrong, outdated or duplicated.
- You, or someone else, rename, move or reorganise folders.
- Two agents or people write to the same register.

## Format
`register.csv`: free columns first (documented for that register), last two columns `prev_hash,row_hash`.
`row_hash = sha256(prev_hash + "|" + all other fields joined by "|")`. The first row has `prev_hash` of 64 zeros. Edit, delete or reorder any row and the chain breaks.

## Steps
1. One register per purpose. Do not mix axes:
   - `communications`: messages, with proof of sent or received.
   - `documents`: files with hash and read status.
   - `requests`: what was asked of counterparties and the reply status.
   - `closed`: what is finished, with reason.
   Write the column list for each at the top of a short `REGISTERS.md`, once.
2. Create the file with a header line: your free columns, then `prev_hash,row_hash`.
3. Append a row:
   `python core/scripts/register_append.py communications.csv --values "C-0007,2026-02-01,ORD-0001 reply,sent,sent-folder copy,note"`
   Values are the free columns in order; the script fills the two hashes. Quote values that contain commas.
4. Correct by adding a row, never by editing: new id, a column or note naming the id it corrects (`corrects:C-0003`), and the new truth. Readers take the latest row for an id and see the history above it.
5. Refer to other things by id (`F-001`, `C-0007`, counterparty code), not by file path. Where a path is unavoidable, put it in a column that you can test.
6. Write only after reading the current end of the file; never rewrite the whole file; add your own rows, close your own items. Include a `who` column when more than one agent or person writes.
7. Before and after renaming or moving anything: do not move until every reference is updated. Then list each path-bearing column and test that each path exists (command in [references/path-check.md](references/path-check.md)). Fix by appending correction rows.
8. Record "sent" only with proof (sent-folder copy). A register row ahead of reality, or behind it, is an error to fix by appending.

## Never
- Open the CSV in a spreadsheet and save it over the original (it can alter quoting and line endings; use the script).
- Delete a row, or "tidy" a register.
- Change `prev_hash` or `row_hash` by hand.
- Keep one big register for everything, or several registers with the same purpose.
- Log an invented or assumed event (sent, received, read) without evidence.
- Rename folders first and "fix the registers later".
- Use these registers to rate, rank or watch people. Owners and dates are there to finish work. If someone asks for that, stop and put it to a person: it is a different use of the data and of the AI tool, and the law on AI at work and on monitoring workers must be read first.

## Check
```
python core/scripts/register_check.py communications.csv
```
Expected: `PASS` and exit 0 for an intact chain. After an edit, deletion or reordering: `FAIL`, exit 1, naming the first broken row. Run it for every register before closing a session and paste the output. Both scripts accept `--selftest`.

## Example
Row 5 says `sent` but no sent copy exists. Do not edit row 5. Append row 8: `C-0005,...,correction,corrects:C-0005,no sent copy found on 2026-02-02,...`, then open an item for the owner to check.
