# Contributing

Thank you for helping. This repository is a method for running EU compliance files with an AI agent. It is not legal advice, and it carries no dated legal conclusions in version 0.1. Read [docs/DESIGN.md](docs/DESIGN.md) and [docs/LIMITS.md](docs/LIMITS.md) before you start.

The most useful contribution is a report that a pointer is wrong or stale. Use the issue form "Wrong or stale source".

## The evidence rule

Any normative pointer (an article, an annex, a standard clause, a guidance page) needs all of this:

1. Primary source link: the Official Journal or the official body's page, not a vendor page or a summary.
2. Locator: article, paragraph, annex, section.
3. Quoted excerpt: short, verbatim.
4. SHA-256 of the excerpt: of the UTF-8 text, stripped of leading and trailing whitespace.
5. Retrieval date.
6. For a VERIFIED fact: the name of the person who read the source and checked the claim.

Compute the hash like this:

```
python -c "import hashlib,sys; print(hashlib.sha256(sys.argv[1].strip().encode('utf-8')).hexdigest())" "Subject matter"
```

An AI agent may propose a row and mark it INFERRED. Only a person marks a row VERIFIED, after opening the source. The column layout is in `docs/DESIGN.md`; `python core/scripts/facts_check.py FILE.csv` checks a file. A date, a threshold or a scope statement is accepted only as a VERIFIED row with a name, and not before the verified-claims memo planned for v0.2.

## No personal or company data

No real company, client, supplier, person, address, email, order, price or credential, not even in a "harmless" example, and not in a screenshot or a log. Use "Example Pallets Ltd", `example.com`, `example.org`, `ACME-001`. If you find real data already in the repository or in its history, do not open a public issue: follow [SECURITY.md](SECURITY.md).

## Propose a new regime plugin

1. Open an issue with the form "New regime or preset proposal" first. Say which regime, which official sources, who would verify the pointers.
2. Copy the structure of an existing guide under `plugins/`: `.claude-plugin/plugin.json`, `skills/<regime>-guide/SKILL.md`, and the references `pointers.md`, `confusion-questions.md`, `evidence-checklists.md`, plus a `sources.csv` in the facts format.
3. The guide gives only where to read, what to ask and what evidence to collect. No dates, thresholds, sanctions or scope verdicts.
4. Every row of `sources.csv` is INFERRED unless a named person has verified it.
5. Add the plugin to `.claude-plugin/marketplace.json`.
6. Add tests, including a case that must fail, and make sure the existing tests still pass.

## Propose a preset

Copy `presets/_skeleton/` to `presets/<your-sector>/` and follow its README. A preset is data scaffolding: product families, the guides to read for each, the evidence to collect. It never says whether a regime covers a product or a firm. Use fictional data.

## Change a script

Standard library only, Python 3.9 and later, `--help` and `--selftest` kept. A new check comes with a test that must fail. Do not loosen an existing check to make something pass.

## Run the checks

```
python -m pytest tests -q
python -m pytest tests/test_no_private_data.py -q
python core/scripts/<script>.py --selftest
```

The second line is the privacy scan. It reports file and line, never the matched text. You can add your own terms to a local, gitignored `private/denylist.txt`, one per line. CI also runs gitleaks over the whole history.

## Pull requests

- Fill in the pull request template. Keep each pull request to one change.
- Run the `humanizer` skill on prose: plain sentences, no hype, no emoji.
- A maintainer reviews every pull request. A change to a normative pointer is checked against the primary source by the reviewer, not only by the tests.
- Reviewers may ask you to remove a claim they cannot trace to a source. That is normal.

## Licences

Code you contribute is licensed under Apache-2.0, content under CC-BY-4.0, as listed in [LICENSES.md](LICENSES.md). Do not contribute anything you do not have the right to license that way.
