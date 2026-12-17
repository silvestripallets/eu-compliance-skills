## What this changes

<!-- One change per pull request. Say what and why in a few plain sentences. -->

## Checklist

- [ ] Tests pass: `python -m pytest tests -q`. Every new check has a test that must fail.
- [ ] Self-test of each script I touched passes: `python core/scripts/<script>.py --selftest`.
- [ ] No private data: the privacy scan passes (`python -m pytest tests/test_no_private_data.py -q`). No real company, person, client, supplier, address, email or credential anywhere, including in examples and logs.
- [ ] Every normative pointer I added or changed has a primary source link, a locator, a quoted excerpt, the SHA-256 of the excerpt and a retrieval date.
- [ ] No dated legal conclusion (application date, deadline, threshold, sanction, scope verdict), unless it is a VERIFIED fact and I name the person who verified it below.
- [ ] Facts I added are INFERRED. Only a person marks a fact VERIFIED.
- [ ] I ran the `humanizer` skill on the prose I wrote: plain sentences, no hype, no emoji.
- [ ] I did not edit a locked text, or I ran `lock_texts.py lock DIR MANIFEST --update` and explain the change here.
- [ ] Commands I quote in documents were run, and their flags checked with `--help`.

## Verified facts, if any

<!-- Fact id, source link, name of the person who read the source, date. Leave empty if none. -->
