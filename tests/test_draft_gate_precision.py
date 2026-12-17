"""Precision of core/scripts/draft_gate.py: false positives removed, real claims still blocked, absence statements.

All sentences are invented. Three groups:
  * FALSE_POSITIVES  plain sentences that must not fail (a word that looks like a claim but is not one);
  * STILL_BLOCKED    real claims that must keep failing without a fact (a missed claim is worse than a false alarm);
  * absence          "no test report is available" passes only with a citable *absence* fact.
When a case is ambiguous the gate leaves it FAIL; the AMBIGUOUS list pins that choice (docs/LIMITS.md says so).
"""
import os
import sys
from datetime import date

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "core", "scripts"))

import draft_gate as dg  # noqa: E402
import facts_check  # noqa: E402

TEMPLATE = """\
From: sender@example.com
To: buyer@example.org
Subject: Product data for pallet ACME-001

Dear Buyer,

{sentence}

Kind regards,
Example Pallets Ltd
"""

TODAY = date(2026, 6, 1)
CFG = dg.build_config()[0]


def gate(sentence, cfg=CFG, facts=None, template=TEMPLATE):
    return dg.check_draft(template.format(sentence=sentence), cfg, facts, None)


def fails(res):
    return [r for r in res if r.level == "FAIL"]


def codes(res, level="FAIL"):
    return {r.code for r in res if r.level == level}


def brief(res):
    return [(r.level, r.code, r.message) for r in res if r.level != "PASS"]


# --------------------------------------------------------------------------
# 1. false positives that must go
# --------------------------------------------------------------------------
FALSE_POSITIVES = [
    # a hedge word with nothing about conformity, limits or substances around it
    "I valori ritenuti validi dal cliente sono riportati nel disegno.",
    "Abbiamo concordato un prezzo ragionevole per il lotto.",
    "Il prezzo ragionevole come ordine minimo è 10 EUR.",
    "Presumibilmente il camion arriva martedì.",
    "Le misure presunte del lotto sono nel disegno.",
    # a limit quoted as a datum, not a statement about the product
    "Il valore massimo ammesso è 100 mg/kg.",
    "Il limite previsto è di 100 mg/kg.",
    "Il limite di legge è pari a 100 mg/kg.",
    "The legal limit is 100 mg/kg.",
    "The maximum permitted value is 100 mg/kg.",
    "The legal maximum of 100 mg/kg applies to lead.",
    "Der Grenzwert beträgt 100 mg/kg.",
    "Der Grenzwert liegt bei 100 mg/kg.",
    "Il carico è di 1000 kg/m2.",
    # the name of a document that carries the statement is not the statement
    "Vi inviamo la dichiarazione di conformità del lotto 4.",
    "La dichiarazione di conformità in allegato riguarda il lotto 4.",
    "La dichiarazione UE di conformità riguarda il lotto 4.",
    "Il certificato di conformità riguarda il lotto 4.",
    "The declaration of conformity covers lot 4.",
    "The EU declaration of conformity covers lot 4.",
    "The certificate of conformity covers lot 4.",
    "Die Konformitätserklärung betrifft Charge 4.",
    "Die Konformitaetserklaerung betrifft Charge 4.",
    "Vi alleghiamo la documentazione di conformità per il Regolamento.",
    "The conformity documentation covers lot 4.",
    "La déclaration de conformité couvre le lot 4.",
    # the law quotes its own limit, with the number inside the sentence or the article cited after it
    "Il limite per i metalli pesanti (piombo, cadmio, mercurio e cromo esavalente) è di 100 mg/kg secondo l'articolo 5.",
    "Il limite per i metalli pesanti è di 100 mg/kg secondo l'articolo 5.",
    "The regulation sets a limit of 100 mg/kg for lead, cadmium, mercury and hexavalent chromium.",
    "The regulation lays down a maximum value of 100 mg/kg for heavy metals.",
    "Il regolamento fissa un limite di 100 mg/kg per i metalli pesanti.",
    "Die Verordnung legt einen Grenzwert von 100 mg/kg fest.",
    "Le règlement fixe une limite de 100 mg/kg pour les métaux lourds.",
]


@pytest.mark.parametrize("sentence", FALSE_POSITIVES)
def test_false_positive_does_not_fail(sentence):
    res = gate(sentence)
    assert not fails(res), brief(res)


# --------------------------------------------------------------------------
# 2. real claims that must keep failing (the "true positives")
# --------------------------------------------------------------------------
STILL_BLOCKED = [
    "The timber is deforestation-free.",
    "The supplier complies with Regulation (EU) 2025/40.",
    "PFAS are below applicable limits.",
    "Sostanze non aggiunte intenzionalmente.",
    "Das Holz wurde nicht absichtlich behandelt.",
    "Il contenuto è inferiore a 100 mg/kg.",
    "Il contenuto è sotto i 100 mg/kg.",
    "Il contenuto è entro 100 mg/kg.",
    "Il contenuto è al massimo 100 mg/kg.",
    "The content is below 100 mg/kg.",
    "Die Werte liegen unter 50 mg/kg.",
    "I valori sono ritenuti conformi.",
    "Si ritiene che il prodotto sia conforme.",
    "Il legno è ragionevolmente conforme.",
    "Il legno è ragionevolmente sicuro.",
    "Il materiale è ritenuto idoneo.",
    "Si ritiene che il legno sia non trattato.",
    "Si ritiene che il prodotto rispetti i requisiti.",
    "Il legno è sicuro e, ragionevolmente, non trattato.",
    "Il prodotto è conforme.",
    "Il prodotto è conforme al regolamento, come da dichiarazione di conformità.",
    "The product complies, see the declaration of conformity.",
    "Il prodotto contiene 5 mg/kg di piombo.",
    "The product contains 5 mg/kg of lead.",
    "Il limite è 100 mg/kg e il prodotto contiene 5 mg/kg.",
    "The legal limit is 100 mg/kg and the content is below 100 mg/kg.",
    "Il valore massimo ammesso è 100 mg/kg e il nostro prodotto è inferiore a 100 mg/kg.",
    "Il rapporto di prova copre il lotto 4.",
    "Il rapporto di prova è disponibile.",
    "Non è disponibile un rapporto di prova.",
    "No third-party test report is available.",
    "Das Holz ist vermutlich unbehandelt.",
    # the law's limit does not excuse a statement about the product in the same sentence
    "Il limite per i metalli pesanti è di 100 mg/kg e il nostro pallet contiene 5 mg/kg.",
    "Il limite per il nostro prodotto è di 5 mg/kg.",
    "The regulation sets a limit of 100 mg/kg and our product is below the limit.",
    "Il regolamento fissa un limite di 100 mg/kg e il prodotto è sotto il limite.",
    "The regulation sets a limit of 100 mg/kg. Our pallets are PFAS-free.",
    # the scope of a quoted limit holds only substances: a free word could hide a claim about the product
    "Il limite per le pedane, tutte prive di PFAS, è di 100 mg/kg.",
    "Il limite per i metalli pesanti (le pedane sono conformi) è di 100 mg/kg.",
    "Il limite per questa pedana è di 5 mg/kg.",
    # an Italian hedge wrapped over two lines
    "Si ritiene che il legno sia\nsicuro.",
]


@pytest.mark.parametrize("sentence", STILL_BLOCKED)
def test_real_claim_still_fails_without_a_fact(sentence):
    res = gate(sentence)
    assert "GATE_COMPLIANCE_NO_FACT" in codes(res), brief(res)


# Ambiguous on purpose: the gate leaves these FAIL (docs/LIMITS.md "What the gate does not do").
AMBIGUOUS = [
    "Il valore è 5 mg/kg.",                       # a measurement or a limit? cannot tell
    "Il lotto 4 ha 5 mg/kg.",
    "I valori ritenuti validi sono conformi.",    # the hedge sits next to a conformity word
    "Il prezzo ragionevole è conforme all'offerta.",
]


@pytest.mark.parametrize("sentence", AMBIGUOUS)
def test_ambiguous_case_stays_fail(sentence):
    assert "GATE_COMPLIANCE_NO_FACT" in codes(gate(sentence)), brief(gate(sentence))


# A limit counts as a quoted datum only when it is the subject of the sentence. After a verb it is a statement about
# the product ("the product meets the legal limit of 100 mg/kg") and the number is not excused.
LIMIT_AFTER_A_VERB = [
    "Il prodotto rispetta il limite di 100 mg/kg.",
    "The product meets the legal limit of 100 mg/kg.",
    "Das Produkt hält den Grenzwert von 100 mg/kg ein.",
    "The lead content is a maximum of 5 mg/kg.",
    "Il piombo ha un valore massimo di 5 mg/kg.",
    "Il valore previsto è 5 mg/kg.",
    "Per il piombo il limite è 100 mg/kg.",
    # a line break between the verb and the limit does not turn the limit into a sentence start
    "Il prodotto rispetta il\nlimite di 100 mg/kg.",
    "The product meets the\nlegal limit of 100 mg/kg.",
    "Das Produkt hält den\nGrenzwert von 100 mg/kg ein.",
]


@pytest.mark.parametrize("sentence", LIMIT_AFTER_A_VERB)
def test_a_limit_after_a_verb_is_not_a_quoted_datum(sentence):
    res = gate(sentence)
    assert "GATE_COMPLIANCE_NO_FACT" in codes(res), brief(res)


def test_a_limit_at_the_start_of_a_later_sentence_is_still_a_datum():
    assert not fails(gate("Vi mando il disegno. Il limite previsto è di 100 mg/kg."))
    assert not fails(gate("See the drawing. The legal limit is 100 mg/kg."))


def test_a_document_name_does_not_excuse_the_claim_next_to_it():
    res = gate("La dichiarazione di conformità dice che il prodotto è conforme.")
    msgs = " ".join(r.message for r in fails(res))
    assert "conforme" in msgs and "dichiarazione" not in msgs.replace("without a following", "")


def test_a_limit_datum_does_not_excuse_a_measured_value_in_the_same_sentence():
    res = gate("Il limite è 100 mg/kg e il prodotto contiene 5 mg/kg.")
    assert "5 mg/kg" in " ".join(r.message for r in fails(res))


# --------------------------------------------------------------------------
# 3. the attachment mention is a true warning
# --------------------------------------------------------------------------
def test_a_report_declared_as_attached_still_warns_when_no_attached_line_lists_it():
    res = gate("Il prodotto è descritto qui (rapporto di prova allegato).")
    assert "GATE_ATTACH_MENTION" in codes(res, "WARN"), brief(res)


# --------------------------------------------------------------------------
# 4. config: the exceptions and the absence patterns are config keys like the others
# --------------------------------------------------------------------------
def test_new_config_keys_exist_with_defaults():
    assert dg.DEFAULT_CONFIG["claim_exceptions"] and dg.DEFAULT_CONFIG["absence_patterns"]


@pytest.mark.parametrize("key", ["claim_exceptions", "absence_patterns"])
def test_an_invalid_regex_in_the_new_keys_is_a_config_error(key):
    with pytest.raises(ValueError):
        dg.build_config({key: ["("]})


def test_removing_the_exceptions_brings_the_false_positive_back():
    cfg = dg.build_config({"claim_exceptions": ["zzzz-never-matches"]})[0]
    assert "GATE_COMPLIANCE_NO_FACT" in codes(gate("Il valore massimo ammesso è 100 mg/kg.", cfg=cfg))
    assert "GATE_COMPLIANCE_NO_FACT" in codes(gate("The declaration of conformity covers lot 4.", cfg=cfg))


def test_every_default_exception_is_needed_by_a_test_phrase():
    import re
    for pat in dg.DEFAULT_CONFIG["claim_exceptions"]:
        rx = re.compile(pat, re.IGNORECASE)
        assert any(rx.search(s) for s in FALSE_POSITIVES), "no test phrase for exception %s" % pat


def test_time_stays_linear_on_repeated_exception_starts():
    import time
    for unit in ("limite ", "dichiarazione di ", "the legal limit ", "ritenuti ", "grenzwert "):
        text = unit * (200000 // len(unit))
        t0 = time.time()
        res = gate(text)
        assert res and time.time() - t0 < 10, unit


# --------------------------------------------------------------------------
# 5. absence statements: a person's declaration, with a scope and a date
# --------------------------------------------------------------------------
HEADER = facts_check.FIELDS + ["kind", "scope"]
STATEMENT = ("Jane Example checked the report archive of Example Pallets Ltd on 2026-05-20: "
             "no third-party test report exists for pallet ACME-001.")


def abs_row(**over):
    row = {"id": "ABS-1", "claim": "No third-party test report exists for pallet ACME-001", "status": "VERIFIED",
           "source_url": "", "locator": "", "excerpt": STATEMENT, "excerpt_sha256": facts_check.excerpt_hash(STATEMENT),
           "last_verified": "2026-05-20", "verified_by": "Jane Example", "volatile": "yes", "publishable": "yes",
           "kind": "absence", "scope": "pallet ACME-001; report archive of Example Pallets Ltd; checked 2026-05-20"}
    row.update(over)
    return row


SPEC_EXCERPT = "Pallet ACME-001 meets Example Specification ES-1."


def spec_row(**over):
    row = {"id": "SPEC-1", "claim": "ACME-001 meets ES-1", "status": "VERIFIED", "source_url": "https://example.com/es-1",
           "locator": "Clause 4", "excerpt": SPEC_EXCERPT, "excerpt_sha256": facts_check.excerpt_hash(SPEC_EXCERPT),
           "last_verified": "2026-05-15", "verified_by": "Jane Example", "volatile": "no", "publishable": "yes",
           "kind": "fact", "scope": ""}
    row.update(over)
    return row


def index(*rows):
    text = facts_check._rows_to_text(list(rows), header=HEADER)
    res, idx = facts_check.analyze_text(text, TODAY)
    return idx


IDX = index(
    spec_row(),
    abs_row(),
    abs_row(id="ABS-OLD", last_verified="2026-03-01"),
    abs_row(id="ABS-INF", status="INFERRED", verified_by="", publishable="no"),
    abs_row(id="ABS-BOT", verified_by="Claude"),
    abs_row(id="ABS-NOSCOPE", scope=""),
)

ABSENCE_SENTENCES = [
    "No third-party test report is available.",
    "We hold no test report for this product.",
    "We do not have a laboratory report for lot 4.",
    "The test report is not available.",
    "Non è disponibile un rapporto di prova.",
    "Non abbiamo alcun rapporto di prova di terzi.",
    "Nessun rapporto di prova è disponibile.",
    "Il rapporto di prova non è disponibile.",
    "Es liegt kein Prüfbericht vor.",
    "Es liegt kein Pruefbericht vor.",
    "Ein Prüfbericht liegt nicht vor.",
    "Der Prüfbericht ist nicht verfügbar.",
    "Der Pruefbericht ist nicht vorhanden.",
    # honest absences of a document or of a test, in other verbs and nouns
    "Non abbiamo ricevuto un rapporto di prova dal fornitore.",
    "Il fornitore non ha fornito alcun rapporto di prova.",
    "Non abbiamo analisi di laboratorio.",
    "Non sono disponibili risultati di prova.",
    "Nessun test PFAS è stato eseguito.",
    "We have no lab results.",
    "We have not received a test report.",
    "The supplier did not provide any certificate of analysis.",
    "No laboratory results are available.",
    "No PFAS test was carried out.",
    "Wir haben keinen Prüfbericht erhalten.",
    "Es liegen keine Laborergebnisse vor.",
    "Der Lieferant hat keinen Analysebericht vorgelegt.",
    "Es wurde kein PFAS-Test durchgeführt.",
    "Aucun rapport d'essai n'est disponible.",
    "Nous n'avons reçu aucun rapport d'essai.",
    "Le rapport d'essai n'est pas disponible.",
    # an analysis that does not exist
    "No analysis exists for this pallet.",
    "No analysis is available for lot 4.",
    "Non esiste alcuna analisi per questo pallet.",
    "Nessuna analisi è disponibile per il lotto 4.",
    "Es liegt keine Analyse für dieses Pallet vor.",
    "Aucune analyse n'existe pour cette palette.",
    # the same, wrapped over two lines
    "Non abbiamo ricevuto un rapporto di prova\ndal fornitore.",
    "No third-party test report\nis available.",
]


def with_fact(sentence, fact):
    assert sentence.endswith("."), sentence
    return sentence[:-1] + " [fact:%s]." % fact


@pytest.mark.parametrize("sentence", ABSENCE_SENTENCES)
def test_an_absence_statement_without_a_fact_fails(sentence):
    res = gate(sentence, facts=IDX)
    assert "GATE_COMPLIANCE_NO_FACT" in codes(res), brief(res)


@pytest.mark.parametrize("sentence", ABSENCE_SENTENCES)
def test_an_absence_statement_with_a_verified_absence_fact_passes(sentence):
    res = gate(with_fact(sentence, "ABS-1"), facts=IDX)
    assert not fails(res), brief(res)


@pytest.mark.parametrize("sentence", ABSENCE_SENTENCES)
def test_an_ordinary_fact_does_not_back_an_absence_statement(sentence):
    res = gate(with_fact(sentence, "SPEC-1"), facts=IDX)
    assert "GATE_COMPLIANCE_FACT_INVALID" in codes(res), brief(res)
    assert any("absence" in r.message for r in fails(res))


@pytest.mark.parametrize("fact", ["ABS-OLD", "ABS-INF", "ABS-BOT", "ABS-NOSCOPE", "NOPE"])
def test_an_unusable_absence_fact_does_not_pass(fact):
    res = gate(with_fact("No third-party test report is available.", fact), facts=IDX)
    assert "GATE_COMPLIANCE_FACT_INVALID" in codes(res), brief(res)


def test_an_absence_statement_without_a_facts_file_fails():
    res = gate("No third-party test report is available [fact:ABS-1].", facts=None)
    assert "GATE_COMPLIANCE_FACT_INVALID" in codes(res)


@pytest.mark.parametrize("sentence", ["The timber is deforestation-free.", "Il prodotto è conforme.",
                                      "The content is below 100 mg/kg.", "Il rapporto di prova copre il lotto 4.",
                                      "The test report covers lot 4."])
def test_an_absence_fact_does_not_back_a_positive_claim(sentence):
    res = gate(with_fact(sentence, "ABS-1"), facts=IDX)
    assert "GATE_COMPLIANCE_FACT_INVALID" in codes(res), brief(res)
    assert any("absence" in r.message for r in fails(res))


def test_a_positive_claim_with_an_ordinary_fact_still_passes():
    assert not fails(gate(with_fact("The test report covers lot 4.", "SPEC-1"), facts=IDX))


# Sentences about what a report SHOWS are claims, not absences: only an ordinary fact backs them.
ABOUT_THE_CONTENT = [
    "No PFAS found in the test report.",
    "The test report does not show any lead.",
    "Dal rapporto di prova non risulta piombo.",
    "Il prodotto non ha superato i limiti secondo il rapporto di prova.",
    "Senza rilievi nel rapporto di prova.",
    "Keine Auffälligkeiten im Prüfbericht.",
    "Kein Blei im Prüfbericht.",
    "Nessuna anomalia nel rapporto di prova.",
    "The test report is not signed.",
]


@pytest.mark.parametrize("sentence", ABOUT_THE_CONTENT)
def test_a_sentence_about_what_a_report_shows_is_not_an_absence(sentence):
    # without a fact: an ordinary claim, blocked
    assert "GATE_COMPLIANCE_NO_FACT" in codes(gate(sentence, facts=IDX)), brief(gate(sentence, facts=IDX))
    # an ordinary fact backs it, and nothing says it needs an absence fact
    res = gate(with_fact(sentence, "SPEC-1"), facts=IDX)
    assert not fails(res), brief(res)
    # an absence fact does not
    res = gate(with_fact(sentence, "ABS-1"), facts=IDX)
    assert "GATE_COMPLIANCE_FACT_INVALID" in codes(res), brief(res)
    assert any("absence fact" in r.message for r in fails(res))


# An absence cannot carry an implication: with a clause that says what the missing report would show, the sentence is
# no longer a bare absence and an absence fact does not back it.
INSINUATING = [
    "No test report is available that shows lead above the limit.",
    "No test report is available which would show PFAS.",
    "Non è disponibile un rapporto di prova che mostri piombo oltre il limite.",
    "Non è disponibile un rapporto di prova che attesti la presenza di PFAS.",
    "Es liegt kein Prüfbericht vor, der Blei belegt.",
    "Il n'existe aucun rapport d'essai qui montre du plomb.",
]


# The tail after the noun is an ALLOWLIST: only an availability predicate, a short "for ..." scope and a source
# ("from the supplier") may follow. A verb, a qualifier or a "with ..." phrase makes it an ordinary claim.
INSINUATING += [
    "No test results show lead.",
    "No lab results indicate PFAS.",
    "Nessuna analisi di laboratorio indica PFAS.",
    "Keine Laborergebnisse zeigen Blei.",
    "Non abbiamo ricevuto risultati di prova negativi.",
    "We have no lab results of concern.",
    "No test report with a failing result is available.",
    "Non abbiamo rapporti di prova con esito negativo.",
    "Nous n'avons aucun rapport d'essai négatif.",
    "No analysis exists that shows lead.",
    "Nessuna analisi esiste che mostri piombo.",
    "No negative analysis exists.",
    # a line break inside the sentence does not hide the tail
    "No test results\nshow lead.",
    "No test report is available\nthat shows any lead.",
    "Non abbiamo ricevuto risultati di prova\nnegativi.",
]


@pytest.mark.parametrize("sentence", INSINUATING)
def test_an_absence_with_an_implication_is_not_backed_by_an_absence_fact(sentence):
    assert fails(gate(sentence, facts=IDX))
    res = gate(with_fact(sentence, "ABS-1"), facts=IDX)
    assert "GATE_COMPLIANCE_FACT_INVALID" in codes(res), brief(res)


@pytest.mark.parametrize("sentence", ["We confirm that no test report is available.",
                                      "To be clear: there is no test report for this lot."])
def test_a_that_before_the_absence_does_not_spoil_it(sentence):
    assert not fails(gate(with_fact(sentence, "ABS-1"), facts=IDX)), brief(gate(with_fact(sentence, "ABS-1"), facts=IDX))


def test_a_positive_sentence_after_an_absence_still_needs_its_own_fact():
    s = "No test report is available [fact:ABS-1]. The pallet is PFAS-free."
    assert "GATE_COMPLIANCE_NO_FACT" in codes(gate(s, facts=IDX))
    s = "No test report is available, since the pallets are PFAS-free [fact:ABS-1]."
    assert "GATE_COMPLIANCE_FACT_INVALID" in codes(gate(s, facts=IDX))
    s = "No test report is available [fact:ABS-1]. The pallet is PFAS-free [fact:SPEC-1]."
    assert not fails(gate(s, facts=IDX))


# "in conformity with the standard ISPM 15" is a statement that the pallet conforms, not a reference to a document:
# it stays a FAIL (docs/LIMITS.md).
ISPM = [
    "Le pedane sono marcate in conformità allo standard ISPM 15.",
    "The pallets are marked in conformity with ISPM 15.",
    "Die Paletten sind in Übereinstimmung mit ISPM 15 gekennzeichnet.",
]


@pytest.mark.parametrize("sentence", ISPM)
def test_conformity_with_a_standard_is_still_a_claim(sentence):
    assert "GATE_COMPLIANCE_NO_FACT" in codes(gate(sentence, facts=IDX)), brief(gate(sentence, facts=IDX))
    assert not fails(gate(with_fact(sentence, "SPEC-1"), facts=IDX))


def test_a_sentence_with_a_report_and_the_absence_of_another_needs_both_facts():
    s = "The test report for lot 4 is available and no test report exists for lot 5"
    assert not fails(gate(s + " [fact:SPEC-1] [fact:ABS-1].", facts=IDX)), brief(gate(s + " [fact:SPEC-1] [fact:ABS-1].", facts=IDX))
    assert fails(gate(s + " [fact:ABS-1].", facts=IDX))
    assert fails(gate(s + " [fact:SPEC-1].", facts=IDX))


def test_the_message_for_a_wrong_kind_of_fact_says_what_is_needed():
    res = gate(with_fact("No third-party test report is available.", "SPEC-1"), facts=IDX)
    assert "needs an absence fact" in " ".join(r.message for r in fails(res))
    res = gate(with_fact("The timber is deforestation-free.", "ABS-1"), facts=IDX)
    assert "absence fact" in " ".join(r.message for r in fails(res))


def test_without_the_absence_patterns_the_sentence_is_an_ordinary_claim():
    cfg = dg.build_config({"absence_patterns": ["zzzz-never-matches"]})[0]
    assert not fails(gate(with_fact("No third-party test report is available.", "SPEC-1"), cfg=cfg, facts=IDX))
    assert "GATE_COMPLIANCE_FACT_INVALID" in codes(gate(with_fact("No third-party test report is available.", "ABS-1"), cfg=cfg, facts=IDX))


def test_every_default_absence_pattern_matches_a_test_phrase():
    import re
    for pat in dg.DEFAULT_CONFIG["absence_patterns"]:
        rx = re.compile(pat, re.IGNORECASE)
        assert any(rx.search(s) for s in ABSENCE_SENTENCES), "no test phrase for absence pattern %s" % pat


def test_there_is_no_free_text_form_that_passes_without_a_fact():
    """No wording, however honest, passes the absence statement without a [fact:ID]."""
    for s in ABSENCE_SENTENCES + ["We confirm that no test report is available.",
                                  "To be clear: there is no test report."]:
        assert "GATE_COMPLIANCE_NO_FACT" in codes(gate(s, facts=IDX)), s
