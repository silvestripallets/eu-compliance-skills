# Licences

This repository uses two licences, one for code and one for content, each in its own file.

| What | Licence | File | SPDX |
|---|---|---|---|
| Code: scripts, tests, CI and hook configuration | Apache License 2.0 | [`LICENSE`](LICENSE) | `Apache-2.0` |
| Content: skills, guides, templates, documents, example data | Creative Commons Attribution 4.0 International | [`LICENSE-CONTENT`](LICENSE-CONTENT) | `CC-BY-4.0` |

Both licences ask for attribution. [`NOTICE`](NOTICE) carries the project name and the contributors' credit line.

## Which path falls under which licence

### Apache-2.0 (code)

- `core/scripts/` (all `*.py`)
- `tests/`
- `.github/workflows/` and `.github/dependabot.yml`
- `hooks/claude-settings.example.json`
- `.claude-plugin/marketplace.json` and `*/.claude-plugin/plugin.json` (plugin manifests)
- `.gitattributes`, `.gitignore`

### CC-BY-4.0 (content)

- Every `SKILL.md` and every file under a skill's `references/` or `examples/` (`core/skills/`, `plugins/*/skills/`)
- `plugins/*/sources.csv` (the pointer tables of the regime guides)
- `presets/`, `profile/`, `adapters/` (the README and the example mapping)
- `templates/`
- `examples/synthetic/` (fictional example data)
- `docs/`
- `README.md`, `README.it.md`, `CONTRIBUTING.md`, `SECURITY.md`, `AGENTS.md`, `CHANGELOG.md`, this file
- `.github/ISSUE_TEMPLATE/` and `.github/PULL_REQUEST_TEMPLATE.md`

A file that is not listed follows its nature: executable code is Apache-2.0, prose and data are CC-BY-4.0.

### Plugin manifests

The `license` field in a plugin manifest holds a single value and cannot express two licences. A plugin bundle contains both code and content; this table decides which licence covers which file inside it.

## What is not covered by either licence

### EU and Italian legal texts

The texts of EU and Italian legislation are **linked, never copied**. Only the Official Journal of the European Union is authentic for EU legislation; EUR-Lex pages, consolidated versions, Normattiva and every other site are tools for reading it. The regime guides give article pointers and links so that you read the official text yourself.

The only passages of third-party texts stored in this repository are short excerpts in `plugins/*/sources.csv`, repeated in the guides' skill and reference files (article titles, headings, and in a few rows one definition sentence or one annex row). They exist so that a pointer can be hashed and re-checked. They remain the texts of their publishers and are not licensed by this project. Do not read them as a substitute for the act.

### Third-party software

CI uses third-party GitHub Actions and, for tests, the `pytest` package. They are not part of this repository and keep their own licences. The scripts need only the Python standard library.

### No guarantee

Both licences disclaim warranties. In addition, nothing in this repository is legal advice; see [`docs/LIMITS.md`](docs/LIMITS.md).

## Contributing

By contributing you agree that your code is licensed under Apache-2.0 and your content under CC-BY-4.0, as set out above. See [`CONTRIBUTING.md`](CONTRIBUTING.md).
