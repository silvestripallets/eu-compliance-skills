#!/usr/bin/env python3
"""draft_gate - read-only checks on an outgoing draft (plain text, optional e-mail headers).

Python 3.9+, standard library only.  This tool never sends, signs or releases
anything; it reads a draft and reports.  A passing gate does not make a draft
correct - it only means none of the known failure patterns were found.

Draft format: optional header block at the top (``From:``, ``To:``, ``Cc:``,
``Bcc:``, ``Subject:``; ends at the first line that is not a header), then the body.
Lines starting with ``>`` are quoted history and are ignored by the text checks.
Attachments are named on lines such as ``Attached: a.pdf, b.pdf`` or
``Allegato: a.pdf`` (also Attachment(s)/Allegati/Anhang/Pièce jointe).

Checks (each emits PASS or FAIL/WARN lines)
  GATE_PROMISE      promise / waiting phrases (English, Italian, German, French,
                    Spanish): 'will send', 'in preparation', 'soon', 'stiamo preparando',
                    'appena pronto', 'vi invieremo', ...  Deliberately broad.
  GATE_PLACEHOLDER  unresolved placeholders: [MISSING], TODO, {{...}}, XXX, TBD ...
  GATE_VERSION      banned version words ('Rev.', 'Revision', 'Revisione', 'Supersedes' ...)
                    in the text and in attachment file names.
  GATE_RECIPIENT*   To/Cc/Bcc: no recipient, unresolved address, deny list,
                    allow-domain list; Bcc present is a WARN.
  GATE_COMPLIANCE*  a compliance word ('compliant', 'conforme', 'in conformity' ...) or a
                    claim matched by claim_patterns ('deforestation-free', 'complies with',
                    'below applicable limits', 'not intentionally added', 'reasonably
                    assumed', 'available on request', 'test report' ... in English, Italian
                    and German) must be followed, in the same sentence, by [fact:ID] naming a
                    fact that is VERIFIED, valid and not expired in --facts (same rules as
                    facts_check.py).  Patterns, not meaning: the lists are in DEFAULT_CONFIG.
                    Two refinements, both listed in DEFAULT_CONFIG: claim_exceptions (a limit quoted as a
                    datum, "declaration of conformity" as the name of a document) drop a hit that lies
                    wholly inside them; absence_patterns ("no test report is available") make a sentence
                    an absence statement, which only a fact of kind 'absence' (a person's declaration, with
                    a scope and a date) can back, and an absence fact never backs a positive claim.
  GATE_FACT_REF     any other [fact:ID] must also point at a citable fact; a "[fact:"
                    that is not a complete marker is a FAIL too.
  GATE_ATTACH*      every attachment named in the draft must exist in --attachments DIR.
  GATE_VOICE_*      only with --voice: the voice file (outbound-voice.md) of the draft's language must be
                    approved, unchanged since, unexpired and in the register whose head the person recorded
                    (the codes of voice_file.py, prefixed GATE_).  A language without an approved block is
                    refused: there is no fallback and no translation, and the language is never guessed.
                    The gate checks the file, not that the draft follows it.
Not detectable here (skipped on purpose): a draft that claims something was 'sent'.

Config (--config gate.yaml, restricted YAML parsed by miniyaml.py): keys
forbidden_phrases, placeholder_patterns (regex), deny_recipients, allow_recipient_domains,
compliance_words, claim_patterns (regex, case-insensitive), claim_exceptions (regex), absence_patterns (regex),
banned_version_words.  A key present in the file *replaces* the built-in
list for that key; absent keys keep the built-in defaults (deny/allow lists default to empty).

Output lines: ``PASS|WARN|FAIL <CODE> <message>``.  Exit: 0 no FAIL (and no WARN with
--strict), 1 any FAIL (or WARN with --strict), 2 usage / IO / config error.
"""
import argparse
import bisect
import os
import re
import sys
import tempfile
from collections import namedtuple
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import facts_check  # noqa: E402
import miniyaml  # noqa: E402

Result = namedtuple("Result", "level code message")

# Regulatory words that must follow "in line with", "rispetta", "erfüllt" ...: those verbs are a
# compliance claim only when they are followed, within a few words, by something that names a rule.
_REG = (r"(?:eudr|ppwr|regulations?|regolament\w*|verordnung\w*|directives?|direttiv\w*|richtlinie\w*|reg\.|"
        r"ispm|iso|din|epal|pefc|fsc|fitok|standards?|norm(?:a|e|en)|requirements?|requisit\w*|anforderung\w*|"
        r"exigences?|r(?:è|e)glement\w*|en\s*\d|\d{4}/\d+)")
_REG_AHEAD = r"(?:\S+\s+){0,6}?" + _REG + r"(?!\w)"
# For verbs with an everyday sense ("meets", "met", "risponde"): the rule must come right after the verb, with at most
# an article and one adjective in between ("meets the requirements of", "risponde ai requisiti").
_REG_NEAR = (r"(?:(?:the|all|our|its|their|il|lo|la|le|i|gli|ai|agli|alle|aux|les|des|dem|den|die|das)\s+)?"
             r"(?:[\w-]+\s+)?" + _REG + r"(?!\w)")
_UNITS_BARE = r"mg/kg|mg/l|g/kg|ppm|ppb|µg/kg|μg/kg|ug/kg"
_UNITS = r"(?:" + _UNITS_BARE + r")"
# Substances, and the generic "hazardous substances", in the four languages (English, Italian, German, French).
_SUBSTANCES = (r"(?:PFAS|PFOS|PFOA|SVHC|heavy[\s-]+metals?|phthalates?|lead|cadmium|mercury|"
               r"hexavalent\s+chromium|halogens?|biocides?|pesticides?|"
               r"(?:hazardous|harmful|toxic|dangerous|restricted|banned)\s+(?:substances?|chemicals?))")
_SUBSTANCES_IT = (r"(?:PFAS|PFOS|PFOA|SVHC|metalli\s+pesanti|ftalati|piombo|cadmio|mercurio|"
                  r"cromo\s+esavalente|alogeni|biocidi|pesticidi|"
                  r"sostanz[ae]\s+(?:pericolos\w+|nocive?|tossic\w+|vietat\w+|limitat\w+))")
_SUBSTANCES_DE = (r"(?:PFAS|PFOS|PFOA|SVHC|Schwermetall\w*|Phthalat\w*|Blei|Cadmium|Quecksilber|"
                  r"Halogen\w*|Biozid\w*|Pestizid\w*|"
                  r"(?:gef(?:ä|ae)hrliche|sch(?:ä|ae)dliche|giftige|verbotene)\s+(?:stoffe|substanzen))")
_SUBSTANCES_FR = (r"(?:PFAS|PFOS|PFOA|SVHC|m(?:é|e)taux\s+lourds|phtalates|plomb|cadmium|mercure|chrome\s+hexavalent|"
                  r"halog(?:è|e)nes|biocides|pesticides|substances\s+(?:dangereuses|nocives|toxiques|interdites))")

# What the report-like documents are called. The claim patterns (a mention needs a fact) and the absence patterns
# ("no test report is available") use the same nouns, so what is mentioned and what can be declared absent match.
_REPORT_EN = (r"(?:(?:test|testing|laboratory|lab|analytical|analysis)\s+(?:reports?|results?)"
              r"|certificates?\s+of\s+analysis|analysis\s+certificates?)")
_REPORT_IT = (r"(?:rapport[oi]\s+di\s+(?:prova|analisi)|certificat[oi]\s+di\s+analisi|analisi\s+di\s+laboratorio|"
              r"risultati\s+(?:di\s+)?(?:prova|laboratorio|analisi))")
_REPORT_DE = r"(?:pr(?:ü|ue)fbericht|analysen?bericht|laborbericht|laborergebnis|pr(?:ü|ue)fergebnis|analysezertifikat)\w*"
_REPORT_FR = (r"(?:rapports?\s+d['’](?:essai|analyse)s?|certificats?\s+d['’]analyse|r(?:é|e)sultats?\s+d['’](?:essai|analyse|laboratoire)|"
              r"analyses?\s+de\s+laboratoire)")

# "No analysis exists": only this form of the word "analysis" is a claim (a bare "analysis" would flag every "risk analysis"),
# and it is also an absence statement. The claim takes any two words before "analysis" ("no negative analysis exists" is a
# claim); the absence statement takes only a closed list of modifiers, so an implication cannot hide in a free word.
_ANALYSIS_EN_TAIL = (r"analys[ie]s\s+(?:exists?|existed|is\s+available|are\s+available|is\s+on\s+file|(?:has|have)\s+been\s+(?:done|performed|carried\s+out|made)|"
                     r"(?:was|were)\s+(?:done|performed|carried\s+out|made))\b")
_NOANALYSIS_REST = [
    r"\b(?:nessuna\s+analisi\s+(?:esiste|è\s+(?:disponibile|presente|stata\s+(?:eseguita|effettuata|svolta)))|"
    r"non\s+(?:esiste|esistono)\s+(?:alcuna\s+)?analis[ie]|non\s+(?:è|sono)\s+(?:disponibil[ei]|present[ei])\s+(?:alcuna\s+)?analis[ie]|"
    r"non\s+abbiamo\s+(?:alcuna\s+)?analisi)\b",
    r"\bkeine\s+analyse\b(?=[^.!?;\n]{0,40}\b(?:vor|vorhanden|existiert|verf(?:ü|ue)gbar|durchgef(?:ü|ue)hrt)\b)",
    r"\baucune\s+analyse\s+(?:n['’]existe|n['’]est\s+(?:pas\s+)?disponible|n['’]a\s+(?:été|ete)\s+(?:r(?:é|e)alis(?:é|e)e|effectu(?:é|e)e))\b",
]
_NOANALYSIS = [r"\bno\s+(?:[\w-]+\s+){0,2}?" + _ANALYSIS_EN_TAIL] + _NOANALYSIS_REST

# A gap inside one sentence: a line break does not end it (a sentence may run over two lines), a blank line does.
_GAP = r"(?:[^.!?;\n]|\n(?![ \t]*\n))"
# The word for "deforested" in the four languages (deforestato, disboscato, entwaldet, abgeholzt, déforesté, déboisé).
_DEFOR = r"(?:d(?:é|e)forest\w*|deforest\w*|disbosc\w*|d(?:é|e)bois\w*|abgeholzt\w*|abholz\w*|rodung\w*|entwald\w*)"
# The regimes a short verdict ("EUDR ok") can be about.
_REGIME = r"(?:eudr|ppwr|ispm(?:\s*15)?)"
# A rule, a limit or a threshold: what "no issue with ..." and "everything is in order with ..." are about.
_RULEWORD = (r"(?<!\w)(?:eudr|ppwr|regulations?|regolament\w*|verordnung\w*|directives?|direttiv\w*|richtlinie\w*|r(?:è|e)glement\w*|laws?|legge|leggi|"
             r"gesetz\w*|requirements?|requisit\w*|anforderung\w*|exigences?|limit\w*|grenzwert\w*|schwellenwert\w*|seuils?|soglie?|thresholds?)")
_NO_EN_IT_DE_FR = (r"(?:nothing|nobody|no|not|never|none|nulla|niente|nessun\w*|non|nichts|kein\w*|nicht|rien|aucun\w*|ne)")
# The value of a label whose value says "absent": "PFAS: none", "| Cd | not detected |", "PFAS: 0".
_NONE = (r"(?:none|nil|n\.?\s?a\.?|absent\w*|not\s+(?:present|detected|found|used|contained)|assent\w*|nessun\w*|nulla|"
         r"non\s+(?:present\w+|rilevat\w+)|keine?|nicht\s+(?:enthalten|vorhanden|nachweisbar)|abwesend|aucun\w*|n(?:é|e)ant|"
         r"0(?:[.,]0+)?(?=\s*(?:%|[|.;,)\[\n]|$|(?:" + _UNITS_BARE + r")))|(?:no|nein|non)(?=\s*(?:[|.;,)\[\n]|$)))(?![\w])")

# Italian hedges count only near a word of the compliance vocabulary (see the comment in _CLAIM_PATTERNS).
# A bounded window inside one sentence (a '.' inside a number does not end it) keeps the time linear.
_IN_SENT = r"(?:[^.!?;\n]|[.!?;](?=\S))"
_HEDGE_IT = (r"(?:ragionevol(?:mente|e|i)|ritenut[aoie]|presunt[aoie]|presumibilmente|"
             r"si\s+(?:ritiene|presume|assume|ipotizza))")
_CTX_IT = (r"(?:conform\w*|limit[ei]|sogli\w*|valori\s+limite|requisit\w*|regolament\w*|normativ\w*|norm[ae]|standard|"
           r"direttiv\w*|legg[ei]|legal\w*|eudr|ppwr|ispm|reach|deforest\w*|sostanz\w*|sicur\w*|idone\w*|"
           r"trattat\w*|trattament\w*|chimic\w*|tossic\w*|nocivi\w*|contamin\w*|residu\w*|"
           + _SUBSTANCES_IT + r"|" + _UNITS + r")")

# Claims that a word list cannot hold: a phrase of a few words, in the three languages the repo
# covers, with and without the umlaut. Each match must be followed, in the same sentence, by
# [fact:ID] (the same rule as for the compliance words). They match patterns, not meaning.
_CLAIM_PATTERNS = [
    # no deforestation
    r"\bdeforestation[\s-]+free\b",
    r"\b(?:free\s+(?:from|of)|no|zero|without)\s+deforestation\b",
    r"\b(?:senza|zero)\s+deforestazione\b|\bdeforestazione\s+zero\b|\b(?:priv|liber)[oaie]\s+(?:di|da)\s+deforestazione\b",
    r"\bentwaldungsfrei\w*|\bfrei\s+von\s+entwaldung\b|\bohne\s+entwaldung\b",
    r"\b(?:not|never|no|non|mai|senza|nicht|kein\w*|ohne|nie|sans|ne|pas|aucune?)\s+(?:\w+\s+){0,4}?" + _DEFOR,
    r"\bnon[\s-]+" + _DEFOR,
    # "complies with", "in line with" a rule
    r"\bcompl(?:y|ies|ied|ying)\b",
    r"\bconform(?:s|ed|ing)?\s+(?:to|with)\b",
    r"\bin\s+line\s+with\s+" + _REG_AHEAD,
    r"\bin\s+linea\s+con\s+" + _REG_AHEAD,
    r"\b(?:rispett(?:a|ano|iamo|ando)|adempi(?:e|ono|amo)|soddisf(?:a|ano|iamo)|ottempera\w*)\s+" + _REG_AHEAD,
    r"\b(?:erf(?:ü|ue)ll(?:t|en)|entsprech(?:en|end)|(?:in\s+)?(?:ü|ue)bereinstimmung\s+mit|im\s+einklang\s+mit)\s+" + _REG_AHEAD,
    # the same claim in other verbs ("meets the requirements of", "aligned with", "in regola", "a norma", "gesetzeskonform")
    r"\b(?:fulfil\w*|fulfill\w*|satisf(?:y|ies|ied|ying)|adher\w*\s+to|abid\w*\s+by|aligned\s+with|"
    r"in\s+alignment\s+with|in\s+accordance\s+with)\s+" + _REG_AHEAD,
    r"\b(?:meets?|met)\s+" + _REG_NEAR,
    # "in regola" also means "up to date" ("in regola con i pagamenti"): those payment words are left out, the rest stays a claim
    r"\b(?:in\s+regola(?!\s+con\s+(?:i|le|gli|il|la|lo)\s+(?:pagament|fattur|tass|contribut|versament|scadenz)\w*)"
    r"|(?:è|sono|risulta|risultano|resta|restano)\s+a\s+norma(?:\s+di\s+legge)?)(?!\w)",
    r"\b(?:allineat[oaie]\s+(?:a|al|alla|alle|ai|agli|con)|in\s+accordo\s+con)\s+" + _REG_AHEAD,
    r"\brispond(?:e|ono)\s+(?:a|al|alla|alle|ai|agli)\s+" + _REG_NEAR,
    r"\b(?:regelkonform|vorschriftsm(?:ä|ae)(?:ß|ss)ig|normgerecht|gesetzeskonform|verordnungskonform|richtlinienkonform|"
    r"normkonform|ordnungsgem(?:ä|ae)(?:ß|ss))\w*",
    r"\b(?:respect(?:e|ent|ons)|satisf(?:ait|ont))\s+(?:aux?|les?|la|l['’])?\s*" + _REG_AHEAD,
    r"\br(?:é|e)pond(?:ent)?\s+(?:aux?|les?|la|l['’])\s*" + _REG_NEAR,
    r"\ben\s+r(?:è|e)gle\b(?!\s+g(?:é|e)n(?:é|e)rale)",
    # substances and limits stated without proof
    r"\b(?:below|under|within|beneath)\s+(?:the\s+)?(?:(?:applicable|allowed|permitted|legal|regulatory|statutory|maximum|specified|required|prescribed)\s+)?(?:limits?|thresholds?)\b",
    r"\b(?:do(?:es)?\s+not|never|not)\s+exceed(?:s|ed|ing)?\b",
    r"(?<![\w.,])(?:below|under|less\s+than|up\s+to|not\s+more\s+than|max(?:imum)?(?:\s+of)?|<|≤)\s*\d[\d.,]*\s*(?:" + _UNITS_BARE + r"|%)",
    r"(?<![\w.,])\d[\d.,]*\s*" + _UNITS + r"(?!\w)",
    r"\b(?:inferior\w*\s+(?:a|ai|al|agli)|sotto|al\s+di\s+sotto\s+(?:di|dei|del)|entro)\s+(?:i\s+|il\s+|gli\s+)?(?:(?:applicabil\w+|consentit\w+|ammess\w+|previst\w+|di\s+legge)\s+)?(?:limit[ei]|soglia|soglie|valori\s+limite)\b",
    r"\bnon\s+(?:supera\w*|superan\w*|eccede\w*)\b",
    r"\b(?:unter|unterhalb|innerhalb)\s+(?:de[rmns]\s+)?(?:(?:geltenden|zul(?:ä|ae)ssigen|gesetzlichen|festgelegten)\s+)?(?:grenzwert\w*|schwellenwert\w*|grenzen)\b",
    r"\b(?:ü|ue)berschreit\w*\s+(?:\w+\s+){0,3}?nicht\b",
    r"(?<![\w.,])(?:unter|weniger\s+als|h(?:ö|oe)chstens)\s*\d[\d.,]*\s*(?:" + _UNITS_BARE + r"|%)",
    r"\b(?:not|never|without)\s+(?:been\s+|being\s+)?(?:intentionally|deliberately|knowingly|purposely)\s+(?:added|used|introduced|incorporated)\b",
    r"\b(?:intentionally|deliberately)[\s-]+added\b",
    r"\bnon\s+(?:\w+\s+){0,2}?(?:aggiunt|utilizzat|impiegat|introdott|inserit)\w*\s+(?:intenzionalmente|volontariamente|deliberatamente)\b",
    r"\b(?:aggiunt|utilizzat|impiegat)\w*\s+intenzionalmente\b|\bintenzionalmente\s+aggiunt\w*|\bsenza\s+aggiunta\s+(?:intenzionale|volontaria)\b",
    r"\bnicht\s+(?:\w+\s+){0,2}?(?:absichtlich|vors(?:ä|ae)tzlich|bewusst)\b|\b(?:absichtlich|vors(?:ä|ae)tzlich)\s+(?:zugesetzt|hinzugef(?:ü|ue)gt|verwendet)\b",
    r"\b(?:free\s+(?:from|of)|(?:does|do)\s+not\s+contain|contains?\s+no|without)\s+(?:any\s+)?(?:added\s+)?" + _SUBSTANCES + r"(?!\w)",
    r"\b(?:priv[oaie]\s+di|esent[ei]\s+da|liber[oaie]\s+da|non\s+contien\w+|non\s+contengono|senza)\s+(?:alcun\w*\s+)?" + _SUBSTANCES_IT + r"(?!\w)",
    r"\b(?:frei\s+von|ohne|enth(?:ä|ae)lt\s+kein\w*|enthalten\s+kein\w*)\s+" + _SUBSTANCES_DE + r"(?!\w)",
    # a substance said to be absent in the other usual shapes: "X-free", "no X", "X absent", "sans X"
    r"\b(?:no|zero)\s+(?:(?:added|traces?\s+of)\s+)?" + _SUBSTANCES + r"(?!\w)(?!\s+times?\b)",
    r"(?<!\w)" + _SUBSTANCES + r"[\s-]+free\b",
    r"\b" + _SUBSTANCES + r"\s+(?:(?:is|are|was|were)\s+)?(?:absent|not\s+(?:present|detected|found|contained|used))\b",
    r"\b(?:nessun[oa]?|zero|assenza\s+di|nessuna\s+traccia\s+di)\s+(?:aggiunt\w+\s+)?" + _SUBSTANCES_IT + r"(?!\w)",
    r"\b" + _SUBSTANCES_IT + r"\s+(?:assent\w+|non\s+present\w+|non\s+rilevat\w+)",
    r"\bnon\s+(?:ci\s+sono|(?:sono|è)\s+(?:stat[oaie]\s+)?(?:present\w+|rilevat\w+|riscontrat\w+|individuat\w+)|risult\w+\s+present\w+)\s+"
    + _SUBSTANCES_IT + r"(?!\w)",
    r"(?<!\w)" + _SUBSTANCES_DE + r"[\s-]*frei\w*",
    r"\b(?:kein\w*|keinerlei)\s+(?:zugesetzt\w*\s+)?" + _SUBSTANCES_DE + r"(?!\w)",
    r"\b" + _SUBSTANCES_DE + r"\s+(?:(?:ist|sind|wurde|wurden)\s+)?(?:nicht\s+(?:enthalten|vorhanden|nachweisbar|nachgewiesen|festgestellt)|abwesend)",
    r"\b(?:sans|exempt\w*\s+de|libre\s+de|ne\s+contient\s+(?:pas|aucun\w*)(?:\s+(?:de|d['’]))?|aucune?\s+(?:trace\s+)?(?:de|d['’])|aucun)\s*"
    + _SUBSTANCES_FR + r"(?!\w)",
    r"\b" + _SUBSTANCES_FR + r"\s+(?:n['’]est|ne\s+sont)\s+pas\s+(?:pr(?:é|e)sent\w*|d(?:é|e)tect(?:é|e)\w*)",
    # "devoid of", "clean of", "did not add" a substance; a substance absent in a label ("PFAS: none")
    r"\b(?:devoid\s+of|void\s+of|clean\s+(?:of|from)|lacks?(?:\s+any)?|lacking(?:\s+any)?)\s+(?:any\s+)?(?:added\s+)?" + _SUBSTANCES + r"(?!\w)",
    r"\b(?:(?:did|do|does)\s+not|never|(?:have|has|had)\s+not)\s+(?:\w+\s+){0,2}?(?:add(?:ed)?|used?|contain|includ(?:e|ed)|introduc(?:e|ed)|incorporat(?:e|ed)|appl(?:y|ied))\s+(?:any\s+)?(?:added\s+)?"
    + _SUBSTANCES + r"(?!\w)",
    r"\bnon\s+(?:\w+\s+){0,3}?(?:aggiunt|utilizzat|impiegat|usat|introdott|inserit|contien|contengon)\w*\s+(?:alcun\w*\s+)?" + _SUBSTANCES_IT + r"(?!\w)",
    r"\b(?:scevr[oaie]\s+(?:di|da)|pulit[oaie]\s+da)\s+(?:alcun\w*\s+)?" + _SUBSTANCES_IT + r"(?!\w)",
    r"\bn['’](?:avons|ai|a|ont|avez)\s+pas\s+(?:\w+\s+){0,2}?(?:ajout|utilis|employ|incorpor|introduit)\w*\s+(?:de\s+|d['’]|des\s+)?" + _SUBSTANCES_FR + r"(?!\w)",
    r"\bd(?:é|e)pourvu\w*\s+(?:de\s+|d['’])" + _SUBSTANCES_FR + r"(?!\w)",
    r"(?<![\w-])(?:" + _SUBSTANCES + r"|" + _SUBSTANCES_IT + r"|" + _SUBSTANCES_DE + r"|" + _SUBSTANCES_FR + r"|Pb|Cd|Hg|Cr\s*\(?VI\)?|Cr6\+?)"
    r"\s*[:=|]\s*" + _NONE,
    # a short verdict: "EUDR ok", "cleared for PPWR", "passed the PFAS check", "superato il test"
    r"(?<![\w-])" + _REGIME + r"\s*[:=\-–—]?\s*(?:(?:ok|okay|passed|approved|cleared|verified|validated|certified|checked)(?!\w)|[✓✔✅☑])",
    r"\b(?:compliance|conformity|conformit(?:à|a|é|e)|konformit(?:ä|ae)t|conformidad)\s*[:=]\s*(?:ok|okay|yes|s(?:ì|i)|ja|oui|passed|pass|approved|verified|bestanden|r(?:é|e)ussi)(?!\w)",
    r"\b(?:cleared|approved|certified|validated|passed|ok|okay)\s+(?:for|under|per|by|against|to)\s+(?:the\s+)?(?:\w+\s+){0,2}?" + _REGIME + r"(?!\w)",
    r"\b(?:approvat[oaie]|autorizzat[oaie]|certificat[oaie]|validat[oaie]|ok)\s+(?:per|secondo)\s+(?:il\s+|la\s+)?(?:\w+\s+){0,2}?" + _REGIME + r"(?!\w)",
    r"\b(?:passed|passes|passing|cleared)\s+(?:the\s+|all\s+|our\s+|every\s+)?(?:[\w-]+\s+){0,3}?(?:checks?|tests?|audits?|inspections?|assessments?|screenings?|verifications?|examinations?)\b",
    r"\b(?:superat[oaie]|passat[oaie])\s+(?:il\s+|i\s+|la\s+|le\s+|tutti\s+i\s+)?(?:[\w-]+\s+){0,3}?(?:test|controll[oi]|verific(?:a|he)|prov[ae]|collaud\w+|analisi)\b",
    r"\b(?:test|controllo|verifica|prova|collaudo|esame)\s+(?:[\w-]+\s+){0,2}?superat[oaie]\b",
    r"(?<![\w-])[\w-]*(?:test|pr(?:ü|ue)fung|kontrolle)\w*\s+(?:\w+\s+){0,2}?bestanden\b",
    r"\b(?:a|ont|avons|avez)\s+r(?:é|e)ussi\s+(?:le\s+|les\s+|la\s+|l['’])?(?:[\w-]+\s+){0,3}?(?:tests?|contr(?:ô|o)les?|v(?:é|e)rifications?|essais?|examens?)\b",
    r"\b(?:tests?|contr(?:ô|o)le|essai)\s+(?:[\w-]+\s+){0,2}?r(?:é|e)ussi\w*",
    r"\bidone[aoie]\s+" + _REG_AHEAD,
    r"\b(?:eligible|admissible|acceptable|permissible|permitted|authori[sz]ed|approved)\s+(?:under|per|according\s+to|pursuant\s+to|in\s+accordance\s+with)\s+" + _REG_AHEAD,
    r"\b(?:zul(?:ä|ae)ssig|zugelassen|genehmigt|erlaubt|geeignet)\b" + _GAP + r"{0,50}?\b(?:gem(?:ä|ae)(?:ß|ss)|nach|laut)\s+" + _REG_AHEAD,
    r"\b(?:gem(?:ä|ae)(?:ß|ss)|laut)\s+" + _REG_AHEAD + r"\s+(?:\S+\s+){0,3}?(?:zul(?:ä|ae)ssig|zugelassen|genehmigt|erlaubt|geeignet)\b",
    # "nothing conflicts with the regulation", "no issue with the limits", "everything is in order with ...", "the limits are respected"
    r"\b" + _NO_EN_IT_DE_FR + r"\b" + _GAP + r"{0,60}?\b(?:conflicts?|contradicts?|violat(?:es?|ing)|breach(?:es|ing)?|infring(?:es|ing)|contravenes?|"
    r"contrast(?:a|ano)|contraddic\w+|viol(?:a|ano)|contravvengono?|in\s+conflitto|widerspr(?:icht|echen)|verst(?:ö|oe)(?:ß|ss)t?\s+gegen|"
    r"verletzt|contredit(?:ent)?|enfreint|viole|contrevient)\s+(?:with\s+|con\s+|a\s+|gegen\s+)?" + _REG_AHEAD,
    r"\b(?:no|not\s+any|zero|nessun\w*|alcun\w*|kein\w*|aucun\w*|senza)\s+(?:[\w-]+\s+){0,2}?(?:issues?|concerns?|objections?|deviations?|"
    r"non-?conformit(?:y|ies)|critic(?:ità|ita)|rilievi|rilievo|abweichung\w*|bedenken|einw(?:ä|ae)nd\w*|problem\w*|probl(?:è|e)m\w*|souci\w*)\b"
    + _GAP + r"{0,50}?" + _RULEWORD,
    r"\b(?:everything|all|tutto|alles|tout)\b" + _GAP + r"{0,25}?\b(?:in\s+order|in\s+ordine|a\s+posto|in\s+regola|in\s+ordnung|en\s+ordre|fine|ok|okay)\b"
    + _GAP + r"{0,50}?" + _RULEWORD,
    r"\b(?:limit\w*|grenzwert\w*|schwellenwert\w*|seuils?|soglie?|thresholds?|requirements?|requisit\w*|anforderung\w*|exigences?|valori\s+limite)\s+"
    r"(?:[\w(),-]+\s+){0,6}?(?:is|are|have\s+been|has\s+been|were|was|sono|è|vengono|viene|werden|wird|sind|ist|sont|est|ont\s+(?:é|e)t(?:é|e))\s+"
    r"(?:(?:fully|strictly|always|completely|sempre|pienamente|stets|vollst(?:ä|ae)ndig|toujours)\s+)?"
    r"(?:respected|met|fulfilled|satisfied|observed|adhered\s+to|complied\s+with|rispettat[oaie]|soddisfatt[oaie]|osservat[oaie]|eingehalten|erf(?:ü|ue)llt|"
    r"respect(?:é|e)e?s?|satisfait\w*)(?!\w)",
    # safe for food contact
    r"\b(?:safe|suitable|fit|approved|certified|authori[sz]ed|cleared|ok(?:ay)?)\s+(?:for|to\s+use\s+(?:for|with|in))\s+(?:[\w-]+[\s-]+){0,2}?"
    r"(?:food|foodstuffs?|alimentar\w*|medical|pharma\w*|children|toys?)\b",
    r"\bfood[\s-]+(?:safe|grade|contact\s+(?:safe|approved))\b",
    r"\b(?:sicur[oaie]|idone[aoie]|adatt[oaie]|ammess[oaie]|certificat[oaie]|approvat[oaie])\s+(?:per|al|ai|agli|a)\s+(?:[\w']+\s+){0,3}?"
    r"(?:contatto\s+(?:con\s+)?(?:gli\s+)?alimenti|alimenti|uso\s+alimentare|alimentare)\b",
    r"\blebensmittel(?:echt|sicher|konform|geeignet)\w*|\b(?:unbedenklich|geeignet|zugelassen)\s+f(?:ü|ue)r\s+(?:[\w-]+\s+){0,2}?lebensmittel\w*",
    r"\b(?:aptes?|s(?:û|u)rs?|propres?|adapt(?:é|e)\w*|autoris(?:é|e)\w*)\s+(?:au\s+contact\s+alimentaire|(?:à|a)\s+usage\s+alimentaire|"
    r"(?:pour|au\s+contact\s+d[es'’])\s*(?:les\s+)?(?:aliments|denr(?:é|e)es))",
    # a limit stated as exceeded, and a test stated as carried out (or not)
    r"\b(?:above|over|exceed(?:s|ed|ing)?|beyond)\s+(?:the\s+)?(?:\w+\s+)?(?:limits?|thresholds?)\b",
    r"\b(?:supera\w*|superan\w*|eccede\w*|oltre|sopra)\s+(?:i\s+|il\s+)?(?:\w+\s+)?(?:limit[ei]|sogli[ae])\b",
    r"\b(?:(?:ü|ue)ber|oberhalb|(?:ü|ue)berschreit\w*)\s+(?:de[rmns]\s+)?(?:\w+\s+)?(?:grenzwert\w*|schwellenwert\w*)",
    r"\b(?:tests?|testing)(?:\s+[\w-]+){0,2}\s+(?:(?:was|were|has\s+been|have\s+been|had\s+been|is|are)\s+)?(?:performed|carried\s+out|conducted|done)\b",
    r"\b(?:test|prov[ae])(?:\s+[\w-]+){0,2}\s+(?:(?:è|e'|sono)\s+(?:stat[oaie]\s+)?)?(?:eseguit|effettuat|svolt)[oaie]\b",
    r"(?<![\w-])[\w-]*(?:test|pr(?:ü|ue)fung)\w*\s+(?:wurde\s+|wurden\s+|worden\s+)?(?:durchgef(?:ü|ue)hrt|vorgenommen)\b",
    # an assumption presented as a statement. The English and German hedges stand alone (an ambiguous case stays
    # a FAIL). The Italian ones ("ragionevole", "ritenuto" ...) are everyday words, so they count only inside a sentence
    # that also speaks of conformity, limits, requirements, substances, safety or treatment, before or after the hedge.
    r"\breasonabl[ey]\s+(?:be\s+)?(?:assum\w*|believ\w*|expect\w*|consider\w*|deem\w*|estimat\w*|suppos\w*|presum\w*|likely|certain|sure)",
    r"\b(?:assumed|presumed|believed|deemed|considered|estimated)\s+to\s+be\b",
    r"\b" + _HEDGE_IT + r"\b" + _IN_SENT + r"{0,80}?(?<![^\W\d_])" + _CTX_IT + r"(?!\w)",
    r"(?<![^\W\d_])" + _CTX_IT + r"(?!\w)" + _IN_SENT + r"{0,80}?\b" + _HEDGE_IT + r"\b",
    r"\b(?:vern(?:ü|ue)nftigerweise|vermutlich|mutma(?:ß|ss)lich|wird\s+angenommen)\b",
    # a document stated to be available, or a test report mentioned
    r"\b(?:available|obtainable|supplied|provided)\s+(?:up)?on\s+request\b",
    r"\b(?:disponibil\w*|fornibil\w*|richiedibil\w*)\s+(?:su|a|dietro)\s+richiesta\b|\bsu\s+richiesta\s+(?:disponibil\w*|fornibil\w*)",
    r"\b(?:verf(?:ü|ue)gbar|erh(?:ä|ae)ltlich)\s+auf\s+anfrage\b|\bauf\s+anfrage\s+(?:verf(?:ü|ue)gbar|erh(?:ä|ae)ltlich)\b",
    r"\b" + _REPORT_EN + r"\b",
    r"\b" + _REPORT_IT + r"\b",
    r"\b" + _REPORT_DE,
    r"\b" + _REPORT_FR + r"\b",
] + _NOANALYSIS

# A hit that lies wholly inside one of these is dropped. Two kinds, both narrow and both about wording that names a
# thing instead of claiming it: a limit quoted as a datum ("the legal limit is 100 mg/kg": the number belongs to the
# law, not to the product) and the name of the document that carries the statement ("declaration of conformity").
# The rest of the sentence is checked as before, so a measured value or "complies" next to them still needs a fact.
_NUM_UNIT = r"\d[\d.,]*\s*" + _UNITS
# A limit is a quoted datum only as the SUBJECT of its sentence: at the start, with at most an article before it.
# After a verb ("the product meets the legal limit of 100 mg/kg") it is a statement about the product, whatever the
# verb, so the number keeps needing a fact. (?m) lets the start of a line count as the start of a sentence.
_SENT_START = r"(?m)(?:^|(?<=[.!?;]\s))[ \t]*(?:(?:il|lo|la|i|gli|le|the|der|die|das|den|dem|des)\s+)?"
# The scope of a quoted limit ("il limite per i metalli pesanti (piombo, cadmio) è ...") may name only substances,
# articles, "e" and brackets: a free word could hide a claim about the product inside the exception.
_LIMIT_SCOPE_IT = (r"(?:(?:" + _SUBSTANCES_IT + r"|metalli|(?:i|il|lo|la|le|gli|e|ed|o)(?!\w)|l['’])[\s,()/]*){1,14}")
_CLAIM_EXCEPTIONS = [
    _SENT_START + r"(?:valor[ei]\s+(?:limite|massim[oi]|ammess[oi]|consentit[oi])|limit[ei]|soglia|massimo\s+(?:ammesso|consentito))"
    r"(?:\s+(?:massim[oi]|ammess[oi]|consentit[oi]|previst[oi]|applicabil[ei]|normativ[oi]|di\s+legge|di\s+riferimento|legal[ei])){0,3}"
    r"(?:\s+(?:per|dei|delle|degli|sui|sulle|su|nei|nelle)\s+" + _LIMIT_SCOPE_IT + r")?"
    r"\s+(?:è|e'|sono|pari\s+a|di|:|=|fissato\s+a|stabilito\s+in)\s+(?:(?:di|pari\s+a)\s+)?" + _NUM_UNIT,
    _SENT_START + r"(?:(?:legal|statutory|regulatory|permitted|allowed|maximum|applicable|limit)\s+){0,3}"
    r"(?:limit|threshold|limit\s+value|maximum(?:\s+(?:permitted|allowed))?(?:\s+value)?)"
    r"\s+(?:(?:for|of)\s+[\w-]+\s+)?(?:is|are|of|at|set\s+at|=|:)\s+" + _NUM_UNIT,
    _SENT_START + r"(?:grenzwert|schwellenwert|h(?:ö|oe)chstwert|h(?:ö|oe)chstgehalt)\w*\s+(?:(?:f(?:ü|ue)r|von)\s+[\w-]+\s+)?"
    r"(?:betr(?:ä|ae)gt|liegt\s+bei|ist|von|:|=)\s+" + _NUM_UNIT,
    _SENT_START + r"(?:regulation|directive|standard|law|legislation|ppwr|eudr|reach|rohs|annex\s+[\w.]+|article\s+\d+)\s+"
    r"(?:sets?|lays?\s+down|fixes?|establishes?|specifies|provides|prescribes|imposes?|defines?|states?)\s+(?:an?\s+|the\s+)?"
    r"(?:(?:legal|statutory|regulatory|maximum|applicable|permitted|allowed|upper)\s+){0,3}(?:limit|threshold|limit\s+value|maximum(?:\s+value)?|value)s?\s+"
    r"(?:(?:for|of)\s+[\w-]+\s+)?(?:of|at|:|=)\s+" + _NUM_UNIT,
    _SENT_START + r"(?:regolamento|direttiva|norma|normativa|legge|ppwr|eudr|reach|allegato\s+[\w.]+|articolo\s+\d+)\s+"
    r"(?:fissa|stabilisce|prevede|impone|indica|specifica|definisce|dispone)\s+(?:un\s+|il\s+|come\s+)?"
    r"(?:(?:limite|valore|soglia)(?:\s+(?:massim[oa]|limite))?|massimo)(?:\s+(?:massim[oi]|ammess[oi]|consentit[oi]|di\s+legge))?\s+(?:di|pari\s+a|a)\s+" + _NUM_UNIT,
    _SENT_START + r"(?:verordnung|richtlinie|norm|gesetz|ppwr|eudr|reach|anhang\s+\w+|artikel\s+\d+)\s+(?:legt|setzt|sieht|schreibt|nennt)\s+"
    r"(?:(?:einen|den|als|neuen|maximalen|gesetzlichen|zul(?:ä|ae)ssigen)\s+){0,3}(?:grenzwert|h(?:ö|oe)chstwert|schwellenwert|h(?:ö|oe)chstgehalt)\w*\s+(?:von|bei)\s+" + _NUM_UNIT,
    _SENT_START + r"(?:r(?:è|e)glement|directive|norme|loi|ppwr|eudr|reach)\s+(?:fixe|(?:é|e)tablit|pr(?:é|e)voit|impose|d(?:é|e)finit|pr(?:é|e)cise)\s+"
    r"(?:une?\s+|la\s+|le\s+)?(?:limite|seuil|valeur\s+limite)s?\s+(?:de|à|a)\s+" + _NUM_UNIT,
    r"\b(?:dichiarazion[ei]|certificat[oi]|attestat[oi]|attestazion[ei])\s+(?:(?:ue|ce|europea|del\s+fabbricante)\s+)?di\s+conformit(?:à|a)(?!\w)",
    r"\b(?:(?:eu|ec|ce|uk|manufacturer'?s|supplier'?s)\s+)?(?:declarations?|certificates?|attestations?)\s+of\s+(?:conformity|compliance)\b",
    r"\b(?:documentazione|fascicolo)\s+(?:tecnic[ao]\s+)?di\s+conformit(?:à|a)(?!\w)",
    r"\b(?:conformity|compliance)\s+documentation\b|\bdocumentation\s+of\s+(?:conformity|compliance)\b",
    r"\b(?:d(?:é|e)claration|certificat|attestation)\s+(?:(?:ue|ce)\s+)?de\s+conformit(?:é|e)(?!\w)",
]

# "No test report is available" is a statement about an absence. A claim hit that lies inside one of these needs a
# [fact:ID] of an *absence* fact (kind=absence in the facts file: a person declared it, with a scope and a date), and an
# absence fact backs nothing else. Only the documents named by the _REPORT_* nouns (test reports, lab results,
# certificates of analysis) and "no test was carried out" are covered, because only they have claim patterns; other
# absences ("we have no certificate") are not recognised and so not blocked.
# Between the negation and the noun only a CLOSED list of modifiers is allowed, never a preposition or a free word, and
# after the noun only a predicate of availability: "no PFAS found in the test report" or "the test report does not
# show any lead" speak about what a report SAYS, which is an ordinary claim (an absence fact must not back it).
_MOD_EN = r"(?:(?:an?|any|third[\s-]party|external|independent|formal|valid|current|official|accredited|signed)\s+)"
_MOD_IT = (r"(?:(?:un|uno|alcun|alcuno|di\s+terzi|esterno|esterni|indipendente|indipendenti|accreditat[oi]|formale|ufficiale|"
           r"valido|valida)\s+)")
_MOD_DE = (r"(?:(?:ein\w*|unabh(?:ä|ae)ngig\w*|extern\w*|dritt\w*|formell\w*|g(?:ü|ue)ltig\w*|aktuell\w*|amtlich\w*)\s+)")
_MOD_FR = r"(?:(?:un|une|tout|aucun|externe|ind(?:é|e)pendant|officiel|valide)\s+)"
_ABSENT_EN = (r"(?:(?:is|are|was|were)\s+(?:currently\s+|presently\s+|yet\s+)?not\s+(?:available|held|on\s+file|existing|issued|provided|produced)"
              r"|(?:has|have)\s+not\s+(?:been\s+)?(?:issued|provided|produced|received|obtained)|(?:does|do)\s+not\s+exist)\b")
_NEG_IT = (r"(?:non\s+(?:(?:abbiamo|ho|ha|hanno)\s+(?:(?:ancora\s+)?(?:ricevut|ottenut|trovat|avut|fornit|consegnat|inviat|emess|prodott)[oaie]\s+)?"
           r"|(?:disponiamo|dispone|possediamo)\s+(?:di\s+)?)"
           r"|(?:nessun\w*|senza|privo\s+di|in\s+assenza\s+di|assenza\s+di)\s+)")
# After the noun an absence may carry only: an availability predicate, a short "for ..." scope, a source ("from the
# supplier"), the participle of "received/provided", and then the end of the sentence, a comma, "and" or the [fact:ID].
# Anything else ("show lead", "of concern", "with a failing result", "negativi") makes the sentence an ordinary claim,
# and an absence fact does not back it: an ALLOWLIST, so a wording nobody thought of fails on the safe side.
# The blacklist after it is a second net for a relative clause that follows a scope ("for lot 4 that shows lead").
_ABS_OK = (r"(?:(?:is|are|was|were)\s+(?:(?:currently|presently|yet|still)\s+)?(?:available|on\s+file|existing|held)"
           r"|exists?|existed|(?:è|sono|risulta|risultano)\s+(?:(?:attualmente|ancora)\s+)?(?:disponibil\w+|presenti?|agli\s+atti|esistent\w+)"
           r"|vor|erhalten|vorgelegt|bekommen|n['’]est\s+disponible"
           r"|(?:for|per|f(?:ü|ue)r|pour)\s+[\w.'-]+(?:\s+[\w.'-]+){0,4}"
           r"|(?:from|by|dal|dalla|dai|dagli|da|von|vom|de|du|par)\s+(?:(?:the|our|il|la|dem|den|le|les)\s+)?[\w.'-]+(?:\s+[\w.'-]+){0,2}"
           r"|di\s+terzi)")
_ABS_TAIL = (r"(?=(?:\s+" + _ABS_OK + r"){0,3}(?:\s*[.!?;,]|\s*\[fact:|\s*\n|\s*$|\s+(?:and|e|ed|und|et)\b))"
             r"(?![^.!?;\n]*(?:\b(?:that|which|who|whose|where|whereby|showing|shows|indicating|indicates|proving|proves|"
             r"demonstrating|demonstrates|confirming|confirms|stating|states|saying|says|che|dove|cui|attest\w*|mostr\w*|dimostr\w*|"
             r"dessen|welche[rsmn]?|wonach|worin|belegt|zeigt|nachweist|qui|dont|montrant|prouvant)\b|,\s*(?:der|die|das)\b))")
_NOANALYSIS_ABSENCE = [r"\bno\s+" + _MOD_EN + r"{0,3}" + _ANALYSIS_EN_TAIL] + _NOANALYSIS_REST
_ABSENCE_PATTERNS = [p + _ABS_TAIL for p in _NOANALYSIS_ABSENCE + [
    r"\b(?:no|not\s+any|without\s+(?:an?|any)|(?:do|does|did)\s+not\s+(?:have|hold|possess|own|provide|supply|send|issue|receive|obtain|find|produce)(?:\s+(?:an?|any))?"
    r"|(?:has|have)\s+not\s+(?:yet\s+)?(?:received|obtained|found|provided|supplied|sent|issued|produced)(?:\s+(?:an?|any))?"
    r"|never\s+(?:had|received|held))(?!\w)\s*" + _MOD_EN + r"{0,3}" + _REPORT_EN + r"\b",
    r"\b" + _REPORT_EN + r"\s+(?:(?:for|of)\s+[\w-]+(?:\s+[\w-]+)?\s+)?" + _ABSENT_EN,
    r"\b" + _NEG_IT + r"\s*" + _MOD_IT + r"{0,3}" + _REPORT_IT,
    r"\bnon\s+(?:è|e'|sono|risulta|risultano)\s+(?:disponibil\w+|present\w+|agli\s+atti|esistent\w+|in\s+nostro\s+possesso)\s+"
    + _MOD_IT + r"{0,3}" + _REPORT_IT,
    r"\b" + _REPORT_IT + r"\s+(?:di\s+terzi\s+)?(?:non\s+(?:è|e'|sono|risulta|risultano)\s+(?:disponibil\w+|present\w+|agli\s+atti|esistent\w+)"
    r"|non\s+esist\w+|manca|mancano)(?!\w)",
    r"\b(?:kein\w*|ohne)\s+" + _MOD_DE + r"{0,3}" + _REPORT_DE,
    r"\b" + _REPORT_DE + r"\s+(?:f(?:ü|ue)r\s+[\w-]+\s+)?(?:liegt|liegen)\s+(?:derzeit\s+|aktuell\s+)?nicht\s+vor\b",
    r"\b" + _REPORT_DE + r"\s+(?:f(?:ü|ue)r\s+[\w-]+\s+)?(?:ist|sind)\s+(?:derzeit\s+|aktuell\s+)?nicht\s+(?:vorhanden|verf(?:ü|ue)gbar)\b",
    r"\b(?:aucun\w*|pas\s+de|sans)\s+" + _MOD_FR + r"{0,2}" + _REPORT_FR + r"\b",
    r"\b" + _REPORT_FR + r"\s+n['’](?:est\s+pas\s+disponible|existe\s+pas|est\s+pas\s+(?:fourni|disponible))\b",
    # a test stated as NOT carried out ("no PFAS test was carried out", "nessun test PFAS è stato eseguito", "kein PFAS-Test durchgeführt")
    r"\b(?:no|not\s+any)\s+(?:[\w-]+\s+){0,2}?(?:tests?|testing)(?:\s+[\w-]+){0,2}\s+(?:(?:was|were|has\s+been|have\s+been|had\s+been|is|are)\s+)?(?:performed|carried\s+out|conducted|done)\b",
    r"\bnessun[oa]?\s+(?:[\w-]+\s+){0,2}?(?:test|prov[ae])(?:\s+[\w-]+){0,2}\s+(?:(?:è|e'|sono)\s+(?:stat[oaie]\s+)?)?(?:eseguit|effettuat|svolt)[oaie]\b",
    r"\bkein\w*\s+(?:[\w-]+\s+){0,2}?(?<![\w-])[\w-]*(?:test|pr(?:ü|ue)fung)\w*\s+(?:wurde\s+|wurden\s+|worden\s+)?(?:durchgef(?:ü|ue)hrt|vorgenommen)\b",
]]

DEFAULT_CONFIG = {
    "forbidden_phrases": [
        # English
        "will send", "will be sent", "will provide", "will follow", "to follow", "we'll send", "we'll provide",
        "in preparation", "under preparation", "being prepared", "is being prepared", "as soon as", "soon",
        "shortly", "in due course", "will get back to you", "will revert", "coming soon", "to be sent",
        # Italiano
        "stiamo preparando", "in preparazione", "appena pronto", "appena pronta", "appena disponibile",
        "vi invieremo", "ti invieremo", "le invieremo", "invieremo", "vi faremo sapere", "lo faremo",
        "a breve", "prossimamente", "quanto prima", "nei prossimi giorni", "sarà inviato", "sarà inviata",
        "verrà inviato", "verrà inviata", "stiamo valutando",
        # Deutsch
        "in Kürze", "in Vorbereitung", "demnächst", "sobald wie möglich", "wir senden Ihnen",
        # Français / Español
        "bientôt", "prochainement", "en préparation", "próximamente", "en preparación",
    ],
    "placeholder_patterns": [
        r"(?i)\[\s*(?:missing|mancante|tbd|tbc|todo|fill[ _-]?in|insert[^\]]*|inserire[^\]]*|da completare)\s*\]",
        r"\bTODO\b", r"\bFIXME\b", r"\bTBD\b", r"\bXXX+\b",
        r"\{\{[^}\n]*\}\}", r"<<[^>\n]*>>", r"(?i)\blorem ipsum\b",
    ],
    "deny_recipients": [],
    "allow_recipient_domains": [],
    "compliance_words": [
        "compliant", "compliance with", "conforme", "conformi", "in conformity", "in conformità",
        "conformity", "conformità", "konform", "entspricht",
        # French
        "conformes", "conformité", "en conformité",
        # the same words typed without the accent or the umlaut
        "in conformita", "conformita", "konformitaet", "konformität", "conformite", "en conformite",
    ],
    "claim_patterns": list(_CLAIM_PATTERNS),
    "claim_exceptions": list(_CLAIM_EXCEPTIONS),
    "absence_patterns": list(_ABSENCE_PATTERNS),
    "banned_version_words": [
        "Rev.", "Rev", "Revision", "Revisione", "Supersedes", "Sostituisce", "Ersetzt",
    ],
}
CONFIG_KEYS = tuple(DEFAULT_CONFIG)

_HEADER_RE = re.compile(r"^([A-Za-z][A-Za-z\-]*):[ \t]*(.*)$")
_RECIPIENT_HEADERS = ("to", "cc", "bcc")
_ATTACH_RE = re.compile(
    r"^[ \t]*(?:attached|attachments?|(?:in[ \t]+)?allegat[oi]|anhang|anhänge|pièces? jointes?)[ \t]*:[ \t]*(.*)$", re.IGNORECASE)
# "allegato" is also the Annex of a regulation ("allegato I dell'EUDR"): it is a mention of an
# attachment only when it is not followed by an upper-case Roman numeral, a number or a single capital letter.
_ATTACH_MENTION = re.compile(
    r"(?<!\w)(?:attached|enclosed|in allegato|allegat[oi](?!\s+(?-i:[IVXLC]{1,6}|\d+|[A-Z])(?!\w))"
    r"|see attachment|anbei|ci-joint|adjunto)(?!\w)", re.IGNORECASE)
# The id stops at '[' as well as at ']' and white space: a fact id never contains one
# (facts_check allows letters, digits, '_', '.', '-'), and without it a run of
# unclosed "[fact:" made every occurrence rescan the rest of the text.
_FACT_RE = re.compile(r"\[fact:\s*([^\]\[\s]+)\s*\]", re.IGNORECASE)
_FACT_OPEN = re.compile(r"\[fact:", re.IGNORECASE)
_SENTENCE_END = re.compile(r"[.!?;](?=\s|$)|\n[ \t]*\n|\n[ \t]*(?:[-*•]|\d+[.)])[ \t]")
_DRAFT_NAME = re.compile(r"(?i)(?<![^\W\d_])(bozza|draft|interno|internal|backup|bak|tmp|temp|copy|copia)(?![^\W\d_])|\.bak$|~$")


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _literal_re(items, boundary="word", flags=re.IGNORECASE):
    """Compile an alternation of literal phrases, longest first.

    boundary 'word'   : not glued to other word characters
    boundary 'letter' : not glued to other *letters* (digits/underscore allowed:
                        'Rev01', 'Report_Rev_2.pdf' match, 'Preview' does not)
    Whitespace inside a phrase matches any whitespace run.
    """
    if boundary == "word":
        before, after, cls = r"(?<!\w)", r"(?!\w)", r"\w"
    else:
        before, after, cls = r"(?<![^\W\d_])", r"(?![^\W\d_])", r"[^\W\d_]"
    parts = []
    for item in sorted({i.strip() for i in items if i and i.strip()}, key=len, reverse=True):
        norm = item.replace("’", "'")
        body = r"\s+".join(re.escape(tok) for tok in norm.split())
        pre = before if re.match(cls, norm[0]) else ""
        post = after if re.match(cls, norm[-1]) else ""
        parts.append(pre + body + post)
    if not parts:
        return None
    return re.compile("|".join(parts), flags)


def _line_of(offset, starts):
    return bisect.bisect_right(starts, offset)


def _mask(text, line_pred):
    """Blank out (with spaces, same length) the lines for which line_pred(i, line) is true."""
    out = []
    for i, line in enumerate(text.split("\n")):
        out.append(" " * len(line) if line_pred(i, line) else line)
    return "\n".join(out)


def split_headers(lines):
    """Return (headers, body_start_index). headers: list of (lower_name, value, first_line_idx, last_line_idx)."""
    headers = []
    i = 0
    while i < len(lines):
        m = _HEADER_RE.match(lines[i])
        if m and not _ATTACH_RE.match(lines[i]):
            start = i
            value = m.group(2)
            while i + 1 < len(lines) and lines[i + 1][:1] in (" ", "\t") and lines[i + 1].strip():
                i += 1
                value += " " + lines[i].strip()
            headers.append((m.group(1).lower(), value.strip(), start, i))
            i += 1
        else:
            break
    return headers, i


def _norm_domain(text):
    """Case-folded domain without leading '@' or trailing dots: 'Example.org.' is 'example.org'."""
    return text.strip().casefold().lstrip("@").rstrip(".")


def _addr_matches(entry, addr):
    entry = entry.strip().casefold().rstrip(".")
    addr = addr.strip().casefold().rstrip(".")
    if "@" in entry and not entry.startswith("@"):
        return addr == entry
    dom = _norm_domain(entry)
    adom = _norm_domain(addr.rsplit("@", 1)[-1])
    return bool(dom) and (adom == dom or adom.endswith("." + dom))


def _domain_allowed(domain, allowed):
    d = _norm_domain(domain)
    return any(a and (d == a or d.endswith("." + a)) for a in (_norm_domain(x) for x in allowed))


def build_config(user=None):
    """Merge a parsed gate.yaml dict over the defaults. Raises ValueError on a bad config."""
    cfg = {k: list(v) for k, v in DEFAULT_CONFIG.items()}
    notes = []
    for key, value in (user or {}).items():
        if key not in CONFIG_KEYS:
            notes.append(Result("WARN", "GATE_CONFIG_KEY", "unknown config key %r ignored" % key))
            continue
        items = miniyaml.as_list(value)
        if any(not isinstance(i, str) for i in items):
            raise ValueError("config key %r must be a list of strings" % key)
        cfg[key] = items
    for pat in cfg["placeholder_patterns"]:
        try:
            re.compile(pat)
        except re.error as exc:
            raise ValueError("invalid regex in placeholder_patterns %r: %s" % (pat, exc))
    for key in ("claim_patterns", "claim_exceptions", "absence_patterns"):
        for pat in cfg[key]:
            try:
                re.compile(pat, re.IGNORECASE)
            except re.error as exc:
                raise ValueError("invalid regex in %s %r: %s" % (key, pat, exc))
    return cfg, notes


# --------------------------------------------------------------------------
# the checks
# --------------------------------------------------------------------------
def check_draft(text, cfg=None, facts_index=None, attach_dir=None):
    """Run all checks on *text*. Return a list of Result.

    cfg          dict from build_config (defaults when None)
    facts_index  dict id -> facts_check.FactState, or None when --facts was not given
    attach_dir   directory holding the attachments, or None when --attachments was not given
    """
    cfg = cfg or build_config()[0]
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("’", "'")
    lines = text.split("\n")
    starts = [0]
    for ln in lines[:-1]:
        starts.append(starts[-1] + len(ln) + 1)
    res = []

    headers, _body_idx = split_headers(lines)
    header_line_idx = set()
    for name, _v, a, b in headers:
        if name in _RECIPIENT_HEADERS or name == "from":
            header_line_idx.update(range(a, b + 1))
    attach_line_idx = {i for i, ln in enumerate(lines) if _ATTACH_RE.match(ln)}
    quoted_idx = {i for i, ln in enumerate(lines) if ln.lstrip().startswith(">")}

    text_q = _mask(text, lambda i, ln: i in quoted_idx)
    text_body = _mask(text, lambda i, ln: i in quoted_idx or i in header_line_idx or i in attach_line_idx)
    text_v = _mask(text, lambda i, ln: i in quoted_idx or i in attach_line_idx)  # attachment names are checked separately

    # ---- promises ----
    rx = _literal_re(cfg["forbidden_phrases"], "word")
    found = []
    if rx:
        for m in rx.finditer(text_body):
            found.append((_line_of(m.start(), starts), " ".join(m.group(0).split())))
    for ln, phrase in found:
        res.append(Result("FAIL", "GATE_PROMISE",
                          "line %d: promise/waiting phrase %r - produce the document or say concretely what is missing" % (ln, phrase)))
    if not found:
        res.append(Result("PASS", "GATE_PROMISE", "no promise phrases found"))

    # ---- placeholders ----
    n_ph = 0
    for pat in cfg["placeholder_patterns"]:
        for m in re.finditer(pat, text_q):
            n_ph += 1
            res.append(Result("FAIL", "GATE_PLACEHOLDER",
                              "line %d: unresolved placeholder %r" % (_line_of(m.start(), starts), m.group(0))))
    if not n_ph:
        res.append(Result("PASS", "GATE_PLACEHOLDER", "no unresolved placeholders"))

    # ---- version words (text; attachment names are checked below) ----
    vrx = _literal_re(cfg["banned_version_words"], "letter")
    n_v = 0
    if vrx:
        for m in vrx.finditer(text_v):
            n_v += 1
            res.append(Result("FAIL", "GATE_VERSION",
                              "line %d: banned version word %r - keep only the current version, no revision labels"
                              % (_line_of(m.start(), starts), m.group(0))))
    if not n_v:
        res.append(Result("PASS", "GATE_VERSION", "no banned version words in the text"))

    # ---- recipients ----
    res.extend(_check_recipients(headers, cfg))

    # ---- compliance words and fact references ----
    # A line break inside a sentence is a space for the patterns: a wrapped line must not hide the tail of an absence
    # statement or move the start of a sentence. The text keeps its length, so the offsets and the line numbers hold.
    res.extend(_check_compliance(_unwrap(text_body), starts, cfg, facts_index))

    # ---- attachments ----
    res.extend(_check_attachments(lines, attach_line_idx, text_body, cfg, attach_dir, vrx))
    return res


_ADDR_RE = re.compile(r"^[^\s@<>(),;\"']+@[^\s@<>(),;\"']+$")


def split_recipients(value):
    """Split a To/Cc/Bcc value into chunks on ',' and ';' (outside quotes, <> and ()).

    Returns (chunks, balanced). Never raises; unbalanced input is reported by the caller.
    """
    chunks, cur = [], []
    quote = False
    angle = paren = 0
    for ch in value:
        if quote:
            cur.append(ch)
            if ch == '"':
                quote = False
            continue
        if ch == '"':
            quote = True
        elif ch == "<":
            angle += 1
        elif ch == ">":
            angle = max(0, angle - 1)
        elif ch == "(":
            paren += 1
        elif ch == ")":
            paren = max(0, paren - 1)
        elif ch in ",;" and not angle and not paren:
            chunks.append("".join(cur))
            cur = []
            continue
        cur.append(ch)
    chunks.append("".join(cur))
    return [c.strip() for c in chunks if c.strip()], not (quote or angle or paren)


def extract_addresses(chunk):
    """Addresses in one recipient chunk; [] when none can be resolved."""
    chunk = re.sub(r"\([^)]*\)", " ", chunk)          # (comments)
    angle = re.findall(r"<([^<>]*)>", chunk)
    if angle:
        cands = [a.strip() for a in angle]
    else:
        cands = chunk.replace('"', " ").split()
    return [c for c in cands if _ADDR_RE.match(c)], cands


def _check_recipients(headers, cfg):
    res = []
    values = {n: [] for n in _RECIPIENT_HEADERS}
    for name, value, _a, _b in headers:
        if name in values:
            values[name].append(value)
    addrs = []  # (header, address)
    problems = 0
    for name in _RECIPIENT_HEADERS:
        for value in values[name]:
            chunks, balanced = split_recipients(value)
            if not balanced:
                res.append(Result("FAIL", "GATE_RECIPIENT_UNRESOLVED",
                                  "%s: cannot parse %r (unbalanced quote, <> or ())" % (name.capitalize(), value.strip())))
                problems += 1
            for chunk in chunks:
                found, cands = extract_addresses(chunk)
                if not found or len(found) != len([c for c in cands if c]):
                    res.append(Result("FAIL", "GATE_RECIPIENT_UNRESOLVED",
                                      "%s: %r is not (only) e-mail address(es) - a name alone is not a recipient" % (name.capitalize(), chunk)))
                    problems += 1
                for addr in found:
                    addrs.append((name, addr))
    if not any(h == "to" for h, _ in addrs):
        res.append(Result("FAIL", "GATE_NO_RECIPIENT", "no usable 'To:' recipient found in the header block"))
        problems += 1
    for header, addr in addrs:
        for entry in cfg["deny_recipients"]:
            if _addr_matches(entry, addr):
                res.append(Result("FAIL", "GATE_RECIPIENT_DENIED",
                                  "%s: %s matches deny_recipients entry %r - remove it" % (header.capitalize(), addr, entry)))
                problems += 1
        if cfg["allow_recipient_domains"] and not _domain_allowed(addr.rsplit("@", 1)[-1], cfg["allow_recipient_domains"]):
            res.append(Result("FAIL", "GATE_DOMAIN_NOT_ALLOWED",
                              "%s: domain of %s is not in allow_recipient_domains" % (header.capitalize(), addr)))
            problems += 1
    if any(h == "bcc" for h, _ in addrs):
        res.append(Result("WARN", "GATE_BCC", "Bcc recipients present - hidden copies must be a deliberate decision"))
    if not problems:
        res.append(Result("PASS", "GATE_RECIPIENTS", "%d recipient(s) pass the deny/allow rules" % len(addrs)))
    return res


def _fact_problem(fid, facts_index):
    """None if citable, else a short reason."""
    if facts_index is None:
        return "no --facts file given, cannot verify"
    st = facts_index.get(fid)
    if st is None:
        return "unknown fact id"
    if st.citable:
        return None
    if st.status != "VERIFIED":
        return "fact is %s, not VERIFIED" % st.status
    return "fact fails facts_check (%s)" % ", ".join(sorted(set(st.reasons))) if st.reasons else "fact is not citable"


_LIST_MARK = re.compile(r"[ \t]*(?:[-*•]|\d+[.)])[ \t]")


def _unwrap(text):
    """Turn each single line break that sits inside a sentence into a space, keeping the length of the text.

    Kept: the line break next to a blank line (it ends a sentence), and the one before a list marker (a list item
    starts a sentence), the same two the sentence end of the gate recognises. A table row, a signature line or a
    header line is joined to its neighbour: that is what a person reading the sentence would do too.
    """
    lines = text.split("\n")
    out = []
    for i, ln in enumerate(lines[:-1]):
        nxt = lines[i + 1]
        keep = not ln.strip() or not nxt.strip() or _LIST_MARK.match(nxt)
        out.append(ln + ("\n" if keep else " "))
    out.append(lines[-1])
    return "".join(out)


def _spans(patterns, text):
    """Sorted match starts of *patterns* in *text* and the running maximum of their ends (for _inside)."""
    spans = []
    for pat in patterns:
        spans.extend((m.start(), m.end()) for m in re.finditer(pat, text, re.IGNORECASE) if m.end() > m.start())
    spans.sort()
    starts, ends, top = [], [], -1
    for a, b in spans:
        top = max(top, b)
        starts.append(a)
        ends.append(top)
    return starts, ends


def _inside(spans, start, end):
    """True when [start, end) lies wholly inside one of the spans from _spans."""
    starts, ends = spans
    i = bisect.bisect_right(starts, start) - 1
    return i >= 0 and ends[i] >= end


def _check_compliance(text_body, starts, cfg, facts_index):
    res = []
    crx = _literal_re(cfg["compliance_words"], "word")
    consumed = set()
    n_bad = 0
    n_words = 0
    reported_windows = set()
    # One pass over the markers, and the sentence end is searched again only once the
    # previous one is behind us: each compliance word used to rescan the rest of the text.
    markers = list(_FACT_RE.finditer(text_body))
    marker_starts = [fm.start() for fm in markers]
    sm, sm_known = None, False
    # Words (literal list) and claims (regex list) follow one rule: a citable [fact:ID] in the same sentence.
    hits = [(m, "word") for m in crx.finditer(text_body)] if crx else []
    for pat in cfg.get("claim_patterns", []):
        hits.extend((m, "claim") for m in re.finditer(pat, text_body, re.IGNORECASE) if m.end() > m.start())
    hits.sort(key=lambda h: (h[0].start(), h[0].end()))
    # A hit wholly inside an exception (a limit quoted as a datum, the name of a document) is not a claim.
    exceptions = _spans(cfg.get("claim_exceptions", []), text_body)
    absences = _spans(cfg.get("absence_patterns", []), text_body)
    hits = [h for h in hits if not _inside(exceptions, h[0].start(), h[0].end())]
    if hits:
        for m, kind in hits:
            need = "absence" if _inside(absences, m.start(), m.end()) else "fact"
            label = ("compliance word" if kind == "word" else "compliance claim") if need == "fact" else "absence statement"
            n_words += 1
            end = m.end()
            if not sm_known or (sm is not None and sm.start() < end):
                sm = _SENTENCE_END.search(text_body, end)
                sm_known = True
            wend = sm.start() + 1 if sm and text_body[sm.start()] in ".!?;" else (sm.start() if sm else len(text_body))
            window_markers = []
            i = bisect.bisect_left(marker_starts, end)
            while i < len(markers) and markers[i].end() <= wend:
                window_markers.append(markers[i])
                i += 1
            line = _line_of(m.start(), starts)
            for fm in window_markers:
                consumed.add(fm.start())
            key = (wend, tuple(fm.start() for fm in window_markers), need)
            if key in reported_windows:   # several compliance words, same sentence, same markers, same need
                continue
            reported_windows.add(key)
            if not window_markers:
                n_bad += 1
                res.append(Result("FAIL", "GATE_COMPLIANCE_NO_FACT",
                                  "line %d: %s %r without a following [fact:ID] in the same sentence%s"
                                  % (line, label, " ".join(m.group(0).split()),
                                     " (it needs an absence fact)" if need == "absence" else "")))
                continue
            problems = []
            kinds = []
            for fm in window_markers:
                why = _fact_problem(fm.group(1), facts_index)
                if why:
                    problems.append("[fact:%s] %s" % (fm.group(1), why))
                else:
                    kinds.append(facts_index[fm.group(1)].kind)
                    if not facts_index[fm.group(1)].publishable:
                        res.append(Result("WARN", "GATE_FACT_NOT_PUBLISHABLE",
                                          "line %d: fact %s is publishable=no but is cited in outgoing text" % (line, fm.group(1))))
            if not problems:
                # A sentence that says something is not available needs an absence fact; an absence fact backs
                # nothing else. A usable fact of the wrong kind is as bad as no fact.
                if need == "absence" and "absence" not in kinds:
                    problems.append("the cited fact(s) are ordinary facts: a sentence that says something is not "
                                    "available needs an absence fact (kind=absence, declared by a person, with a scope and a date)")
                elif need == "fact" and all(k == "absence" for k in kinds):
                    problems.append("the cited fact(s) are absence facts, which can back only a sentence that says "
                                    "something is not available, never a positive claim")
            if problems:
                n_bad += 1
                res.append(Result("FAIL", "GATE_COMPLIANCE_FACT_INVALID",
                                  "line %d: %s %r is cited with unusable fact(s): %s"
                                  % (line, label, " ".join(m.group(0).split()), "; ".join(problems))))
    # a "[fact:" that is not a complete [fact:ID] marker
    well_formed = set(marker_starts)
    for om in _FACT_OPEN.finditer(text_body):
        if om.start() not in well_formed:
            n_bad += 1
            res.append(Result("FAIL", "GATE_FACT_REF", "line %d: malformed fact reference, write [fact:ID] "
                              "with the id of a row of the facts file" % _line_of(om.start(), starts)))
    # fact references outside compliance windows
    for fm in markers:
        if fm.start() in consumed:
            continue
        why = _fact_problem(fm.group(1), facts_index)
        line = _line_of(fm.start(), starts)
        if why:
            n_bad += 1
            res.append(Result("FAIL", "GATE_FACT_REF", "line %d: [fact:%s] %s" % (line, fm.group(1), why)))
        elif not facts_index[fm.group(1)].publishable:
            res.append(Result("WARN", "GATE_FACT_NOT_PUBLISHABLE",
                              "line %d: fact %s is publishable=no but is cited in outgoing text" % (line, fm.group(1))))
    if not n_bad:
        res.append(Result("PASS", "GATE_COMPLIANCE", "%d compliance word(s) or claim(s), all backed by citable facts" % n_words
                          if n_words else "no compliance words or claims found"))
    return res


def _split_attachment_value(value):
    names = []
    for part in re.split(r"[;,]", value):
        part = part.strip().strip("<>\"'").strip()
        if part:
            names.append(part)
    return names


def _check_attachments(lines, attach_line_idx, text_body, cfg, attach_dir, vrx):
    res = []
    names = []
    for i in sorted(attach_line_idx):
        m = _ATTACH_RE.match(lines[i])
        for name in _split_attachment_value(m.group(1)):
            names.append((i + 1, name))
    bad = 0
    for line, name in names:
        # ':' too: on Windows 'C:file.pdf' is a path on drive C, and 'file.pdf:x' an alternate data stream.
        if "/" in name or "\\" in name or ":" in name or name in (".", ".."):
            bad += 1
            res.append(Result("FAIL", "GATE_ATTACH_NAME", "line %d: attachment %r must be a plain file name, not a path" % (line, name)))
            continue
        if attach_dir is None:
            bad += 1
            res.append(Result("FAIL", "GATE_ATTACH_UNVERIFIED",
                              "line %d: attachment %r named but no --attachments DIR given, cannot verify" % (line, name)))
        elif not os.path.isfile(os.path.join(attach_dir, name)):
            bad += 1
            res.append(Result("FAIL", "GATE_ATTACH_MISSING", "line %d: attachment %r not found in %s" % (line, name, attach_dir)))
        if vrx and vrx.search(name):
            bad += 1
            res.append(Result("FAIL", "GATE_VERSION", "line %d: attachment name %r carries a revision label" % (line, name)))
        if _DRAFT_NAME.search(name):
            res.append(Result("WARN", "GATE_ATTACH_DRAFT_NAME", "line %d: attachment name %r looks like a draft/internal file" % (line, name)))
    if not names:
        mention = _ATTACH_MENTION.search(text_body)
        if mention:
            start_line = text_body.count("\n", 0, mention.start()) + 1
            res.append(Result("WARN", "GATE_ATTACH_MENTION",
                              "line %d: text mentions an attachment (%r) but no 'Attached:' line lists one" % (start_line, mention.group(0))))
    if not bad:
        res.append(Result("PASS", "GATE_ATTACH", "%d attachment(s) listed, all present" % len(names) if names
                          else "no attachments listed"))
    return res


# --------------------------------------------------------------------------
# voice file (optional)
# --------------------------------------------------------------------------
def check_voice_option(voice_path, register, lang, today, expect_head=None, allow_unchecked_head=False, denylist=()):
    """Run the voice file check and return Results with the codes prefixed GATE_.  Raises OSError."""
    import voice_file  # only when the option is used
    with open(voice_path, "rb") as fh:
        raw = fh.read()
    out = []
    for r in voice_file.check_voice(raw, register, lang, today, expect_head=expect_head,
                                    allow_unchecked_head=allow_unchecked_head, denylist=denylist):
        out.append(Result(r.level, "GATE_" + r.code, r.message))
    return out


# --------------------------------------------------------------------------
# selftest
# --------------------------------------------------------------------------
_CLEAN = """\
From: sender@example.com
To: buyer@example.org
Cc: colleague@example.com
Subject: Product data for pallet ACME-001

Dear Buyer,

Pallet ACME-001 is compliant with the Example Specification ES-1 [fact:SPEC-1].
The drawing is attached.
Attached: drawing.pdf

Kind regards,
Example Pallets Ltd
"""


def _selftest_cfg():
    cfg, _ = build_config({"deny_recipients": ["internal@example.com"],
                           "allow_recipient_domains": ["example.com", "example.org"]})
    return cfg


def _selftest_facts(tmp_today):
    ex = "Pallet ACME-001 meets Example Specification ES-1."
    base = {"claim": "ACME-001 meets ES-1", "status": "VERIFIED", "source_url": "https://example.com/es-1",
            "locator": "Clause 4", "excerpt": ex, "excerpt_sha256": facts_check.excerpt_hash(ex),
            "last_verified": "2026-05-15", "verified_by": "Jane Example", "volatile": "no", "publishable": "yes"}
    rows = []
    for rid, over in (("SPEC-1", {}),
                      ("SPEC-OLD", {"last_verified": "2025-01-01"}),
                      ("SPEC-INF", {"status": "INFERRED", "verified_by": "", "publishable": "no"}),
                      ("SPEC-BOT", {"verified_by": "Claude"}),
                      ("SPEC-HASH", {"excerpt_sha256": "0" * 64}),
                      ("SPEC-INT", {"publishable": "no"})):
        r = dict(base)
        r.update(over)
        r["id"] = rid
        rows.append(r)
    # absence facts: a person's declaration that something does not exist (no URL, but a scope)
    decl = "Jane Example checked the report archive of Example Pallets Ltd on 2026-05-20: no third-party test report exists."
    absence = {"claim": "No third-party test report exists for ACME-001", "status": "VERIFIED", "source_url": "", "locator": "",
               "excerpt": decl, "excerpt_sha256": facts_check.excerpt_hash(decl), "last_verified": "2026-05-20",
               "verified_by": "Jane Example", "volatile": "yes", "publishable": "yes", "kind": "absence",
               "scope": "pallet ACME-001; report archive of Example Pallets Ltd; checked 2026-05-20"}
    for rid, over in (("ABS-1", {}), ("ABS-OLD", {"last_verified": "2026-03-01"}),
                      ("ABS-BOT", {"verified_by": "Claude"}), ("ABS-NOSCOPE", {"scope": ""})):
        r = dict(absence)
        r.update(over)
        r["id"] = rid
        rows.append(r)
    text = facts_check._rows_to_text(rows, header=facts_check.FIELDS + facts_check.OPTIONAL_FIELDS)
    _res, idx = facts_check.analyze_text(text, tmp_today)
    return idx


def _planted_defects():
    """(name, mutate(text)->text, expected FAIL code)."""
    def sub(old, new):
        return lambda t: t.replace(old, new)
    return [
        ("English promise 'will send'", sub("The drawing is attached.", "We will send the drawing."), "GATE_PROMISE"),
        ("English 'in preparation'", sub("The drawing is attached.", "The drawing is in preparation."), "GATE_PROMISE"),
        ("English 'soon'", sub("The drawing is attached.", "The drawing follows soon."), "GATE_PROMISE"),
        ("Italian 'stiamo preparando'", sub("The drawing is attached.", "Stiamo preparando il disegno."), "GATE_PROMISE"),
        ("Italian 'appena pronto'", sub("The drawing is attached.", "Il disegno arriva appena pronto."), "GATE_PROMISE"),
        ("Italian 'vi invieremo'", sub("The drawing is attached.", "Vi invieremo il disegno."), "GATE_PROMISE"),
        ("German 'in Kürze'", sub("The drawing is attached.", "Die Zeichnung folgt in Kürze."), "GATE_PROMISE"),
        ("placeholder [MISSING]", sub("Dear Buyer,", "Dear [MISSING],"), "GATE_PLACEHOLDER"),
        ("placeholder TODO", sub("Dear Buyer,", "Dear Buyer, TODO check"), "GATE_PLACEHOLDER"),
        ("placeholder {{name}}", sub("Dear Buyer,", "Dear {{name}},"), "GATE_PLACEHOLDER"),
        ("placeholder XXX", sub("Dear Buyer,", "Dear XXX,"), "GATE_PLACEHOLDER"),
        ("version word 'Rev.'", sub("Product data for", "Rev. 1 Product data for"), "GATE_VERSION"),
        ("version word 'Revision 01'", sub("Kind regards,", "Revision 01\nKind regards,"), "GATE_VERSION"),
        ("version word 'Revisione'", sub("Kind regards,", "Revisione 2\nKind regards,"), "GATE_VERSION"),
        ("deny-listed recipient in Cc", sub("Cc: colleague@example.com", "Cc: internal@example.com"), "GATE_RECIPIENT_DENIED"),
        ("deny-listed recipient in Bcc", sub("Cc: colleague@example.com", "Bcc: internal@example.com"), "GATE_RECIPIENT_DENIED"),
        ("deny-listed recipient written with a trailing dot", sub("Cc: colleague@example.com", "Cc: internal@example.com."),
         "GATE_RECIPIENT_DENIED"),
        ("recipient domain not allowed", sub("To: buyer@example.org", "To: buyer@example.net"), "GATE_DOMAIN_NOT_ALLOWED"),
        ("recipient is a bare name", sub("To: buyer@example.org", "To: John Buyer"), "GATE_RECIPIENT_UNRESOLVED"),
        ("no To: header", sub("To: buyer@example.org\n", ""), "GATE_NO_RECIPIENT"),
        ("compliance word without fact", sub(" [fact:SPEC-1]", ""), "GATE_COMPLIANCE_NO_FACT"),
        ("compliance word, unknown fact id", sub("[fact:SPEC-1]", "[fact:NOPE]"), "GATE_COMPLIANCE_FACT_INVALID"),
        ("compliance word, expired fact", sub("[fact:SPEC-1]", "[fact:SPEC-OLD]"), "GATE_COMPLIANCE_FACT_INVALID"),
        ("compliance word, INFERRED fact", sub("[fact:SPEC-1]", "[fact:SPEC-INF]"), "GATE_COMPLIANCE_FACT_INVALID"),
        ("compliance word, fact verified by a bot", sub("[fact:SPEC-1]", "[fact:SPEC-BOT]"), "GATE_COMPLIANCE_FACT_INVALID"),
        ("compliance word, hash-mismatch fact", sub("[fact:SPEC-1]", "[fact:SPEC-HASH]"), "GATE_COMPLIANCE_FACT_INVALID"),
        ("Italian 'conforme' without fact", sub("The drawing is attached.", "Il prodotto è conforme."), "GATE_COMPLIANCE_NO_FACT"),
        ("'in conformity' without fact", sub("The drawing is attached.", "It is in conformity with the file."), "GATE_COMPLIANCE_NO_FACT"),
        ("claim 'deforestation-free' without fact", sub("The drawing is attached.", "The timber is deforestation-free."), "GATE_COMPLIANCE_NO_FACT"),
        ("claim 'complies with' without fact", sub("The drawing is attached.", "The supplier complies with the regulation."), "GATE_COMPLIANCE_NO_FACT"),
        ("claim 'below applicable limits' without fact", sub("The drawing is attached.", "PFAS are below applicable limits."), "GATE_COMPLIANCE_NO_FACT"),
        ("Italian 'non aggiunte intenzionalmente' without fact", sub("The drawing is attached.", "Sostanze non aggiunte intenzionalmente."), "GATE_COMPLIANCE_NO_FACT"),
        ("German 'nicht absichtlich zugesetzt' without fact", sub("The drawing is attached.", "PFAS wurden nicht absichtlich zugesetzt."), "GATE_COMPLIANCE_NO_FACT"),
        ("claim 'reasonably assumed' without fact", sub("The drawing is attached.", "The wood is reasonably assumed to be safe."), "GATE_COMPLIANCE_NO_FACT"),
        ("claim 'available on request' without fact", sub("The drawing is attached.", "The report is available on request."), "GATE_COMPLIANCE_NO_FACT"),
        ("claim with an expired fact", sub("The drawing is attached.", "The timber is deforestation-free [fact:SPEC-OLD]."), "GATE_COMPLIANCE_FACT_INVALID"),
        ("absence statement without a fact", sub("The drawing is attached.", "No third-party test report is available."), "GATE_COMPLIANCE_NO_FACT"),
        ("absence statement backed by an ordinary fact", sub("The drawing is attached.", "No third-party test report is available [fact:SPEC-1]."), "GATE_COMPLIANCE_FACT_INVALID"),
        ("absence statement backed by an expired absence fact", sub("The drawing is attached.", "No third-party test report is available [fact:ABS-OLD]."), "GATE_COMPLIANCE_FACT_INVALID"),
        ("absence statement backed by an absence fact without a scope", sub("The drawing is attached.", "No third-party test report is available [fact:ABS-NOSCOPE]."), "GATE_COMPLIANCE_FACT_INVALID"),
        ("positive claim backed by an absence fact", sub("The drawing is attached.", "The timber is deforestation-free [fact:ABS-1]."), "GATE_COMPLIANCE_FACT_INVALID"),
        ("absence followed by a verb, backed by an absence fact", sub("The drawing is attached.", "No test results show lead [fact:ABS-1]."), "GATE_COMPLIANCE_FACT_INVALID"),
        ("verb-first 'Non sono presenti PFAS' without fact", sub("The drawing is attached.", "Non sono presenti PFAS."), "GATE_COMPLIANCE_NO_FACT"),
        ("label 'PFAS: none' without fact", sub("The drawing is attached.", "PFAS: none"), "GATE_COMPLIANCE_NO_FACT"),
        ("verdict 'EUDR ok' without fact", sub("The drawing is attached.", "EUDR ok."), "GATE_COMPLIANCE_NO_FACT"),
        ("'PFAS-free' without fact", sub("The drawing is attached.", "The pallet is PFAS-free."), "GATE_COMPLIANCE_NO_FACT"),
        ("'meet the requirements of' without fact", sub("The drawing is attached.", "Our pallets meet the requirements of PPWR."), "GATE_COMPLIANCE_NO_FACT"),
        ("negated deforestation without fact", sub("The drawing is attached.", "Legno non proveniente da aree deforestate."), "GATE_COMPLIANCE_NO_FACT"),
        ("absence with an implication backed by an absence fact", sub("The drawing is attached.", "No test report is available that shows lead above the limit [fact:ABS-1]."), "GATE_COMPLIANCE_FACT_INVALID"),
        ("limit of N after a verb is not a quoted datum", sub("The drawing is attached.", "The product meets the legal limit of 100 mg/kg."), "GATE_COMPLIANCE_NO_FACT"),
        ("sentence about what a report shows backed by an absence fact", sub("The drawing is attached.", "No PFAS found in the test report [fact:ABS-1]."), "GATE_COMPLIANCE_FACT_INVALID"),
        ("measured value next to a quoted limit", sub("The drawing is attached.", "The legal limit is 100 mg/kg and the product contains 5 mg/kg."), "GATE_COMPLIANCE_NO_FACT"),
        ("claim next to the name of a document", sub("The drawing is attached.", "The declaration of conformity says the product is compliant."), "GATE_COMPLIANCE_NO_FACT"),
        ("Italian hedge next to a conformity word", sub("The drawing is attached.", "I valori sono ritenuti ammissibili per i requisiti."), "GATE_COMPLIANCE_NO_FACT"),
        ("attachment missing from folder", sub("Attached: drawing.pdf", "Attached: drawing.pdf, sheet.pdf"), "GATE_ATTACH_MISSING"),
        ("Italian 'Allegato:' missing", sub("Attached: drawing.pdf", "Allegato: nonexistent.pdf"), "GATE_ATTACH_MISSING"),
        ("attachment name with Rev", sub("Attached: drawing.pdf", "Attached: drawing_Rev01.pdf"), "GATE_VERSION"),
        ("attachment given as a drive path", sub("Attached: drawing.pdf", "Attached: C:drawing.pdf"), "GATE_ATTACH_NAME"),
        ("stray fact reference, unknown id", sub("Kind regards,", "See [fact:GHOST].\nKind regards,"), "GATE_FACT_REF"),
        ("fact reference never closed", sub("Kind regards,", "See [fact:SPEC-1 for details.\nKind regards,"), "GATE_FACT_REF"),
    ]


def run_selftest():
    out = []
    today = date(2026, 6, 1)
    cfg = _selftest_cfg()
    idx = _selftest_facts(today)
    with tempfile.TemporaryDirectory() as tmp:
        for fname in ("drawing.pdf", "drawing_Rev01.pdf"):
            with open(os.path.join(tmp, fname), "wb") as fh:
                fh.write(b"%PDF-1.4 synthetic\n")
        base = check_draft(_CLEAN, cfg, idx, tmp)
        fails = [r for r in base if r.level == "FAIL"]
        if fails:
            out.append(("FAIL", "SELFTEST_CLEAN", "clean draft produced FAIL %s: %s" % (fails[0].code, fails[0].message)))
        else:
            out.append(("PASS", "SELFTEST_CLEAN", "clean draft has no FAIL"))
        for name, mutate, code in _planted_defects():
            text = mutate(_CLEAN)
            if text == _CLEAN:
                out.append(("FAIL", "SELFTEST_BROKEN", "%s: mutation did not change the draft" % name))
                continue
            res = check_draft(text, cfg, idx, tmp)
            if any(r.level == "FAIL" and r.code == code for r in res):
                out.append(("PASS", "SELFTEST_CAUGHT", "%s -> %s" % (name, code)))
            else:
                out.append(("FAIL", "SELFTEST_MISSED", "%s: expected FAIL %s, got %s" % (
                    name, code, sorted({r.code for r in res if r.level != "PASS"}) or "nothing")))
        # no --facts / no --attachments must fail closed
        res = check_draft(_CLEAN, cfg, None, tmp)
        ok = any(r.level == "FAIL" and r.code == "GATE_COMPLIANCE_FACT_INVALID" for r in res)
        out.append(("PASS" if ok else "FAIL", "SELFTEST_CAUGHT" if ok else "SELFTEST_MISSED", "compliance word without --facts fails closed"))
        res = check_draft(_CLEAN, cfg, idx, None)
        ok = any(r.level == "FAIL" and r.code == "GATE_ATTACH_UNVERIFIED" for r in res)
        out.append(("PASS" if ok else "FAIL", "SELFTEST_CAUGHT" if ok else "SELFTEST_MISSED", "attachment without --attachments fails closed"))
        # an absence statement passes with an absence fact; a limit quoted as a datum and the name of a document are not claims
        for name, sentence in (("absence statement with a verified absence fact", "No third-party test report is available [fact:ABS-1]."),
                               ("limit quoted as a datum", "The legal limit is 100 mg/kg."),
                               ("name of a document", "The declaration of conformity covers lot 4."),
                               ("Italian hedge with no conformity word near it", "I valori ritenuti validi dal cliente sono nel disegno.")):
            res = check_draft(_CLEAN.replace("The drawing is attached.", sentence), cfg, idx, tmp)
            ok = not any(r.level == "FAIL" for r in res)
            out.append(("PASS" if ok else "FAIL", "SELFTEST_CLEAN", "%s: no FAIL" % name))
        # quoted history is ignored; a Bcc is a WARN
        quoted = _CLEAN.replace("Kind regards,", "> We will send it soon [MISSING]\nKind regards,")
        res = check_draft(quoted, cfg, idx, tmp)
        ok = not any(r.level == "FAIL" for r in res)
        out.append(("PASS" if ok else "FAIL", "SELFTEST_CLEAN", "quoted history ('> ...') is ignored by the text checks"))
        res = check_draft(_CLEAN.replace("Cc: colleague@example.com", "Bcc: colleague@example.com"), cfg, idx, tmp)
        ok = any(r.level == "WARN" and r.code == "GATE_BCC" for r in res) and not any(r.level == "FAIL" for r in res)
        out.append(("PASS" if ok else "FAIL", "SELFTEST_CAUGHT" if ok else "SELFTEST_MISSED", "allowed Bcc raises a WARN, not a FAIL"))
        res = check_draft(_CLEAN.replace("Product data", "Preview data").replace("Kind regards,", "Revenue and preview figures are shown below.\nKind regards,"), cfg, idx, tmp)
        ok = not any(r.code == "GATE_VERSION" and r.level == "FAIL" for r in res)
        out.append(("PASS" if ok else "FAIL", "SELFTEST_CLEAN", "words like 'Preview' and 'Revenue' are not version labels"))
        out.extend(_selftest_voice(tmp, today))
    return out


def _selftest_voice(tmp, today):
    """The --voice option: an approved file passes; a language without a block and an edited file fail."""
    import voice_file
    out = []
    f, reg = os.path.join(tmp, "v.md"), os.path.join(tmp, "r.csv")
    with open(f, "wb") as fh:
        fh.write(voice_file._st_text().encode("utf-8"))
    _, head = voice_file.approve(f, reg, "Alex Example", "it", today=today)
    cases = [("voice file approved", "it", lambda b: b, None),
             ("voice language without a block", "de", lambda b: b, "GATE_VOICE_LANG_BLOCK"),
             ("voice file edited after approval", "it", lambda b: b.replace(b"Frasi brevi", b"Frasi lunghe"), "GATE_VOICE_HASH")]
    for name, lang, mutate, code in cases:
        with open(f, "rb") as fh:
            raw = fh.read()
        edited = os.path.join(tmp, "v-edited.md")
        with open(edited, "wb") as fh:
            fh.write(mutate(raw))
        res = check_voice_option(edited, reg, lang, today, expect_head=head)
        if code is None:
            ok = not any(r.level == "FAIL" for r in res)
            out.append(("PASS" if ok else "FAIL", "SELFTEST_CLEAN", name + " passes"))
        else:
            ok = any(r.level == "FAIL" and r.code == code for r in res)
            out.append(("PASS" if ok else "FAIL", "SELFTEST_CAUGHT" if ok else "SELFTEST_MISSED", "%s -> %s" % (name, code)))
    return out


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def _iso_date(text):
    try:
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", text):
            raise ValueError(text)
        return date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError("%r is not an ISO date (YYYY-MM-DD)" % text)


def _non_negative(text):
    try:
        v = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError("%r is not an integer" % text)
    if v < 0:
        raise argparse.ArgumentTypeError("must be >= 0")
    return v


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        prog="draft_gate.py",
        description="Check an outgoing draft: promises, placeholders, banned version words, recipient "
                    "headers (To/Cc/Bcc against deny and allow lists), compliance words that need a "
                    "[fact:ID] pointing at a VERIFIED, unexpired fact, and mentioned attachments that "
                    "must exist. Read-only; never sends anything. "
                    "Exit: 0 pass, 1 FAIL (or WARN with --strict), 2 usage/IO/config error.")
    ap.add_argument("draft", nargs="?", help="draft text file (UTF-8)")
    ap.add_argument("--config", help="gate.yaml (restricted YAML, see miniyaml.py); built-in defaults otherwise")
    ap.add_argument("--facts", help="facts.csv used to resolve [fact:ID] references")
    ap.add_argument("--attachments", help="directory that must contain every attachment named in the draft")
    ap.add_argument("--today", type=_iso_date, help="reference date for fact expiry (default: today)")
    ap.add_argument("--max-age", type=_non_negative, default=facts_check.DEFAULT_MAX_AGE, help="fact validity in days (default 90)")
    ap.add_argument("--volatile-age", type=_non_negative, default=facts_check.DEFAULT_VOLATILE_AGE, help="validity of volatile facts in days (default 60)")
    ap.add_argument("--strict", action="store_true", help="treat WARN as FAIL")
    ap.add_argument("--voice", help="outbound-voice.md of the company: the draft is refused unless the file is approved "
                                    "for the draft's language (needs --voice-register and --voice-lang)")
    ap.add_argument("--voice-register", help="approval register of the voice file")
    ap.add_argument("--voice-lang", help="language of the draft, for example it; never guessed, no fallback")
    vg = ap.add_mutually_exclusive_group()
    vg.add_argument("--voice-head", help="head of the approval register that the person recorded outside the repository")
    vg.add_argument("--voice-head-file", help="file whose last line ends with that head")
    ap.add_argument("--voice-allow-unchecked-head", action="store_true", help="WARN instead of FAIL when no head is given")
    ap.add_argument("--voice-denylist", help="file with one private term per line, for the voice file body filter")
    ap.add_argument("--selftest", action="store_true", help="plant defects and check each is caught")
    args = ap.parse_args(argv)

    if args.selftest:
        res = run_selftest()
        for level, code, msg in res:
            print("%s %s %s" % (level, code, msg))
        ok = all(r[0] == "PASS" for r in res)
        print("%s GATE_SELFTEST %d checks" % ("PASS" if ok else "FAIL", len(res)))
        return 0 if ok else 1
    if not args.draft:
        ap.print_usage(sys.stderr)
        print("error: give DRAFT.txt or --selftest", file=sys.stderr)
        return 2

    user_cfg = None
    if args.config:
        try:
            user_cfg = miniyaml.load(args.config)
        except miniyaml.MiniYamlError as exc:
            print("config error in %s: %s" % (args.config, exc), file=sys.stderr)
            return 2
        except (OSError, UnicodeDecodeError) as exc:
            print("cannot read %s: %s" % (args.config, exc), file=sys.stderr)
            return 2
    try:
        cfg, notes = build_config(user_cfg)
    except ValueError as exc:
        print("config error: %s" % exc, file=sys.stderr)
        return 2
    try:
        with open(args.draft, "r", encoding="utf-8-sig", newline="") as fh:
            text = fh.read()
    except (OSError, UnicodeDecodeError) as exc:
        print("cannot read %s: %s" % (args.draft, exc), file=sys.stderr)
        return 2
    today = args.today or date.today()
    results = list(notes)
    facts_index = None
    if args.facts:
        try:
            ftext = facts_check.load_facts_file(args.facts)
        except (OSError, UnicodeDecodeError) as exc:
            print("cannot read %s: %s" % (args.facts, exc), file=sys.stderr)
            return 2
        fres, facts_index = facts_check.analyze_text(ftext, today, args.max_age, args.volatile_age)
        file_level = [r for r in fres if r.level == "FAIL" and r.code in ("FACTS_HEADER", "FACTS_CSV")]
        if file_level:
            results.append(Result("FAIL", "GATE_FACTS_FILE_INVALID", "%s is unusable: %s" % (args.facts, file_level[0].message)))
            facts_index = {}
    attach_dir = args.attachments
    if attach_dir is not None and not os.path.isdir(attach_dir):
        print("attachments directory not found: %s" % attach_dir, file=sys.stderr)
        return 2
    voice_opts = (args.voice_register, args.voice_lang, args.voice_head, args.voice_head_file,
                  args.voice_allow_unchecked_head, args.voice_denylist)
    if args.voice or any(voice_opts):
        if not (args.voice and args.voice_register and args.voice_lang):
            print("error: --voice needs --voice-register and --voice-lang (the language is never guessed)", file=sys.stderr)
            return 2
        try:
            import voice_file
            head = args.voice_head
            if args.voice_head_file:
                head = voice_file._read_head_file(args.voice_head_file)
            deny = voice_file._read_denylist(args.voice_denylist) if args.voice_denylist else ()
            results.extend(check_voice_option(args.voice, args.voice_register, args.voice_lang, today, expect_head=head,
                                              allow_unchecked_head=args.voice_allow_unchecked_head, denylist=deny))
        except (OSError, ValueError) as exc:
            print("cannot use the voice file: %s" % exc, file=sys.stderr)
            return 2
    results.extend(check_draft(text, cfg, facts_index, attach_dir))
    for r in results:
        print("%s %s %s" % (r.level, r.code, r.message))
    n_fail = sum(1 for r in results if r.level == "FAIL")
    n_warn = sum(1 for r in results if r.level == "WARN")
    failed = n_fail > 0 or (args.strict and n_warn > 0)
    print("%s GATE_SUMMARY %d FAIL, %d WARN - %s" % (
        "FAIL" if failed else "PASS", n_fail, n_warn, "draft is NOT ready" if failed else "no known failure pattern found"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
