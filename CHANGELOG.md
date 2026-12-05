# Novità

Le modifiche che cambiano l'installazione o l'uso vanno annotate qui e nella [guida](docs/GUIDA.md).

## 0.3.0 (05/12/2026)

**Dai primi tester**
- A fine descrizione, se le schede sono fuori dall'archivio della ricerca (o si sta guardando quello dimostrativo), la fascia lo dice e offre «Usa … come archivio»; la domanda iniziale spiega cosa fa «Annulla».
- Il piede della pagina dice dove vanno le foto: con l'elaborazione remota, un altro servizio o l'Ollama di un altro PC non c'è più scritto «nessuna foto lascia la macchina».
- Prompt v5.3: senza nomi di cartelle (elaborazione remota o nessun indizio) il prompt lo dice e vieta la fonte «(dalla cartella)», e «Le cartelle citano…» viene tolto; niente più nomi propri di luoghi indovinati dalla somiglianza (solo se leggibili, dal GPS, dalle cartelle o luoghi famosissimi); il modello riceve il formato vero della foto (orizzontale/verticale). Sulle 23 foto di esempio senza cartelle: citazioni di cartelle da 15 a 0. Le schede v5.2 si aggiornano con «Aggiorna le schede».
- Prompt v5.4: niente ripetizione dei dati EXIF (fotocamera, obiettivo, focale, tempi: sono già nel piè di pagina e con obiettivi manuali possono essere sbagliati); il tipo di luce solo se si riconosce, e Luna, Sole e stelle sono luce naturale.
- Pagina: su schermi larghi, con la scheda aperta a destra, la griglia si stringe accanto invece di finirci sotto.
- Archivio dimostrativo più ricco: 17 foto (10 nuove da ctrlalt.museum e dall'archivio di comPVter: sale del museo, oscilloscopio, insegna; Sol Terminal Computer e vetrina anni '70 e '80 fotografati in visita al M'useum MMN di Trezzo sull'Adda; Famicom Disk System, IBM 5114, LEGO Dacta), schede rifatte con il prompt v5.5.
- Prompt v5.5: ciò che non è determinabile non ha fonte («non determinabile», mai «non determinabile (dalla cartella)»), anche come correzione automatica della risposta.
- README breve in inglese (`README.en.md`).
- Schede in cartelle nascoste a scelta (`.txt` invece di `_txt`, suggerimento di vRoby): l'installatore lo chiede, `cartella-schede nascosta|visibile` cambia anche dopo rinominando le cartelle; su Windows attributo «nascosto».
- Miniature in WebP e più piccole (griglia 400 px, ~10 KB; scheda 1280 px, ~50 KB): circa un terzo dello spazio di prima; le vecchie JPEG della cache si cancellano da sole.
- `dati.cartella` accetta `~` e variabili d'ambiente; la guida spiega come spostare indice e miniature e cosa fare se la cartella delle foto è stata spostata (la pagina ora lo segnala invece di mostrare un archivio vuoto).
- Avvio su Linux e macOS (idee di vRoby): `avvia-labellula.sh` nella cartella principale; se l'ambiente Python manca lo crea, aggiorna le librerie quando `requirements.txt` cambia (dopo un `git pull`), e un blocco impedisce due avvii contemporanei.
- Avvio (`avvia_labellula.sh` / `.ps1`, segnalazione di vRoby): un'altra installazione di Labellula o un altro programma sulla porta 8765 non vengono più chiusi; si usa la prima porta libera fino alla 8775, e si chiude solo una versione vecchia della stessa cartella, dopo aver verificato che il processo è Labellula.
- Informativa [Labellula e i tuoi dati](docs/PRIVACY.md) (bozza, italiano e inglese), collegata da README, guide e finestra «Elaborazione remota».
- **Profilo «museo»** (idea di Giulio): l'installatore lo chiede, `profilo museo|generale` lo cambia; ogni scheda ha la sezione OGGETTO con la terminologia catalografica (definizione, denominazione, costruttore, materia, tecnica, datazione con il criterio), usata dall'esportazione ICCD PST (OGTD, OGDN, AUTN, MTCM, MTCT, cronologia). Etichetta delle schede «v5.5+museo».
- README e guide: gli standard museali in primo piano, sezione «Per chi è», elenco delle normative ICCD e IPTC di riferimento con i link ufficiali.
- Qualità delle foto (idea di Giulio): nella scheda «Qualità: 12,2 MP (oltre 10 MP), nitida»; nella pagina i filtri **Risoluzione** (fino a 1, 1–3, 3–6, 6–10, oltre 10 MP) e **Nitidezza** (nitide, poco nitide, sfocate o mosse; indicativa).
- L'indice ha una versione: dopo un aggiornamento di Labellula viene ricostruito da solo all'avvio (prima un indice della 0.2 poteva non avere le colonne nuove).
- Codici dei crediti: scadenza automatica dopo 365 giorni (`codici proroga` per allungarla); la finestra mostra «valido fino al …».
- Stato del servizio nella finestra «Elaborazione remota»: ogni GPU (solo il modello della scheda, mai il nome del PC) libera, al lavoro, in pausa con il motivo (PC in uso, GPU calda, fuori orario) o spenta, foto in coda e attesa stimata. Relay: `GET /v1/servizio` pubblico, `POST /lavoratore/stato`.
- **💬 Suggerimenti** in fondo alla pagina: idee ed errori arrivano a chi sviluppa Labellula senza account (issue nel repository dei tester, con il codice dei crediti mascherato se chi scrive lo allega). Guida §14.2.
- Lavoratore Windows: l'attività riparte ogni 5 minuti se il lavoratore si è chiuso (anche con Ctrl+C, che Windows non conta come errore).
- Lavoratore Windows senza finestra: parte con `pythonw` e scrive i messaggi in `dati\lavoratore.log` (`--registro`); prima restava aperta una console nera vuota.

**Elaborazione remota**
- Motore «remoto» a crediti: finestra «Elaborazione remota» con codice, crediti rimasti e «Torna a Ollama».
- Servizio sperimentale: i crediti sono un omaggio per chi fa una donazione a ctrlalt.museum con causale «Labellula», al posto dei vantaggi dei pacchetti ConTRoLALTer (5/45/90/150 €, 100 foto per euro con l'importo libero); la conferma va mandata a dino@compvter.it e il codice vale 365 giorni. Spiegato in README, guida (§14.1, italiano e inglese) e nella finestra «Elaborazione remota».
- Relay (`labellula/servizio/relay.py`) e lavoratore (`labellula/servizio/lavoratore.py`): il PC con la GPU si collega al relay, nessuna porta da aprire; GPU al massimo l'80% del tempo, pausa sopra gli 80 °C, precedenza a chi usa il PC, fasce orarie. Installazione: `tools/lavoratore_windows.ps1`, `tools/servizio/`.
- Motore «openai»: qualsiasi servizio compatibile con l'API OpenAI (vLLM, LM Studio, oai-gateway…).

**Schede**
- Correzione a mano dalla pagina (**Correggi**): le schede corrette non vengono più riscritte da `--aggiorna` e `--rifai`. Si può spiegare un nome di cartella, che finisce in `luoghi_noti`.
- Testo alternativo per l'accessibilità, nella scheda e nell'esportazione CSV.

**Nuovi comandi**
- **Chiedi** (pagina e `chiedi`): domande all'archivio con le foto citate.
- `xmp`: file XMP accanto alle foto; quelli di altri programmi non vengono mai toccati.
- `iccd --scheda F|PST`: bozze di schede ICCD versione 4.00 (F - Fotografia, PST - Patrimonio scientifico e tecnologico) con le sigle e i vocabolari delle normative ufficiali, tutti i campi obbligatori e la colonna DA_COMPLETARE; valori fissi dell'ente in `config.yaml` (sezione `iccd`); formato CSV o testo (`--formato testo`).
- `doppioni`: foto quasi uguali e la più nitida di ogni gruppo.
- `valuta prepara|riepilogo` e `descrivi --cartella-schede`: set di riferimento valutato a mano e confronto tra modelli.

**Server**
- Si chiude da solo 3 minuti dopo la chiusura dell'ultima pagina, se non sta descrivendo foto (`server.chiusura_automatica_minuti`, 0 = sempre acceso; `--resta-acceso`); con l'accesso da telefono e tablet resta acceso. Pulsante «⏻ Chiudi Labellula» in fondo alla pagina.

**Documentazione**
- Guida in inglese (`docs/GUIDE.md`) e guide in PDF in italiano e in inglese (`docs/Labellula-Guida.pdf`, `docs/Labellula-Guide.pdf`, generate con `tools/guida_pdf.py`). Nuove sezioni sulla catalogazione ICCD e sull'elaborazione remota; sezione ICCD nel README.
- Guide in italiano e in inglese aggiornate alla 0.3.0, con il capitolo «Novità della 0.3.0, in breve» in apertura: filtri Risoluzione e Nitidezza, riga «Qualità», stato del servizio e scadenza dei codici, `avvia-labellula.sh`, aggiornamento senza `indicizza`.

**Altro**
- `config.yaml`: un valore scritto su più righe (per esempio `luoghi_noti`) viene sostituito per intero.
- L'indice registra impronta percettiva, nitidezza e schede corrette (serve `indicizza` dopo l'aggiornamento per i doppioni).

## 0.2.1 (27/11/2026)

**Correzioni**
- Un lavoro che non riusciva a partire (per esempio con l'elaborazione remota, ancora in preparazione) restava «in corso» per sempre: «Descrivi foto», «Imposta come archivio» e il cambio di Ollama rispondevano «aspetta la fine del lavoro» fino al riavvio.
- «A lotti» saltava le foto che stanno direttamente nella cartella scelta, quando c'erano anche sottocartelle. Ora sono il primo lotto. Il limite («Prova: solo le prime 20 foto») vale per tutto il lavoro, non per ogni lotto, e con una cartella fuori dall'archivio gli indizi di ogni lotto partono dalla cartella scelta.
- Una ricerca durante l'aggiornamento dell'indice poteva rispondere «Cannot operate on a closed database»: ora l'indice viene sostituito solo quando le ricerche in corso hanno finito.
- L'evidenziazione delle parole cercate non si sposta più con testi che hanno accenti staccati (NFD), legature o emoji.
- Le cartelle nascoste (che iniziano con un punto, come `.thumbnails`) non vengono più esplorate cercando le foto.
- Luoghi: «Munich» diventa «Monaco di Baviera», per non confonderlo con il Principato di Monaco.

**Sicurezza**
- Dalla rete di casa (telefono, tablet) si cerca e si guarda; le impostazioni si cambiano solo dal computer con Labellula. In particolare non si possono più cambiare l'Ollama a cui vanno le foto (né provarne uno), l'archivio, la lingua e la rete.
- Dalla rete si sfogliano e si descrivono solo le cartelle dell'archivio, non tutto il disco.
- Gli errori inattesi mostrati ai dispositivi della rete non contengono più percorsi interni.

**Schede**
- Il piè della scheda riporta la cartella relativa all'archivio (`Cartella: 2024/2024-02-04 gara karate Torino`) invece del percorso completo del disco: niente nome utente o lettera dell'unità nelle schede condivise o esportate. Le schede già scritte restano valide.

## 0.2.0 (26/11/2026)

**Installazione**
- `LEGGIMI - COME INSTALLARE.txt` nella cartella principale: istruzioni in testo semplice per chi riceve lo ZIP senza passare da GitHub.
- Linux: se mancano il modulo `venv` di Python o `curl`, l'installatore dice il comando esatto per installarli.
- Windows: si installa con un doppio clic su `Installa-Windows.cmd`, senza dover sbloccare gli script PowerShell. L'installatore toglie ai file di Labellula il segno «scaricato da internet».
- Se Ollama è installato ma spento (succede subito dopo l'installazione con winget), `modelli` e `prova` lo avviano da soli; la prova di velocità dice cosa sta facendo invece di restare muta.
- «Descrivi foto» su una cartella fuori dall'archivio della ricerca (o mentre si guarda l'archivio dimostrativo): prima di partire Labellula chiede se usarla come archivio, altrimenti le schede nuove non si troverebbero cercando.
- Labellula riscaricata in un'altra cartella: l'icona sul desktop chiude il server della vecchia copia ancora aperto e avvia quello nuovo; pagina e script non restano più nella cache del browser.

**Descrizione**
- Comando `python -m labellula descrivi`, con motore sostituibile (oggi Ollama locale).
- Prompt v5: titolo, fonte di ogni informazione su luogo e data, occasione, aspetti fotografici, dubbi.
- Nomi di cartelle e file letti e verificati con EXIF, GPS ed elenco offline delle località; `luoghi_noti` in `config.yaml`.
- Al modello arriva solo una copia ridotta senza EXIF e GPS.

- Prompt v5.2: stagione e momento della giornata dalla data EXIF, data e ora esatte, tipo di luogo invece di "non determinabile", `luoghi_noti`. Le schede riportano la versione esatta del prompt.
- `--aggiorna` (solo schede con prompt più vecchio) e `--modello`.

**Pagina web**
- ＋ Descrivi foto: scelta della cartella, conteggio, avanzamento, Ferma, aggiornamento automatico della ricerca, Imposta come archivio.
- Elaborazione remota (in preparazione), Aiuto, loghi di ctrlalt.museum e comPVter.
- Ultime ricerche e ricerche salvate, Foto simili, Stessa cartella, Copia scheda, Solo da verificare, Esporta CSV.
- Versione per telefono e tablet.
- Scelta del modello (modelli Ollama con la visione), modalità Aggiorna e A lotti; stato dal vivo (foto in corso, modello, ultima scheda); modelli usati nel piè di pagina.
- Durante un lavoro il PC non va in sospensione.

**Installazione**
- Installatori `tools/installa.ps1` (Windows) e `tools/installa.sh` (macOS, Linux): controllano l'hardware e scaricano Ollama e i modelli **solo se il computer è adatto**, chiedendo conferma; altrimenti impostano l'elaborazione remota.
- `python -m labellula verifica` (scheda video, RAM, disco, Ollama; verdetto e modello consigliato), `modelli` (scarica solo quelli adatti), `prova` (velocità vera su una foto di esempio). Verdetto visibile nella finestra «Descrivi foto».
- `python -m labellula usa-ollama <indirizzo>`: usa l'Ollama (e la GPU) di un altro computer della rete; `usa-ollama locale` per tornare indietro. Provato sull indirizzo di rete del PC con la RTX 3080 Ti; prova dal Mac da fare.
- `python -m labellula diagnosi [--cartella X]`: un riepilogo da fotografare quando qualcosa non va; lanciato anche dagli installatori. `pillow-heif` installato a parte, così se non si installa non blocca il resto; la pagina avvisa se ci sono HEIC ma il supporto manca.
- **Multilingua**: menu della lingua (italiano, English, Français, Deutsch, Español) per la pagina e per le nuove schede, che vengono scritte nella lingua scelta (categorie comprese). La ricerca per significato funziona anche tra lingue diverse. Traduzioni in `labellula/web/i18n.js` (Aiuto completo in italiano e inglese).
- **Archivio dimostrativo** di ctrlalt.museum (Commodore PET, Commodore 64, ZX Spectrum, Apple IIc) con le schede già pronte: la pagina lo propone quando l'archivio è vuoto.
- **Telefono e tablet**: accesso dalla rete di casa con password (? › Telefono e tablet, oppure `python -m labellula rete attiva`): impronta PBKDF2, cookie di sessione protetto, attesa dopo i tentativi sbagliati, impostazioni modificabili solo dal computer con Labellula; senza password la rete resta chiusa.
- Foto **HEIC/HEIF** (iPhone, molti Android): descrizione, EXIF e GPS, miniature; nella pagina convertite al volo in JPEG. Nuova dipendenza `pillow-heif`; le estensioni HEIC vengono aggiunte anche ai `config.yaml` già esistenti.
- Dopo un aggiornamento il server ancora aperto (versione precedente) viene riconosciuto: la pagina lo dice e il doppio clic sull'icona lo chiude e riapre da solo. Archivio predefinito: la cartella Immagini dell'utente (prima un percorso Windows anche su Mac).
- Pagina: campo «Ollama su:» nella finestra «Descrivi foto», con **Prova** (conferma, versione, modelli; avviso per gli indirizzi su internet) e **Usa** (salva in `config.yaml`).
- Guida: installazione passo passo per chi non usa GitHub (Windows, macOS, Linux) e GPU condivisa in rete.
- Modello più piccolo `qwen3-vl:4b-instruct` per le schede da 6–11 GB e i Mac Apple Silicon da 8 GB.
- `requirements.txt`; avvio con doppio clic su Windows (`tools/avvia_labellula.ps1`) e su macOS/Linux (`tools/avvia_labellula.sh`).
- Primo avvio automatico: `config.yaml` e indice creati da soli.

## 0.1.0 (23/11/2026)
- Prima versione della descrizione (prompt v4) e del registro delle identità per il modulo volti.
- Nuovo ID dei volti e registro delle identità.
- Ricerca per parole (SQLite FTS5) e per significato (bge-m3), interfaccia web HTML5.
