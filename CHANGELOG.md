# Novità

Le modifiche che cambiano l'installazione o l'uso vanno annotate qui e nella [guida](docs/GUIDA.md).

## 0.4.4 (15/12/2026)

- **Aggiornare senza perdere niente**: chi scarica lo ZIP si ritrovava una cartella nuova senza albero di famiglia, volti e impostazioni. Ora l'installatore cerca la versione precedente e propone di recuperarli (la cartella vecchia viene solo letta). A mano: `python -m labellula.recupero --da CARTELLA`.

## 0.4.3 (15/12/2026)

- **Mac con macOS 14 (Sonoma) o precedenti e processore Intel**: l'installazione restava ferma su «Building wheel for opencv-python-headless», perché l'ultima OpenCV è pronta solo per i sistemi più nuovi e pip provava a compilarla. Ora si scelgono sempre le librerie già pronte.

## 0.4.2 (15/12/2026)

- **Interrompi subito**: «Ferma» apre una finestra con due scelte: finire la foto in corso, oppure interrompere subito perdendo solo quella foto. Prima, se il servizio remoto non rispondeva, bisognava aspettare fino a 15 minuti.
- **Icona sul desktop del Mac**: se l'installazione si era interrotta prima dell'ultimo passo l'icona mancava. Ora la crea anche il primo avvio; a mano: `sh tools/crea_icona_mac.sh`.

## 0.4.1 (15/12/2026)

- **Mac Intel con Python 3.14**: l'installazione si fermava con «No matching distribution found for onnxruntime», perché quella libreria non esiste per questa combinazione. Ora si salta: funziona tutto tranne i SOGGETTI riconosciuti dal processore. Se sul Mac c'è anche Python 3.13, 3.12 o 3.11 l'installatore usa quello, e ci sono anche i soggetti.
- **Senza scheda video non serve nessun codice**: sui computer non adatti il motore predefinito è ora il **processore** (prima era l'elaborazione remota, che senza codice si fermava). «＋ Descrivi foto» scrive data, luogo, occasione, soggetti e numero di persone; titolo e descrizione restano a Ollama o all'elaborazione remota, facoltativa. Chi aveva installato la 0.4.0 senza codice passa al processore da solo.
- L'installatore mostra l'avanzamento mentre scarica le librerie: prima sembrava bloccato.

## 0.4.0 (14/12/2026)

**Dalle prove di Luca Salviati** (0.3.1 su Mac M2 Pro 16 GB, Quadro RTX 4000 8 GB, mini PC senza GPU ed elaborazione remota; risultati nella guida §1 «Prove su altri computer»)
- Elaborazione remota: ogni foto ha un identificativo di richiesta. Se la rete cade o va in timeout la richiesta si ripete (fino a 4 volte) e il servizio restituisce lo stesso lavoro: la scheda non va persa e il credito non viene scalato due volte. Il relay tiene aperta la richiesta 60 s invece di 100, ben sotto i 120 s dei clienti 0.3.
- Prompt: la data di oggi, così le foto recenti non vengono più segnalate in DUBBI come «data futura» o «orologio sbagliato».
- Indizi dalle cartelle: le cartelle di marche e dispositivi (`Canon`, `Nikon`, `Apple`, `Pixel`, `DJI`, `Drone`, `Telefono`, `Screenshots`…) non sono più luoghi né occasioni: `Canon` non diventa il comune francese di Canon. Con il GPS e una cartella che non è un luogo, il luogo si scrive «(dal GPS)». Elenco unico delle cartelle generiche in `indizi.py`, usato anche dal processore.
- I nomi dei file esportati da Apple Foto (`29F7566D-FB49-4892-…_1_102_o.jpeg`) e i codici esadecimali non vengono più passati al modello come nomi descrittivi.
- `prova` misura la velocità su tre foto diverse da quella del riscaldamento: con la stessa foto Ollama riusava la risposta precedente e il tempo risultava circa la metà di quello vero (Mac M2 Pro: 22 s nella prova, 43 s sulle foto vere).
- Ollama: prima della prima foto il modello viene caricato in memoria con un tempo massimo di 30 minuti, e se una descrizione va in timeout perché il modello era sparito dalla memoria si ricarica e si riprova. Su un PC senza scheda video la prima foto dopo `ollama stop` superava i 600 s.
- Verifica: le schede NVIDIA da 8 GB con almeno 16 GB di RAM ora usano il modello pieno `qwen3-vl:8b-instruct` (Quadro RTX 4000 8 GB: 28 foto su 28, 27 s a foto, 7,66 GB su 8).
- Installatore Windows: le librerie vanno in un ambiente separato `.venv`, come su macOS e Linux; l'avvio usa `.venv` se c'è, altrimenti il Python del PC (installazioni precedenti).
- Foto termiche (drone DJI `_T`, termocamere FLIR, HIKMICRO…): il modello sa che è un'immagine termica, anche in scala di grigi, e la qualità dice «immagine termica» invece di «sfocata o mossa».
- Niente più `ResourceWarning` di reverse_geocoder con Python 3.14. Guida: i paesi sotto i 1.000 abitanti si spiegano in `luoghi_noti`.

- **Scheda a due mani (prompt v6)**: il processore (`python -m labellula.processore`, nessuna scheda video) scrive LUOGO E PERIODO, OCCASIONE, PERSONE (volti riconoscibili contati con YuNet), ASPETTI FOTOGRAFICI e il piè di pagina tecnico; il modello solo TITOLO, DESCRIZIONE, TESTI VISIBILI, CATEGORIA, PAROLE CHIAVE, OGGETTO e DUBBI. Ognuno crea la scheda se manca, compila la sua parte e salta la foto se c'è già; blocco `.lock` per scheda. Ogni parte si firma con la versione di Labellula. Circa 30% di tempo in meno sulla scheda video (sul 3080 Ti da 11 a 8 s per foto). Schede v3–v5 compatibili; `prompt: "v5"` ora vale v6, `"v5.5"` per la scheda tutta del modello. Guida §7.
- **Conversione delle schede vecchie** (`python -m labellula.processore --converti --copia CARTELLA`, anche `--prova`): le schede v3–v5 passano allo standard v6 senza rifare le descrizioni; la vecchia PERSONE va in fondo alla DESCRIZIONE; riga «Convertita:» nel piè di pagina; copia delle schede com'erano. OCCASIONE salta le cartelle generiche («iPhone», «Download»…); analisi del processore a2.
- **SOGGETTI** (analisi a3): il processore riconosce in locale cosa c'è nella foto con SigLIP (ONNX, solo processore, 210 MB scaricati una volta con verifica sha256). Uno smistatore di circa 30 classi decide quali pacchetti di specializzazione aprire: razze di cani e gatti, fiori, alberi, uccelli, insetti, marche e modelli di auto e moto, mezzi da lavoro, computer d'epoca, calcolatrici e macchine da scrivere e da ufficio. Nome scritto solo se prevale, «probabile» se incerto, sempre «probabile» per computer, macchine da ufficio, auto e moto. Sezione SOGGETTI/SUBJECTS nella scheda, cercabile con le parole chiave; vettori delle foto conservati in `vettori-soggetti.sqlite` (`--vettori`); si spengono con `soggetti.attivi: false` o `--senza-soggetti`. Nuove librerie: `onnxruntime`, `tokenizers`. Guida §7.
- **Filtro «Strumento»** (idea di Dino): le foto raggruppate per ciò che le ha scattate, dai dati EXIF, con un'icona per tipo: 📱 telefoni e tablet, 📷 fotocamere, 🔭 telescopi, 🚁 droni, 🎥 action cam, 🖨️ scanner, 🌡️ termocamere. Menu a tendina accanto a «Persona», con un modello preciso o tutto un tipo (anche nell'indirizzo `#strumento=`); nella scheda la riga «Strumento» porta a tutte le foto di quello strumento. Nomi ripuliti («NIKON CORPORATION NIKON D750» → «Nikon D750», niente caratteri nulli dei telefoni Xiaomi). L'indice passa alla versione 5 e si ricostruisce da solo al primo avvio.
- **Ordine dei risultati** (menu accanto ai filtri, anche nell'indirizzo `#ordine=`): più pertinenti, data (recenti o vecchie prima), nome del file, cartella, più nitide, risoluzione più alta; le foto senza data vanno in fondo. Vale anche per la ricerca per significato.
- **Archivio in uso sempre visibile** sopra i risultati: cartella, schede e foto, avviso se il disco non è collegato, «Cambia» per sceglierne un altro.
- **📖 Libro, cartella di appoggio del fotolibro** (pagina `libro.html`, pulsante nella barra con il numero di foto scelte): ＋📖 su ogni foto della ricerca e «＋ Libro» nella scheda copiano la foto in una cartella scelta (config `libro.cartella`, predefinita Documenti/«Libro - foto scelte», mai dentro l'archivio), con data e ora di scatto nel nome; HEIC → JPG; le foto tolte vanno in `_tolte`; «Prepara la stampa» numera le copie in «Da stampare»; «Importa la scelta» prende `scelta_stampa.csv` di un Libro del tempo. Le foto originali non si toccano. Guida §12.
- **Sezione «Famiglia»** (pulsante 👪 nella pagina, `famiglia.html`): domande guidate per costruire l'albero genealogico (tu, coniuge, figli, genitori e suoceri, fratelli e cognati, nonni, altri parenti e amici), albero genealogico grafico (linee tra genitori, figli e coppie, zoom, centrato su di te) oppure a elenco per generazioni, con foto tonde e parentele, scheda di ogni persona con legami e volti confermati (si tolgono con un clic); «Chi è?» per dare un nome ai gruppi di volti simili, con esclusione dei volti estranei al gruppo; «Controlla» per i volti dubbi; «Aggiorna le schede» per nomi e parentele in schede e ricerca. Lavori in sottofondo con avanzamento e «Ferma». Tutto in locale; albero e conferme con copie `.bak`. Interfaccia in italiano e inglese. Guida §12.
- Avviso «I volti restano su questo computer» nella sezione Famiglia (si chiude con «Ho capito», si riapre dal piede «Privacy dei volti»): dati biometrici solo locali, mai all'elaborazione remota; non serve una scheda video; consenso per foto di persone fuori dalla famiglia; dove stanno i dati e come cancellarli. Requisiti nella guida §12.
- Filtro «Persona» della ricerca: una voce per persona con la parentela («Marco Rossi (figlio)»), non più una per ogni età.
- I modelli dei volti si scaricano con `requests` (su macOS urllib falliva per i certificati); `opencv-python-headless` è tra le librerie installate.
- **Persone nelle schede** (`python -m labellula.volti persone`): i volti riconosciuti di tutta la famiglia dell'albero finiscono nel registro delle identità (`labellula_identita.json` nella radice) e in fondo a ogni scheda («Persone riconosciute: Marco (figlio, 9 anni); Paolo (figlio, probabile)»). Parentela calcolata dall'albero rispetto a `--io`, età alla data della foto. La ricerca trova per nome e per parentela, il filtro per persona vale a ogni età; l'XMP ha i nomi certi in `Iptc4xmpExt:PersonInImage`. Le versioni precedenti ignorano la riga senza danni.
- Libro del tempo: viaggi, simili, scelta per la stampa (guida §12).
- **Avvio dall'icona dopo l'aggiornamento**: se l'indice di ricerca va ricostruito (primo avvio, nuova versione) e ci vuole più di qualche secondo, l'icona avvisa «Labellula sta preparando l'indice di ricerca» e apre il browser da sola quando è pronto, invece di rinunciare dopo 30 secondi. Un secondo clic aspetta il server già partito invece di avviarne un altro (che andava in errore sul file `indice.sqlite3.tmp` ancora in uso).

**Preparate per la 0.3.1 e pubblicate con la 0.4.0**

- **Versione sempre visibile**: in fondo alla pagina («Labellula 0.3.1», con il link alle versioni), con `python -m labellula --version`, nella prima riga del registro del server e in ogni scheda (riga «Labellula:» in fondo).
- **Avviso di aggiornamento**: una volta al giorno Labellula chiede a GitHub l'ultima versione pubblicata; se è più nuova la pagina lo dice, con le novità e come aggiornare. Nessun dato su foto o schede; si spegne con `aggiornamenti.controlla: false`. Guida §9, informativa aggiornata.
- README: come leggere i numeri di versione (0.3.x correzioni, 0.4 funzioni nuove).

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
