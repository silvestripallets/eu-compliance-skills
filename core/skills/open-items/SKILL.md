---
name: open-items
description: Keep one open-items list where every line has an owner, a next step and a due date, and write the daily report in a fixed shape (what was closed, at most five yes/no questions, expired decisions first). Use at the start and end of every session, when you leave, defer or close work, when a counterparty asks a direct question, or when writing a status report.
---

# open-items

Work that has no owner does not get done. The list is the single place where unfinished work lives.

## When to use
- You close, defer or leave any piece of work, including a draft waiting for a person.
- A counterparty asks you something directly.
- You write the daily or end-of-session report.
- You find something you cannot resolve without a person.

## The list
`ITEMS.csv`, columns: `id,item,owner,next_step,due,status`.
- `owner`: a named person or role, never "TBD" or "nobody".
- `next_step`: one concrete action, not "follow up".
- `due`: an ISO date.
- `status`: `open`, `waiting`, `done` (use your own extra values only if documented at the top of the list).
One list per project. Other files cite the id; they do not copy the state.

## Steps
1. At the start: read `ITEMS.csv`. Run the check below.
2. When you leave work unfinished, add or update a line before you finish. Re-read the file just before writing; change only your own lines; never rewrite the whole list (other agents may be writing).
3. A direct question from a counterparty always gets an owner, even when the answer is "no reply needed": write that decision and its reason in `next_step`.
4. When you close an item, set `done` and cite the evidence (register row, sent proof). Do not delete the line.
5. Daily report, in this order:
   - `Read up to <date and time>`: the true edge of what you checked. "Not checked" is written only with the concrete tool error copied in full and the perimeter you did not read. It never means "nothing new".
   - `Closed`: each item closed since the last report, one line each, with the evidence id.
   - `Expired decisions`: first and once, with the exact question and the effect of a further delay. Do not repeat them identically each day.
   - `Questions for you`: at most five, each answerable yes or no, each with a due date.
   - Nothing else. Drop recurring lines that never change.
6. If a ritual line in the report never changes, delete it from the template.

## Never
- Leave a line without owner, next step or due date.
- Write "TBD", "to be defined" or "soon".
- Say "no reply needed" without a written reason and owner.
- Report work as done that has no evidence.
- Ask more than five questions, or ask an open one ("what do you think?") where yes/no will do.
- Check mail or sources partly and report "no news".
- Use this list to rate, rank or watch people. Owners and dates are there to finish work. If someone asks for that, stop and put it to a person: it is a different use of the data and of the AI tool, and the law on AI at work and on monitoring workers must be read first.

## Check
```
python core/scripts/open_items.py ITEMS.csv --today YYYY-MM-DD
```
Expected: exit 0 with no FAIL. Missing owner or next step is `FAIL` (exit 1); an overdue due date is a `WARN` line. Paste the output in the report and address every WARN.

## Example
`examples/items.csv` (fictional) with one open item, one waiting, one overdue. Report fragment:
"Read up to 2026-02-02 09:10. Closed: I-0001 (reading note for supplier declaration, doc row D-0004). Expired: I-0003 (decision on advisor choice, due 2026-01-30). Question 1: send the filed declaration for ACME-001 to the customer, yes/no, by 2026-02-04?"
