# Preset: wood-pallet

Data scaffolding for firms that make, repair, trade or use wooden pallets and wood packaging. It lists typical product families, the regime guides to read for each, and the evidence to collect.

It states no verdict. A family listed here is a prompt to read the guides and the official text; it does not mean any regime covers or does not cover that product or firm. Dates, thresholds and scope are read from the official texts (see each guide), not from this preset.

## Families

| Family | Italian term (where useful) |
|---|---|
| pallets | bancali, pallet |
| pallet-collars | sponde per pallet |
| boxes-and-crates | casse, cassette, gabbie |
| cable-drums | bobine per cavi |
| dunnage | materiale di rinforzo e bloccaggio |
| repaired-or-reconditioned-pallets | pallet riparati o ricondizionati |
| pooled-pallets | pallet di pool o di scambio |

## Guides

For every family, read all four guides: `ppwr`, `eudr`, `ispm15-fitok`, `epr-conai` (under `plugins/`). The evidence checklists inside each guide give the per-family detail. `preset.yaml` lists the same evidence in compact form so that an agent can build a to-do list.

## How an agent should use it

1. Ask the operator which families they handle (profile `products` list).
2. For each family, open the four guides and read the official text they point to.
3. Build a checklist from `evidence_all_families` plus the family list in `preset.yaml`.
4. Record every fact as INFERRED with source, locator and excerpt. A person verifies.
5. Leave the `left_to_a_person` items to a person.

## File format

`preset.yaml` uses the restricted YAML subset in `docs/DESIGN.md`: key-value pairs and one-level lists, comments with `#`, no nesting, no anchors. List items contain no colon.

## Contributing

Copy `presets/_skeleton/`, rename it, fill in families, guides and evidence. Do not add conclusions about scope, dates or thresholds. Use fictional data only.
