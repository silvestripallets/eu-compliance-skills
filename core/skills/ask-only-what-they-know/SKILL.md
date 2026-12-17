---
name: ask-only-what-they-know
description: Decide what to ask suppliers, customers and consultants, and what to look up instead. Ask only what only they can know; never ask what the law, official guidance, the web, the ERP or the dossier already answers. Use before writing any question to an external party or before sending a questionnaire.
---

# ask-only-what-they-know

Every question costs the other side time and shows how well you prepared. A wasted question can also hand them a reason to charge, delay or stop answering.

## When to use
- You are about to write a question or a questionnaire to a supplier, customer, consultant, laboratory or authority.
- A draft contains more than two questions.
- You are tempted to ask "what do we need to do?".

## What only they can know (ask)
- Which product code, variant and period their statement or document really covers.
- Which lot or batch went into which delivery, and their own records.
- Identifiers they hold: their own operator or registration number, the reference of a filing they made, the document number of something they issued.
- What treatments, additives or processes they apply, and whether tests exist and who holds them.
- Who in their organisation put the product on the market, or imported it, for a given flow.
- Whether a certificate they hold is currently valid, with its own validity date.

## What you must look up (never ask)
- What a regulation requires, what a term means, which article applies, what the dates are: read the official text (skill `source-first`).
- Anything in your ERP, dossier, registers or earlier mail threads.
- Public registers, the counterparty's public website, a published certificate list.
- A legal conclusion about their role or yours: that is decided from sources and with advisors, not by asking the counterparty to define it.
- A general "are you compliant?" Ask for the specific document instead.
- Credentials, logins, passwords: never request them, and never repeat ones received.

## Steps
1. List the questions you have. For each, tick one: in the text or guidance? in our records? on their public site? only they know?
2. Delete every question where one of the first three applies; do the lookup and cite it.
3. Merge what remains into one message. State what you already checked ("we read X and Y; the remaining point is Z").
4. Make each question easy to answer: name the code, the order, the document; ask for a yes/no, a number, a file, or a short fill-in.
5. If their answer is a document, apply `counterparty-dossier`. If no question survives, send nothing.
6. Record what you asked in the requests register and an open item with a due date.

## Never
- Ask a consultant or supplier to explain a rule you have not read yourself.
- Send questions you could answer with a search.
- Send a questionnaire with open-ended essays when a single document would do.
- Promise in the same message ("we will come back to you"); see `draft-gate`.

## Check
Before sending, paste the question table into your report: question, where you looked, why it must be asked. Then run `draft-gate` on the draft. A question without a "where I looked" entry is removed.

## Example
Useless: "Is our wooden pallet in scope of the packaging regulation? Which documents must we hold?"
Useless: "Please define your role as manufacturer."
Useful: "For order ORD-0001 (product ACME-001), which lot numbers were delivered on 2026-01-20? Please send the lot numbers on your delivery note, or confirm the product code your declaration of 2026-01-10 covers."
