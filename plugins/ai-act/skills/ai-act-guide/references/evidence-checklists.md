# AI Act evidence checklists

Purpose: records to collect so that each source can be answered from evidence. This list does not say which duties apply; read the sources first. For every record note who produced it, its date, the tool it concerns and its status (received / received-not-sufficient / missing).

## Inventory of AI tools

Keep it as an append-only register, so that a tool that was used and then dropped stays visible (skill `append-only-registers`). The first call creates the file with its columns; later rows need only `--values`:

```
python core/scripts/register_append.py ai-tools.csv --header "date,who,tool,supplier,used_for,users,users_country,output_goes_to,source,status,note" --values "2026-02-01,operator,Example Assistant,Example Software Ltd,drafting replies,office staff,IT,customers after review,supplier contract EX-001,MISSING,terms of use not yet read"
python core/scripts/register_check.py ai-tools.csv
```

The names above are fictional. A change to a tool or to its use is a new row, not an edit.

- One row per tool and per distinct use, including AI features inside software bought for another purpose.
- Include the agent that runs these skills, the model service behind it and any connector that sends company data to a third party.

## Supplier documents, per tool

- Contract or terms of use in force, with its version or retrieval date.
- Instructions for use and any statement the supplier makes about the act: what the tool is for, what it must not be used for, how it marks generated content.
- Where the service runs and where data goes, if the supplier states it.

## AI literacy measures

- A record of what each user was told or taught: date, content, who attended or received it, who gave it.
- The written instructions users work under (what may be given to a tool, what must be checked, who releases).
- The Commission's questions and answers discuss what record to keep; read them and Article 4.

Keep it as a register too. The first call creates the file with its columns; later rows need only `--values`:

```
python core/scripts/register_append.py ai-training.csv --header "date,recorded_by,users,content,given_by,note" --values "2026-02-01,operator,office staff,core skills briefing,A. Sample,fictional example"
```

## Review and release trail

- Which drafts a tool produced, who reviewed them, who released them: the registers of skills `human-release` and `append-only-registers`.
- The checks run on a draft (`draft-gate`). The gate catches known formulas only; it is not a record of human review.

## Workers and candidates

- If any tool is used to select, assign, assess or monitor people: the information given to them and to their representatives, with its date, and the source read for it.

## People outside the firm

- Where a person outside the firm talks to a tool or receives generated content: the notice shown, with a screenshot or a copy, and the date.

## Never accept as sufficient

- "Our supplier is compliant" without the document that says what the supplier declares and about which tool.
- A certificate of a training course as the only record of what users were told about the firm's own tools.
- A list of tools with no date and no owner.
