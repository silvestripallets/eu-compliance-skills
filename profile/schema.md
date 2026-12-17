# Profile schema (v0.1)

A **profile** is a short description of your company that lets the skills scope their questions to your situation. It is a self-description, not a legal classification: nothing in it is a conclusion about what a regulation requires of you.

The file is `profile.yaml`, written in the restricted YAML subset read by `core/scripts/miniyaml.py`: `key: value` pairs, one-level lists written as `- item` lines, `#` comments. No nesting, no inline lists such as `[a, b]`, no anchors.

Validate it:

```
python core/scripts/profile_check.py profile.yaml
```

A complete synthetic example is `examples/synthetic/profile.sample.yaml`.

## Required fields

### sector
- Type: one value, lower snake case.
- Allowed values: `wood_packaging`, `paper_packaging`, `plastic_packaging`, `metal_packaging`, `glass_packaging`, `textile`, `furniture`, `timber_trade`, `food_beverage`, `chemicals`, `retail`, `other`
- Another lower snake case label is accepted with a warning (`UNKNOWN_SECTOR`).

### size_class
- Type: one value.
- Allowed values: `micro`, `small`, `medium`, `large`
- This is a label you choose for yourself. The checker applies no thresholds and draws no legal conclusion from it. Which size rules apply to you is a question for the regulation text and, if needed, a professional.

### role_in_supply_chain
- Type: one value, or a list if you really do several things.
- Allowed values: `manufacturer`, `importer`, `distributor`, `retailer`, `reseller`, `trader`, `packer_filler`, `authorised_representative`, `fulfilment_service`, `supplier_of_materials`, `other`
- The role you describe here is the company-level self-description. The role that matters legally can differ per product and per flow (who placed it on the market first, what you do with it): record that per product, not here.

### erp
- Type: one value, free text.
- The name of the system your product and order data comes from, or `none` if you work from spreadsheets.

### output_formats
- Type: list, at least one item.
- Allowed values: `csv`, `xlsx`, `pdf`, `docx`, `md`, `json`

### countries
- Type: list, at least one item.
- Two-letter uppercase country codes (ISO 3166-1 alpha-2, for example `DE`, `IT`). Markets you sell into and countries you source from.

### products
- Type: list of product codes, at least one item, no duplicates (case-insensitive).
- A code starts with a letter or digit and then uses letters, digits and `. _ / -` (no spaces), up to 64 characters. The full product data lives in the normalized product list (see `adapters/csv/README.md`), not in the profile.

## Optional fields

| Field | Type | Meaning |
|---|---|---|
| `company_name` | text | Free text. Use a fictional name in examples. |
| `profile_version` | number or text | Your own version label. |
| `notes` | text | One line of free text. |

## What the checker reports

| Code | Level | Meaning |
|---|---|---|
| `MISSING_<FIELD>` | FAIL | A required field is absent or empty. |
| `BAD_SIZE_CLASS`, `BAD_ROLE`, `BAD_FORMAT`, `BAD_COUNTRY`, `BAD_PRODUCT`, `BAD_SECTOR` | FAIL | A value is outside the allowed values or the pattern. |
| `NOT_LIST_<FIELD>`, `NOT_SCALAR_<FIELD>` | FAIL | A list where one value is expected, or the reverse. |
| `PLACEHOLDER` | FAIL | A value such as `TBD`, `TODO`, `CHANGEME` or `<...>` is still there. |
| `DUP_PRODUCT` | FAIL | The same product code twice. |
| `UNKNOWN_KEY` | WARN | A key that is not in this schema (often a typo). |
| `UNKNOWN_SECTOR` | WARN | A custom sector label. |
| `DUPLICATE` | WARN | The same role, format or country twice. |
| `YAML_SYNTAX` | FAIL | The file is outside the supported YAML subset. |

Exit codes: 0 valid, 1 at least one FAIL (or a WARN with `--strict`), 2 usage or read error.
