# CSV adapter

The only adapter in v0.1. It turns the CSV export of your own system (ERP, spreadsheet) into one normalized product list that the rest of the toolkit reads. No connection to any system, no network: you export a file, the adapter maps it.

```
python core/scripts/csv_adapter.py MAPPING.yaml INPUT.csv --out products.normalized.csv
```

Without `--out` the normalized CSV is written to stdout and the `PASS|WARN|FAIL` lines go to stderr. Exit codes: 0 ok, 1 FAIL (nothing is written), 2 usage or read error. `--out` is refused with exit code 2 when it names the export or the mapping file, so the adapter cannot overwrite its own input. `--strict` makes WARN lines give exit code 1 too.

Try it on the fictional sample:

```
python core/scripts/csv_adapter.py adapters/csv/mapping.example.yaml examples/synthetic/products.sample.csv
```

## Normalized columns

`product_code,description,material,quantity,unit,origin_country,supplier_code,hs_code`

| Column | Meaning | Normalisation |
|---|---|---|
| `product_code` | Your code for the product. Required, unique. | Trimmed. |
| `description` | Free text. | Trimmed. |
| `material` | Free text. | Trimmed. |
| `quantity` | A number. | Written with a dot decimal and no thousands separators (`1.250,5` with `decimal: comma` becomes `1250.5`). |
| `unit` | Free text (`pcs`, `m3`, `kg`). | Trimmed. |
| `origin_country` | Two-letter country code. | Upper-cased; anything else gives `BAD_COUNTRY`. |
| `supplier_code` | Your code for the supplier. | Trimmed. |
| `hs_code` | Customs tariff code, 4 to 10 digits. | Dots, spaces and dashes removed; otherwise `BAD_HS`. |

An empty cell stays empty. The adapter never guesses or fills a value, and a column you do not map is written empty (reported as `EMPTY_TARGET`).

## The mapping file

The restricted YAML subset read by `core/scripts/miniyaml.py`. Settings first, then one line per normalized column naming the source column of your export. See `mapping.example.yaml`.

| Key | Values | Default |
|---|---|---|
| `delimiter` | `comma`, `semicolon`, `tab`, `pipe`, or one character | `comma` |
| `encoding` | `utf-8` (a BOM is accepted), `cp1252`, `latin-1`, ... | `utf-8` |
| `decimal` | `comma` or `dot`: how numbers are written in the export | `dot` |
| `<normalized column>` | the exact name of the source column | not mapped |

Source column names are matched after trimming, ignoring case if that is unambiguous. If a name contains a `:` or starts with a special character, put it in quotes.

## What it reports

| Code | Level | Meaning |
|---|---|---|
| `MISSING_SOURCE` | FAIL | A mapped source column is not in the export. |
| `UNMAPPED_COLUMN` | WARN | Export columns that no mapping line uses (ignored). Check that nothing important is left out. |
| `EMPTY_TARGET` | WARN | Normalized columns with no mapping line (written empty). |
| `EMPTY_VALUES` | WARN | Mapped columns that have empty cells. |
| `EMPTY_CODE`, `DUP_CODE` | FAIL | A row without a product code, or the same code twice. |
| `BAD_QUANTITY` | FAIL | Not a number, or thousands separators in the wrong places. |
| `ROW_LENGTH` | FAIL | More fields than the header, usually a wrong delimiter. |
| `BAD_COUNTRY`, `BAD_HS` | WARN | Malformed code (written as found). |
| `FORMULA_CELL` | WARN | A cell starts with `=` or `@`, or with `+` or `-` and is not a plain number. A spreadsheet would run it as a formula. It is written as found: open the output as text. |
| `NO_ROWS`, `ENCODING`, `MAPPING`, `MAPPING_YAML` | FAIL | Empty export, undecodable file, or a mapping problem. |

## Writing your own mapping

1. Export from your system as CSV and open the header row.
2. Copy `mapping.example.yaml`, set `delimiter`, `encoding` and `decimal` to match the export.
3. For each normalized column, write the name of the export column that holds it.
4. Run the adapter, read every WARN, fix the mapping or the export, repeat.

Keep real exports out of the repository: they are your business data. Use fictional rows (`ACME-001`) in anything you commit.
