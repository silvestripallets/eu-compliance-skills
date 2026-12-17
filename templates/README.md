# Printable document templates

This folder holds HTML templates for working documents that a person prints, reads, signs off and files. Each template is one self-contained file. It has no scripts, no network fonts, no images loaded from elsewhere, and no external stylesheet. A filled template opens offline in any browser and prints to A4.

`STYLE.md` is the style guide. It explains the page, type, colour and layout rules and lists what is not allowed. Read it before you change a template or add one.

The templates only lay out data that you provide. They do not check a regime, decide scope or state that anything complies. Every legal statement in a filled document comes from your own data, and a person is responsible for it.

## What is here

| File | Use it for | Repeat block and its columns |
|---|---|---|
| `supplier-evidence-request.html` | Asking one supplier for evidence that only they hold. Lists what you already have, so they do not send it twice. Tick boxes for the reply. | `items`: `item_no, product, evidence, why_supplier, already_held` |
| `it/supplier-evidence-request.html` | The same request in Italian. Same fields and columns as the English file. | as above |
| `technical-file-index.html` | Index of the documents in the technical file for one product family, with the state of each. | `documents` (states=`status`): `doc_no, document, reference, version, location, status, last_verified, verified_by` |
| `open-items-report.html` | Printing the open-items list (the CSV that `core/scripts/open_items.py` checks). | `items` (optional `next_step`, `due`): `id, item, owner, next_step, due, status` |
| `counterparty-dossier-index.html` | Printing the manifest of one counterparty dossier (the `MANIFEST.csv` that `core/scripts/dossier.py` keeps). | `files` (optional `note`): `direction, path, added_on, sha256, note` |
| `sources-register.html` | Printing a facts file: each fact with its state, source link, locator and checker. | `facts` (states=`status`): `id, claim, status, source_url, locator, last_verified, verified_by` |
| `daily-report.html` | A one-page daily report: items closed since the last report, and up to five yes-or-no questions for the person who decides. | `closed`: `id, item, result, evidence`; `questions` (max 5): `question, why` |
| `brand.example.yaml` | Your organisation name, accent colour, font stack and optional logo. Copy it and fill it in. | |

Document-level fields, the ones in the YAML file:

| Template | Fields |
|---|---|
| supplier-evidence-request | `doc_ref, date_prepared, prepared_by, release_state, supplier_name, supplier_ref, supplier_contact_role, products_concerned, reply_by, reply_to, already_read` |
| technical-file-index | `doc_ref, date_prepared, prepared_by, release_state, family_code, family_name, product_codes, index_version, open_items_ref` |
| open-items-report | `doc_ref, as_of, prepared_by, release_state, scope, check_result` |
| counterparty-dossier-index | `doc_ref, date_prepared, prepared_by, release_state, counterparty_name, counterparty_ref, counterparty_role, manifest_check` |
| sources-register | `doc_ref, date_prepared, prepared_by, release_state, register_name, facts_file` |
| daily-report | `doc_ref, report_date, prepared_by, release_state, open_items_total, open_items_ref` |

`release_state` is printed in the body and in the footer of every page, for example `DRAFT, not released`. Fields such as `check_result` and `manifest_check` print what a person reports about a check they ran. The template does not run the check.

## Filling a template

```
python core/scripts/render_template.py templates/open-items-report.html \
  --yaml examples/synthetic/templates/open-items-report.yaml \
  --rows items=examples/synthetic/templates/open-items-report.items.csv \
  --brand examples/synthetic/templates/brand.synthetic.yaml
```

This is a dry run on the synthetic example. Add `--out report.html` to write the file.

- `--yaml FILE` gives the document fields in restricted YAML (`key: value`). Quote any value that looks like a number with a trailing zero or like `true`/`false`, because the YAML reader would change how it prints. The script refuses those values unquoted.
- `--csv FILE --row N` takes the document fields from one CSV row instead.
- `--rows NAME=FILE.csv` gives the rows of the repeat block `NAME`. Repeat the option for each block.
- `--brand FILE` is your brand file. Without it the script uses `templates/brand.example.yaml` and prints a WARN.
- Without `--out` nothing is written (a dry run). An existing output file is replaced only with `--force`.
- `--allow-empty` lets a block have zero rows. `--allow-extra-columns` turns a row column the template does not use into a WARN instead of a FAIL.

The output is written only when there is no FAIL. The script stops on:

- a placeholder with no value, or a field or column the template does not use (often a typo);
- an empty value, or a stand-in such as `TBD`, `n/a`, `TODO`, `-` or `da definire`. Write the real state instead, for example `none held` or `not checked`;
- a state other than `VERIFIED`, `INFERRED` or `MISSING`;
- a `VERIFIED` row without a claim, an https source link, a locator, an ISO date and the name of the person who checked it;
- a brand accent colour with less than 4.5:1 contrast on white, a font outside the system stack, or a logo that is not a small PNG, JPEG or clean SVG.

Values are HTML-escaped. Inside `<style>` they are CSS-escaped. The logo is embedded in the file as a data URI.

Each block has its own rules. Columns listed as optional may be empty, and the template prints `none` or `not recorded` in that cell. Every other cell needs a value.

### Facts files

A facts file (`facts.csv`) has more columns than the sources register prints: `excerpt`, `excerpt_sha256`, `volatile` and `publishable`. Render it with `--allow-extra-columns`. The register says where the full record is kept, in the `facts_file` field.

The template does not filter on `publishable`. If the printed register leaves your organisation, remove the rows marked not publishable first.

## Checking a document

```
python core/scripts/check_html.py templates/
python core/scripts/check_html.py --filled examples/synthetic/templates/
```

`check_html.py` reads one file or every `*.html` below a folder. It reports FAIL for:

- external URLs, scripts, event handlers and active content;
- a missing `lang`, `<title>`, charset or A4 `@page` rule;
- tables without header cells, header cells without `scope`, and skipped heading levels;
- fonts outside the system stack and `@font-face`;
- images without `alt`;
- gradients, glass effects, emoji and dummy text.

It reports WARN for text under 9 pt, contrast under 4.5:1, tables without a caption, a missing `<main>`, relative links, shadows and rounded corners. `--filled` also reports FAIL for any `{{placeholder}}` left in the file. `--strict` makes a WARN exit with code 1 as well.

Both scripts follow the repository conventions. They use the Python standard library only, take `--help` and `--selftest`, and exit with 0 (pass), 1 (FAIL) or 2 (usage or file error).

## Template syntax

- `{{name}}` is a field. Names use letters, digits, `_` and `.`.
- A repeat block wraps the markup for one row:

  ```
  <!-- repeat: items states=status max=5 optional=next_step+due -->
  <tr>...{{item}}...</tr>
  <!-- /repeat -->
  ```

  `states=COL` means that column holds VERIFIED, INFERRED or MISSING. `max=N` caps the rows. `optional=A+B` lets those columns be empty. Blocks cannot be nested.
- Derived values, filled by the script:
  - `{{NAME.count}}` is the number of rows;
  - with `states=`, `{{NAME.n_verified}}`, `{{NAME.n_inferred}}` and `{{NAME.n_missing}}` are the counts;
  - in each row, `{{row_no}}` is the row number, `{{COL_class}}` is the state in lower case for the label style, and `{{COL_link}}` turns a `*_url` column into a link if it is a clean https URL.
- Brand values: `{{brand_organisation}}`, `{{brand_accent}}`, `{{brand_font_stack}}`, `{{brand_logo}}`.
- Any other HTML comment is removed from the output, so notes for template authors can stay in the template.

Every template starts its CSS with the block between `/* BASE:START` and `/* BASE:END */`. The block is the same in every file, and a test checks that. Change it in all templates at once.

## Examples

`examples/synthetic/templates/` has fictional data for every template, the filled output (`*.example.html`), a synthetic brand file and logo. `examples.csv` lists the exact inputs for each output. A test renders each example again and compares it with the stored file, so a template change that alters the output shows up in the test run. After a deliberate change, render the examples again with the arguments in `examples.csv` and `--force`.

## Limits

- The running header, the footer and `Page N of M` use CSS page margin boxes. Chrome and Edge 131 or later and WeasyPrint print them. Other renderers print the body correctly but drop the header, the footer and the page numbers.
- A block with zero rows prints its table header only. The counts at the top of the document show the zero.
- Visual checks were done on Chrome PDF output at A4. Other browsers and printers may break lines or pages in other places.
- The templates are not locked with a SHA-256 manifest yet (see `docs/DESIGN.md`, principle 5).

## Out of scope

There are no templates for declarations of conformity, certificates, signatures or any other document that states compliance. Such a document is a legal statement by a named person, and this repository does not generate one from a template. The templates also contain no dates, thresholds, deadlines or scope verdicts from any regulation.
