# Security policy

## Report privately

Use GitHub private vulnerability reporting: open the repository's **Security** tab and choose **Report a vulnerability**, or go to https://github.com/silvestripallets/eu-compliance-skills/security/advisories/new. Do not open a public issue for anything in the list below.

Report privately:

- a flaw in a script, in the send-blocking hook or in a CI workflow;
- real data in the repository or in its history (a company, a person, an address, an email, an order, a credential or token);
- a way to make a check pass that should fail, when it lets something dangerous through (for example a send that the hook should refuse).

Say what you saw, where (file, line, commit), and how to reproduce it. Do not include the leaked data itself in the report if a file path and a commit are enough.

## What is in scope

- `core/scripts/`, including `block_send_hook.py`
- `hooks/` and the example hook settings
- `.github/workflows/` and the other CI configuration
- data that should not be public, anywhere in the repository or its history

## What is not in scope

- A wrong or outdated legal pointer. That is not a vulnerability; use the issue form "Wrong or stale source".
- Limits that are already documented. The hook matches names and command text and is not a security boundary; `hooks/README.md` and `docs/LIMITS.md` list what it misses. A bypass that is not listed there is in scope.
- Problems in your own agent setup, your connectors or your credentials.
- Third-party software (GitHub Actions, Python, pytest, Claude Code). Report those to their maintainers.

## What to expect

This is a volunteer-run project. There is no guaranteed response time and no bug bounty. A maintainer will read each report, tell you whether it is in scope, and say what will be done. For leaked data, the first step is to remove it from the current tree; clearing it from the history may need a rewrite and will be discussed with you. If you leaked a credential, revoke it at its source first.

Only the latest released version is maintained.
