# Labellula e i tuoi dati

> **Bozza da verificare** con chi segue la privacy per l'associazione culturale comPVter APS prima della pubblicazione definitiva. Descrive come funziona il programma dalla versione 0.3.1. *English below.*

## In breve

- **In locale** (con la tua scheda video, o con quella di un altro computer della tua rete) **nessuna foto e nessun dato escono dalla tua rete.** Schede, indice di ricerca e miniature stanno sul tuo computer.
- **Con l'elaborazione remota a crediti** escono, una alla volta, solo una **copia ridotta della foto senza metadati** e il testo della richiesta al modello. Non vengono salvati: servono a scrivere la scheda, che torna subito sul tuo computer.
- **Il riconoscimento dei volti**, quando ci sarà, funzionerà solo in locale: mai con il servizio remoto.

## 1. Uso in locale

Labellula legge le foto, scrive le schede accanto alle foto (cartella `_txt` o `.txt`) e tiene indice e miniature nella cartella `dati`. La pagina risponde solo al tuo computer, oppure alla rete di casa con una password. Il programma non manda statistiche d'uso né dati a nessuno. L'unica richiesta verso internet è il **controllo degli aggiornamenti**: una volta al giorno chiede a GitHub (GitHub Inc., Stati Uniti) qual è l'ultima versione pubblicata, senza mandare dati su foto, schede o uso; GitHub vede, come per qualsiasi pagina web, l'indirizzo IP. Si spegne con `aggiornamenti.controlla: false` in `config.yaml`.

Se scegli di usare l'Ollama di un altro computer della tua rete, le foto da descrivere vanno a quel computer, e la pagina lo dice in fondo.

## 2. Elaborazione remota a crediti (servizio sperimentale)

**Cosa parte dal tuo computer**, per ogni foto da descrivere:
- una **copia ridotta** (al massimo 1344 pixel sul lato lungo, JPEG) **senza EXIF, GPS né altri metadati**;
- il **testo della richiesta** al modello, che **non contiene** nomi delle cartelle, nome del file né luogo GPS, salvo che tu attivi `descrizione.percorso_al_remoto` in `config.yaml`;
- il tuo **codice dei crediti**, per scalare un credito.

**Dove va.** Al servizio di Labellula su `mqtt.baldisrl.com` (server in Italia), che passa il lavoro a una delle schede video messe a disposizione da volontari (oggi due computer in Italia). Il modello di intelligenza artificiale gira su quei computer: nessun servizio cloud di terzi.

**Cosa resta.**
- La copia della foto e il testo esistono **solo in memoria** e vengono cancellati appena la scheda è pronta, al massimo dopo 15 minuti. **Non vengono scritti su disco** né usati per addestrare modelli.
- Il servizio conserva, per ogni codice: crediti, crediti usati, data di creazione e di scadenza, una nota con il riferimento della donazione, e quante foto sono state descritte per giorno. Nessuna immagine e nessun testo delle schede.
- I registri del servizio contengono solo ora, tipo di richiesta ed esito: niente codici, niente indirizzi IP. Gli indirizzi IP restano solo in memoria, mai su disco, per bloccare chi prova a indovinare i codici e per limitare i suggerimenti; si cancellano a ogni riavvio del servizio.

**Persone nelle foto.** Una foto con persone riconoscibili contiene dati personali. Il servizio non riconosce le persone e non conserva le immagini; chi usa l'elaborazione remota resta responsabile di avere il diritto di trattare le proprie foto.

**Codici e donazioni.** I crediti sono un omaggio per chi fa una donazione a ctrlalt.museum: la donazione passa dal sito del museo, con la sua informativa. Per ricevere il codice mandi la conferma a dino@compvter.it; il codice vale 365 giorni.

## 3. Suggerimenti

La finestra **💬 Suggerimenti** manda: il tuo messaggio, la tua email se la scrivi, versione di Labellula, sistema operativo, motore in uso e lingua; il codice dei crediti **solo se scegli di allegarlo**, e solo mascherato (`LBL-XXXX…XXXX`) con la nota del codice. Il messaggio viene salvato sul server del servizio e diventa una segnalazione in un repository **privato** su GitHub (GitHub Inc., Stati Uniti), visibile solo a chi sviluppa Labellula e ai tester invitati. Mai foto, schede o nomi di cartelle.

## 4. I tuoi diritti

Per sapere quali dati del tuo codice o dei tuoi suggerimenti sono conservati, per correggerli o cancellarli: **dino@compvter.it**.

---

# Labellula and your data (English)

> **Draft**, to be reviewed before final publication. Describes version 0.3.1 and later.

- **Locally** (your own graphics card, or another computer on your network) **no photo and no data leave your network.** Records, search index and thumbnails stay on your computer. No usage statistics are sent. The only request to the internet is the **update check**: once a day Labellula asks GitHub (GitHub Inc., USA) for the latest published version, sending no data about photos, records or usage (GitHub sees the IP address, as for any web page); turn it off with `aggiornamenti.controlla: false`.
- **Remote processing with credits (experimental)** sends, one at a time, a **reduced copy of the photo (max 1344 px) without EXIF, GPS or other metadata**, the request text for the model (without folder names, file name or GPS location, unless you enable `descrizione.percorso_al_remoto`) and your credit code. It goes to the Labellula service on `mqtt.baldisrl.com` (server in Italy) and to one of the volunteer GPUs (in Italy); no third-party cloud. Photo copy and text exist **only in memory** and are deleted as soon as the record is ready, at the latest after 15 minutes; they are never written to disk nor used for training. For each code the service keeps credits, used credits, creation and expiry date, a donation note and photos described per day. Logs contain only time, request type and result: no codes, no IP addresses (IP addresses are kept only in memory, never on disk, to block code guessing and limit feedback; they are cleared at every restart).
- **People in photos** are personal data: the service does not recognise people and does not keep images; users remain responsible for having the right to process their photos. Face recognition, when available, will run only locally.
- **Feedback** sends your message, your email if you write it, Labellula version, operating system, engine and language, and your credit code only if you choose to attach it, masked. It is stored on the service and becomes an issue in a **private** GitHub repository (GitHub Inc., USA), visible only to the developers and invited testers.
- **Your rights**: to know, correct or delete the data of your code or your feedback, write to **dino@compvter.it**.
