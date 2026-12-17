# Preset skeleton

Template for a new sector preset. A preset is data scaffolding: product families, the regime guides to read for each family, and the evidence to collect. It never says whether a product or firm is covered by a regime.

## How to create a preset

1. Copy this folder to `presets/<your-sector>/`.
2. Edit `preset.yaml`: name the families, list the guides (names of folders under `plugins/`), list evidence as documents or records.
3. Write a short `README.md` for your sector: families in plain words, Italian or local terms where useful, how an agent should use the preset.
4. Check that no line states a date, a threshold, a rate, a sanction, or a verdict on whether a regime covers a product or firm.
5. Use fictional data only. No real company, person, address or credential.

## Format rules

Restricted YAML subset: `key: value` pairs, one-level lists with `- item`, comments with `#`. No anchors, no nesting beyond one list level. Do not put a colon inside a list item.

## Review checklist for contributors

- Every evidence line is a document or a record.
- Every family points to guides, not to conclusions.
- Anything a person must decide is listed under `left_to_a_person`.
