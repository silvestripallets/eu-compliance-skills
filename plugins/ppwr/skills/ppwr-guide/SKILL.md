---
name: ppwr-guide
description: Where-to-read guide for the EU packaging regulation, Regulation (EU) 2025/40 (PPWR). Gives article pointers, the questions an operator should answer first, and evidence checklists by product family for packaging and wood-packaging files. States no dates, thresholds or scope verdicts.
---

# PPWR guide: Regulation (EU) 2025/40

A reading map, not legal advice. It tells you where to read, what to ask the operator and what evidence to collect. It does not tell you what the law requires of a given firm: that is answered only from the official text, by a person who has read it.

## Dates and scope: read the official text

This repo does not state application dates, thresholds, deadlines, scope conclusions or penalties. Read the consolidated text on EUR-Lex and the Commission pages listed in `references/pointers.md`. If a user asks "from when" or "does it cover X", give the pointer, quote the title you retrieved, and say the answer must be read from the source. Do not answer from memory, from vendor pages, or from this file.

## How to use this guide

1. Confirm which role the firm holds for each product and each flow (section 2).
2. Open the article pointers (section 1 and `references/pointers.md`) and read the article text yourself, not a summary.
3. Collect evidence by product family (`references/evidence-checklists.md`).
4. Work through the open questions (`references/confusion-questions.md`) and record each answer with its source.
5. Record every fact in `facts.csv` as INFERRED with source URL, locator and exact excerpt. Only a person marks a fact VERIFIED.

## 1. Where to read

Regulation (EU) 2025/40 on packaging and packaging waste. Article titles as published (full list with links: `references/pointers.md`; hashes: `plugins/ppwr/sources.csv`):

| Topic | Read |
|---|---|
| Subject matter, scope, definitions | Article 1 "Subject matter", Article 2 "Scope", Article 3 "Definitions", Annex I "Indicative list of items in the scope of the definition of packaging in Article 3(1), point (1)" |
| Substances | Article 5 "Requirements for substances in packaging" |
| Design requirements | Article 6 "Recyclable packaging", Article 7 "Minimum recycled content in plastic packaging", Article 10 "Packaging minimisation", Article 11 "Reusable packaging" |
| Labelling and claims | Article 12 "Labelling of packaging", Article 14 "Environmental claims" |
| Operator duties | Article 15 "Obligations of manufacturers", Article 16 "Information obligations of suppliers of packaging or packaging materials", Article 17 "Authorised representatives", Article 18 "Obligations of importers", Article 19 "Obligations of distributors", Article 20 "Obligations of fulfilment service providers", Article 21 "Case in which obligations of manufacturers apply to importers and distributors", Article 22 "Identification of economic operators" |
| Re-use | Article 26 "Obligations in relation to reusable packaging", Article 29 "Re-use targets", Article 30 "Rules on the calculation of the achievement of the re-use targets" |
| Conformity | Article 35 "Test, measurement and calculation methods", Article 36 "Presumption of conformity", Article 37 "Common specifications", Article 38 "Conformity assessment procedure", Article 39 "EU declaration of conformity", Annex VII "Conformity assessment procedure", Annex VIII "EU declaration of conformity No (*1) …" |
| Producer register and EPR | Article 44 "Register of producers", Article 45 "Extended producer responsibility", Article 46 "Producer responsibility organisation", Article 47 "Authorisation on fulfilment of extended producer responsibility", Annex IX "Information for registration and reporting to the register referred to in Article 44" |
| Targets | Article 52 "Recycling targets and promotion of recycling" |
| Dates, transitions, sanctions | Article 70 "Repeal and transitional provisions", Article 71 "Entry into force and application", Article 68 "Penalties" (read them; this repo does not summarise them) |
| Commission material | The Commission packaging-waste page and the Commission guidance notice (interpretation, not the regulation); see `references/pointers.md` |

For Italy-specific producer responsibility and the CONAI contribution, see the `epr-conai` guide. The wood-packaging phytosanitary mark is a different regime: see `ispm15-fitok`. Deforestation due diligence for wood products is a different regulation: see `eudr`. A product can fall under several of these; read each separately and do not carry a conclusion from one to another.

## 2. Questions to answer before relying on a source

Ask the operator, per product and per flow (a supplier-to-firm flow, a firm-to-customer flow, an import flow):

- What exactly is the product? Name, dimensions, materials, components (nails, coatings, adhesives, inks), how it is used (carries goods, is itself sold, is rented or pooled).
- Does the firm make it, have it made, import it, resell it, repair it, or only use it? Whose name or trademark is on it? Who set the specification?
- Which customs / NC code is on the firm's own customs documents for it, if any? (Quote the code from the documents; do not assign one.)
- Who first makes it available in the EU market, and in which Member State?
- Which suppliers provide materials and components, and what evidence does each hold?
- Which declarations, test reports and registrations already exist, and who issued them, for which product, on which date?
- Does the firm take part in a re-use or pooling system, and in whose name?
- Which Member States does the firm sell into? (Which register and responsibility tasks does the text leave to Member States? Read Articles 44 to 47.)
- What are the firm's own headcount and turnover figures? (Ask for figures only; derive any size class from the official definition cited in the article, not from memory.)

If any answer is unknown, record it as MISSING with an owner and a next step. Do not infer a role from the business name.

## 3. Evidence checklists

By product family (pallets, pallet collars, boxes and crates, cable drums, dunnage, repaired or reconditioned pallets, pooled pallets): `references/evidence-checklists.md`. Collect documents so each article can be answered from evidence. A supplier letter that does not name the product, the dimensions, the wood or material and the treatments is not evidence for that product; record it as received, not sufficient.

## 4. Confusion points

Known places where people disagree are written as questions in `references/confusion-questions.md`. Resolve each from the source text, record the article and the retrieval date, and leave it open if the text does not settle it.

## Rules for the agent using this guide

- Quote article titles exactly as retrieved; give the URL and the retrieval date (2026-12-12 for this version).
- Never write a verdict such as "compliant", "exempt" or "not required" about a firm or product. Write what the article asks and what evidence exists.
- Never send, sign or release a declaration. A person with authority does that after reading the final text.
- The Commission guidance and consortium pages are interpretation; label them as such next to any use.
- If the official page cannot be opened, say so with the concrete error and stop; do not fill the gap from memory.
