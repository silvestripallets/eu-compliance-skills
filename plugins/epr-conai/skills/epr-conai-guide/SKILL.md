---
name: epr-conai-guide
description: Where-to-read guide for Italian packaging extended producer responsibility (Legislative Decree 152/2006, packaging title) and the CONAI environmental contribution (contributo ambientale), plus the PPWR producer register and EPR articles. Gives pointers, operator questions and evidence checklists; states no rates, dates or obligations for a given firm.
---

# Italian packaging EPR and the CONAI contribution (contributo ambientale)

A reading map, not legal advice. It tells you where to read, what to ask and what records to collect. Whether a firm owes a contribution, must join a consortium or must register anywhere is answered only from the legal texts and the consortium's own rules, by a person who has read them.

## Dates and scope: read the official texts

This repo does not state contribution rates, thresholds, exemptions, deadlines, application dates or sanctions. Rates and procedures are published by the consortium and change; read the consortium pages and the current contribution guide. Whether and how Italy has adopted national rules for the EU packaging regulation is a question to check in the official gazette and the ministry's pages. If asked for a number or a date, give the pointer and say it must be read from the source.

## How to use this guide

1. Establish the firm's position in the chain for each product and flow (section 2).
2. Read the Italian articles and the consortium pages in section 1 yourself.
3. Read the EU producer-register and producer-responsibility articles (section 1) and decide, from the texts, how they relate to the Italian system; if the texts do not say, record it as open.
4. Collect records by product family (`references/evidence-checklists.md`).
5. Work through `references/confusion-questions.md`.
6. Record facts in `facts.csv` as INFERRED. Only a person marks VERIFIED.

## 1. Where to read

Full list with links and headings as retrieved: `references/pointers.md`; hashes: `plugins/epr-conai/sources.csv`.

| Layer | Read |
|---|---|
| Italian law | Legislative Decree no. 152 of 2006, Part Four, Title II "GESTIONE DEGLI IMBALLAGGI": Articles 217 to 226 and the articles inserted among them (the Normattiva index lists 219-bis, 220-bis, 221-bis, 226-bis, 226-ter, 226-quater and 226-quinquies; open the index of the title for the current list). Exact titles as displayed on Normattiva are in `references/pointers.md`. In short: Art. 217 scope, Art. 218 definitions, Art. 219 guiding criteria, Art. 219-bis re-use of specific types of packaging, Art. 220 recovery and recycling objectives, Art. 221 obligations of producers and users, Art. 221-bis autonomous systems, Art. 222 separate collection and public administration, Art. 223 consortia, Art. 224 national packaging consortium, Art. 225 general programme, Art. 226 prohibitions |
| Consortium (CONAI) | CONAI page "Contributo Ambientale" with its sections "Quando si applica, come e a chi:", "Come si calcola e si espone in fattura :" and "Aspetti fiscali"; the page links to further consortium pages and to a contribution guide (the addresses of those links suggest topics such as membership, what counts as packaging, declaration and payment, export, special cases and checks; they were not read for this repo): open them from the page and read them yourself |
| Wood-packaging consortium | Rilegno home page |
| EU packaging regulation | Regulation (EU) 2025/40: Article 44 "Register of producers", Article 45 "Extended producer responsibility", Article 46 "Producer responsibility organisation", Article 47 "Authorisation on fulfilment of extended producer responsibility", Article 48 "Return and collection systems" (other articles: see the `ppwr` guide) |

Both the legal text and the consortium rules matter here, and they are different kinds of source: the statute is law; the consortium pages and guides describe the consortium's own rules and procedures. Label each statement with which one it comes from.

Related regimes, read separately: `ppwr` (obligations of manufacturers, declaration of conformity), `ispm15-fitok` (phytosanitary mark), `eudr` (wood-origin due diligence).

## 2. Questions to answer before relying on a source

Per product and per flow:

- What does the firm do with the packaging: make it, import it, buy and resell it empty, buy it and use it to pack its own goods, repair it, rent it, export it?
- Does the firm sell the packaging as a product (empty), or use it to pack goods sold to customers? Per customer and per Member State.
- Which material is the packaging (wood, board, plastic, metal, mixed), and which weight per unit and per year does the firm handle? Collect the firm's own figures from its records.
- Who is the next party in the chain (another packaging maker or trader, or the first user)? Which documents show it (order, delivery note, invoice, declaration)?
- Does the firm import packaging, or buy it from an importer or another Member State?
- Is the firm already a member of the national consortium or a material consortium, or does it use another route named in Art. 221? Which membership number, which date, which documents?
- How do invoices currently show the contribution, if at all?
- Which Member States does the firm sell into? (Which producer-responsibility tasks do the EU articles leave to Member States? Read Articles 44 to 47 and the national text of each country.)

Unknown answers are recorded as MISSING with an owner and a next step.

## 3. Evidence checklists

By product family: `references/evidence-checklists.md`.

## 4. Confusion points

`references/confusion-questions.md`: where readers disagree, as questions to resolve from the sources.

## Rules for the agent using this guide

- Quote titles and headings exactly as retrieved; give URL and retrieval date (2026-12-12 for this version).
- Never write a contribution amount, a threshold or a deadline from memory or from this file; copy it from the current consortium page or guide with its URL and date, and mark it INFERRED.
- Never write that a firm "owes", "is exempt from" or "has paid" a contribution; record the documents and the article or rule they relate to.
- Consortium pages block some automated clients; if a page cannot be opened, report the concrete error and stop, or ask a person to open it.
- Never submit a declaration or payment; prepare only, and a person with authority files it.
