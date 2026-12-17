---
name: source-first
description: Read the official text, guidance and your own records before asking anyone a legal or factual question, and cite what you read (act, article, official link, retrieval date). Use when a task needs a legal reference, a date, a scope or role question, or when you are tempted to ask a consultant, supplier or customer something the sources may already answer.
---

# source-first

Order of work: own records, then the official text, then official guidance, then people. Skip a step only by saying why.

## When to use
- You need an article, definition, date, scope or procedure.
- Two documents disagree (a customer form, a guidance page, a supplier note, an older file).
- You are about to write a question to a consultant, supplier or customer.
- You are about to cite a regulation from memory.

## Steps
1. Write the question in one sentence and the decision it feeds.
2. Search own records first: `facts.csv`, counterparty dossiers, ERP exports, earlier answers in the registers. If the answer is there, cite its id.
3. Read the official text: the act in the Official Journal via EUR-Lex (use the consolidated version when there is one, and say which version you read), then official guidance, FAQ and delegated or implementing acts. Read the relevant article, not a summary of it.
4. Record each source as a fact (skill `fact-states`): act, article and paragraph in `locator`, the EUR-Lex link in `source_url`, the quoted passage in `excerpt`, today's date in `last_verified` once a person has checked it. Until then the fact is `INFERRED`.
5. Cite in outgoing text and reports in the format in [references/citation-format.md](references/citation-format.md): act, article, link, retrieval date.
6. If the sources disagree, or the text does not settle the point, do not pick a side. Write: `Not determinable from the sources read. Read here: <links and locators>.` Set the fact `MISSING` or `INFERRED` and open an item.
7. Ask a person only what steps 2-6 cannot settle (see `ask-only-what-they-know` for suppliers and customers). For a judgement the text leaves open, such as a legal role or scope, ask a consultant:
   - Send the same written question to at least two independent advisors when the decision matters.
   - Include what you already read, with citations, so they do not repeat it.
   - Record each answer as its own `INFERRED` fact: advisor, date, question as asked, answer, disagreements.
   - A person decides and records the decision; an AI-generated "opinion" is not an advisor and is labelled as a simulation.
8. Keep a retrieval date next to every cited source. Re-read volatile sources (consolidated texts, guidance pages) when the date is older than the fact's expiry.

## Never
- Cite an article number, date, threshold or scope from memory or from a post, form or slide deck. Open the official text.
- Use a secondary source as `VERIFIED`; it is `INFERRED` at best.
- Resolve a disagreement between sources by choosing the one that is easier.
- Ask a consultant, supplier or customer something the law, official guidance, the web, the ERP or the dossier already answers.
- Reuse an acronym across regimes without checking that it means the same thing in each text.
- Put a legal conclusion in a skill, template or report without a citation and a person's confirmation.

## Check
Before sending any question or conclusion, answer in your notes for each question: in own records? in the official text? in official guidance? If any is "not checked", do it first. Then run:
```
python core/scripts/facts_check.py facts.csv
```
Expected: no FAIL; every cited source is a row with link, locator and date.

## Example
Weak: "Which article says we must keep technical documentation, and is a pallet in scope?"
Strong, after reading: "Read Regulation (EU) <year>/<number>, Article <n>(<p>), consolidated text retrieved <date> (<EUR-Lex link>). The text does not say whether <product type> falls under <term>; the guidance page says <X>, the FAQ says <Y>. Not determinable from the sources read. Question for you: which reading do you apply to <product type>, and on what basis?"
