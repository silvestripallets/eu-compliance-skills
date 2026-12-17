"""Tests for the claim patterns of core/scripts/draft_gate.py (and the attachment-mention fix). All data is fictional.

A claim pattern is a planted defect: the phrase must fail without a [fact:ID] in the same sentence, must pass
with a citable one, and must pass unnoticed when the pattern is removed (so the pattern is what catches it).
"""
import os
import sys
import time
from datetime import date

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "core", "scripts"))

import draft_gate as dg  # noqa: E402

TEMPLATE = """\
From: sender@example.com
To: buyer@example.org
Subject: Product data for pallet ACME-001

Dear Buyer,

{sentence}

Kind regards,
Example Pallets Ltd
"""

IDX = dg._selftest_facts(date(2026, 6, 1))
CFG = dg.build_config()[0]
CFG_NO_CLAIMS = dg.build_config({"claim_patterns": ["zzzz-never-matches"]})[0]

CLAIMS = [
    # no deforestation
    "The pallets are deforestation-free.",
    "The timber is deforestation free.",
    "The wood is free from deforestation.",
    "Il legno è privo di deforestazione.",
    "Il legno è senza deforestazione.",
    "Das Holz ist entwaldungsfrei.",
    "Das Holz ist frei von Entwaldung.",
    # complies with / in line with a rule
    "The product is in line with EUDR.",
    "The supplier complies with the regulation.",
    "The product conforms to the standard.",
    "Il prodotto è in linea con il regolamento.",
    "Il fornitore rispetta il regolamento EUDR.",
    "Das Produkt erfüllt die Verordnung.",
    "Das Produkt erfuellt die Verordnung.",
    "Das Produkt ist in Übereinstimmung mit der Verordnung.",
    "Das Produkt ist in Uebereinstimmung mit der Verordnung.",
    # limits and substances stated without proof
    "PFAS are below applicable limits.",
    "Lead stays under the legal limits.",
    "The content is below 100 mg/kg.",
    "The content is 80 ppm.",
    "The product does not exceed the permitted values.",
    "I valori sono ritenuti ragionevolmente inferiori a 100 mg/kg.",
    "I valori sono inferiori ai limiti applicabili.",
    "Il prodotto non supera i limiti.",
    "Die Werte liegen unter dem Grenzwert.",
    "Die Werte liegen unter 50 mg/kg.",
    "Das Produkt überschreitet die Grenzen nicht.",
    "Das Produkt ueberschreitet nicht die Grenzen.",
    "The substances are not intentionally added.",
    "No PFAS was intentionally added.",
    "Le sostanze sono non aggiunte intenzionalmente.",
    "Le sostanze non sono state aggiunte volontariamente.",
    "PFAS wurden nicht absichtlich zugesetzt.",
    "PFAS wurden nicht vorsätzlich zugesetzt.",
    "PFAS wurden nicht vorsaetzlich zugesetzt.",
    "The coating is free from PFAS.",
    "The product contains no heavy metals.",
    "Il prodotto è privo di PFAS.",
    "Il prodotto non contiene piombo.",
    "Das Produkt ist frei von PFAS.",
    "Das Produkt enthält keine Schwermetalle.",
    "Das Produkt enthaelt keine Schwermetalle.",
    # an assumption written as a statement
    "The material is reasonably assumed to be safe.",
    "The wood is believed to be untreated.",
    "Il legno è ragionevolmente sicuro.",
    "Il legno è sicuro, ragionevolmente.",
    "Il materiale è ritenuto idoneo.",
    "Si ritiene che il legno sia non trattato.",
    "Das Holz ist vermutlich unbehandelt.",
    "Das Holz ist vernünftigerweise sicher.",
    "Das Holz ist vernuenftigerweise sicher.",
    "Es wird angenommen, dass das Holz unbehandelt ist.",
    # a document stated as available, or a test report mentioned
    "The documents are available upon request.",
    "The certificate is available on request.",
    "I documenti sono disponibili su richiesta.",
    "Das Zertifikat ist auf Anfrage verfügbar.",
    "Das Zertifikat ist auf Anfrage verfuegbar.",
    "The test report covers batch 4.",
    # ("Non è disponibile un rapporto di prova." is an absence statement: tests/test_draft_gate_precision.py)
    "Il rapporto di prova copre il lotto 4.",
    "Der Prüfbericht liegt für Charge 4 vor.",
    "Der Pruefbericht liegt fuer Charge 4 vor.",
    # a substance said to be absent, in the shapes "X-free", "no X", "X absent", "sans X"
    "The pallet is PFAS-free.",
    "The pallet is PFAS free.",
    "The wood is lead-free.",
    "The pallet is heavy-metal-free.",
    "No PFAS present.",
    "No hazardous substances are present.",
    "Heavy metals are absent.",
    "Nessun PFAS presente.",
    "Nessuna sostanza pericolosa presente.",
    "PFAS assenti.",
    "Il pallet è senza sostanze pericolose.",
    "Das Pallet ist PFAS-frei.",
    "Das Holz ist bleifrei.",
    "Keine PFAS enthalten.",
    "PFAS sind nicht enthalten.",
    "Palette sans PFAS.",
    "Exempt de PFAS.",
    "Le produit ne contient pas de PFAS.",
    "Aucune trace de PFAS.",
    # verb first
    "Non sono presenti PFAS.",
    "Non sono stati rilevati metalli pesanti.",
    "Non ci sono PFAS.",
    "PFAS not detected.",
    "PFAS wurden nicht nachgewiesen.",
    "Les PFAS ne sont pas présents.",
    "Aucun PFAS détecté.",
    # conformity in other words
    "Our pallets meet the requirements of PPWR.",
    "The pallets are fully aligned with the regulation.",
    "The pallets are in accordance with the standard.",
    "In regola con il regolamento.",
    "Il prodotto è a norma.",
    "Il prodotto è allineato al regolamento.",
    "Il prodotto risponde ai requisiti.",
    "Das Produkt ist gesetzeskonform.",
    "Das Produkt ist normgerecht.",
    "Le produit respecte le règlement.",
    "Le produit répond aux exigences.",
    "Produit en règle.",
    # no deforestation, other words
    "Legno non proveniente da aree deforestate.",
    "The timber does not come from deforested land.",
    "The timber is non-deforested.",
    "Das Holz stammt nicht aus entwaldeten Gebieten.",
    "Le bois ne provient pas de zones déforestées.",
    # a limit stated as exceeded
    "Lead is above the limit.",
    "Il piombo è sopra il limite.",
    "Das Blei liegt über dem Grenzwert.",
    # results and certificates of analysis, tests stated as carried out
    "The lab results cover batch 4.",
    "The certificate of analysis covers batch 4.",
    "Le analisi di laboratorio coprono il lotto 4.",
    "I risultati di prova coprono il lotto 4.",
    "Das Laborergebnis liegt für Charge 4 vor.",
    "Le rapport d'essai couvre le lot 4.",
    "I test PFAS sono stati eseguiti.",
    "PFAS tests were carried out.",
    "Die PFAS-Tests wurden durchgeführt.",
    # third round: a substance absent in other words ("devoid of", "clean of", "did not add"), also across a line break
    "The pallets are devoid of PFAS.",
    "The wood is clean of PFAS and\nheavy metals.",
    "The wood is clean from lead.",
    "We did not add any PFAS.",
    "We have not used any heavy metals.",
    "Non abbiamo aggiunto PFAS.",
    "Non sono stati utilizzati metalli pesanti.",
    "Nous n'avons pas ajouté de PFAS.",
    "Wir haben keine PFAS zugesetzt.",
    # a label with its value, in a list or a table row
    "PFAS: none.",
    "PFAS: assenti.",
    "Heavy metals: nil.",
    "PFAS: n.a.",
    "PFAS: 0.",
    "PFAS: nicht enthalten.",
    "PFAS : aucun.",
    # no deforestation, other words (disboscato, abgeholzt, déboisé)
    "Il legname non proviene da terreni disboscati.",
    "Il legno proviene da aree non disboscate.",
    "Il legno è senza disboscamento.",
    "Das Holz stammt nicht aus abgeholzten Flächen.",
    "Das Holz wurde ohne Abholzung gewonnen.",
    "Le bois ne provient pas de terres déboisées.",
    # an outcome stated as a result ("EUDR ok", "cleared for", "passed the check")
    "EUDR ok.",
    "PPWR OK.",
    "PPWR okay for this lot.",
    "EUDR ✔.",
    "Cleared for PPWR.",
    "Approved under PPWR.",
    "Passed the PFAS check.",
    "The pallets passed the heavy metal test.",
    "Il pallet ha superato il test PFAS.",
    "Test PFAS superato.",
    "Das Pallet hat die PFAS-Prüfung bestanden.",
    "Le palette a réussi le test PFAS.",
    "Sono idonei ai sensi del regolamento.",
    "The pallets are eligible under the regulation.",
    "Das Produkt ist gemäß der Verordnung zulässig.",
    # "nothing conflicts", "no issue", "everything is in order", "the limits are respected"
    "Nothing in our pallets conflicts with the regulation.",
    "Nulla nei nostri pallet contrasta con il regolamento.",
    "Nichts an unseren Paletten widerspricht der Verordnung.",
    "Rien ne contredit le règlement.",
    "We see no issue with the heavy metal limits.",
    "Non vediamo alcun problema con i limiti.",
    "Wir sehen kein Problem mit den Grenzwerten.",
    "Everything is in order with regard to PPWR.",
    "Tutto a posto con il PPWR.",
    "Alles in Ordnung mit der Verordnung.",
    "We verified that the limits are respected.",
    "I limiti sono rispettati.",
    "Die Grenzwerte werden eingehalten.",
    "Les limites sont respectées.",
    # safe for food contact
    "The pallets are safe for food-contact use.",
    "Pallet adatti al contatto con alimenti.",
    "Die Paletten sind lebensmittelecht.",
    "Les palettes sont aptes au contact alimentaire.",
    "The wood is food-safe.",
    # a substance absent: "scevro da", "dépourvu de"; a verdict in Italian and French; a rule's name before the verb in German
    "Il legno è scevro da piombo.",
    "Les palettes sont dépourvues de PFAS.",
    "Pallet approvati per EUDR.",
    "Test PFAS réussi.",
    "Zulässig gemäß der Verordnung.",
    "Compliance: OK.",
    # limits respected, with a scope before the verb; a plain "no" as the value of a label
    "The limits for heavy metals are respected.",
    "The requirements of the regulation are met.",
    "I limiti per i metalli pesanti sono rispettati.",
    "PFAS: no.",
]

# An analysis that "does not exist" is an absence statement: it needs an ABSENCE fact (an ordinary fact does not back it),
# so it has its own tests here and in test_draft_gate_precision.py.
NO_ANALYSIS = [
    "No analysis exists for this pallet.",
    "Non esiste alcuna analisi per questo pallet.",
    "Es liegt keine Analyse für dieses Pallet vor.",
    "Aucune analyse n'existe pour cette palette.",
]

# compliance words typed without the accent or the umlaut (the literal list)
LITERAL_WORDS = [
    "Il prodotto è in conformita.",
    "La conformita è documentata.",
    "Die Konformität ist gegeben.",
    "Die Konformitaet ist gegeben.",
    "Le produit est en conformité.",
    "Les produits sont conformes.",
    "Le produit est en conformite.",
]


def gate(sentence, cfg=CFG, facts=IDX, template=TEMPLATE):
    return dg.check_draft(template.format(sentence=sentence), cfg, facts, None)


def fails(res):
    return [r for r in res if r.level == "FAIL"]


def codes(res, level="FAIL"):
    return {r.code for r in res if r.level == level}


def with_fact(sentence, fact="SPEC-1"):
    assert sentence.endswith("."), sentence
    return sentence[:-1] + " [fact:%s]." % fact


@pytest.mark.parametrize("sentence", CLAIMS)
def test_claim_without_a_fact_fails(sentence):
    res = gate(sentence)
    assert "GATE_COMPLIANCE_NO_FACT" in codes(res), [(r.level, r.code, r.message) for r in res if r.level != "PASS"]


@pytest.mark.parametrize("sentence", CLAIMS)
def test_claim_with_a_citable_fact_in_the_same_sentence_passes(sentence):
    res = gate(with_fact(sentence))
    assert not fails(res), [(r.code, r.message) for r in fails(res)]


@pytest.mark.parametrize("sentence", CLAIMS)
def test_without_its_pattern_the_claim_goes_unnoticed(sentence):
    """The planted defect: with the claim patterns removed the same phrase passes, so the pattern is what catches it."""
    res = gate(sentence, cfg=CFG_NO_CLAIMS)
    assert not fails(res), [(r.code, r.message) for r in fails(res)]


@pytest.mark.parametrize("sentence", LITERAL_WORDS)
def test_compliance_words_typed_without_accent_or_umlaut_are_caught(sentence):
    assert "GATE_COMPLIANCE_NO_FACT" in codes(gate(sentence))
    assert not fails(gate(with_fact(sentence)))


@pytest.mark.parametrize("fact,code", [("SPEC-OLD", "GATE_COMPLIANCE_FACT_INVALID"),
                                       ("SPEC-INF", "GATE_COMPLIANCE_FACT_INVALID"),
                                       ("NOPE", "GATE_COMPLIANCE_FACT_INVALID")])
def test_a_claim_needs_a_usable_fact_not_just_a_tag(fact, code):
    res = gate(with_fact("The timber is deforestation-free.", fact))
    assert code in codes(res)


def test_a_fact_in_the_next_sentence_does_not_back_the_claim():
    res = gate("The timber is deforestation-free. The timber is documented [fact:SPEC-1].")
    assert "GATE_COMPLIANCE_NO_FACT" in codes(res)


def test_a_claim_in_quoted_history_is_ignored():
    assert not fails(gate("> The timber is deforestation-free.\nThanks for your note."))


def test_the_message_names_the_claim():
    res = gate("The timber is deforestation-free.")
    msg = [r.message for r in res if r.code == "GATE_COMPLIANCE_NO_FACT"][0]
    assert "compliance claim" in msg and "deforestation-free" in msg


def test_the_old_message_for_a_compliance_word_is_unchanged():
    res = gate("The pallet is compliant.")
    msg = [r.message for r in res if r.code == "GATE_COMPLIANCE_NO_FACT"][0]
    assert msg.startswith("line 7: compliance word 'compliant' without a following [fact:ID]")


PLAIN = [
    "The pallet measures 1200 x 800 mm.",
    "We deliver on Tuesday.",
    "Il pallet misura 1200 x 800 mm.",
    "Please tell us if the drawing is unclear.",
    "The weight is 25 kg and the price is 10 EUR.",
    "Annex I of the regulation lists the products.",
    "Our line of pallets has three sizes.",
    "Il prezzo è di 10 EUR.",
    # everyday sentences that hold a verb or a noun of the claim patterns
    "After the meeting we will check the requirements.",
    "We met last week about the standard.",
    "Il collega risponde alle domande sul regolamento.",
    "Siete in regola con i pagamenti.",
    "En règle générale nous livrons le mardi.",
    "We have no lead time for this order.",
    "The pallet meets the dimensions of the order.",
    # everyday sentences next to the third-round patterns
    "The truck passed customs on Monday.",
    "We checked the dimensions of the pallet.",
    "Tutto a posto per la consegna di martedì.",
    "Everything is in order for the delivery on Tuesday.",
    "We see no issue with the delivery date.",
    "Nothing conflicts with our schedule.",
    "Non vediamo alcun problema con la data di consegna.",
    "The pallets are safe for transport by road.",
    "Lead time: 0 days.",
    "The lead of the project is Jane.",
    "Il legname arriva da un'azienda di esempio.",
    # a rule word or a regime that is part of an ordinary sentence
    "Nessun problema per la consegna dei pallet EPAL martedì.",
    "Tutto a posto per i pallet standard.",
    "No problem with the standard size.",
    "Is it ok to reach you by phone on Friday?",
    "PFAS: no later than Friday.",
]


@pytest.mark.parametrize("sentence", PLAIN)
def test_plain_sentences_are_not_flagged(sentence):
    res = gate(sentence)
    assert not fails(res) and not codes(res, "WARN"), [(r.code, r.message) for r in res if r.level != "PASS"]


@pytest.mark.parametrize("sentence", [
    "Il prodotto è descritto nell'allegato I del regolamento.",
    "L'Allegato II elenca i codici doganali.",
    "Vedi l'allegato III del regolamento.",
    "Vedi l'allegato 3 del regolamento.",
    "Annex I of the regulation lists the products.",
    "Gli allegati I e II del regolamento elencano i prodotti.",
])
def test_an_annex_of_a_regulation_is_not_an_attachment(sentence):
    res = gate(sentence)
    assert "GATE_ATTACH_MENTION" not in codes(res, "WARN"), [(r.code, r.message) for r in res]


@pytest.mark.parametrize("sentence", [
    "Vi mando il disegno in allegato.",
    "L'allegato PDF contiene il disegno.",
    "Allegato a questa mail trovate il disegno.",
    "The drawing is attached.",
])
def test_a_real_attachment_mention_still_warns(sentence):
    assert "GATE_ATTACH_MENTION" in codes(gate(sentence), "WARN")


def test_an_invalid_claim_pattern_is_a_config_error():
    with pytest.raises(ValueError):
        dg.build_config({"claim_patterns": ["("]})


def test_a_claim_patterns_key_replaces_the_defaults():
    cfg = dg.build_config({"claim_patterns": [r"\bgolden\s+rule\b"]})[0]
    assert "GATE_COMPLIANCE_NO_FACT" in codes(gate("This follows the golden rule.", cfg=cfg))
    assert not fails(gate("The timber is deforestation-free.", cfg=cfg))


@pytest.mark.parametrize("sentence", NO_ANALYSIS)
def test_a_missing_analysis_is_caught_and_an_ordinary_fact_does_not_back_it(sentence):
    assert "GATE_COMPLIANCE_NO_FACT" in codes(gate(sentence))
    assert "GATE_COMPLIANCE_FACT_INVALID" in codes(gate(with_fact(sentence)))
    assert not fails(gate(sentence, cfg=CFG_NO_CLAIMS))


def test_every_default_pattern_compiles_and_matches_something_in_the_list():
    import re
    for pat in dg.DEFAULT_CONFIG["claim_patterns"]:
        rx = re.compile(pat, re.IGNORECASE)
        assert any(rx.search(s) for s in CLAIMS + NO_ANALYSIS), "no test phrase for pattern %s" % pat


@pytest.mark.parametrize("unit", ["in line with ", "reasonably assumed ", "below the ", "a ", "not intentionally ",
                                  "complies ", "en ", "reg. ", "a-", "no-test-", "kein ", "no ", "meet ", "not ",
                                  "PFAS: ", "nothing ", "everything ", "all ", "no issue ", "limits are ", "idoneo ", "the regulation ",
                                  "keine analyse ", "zulässig ", "clean of ", "passed the ", "ok ", "ne ", "safe for ", "tutto ",
                                  "limite per ", "devoid of ", "il limite per i metalli pesanti (", "is ", "analys"])
def test_time_stays_linear_on_repeated_claim_starts(unit):
    text = unit * (200000 // len(unit))
    start = time.time()
    res = gate(text)
    elapsed = time.time() - start
    assert elapsed < 10, "%s: %.1f s" % (unit, elapsed)
    assert res


# --------------------------------------------------------------------------
# third round: the same claims in other layouts (a line break, capitals, a list, a table row, the subject line)
# --------------------------------------------------------------------------
SPLIT_ACROSS_LINES = [
    "The wood is clean of PFAS and\nheavy metals.",
    "The pallets are PFAS-\nfree.",
    "The pallets are devoid\nof PFAS.",
    "Il pallet è privo\ndi PFAS.",
    "Our pallets meet the\nrequirements of PPWR.",
    "The pallets are in accordance\nwith the standard.",
    "Das Holz stammt nicht aus\nentwaldeten Gebieten.",
    "Il legname non proviene da\nterreni disboscati.",
    "We verified that the\nlimits are respected.",
    "The pallets are safe for\nfood-contact use.",
]


@pytest.mark.parametrize("sentence", SPLIT_ACROSS_LINES)
def test_a_claim_split_over_two_lines_is_caught_and_backed_by_a_fact(sentence):
    assert "GATE_COMPLIANCE_NO_FACT" in codes(gate(sentence)), [(r.level, r.message) for r in gate(sentence)]
    assert not fails(gate(with_fact(sentence))), [(r.code, r.message) for r in fails(gate(with_fact(sentence)))]


LAYOUTS = [
    "THE PALLETS ARE PFAS-FREE.",
    "THE PALLETS ARE COMPLIANT.",
    "DEFORESTATION FREE.",
    "- PFAS-free pallets.",
    "* Pallets: PFAS free.",
    "1. Lead below 100 mg/kg.",
    "- Lead: 100 mg/kg.",
    "| Pb | < 100 mg/kg |",
    "| Pb | 100 mg/kg |",
    "| PFAS | none |",
    "| Cd | Not detected |",
    "The pallets are not non-compliant.",
]


@pytest.mark.parametrize("line", LAYOUTS)
def test_capitals_lists_and_table_rows_are_caught(line):
    assert "GATE_COMPLIANCE_NO_FACT" in codes(gate(line)), [(r.level, r.message) for r in gate(line)]
    backed = line + (" [fact:SPEC-1]" if not line.endswith(".") else "")
    backed = line[:-1] + " [fact:SPEC-1]." if line.endswith(".") else backed
    assert not fails(gate(backed)), [(r.code, r.message) for r in fails(gate(backed))]


SUBJECT_TEMPLATE = TEMPLATE.replace("Subject: Product data for pallet ACME-001", "Subject: {subject}")


def test_a_claim_in_the_subject_line_is_caught():
    for subject in ("Pallet PFAS-free per voi", "PPWR ok for lot 4", "Palette sans PFAS"):
        res = dg.check_draft(SUBJECT_TEMPLATE.format(subject=subject, sentence="Please find the drawing."), CFG, IDX, None)
        assert "GATE_COMPLIANCE_NO_FACT" in codes(res), (subject, [(r.level, r.message) for r in res])


def test_a_document_name_in_the_subject_line_is_not_a_claim():
    res = dg.check_draft(SUBJECT_TEMPLATE.format(subject="Dichiarazione di conformità PPWR firmata",
                                                sentence="Please find the drawing."), CFG, IDX, None)
    assert not fails(res), [(r.code, r.message) for r in fails(res)]
