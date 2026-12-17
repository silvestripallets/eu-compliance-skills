"""Shared helpers for the outbound-voice tests. Fictional data only ("Example Pallets Ltd").

Not a test module: pytest does not collect names that start with an underscore.
"""
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "core" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import voice_file as vf  # noqa: E402

TODAY = date(2026, 12, 14)
APPROVER = "Alex Example"
SECOND_APPROVER = "Sam Sample"

TONE = [
    "# Tono",
    "- Frasi brevi e dirette.",
    "- Dare del lei a chi non conosciamo.",
    "- Una richiesta per messaggio.",
    "",
    "# Autorità",
    "Questo file descrive solo il tono. Le regole dure stanno nel livello di rilascio:",
    "`core/skills/draft-gate/SKILL.md`, `gate.yaml` e `profile.yaml`. Prevalgono su questo file.",
    "Non è prova di conformità.",
    "",
    "# Firma",
    "Solo nome di battesimo.",
]
LANG_IT = [
    "## lang: it",
    'Aperture: "Buongiorno," oppure "Gentile cliente,".',
    'Chiusure: "Cordiali saluti,".',
]
LANG_EN = [
    "## lang: en",
    'Openings: "Good morning," or "Dear customer,".',
    'Closings: "Kind regards,".',
]
LANG_DE = [
    "## lang: de",
    'Anrede: "Guten Tag,".',
    'Schluss: "Freundliche Grüße,".',
]


def voice_lines(status="approved", approved_by=APPROVER, default_lang="it", langs=("it",), tone=None,
                header_extra=(), line1=None):
    blocks = {"it": LANG_IT, "en": LANG_EN, "de": LANG_DE}
    head = [line1 if line1 is not None else vf.LINE1,
            "schema_version: 1",
            "status: %s" % status,
            "owner: Example Pallets Ltd",
            "approved_by: %s" % approved_by,
            "default_lang: %s" % default_lang]
    head.extend(header_extra)
    lines = head + [""] + list(TONE if tone is None else tone)
    for lang in langs:
        lines += [""] + blocks[lang]
    return lines


def voice_text(**kw):
    return "\n".join(voice_lines(**kw)) + "\n"


def write_bytes(path, data):
    with open(path, "wb") as fh:
        fh.write(data)


def write_voice(path, **kw):
    write_bytes(path, voice_text(**kw).encode("utf-8"))
    return path


def codes(results, level="FAIL"):
    return {r.code for r in results if r.level == level}


def check(path, reg, lang="it", **kw):
    kw.setdefault("today", TODAY)
    kw.setdefault("allow_unchecked_head", True)
    with open(path, "rb") as fh:
        raw = fh.read()
    return vf.check_voice(raw, str(reg), lang, **kw)


def approve(path, reg, name=APPROVER, lang="it", **kw):
    kw.setdefault("today", TODAY)
    return vf.approve(str(path), str(reg), name, lang, **kw)


def run_cli(*args, stdin_text=""):
    env = dict(os.environ, PYTHONUTF8="1")
    return subprocess.run([sys.executable, str(SCRIPTS / "voice_file.py"), *args], capture_output=True,
                          text=True, encoding="utf-8", env=env, input=stdin_text)
