---
name: technical-file-by-family
description: Organise conformity evidence as one technical file per product family, not per article or customer; issue a declaration only when the evidence for that product and that supply is verified; treat certificates as supporting evidence that never substitutes for it, and expired certificates as not valid. Use when you build or update a technical file, handle a new product code, answer a customer form, or are asked to issue a declaration.
---

# technical-file-by-family

The unit of work is the family. A declaration says no more than its file demonstrates.

## When to use
- You start a technical file or add evidence to one.
- A new product code, size or customer variant appears.
- Someone asks for a declaration, a statement, or a filled customer form.
- You find a certificate in the folder and want to cite it.

## Family
A family is a group of products with the same conformity profile: material or composition, treatments, claims made, the company's role for that product and flow, physical type, and the evidence the applicable rules require (what the rules require comes from the regime plugin and the official text, not from this skill). Size, commercial code, customer and component count are variants inside the same file. Open a new family only when the conformity profile changes.

Keep the family map as data (a CSV or the facts file), not in people's heads: `family_id, description, requirements, fact ids, file_complete (yes/no)`.

## Steps
1. For each product, decide its family. If it fits an existing one, add the code to that file's code list (case A). If the profile changes, open a new family, start with no evidence, and stop any automatic sending for it (case B). If it is special (used goods, resale, components, services), treat the role as different and do not reuse a manufacturer's statement (case C).
2. For each requirement of the family, add a fact (skill `fact-states`) pointing at the evidence: test report, supplier statement naming the product, internal calculation, document. Set `MISSING` where there is none.
3. Certificates and marks (chain-of-custody, treatment, repair or manufacture licences, scheme membership): record them with their own validity date as supporting evidence. They do not replace a declaration, analytical evidence or lot traceability. Check the date: expired means not valid, not citable, and not to be listed as support.
4. Mark `file_complete = yes` only when every requirement has a `VERIFIED`, non-expired fact for this product and this supply.
5. Declarations and customer forms:
   - Complete file: generate from locked texts (skill `locked-texts`), cite facts, and hand to a person to release (skill `human-release`).
   - Incomplete file: do not issue a declaration. Issue a supplier note with a stated scope and a concrete list of what is missing, with no promise and no date.
   - Never tick a form box you cannot prove. Answer with the facts you have and say plainly what is not documented.
6. Re-run the check whenever a certificate expires, a supplier changes, or a code is added.

## Never
- Create one file per article, per customer, or per order.
- Copy a statement written for one product to another because the names look similar. A document that does not name the product, variant and period does not prove it.
- Rely on wording like "not intentionally added" or "reasonably assumed" as if it were a test result or a verified limit.
- Present a certificate as proof of conformity, or cite one past its date.
- Issue, sign or send a declaration yourself.
- Say a family is covered because a similar family is.

## Check
```
python core/scripts/facts_check.py facts.csv --strict
```
Expected: exit 0, no expired `VERIFIED` row for any fact the family map lists. Then list each family with `file_complete`, and for every `no` the missing fact ids. For a draft that mentions the declaration, run `draft_gate.py` (skill `draft-gate`) with `--facts`.

## Example
Family FAM-DEMO-1 covers codes ACME-001, ACME-002 (same material, treatment, claims; different size). New code ACME-003 has a different treatment: new family FAM-DEMO-2, no evidence yet, automatic sending off. The supplier's declaration for ACME-001 does not name ACME-003, so its evidence for FAM-DEMO-2 is recorded as a `MISSING` fact.
