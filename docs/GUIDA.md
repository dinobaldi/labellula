# Guida di Labellula

Questa guida spiega come installare e usare Labellula da zero, passo per passo.
Va tenuta aggiornata a ogni modifica che cambia l'installazione o l'uso (vedi anche [CHANGELOG](../CHANGELOG.md)).

- [Novità della 0.4.0](#novità-della-040-in-breve)
- [1. Cosa serve](#1-cosa-serve)
- [2. Installazione passo passo (anche se non hai mai usato GitHub)](#2-installazione-passo-passo-anche-se-non-hai-mai-usato-github): [Windows](#22-windows-10-e-11), [macOS](#23-macos), [Linux](#24-linux-ubuntu-debian-mint-e-simili)
- [3. Installazione a mano](#3-installazione-a-mano)
- [3bis. Usare la GPU di un altro computer](#3bis-usare-la-gpu-di-un-altro-computer-di-casa-o-dellufficio)
- [4. Configurazione](#4-configurazione)
- [5. Primo uso dalla pagina web](#5-primo-uso-dalla-pagina-web)
- [6. Uso dalla riga di comando](#6-uso-dalla-riga-di-comando)
- [7. Le schede](#7-le-schede)
- [8. Dare buoni nomi alle cartelle](#8-dare-buoni-nomi-alle-cartelle)
- [9. Aggiornare Labellula](#9-aggiornare-labellula)
- [10. Problemi frequenti](#10-problemi-frequenti)
- [11. Privacy e sicurezza](#11-privacy-e-sicurezza)
- [12. Modulo volti (facoltativo)](#12-modulo-volti-facoltativo)
- [13. Catalogazione per musei e archivi: schede ICCD F e PST](#13-catalogazione-per-musei-e-archivi-schede-iccd-f-e-pst)
- [14. Elaborazione remota e altri motori](#14-elaborazione-remota-e-altri-motori)

## Novità della 0.4.0, in breve

- **Famiglia** (pulsante 👪): albero genealogico con domande guidate, «Chi è?» per dare un nome ai volti, «Controlla» per i casi dubbi; nelle schede e nella ricerca le persone con nome, parentela ed età alla data della foto («Persone riconosciute: Marco (figlio, 9 anni)»). Tutto in locale, facoltativo, senza scheda video (§12).
- **📖 Libro**: una cartella di appoggio per il fotolibro, con le foto scelte dalla ricerca copiate e numerate per la stampa; le originali non si toccano (§12).
- **Filtro «Strumento»**: le foto per telefono, fotocamera, telescopio, drone, scanner…, con un'icona e il modello preciso (§5).
- **Ordine dei risultati** (pertinenza, data, nome, cartella, nitidezza, risoluzione) e **archivio in uso** sempre visibile (§5).
- **Schede più rapide e più ricche (prompt v6)**: luogo, occasione, persone e dati tecnici li scrive il processore senza scheda video, il modello solo descrizione e parole chiave (circa 30% di tempo in meno); sezione **SOGGETTI** con razze, fiori, uccelli, auto, computer d'epoca riconosciuti in locale. Le schede vecchie si convertono senza rifarle (§7).
- **Dalle prove di Luca Salviati**: schede video da 8 GB e Mac Apple Silicon provati e supportati, elaborazione remota che non perde schede né crediti se la rete cade, cartelle come «Canon» o «Apple» non più scambiate per luoghi, foto termiche riconosciute, ambiente `.venv` anche su Windows (§1).
- **Versione e aggiornamenti**: la versione è in fondo alla pagina e in ogni scheda; la pagina avvisa quando ne esce una nuova (§9).

## Novità della 0.3.0, in breve

- **Profilo «museo»**: l'installatore chiede se catalogherai le foto di un museo, un archivio o una collezione; ogni scheda ha allora la sezione OGGETTO con la terminologia catalografica, usata per le bozze di schede ICCD 4.00 F e PST (§13). Si cambia con `python -m labellula profilo museo` o `generale`.
- **Schede nascoste a scelta**: cartella `.txt` invece di `_txt` (§4); `python -m labellula cartella-schede nascosta` o `visibile` cambia anche dopo.
- **Filtri Risoluzione e Nitidezza** nella pagina, e la riga «Qualità» in fondo a ogni scheda (§5, §7).
- **Elaborazione remota a crediti** per chi non ha una scheda video adatta, come omaggio per una donazione a ctrlalt.museum; la pagina mostra crediti, scadenza e quali schede video del servizio sono accese, con la coda (§14).
- **💬 Suggerimenti** in fondo alla pagina: idee e segnalazioni arrivano a chi sviluppa, senza account (§14.2).
- **Schede più affidabili** (prompt v5.5): niente luoghi indovinati, niente «(dalla cartella)» senza cartelle, niente dati EXIF ripetuti nel testo, luce naturale riconosciuta. Le schede vecchie si aggiornano con **Aggiorna le schede** (§9).
- **Avvio più semplice su Linux e macOS**: `sh avvia-labellula.sh` prepara da solo l'ambiente Python e non chiude mai altri programmi sulla porta 8765 (§2.3, §2.4).
- **Miniature più leggere** (WebP, circa un terzo dello spazio) e **indice che si ricostruisce da solo** dopo un aggiornamento.
- Informativa [Labellula e i tuoi dati](PRIVACY.md).

---

## 1. Cosa serve

| | Minimo | Consigliato | Provato |
|---|---|---|---|
| Sistema | Windows 10/11, macOS 13+, Linux | | Windows 11 pulito, Linux, macOS Intel (26/11/2026), macOS 27 su Mac M2 Pro (09/12/2026) |
| Scheda video | NVIDIA con 8 GB (e 16 GB di RAM), o Mac Apple Silicon con 16 GB di memoria | NVIDIA con 12 GB o più | RTX 3080 Ti 12 GB, RTX 4070 Ti 12 GB, Quadro RTX 4000 8 GB, Mac M2 Pro 16 GB |
| Spazio su disco | ~10 GB per i modelli, più ~1 KB per scheda | SSD | |
| Software | Python 3.10+, Ollama | Git, exiftool | Python 3.11, Ollama 0.40 |

Tempi misurati su RTX 3080 Ti: **~6 s a foto con il prompt v5**, cioè circa 600 foto all'ora (480 se la GPU lavora
al massimo l'80% del tempo, come fa l'elaborazione remota).
Senza scheda video Ollama funziona lo stesso, ma è molto più lento: adatto solo per provare poche foto.

### Prove su altri computer

Prove di **Luca Salviati** (09–10/12/2026) sulla 0.3.1, sempre con lo stesso gruppo di 28 foto vere e miste
(JPG, HEIC di iPhone, PNG, foto notturne, fototrappola, drone con foto termiche), modello `qwen3-vl:8b-instruct`:

| Computer | Memoria usata | Prova (`prova`) | Media sulle 28 foto | Esito |
|---|---|---:|---:|---|
| MacBook Pro M2 Pro, 16 GB, macOS 27 (Ollama sul Mac) | 6,3 GB, 100% scheda video (Metal) | 21–23 s | **43 s** | 28/28 |
| PC Windows con Quadro RTX 4000 **8 GB**, Ryzen 9 3950X, 128 GB di RAM (Ollama in rete) | 7,66 GB su 8, 80% scheda video e 20% processore | 22 s | **27 s** | 28/28 |
| Mini PC Linux senza scheda video, Ryzen 5 PRO 4650GE, 12 core virtuali, 28 GB di RAM | 7,1 GB di RAM, solo processore | 139 s | **5 min 14 s** | 27/28 (1 timeout al primo avvio a freddo, corretto nella 0.4.0) |
| Elaborazione remota a crediti (RTX 3080 Ti + RTX 4070 Ti) | nessuna sul PC | — | **15 s** (mediana 10 s) | 24/28 (4 timeout di rete, corretti nella 0.4.0) |

Cosa dicono:
- **8 GB di memoria video bastano** per il modello pieno, se il PC ha almeno 16 GB di RAM: una parte del modello
  va nella RAM e si perde poco (27 s a foto). Con giochi o programmi di grafica aperti la scheda è al limite.
  Dalla 0.4.0 la verifica lo consiglia da sola.
- Un **Mac Apple Silicon da 16 GB** funziona al primo colpo con `sh tools/installa.sh`, anche con Python 3.14;
  è circa la metà più lento di una scheda NVIDIA (43 s a foto, circa 12 ore per 1.000 foto).
- **Senza scheda video** si descrive davvero, ma servono circa 5 minuti a foto: va bene per poche decine di foto.
  Per un archivio meglio la GPU di un altro computer (§3bis) o l'elaborazione remota (§14).
- Fino alla 0.3.1 `prova` misurava due volte la stessa foto e dava tempi circa la metà di quelli veri:
  dalla 0.4.0 misura su tre foto diverse.
**Se non hai una GPU adatta**, la descrizione delle foto è troppo lenta per un archivio vero: usa la GPU di un altro computer della rete (§3bis) oppure l'elaborazione remota a crediti (§14), che sostiene ctrlalt.museum. La ricerca invece funziona su qualsiasi PC, anche un portatile da 16 GB senza scheda video.

## 2. Installazione passo passo (anche se non hai mai usato GitHub)

Non serve un account GitHub e non serve saper programmare: bastano un browser e, per una volta, il terminale.

### 2.1 Scaricare Labellula (uguale per tutti)
1. Apri <https://github.com/dinobaldi/labellula>.
2. Clicca il pulsante verde **Code** e poi **Download ZIP**.
3. Apri la cartella **Download** ed estrai lo ZIP: compare la cartella **`labellula-main`**.
   - Windows: clic destro sullo ZIP › **Estrai tutto…** › **Estrai**.
   - macOS: doppio clic sullo ZIP.
   - Linux: clic destro › **Estrai qui** (oppure `unzip labellula-main.zip`).

Puoi spostare la cartella dove vuoi (per esempio in Documenti): basta farlo **prima** di installare.

### 2.2 Windows 10 e 11
1. Apri la cartella `labellula-main`. Se dentro ne trovi un'altra con lo stesso nome (succede con «Estrai tutto»), apri anche quella: sei nel posto giusto quando vedi il file **`Installa-Windows.cmd`** e la cartella `tools`.
2. **Doppio clic su `Installa-Windows.cmd`.** Si apre una finestra nera con le domande dell'installatore.
   - Se Windows mostra «Windows ha protetto il PC», clicca **Ulteriori informazioni** › **Esegui comunque**. Se chiede «Impossibile verificare l'autore», clicca **Esegui**. Succede con tutti i programmi scaricati da internet senza firma digitale.
   - Perché non lanciare direttamente `tools\installa.ps1`? Windows blocca gli script PowerShell scaricati da internet («l'esecuzione di script è disabilitata»). `Installa-Windows.cmd` dà il permesso solo a questa installazione, senza cambiare le impostazioni di sicurezza del PC.
3. Rispondi alle domande con **S** (sì) o **N** (no) e Invio. Se manca Python, l'installatore propone di installarlo.
   Le librerie vanno in un ambiente separato (cartella `.venv` dentro Labellula), come su macOS e Linux: il Python del PC non viene toccato.
4. Alla fine trovi **Labellula** sul desktop e si apre la pagina di ricerca.

### 2.3 macOS
1. Premi **⌘ + Spazio**, scrivi **Terminale** e premi Invio.
2. Scrivi (o incolla) e premi Invio:
   ```sh
   cd ~/Downloads/labellula-main
   ```
3. Poi:
   ```sh
   sh tools/installa.sh
   ```
4. Rispondi alle domande con **s** o **n** e Invio.
   - Se macOS propone di installare gli **Strumenti da riga di comando**, accetta e poi rilancia il comando del punto 3.
   - Se manca Python 3.10 o più recente, scaricalo da <https://www.python.org/downloads/macos/>, installalo e rilancia il punto 3.
5. Alla fine trovi **Labellula.command** sul desktop: doppio clic per aprire Labellula.
   In alternativa, dalla cartella di Labellula: `sh avvia-labellula.sh` (se l'ambiente Python manca lo prepara da solo).

### 2.4 Linux (Ubuntu, Debian, Mint e simili)
1. Apri il **Terminale** (Ctrl + Alt + T).
2. Se non li hai già, installa Python e il modulo venv:
   ```sh
   sudo apt install python3 python3-venv python3-pip
   ```
3. Entra nella cartella e lancia l'installatore:
   ```sh
   cd ~/Downloads/labellula-main
   sh tools/installa.sh
   ```
4. Rispondi alle domande. L'installazione di Ollama chiede la password di amministratore.
5. Alla fine trovi **Labellula** nel menu delle applicazioni (e sul desktop, se c'è).
   In alternativa, dalla cartella di Labellula: `sh avvia-labellula.sh` (anche dopo un `git clone`: prepara da solo l'ambiente Python).

### 2.5 Cosa fa l'installatore, in breve
L'installatore chiede conferma prima di ogni cosa che scarica o installa:
   1. **Python**: se manca lo propone (Windows: winget; macOS: Homebrew) o spiega dove scaricarlo. Su macOS e Linux le librerie vanno in un ambiente separato `.venv`, senza toccare il Python di sistema.
   2. **Verifica dell'hardware** (`python -m labellula verifica --configura`): scheda video e memoria video, RAM, spazio libero nella cartella dei modelli di Ollama, Ollama già presente. Scrive in `config.yaml` il motore (`ollama` o `processore`) e il modello adatto.
   3. **Solo se il computer è adatto**: installa Ollama (Windows: winget o l'installatore ufficiale; macOS: Homebrew o l'app da ollama.com; Linux: lo script ufficiale), scarica **solo** i modelli che servono (`python -m labellula modelli`) e fa una prova di velocità su una foto di esempio (`python -m labellula prova`).
   4. **Se il computer non è adatto**: niente modelli da scaricare, motore impostato su "processore": «Descrivi foto» scrive date, luoghi, occasioni, soggetti e numero di persone, senza nessun codice (§14). Se vuoi, puoi installare solo la ricerca per significato (Ollama più 1,2 GB, va bene anche senza GPU).
   5. Crea l'avvio con doppio clic (Windows: collegamento sul desktop; macOS: `Labellula.command` sul desktop; Linux: voce nel menu delle applicazioni) e apre Labellula.

### 2.6 Come decide la verifica

| Hardware | Verdetto | Modello |
|---|---|---|
| NVIDIA con 11 GB o più (RTX 3060 12 GB, 3080 Ti, 4070…) | adatto | `qwen3-vl:8b-instruct` (6,2 GB) |
| NVIDIA con 8–11 GB e almeno 16 GB di RAM (RTX 3060 Ti, 4060, Quadro RTX 4000…) | adatto | `qwen3-vl:8b-instruct`, una parte nella RAM: un po' più lento |
| NVIDIA con 6–8 GB e poca RAM | al limite | `qwen3-vl:4b-instruct` (3,3 GB), schede meno ricche |
| Mac Apple Silicon (M1–M4) con 16 GB o più | adatto | `qwen3-vl:8b-instruct` |
| Mac Apple Silicon con 8 GB | al limite | `qwen3-vl:4b-instruct` |
| AMD Radeon recente con 8 GB o più (Windows o Linux con ROCm) | da provare | dipende dalla prova |
| Mac con processore Intel (anche con Radeon), schede con meno di 6 GB, nessuna GPU | non adatto | nessun modello: lavora il processore; elaborazione remota facoltativa |

Inoltre servono almeno 8 GB di RAM e lo spazio per i modelli più 2 GB di margine. Le soglie sono prudenti: decide la **prova di velocità** (`python -m labellula prova`), che descrive davvero tre foto diverse e dice quante ore servono per 1.000 e per 10.000 foto. Riferimenti: RTX 3080 Ti 5,2 s a foto, Quadro RTX 4000 8 GB 27 s, Mac M2 Pro 16 GB 43 s (§1).

Il risultato resta in `dati/hardware.json` e si vede anche nella pagina, nella finestra **＋ Descrivi foto**.

## 3. Installazione a mano

<details><summary>Windows</summary>

```powershell
# Python 3.10+ da https://www.python.org/downloads/ (spunta "Add python.exe to PATH")
# Ollama da https://ollama.com/download
cd labellula
python -m venv .venv                          # ambiente separato, come fa l'installatore
.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m labellula verifica --configura      # dice se il PC è adatto e quale modello usare
python -m labellula modelli                   # scarica solo i modelli adatti
python -m labellula prova                     # velocità vera su tre foto di esempio
python -m labellula server
```
exiftool (facoltativo) da <https://exiftool.org/>, rinominato `exiftool.exe` e messo nel PATH.
</details>

<details><summary>macOS e Linux</summary>

```sh
# Ollama: https://ollama.com/download  (Linux: curl -fsSL https://ollama.com/install.sh | sh)
cd labellula
python3 -m venv .venv && . .venv/bin/activate
python -m pip install -r requirements.txt
python -m labellula verifica --configura
python -m labellula modelli
python -m labellula prova
sh tools/avvia_labellula.sh
```
exiftool: `brew install exiftool` (macOS) oppure `sudo apt install libimage-exiftool-perl` (Debian/Ubuntu).
</details>

## 3bis. Usare la GPU di un altro computer di casa o dell'ufficio

Hai un computer con una buona scheda video (per esempio un PC fisso con una RTX) e un altro senza (per esempio un portatile o un Mac con processore Intel)? Labellula sul secondo può far descrivere le foto all'Ollama del primo, nella stessa rete. Le schede, l'indice e la ricerca restano sul computer da cui lavori; al PC con la GPU arriva solo la copia ridotta delle foto, senza EXIF e GPS.

**Sul computer con la GPU** (una volta sola):
1. Installa Labellula o almeno Ollama e il modello: `ollama pull qwen3-vl:8b-instruct` e `ollama pull bge-m3`.
2. Fai ascoltare Ollama sulla rete:
   - Windows: imposta la variabile d'ambiente utente `OLLAMA_HOST` = `0.0.0.0` (in PowerShell: `setx OLLAMA_HOST 0.0.0.0`), poi esci e riapri Ollama dall'icona vicino all'orologio;
   - macOS: `launchctl setenv OLLAMA_HOST 0.0.0.0` e riapri Ollama;
   - Linux (servizio systemd): `sudo systemctl edit ollama` e aggiungi `[Service]` più `Environment="OLLAMA_HOST=0.0.0.0"`, poi `sudo systemctl restart ollama`.
3. Lascia passare la porta **11434** nel firewall, **solo** dal computer che la userà (Windows, PowerShell da amministratore):
   `New-NetFirewallRule -DisplayName "Ollama da Labellula" -Direction Inbound -Protocol TCP -LocalPort 11434 -RemoteAddress 192.168.1.30 -Action Allow`
   (al posto di 192.168.1.30 l'indirizzo dell'altro computer).
4. Annota l'indirizzo IP di questo computer: Windows `ipconfig` (riga "Indirizzo IPv4"), macOS e Linux `ip a` o Impostazioni › Rete.

**Sul computer senza GPU**, il modo più semplice è dalla pagina: **＋ Descrivi foto** › campo **Ollama su:** › scrivi l'indirizzo del computer con la GPU (per esempio `192.168.1.20`) › **Prova**. Compare la conferma, con la versione di Ollama e i modelli disponibili, oppure il motivo per cui non risponde. Se va bene, **Usa**: l'indirizzo viene salvato in `config.yaml` (con copia `.bak`) e vale anche per la ricerca per significato. Per tornare all'Ollama del tuo computer, svuota il campo e premi **Usa**.

Gli indirizzi su internet (pubblici) vengono segnalati: Ollama non ha password, quindi non va esposto su internet. Se il computer con la GPU è lontano, usa una VPN (Tailscale, WireGuard) e il suo indirizzo privato.

In alternativa, dal terminale, nella cartella di Labellula:
```sh
python -m labellula usa-ollama 192.168.1.20          # l'indirizzo del computer con la GPU
```
(su macOS e Linux: `.venv/bin/python -m labellula usa-ollama 192.168.1.20`). Il comando prova la connessione, elenca i modelli che vedono le immagini e aggiorna `config.yaml`. Poi riapri Labellula: nella finestra **＋ Descrivi foto** compare l'indirizzo dell'Ollama usato. Per tornare all'Ollama locale: `usa-ollama locale`.

**Attenzione.** Ollama non ha password: chiunque raggiunga la porta 11434 può usare la scheda video (e gestire i modelli). Per questo la regola del firewall va limitata al solo computer che serve, e mai su reti pubbliche. Le foto ridotte viaggiano in chiaro nella rete locale.

## 4. Configurazione

Al primo avvio `config.yaml` viene creato copiando `config.example.yaml` (Git non lo carica mai su GitHub: resta tuo).
La cartella delle foto si può scegliere dalla pagina (**＋ Descrivi foto › Imposta come archivio**) oppure a mano:

```yaml
archivio:
  radice: "D:/Foto"          # la cartella che contiene tutte le tue foto
```

Le voci più utili:

| Voce | A cosa serve |
|---|---|
| `archivio.estensioni` | formati delle foto: JPG, PNG e **HEIC/HEIF** (iPhone e molti Android; serve il pacchetto `pillow-heif`, installato dall'installatore). Le HEIC si vedono in tutti i browser: la pagina le converte al volo |
| `archivio.salta_cartelle` | cartelle da non elaborare (nomi, senza maiuscole) |
| `schede.cartella_txt` | `_txt` (visibile, predefinita) o `.txt` (nascosta: su macOS e Linux da sola, su Windows con l'attributo «nascosto»). L'installatore lo chiede; per cambiare dopo, senza rifare le schede: `python -m labellula cartella-schede nascosta` (o `visibile`) rinomina le cartelle in tutto l'archivio |
| `descrizione.lingua` | lingua delle schede: `it`, `en`, `fr`, `de`, `es`; si cambia anche dal menu della lingua in alto nella pagina (vale per la pagina e per le nuove schede). Per riscrivere le schede esistenti nella nuova lingua: «＋ Descrivi foto» › «Aggiorna» |
| `descrizione.prompt` | `v5` (predefinito) o `v4` |
| `descrizione.contesto` | chi scatta e cosa fotografa di solito, in una frase. Aiuta il modello, ma lo condiziona: lascialo vuoto se l'archivio è vario |
| `descrizione.categorie` | l'elenco fisso di categorie tra cui il modello sceglie |
| `descrizione.luoghi_noti` | nomi delle tue cartelle che solo tu sai spiegare, es. `"Casa": "abitazione a Pavia"` |
| `dati.cartella` | dove stanno indice di ricerca e miniature (si ricreano sempre). Relativo = accanto a `config.yaml`; anche assoluto, con `~` o variabili, es. `~/.local/share/labellula` o `%LOCALAPPDATA%/Labellula`. Le schede non sono qui: stanno accanto alle foto |
| `server.indirizzo` | `127.0.0.1` = solo questo PC (consigliato) |
| `servizio.url_acquisto`, `servizio.url_donazioni` | link dei pulsanti dell'elaborazione remota e delle donazioni |
| `volti.attivo` | modulo volti, spento di default |

Anche la pagina web può cambiare `archivio.radice` (pulsante **Imposta come archivio**): prima salva una copia `config.yaml.bak-AAAAMMGG-hhmmss`.

**Spostare o rinominare la cartella delle foto.** Le schede sono file di testo nella cartella `_txt` accanto alle foto, quindi si spostano con loro. Dopo lo spostamento la pagina avvisa che l'archivio non c'è più: **＋ Descrivi foto** › scegli la nuova posizione › **Imposta come archivio**. L'indice viene ricostruito dalle schede, senza rifarle e senza spendere crediti. Attenzione alle cartelle temporanee (`/tmp`, la cartella Download svuotata in automatico): se il sistema le cancella, con le foto spariscono anche le schede.

## 5. Primo uso dalla pagina web

1. Avvia con il collegamento sul desktop, oppure `python -m labellula server`. Si apre <http://localhost:8765>.
   Al primo avvio Labellula crea da solo `config.yaml` (copiando l'esempio) e l'indice di ricerca, anche vuoto.
2. Clic su **＋ Descrivi foto**:
   - scegli la cartella (⬆ per salire, clic per entrare, oppure scrivi il percorso e **Vai**);
   - **Conta le foto** dice quante foto mancano e quanto tempo serve;
   - spunta **Prova: solo le prime 20 foto** e premi **Avvia la descrizione**.
3. La barra gialla mostra l'avanzamento: foto in corso, modello e versione del prompt, ultima scheda scritta, tempo che manca. **Ferma** si ferma alla foto successiva: rilanciando, si riparte da dove eri.
   - **Modello**: si sceglie tra i modelli di Ollama installati che sanno guardare le immagini; ogni scheda riporta il modello che l'ha scritta (lo vedi anche nel piè di pagina della ricerca).
   - **Aggiorna**: riscrive solo le schede fatte con un prompt più vecchio. **A lotti**: una sottocartella alla volta, con la ricerca aggiornata dopo ognuna; consigliato per gli archivi grandi.
   - Durante un lavoro Windows non va in sospensione (senza cambiare le impostazioni del risparmio energetico).
4. Alla fine la ricerca si aggiorna da sola. Se la cartella è fuori dall'archivio, **Imposta come archivio**.
5. Cerca. Clic su una foto: scheda completa, **Foto simili**, **Stessa cartella**, **Copia scheda**, **Correggi**; frecce ← → per scorrere.
6. **Chiedi**: scrivi una domanda nel campo di ricerca («quando siamo stati a Torino?») e premi **Chiedi** (§6).
7. Filtri: **Risoluzione** (fino a 1, 1–3, 3–6, 6–10, oltre 10 megapixel) e **Nitidezza** (nitide, poco nitide, sfocate o mosse: una stima indicativa) aiutano a scegliere le foto migliori da pubblicare o da riacquisire.
   **Strumento** (0.4.0) raggruppa le foto per ciò che le ha scattate, letto dai dati EXIF: 📱 telefoni e tablet, 📷 fotocamere,
   🔭 telescopi, 🚁 droni, 🎥 action cam, 🖨️ scanner, 🌡️ termocamere. Si sceglie un modello preciso («📱 Apple iPhone 12 Pro Max»)
   o tutto un tipo («Tutti: telefoni e tablet»); nella scheda la riga **Strumento** è un pulsante che mostra tutte le foto
   di quello strumento. I nomi vengono ripuliti («NIKON CORPORATION NIKON D750» → «Nikon D750»).
8. Altri strumenti: **Solo da verificare** (schede con dubbi del modello), **☆ Salva ricerca**, **Esporta CSV**, **?** per l'aiuto.
9. **Chiudere.** Quando chiudi il browser, Labellula si chiude da sola dopo 3 minuti (se non sta descrivendo foto).
   Per chiuderla subito: **⏻ Chiudi Labellula** in fondo alla pagina. Si riapre con l'icona sul desktop. Con l'accesso
   da telefono e tablet attivo resta sempre accesa; `server.chiusura_automatica_minuti: 0` la tiene sempre accesa.

## 6. Uso dalla riga di comando

```powershell
python -m labellula descrivi --limite 20      # prova su 20 foto dell'archivio
python -m labellula descrivi                  # tutto l'archivio (si interrompe con Ctrl+C e si riprende)
python -m labellula descrivi --cartella "D:/Foto/2024"   # solo una cartella
python -m labellula descrivi --aggiorna       # riscrive solo le schede fatte con un prompt più vecchio (riprende da dove era)
python -m labellula descrivi --rifai          # riscrive tutte le schede
python -m labellula descrivi --modello gemma3:12b --limite 20   # prova un altro modello Ollama con la visione
python -m labellula indicizza                 # indice per parole (secondi)
python -m labellula vettori                   # ricerca per significato (GPU; poi solo le schede nuove)
python -m labellula server [--porta 8765] [--non-aprire]
python -m labellula chiedi "quando siamo stati a Torino?"   # domanda all'archivio, con le foto citate
python -m labellula xmp                       # file XMP accanto alle foto (digiKam, darktable, Bridge…)
python -m labellula iccd --scheda F           # bozza ICCD scheda F (fotografia) in bozza_iccd_f.csv
python -m labellula iccd --scheda PST         # bozza ICCD scheda PST (oggetti scientifici e tecnologici)
python -m labellula doppioni                  # foto quasi uguali e la più nitida di ogni gruppo (doppioni.csv)
python -m labellula valuta prepara --quante 200   # set di riferimento da valutare a mano (valutazione.csv)
python -m labellula valuta riepilogo          # punteggio per modello
python -m labellula descrivi --modello gemma3:12b --cartella-schede _txt_gemma   # altro modello, senza toccare le schede
```

**Correggere le schede.** Nella scheda di una foto, **Correggi**: titolo, descrizione, testi, luogo, occasione,
categoria e parole chiave. La scheda riceve nel piè la riga «Corretta a mano» e da quel momento `--aggiorna` e
`--rifai` non la riscrivono (per farla rifare all'AI, cancella il file della scheda). Dal computer con Labellula
puoi anche spiegare un nome delle tue cartelle: viene aggiunto a `luoghi_noti` in `config.yaml` e vale per le
schede successive.

**Chiedi.** Scrivi una domanda nel campo di ricerca e premi **Chiedi**: Labellula cerca le schede pertinenti e
un modello risponde usando solo quelle, con i numeri delle foto citate. Il modello è quello di Ollama (anche di un
altro PC della rete) indicato da `modello.domande` in `config.yaml` (vuoto = lo stesso che descrive le foto).

**XMP.** `xmp` scrive `FOTO.xmp` accanto a ogni foto (il file della foto non viene toccato) con titolo, descrizione,
parole chiave e categoria, luogo e testo alternativo: li leggono digiKam, darktable, Adobe Bridge, Photo Mechanic e
gli altri programmi che usano i file XMP «sidecar». Un `.xmp` scritto da un altro programma non viene mai modificato.

**Bozze ICCD** per musei e archivi: vedi §13.

Tutti i comandi accettano `--config altro.yaml`. Gli errori finiscono in `dati/descrizione_errori.log`,
le schede in cui il modello si è ripetuto in `dati/descrizione_da_verificare.txt`.

## 7. Le schede

Per `D:/Foto/2024/2024-02-04 gara karate Torino/DSCF4846.JPG` la scheda è
`D:/Foto/2024/2024-02-04 gara karate Torino/_txt/DSCF4846.txt`:

```
TITOLO: Gara di karate a Torino con bambini e allenatori
DESCRIZIONE: ...
TESTI VISIBILI: ...
LUOGO E PERIODO: Torino, Provincia di Torino, Piemonte (dalla cartella); 4 febbraio 2024, pomeriggio (da EXIF)
OCCASIONE: gara di karate (dalla cartella)
CATEGORIA: famiglia-e-amici
PERSONE: ...
ASPETTI FOTOGRAFICI: ...
PAROLE CHIAVE: ...
DUBBI: nessuno

---
File: DSCF4846.JPG
Data: 04/02/2024 15:12 (da EXIF)
Fotocamera: FUJIFILM X-T4
Indizi dalle cartelle: data 04/02/2024 (confermata dall'EXIF); luogo Torino, ... (presunto)
Qualità: 26,1 MP (oltre 10 MP), nitida
Generato con: qwen3-vl:8b-instruct (prompt v5.5)
```

- Le schede sono testo semplice UTF-8: si possono leggere, correggere a mano e copiare con le foto.
- Ogni informazione su luogo e data riporta la fonte: EXIF, GPS, cartella, nome del file, immagine.
- **Qualità**: risoluzione in megapixel con la sua classe e una stima della nitidezza (nitida, poco nitida, sfocata o mossa); servono anche ai filtri della pagina.
- Con il profilo «museo» c'è anche la sezione **OGGETTO** con la terminologia catalografica (§13).
- Due foto con lo stesso nome ed estensione diversa nella stessa cartella (`IMG_1.jpg`, `IMG_1.png`) condividono il nome della scheda: oggi la seconda viene saltata e segnalata.

### Chi scrive cosa (0.4.0, prompt v6)

Dalla 0.4.0 la scheda è scritta a due mani. Quello che si può ricavare senza scheda video lo calcola **il processore**; al modello resta solo ciò che richiede di «guardare» la foto.

| Sezione | Chi la scrive |
|---|---|
| LUOGO E PERIODO | processore: GPS, EXIF, nomi di cartelle e file (con la fonte) |
| OCCASIONE | processore: il nome della cartella |
| SOGGETTI | processore: cosa c'è nella foto e, se si riconosce, quale (SigLIP, in locale) |
| PERSONE | processore: quanti volti riconoscibili (OpenCV YuNet, in locale) |
| ASPETTI FOTOGRAFICI | processore: selfie, ritratto, gruppo, panoramica, notturna, flash, formato, qualità, esposizione |
| piè di pagina tecnico | processore: EXIF, misure, hash, indizi dalle cartelle |
| TITOLO, DESCRIZIONE, TESTI VISIBILI, CATEGORIA, PAROLE CHIAVE, OGGETTO, DUBBI | modello (scheda video, altro PC o elaborazione remota) |

- Senza scheda video la parte del processore basta già per cercare per data, luogo, occasione e numero di persone: `python -m labellula.processore [cartelle]` (circa 9 foto al secondo con 12 processi; nessun modello, nessun dato fuori dal computer).
- Le due parti si scrivono in momenti diversi e in qualunque ordine: ognuno crea la scheda se manca, compila solo le proprie sezioni e salta la foto se la sua parte c'è già. Un file `.lock` accanto alla scheda evita che si scrivano insieme.
- Ogni parte si firma nel piè di pagina: «Analizzato con: processore (…; analisi a3) · Labellula 0.4.0» e «Generato con: qwen3-vl:8b-instruct (prompt v6.0) · Labellula 0.4.0»; la riga «Labellula:» dice l'ultima versione che ha scritto la scheda.
- Le schede delle versioni precedenti (prompt v3, v4, v5) restano valide: il processore aggiunge solo le sezioni che mancano; quando il modello le riscrive con la v6, la parte del processore viene ricalcolata. Le schede corrette a mano non si toccano mai.
- **Convertire le schede vecchie senza rifare le descrizioni**: `python -m labellula.processore [cartelle] --converti --copia CARTELLA`. Titolo, descrizione, testi, categoria, parole chiave e dubbi restano quelli del modello; luogo, occasione, persone, aspetti e dati tecnici li ricalcola il processore. La vecchia sezione PERSONE (chi c'è e cosa fa) passa in fondo alla DESCRIZIONE, così non si perde. La scheda prende la riga «Convertita: da prompt v5.5 a v6 …»; in `--copia` resta la scheda com'era, con lo stesso percorso. `--prova` conta soltanto. Le schede corrette a mano non si toccano.
- OCCASIONE usa la cartella più interna che dica qualcosa: le cartelle generiche («iPhone», «Download», «WhatsApp Images», «100APPLE», «Famiglia»…) non sono occasioni.
- **SOGGETTI** (dalla 0.4.0): il processore guarda la foto con SigLIP, un piccolo modello che confronta l'immagine con delle frasi, e scrive cosa c'è: «cane (Beagle); fiori (girasole, probabile); spiaggia». Funziona in due passi: lo **smistatore** riconosce circa 30 classi (cane, gatto, uccello, fiori, alberi, auto, moto, mezzi da lavoro, computer, calcolatrici e macchine da scrivere, aereo, barca, treno, spiaggia, montagna, tramonto, chiesa, documento…) e solo per le classi trovate si apre il **pacchetto** con i nomi precisi (razze di cani e gatti, fiori, alberi, uccelli, insetti, marche e modelli di auto e moto, carrelli elevatori e mezzi da cantiere, computer d'epoca, calcolatrici, macchine da scrivere e da ufficio). Il nome si scrive solo se prevale sugli altri; «probabile» se non è sicuro. Per computer, macchine da ufficio, auto e moto (molti modelli simili) serve più sicurezza e il nome resta sempre «probabile».
  - Gira solo sul processore, senza scheda video: circa 0,1–0,2 s per foto e 210 MB di modelli, scaricati una volta sola nella cartella dei modelli (con verifica sha256). Sul 3080 Ti, con 6 processi, da 2,3 a 1,4 foto al secondo.
  - I soggetti entrano nella ricerca insieme alle parole chiave. Gli screenshot si saltano.
  - Per ogni foto si conserva il «vettore» SigLIP (1,5 KB) in `vettori-soggetti.sqlite` nella cartella dei dati (`--vettori FILE` per cambiarlo): servirà per cercare foto simili e per riconoscere nuovi soggetti senza riaprire le foto.
  - Si spengono con `soggetti: attivi: false` nel config o con `--senza-soggetti`.
- Il modello scrive circa il 30% in meno: sullo stesso PC una foto passa da circa 11 a circa 8 secondi.
- `prompt: "v5"` nel config vale ora v6 (la scheda divisa); per tornare alla scheda scritta tutta dal modello usa `prompt: "v5.5"`.

## 8. Dare buoni nomi alle cartelle

Il modello legge i nomi delle cartelle e Labellula li **verifica** prima di passarglieli:
- **data**: `2024-02-04`, `20240204`, `2024-02` o `2024` all'inizio del nome; confrontata con la data EXIF
  (stesso giorno = confermata; fino a 45 giorni dopo o 15 prima = coerente; altrimenti in contrasto);
- **luogo**: nomi di località con l'iniziale maiuscola (`Torino`, `Castel San Giovanni`, `Ginevra`), cercati in un elenco
  offline di circa 145.000 località e confrontati con il GPS (entro 30 km = confermato);
- **evento e persone**: il resto del nome (`gara karate`, `compleanno Anna`) arriva al modello come informazione presunta.

Esempi efficaci: `2024/2024-08-11 vacanza Olanda Belgio Francia/2024-08-23 Ginevra/`, `2022-03-19 gara ciclistica Milano Sanremo`.
I nomi che nessun elenco conosce (`Casa`, il nome di un'azienda) si spiegano in `luoghi_noti`.
Lo stesso vale per i **paesi con meno di 1.000 abitanti**, che l'elenco offline non contiene: per esempio
`"Fototrappola Gentè": "Genté, Charente, Francia"`.

Le cartelle che non dicono né il luogo né l'evento vengono ignorate (ne resta solo l'eventuale data): marche e
dispositivi (`Canon`, `Nikon`, `Apple`, `iPhone`, `Pixel`, `DJI`, `Drone`, `Telefono`), cartelle dei programmi
(`DCIM`, `100APPLE`, `Screenshots`, `WhatsApp Images`, `Download di Amazon Photos`) e raccolte generiche
(`Varie`, `Backup`, `Famiglia`). Prima una cartella `Canon` poteva essere scambiata per il comune francese di Canon.
I nomi dei file esportati da Apple Foto (`29F7566D-FB49-…_1_102_o.jpeg`) non vengono più presi per descrizioni.

## 9. Aggiornare Labellula

```powershell
cd labellula
git pull
.venv\Scripts\python -m pip install -r requirements.txt    # senza .venv (installazioni fino alla 0.3): python -m pip …
```
Oppure scarica di nuovo lo ZIP e rilancia l'installatore: dalla 0.4.4 cerca la cartella della versione precedente e propone di recuperare
albero di famiglia, volti, indice e `config.yaml` (la cartella vecchia viene solo letta). Se non la trova:
`.venv/bin/python -m labellula.recupero --da CARTELLA-VECCHIA` (Windows: `.venv\Scripts\python`). Non cancellare la cartella vecchia prima di
aver ritrovato tutto.
Su Linux e macOS `sh avvia-labellula.sh` aggiorna da solo le librerie quando servono. L'indice di ricerca, se la versione nuova lo richiede, si ricostruisce da solo al primo avvio.

Le schede già scritte restano valide. Per applicare il prompt nuovo: **＋ Descrivi foto** › spunta **Aggiorna le schede fatte con un prompt più vecchio**, oppure `python -m labellula descrivi --aggiorna` (le schede corrette a mano non vengono mai riscritte).

### Che versione ho? Ci sono aggiornamenti?
- La versione in uso è scritta in fondo alla pagina («Labellula 0.3.1»), nella prima riga del registro del server e con `python -m labellula --version`. Ogni scheda riporta anche la versione che l'ha scritta (riga «Labellula:» in fondo).
- Una volta al giorno Labellula chiede a GitHub qual è l'ultima versione pubblicata: se è più nuova, la pagina lo dice con il link alle novità. A GitHub arriva solo la richiesta, nessun dato su foto o schede. Per spegnere il controllo: `aggiornamenti.controlla: false` in `config.yaml`.
- Come leggere i numeri: **0.3.x** sono correzioni e piccole aggiunte, si aggiorna senza pensarci; **0.4** porta funzioni nuove: conviene leggere le [novità](../CHANGELOG.md) prima di aggiornare.

## 10. Problemi frequenti

| Problema | Soluzione |
|---|---|
| "Ollama non risponde" | avvia Ollama (menu Start) e riprova; verifica con `ollama list` |
| "Modello non trovato" | `ollama pull qwen3-vl:8b-instruct` |
| La pagina non si apre | guarda `dati\server_errori.log`; la porta 8765 potrebbe essere occupata: `--porta 8766` |
| "Indice non trovato" | `python -m labellula indicizza` |
| Ricerca per significato non disponibile | `ollama pull bge-m3` e `python -m labellula vettori` |
| Molto lento | il modello sta girando sulla CPU: controlla la GPU con `ollama ps` (colonna PROCESSOR) |
| Le date sono sbagliate | l'orologio della fotocamera era sbagliato: la scheda lo segnala ("in contrasto") |
| Dopo un aggiornamento qualcosa «non è disponibile» o «non trovato» | è ancora aperta la versione precedente: chiudi e riapri Labellula con l'icona (lo fa da sola); in alternativa riavvia il computer |
| Qualcosa non va e non sai cosa | `python -m labellula diagnosi --cartella "percorso"` (su Mac e Linux `.venv/bin/python …`): elenca Python, Pillow, supporto HEIC, estensioni, archivio, Ollama, server aperto e quante foto di ogni formato ci sono nella cartella. Fotografa il risultato e mandalo |
| Le foto `.heic` non compaiono | rilancia l'installatore (aggiunge `pillow-heif`) e riapri Labellula. Sul Mac la libreria di Foto (`Libreria Foto.photoslibrary`) ha cartelle senza nomi utili: meglio esportare le foto in cartelle (Foto › File › Esporta) |
| Il modello vede sempre le stesse cose | togli o riduci `descrizione.contesto` |
| Voglio provare un altro modello | `ollama pull <nome>` di un modello con la visione (es. `gemma3:12b`, `qwen2.5vl:7b`), poi sceglilo in **Descrivi foto** o usa `--modello`; prova su 20 foto e confronta |

## 11. Privacy e sicurezza

- In locale le foto non lasciano mai il PC. Al modello arriva solo una copia ridotta (1344 px) **senza EXIF e GPS**.
- La pagina risponde solo a `localhost`. Le richieste che avviano lavori o cambiano la configurazione richiedono
  un'intestazione speciale e un Host locale, così un sito esterno aperto nel browser non può usarle.
- **Telefono e tablet**: dalla pagina, **? › Telefono e tablet**, scegli una password e premi *Attiva*; poi chiudi e riapri Labellula. Dal telefono, sulla stessa Wi-Fi, apri l'indirizzo che compare (per esempio `http://192.168.1.20:8765`) e inserisci la password. In alternativa: `python -m labellula rete attiva`.
  - Da questo computer la password non serve; dagli altri dispositivi sì, e senza password l'accesso resta chiuso.
  - La password è salvata solo come impronta (PBKDF2); dopo 5 tentativi sbagliati si aspetta sempre di più.
  - Dal telefono si cerca, si guardano le foto e si possono descrivere le cartelle dell'archivio. Le impostazioni (archivio, Ollama, lingua, rete) si cambiano solo dal computer con Labellula, e il resto del disco non è visibile.
  - Il collegamento nella rete di casa non è cifrato (http): non usarlo su reti pubbliche e non aprire la porta 8765 verso internet.
  - La prima volta il firewall di Windows o macOS chiede il permesso: consentilo sulle reti **private**.
- `config.yaml`, gli indici (`dati/`), le schede e i registri dei volti sono esclusi da Git.
- L'unico contatto verso internet in uso locale è il controllo degli aggiornamenti, una volta al giorno, verso GitHub (§9): nessun dato su foto o schede; si spegne con `aggiornamenti.controlla: false`.

## 12. Famiglia: volti, albero genealogico e parentele (0.4.0)

Dalla pagina di ricerca, il pulsante **👪 Famiglia** apre la sezione per riconoscere le persone di famiglia nelle foto.
Tutto avviene sul tuo PC, usando solo il processore (OpenCV, modelli YuNet e SFace di OpenCV Zoo, circa 40 MB
scaricati la prima volta). I passi:

1. **Cerca i volti nelle foto**: Labellula guarda tutte le foto dell'archivio e annota dove sono i volti.
   Con decine di migliaia di foto ci vogliono ore; si può fermare e riprendere, le foto già viste vengono saltate.
2. **Le persone**: domande guidate, una alla volta: tu, il coniuge, i figli, i genitori (tuoi e del coniuge),
   fratelli e sorelle, i nonni e altre persone (zii, cugini, amici). Basta nome e anno di nascita (o la data
   precisa). Ne esce l'albero di famiglia, in due viste: **🌳 Albero**, il grafico con le linee che uniscono
   genitori e figli e le coppie (si ingrandisce e rimpicciolisce con − e ＋, parte centrato su di te), ed
   **☰ Elenco**, le carte per generazione. Un clic su una persona (o Invio) per correggerla, aggiungere
   legami, vedere e togliere i suoi volti confermati.
3. **Chi è?**: i volti che si somigliano e ricorrono in più cartelle vengono mostrati a gruppi; tu dici chi è.
   Un clic su un volto lo esclude dal gruppo. «Non è di famiglia» segna gli estranei (si possono rivedere).
4. **Controlla**: Labellula riconosce tutti nell'archivio e ti mostra i volti di cui è meno sicura («È Paolo?»).
5. **Aggiorna le schede**: in fondo a ogni scheda va la riga
   «Persone riconosciute: Paolo (figlio, 9 anni); Anna (moglie, 43 anni)», con la parentela rispetto a te e l'età
   alla data della foto. La ricerca trova per nome e per parentela, e il filtro «Persona» vale a ogni età.
   Si può rifare quando vuoi: le schede si aggiornano, non si duplicano. Le foto non vengono mai toccate.

Albero (`albero.json`), conferme (`conferme.json`) e volti (`volti.sqlite`) stanno nella cartella `volti.cartella_db`
di `config.yaml` (se vuota, `dati/volti`), con copie automatiche `.bak` a ogni modifica. I nomi delle persone
riconosciute vanno anche nel registro `labellula_identita.json` nella radice dell'archivio.
I volti sono dati biometrici, dati particolari secondo il GDPR (art. 9): restano sempre sul tuo PC e non partono
mai, neanche con l'elaborazione remota o con l'Ollama di un altro computer. La sezione Famiglia non usa la rete
(solo lo scaricamento dei due modelli da GitHub, la prima volta). La pagina lo ricorda con un avviso, che si
chiude con «Ho capito» e si riapre da «Privacy dei volti» in fondo alla pagina.

**Requisiti.** Non serve una scheda video, e la sezione Famiglia è inclusa nella versione gratuita. Bastano un PC
con 4 GB di memoria e un processore di questi anni. La ricerca dei volti usa metà dei core del processore e fa
qualche foto al secondo: su un PC da tavolo con 16 core circa 9 foto al secondo, su un portatile con 4 core
qualche foto al secondo. Con decine di migliaia di foto conviene lasciarla lavorare una notte; le volte successive
guarda solo le foto nuove.

**Nomi nella ricerca.** «Aggiorna le schede» scrive i nomi solo nelle schede che esistono già, cioè nelle foto già
descritte. Albero, «Chi è?» e «Controlla» funzionano anche senza schede. Per cercare per nome tutte le foto, però,
prima vanno descritte: con una scheda video, con l'Ollama di un altro PC o con l'elaborazione remota. Quest'ultima
riceve la foto per descriverla, ma non riconosce nessuno: le istruzioni le vietano di dare nomi alle persone.

**Foto di altre persone.** Per le foto della propria famiglia vale l'uso personale. Chi cataloga foto di altre
persone (un'associazione, un archivio, un museo) deve prima avere il loro consenso. Per cancellare albero, conferme
e volti basta eliminare la cartella `volti.cartella_db`.

### 📖 Libro: la cartella di appoggio del fotolibro

Il pulsante **📖 Libro** (con il numero di foto scelte) apre `libro.html`. Nella ricerca, passando sopra una foto compare **＋📖**, e nella scheda aperta c'è **＋ Libro**: la foto viene **copiata** nella cartella del libro con data e ora di scatto all'inizio del nome, così la cartella è già in ordine. Gli HEIC diventano JPG; l'originale non si tocca.
- La cartella si sceglie nella pagina (`libro.cartella` nel config; predefinita Documenti/«Libro - foto scelte»); non può mai stare dentro l'archivio delle foto. Ogni cartella è un libro; contano anche le foto copiate a mano.
- Le foto tolte vanno in `_tolte` (non si cancella niente). **Prepara la stampa** copia tutto in «Da stampare», numerato 001, 002… in ordine di data, pronto per il sito del fotolibro.
- **Importa la scelta** aggiunge le foto scelte nella pagina `_sfoglia.html` di un Libro del tempo (`scelta_stampa.csv`).

## 13. Catalogazione per musei e archivi: schede ICCD F e PST

In Italia i beni culturali si catalogano con gli standard dell'**ICCD** (Istituto Centrale per il Catalogo e la
Documentazione, Ministero della Cultura): ogni tipo di bene ha la sua **scheda**, con paragrafi, campi e sottocampi
identificati da sigle di quattro lettere (TSK, OGTD, SGTI…), vocabolari e campi obbligatori. Le schede alimentano il
Catalogo generale dei beni culturali (SIGECweb) e sono il riferimento anche per musei, archivi e fondi privati.

Compilare una scheda è un lavoro lungo, e per le fotografie e per le collezioni tecnologiche la parte più lenta è
proprio quella che Labellula fa già: guardare l'immagine, descriverla, trascrivere le scritte, ricavare data e luogo
dai metadati. **Labellula trasforma le sue schede in bozze di schede ICCD versione 4.00**, con le sigle e i
vocabolari della normativa, e dice per ogni bozza quali campi obbligatori restano da completare.

### Il profilo «museo»

Per musei, archivi e collezioni conviene il profilo **museo** (l'installatore lo chiede; dopo:
`python -m labellula profilo museo`, e `profilo generale` per tornare indietro). Ogni nuova scheda ha in più la
sezione **OGGETTO**, quando la foto documenta un oggetto, scritta con la terminologia della catalogazione:

```
OGGETTO: Definizione: oscilloscopio digitale; Denominazione: LeCroy WaveAce 214; Costruttore: LeCroy;
Materia: plastica, metallo; Tecnica: non determinabile; Datazione: 2010 circa (da modello noto)
```

- **Definizione**: la tipologia generica al singolare, come nei vocabolari ICCD («calcolatore elettronico da
  tavolo», «macchina per scrivere»), non il nome commerciale; **Denominazione**: il nome o il modello.
- **Datazione** con il criterio tra parentesi (da iscrizione, da modello noto, da confronto).
- Nell'esportazione **PST** questi valori vanno in OGTD, OGDN, AUTN (ruolo «costruttore»), MTCM, MTCT e nella
  cronologia (DTZG, DTSI/DTSF, DTM), sempre segnalati come proposte da verificare con l'oggetto davanti.

Le schede fatte prima di cambiare profilo hanno l'etichetta senza «+museo»: «＋ Descrivi foto» › «Aggiorna» le rifà.
Archivi di famiglia e aziendali restano con il profilo **generale**, senza la sezione OGGETTO.

### Quale scheda

| | **F – Fotografia** | **PST – Patrimonio scientifico e tecnologico** |
|---|---|---|
| Il bene catalogato è | la fotografia stessa | l'oggetto fotografato (computer, strumento, macchina) |
| Esempi | archivi e fondi fotografici, fototeche, giornali e riviste, studi fotografici, archivi di famiglia donati | musei della scienza e della tecnica, collezioni universitarie, musei d'impresa, ctrlalt.museum |
| La foto finisce in | è il bene: soggetto, titolo, luogo e data della ripresa, dati tecnici del file | documentazione fotografica (FTA) dell'oggetto |
| Comando | `iccd --scheda F` | `iccd --scheda PST` |

### Cosa compila Labellula

**Scheda F**

| Sigla | Campo ICCD | Da dove viene |
|---|---|---|
| TSK, LIR | Tipo scheda, livello | «F», «I» (inventario: il livello di una bozza) |
| OGTD, QNTN | Definizione, quantità | «fotografia digitale», 1 |
| SGTI, SGTD | Soggetto: identificazione, indicazioni | titolo e descrizione della scheda di Labellula |
| SGLA, SGLS | Titolo attribuito e sua fonte | titolo; «del catalogatore (titolo proposto da Labellula, da verificare)» |
| DTZG, DTSI, DTSF, DTM, DTT | Cronologia e motivazione | anno dalla data EXIF («analisi tecnica») o dal nome della cartella («documentazione»), secolo nel vocabolario chiuso (XX, XXI) |
| LRD, LRO | Data e occasione della ripresa | data EXIF (AAAA/MM/GG), occasione della scheda |
| LRCS, LRCR, LRLT | Luogo della ripresa | dal GPS: Stato, regione, località più vicina (da verificare: il comune ISTAT può essere diverso) |
| MTX, MTCT | Colore, tecnica | «BN» o «C» guardando la foto; «fotografia digitale/ Hard-Disk» |
| FVCF, FVCP, FVCC, FVCM | Caratteristiche della fotografia digitale | formato (.jpeg, .png, .heic), software EXIF, profondità di colore, misure in pixel |
| ISEI | Iscrizioni: trascrizione | testi visibili nella foto |
| FTAN, FTAX, FTAP, FTAK | Documentazione fotografica | percorso nell'archivio, «documentazione allegata», «fotografia digitale», nome del file |
| CMPD | Anno di redazione | anno corrente |
| OSS | Osservazioni | dichiarazione di bozza con il modello usato, luogo e periodo proposti, dubbi del modello, correzioni a mano |

**Scheda PST**: TSK «PST», LIR «I», CTC (parole chiave), QNTN, DES (descrizione), ISEI (marchi, modelli, matricole
leggibili nella foto: sono spesso la chiave per identificare un oggetto tecnico), FTAN, FTAX, FTAP, FTAM (didascalia),
FTAD (data della foto), FTAK, CMPD, OSS. Definizione e tipologia dell'oggetto, costruttore, datazione, materia e
misure restano a chi cataloga, con l'oggetto davanti: una fotografia non basta a stabilirle con certezza.

### I dati del tuo ente, una volta sola

I valori uguali per tutte le schede si scrivono in `config.yaml`, sezione `iccd`, con le sigle ICCD; valgono per
tutte le bozze e prevalgono sui valori proposti:

```yaml
iccd:
  NCTR: "03"                     # codice Regione
  ESC: "S123"                    # ente schedatore (codice ICCD)
  ECP: "S123"                    # ente competente per tutela
  PVCS: "Italia"
  PVCR: "Lombardia"
  PVCP: "PV"
  PVCC: "Pavia"
  LDCT: "museo"
  LDCN: "ctrlalt.museum"
  CMPN: "Cognome, Nome"           # responsabile ricerca e redazione
  FUR: "Cognome, Nome"           # funzionario responsabile
```

### Come si usa

```sh
python -m labellula iccd --scheda F                         # bozza_iccd_f.csv: una riga per foto
python -m labellula iccd --scheda PST --cartella "D:/Museo/Commodore"
python -m labellula iccd --scheda F --formato testo         # bozza_iccd_f.txt: schede con paragrafi e sigle
```

- **CSV** (Excel, LibreOffice): una colonna per sottocampo, intestata «SIGLA - Nome», con `*` se obbligatorio; l'ultima
  colonna, **DA_COMPLETARE**, elenca le sigle obbligatorie ancora vuote.
- **Testo**: ogni scheda con i paragrafi (CD, OG, SG, DT, LR, MT…) e i campi come negli esempi delle norme ICCD;
  `[da compilare]` accanto agli obbligatori vuoti. Comodo da leggere, verificare e ricopiare.

Flusso consigliato: 1) descrivi le foto; 2) correggi le schede sbagliate dalla pagina (**Correggi**); 3) scrivi la
sezione `iccd` di `config.yaml`; 4) esporta; 5) chi cataloga controlla, completa e porta le schede nel proprio
sistema (SIGECweb o altro). Labellula non invia nulla al Catalogo generale.

### Limiti da conoscere

- Sono **bozze**: livello inventario (LIR «I»), da verificare campo per campo. Il modello può sbagliare oggetti,
  luoghi e scritte; le trascrizioni (ISEI) vanno confrontate con l'immagine.
- La data EXIF è quella dell'orologio della fotocamera; per una scansione è la data della scansione, non della
  ripresa originale: in quel caso cambia OGTD (per esempio «positivo») e la cronologia.
- Il luogo del GPS è la località più vicina con più di 1000 abitanti, non necessariamente il comune ISTAT.
- I codici (NCTN, ESC, ECP) li assegna l'ICCD o l'ente: Labellula non li inventa.

### Le normative di riferimento

Per compilare e verificare le schede fanno fede i documenti ufficiali (tracciato, norme di compilazione, vocabolari):

- ICCD, [Normative di catalogazione](https://iccd.cultura.gov.it/it/normative): l'elenco completo, per tutti i tipi di bene
- ICCD, [F – Fotografia, versione 4.00](https://iccd.cultura.gov.it/it/ricercanormative/62/f-fotografia-4_00)
- ICCD, [PST – Patrimonio scientifico e tecnologico, versione 4.00](https://iccd.cultura.gov.it/it/ricercanormative/66/pst-patrimonio-scientifico-e-tecnologico-4_00)
- ICCD, [Normativa trasversale 4.00](https://iccd.cultura.gov.it/getFile.php?id=5739): paragrafi comuni (localizzazione, cronologia, documentazione, accesso ai dati, compilazione)
- ICCD, [Strumenti terminologici](https://iccd.cultura.gov.it/it/strumenti-terminologici): vocabolari e thesauri da usare nei campi a vocabolario
- IPTC, [Photo Metadata Standard](https://iptc.org/standards/photo-metadata/): i campi dei file XMP che Labellula scrive accanto alle foto

## 14. Elaborazione remota e altri motori

- `motore: "processore"` (dalla 0.4.1, predefinito senza una scheda video adatta): gratis, senza codice e senza Ollama.
  Scrive le sezioni del processore (§ «scheda a due mani»), non titolo e descrizione; i modelli dei soggetti (210 MB) si
  scaricano la prima volta. Se poi attivi un altro motore, si aggiungono le descrizioni e il resto non si rifà.
- `motore: "remoto"`: **elaborazione a crediti**, per chi non ha una scheda video adatta (anche un portatile da 16 GB).
  Dalla pagina, **Elaborazione remota** › scrivi il codice › **Usa**: compaiono i crediti rimasti e la data di scadenza del codice; **Disattiva**
  per tornare indietro. **Stato del servizio** mostra quali schede video sono accese (libera, al lavoro, in pausa, spenta), quante foto sono in coda e l'attesa stimata. Il codice è un omaggio per chi fa una donazione a ctrlalt.museum: vedi §14.1 qui sotto. Al servizio arriva solo la copia ridotta senza metadati, con un prompt senza cartelle, nomi di
  file e GPS (salvo `descrizione.percorso_al_remoto: true`); la foto non viene salvata e la scheda viene scritta sul
  tuo PC. Una foto descritta = un credito; se c'è un errore il credito non si scala.
- `motore: "openai"` con `openai_url`: qualsiasi servizio compatibile con l'API OpenAI (vLLM, LM Studio, llama.cpp,
  oai-gateway, servizi in cloud). La chiave, se serve, sta in una variabile d'ambiente il cui nome va in
  `openai_chiave_env`. Su internet il prompt non contiene cartelle, nomi di file e GPS.
- Per chi gestisce il servizio: relay e lavoratore sono in `labellula/servizio/`, l'installazione in
  `tools/servizio/LEGGIMI.md` e `tools/lavoratore_windows.ps1`. Il lavoratore tiene la GPU al massimo all'80% del
  tempo e si ferma se la scheda è troppo calda o se il PC è usato per altro.

### 14.1 Come avere un codice a crediti *(servizio sperimentale)*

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

Come vengono trattati foto, codici e suggerimenti: [Labellula e i tuoi dati](PRIVACY.md).

### 14.2 Suggerimenti

In fondo alla pagina, **💬 Suggerimenti** apre una finestra per mandare idee, errori o schede sbagliate a chi sviluppa Labellula, **senza bisogno di un account**. Partono solo il messaggio, l'email se la scrivi, la versione di Labellula, il sistema operativo e il motore in uso: mai foto, schede o nomi di cartelle. Chi ha un codice dei crediti può allegarlo: arriva **mascherato** (`LBL-XXXX…XXXX`), così chi lo riceve sa chi ricontattare ma non può usarlo. Serve internet.
