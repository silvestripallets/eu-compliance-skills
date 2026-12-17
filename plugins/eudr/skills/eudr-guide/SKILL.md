---
name: eudr-guide
description: Where-to-read guide for the EU deforestation regulation, Regulation (EU) 2023/1115 (EUDR). Gives article and annex pointers, the questions an operator should answer first, and evidence checklists by wood-product family. States no dates, thresholds or scope verdicts.
---

# EUDR guide: Regulation (EU) 2023/1115

A reading map, not legal advice. It tells you where to read, what to ask the operator and what evidence to collect. Whether a given product, firm or shipment is covered, and from when, is answered only from the official text and Commission pages, by a person who has read them.

## Dates and scope: read the consolidated text and the Commission pages

This repo does not state application dates, size categories, country classifications, thresholds, scope conclusions or penalties. Read the consolidated text on EUR-Lex (link in `references/pointers.md`) and the Commission pages. If asked "from when" or "does it cover this pallet", give the pointer, quote the title or row you retrieved, and say the answer must be read from the source. Do not answer from memory, vendor pages or this file. Several pages online disagree with each other; go back to the official text. EUR-Lex labels the consolidated text a documentation tool with no legal effect: the acts published in the Official Journal are the authentic texts, and the Commission pages are interpretation.

## How to use this guide

1. Establish role per product and per flow (section 2).
2. Read the articles in section 1 yourself; use the consolidated text and name the version you used.
3. Compare the product description and customs code with the Annex I rows (section 1, last row of the table).
4. Collect evidence by product family (`references/evidence-checklists.md`).
5. Work through `references/confusion-questions.md`; record each answer with article, version and retrieval date.
6. Record facts in `facts.csv` as INFERRED. Only a person marks VERIFIED.

## 1. Where to read

Article titles as retrieved from the consolidated English text (full list with links and the title of the act as published: `references/pointers.md`; hashes: `plugins/eudr/sources.csv`):

| Topic | Read |
|---|---|
| Subject, definitions | Article 1 "Subject matter and scope", Article 2 "Definitions" |
| The prohibition | Article 3 "Prohibition" |
| Who does what | Article 4 "Obligations of operators", Article 4a "Simplified regime for micro or small primary operators", Article 5 "Obligations of downstream operators and traders", Article 6 "Authorised representatives", Article 7 "Placing on the market by operators established in third countries" |
| Due diligence | Article 8 "Due diligence", Article 9 "Information requirements", Article 10 "Risk assessment", Article 11 "Risk mitigation", Article 12 "Establishment and maintenance of due diligence systems, reporting and record keeping", Article 13 "Simplified due diligence" |
| Statements and system | Annex II "Due diligence statement", Annex III "Simplified declaration for micro or small primary operators", Article 33 "Information system" |
| Authorities, countries | Article 14 "Competent authorities", Article 29 "Assessment of countries" |
| Dates, transitions, sanctions | Article 37 "Repeal", Article 38 "Entry into force and date of application", Article 25 "Penalties" (read them; this repo does not summarise them) |
| Products | Annex I "Relevant commodities and relevant products as referred to in Article 1": read the Wood section, the row for heading ex 4415 with the qualifications printed in it, and the notes printed in Annex I, then compare with the product description and the customs code on your own documents |
| Commission material | The Commission EUDR page and the "FAQ on EUDR Implementation" page (interpretation, not the regulation) |

The consolidated text and the text as published can differ in article titles and numbering. Always say which one you cite. For the national layer in Italy (competent authority, sanctions) read the Italian official gazette and the ministry's pages; this repo does not state them.

Related regimes, read separately: `ppwr` (packaging regulation; a different question about the same pallet), `ispm15-fitok` (phytosanitary mark; a different question), `epr-conai` (Italian producer responsibility).

## 2. Questions to answer before relying on a source

Per product and per flow:

- What is the product exactly: name, dimensions, species of wood (common and scientific name, as Article 9 asks), whether it is new, used, single-use, reusable, presented together with another product, or sold empty?
- Which customs / NC code appears on the firm's own import, export or supplier documents for it? (Quote it; do not assign one.) Does the row text in Annex I match the product description word for word?
- Does the firm place the product on the EU market for the first time, export it, buy from someone who did, or only trade it? Read Articles 2, 4, 5, 6 and 7 for the terms, and decide role per flow.
- Where was the wood harvested, by whom, and on which dates? Which plot(s)? Which country? (Read Article 9 for what the text asks for.)
- Which suppliers sit above the firm, and what does each one hold: reference numbers of due diligence statements, geolocation data, legality evidence?
- Which of the firm's own figures does the text's size wording need (headcount, turnover and any other figure the definitions use)? Collect the firm's figures; derive the category from the definitions cited in Article 2 and Article 4a, not from memory.
- Does the firm already run a due diligence system, a risk assessment record, a mitigation record, a statement submission record? Who owns it?

Unknown answers are recorded as MISSING with an owner and a next step.

## 3. Evidence checklists

By wood-product family: `references/evidence-checklists.md`. Evidence is collected per product and per consignment. A certificate (forest or chain-of-custody) or a general supplier statement is supporting evidence for what it names; read Articles 9, 10 and 11 to see what the text asks for in the file, then record whether the certificate answers it.

## 4. Confusion points

`references/confusion-questions.md` lists the points where readers disagree, as questions to resolve from the source text.

## Rules for the agent using this guide

- Quote titles and rows exactly as retrieved; give URL, version and retrieval date (2026-12-12 for this version).
- Never write "covered", "not covered", "compliant" or "exempt" about a firm or product. Write what the article asks and what evidence exists.
- Never submit, sign or release a statement, and never write that a statement was submitted without the submission receipt in the dossier.
- Treat the Commission FAQ as interpretation and label it so; check the date of the version you read.
- Do not collect, copy or store any login or credential of an information system. If a login is needed, say so and stop.
- If a page cannot be opened, report the concrete error and stop; do not fill the gap from memory.
