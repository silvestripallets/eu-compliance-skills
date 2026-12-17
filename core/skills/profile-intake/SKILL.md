---
name: profile-intake
description: Run the seven-question onboarding that produces profile.yaml for a company, and record what the firm does with each product and each flow as facts, without deciding a legal role. Use when starting a compliance file for a new company, when the product range or supply chain changes, or before applying any regime guide.
---

# profile-intake

The profile says what the company does, which products it handles, where it sells and buys, and which system holds its data. It holds the firm's own facts, not legal conclusions. The exact keys live in `profile/schema.md` and the wording in `profile/questionnaire.md`; read both first and follow them over anything below.

## When to use
- New company, new product range, or a changed supplier or sales flow.
- Before choosing which regime guides apply.
- A role question comes up ("are we the manufacturer?").

## Before the seven questions
Open with one question that is not part of the profile: what reached the desk? A customer request, a letter from an authority, an audit of your own, or nothing in particular. Write the answer as the first line of the open items list (skill `open-items`), with its owner. It decides which regime guide to read first. It is not stored in `profile.yaml`.

## The seven questions
The full wording, the reason for each question and what the agent looks up instead of asking are in `profile/questionnaire.md`. In short, in this order:
1. What do you do with the product: make it, have it made, import it, resell it, repair or process it, or only use it? Per product if the answer differs. Feeds `role_in_supply_chain`.
2. Which products do you handle, with your own code, and which customs code is on your own documents, if you know it? Feeds `products` (codes only; descriptions and customs codes go into the normalized product list).
3. Where do you sell, and where do you buy from? Feeds `countries`.
4. Roughly how many people work for the firm, what is the turnover range, and when was it founded? Take the figures. A person picks `size_class` from them and from the definition read in the official text.
5. Who first puts the product on the EU market: the firm, a customer, a supplier, an importer? Record the facts per flow; do not name the role.
6. Which system holds the product and order data, and what can it export? Feeds `erp`.
7. Which output formats do you need? Feeds `output_formats`.

`sector` comes from the preset you choose, not from a question. Answer from records first (skill `source-first`): ERP exports, price lists, existing dossiers. Ask the person only for the gaps.

## Steps
1. Read `profile/questionnaire.md` and `profile/schema.md`.
2. Pre-fill answers from records; mark each pre-filled answer as proposed, with its source.
3. Ask the person the remaining questions, one at a time, with the draft answer shown.
4. Write `profile.yaml` with the keys of `profile/schema.md`, in the restricted YAML subset (`key: value`, one-level lists, `#` comments, no nesting). `role_in_supply_chain` is the firm's own description of what it does, not a legal role.
5. Run the check. Fix FAIL. Keep a copy of the answers in the dossier of the company.
6. Record what the firm does with each product and each flow (answers 1 and 5) in `facts.csv`, one `INFERRED` row per product and flow (skill `fact-states`). The legal role is not written anywhere until a person, with advice, decides it: open an item for it, and one for each answer still unknown (skill `open-items`). Never one role for the whole company; the same company can differ across products and flows.
7. Open one item, with an owner, for the list of AI tools the firm uses and one for the record of what each user was told (see core/skills/README.md).
8. Re-run intake when something changes; edit forward, with a note on what changed and who confirmed.

## Shape of the file
A complete fictional profile is `examples/synthetic/profile.sample.yaml`. The smallest valid one looks like this:
```
company_name: Example Pallets Ltd
sector: wood_packaging
size_class: small
role_in_supply_chain: manufacturer
erp: none
output_formats:
  - csv
  - pdf
countries:
  - IT
  - DE
products:
  - ACME-001
  - ACME-002
```
The per-product detail is not in the profile. It goes into `facts.csv`, for example a row `FLOW-ACME-002` with the claim "ACME-002 is bought from Example Timber Ltd (EU) and resold as is", status `INFERRED`.

## Never
- Decide or state the company's legal role; record the facts and leave the role to a person with advice.
- Assign a role to the company as a whole.
- Fill an answer from memory or from a customer's form.
- Skip a question; an answer nobody knows becomes a `MISSING` fact and an open item with an owner.
- Include credentials or personal data beyond what the workflow needs.

## Check
```
python core/scripts/profile_check.py profile.yaml
```
Expected: exit 0 with no FAIL. A FAIL (exit 1) means the profile breaks a rule in `profile/schema.md` (for example a missing required key); fix the profile, not the schema. Exit 2 is a usage or file error. Paste the output.

## Example
A company that makes pallets from bought-in timber and also resells a pallet-collar kit has two flows. Question 5 gets a different answer for each. Both answers are recorded as `INFERRED` facts, and the legal role for each flow stays an open item until a person, with advice, decides it.
