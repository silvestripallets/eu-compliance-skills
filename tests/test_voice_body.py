"""outbound-voice.md: the filter on the body of the file (phase 3).

The file describes tone only. Addresses, names in a signature role, lists of banned phrases, customer
names, prices, codes and quantities, network paths and personal data do not belong in it. The filter is a
set of patterns: every code has a planted defect, and the limits are listed in docs/LIMITS.md.

Test strings that look like private data are assembled at run time so that this file does not trip the
repository privacy scan.
"""
import pytest

import _voice_support as s
from _voice_support import TODAY, approve, check, codes, voice_lines, write_bytes, write_voice

import voice_file as vf  # noqa: E402

AT = "@"
PHONE = " ".join(["+39", "0461", "123456"])
IBAN = "IT" + "60" + "X05428" + "11101" + "0000" + "00123456"
VAT = "P.IVA " + "01234567" + "890"
UNC = "\\\\" + "server01" + "\\" + "share" + "\\" + "voice"
DRIVE = "C" + ":" + "\\" + "Documenti"

BAD_LINES = [
    ("VOICE_BODY_EMAIL", "Scrivere a " + "info" + AT + "example.com per ogni dubbio."),
    ("VOICE_BODY_EMAIL", "Contatto " + "nome" + AT + "azienda.it"),
    ("VOICE_BODY_SIGNATURE", "Firma: Mario Rossi"),
    ("VOICE_BODY_SIGNATURE", "Signature: Jane Doe"),
    ("VOICE_BODY_SIGNATURE", "Chiudere con \"Cordiali saluti,\" e poi:\nMario Rossi"),
    ("VOICE_BODY_PHRASELIST", "Frasi vietate: \"a breve\", \"prossimamente\""),
    ("VOICE_BODY_PHRASELIST", "Forbidden phrases: soon, shortly"),
    ("VOICE_BODY_PHRASELIST", "Parole da non usare mai (elenco):"),
    ("VOICE_BODY_NAME", "Cliente: Bianchi Pallet S.r.l."),
    ("VOICE_BODY_NAME", "Scriviamo spesso a Verdi Imballaggi S.p.A. in tono più informale."),
    ("VOICE_BODY_NAME", "Customer: Example Trading GmbH"),
    ("VOICE_BODY_PRICE", "Per le offerte indicare 12,50 € al pezzo."),
    ("VOICE_BODY_PRICE", "Prezzo base: 1200 EUR"),
    ("VOICE_BODY_PRICE", "Price: $ 40"),
    ("VOICE_BODY_QUANTITY", "Ordini da 500 kg in su."),
    ("VOICE_BODY_QUANTITY", "Lotti di 200 pz."),
    ("VOICE_BODY_QUANTITY", "Spessore 18 mm."),
    ("VOICE_BODY_CODE", "Il codice ACME-001 va citato sempre."),
    ("VOICE_BODY_CODE", "Ordine n. 2026-004512"),
    ("VOICE_BODY_PATH", "Le bozze stanno in " + UNC),
    ("VOICE_BODY_PATH", "Cartella " + DRIVE),
    ("VOICE_BODY_PATH", "Vedi https://www.example.com/tono"),
    ("VOICE_BODY_PERSONAL", "Telefono " + PHONE),
    ("VOICE_BODY_PERSONAL", "IBAN " + IBAN),
    ("VOICE_BODY_PERSONAL", VAT),
]


def _with_extra(extra_lines):
    tone = list(s.TONE[:4]) + extra_lines.split("\n") + list(s.TONE[4:])
    return voice_lines(tone=tone)


@pytest.mark.parametrize("code,line", BAD_LINES, ids=["%s-%d" % (c, i) for i, (c, _) in enumerate(BAD_LINES)])
def test_each_planted_defect_in_the_body_is_caught(tmp_path, code, line):
    f = tmp_path / "v.md"
    write_bytes(f, ("\n".join(_with_extra(line)) + "\n").encode("utf-8"))
    assert code in codes(check(f, tmp_path / "r.csv")), (code, line)


def test_a_clean_tone_file_passes_the_filter(tmp_path):
    f = write_voice(tmp_path / "v.md", langs=("it", "en", "de"))
    res = check(f, tmp_path / "r.csv")
    assert not {c for c in codes(res) if c.startswith("VOICE_BODY")}, res


def test_ordinary_tone_sentences_are_not_flagged(tmp_path):
    extra = ("- Massimo 3 frasi per paragrafo e 2 paragrafi per messaggio.\n"
             "- Dire \"grazie\" una volta sola. Mai \"a breve\": o si fa, o si dice che cosa manca.\n"
             "- Chi scrive è una persona, non un reparto.\n"
             "- Aperture: \"Buongiorno,\" o \"Gentile cliente,\". Chiusura: \"Cordiali saluti,\".")
    f = tmp_path / "v.md"
    write_bytes(f, ("\n".join(_with_extra(extra)) + "\n").encode("utf-8"))
    res = check(f, tmp_path / "r.csv")
    assert not {c for c in codes(res) if c.startswith("VOICE_BODY")}, res


def test_the_header_may_name_the_owner_and_the_approver(tmp_path):
    f = write_voice(tmp_path / "v.md", approved_by="Maria Esempio")
    assert not {c for c in codes(check(f, tmp_path / "r.csv")) if c.startswith("VOICE_BODY")}


def test_an_address_in_the_header_is_refused(tmp_path):
    f = write_voice(tmp_path / "v.md", approved_by="Maria Esempio " + "m" + AT + "example.com")
    assert "VOICE_HEADER" in codes(check(f, tmp_path / "r.csv"))


def test_a_local_denylist_term_is_refused(tmp_path):
    f = write_voice(tmp_path / "v.md")
    res = check(f, tmp_path / "r.csv", denylist=("example pallets",))
    assert "VOICE_BODY_DENYLIST" not in codes(res)               # the header is exempt
    f = tmp_path / "v2.md"
    write_bytes(f, ("\n".join(_with_extra("Nel tono ricordare Bianchi sempre.")) + "\n").encode("utf-8"))
    res = check(f, tmp_path / "r.csv", denylist=("bianchi",))
    assert "VOICE_BODY_DENYLIST" in codes(res)
    assert "bianchi" not in " ".join(r.message.lower() for r in res)    # the finding does not echo the term


def test_findings_name_the_line_not_the_text(tmp_path):
    f = tmp_path / "v.md"
    line = "Scrivere a " + "info" + AT + "example.com per ogni dubbio."
    write_bytes(f, ("\n".join(_with_extra(line)) + "\n").encode("utf-8"))
    res = [r for r in check(f, tmp_path / "r.csv") if r.code == "VOICE_BODY_EMAIL"]
    assert res and all("line" in r.message and "example.com" not in r.message for r in res)


def test_approve_refuses_a_body_with_a_forbidden_item_and_writes_nothing(tmp_path):
    f = tmp_path / "v.md"
    raw = ("\n".join(_with_extra("Scrivere a " + "info" + AT + "example.com.")) + "\n").encode("utf-8")
    write_bytes(f, raw)
    reg = tmp_path / "r.csv"
    res, head = approve(f, reg)
    assert "VOICE_BODY_EMAIL" in codes(res) and head is None
    assert not reg.exists() and f.read_bytes() == raw


def test_the_filter_also_sees_the_language_blocks(tmp_path):
    lines = voice_lines(langs=("it", "en"))
    lines.append("Closings: \"Kind regards,\" then " + "jane" + AT + "example.org")
    f = tmp_path / "v.md"
    write_bytes(f, ("\n".join(lines) + "\n").encode("utf-8"))
    assert "VOICE_BODY_EMAIL" in codes(check(f, tmp_path / "r.csv"))


def test_every_body_code_has_a_planted_defect_in_the_selftest():
    names = {r[2].split(" -> ")[-1] for r in vf.run_selftest() if r[1] == "SELFTEST_CAUGHT"}
    for code in {c for c, _ in BAD_LINES}:
        assert code in names, code + " is not covered by the selftest"
