# eu-compliance-skills: skill per agenti AI sulle pratiche di conformità UE

Skill per agenti (`SKILL.md`) e piccoli script Python per un agente AI che lavora su pratiche di conformità UE: imballaggi (PPWR), due diligence sulla deforestazione (EUDR), marchio sugli imballaggi in legno (ISPM 15 / FITOK), EPR italiano degli imballaggi e contributo CONAI, AI Act dell'UE. Si installano in Claude Code e si possono copiare in altri agenti che leggono i file `SKILL.md`. Non è consulenza legale.

Le skill danno all'agente un metodo: ogni fatto ha una fonte, le affermazioni scadono, le bozze vengono controllate prima che qualcuno le dichiari pronte e ciò che esce dall'azienda lo rilascia una persona.

[English](README.md) | [Installazione](#installazione) | [Che cosa contiene](#che-cosa-contiene) | [Domande frequenti](#domande-frequenti) | [Limiti](docs/LIMITS.md)

Versione 0.1.0. Vedi il [changelog](CHANGELOG.md) (in inglese).

## A che cosa serve e a chi

Serve alle aziende manifatturiere e alle imprese del settore primario, in Italia e nell'UE, che usano già un agente AI (Claude Code o strumenti simili) per le pratiche di conformità. In azienda c'è una persona che segue la pratica e firma. Il repository dà all'agente di quella persona un modo di lavorare fisso, perché gli errori già noti si intercettino più facilmente.

Lavori tipici:

- rispondere al questionario di un cliente su un prodotto
- chiedere dichiarazioni e prove ai fornitori
- aprire il fascicolo tecnico di una famiglia di prodotti
- tenere registri, fascicoli degli interlocutori e un elenco delle cose aperte
- controllare una bozza prima che esca dall'azienda
- trovare dove leggere in un regolamento, e che cosa chiedersi prima di concludere

## Che cosa contiene

| Plugin | Argomento | Dove rimanda la guida | Che cosa riceve l'agente |
|---|---|---|---|
| `core` | il metodo, per qualunque argomento | nessun atto specifico | undici skill: stati dei fatti, lettura della fonte, controllo delle bozze, rilascio da parte di una persona, registri a sole aggiunte, testi bloccati, fascicoli degli interlocutori, cose aperte, profilo aziendale, che cosa chiedere e a chi, fascicoli tecnici per famiglia di prodotti |
| `ppwr` | imballaggi | Regolamento (UE) 2025/40 | rimandi agli articoli, domande per l'operatore, liste delle prove |
| `eudr` | due diligence sulla deforestazione | Regolamento (UE) 2023/1115 | rimandi ad articoli e allegati, domande per l'operatore, liste delle prove |
| `ispm15-fitok` | marchio sugli imballaggi in legno | ISPM 15, Regolamento (UE) 2016/2031, Regolamento di esecuzione (UE) 2019/2072, regime italiano FITOK | rimandi, domande per l'operatore, liste delle prove |
| `epr-conai` | EPR italiano degli imballaggi e contributo CONAI | D.Lgs. 152/2006, pagine CONAI, articoli PPWR sul registro dei produttori | rimandi, domande per l'operatore, liste delle prove |
| `ai-act` | un'azienda che usa strumenti di AI | Regolamento (UE) 2024/1689 e le disposizioni italiane collegate | rimandi, domande per l'operatore, liste delle prove |

Gli script in `core/scripts/` richiedono Python 3.9 o successivo e la sola libreria standard. Controllano i fatti e le loro scadenze, controllano le bozze, tengono registri con catena di hash, bloccano i testi fissi, creano i fascicoli, controllano l'elenco delle cose aperte e il profilo aziendale, convertono un export CSV, compilano modelli HTML e bloccano le chiamate a strumenti che sembrano invii.

## Che cosa non è

- Non è consulenza legale e non sostituisce un avvocato, un consulente o l'autorità competente.
- La versione 0.1 non contiene conclusioni legali datate: niente date di applicazione, soglie o sanzioni, e nessun giudizio sul fatto che un regime riguardi il vostro prodotto. Le guide dicono dove leggere, che cosa chiedere e quali prove raccogliere. Le risposte stanno nel testo ufficiale, letto da una persona.
- Non decide l'ambito di applicazione al posto vostro. Una guida non scrive mai "questo vi riguarda" né "questo non vi riguarda".
- Non vi dice se l'AI Act dell'UE riguarda la vostra azienda. Un'azienda che usa un agente AI per le sue pratiche può avere obblighi propri in base al [Regolamento (UE) 2024/1689](https://eur-lex.europa.eu/eli/reg/2024/1689/oj/ita), che nel frattempo è stato [modificato](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/ita). La guida `ai-act` dice dove leggere, che cosa chiedere e che cosa registrare. Se ci sono obblighi, e quali, lo legge l'azienda nel testo ufficiale e lo conferma un legale.
- Non invia, non firma e non dichiara nulla. Tutto quello che non sa fare è elencato in [docs/LIMITS.md](docs/LIMITS.md) (in inglese).

## Nessuna garanzia, e chi controlla

È materiale gratuito, dato così com'è. Testi e codice sono stati scritti con un agente AI. Gli autori non garantiscono che sia corretto, completo, aggiornato o adatto al vostro caso. I rimandi sono stati raccolti da un agente AI e nessuna persona li ha verificati. Prima di farvi affidamento, una persona della vostra azienda legge il testo ufficiale e decide. Nei limiti consentiti dalla legge, gli autori non rispondono dei danni derivanti dall'uso di questo repository. Restano ferme la responsabilità per dolo o colpa grave e ogni altra responsabilità che la legge non permette di escludere.

## Installazione

### Claude Code

Dentro una sessione di Claude Code:

```
/plugin marketplace add silvestripallets/eu-compliance-skills
/plugin install core@eu-compliance-skills
```

Oppure da terminale:

```
claude plugin marketplace add silvestripallets/eu-compliance-skills
claude plugin install core@eu-compliance-skills
```

Quando serve, aggiungete una guida di regime: `ppwr`, `eudr`, `ispm15-fitok`, `epr-conai` oppure `ai-act`, per esempio `/plugin install ppwr@eu-compliance-skills`.

Le skill richiamano gli script con il percorso `core/scripts/...`. Clonate il repository, oppure copiate `core/scripts/` nel vostro progetto, così i comandi funzionano. Per l'hook serve un passaggio in più: [hooks/README.md](hooks/README.md).

### Codex e altri agenti, con la CLI `skills`

[`skills`](https://github.com/vercel-labs/skills) è uno strumento a riga di comando di terzi che richiede Node.js; non fa parte di questo repository. Il primo comando elenca le skill che trova qui. Il secondo le copia tutte per Codex in `.agents/skills/` nella cartella corrente e scrive `skills-lock.json`:

```
npx skills add silvestripallets/eu-compliance-skills --list
npx skills add silvestripallets/eu-compliance-skills --skill "*" --agent codex --copy --yes
```

Copia le skill, non gli script. Clonate il repository o copiate anche `core/scripts/`.

La CLI invia dati di utilizzo anonimi. Il suo README dice che `DISABLE_TELEMETRY=1` o `DO_NOT_TRACK=1` li disattiva.

### Altri agenti, a mano

Copiate le cartelle di `core/skills/` nella cartella delle skill del vostro agente, mantenendo i nomi, e copiate `core/scripts/` accanto al progetto. Se l'agente non carica le skill da solo, aggiungete un rimando nel vostro `AGENTS.md` (o nel file equivalente dello strumento):

```
Method skills are in core/skills/<name>/SKILL.md. Before drafting, reporting or declaring anything,
read fact-states, source-first, draft-gate and human-release. Run the scripts named in each skill.
```

L'`AGENTS.md` di questo repository serve a chi lavora sul repository, non al vostro progetto. Altri dettagli e note per Windows e Linux: [docs/INSTALL.md](docs/INSTALL.md).

## Avvio rapido

Python 3.9 o successivo, solo libreria standard. Dalla radice del repository:

```
python core/scripts/facts_check.py examples/synthetic/facts.sample.csv --today 2026-12-12
python core/scripts/draft_gate.py examples/synthetic/draft.good.txt --config examples/synthetic/gate.yaml --facts examples/synthetic/facts.sample.csv --today 2026-12-12
python core/scripts/draft_gate.py examples/synthetic/draft.bad.txt --config examples/synthetic/gate.yaml --facts examples/synthetic/facts.sample.csv --attachments examples/synthetic --today 2026-12-12
```

I primi due terminano con codice 0. Il terzo elenca 22 errori, chiude con una riga di riepilogo e termina con codice 1, come deve fare una bozza sbagliata. Ogni script ha `--help` e `--selftest`; l'autotest inserisce difetti di proposito e termina con 0 solo se li individua tutti.

Senza `--today` gli script usano la data di oggi e i fatti dell'esempio scadranno nel 2027.

### Sul vostro fascicolo

I comandi qui sopra girano su dati fittizi. Per il vostro fascicolo avviate l'agente nel vostro progetto e chiedetegli di eseguire la skill `profile-intake`. Prima chiede che cosa è arrivato sulla vostra scrivania (la richiesta di un cliente, una lettera di un'autorità, un vostro audit), poi sette domande brevi, e scrive `profile.yaml`, che `profile_check.py` controlla. Le skill non inviano, non firmano e non pubblicano nulla.

Le skill non si riscrivono da sole. Se correggete l'agente, può preparare una nota per il modulo «Skill feedback», e una persona decide se aprirla. Vedi [core/skills/README.md](core/skills/README.md).

## Gli errori che cerca di intercettare

I primi tre esempi usano i dati fittizi di `examples/synthetic/`. Gli ultimi due usano il nome di uno strumento e un registro temporaneo, indicati qui sotto. Le date sono fissate con `--today`, così il risultato è lo stesso quando lo rieseguite. I messaggi degli script sono in inglese.

### Affermazioni senza fonte

Una bozza scrive che il pallet è "in conformità con la norma" e cita un fatto che è solo un'ipotesi. Il controllo la respinge, perché una parola di conformità si regge solo su un fatto VERIFIED. Il comando è il terzo dell'Avvio rapido (`draft.bad.txt`):

```
FAIL GATE_COMPLIANCE_NO_FACT line 11: compliance word 'compliant' without a following [fact:ID] in the same sentence
FAIL GATE_COMPLIANCE_FACT_INVALID line 14: compliance word 'in conformity' is cited with unusable fact(s): [fact:ACME-003-TREAT] fact is INFERRED, not VERIFIED
```

### Date superate

Un fatto controllato a novembre è ancora nel fascicolo a marzo. I fatti verificati scadono (90 giorni, 60 se volatili):

```
python core/scripts/facts_check.py examples/synthetic/facts.sample.csv --today 2027-03-01
FAIL FACTS_EXPIRED line 2 (ACME-001-MAT): verified 101 days ago, limit is 90 days (expired 2027-02-19)
```

### Promesse al posto del lavoro

"La dichiarazione è in preparazione e ve la invieremo appena possibile" non dice nulla al cliente. Lo stesso controllo la segnala, in inglese e in italiano, e chiede il documento oppure l'indicazione concreta di ciò che manca:

```
FAIL GATE_PROMISE line 16: promise/waiting phrase 'in preparation' - produce the document or say concretely what is missing
FAIL GATE_PROMISE line 17: promise/waiting phrase 'vi invieremo' - produce the document or say concretely what is missing
```

### Invii non voluti

Un hook per Claude Code blocca gli strumenti che inviano o pubblicano e lascia passare quelli che creano bozze. È una rete di sicurezza, non una barriera ([hooks/README.md](hooks/README.md) spiega dove perde):

```
python core/scripts/block_send_hook.py --check mcp__mail__send_draft
FAIL BLOCK tool name 'mcp__mail__send_draft' looks like a send ((^|_)send(?!er|_as(_|$)))
```

### Storico sovrascritto

I registri sono file CSV con una catena di hash, e le correzioni sono righe nuove. Create un registro, aggiungete una seconda riga, modificate a mano la prima, poi controllate:

```
python core/scripts/register_append.py comms.csv --header "date,actor,action" --values "2026-12-01,alex,draft saved"
python core/scripts/register_append.py comms.csv --values "2026-12-02,alex,sent by jane"
python core/scripts/register_check.py comms.csv
FAIL HASH row 1: row_hash does not match the row content (row was edited)
```

L'ultima riga è ciò che il controllo stampa dopo la modifica. Prima della modifica stampa `PASS CHAIN 2 rows` e l'hash di testa.

## Quattro livelli d'uso

| Livello | Che cosa fate | Che cosa ottenete |
|---|---|---|
| 0 Lettura | Installate le skill. L'agente le legge. | Un metodo migliore sulla carta. Nulla è imposto. |
| 1 Controllo | Eseguite gli script a fine lavoro e incollate l'output nel rapporto. | Difetti noti intercettati prima dell'invio. |
| 2 Adattamento | Compilate il vostro `profile.yaml`, scegliete o scrivete un preset, convertite l'export del gestionale con l'adattatore CSV, tenete registri, fascicoli e testi bloccati. | Il metodo lavora sui vostri prodotti e sui vostri interlocutori. |
| 3 Applicazione | Collegate l'hook che blocca gli invii, negate gli strumenti capaci di inviare, eseguite test e scansione privacy nella CI. | Controlli che girano fuori dal modello. |

Una SKILL.md suggerisce soltanto. I livelli da 1 a 3 aggiungono controlli che non dipendono dal fatto che l'agente se ne ricordi. Anche al livello 3 l'hook è una rete di sicurezza che un agente autorizzato a modificare le vostre impostazioni può spegnere: la soluzione più sicura è non dare all'agente alcuno strumento capace di inviare.

## Tono delle email in uscita (facoltativo)

Un'azienda può tenere un solo file, `outbound-voice.md`, che dice come scrive le email: registro, lunghezza, come dice di no, aperture e chiusure di ogni lingua. Contiene solo il tono. Le regole dure (promesse, etichette di versione, affermazioni di conformità, chi firma, quale casella si usa, impegni aperti) restano nel livello di rilascio, cioè nel controllo delle bozze, nell'hook e in `profile.yaml`, e prevalgono sul file. Il file non è prova di conformità e non dà a nessuno l'autorità di firmare o dichiarare.

1. Copiate [profile/outbound-voice.template.md](profile/outbound-voice.template.md), compilatelo (al massimo 80 righe, circa venti minuti) e lasciate `status: draft`. Un agente può scriverne una bozza. Non può approvarla.
2. Una persona legge tutto il file, imposta `status: approved`, scrive il proprio nome in `approved_by` e lancia il comando di approvazione da un terminale. Il comando riscrive il file in UTF-8 senza BOM e con fine riga LF, aggiunge una riga a un registro a catena di hash e stampa la testa della catena. Non invia nulla. Conservate quella testa fuori dalla repository: stampatela, oppure mandatevela a mano.
3. Prima che una bozza parta, lanciate il controllo. Senza la testa che avete conservato il controllo fallisce di proposito: una riga aggiunta al registro da chi ha accesso in scrittura non si vede in nessun altro modo.

```
python core/scripts/voice_file.py approve outbound-voice.md --register outbound-voice.register.csv --name "Alex Example" --lang en --head-out ../private-notes/outbound-voice.head.txt
python core/scripts/voice_file.py check examples/synthetic/outbound-voice.md --register examples/synthetic/outbound-voice.register.csv --lang en --head-file examples/synthetic/outbound-voice.head.txt --today 2026-12-14
python core/scripts/draft_gate.py DRAFT.txt --voice outbound-voice.md --voice-register outbound-voice.register.csv --voice-lang en --voice-head-file ../private-notes/outbound-voice.head.txt
```

Ogni lingua ha il suo blocco e la sua riga di approvazione. Una bozza in una lingua senza blocco approvato viene rifiutata: nessun ripiego, nessuna traduzione automatica, e la lingua non si deduce mai dal testo. Un'approvazione dura al massimo 90 giorni. Il controllo rifiuta anche un file con la prima riga cambiata, con BOM o CRLF, con più di 80 righe, o che nel corpo contiene un indirizzo, un nome in ruolo di firma, un elenco di frasi vietate, il nome di un cliente, un prezzo, un codice o una quantità con unità, un percorso di rete o dati personali. Sono schemi di testo, non comprensione.

Leggete [docs/LIMITS.md](docs/LIMITS.md) (in inglese) prima di affidarvici. In breve: il controllo legge una bozza di testo. Non impedisce l'invio da Outlook, Gmail o da un gestionale e non controlla gli allegati. Il percorso di questa versione è copiare la bozza approvata nel programma di posta. Gli script non conservano credenziali di posta o di gestionali e non aprono nessuna connessione.

## Caso d'uso: un produttore fittizio di imballaggi in legno

Il caso è inventato. Example Pallets Ltd non esiste e i suoi dati stanno in `examples/synthetic/`. Non è un cliente e non descrive nessuna azienda reale.

Example Pallets Ltd produce pallet, sponde e casse in legno di conifera e compensato, e compra le tavole da quattro fornitori. Un impiegato usa un agente per rispondere al questionario di un cliente e per aprire le pratiche sui regimi degli imballaggi e del legno.

1. L'agente fa le sette domande di avvio e scrive `profile.yaml` (controllato da `profile_check.py`). Che cosa fa l'azienda con ciascun prodotto viene annotato prodotto per prodotto, come fatti, e nessun ruolo giuridico viene deciso per l'azienda nel suo insieme.
2. L'export del gestionale (separato da punto e virgola, colonne in tedesco) passa da `csv_adapter.py` e diventa l'elenco prodotti normalizzato. L'adattatore segnala la colonna che non ha mappato e il prodotto con il paese d'origine vuoto.
3. Per ogni regime l'agente apre la guida, legge il testo ufficiale a cui rimanda e annota ciò che ha letto in `facts.csv` come INFERRED, con link, riferimento e citazione esatta.
4. Il cliente chiede se il pallet ACME-001 rispetta una specifica. Una persona apre la fonte, legge la clausola e segna quel fatto come VERIFIED con il proprio nome.
5. L'agente prepara la risposta. Il controllo la lascia passare solo perché ogni affermazione cita un fatto VERIFIED. Il paese d'origine manca, quindi la bozza dice che cosa manca e chi può fornirlo.
6. Una persona legge la bozza e la invia. L'agente non invia mai.

## Validazione

I test e gli autotest di ogni script girano in CI su Linux e Windows con Python 3.9 e 3.13. Ogni controllo ha test che devono fallire davanti a un difetto inserito apposta. Un lavoro settimanale riesegue il controllo dei fatti sulle tabelle dei riferimenti dei plugin e verifica che i link rispondano ancora.

Queste esecuzioni documentano il comportamento su casi sintetici. Non dimostrano che la vostra pratica sia corretta: serve una verifica vostra, sul testo ufficiale, fatta da una persona. Non esistono ancora una revisione legale indipendente né una valutazione di terzi. Che cosa è provato, che cosa no e come aggiungere un caso: [docs/VALIDATION.md](docs/VALIDATION.md) (in inglese).

## Stato e prossimi passi

La versione 0.1.0 è solo metodo: undici skill di base, cinque guide di regime con rimandi agli articoli (tutti INFERRED, nessuno verificato da una persona), un preset per i pallet in legno, il questionario del profilo, un adattatore CSV, modelli HTML stampabili per rapporti e richieste (`templates/`) e gli script.

- v0.2: un pilota con aziende esterne e una nota di affermazioni verificate prima di pubblicare qualsiasi calendario con date. Una data, una soglia o una conclusione sull'ambito entra nel repository solo come fatto VERIFIED con il nome di una persona.
- Più avanti: un server MCP o un'API, solo se c'è una richiesta reale. La 0.1 non ne ha.

## Domande frequenti

### Che cos'è una skill per agenti?

Una cartella con un file `SKILL.md`: istruzioni che un agente AI carica quando un lavoro corrisponde alla descrizione in cima al file. Qui le cartelle stanno in `core/skills/` e `plugins/*/skills/`, e gli script che richiamano in `core/scripts/`.

### È consulenza legale?

No. È un metodo con un elenco di punti da leggere. Alle domande giuridiche rispondono un avvocato, un consulente o l'autorità.

### Mi dice se PPWR o EUDR si applicano al mio prodotto?

No. Le guide elencano gli articoli da leggere, le domande a cui rispondere e le prove da raccogliere. Una persona legge il testo ufficiale e trae la conclusione.

### Qualcuno ha verificato i rimandi agli articoli?

Nessuna persona. Ogni riga dei file `sources.csv` è INFERRED: un agente ha letto la pagina e ha annotato dove guardare.

### L'agente può inviare o depositare qualcosa al posto mio?

Le skill e gli script non inviano, non firmano e non depositano nulla. Il vostro agente può avere altri strumenti che lo fanno. L'hook per Claude Code blocca le chiamate che sembrano invii, e [hooks/README.md](hooks/README.md) dice che cosa gli sfugge.

### Con quali agenti funziona?

Claude Code lo installa come plugin. Gli altri agenti che leggono i file `SKILL.md` possono usare copie delle cartelle delle skill. L'hook è scritto per Claude Code. I test eseguono gli script; nessun test misura se un dato agente segue le skill.

### Quali paesi e lingue copre?

È scritto per aziende in Italia e nell'UE, e i soli rimandi nazionali sono italiani. Le skill sono in inglese. Il controllo delle bozze cerca formule in inglese, italiano, tedesco e francese, con le lacune elencate in [docs/LIMITS.md](docs/LIMITS.md).

### I miei dati escono dal computer?

Gli script non aprono nessuna connessione. L'agente che usate, e il fornitore del suo modello, trattano ciò che l'agente legge secondo le loro condizioni; queste skill non le cambiano.

### Quanto costa?

Nulla. Il codice è sotto Apache-2.0 e i contenuti sotto CC-BY-4.0. L'agente e il suo modello possono avere un loro prezzo.

### Come si cita?

Usate [CITATION.cff](CITATION.cff), oppure il pulsante "Cite this repository" che GitHub mostra per quel file.

## Segnalare una fonte sbagliata o superata

Un rimando che non corrisponde più al testo ufficiale è la segnalazione più utile che possiate aprire. Usate il modulo "Wrong or stale source" su https://github.com/silvestripallets/eu-compliance-skills/issues/new/choose e indicate il file, l'affermazione, il link alla fonte primaria, che cosa dice davvero il testo e la data in cui l'avete letto. Per dati privati trapelati o per un difetto di uno script o dell'hook seguite [SECURITY.md](SECURITY.md).

## Contribuire e licenze

Vedere [CONTRIBUTING.md](CONTRIBUTING.md) e [AGENTS.md](AGENTS.md) (in inglese). Il codice è sotto Apache-2.0 ([LICENSE](LICENSE)); i contenuti sotto CC-BY-4.0 ([LICENSE-CONTENT](LICENSE-CONTENT)); [LICENSES.md](LICENSES.md) indica quale percorso ricade in quale licenza. I testi normativi UE e italiani sono richiamati con link, mai copiati.
