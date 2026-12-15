<p align="center"><img src="docs/logo/labellula-logo.svg" alt="Labellula: una libellula a metà trasformata in lettere" width="560"></p>

<p align="center">
  <b>Il tuo archivio fotografico, finalmente ritrovabile. In italiano, e con gli standard dei musei.</b><br>
  <b>Italiano</b> · <a href="README.en.md">English</a>
</p>

<p align="center">
  <a href="LICENSE"><img alt="Licenza AGPL-3.0" src="https://img.shields.io/badge/licenza-AGPL--3.0-0b7a75"></a>
  <img alt="Gratis in locale con una GPU da 12 GB" src="https://img.shields.io/badge/in%20locale-GPU%2012%20GB-0b7a75">
  <img alt="Senza GPU: elaborazione remota a crediti" src="https://img.shields.io/badge/senza%20GPU-elaborazione%20remota-0b7a75">
  <img alt="Bozze di schede ICCD 4.00" src="https://img.shields.io/badge/schede%20ICCD-4.00%20F%20%C2%B7%20PST-0b7a75">
  <img alt="Made in Italy" src="https://img.shields.io/badge/made%20in-Italy-009246?labelColor=CE2B37">
  <img alt="Cinque lingue" src="https://img.shields.io/badge/lingue-IT%20EN%20FR%20DE%20ES-0b7a75">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-555">
  <img alt="Ollama" src="https://img.shields.io/badge/modelli-Ollama-555">
</p>

<p align="center">
  <b>Made in Italy</b>, per sostenere il museo dell'informatica di Pavia<br>
  <a href="https://ctrlalt.museum/"><img src="docs/logo/ctrlalt-museum-verde.png" alt="Ctrl+Alt Museum" height="56"></a>
  &nbsp;&nbsp;&nbsp;
  <a href="https://ctrlalt.museum/compvter/"><img src="docs/logo/compvter.png" alt="Associazione culturale comPVter" height="56"></a>
</p>

# Labellula

**Catalogazione di archivi fotografici con l'intelligenza artificiale.**
Labellula guarda ogni foto con un modello di intelligenza artificiale e scrive una scheda in italiano: titolo, descrizione, scritte leggibili, luogo e periodo con la fonte di ogni informazione, occasione, parole chiave. Poi puoi cercare in tutto l'archivio come in un motore di ricerca, per parole o per significato. Le schede sono file di testo accanto alle foto: restano tue, si leggono con qualsiasi programma e sopravvivono a Labellula.

**Per musei, archivi e collezioni** Labellula parla la lingua della catalogazione: prepara **bozze di schede secondo gli standard dell'ICCD** (Istituto Centrale per il Catalogo e la Documentazione del Ministero della Cultura, normative 4.00 **F – Fotografia** e **PST – Patrimonio scientifico e tecnologico**), con le sigle, i vocabolari e i campi obbligatori ufficiali, e scrive i metadati nello standard internazionale **IPTC/XMP**. È la sua caratteristica distintiva: [vedi sotto](#per-musei-archivi-e-collezioni-gli-standard-della-catalogazione).

> **Cosa serve, prima di tutto.**
> - **Gratis sul tuo PC**, se hai una **scheda video con circa 12 GB di memoria**: NVIDIA RTX 3060 12 GB o superiore (provato su RTX 3080 Ti e 4070 Ti), anche **da 8 GB** se il PC ha almeno 16 GB di RAM (provato su Quadro RTX 4000: ~27 s a foto), oppure un Mac Apple Silicon con almeno 16 GB (provato su M2 Pro: ~43 s a foto). Prove di Luca Salviati nella [guida](docs/GUIDA.md#prove-su-altri-computer). Le foto non escono mai dal computer. Senza una scheda video adatta Labellula si installa lo stesso, ma descrivere le foto diventa troppo lento: va bene solo per provarne poche.
> - **Senza scheda video adatta: lavora il processore, gratis e senza nessun codice.** Scrive in ogni scheda data, luogo, occasione, soggetti e numero di persone; ricerca, albero genealogico e volti funzionano. Se vuoi anche titoli e descrizioni scritte c'è l'**elaborazione remota a crediti** *(facoltativa, sperimentale)*: al server arriva solo una copia ridotta senza metadati, che non viene salvata, e la scheda torna subito sul tuo PC. **I crediti sostengono [ctrlalt.museum](https://ctrlalt.museum/).**

Il nome viene da *label* (etichetta) e *libellula*. **Labellula è un progetto italiano**, ideato e sviluppato a Pavia da Dino Baldi per sostenere [ctrlalt.museum](https://ctrlalt.museum/), il museo dell'informatica dell'associazione culturale comPVter. Sito: **labellula.it** (in preparazione).

<p align="center"><img src="docs/schermate/ricerca.jpg" alt="La ricerca di Labellula sull'archivio dimostrativo di ctrlalt.museum" width="900"></p>

## Perché Labellula

Abbiamo tutti decine di migliaia di foto che nessuno riguarda più, perché ritrovarle è impossibile: «quella del Commodore al museo», «la gara di karate a Torino», «la volpe in Abruzzo». Musei e associazioni hanno lo stesso problema con le collezioni: fotografare è facile, catalogare no.

Labellula è nata così: per catalogare le migliaia di foto di computer storici di [**ctrlalt.museum**](https://ctrlalt.museum/), il museo dell'informatica dell'associazione culturale [**comPVter**](https://ctrlalt.museum/compvter/) di Pavia, e un archivio di famiglia di 27.000 foto in vent'anni. Le regole che ci siamo dati:

- **Le foto restano tue.** In locale non escono dal PC; con l'elaborazione remota esce solo una copia ridotta, senza metadati, che non viene conservata. Niente cloud di terzi, niente abbonamenti.
- **In italiano, e con giudizio.** Le schede dicono da dove viene ogni informazione (EXIF, GPS, nome della cartella, immagine) e cosa è incerto. Il modello propone, una persona decide.
- **I tuoi nomi delle cartelle valgono oro.** `2024-02-04 gara karate Torino` è già una catalogazione: Labellula la legge, la verifica con data e GPS e la usa.
- **Formati aperti, software libero.** Testo semplice accanto alle foto, codice sotto licenza AGPL-3.0.

**Ti piace il progetto?** Una stella su GitHub aiuta a farlo conoscere. E una [donazione a ctrlalt.museum](https://ctrlalt.museum/ctrlalter/) aiuta a tenere accesi i computer che hanno fatto la storia.

## Per chi è

| | Cosa ci trovi |
|---|---|
| **Famiglie e fotografi** | decine di migliaia di foto ritrovabili per contenuto, luogo, data e occasione; i nomi delle cartelle valorizzati; tutto sul proprio PC |
| **Redazioni, giornalisti, riviste** | ricerca per significato in archivi grandi, testi leggibili nelle foto (insegne, cartelli, marche), testo alternativo per l'accessibilità, filtri per risoluzione e nitidezza per scegliere le foto pubblicabili |
| **Aziende** | archivi di prodotti, cantieri, eventi e fiere: modelli, targhe, marche e matricole leggibili, esportazione CSV |
| **Musei, archivi, collezioni, enti** | profilo «museo» con terminologia catalografica, bozze di schede ICCD 4.00 F e PST, XMP per i gestionali, in locale senza cedere le immagini a servizi esterni |

## Per musei, archivi e collezioni: gli standard della catalogazione

In Italia i beni culturali si catalogano con le normative dell'**ICCD**, l'Istituto Centrale per il Catalogo e la Documentazione del Ministero della Cultura. Labellula è costruita attorno a quelle regole:

- **Profilo «museo».** Si sceglie all'installazione, che chiede: «Catalogherai le foto di un museo, di un archivio o di una collezione? (profilo museo: terminologia catalografica e bozze di schede conformi agli standard ICCD 4.00 del Ministero della Cultura, F - Fotografia e PST - Patrimonio scientifico e tecnologico)»; dopo, con `python -m labellula profilo museo`. Ogni scheda ha in più la sezione **OGGETTO**, scritta con la terminologia della catalogazione: *definizione* per tipologia («calcolatore elettronico da tavolo», «macchina per scrivere», «oscilloscopio»), *denominazione* o modello, *costruttore*, *materia*, *tecnica* e *datazione* con il criterio usato (da iscrizione, da modello noto, da confronto). Per archivi di famiglia e aziendali si lascia il profilo «generale».
- **Bozze di schede ICCD 4.00.** `python -m labellula iccd` trasforma le schede in **F – Fotografia** (quando il bene è la fotografia: fondi e archivi fotografici, fototeche, redazioni) o **PST – Patrimonio scientifico e tecnologico** (quando la foto documenta un oggetto: musei della scienza e della tecnica, collezioni universitarie, musei d'impresa, ctrlalt.museum). Ci sono le sigle e i paragrafi ufficiali, i **vocabolari chiusi** (fasce cronologiche, motivazioni della datazione, colore, tipo di documentazione) e **tutti i campi obbligatori**, con l'elenco di quelli ancora da completare.
- **Valori dell'ente una volta sola.** Codici di Regione e di catalogo, ente schedatore e competente, collocazione si scrivono nella sezione `iccd` di `config.yaml` e valgono per tutte le schede.
- **Metadati per gli altri programmi.** File XMP accanto alle foto con titolo, descrizione, parole chiave, luogo e testo alternativo nei campi dello standard **IPTC Photo Metadata** (Dublin Core, IPTC Core), leggibili da digiKam, darktable, Bridge, Lightroom, Photo Mechanic e dai gestionali di collezione.
- **Il catalogatore decide.** Ogni bozza dichiara di essere una proposta da verificare, con le fonti di ogni dato; le schede corrette a mano non vengono più riscritte.

```sh
python -m labellula profilo museo                       # terminologia catalografica nelle nuove schede
python -m labellula iccd --scheda F                     # CSV per Excel/LibreOffice, una riga per foto
python -m labellula iccd --scheda PST --formato testo   # schede con paragrafi e sigle, come negli esempi ICCD
```

**Le normative di riferimento**, da consultare per compilare e verificare le schede:

- ICCD, [Normative di catalogazione](https://iccd.cultura.gov.it/it/normative) (elenco completo)
- ICCD, [F – Fotografia, versione 4.00](https://iccd.cultura.gov.it/it/ricercanormative/62/f-fotografia-4_00): tracciato, norme di compilazione, vocabolari
- ICCD, [PST – Patrimonio scientifico e tecnologico, versione 4.00](https://iccd.cultura.gov.it/it/ricercanormative/66/pst-patrimonio-scientifico-e-tecnologico-4_00)
- ICCD, [Normativa trasversale 4.00](https://iccd.cultura.gov.it/getFile.php?id=5739) (paragrafi comuni a tutte le schede)
- ICCD, [Strumenti terminologici](https://iccd.cultura.gov.it/it/strumenti-terminologici) (vocabolari e thesauri)
- IPTC, [Photo Metadata Standard](https://iptc.org/standards/photo-metadata/) (metadati XMP delle fotografie)

Corrispondenza campo per campo e limiti: [guida, §13](docs/GUIDA.md#13-catalogazione-per-musei-e-archivi-schede-iccd-f-e-pst). Per collezioni grandi è possibile anche una soluzione **chiavi in mano**: installazione, descrizione, revisione e formati da archivio, su richiesta.

## Un esempio

<img src="examples/foto/03_hardware-vintage.jpg" alt="Commodore CBM 2001 Series in esposizione" width="560">

Scheda generata in locale da Labellula (`qwen3-vl:8b-instruct`, prompt v4, circa 4 secondi su una RTX 3080 Ti), senza ritocchi. Con il prompt v5 la scheda ha in più titolo, occasione, fonti e dubbi:

> **DESCRIZIONE:** L'immagine mostra un computer Commodore CBM 2001 Series, un modello professionale degli anni '80. Il dispositivo ha un design integrato con schermo monocromatico incastonato nella parte superiore, tastiera beige con pulsanti colorati (rosso, blu, verde), e un pannello nero sulla sinistra con una piccola finestra e alcuni interruttori. […] Sul lato destro dell'immagine, accanto al computer, c'è un cartello verticale bianco con testo in italiano, che parla del periodo 1977-1987 e della trasformazione del computer in un prodotto personale. […]
>
> **TESTI VISIBILI:** commodore, CBM™, professional computer, 2001 Series, > 1977 - 1987, Quando il Computer divenne Personal, Passato. Presente. Futuro., Opening, PET
>
> **CATEGORIA:** hardware-vintage · **PERSONE:** nessuna
>
> **PAROLE CHIAVE:** Commodore, CBM 2001, schermo monocromatico, tastiera beige, pulsanti colorati, cartello storico, computer vintage, esposizione, anni '80

[Scheda completa](examples/schede/03_hardware-vintage.txt) · [altri 22 esempi, compresi gli errori del modello](examples/README.md)

## Inizia in 5 minuti

Scarica Labellula (**Code › Download ZIP** su GitHub, oppure `git clone https://github.com/dinobaldi/labellula.git`) e lancia l'installatore. Lo ZIP si può anche passare a qualcuno così com'è: dentro c'è **`LEGGIMI - COME INSTALLARE.txt`**, con le istruzioni per chi non usa GitHub.

| Sistema | Come |
|---|---|
| Windows 10/11 | doppio clic su **`Installa-Windows.cmd`** |
| macOS | nel Terminale, nella cartella di Labellula: `sh tools/installa.sh` |
| Linux | nel terminale, nella cartella di Labellula: `sh tools/installa.sh` |

Dopo l'installazione si riapre con l'icona sul desktop, oppure su Linux e macOS con `sh avvia-labellula.sh` nella cartella principale: se manca, prepara da solo l'ambiente Python e aggiorna le librerie dopo ogni aggiornamento di Labellula.

L'installatore **controlla prima l'hardware** (scheda video, memoria, spazio su disco) e chiede conferma prima di ogni download:
- **computer adatto** → installa Ollama, scarica il modello giusto per la tua scheda video e misura la velocità su una foto di esempio;
- **computer non adatto** (per esempio un Mac con processore Intel) → **non scarica niente di inutile** e fa lavorare il **processore**: date, luoghi, soggetti e volti, senza nessun codice; l'elaborazione remota è facoltativa.

Non hai mai usato GitHub o il terminale? Nella guida c'è l'**[installazione passo passo per Windows, macOS e Linux](docs/GUIDA.md#2-installazione-passo-passo-anche-se-non-hai-mai-usato-github)**. Hai un altro computer con una buona scheda video nella stessa rete? Puoi usare la sua: [GPU di un altro computer](docs/GUIDA.md#3bis-usare-la-gpu-di-un-altro-computer-di-casa-o-dellufficio).

Alla fine si apre la pagina <http://localhost:8765>: clic su **＋ Descrivi foto**, scegli la cartella, **Imposta come archivio**, prova con 20 foto. Puoi rifare il controllo quando vuoi con `python -m labellula verifica`. Tutti i dettagli sono nella **[guida completa](docs/GUIDA.md)**.

## Tre modi di usare Labellula

1. **Tutto sul tuo PC, gratis**, se hai una scheda video con circa 12 GB. Le foto non escono mai dal computer. Una donazione a [ctrlalt.museum](https://ctrlalt.museum/ctrlalter/) è benvenuta.
2. **Elaborazione remota, a crediti** *(sperimentale)*. Senza GPU, anche su un portatile da 16 GB: le foto vengono descritte dalla GPU di Labellula; arriva solo una copia ridotta senza metadati, che non viene salvata. I crediti sono un **omaggio per chi fa una donazione a [ctrlalt.museum](https://ctrlalt.museum/ctrlalter/)**: vedi sotto.
3. **Chiavi in mano** per musei e archivi fotografici, su richiesta.

### Come avere un codice a crediti *(servizio sperimentale)*

I crediti sono un **omaggio per chi sostiene ctrlalt.museum**, il museo dell'informatica dell'associazione culturale comPVter APS, con una donazione dedicata a Labellula.

1. Fai una donazione dalla pagina **[Diventa un ConTRoLALTer](https://ctrlalt.museum/ctrlalter/)**, con uno degli importi qui sotto o con un importo libero, e indica **«Labellula»** nella causale, nelle note dell'ordine o nel messaggio.
2. Manda la conferma della donazione a **[dino@compvter.it](mailto:dino@compvter.it)**.
3. Ricevi per email un codice `LBL-XXXX-XXXX-XXXX` con i crediti in omaggio. In Labellula: **Elaborazione remota** › scrivi il codice › **Usa**.

| Donazione con causale «Labellula» | Crediti in omaggio (1 credito = 1 foto descritta) |
|---|---|
| 5 € | 500 |
| 45 € | 5.000 |
| 90 € | 10.000 |
| 150 € | 20.000 |
| importo libero | 100 per ogni euro |

Le donazioni per Labellula sostengono il museo attraverso il progetto: **al posto dei vantaggi dei pacchetti ConTRoLALTer** (tessera, ingressi, visita guidata, catalogo, cartoline e carte da gioco) **si ricevono i crediti di Labellula**. Chi desidera anche quei vantaggi può aggiungere una normale donazione ConTRoLALTer.

Il servizio è **sperimentale**: gira su poche GPU messe a disposizione da volontari, quindi a volte può essere lento o fermo e non c'è garanzia di disponibilità. Il codice vale **365 giorni** dalla consegna: dopo, i crediti non usati si azzerano. Le foto con un errore non scalano crediti. Il codice è personale: chi lo conosce può usarne i crediti.

**In English.** Credits are a gift for a donation to ctrlalt.museum marked "Labellula" (instead of the usual ConTRoLALTer benefits): donate on <https://ctrlalt.museum/ctrlalter/> and send the confirmation to dino@compvter.it (€5 → 500 photos, €45 → 5,000, €90 → 10,000, €150 → 20,000, any amount → 100 per euro). Experimental service; the code is valid for 365 days. Details in the [English guide](docs/GUIDE.md#141-how-to-get-a-credit-code-experimental-service).

## Cosa fa

**Descrive.** Per ogni foto scrive una scheda di testo in `_txt/` accanto alla foto: titolo, descrizione, testi leggibili, luogo e periodo **con la fonte di ogni informazione** (EXIF, GPS, cartella, immagine), occasione, persone (senza riconoscerle), aspetti fotografici, parole chiave e i dubbi del modello.

**Usa i nomi delle cartelle, verificandoli.** In molti archivi la catalogazione è già nelle cartelle (`2024-02-04 gara karate Torino`). Labellula confronta la data della cartella con l'EXIF e il luogo con il GPS e con un elenco offline di 145.000 località (anche con i nomi italiani: Ginevra = Genève), e passa al modello informazioni già pesate: "confermato", "presunto", "in contrasto". Su 22 foto reali il luogo "non determinabile" è sceso da 12 (prompt v4) a 6 (v5).

**Cerca.** Per parole (senza badare ad accenti e maiuscole, con radici e sinonimi) e per significato (`bge-m3`): "automobile rossa" trova anche "spider color fiamma". Filtri per categoria, anni, cartella, persona, strumento (telefono, fotocamera, telescopio, drone…), risoluzione e nitidezza, sei ordinamenti; foto simili; esportazione CSV. Su 27.000 schede le ricerche rispondono in meno di 0,1 s.

**Famiglia e volti** *(0.4.0, facoltativo)*. Albero genealogico con domande guidate e nomi ai volti: ogni scheda dice chi c'è, con parentela ed età alla data della foto, e la ricerca trova «Marco al mare» o «la nonna». Tutto sul tuo computer, mai all'elaborazione remota; non serve una scheda video. Con **📖 Libro** le foto scelte si copiano in una cartella per il fotolibro.

**In cinque lingue.** Pagina e schede in italiano, English, Français, Deutsch ed Español, da un menu a discesa. La ricerca per significato funziona anche tra lingue diverse.

**Si corregge e impara.** Ogni scheda si corregge dalla pagina; le schede corrette non vengono più riscritte dall'AI. Puoi spiegare a Labellula cosa significa un nome delle tue cartelle («Casa nonni» = «casa dei nonni a Varzi»): vale per tutte le schede successive.

**Risponde alle domande.** «Quando siamo stati a Torino?», «quali Commodore abbiamo fotografato?»: pulsante **Chiedi**. Un modello locale risponde leggendo solo le schede pertinenti e cita le foto da cui prende ogni informazione.

**Parla con gli altri programmi.** File XMP accanto alle foto (titolo, descrizione, parole chiave, luogo, testo alternativo) per digiKam, darktable, Bridge, Photo Mechanic; testo alternativo per l'accessibilità; doppioni con la foto più nitida di ogni gruppo.

**Anche dal telefono.** La ricerca si apre da telefono e tablet sulla Wi-Fi di casa, con una password. Si può usare anche la scheda video di un altro computer della rete.

**Prova subito.** Al primo avvio c'è un archivio dimostrativo di 17 foto di computer storici (ctrlalt.museum e archivio di comPVter: Olivetti Programma 101, Commodore PET e 64, ZX Spectrum, Apple IIc, Famicom, IBM 5114 e altri), già descritte: si può provare la ricerca prima di descrivere le proprie foto, anche senza GPU.

**Rispetta la privacy.** Al modello arriva solo una copia ridotta (1344 px) senza EXIF e GPS. La pagina risponde solo a questo computer, oppure alla rete di casa con password. Il riconoscimento dei volti è un modulo separato, facoltativo e sempre locale. Formati JPG, PNG e HEIC. Tutti i dettagli: [Labellula e i tuoi dati](docs/PRIVACY.md).

| | |
|---|---|
| Velocità | ~5–7 s a foto (prompt v5) su RTX 3080 Ti; ~480 foto all'ora tenendo la GPU all'80% |
| Modelli | `qwen3-vl:8b-instruct` (descrizione), `bge-m3` (significato), via Ollama o qualsiasi servizio compatibile con l'API OpenAI |
| Formato | testo UTF-8 accanto alle foto (cartella `_txt`, o `.txt` nascosta); XMP (IPTC); CSV; bozze ICCD 4.00 F e PST |
| Dipendenze | Python con 7 librerie; nessun servizio cloud |

## Documentazione
- [Guida completa](docs/GUIDA.md): installazione, configurazione, uso, problemi frequenti ([PDF](docs/Labellula-Guida.pdf)) · English: [Guide](docs/GUIDE.md) ([PDF](docs/Labellula-Guide.pdf))
- [Novità](CHANGELOG.md) · la versione in uso è scritta in fondo alla pagina, che avvisa quando ne esce una nuova. **0.3.x** = correzioni, si aggiorna senza pensarci; **0.4** = funzioni nuove, leggi prima le novità
- [Licenze di terze parti](docs/LICENZE.md)
- [Come contribuire](CONTRIBUTING.md) · [Sicurezza](SECURITY.md)
- [Esempi di schede, compresi gli errori del modello](examples/README.md)

## Struttura del codice
| Cartella | Contenuto |
|---|---|
| `labellula/` | il programma: descrizione (`descrizione.py`, `foto.py`, `indizi.py`, `motori.py`), ricerca (`indice.py`, `semantico.py`), pagina web (`server.py`, `lavori.py`, `web/`) |
| `tests/` | test automatici: `python -m unittest discover -s tests -t .` |
| `labellula/servizio/` | elaborazione remota: relay (codici e coda) e lavoratore (sul PC con la GPU) |
| `tools/` | avvio con doppio clic, installazione del lavoratore e del relay (`tools/servizio/`), strumenti di migrazione |

## Licenza
Il codice di Labellula è software libero, distribuito con la licenza **[GNU Affero General Public License v3.0](LICENSE)** (AGPL-3.0):
puoi usarlo, studiarlo, modificarlo e ridistribuirlo; se lo modifichi e lo offri ad altri come servizio in rete, devi rendere disponibile anche il tuo codice.

Copyright © 2026 Dino Baldi.

Non sono coperti dalla licenza del codice: i loghi di ctrlalt.museum e comPVter (marchi dell'associazione) e le foto di esempio in `examples/`, di Dino Baldi e di ctrlalt.museum, che hanno licenza [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.it). I modelli di intelligenza artificiale (scaricati con Ollama), le librerie e i dati hanno licenze proprie: vedi [licenze di terze parti](docs/LICENZE.md).

## Autore
Dino Baldi · per [ctrlalt.museum](https://ctrlalt.museum/) e l'associazione [comPVter](https://ctrlalt.museum/compvter/)
