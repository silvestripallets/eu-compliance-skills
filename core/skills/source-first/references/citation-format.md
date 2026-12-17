# Citation format

Use this shape everywhere: reports, drafts, `facts.csv` rows.

```
<Act type> (EU) <year>/<number> (<short name>), Article <n>(<paragraph>)[, point <x>],
<version read: original OJ text | consolidated version dated <date>>,
<official link>, retrieved <YYYY-MM-DD>.
```

Placeholders above are not values. Fill them only from the text you opened.

## Official links
- Official Journal text: `https://eur-lex.europa.eu/eli/<type>/<year>/<number>/oj`
- Consolidated text: use the consolidated-version link shown on the act's EUR-Lex page, and note the consolidation date.
- Commission guidance and FAQ: the page on the europa.eu site that publishes it; note the document date and the retrieval date.

## In `facts.csv`
- `claim`: the point in your own words, one sentence.
- `source_url`: the link above.
- `locator`: `Article <n>(<p>)` or `Annex <x>, point <y>` or `section "<title>"`.
- `excerpt`: the quoted passage, short, verbatim.
- `excerpt_sha256`: hash of the stripped excerpt.
- `last_verified`, `verified_by`: filled by the person who opened the source.
- `volatile=yes` for consolidated texts and guidance pages.

## Limits on what you may write
- Quote briefly; do not paste whole articles into drafts.
- Do not state dates, thresholds or scope conclusions unless they are in a `VERIFIED` fact that you cite with `[fact:ID]`.
- When two sources differ, list both citations and write `Not determinable from the sources read. Read here: <links>.`

## Advisor answers
Row per advisor, status `INFERRED`: `claim` = the question and the advisor's answer, `source_url` empty or the written reply stored in the dossier, `locator` = date of reply, `verified_by` empty. A person's decision is a separate row that cites the advisor rows.
