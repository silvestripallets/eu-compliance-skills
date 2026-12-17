# Sources log (regime guides, v0.1)

Date of every retrieval below: 2026-12-12. All rows in `plugins/*/sources.csv` are status INFERRED: an agent read the page; a person has not verified it.

## Method

- Pages were downloaded and parsed by script; each excerpt in `sources.csv` was read from the saved file of the URL named in that row, then hashed.
- Normalisation applied to every excerpt before hashing: HTML tags removed, entities decoded, non-breaking spaces turned into ordinary spaces, runs of whitespace collapsed to one space, leading and trailing whitespace stripped. `excerpt_sha256` is the SHA-256 of the UTF-8 bytes of that string, which is the excerpt exactly as written to the CSV.
- Excerpts are headings and titles, one definition sentence (Regulation (EU) 2019/2072, Article 2) and one annex row (EUDR Annex I, heading ex 4415), chosen so that no application date, threshold or verdict enters the repo through an excerpt.
- Where a heading in a PDF carries an adoption year in brackets, the bracketed year is omitted from the excerpt and the excerpt is the remaining exact text. The title of Regulation (EU) 2023/1115 is excerpted from the words after the date of the act.
- Italian titles from Normattiva are copied as displayed, including the parentheses and double parentheses the site prints.
- Article titles for Regulation (EU) 2023/1115 come from the consolidated text; the title of the act comes from the text as published. Titles and numbering can differ between the two; each row cites one URL only.
- No text was copied from private notes. Pages were read in this session.

## Fetched and used (HTTP 200)

| URL | Used for |
|---|---|
| https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32025R0040 | PPWR article and annex titles (`ppwr`, `epr-conai`) |
| https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32023R1115 | title of the act as published (`eudr`) |
| https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:02023R1115-20260918 | EUDR consolidated article, annex and Annex I row text (`eudr`) |
| https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32016R2031 | Articles 43, 96, 97, 98 (`ispm15-fitok`) |
| https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32019R2072 | Article 2 definition of 'official statement' (`ispm15-fitok`) |
| https://www.ippc.int/static/media/files/publication/en/2019/02/ISPM_15_2018_En_WoodPackaging_Post-CPM13_Rev_Annex1and2_Fixed_2019-02-01.pdf | ISPM 15 section headings (read as text with pdftotext, UTF-8) |
| https://www.ippc.int/en/core-activities/standards-setting/ispms/ | list entry "ISPM 15" (`ispm15-fitok`) |
| https://fitok.conlegno.eu/it/i-nostri-marchi/fitok/ispm-n-15-in-italia-fitok | page heading (`ispm15-fitok`) |
| https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2021-02-02;19~art34 | Art. 34 title |
| https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2021-02-02;19~art41 | Art. 41 title |
| https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2006-04-03;152~art217 | Art. 217 title |
| https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2006-04-03;152~art218 | Art. 218 title |
| https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2006-04-03;152~art219 | Art. 219 title |
| https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2006-04-03;152~art220 | Art. 220 title |
| https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2006-04-03;152~art221 | Art. 221 title (also the Part Four, Title II heading) |
| https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2006-04-03;152~art222 | Art. 222 title |
| https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2006-04-03;152~art223 | Art. 223 title |
| https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2006-04-03;152~art224 | Art. 224 title |
| https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2006-04-03;152~art225 | Art. 225 title |
| https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2006-04-03;152~art226 | Art. 226 title |
| https://environment.ec.europa.eu/topics/waste-and-recycling/packaging-waste_en | section heading (`ppwr`) |
| https://environment.ec.europa.eu/publications/guidance-document-packaging-and-packaging-waste-regulation-ppwr_en | redirects to https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=PI_COM%3AC%282026%293702 (200); title and contents-list headings of the Commission guidance notice (`ppwr`) |
| https://environment.ec.europa.eu/topics/forests/deforestation/regulation-deforestation-free-products_en | page heading (`eudr`) |
| https://environment.ec.europa.eu/publications/faq-eudr-implementation_en | page heading (`eudr`) |
| https://www.rilegno.org/ | page title only (`epr-conai`) |
| https://www.conai.org/imprese/servizi-gestione-adempimenti-consortili-e-opportunita-imprese/contributo-ambientale/ | headings only in `sources.csv`; the guide also mentions the topics suggested by the addresses of the page's links, which were listed but not opened. A plain HTTP client received 403; the page was then read through the Firecrawl scrape tool (status 200). Nothing from the rate table or the text under the headings is used in the repo |

## Fetched, read, not used in any row (HTTP 200)

| URL | Note |
|---|---|
| https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:02023R1115-20251226 | an earlier consolidated version of Regulation (EU) 2023/1115, fetched to compare article titles; not cited |
| https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2006-04-03;152 | index view only; the per-article URLs above were used |
| https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2021-02-02;19 | index view only; the per-article URLs above were used |
| https://www.ippc.int/en/publications/588/ | returned a different standard (a sampling standard), not ISPM 15; not used |

## Could not read

| URL | Outcome |
|---|---|
| https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:02025R0040-20260812 | HTTP 404. No consolidated PPWR text was read; the guide points to the text as published and tells the reader to look for the consolidated text on EUR-Lex |
| https://www.conai.org/ | HTTP 403 to a plain client; not read |
| https://www.conai.org/imprese/servizi-gestione-adempimenti-consortili-e-opportunita-imprese/contributo-ambientale/ | HTTP 403 to a plain client (read later through a scrape tool, see above) |
| https://green-forum.ec.europa.eu/nature-and-biodiversity/deforestation-regulation-implementation/information-system-deforestation-regulation_en | HTTP 502; not read, no row |
| https://www.fao.org/3/a-i1744e.pdf | HTTP 200 but returned a repository home page with no ISPM 15 content; not read, no row |
| https://www.ippc.int/en/core-activities/standards-setting/ispms/ (first attempt) | HTTP 502; a later attempt returned 200 and is the one used |

## Not attempted (no pointers written)

- Italian-language EUR-Lex versions of the regulations.
- Pages of the consortia other than those above (CONAI sub-pages, ConLegno service guide, ConLegno list of requesting countries), the Italian decrees on the EU deforestation regulation and on the EU packaging regulation, Commission delegated and implementing acts adopted after the texts above. The guides tell the reader to look for them; this repo makes no statement about them.

## Notes

- The Commission pages for both regulations show status and date information. It was seen and deliberately not copied into the repo.
- No date, threshold, rate, scope verdict, sanction or amendment status is stated anywhere in the guides, presets or profile files. Where a pointer concerns those topics (entry into force, application, sanctions), the row says the repo does not state them.

## Re-check of 2026-12-13 (second, independent agent review)

A second agent re-opened every source above on 2026-12-13 and compared each row of `plugins/*/sources.csv` with the page. All rows stay INFERRED, `verified_by` is empty and `publishable` is `no`: an agent cannot mark anything VERIFIED.

### Confirmed unchanged

- All 72 article and annex titles from EUR-Lex (Regulation (EU) 2025/40, the consolidated text of Regulation (EU) 2023/1115, Regulation (EU) 2016/2031), the title of Regulation (EU) 2023/1115 as published, the EUDR Annex I row for ex 4415 and the Regulation (EU) 2019/2072 definition of 'official statement' match the pages word for word.
- The EUR-Lex list of consolidated versions shows 02023R1115-20260918 as the latest for the EUDR and only 02025R0040-20250122 for the PPWR. The latest consolidated versions of Regulation (EU) 2016/2031 (02016R2031-20260706) and Implementing Regulation (EU) 2019/2072 (02019R2072-20261015) carry the same four article titles and the same definition sentence as the texts cited.
- The ISPM 15 headings match the IPPC PDF (adopted 2018, published 2019). The IPPC list of standards links the English edition at a FAO address; that file shows the same adoption and publication years. The PDF URL in the rows returned HTTP 502 on the first attempt and HTTP 200 (application/pdf) on a retry.
- The Normattiva titles of Legislative Decree no. 19 of 2021, Art. 34 and Art. 41, and of Legislative Decree no. 152 of 2006, Art. 217 to 226, match. The ConLegno and Rilegno headings match. The CONAI headings match (plain client: HTTP 403; read again through the Firecrawl scrape tool, status 200).
- The headings in the Commission guidance notice on Regulation (EU) 2025/40 match.

### Changed in the rows and guides

| Row or file | Change | Reason |
|---|---|---|
| `ppwr-ec-page` | locator and excerpt changed from section heading "Packaging and Packaging Waste Regulation (PPWR)" to page heading "Packaging waste"; hash recomputed | the page no longer has a heading with the old text; the phrase now appears only inside body sentences |
| `ppwr-guidance-*` (9 rows) | URL changed to https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=PI_COM:C(2026)3702 | the Commission publication page answers HTTP 301 to that EUR-Lex document (with an extra `qid` parameter, dropped here); the address without `qid` returns 200 with the same title and headings |
| `eudr-ec-page` | URL changed to https://environment.ec.europa.eu/topics/forests/eu-deforestation-regulation-eudr_en | the old address answers HTTP 301 to it; heading unchanged |
| `dlgs152-2006-art-219bis`, `dlgs152-2006-art-221bis` | new rows | the Normattiva index of Part Four, Title II also lists Art. 219-bis, 220-bis, 221-bis, 226-bis, 226-ter, 226-quater and 226-quinquies; the guide said "Articles 217 to 226". Rows were added for the two inserted articles closest to the guide's questions (re-use, autonomous systems); the others are named in the guide |
| `dlgs152-2006-parte4-titolo2` | claim lists the inserted articles | same reason |
| `conlegno-fitok-page`, `conai-cac-when` | claim reworded | the claims stated the consortium's role and who owes the contribution as fact; they now say these are the consortium's own statements |
| `epr-conai` pointers | Rilegno title written with an escaped pipe, as in the CSV | the table showed a slash instead of the pipe in the page title |
| guides, questionnaire, preset | wording | premises stated as fact without a pointer were turned into questions or given the article they come from (for example: Article 22 PPWR is no longer cited for contact details on the product, which Article 15 covers; Article 223 of the Italian code is no longer said to name a wood consortium) |

## AI Act guide (2026-12-17)

Every retrieval in this section is dated 2026-12-17. The rows are in `plugins/ai-act/sources.csv`, all INFERRED. Pages were downloaded with a plain client and every excerpt was checked to be present in the saved page before hashing, with the normalisation described under "Method".

Article titles, Annex III and the three definitions come from the consolidated text of Regulation (EU) 2024/1689 named in the rows (CELEX 02024R1689-20260727). Only the start of the definition of 'AI system' is quoted. The title of the act comes from the text as published, and the title of the amending act from the Official Journal. Only the title of Article 113 is quoted, not its body, which carries dates.

| URL (all HTTP 200) | Used for |
|---|---|
| https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:02024R1689-20260727 | article and annex titles, definitions |
| https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32024R1689 | title of the act as published |
| https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=OJ:L_202601744 | title of the amending act |
| the Commission pages under https://digital-strategy.ec.europa.eu/en/ named in the rows, and https://ai-act-service-desk.ec.europa.eu/en | page headings |
| https://www.normattiva.it/ (the per-article URLs in the rows) | headings of Law no. 132 of 2025, Art. 11 and 20, and of Legislative Decree no. 152 of 1997, Art. 1-bis |

Three rows were added on the same date: two headings from the table of contents of the Commission guidelines on Article 50 (https://ec.europa.eu/newsroom/dae/redirection/document/131215, PDF, sections 3 and 6.2.1) and the heading of Art. 13 of Law no. 132 of 2025 (https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:legge:2025-09-23;132~art13). Both were read through a scraping service as text, each excerpt was present on one line of that text, and only the first pages of the PDF were read by it.

Not attempted: a national pointer for any country other than Italy, the implementing and delegated acts under the AI Act, standards, the Italian decrees adopted under Law no. 132 of 2025, and pointers into the Italian-language text of the acts (`README.it.md` links it). The EUR-Lex page for the act listed two consolidated versions, 02024R1689-20240712 and 02024R1689-20260727; the second is the one cited.
