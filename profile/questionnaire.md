# Profile questionnaire (7 questions)

Plain-language questions an agent asks once, to fill `profile.yaml`. Answers are the firm's own facts. Anything that depends on a legal definition is not asked here: the agent derives it from the official text and records the source.

For each question: why we ask, what the agent derives from official sources instead of asking you, and which profile key it feeds.

## Before question 1: what reached your desk?

One opening question that is not part of the profile: a customer request, a letter from an authority, an audit of your own, or nothing in particular. The answer goes on the open items list with an owner and decides which regime guide to read first. It feeds no profile key.

## 1. What do you do with the product?

Do you make it, have it made for you, import it, resell it, repair or process it, or only use it? Answer per product if the answer differs.

- Why we ask: the guides' questions and the documents to collect are organised by what the firm does with each product, and the same firm can do different things with different products. Which duties follow is read from the official texts, not from this answer.
- The agent derives, instead of asking: the legal role names for each activity, by reading the definitions in the regulations and the Commission guidance. It never decides a role from the business name.
- Profile key: `role_in_supply_chain`.

## 2. Which products do you handle, and what customs code do you use, if you know it?

List the products with your own code and a short description. Add the customs / NC code exactly as it appears on your own import, export or supplier documents. If you do not know it, say so.

- Why we ask: the guides compare your product description and customs code with the official annexes. We do not guess a code.
- The agent derives, instead of asking: the text of the official annex rows to compare with. It does not assign a code to your product.
- Profile key: `products` (product codes only; names, descriptions and customs codes go into the normalized product list, not the profile).

## 3. Where do you sell, and where do you buy from?

Countries (and Italian regions if it matters) where your customers are, and where your wood, components and packaging come from.

- Why we ask: the guides ask, for each regime, which tasks the text leaves to national rules and registers, and whether it treats import and export flows differently from sales inside the EU. Those questions need your countries.
- The agent derives, instead of asking: which national rules and registers exist for each country, from the official gazettes and ministry pages, with a link and a retrieval date.
- Profile key: `countries`.

## 4. How big is the firm, and when was it set up?

Roughly how many people work for you (an approximate figure is fine), your approximate yearly turnover as a range, and the year the company was founded.

- Why we ask: a definition you read may refer to a size category or to other facts about the firm. We need your figures, not your own judgement about the category; the founding year is recorded only in case a definition you read refers to it.
- The agent derives, instead of asking: the size category, by reading the definitions the regulation cites and comparing them with your figures. It records the definition used, the source and the date. It does not ask you to pick a category.
- Profile key: `size_class` (a label a person chooses from your figures and the cited definition; the profile check draws no legal conclusion from it).

## 5. Who first puts the product on the EU market?

Is it you, a customer, a supplier, or an importer you buy from? If you are not sure, say what you know about who ships it first into the EU and who sells it first to a customer in the EU.

- Why we ask: the definitions the guides point to use terms such as "placing on the market" and "making available on the market for the first time", and the firm that does that is not necessarily the firm that made the product. Your answer is compared with those definitions.
- The agent derives, instead of asking: what "first making available" and "placing on the market" mean in each regulation, by reading the definitions, and which flows in your answer match them.
- Profile key: `role_in_supply_chain` (more detail per flow in the dossier).

## 6. Which system holds your product and order data?

For example an ERP, an accounting package, a spreadsheet or a folder of PDFs. Name it, and tell us which formats it can export (CSV, Excel, PDF).

- Why we ask: the agent reads your product list through an adapter, so it needs to know where the data is and which export you can give it.
- The agent derives, instead of asking: nothing. Column names are mapped once with you, using a sample export that contains no real personal data.
- Profile key: `erp`.

## 7. Which output formats do you need?

PDF, Word, Excel, an electronic signature flow, an HTML page, or something else.

- Why we ask: the agent prepares drafts and checklists in the formats you can actually open and sign.
- The agent derives, instead of asking: nothing. Drafts stay drafts; a person releases them.
- Profile key: `output_formats`.

## Also recorded without asking

- `sector`: from the preset you choose (for example `wood_packaging` for the `wood-pallet` preset).

## After the questionnaire

The agent writes `profile.yaml` from the answers, runs the profile check, and lists the questions still open (unknown customs code, unknown role) as MISSING with an owner and a next step. It does not fill gaps by guessing.
