---
name: ai-act-guide
description: Where-to-read guide for the EU AI Act (Regulation (EU) 2024/1689) and the related Italian provisions, for a firm that uses or is about to use AI tools and agents, including the agent that runs these skills. Use when someone asks whether the AI Act concerns the firm, or before the firm puts a new AI tool to work. Gives pointers, operator questions and evidence checklists; states no dates, thresholds or scope verdicts.
---

# EU AI Act for a firm that uses AI tools

A reading map, not legal advice. It tells you where to read, what to ask and what records to collect. Whether the act concerns a firm, in which role and with which duties, is answered only from the official texts, by a person who has read them.

The agent that runs these skills is itself an AI tool the firm uses. It belongs in the inventory of section 3 like any other.

## Dates and scope: read the official texts

This repo does not state application dates, penalties, which systems are high-risk, or any scope conclusion.

The act has been amended. Read the consolidated text on EUR-Lex, check whether a later consolidated version exists than the one the pointers name, and remember that the authentic texts are the ones in the Official Journal. Older web pages, supplier brochures and the model's own memory may quote earlier wording.

## How to use this guide

1. List every AI tool the firm uses, what it is used for, who uses it and where the output goes (section 3).
2. Read the articles in section 1 yourself, starting with scope and definitions.
3. Work through `references/confusion-questions.md`; record each answer with source, version and retrieval date.
4. Record facts in `facts.csv` as INFERRED. Only a person marks VERIFIED.
5. Put what is unknown in the open-items list with an owner and a next step.

## 1. Where to read

Full list with links, headings and definitions as retrieved: `references/pointers.md`; hashes: `plugins/ai-act/sources.csv`.

| Layer | Read |
|---|---|
| Scope and terms | Regulation (EU) 2024/1689: Article 2 "Scope", Article 3 "Definitions" (points (1) 'AI system', (3) 'provider', (4) 'deployer') |
| Amendments | Regulation (EU) 2026/1744 and the consolidated text of Regulation (EU) 2024/1689 |
| Provisions to look at first | Article 4 "AI literacy", Article 5 "Prohibited AI practices", Article 50 "Transparency obligations for providers and deployers of certain AI systems" |
| High-risk | Article 6 "Classification rules for high-risk AI systems", Annex III, Article 25 "Responsibilities along the AI value chain", Article 26 "Obligations of deployers of high-risk AI systems" |
| Penalties and timing | Article 99 "Penalties", Article 113 "Entry into force and application" |
| Commission guidance | guidelines on the AI system definition, on prohibited practices and on Article 50; questions and answers on AI literacy and on Article 50; the code of practice page on AI-generated content; the AI Act Service Desk. Guidance helps reading; it is not the text of the act |
| Italy | Law no. 132 of 2025: Art. 11 (use of AI at work), Art. 13 (intellectual professions) and Art. 20 (national authorities); Legislative Decree no. 152 of 1997, Art. 1-bis, which Art. 11 cites |

Outside the EU or Italy, this guide has no pointers. Which national rules apply where the firm or its staff are is a separate question to read for that country. Other rules can apply to the same use (personal data, employment, secrecy of customer documents); this guide does not cover them.

## 2. Questions to answer before relying on a source

- Which AI tools, assistants, agents and AI features inside other software does the firm use, and who supplies each?
- For which tasks: drafting, translating, answering customers, reading documents, screening people, controlling machines, something else?
- Who uses them, in which country do they work, and where does the output go: inside the firm, to customers, to suppliers, to authorities, to the public?
- Does a person outside the firm talk to the tool directly, for example through a chat or a voice line?
- Is anything it writes or generates published, and does a named person review it and answer for it first?
- Does any tool take part in decisions about workers or job candidates, or monitor them?
- Did the firm build, rename or change any AI system, or does it only use what a supplier provides?
- What have the users been told or taught about the tools, and where is that recorded?

The agent derives what it can from the profile, the files and the supplier documents before asking, and a person confirms. Unknown answers are recorded as MISSING with an owner and a next step.

## 3. Evidence checklists

An inventory of AI tools, the record of AI literacy measures, supplier documents and the review trail: `references/evidence-checklists.md`.

## 4. Confusion points

`references/confusion-questions.md`: where readers disagree, as questions to resolve from the sources.

## If the firm works with the core skills of this repository

The skills set a way of working. They do not say whether a duty applies, and following them does not carry a duty out. Check:

- Release: is it written down who reads and sends each kind of draft?
- Publication: will any drafted text be published? Read Article 50(4) and section 6.2 of the Commission guidelines on Article 50.
- Direct contact: can any tool send, reply or chat without a person in between? Read Article 50(1) and section 3 of the same guidelines, including what they say about AI agents.
- Users: is there a dated record of what each user was told? Read Article 4.
- People: are the open-items list or the registers used to judge staff? Read Annex III point 4 and Article 25(1) of the act, Art. 11 of Law no. 132 of 2025 and Art. 1-bis of Legislative Decree no. 152 of 1997.
- A consultant who uses these tools for the firm: read Art. 13 of Law no. 132 of 2025.

## Rules for the agent using this guide

- Quote headings, titles and definitions exactly as retrieved; give URL and retrieval date (2026-12-17 for this version).
- Never state that the act applies or does not apply to the firm, that a tool is or is not high-risk or prohibited, or that the firm is compliant. Record the facts and the open question for a person.
- Do not answer from memory what an article says. Open the consolidated text.
- A supplier's statement about its own tool is evidence of what the supplier says, not of what the law requires.
- If a page cannot be opened, report the concrete error and stop; do not fill the gap from memory.
