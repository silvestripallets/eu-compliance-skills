---
name: ispm15-fitok-guide
description: Where-to-read guide for wood packaging marking under ISPM 15 (IPPC/FAO), the EU plant health rules on wood packaging material, and the Italian registration and FITOK regime. Gives pointers, operator questions and evidence checklists; states no dates, scope verdicts or requirements for a given firm.
---

# ISPM 15 marking and the Italian FITOK / registration regime

A reading map, not legal advice. It tells you where to read, what to ask and what records to collect. Whether a firm or consignment must carry the mark, be registered or be authorised is answered only from the official texts, by a person who has read them.

## Dates and scope: read the official texts

This repo does not state dates, destination-country requirements, who must register, or any scope conclusion. Read the sources below and the current edition of the standard. If a user cites a "new" ISPM 15 rule from a trade page, record it as unconfirmed until the standard, the IPPC list of standards (entry "ISPM 15") or an official act shows it, and say the answer must be read from them.

## How to use this guide

1. Establish what the firm does with wood packaging material: produces, treats, marks, repairs, sorts, trades, only buys marked material, only uses it (section 2).
2. Read the articles and the standard sections in section 1 yourself.
3. Collect records by product family (`references/evidence-checklists.md`).
4. Work through `references/confusion-questions.md`; record each answer with source, version and retrieval date.
5. Record facts in `facts.csv` as INFERRED. Only a person marks VERIFIED.

## 1. Where to read

Full list with links and the headings as retrieved: `references/pointers.md`; hashes: `plugins/ispm15-fitok/sources.csv`.

| Layer | Read |
|---|---|
| International standard | ISPM 15 "Regulation of wood packaging material in international trade" (IPPC/FAO): sections "Regulated Wood Packaging Material" and "Exemptions", "Approved phytosanitary measures", "Application and use of the mark", "Treatment and marking requirements for wood packaging material that is reused, repaired or remanufactured", Annex 1 "Approved treatments associated with wood packaging material", Annex 2 "The mark and its application"; the IPPC list of standards for the current edition |
| EU plant health | Regulation (EU) 2016/2031: Article 43 "Specific import conditions for the introduction into the Union territory of wood packaging material", Article 96 "Marking of wood packaging material, wood, or other objects", Article 97 "Repairing of wood packaging material in the Union territory", Article 98 "Authorisation and supervision of registered operators applying the mark of wood packaging material in the Union territory" |
| EU implementing act | Implementing Regulation (EU) 2019/2072, Article 2 (definition of 'official statement', which mentions the mark on wood packaging material) |
| Italy | Legislative Decree no. 19 of 2021: Art. 34 "Registro ufficiale degli operatori professionali" (RUOP) and Art. 41 "Registrazione, autorizzazione e controllo degli operatori professionali che applicano il marchio per il materiale da imballaggio di legno nel territorio dell'Unione" |
| Consortium | ConLegno page "ISPM n.15 in Italia - FITOK" (a private consortium page that describes the body's own role and rules; not legal text: check each statement on it against the legal sources) |

The EU wood-origin due diligence regulation and the packaging regulation are different regimes: see `eudr` and `ppwr`. Whether a mark on a pallet says anything under those regimes is a question to resolve from each regime's text (see `references/confusion-questions.md`).

## 2. Questions to answer before relying on a source

- What does the firm do with wood packaging material: make it, treat it (heat or other), apply a mark, repair it, sort or recover it, trade it, import it, export it, or only receive it?
- Which products: pallets, boxes and crates, cable drums, pallet collars, dunnage, repaired or reconditioned pallets? Raw wood, or wood processed in a way the standard treats differently (read the standard's scope and exemptions sections)?
- Where do consignments go: inside the EU, to named non-EU countries, from non-EU countries? List the countries from the firm's own sales and purchase records.
- Who treats the wood: the firm, a supplier, a subcontractor? Do they hold their own registration or authorisation? Which documents show it?
- Does the firm hold any registration, authorisation number, mark, licence or membership of the managing body? Which number, issued by whom, on which date, for which activity?
- For repairs: who repairs, who puts the mark on again, who records it?
- Which authority or body inspects the firm, and which records have they asked for before?

Unknown answers are recorded as MISSING with an owner and a next step.

## 3. Evidence checklists

By product family: `references/evidence-checklists.md`.

## 4. Confusion points

`references/confusion-questions.md`: where readers disagree, as questions to resolve from the sources.

## Rules for the agent using this guide

- Quote headings and titles exactly as retrieved; give URL and retrieval date (2026-12-12 for this version).
- Never state that a firm is registered, authorised or allowed to apply the mark. Record the registration or authorisation number and its issuer as a fact with its source document, or mark it MISSING.
- Never invent, reproduce or apply a mark, and never write a registration number from memory.
- Treat the consortium page as a description of a private body's rules and label it so.
- If a page cannot be opened, report the concrete error and stop; do not fill the gap from memory.
