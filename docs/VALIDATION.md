# Validation

What has been checked, what has not, and how to add a case. These runs document behaviour on synthetic cases. They show that the scripts catch what they were built to catch. They do not show that your own file is correct; that needs your own verification, against the official text, by a person.

## What is tested

- **Unit tests.** `python -m pytest tests -q` runs the whole suite (1928 tests when this page was last updated; the number grows, so run the command for the current one). Every gate has tests that must fail: a planted defect that the check has to report, with the exact code. Scripts covered: facts check, draft gate, registers, locked texts, dossiers, open items, profile check, CSV adapter, send-blocking hook, template renderer, HTML checker, the restricted YAML reader.
- **Pointer tables.** `tests/test_sources.py` reads every `plugins/*/sources.csv` and fails if a row is not INFERRED, carries a `verified_by`, lacks its link, locator or excerpt, or has an excerpt that no longer matches its SHA-256. A person who verifies a row changes that test in the same pull request.
- **Self-tests.** Every script in `core/scripts/` has `--selftest`. It plants defects in memory and exits 0 only if each is detected. CI loops over every script.
- **Skill examples.** `tests/test_skill_examples.py` runs the example commands that the skills promise, with a fixed date, so a drift between a skill and a script fails the build. `tests/test_skill_commands.py` checks that every script command quoted in a skill, guide or doc uses only flags the script really has.
- **Privacy scan.** `tests/test_no_private_data.py` walks the tree and fails on emails outside reserved example domains, drive and network paths, IBAN-like, VAT-like and fiscal-code-like strings, phone-like numbers and any term in a local denylist. It reports file and line, never the matched text. CI also runs gitleaks over the whole history.
- **CI.** `.github/workflows/ci.yml` runs the tests and the self-tests on Ubuntu and Windows, with Python 3.9 and 3.13, on every push and pull request. Actions are pinned by commit SHA.
- **Freshness.** `.github/workflows/freshness.yml` runs every Monday and on demand. It runs the facts check with `--strict` on every `sources.csv` and every file named `*facts*.csv` under `plugins/`, and probes their links (an HTTP status, nothing more). A failure is meant to make somebody look. Until its first scheduled run on GitHub, its commands have only been run by hand, without the link probe. The sample facts in `examples/synthetic/` carry fixed dates, so the weekly job leaves them out; the tests check them with a pinned `--today`.

## What is not tested

- **No independent legal review.** No lawyer or authority has reviewed the guides, the pointers or the questions. Every pointer in `plugins/*/sources.csv` is INFERRED.
- **No third-party evaluation.** Nobody outside the project has measured whether an agent that uses these skills makes fewer mistakes.
- **No pilot.** The skills have not yet been used on a real company's file by outside people. That is the plan for v0.2.
- **No test of agent behaviour.** The tests run the scripts. They do not test whether a language model reads a skill, follows it, or obeys it late in a long session.
- **No test of your setup.** The hook must be tested in your own project, with your connectors, and again after every Claude Code upgrade (`hooks/README.md`).
- **Meaning.** The checks match patterns. They cannot tell that a sentence is true. See [LIMITS.md](LIMITS.md).

## How to add a case

### A new check, or a new pattern in an existing check

1. Add the planted defect to the script's `--selftest`, with the code the check must report.
2. Add a pytest case next to the existing ones in `tests/test_<script>.py`: a defect that must fail (exit code 1 and the expected code in the output) and, where it matters, a near miss that must pass.
3. Run `python -m pytest tests -q` and `python core/scripts/<script>.py --selftest`.

### A new synthetic example

1. Put the files in `examples/synthetic/`, fictional only: "Example Pallets Ltd", `example.com`, `example.org`, codes like `ACME-001`. No real names, no real addresses.
2. Add a test in `tests/test_skill_examples.py` that runs the script on them with a fixed `--today` and asserts both the exit code and the codes in the output.
3. Run the privacy scan: `python -m pytest tests/test_no_private_data.py -q`.

### A new or changed source pointer

1. Add or change the row in `plugins/<regime>/sources.csv` with link, locator, excerpt, SHA-256, retrieval date (see [CONTRIBUTING.md](../CONTRIBUTING.md)).
2. Run `python core/scripts/facts_check.py plugins/<regime>/sources.csv`.
3. Leave the row INFERRED. A person changes it to VERIFIED after reading the source and puts their name in `verified_by`.

### A reported failure in the field

If the repository missed something in real use, open the issue form "Bug in a script" with a synthetic reproduction. A real draft or a real file must never be attached; cut it down to fictional text first.
