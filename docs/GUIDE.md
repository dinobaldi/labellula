# Labellula guide

This guide explains how to install and use Labellula from scratch, step by step. It is the English version of
the [Italian guide](GUIDA.md), which is the reference when the two differ. See also the [CHANGELOG](../CHANGELOG.md).

In the program, the menu at the top of the page switches the interface and the new records to English (or French,
German, Spanish). Command names and `config.yaml` keys stay in Italian: they are shown here as they are.

- [What's new in 0.4.0](#whats-new-in-040-in-short)
- [1. Requirements](#1-requirements)
- [2. Step-by-step installation (even if you have never used GitHub)](#2-step-by-step-installation-even-if-you-have-never-used-github)
- [3. Manual installation](#3-manual-installation)
- [3b. Using the GPU of another computer](#3b-using-the-gpu-of-another-computer-at-home-or-in-the-office)
- [4. Configuration](#4-configuration)
- [5. First use from the web page](#5-first-use-from-the-web-page)
- [6. Command line](#6-command-line)
- [7. The records](#7-the-records)
- [8. Naming folders well](#8-naming-folders-well)
- [9. Updating Labellula](#9-updating-labellula)
- [10. Common problems](#10-common-problems)
- [11. Privacy and security](#11-privacy-and-security)
- [12. Face module (optional)](#12-face-module-optional)
- [13. Cataloguing for museums and archives: ICCD F and PST records](#13-cataloguing-for-museums-and-archives-iccd-f-and-pst-records)
- [14. Remote processing and other engines](#14-remote-processing-and-other-engines)

## What's new in 0.4.0, in short

- **Family** (👪 button): a family tree built with guided questions, «Who is it?» to name faces, «Check» for doubtful cases; records and search show people with name, kinship and age at the date of the photo («Persone riconosciute: Marco (figlio, 9 anni)»). All local, optional, no graphics card needed (§12).
- **📖 Book**: a staging folder for your photo book, with the photos chosen in the search copied and numbered for printing; originals are never touched (§12).
- **«Device» filter**: photos by phone, camera, telescope, drone, scanner…, with an icon and the exact model (§5).
- **Result order** (relevance, date, name, folder, sharpness, resolution) and the **archive in use** always shown (§5).
- **Faster, richer records (prompt v6)**: place, occasion, people and technical data are written by the processor without a graphics card, the model writes only description and keywords (about 30% less time); a **SUBJECTS** section with breeds, flowers, birds, cars and vintage computers recognised locally. Older records are converted without redoing them (§7).
- **From Luca Salviati's tests**: 8 GB graphics cards and Apple Silicon Macs tested and supported, remote processing that loses neither records nor credits when the network drops, folders such as «Canon» or «Apple» no longer taken for places, thermal photos recognised, a `.venv` environment on Windows too (§1).
- **Version and updates**: the version is at the bottom of the page and in every record; the page tells you when a new one is out (§9).

## What's new in 0.3.0, in short

- **«museo» profile**: the installer asks whether you will catalogue the photos of a museum, an archive or a collection; every record then has an OBJECT section with cataloguing terminology, used for the draft ICCD 4.00 F and PST records (§13). Change it with `python -m labellula profilo museo` or `generale`.
- **Hidden records, if you like**: a `.txt` folder instead of `_txt` (§4); `python -m labellula cartella-schede nascosta` or `visibile` changes it later too.
- **Resolution and Sharpness filters** on the page, and a «Qualità» (quality) line at the end of every record (§5, §7).
- **Remote processing with credits** for those without a suitable graphics card, as a gift for a donation to ctrlalt.museum; the page shows credits, expiry date and which of the service's graphics cards are on, with the queue (§14).
- **💬 Feedback** at the bottom of the page: ideas and bug reports reach the developers, no account needed (§14.2).
- **More reliable records** (prompt v5.5): no guessed places, no «(from the folder)» without folders, no EXIF data repeated in the text, natural light recognised. Older records are refreshed with **Update records** (§9).
- **Easier start on Linux and macOS**: `sh avvia-labellula.sh` prepares the Python environment by itself and never closes other programs on port 8765 (§2.3, §2.4).
- **Lighter thumbnails** (WebP, about a third of the space) and an **index that rebuilds itself** after an update.
- Privacy notice: [Labellula and your data](PRIVACY.md).

---

## 1. Requirements

| | Minimum | Recommended | Tested |
|---|---|---|---|
| System | Windows 10/11, macOS 13+, Linux | | clean Windows 11, Linux, Intel macOS (26/11/2026), macOS 27 on an M2 Pro Mac (09/12/2026) |
| Graphics card | NVIDIA with 8 GB (and 16 GB of RAM), or Apple Silicon Mac with 16 GB of memory | NVIDIA with 12 GB or more | RTX 3080 Ti 12 GB, RTX 4070 Ti 12 GB, Quadro RTX 4000 8 GB, M2 Pro Mac 16 GB |
| Disk space | ~10 GB for the models, plus ~1 KB per record | SSD | |
| Software | Python 3.10+, Ollama | Git, exiftool | Python 3.11, Ollama 0.40 |

Measured on an RTX 3080 Ti: **~6 s per photo with prompt v5**, about 600 photos an hour (480 when the GPU works
at most 80% of the time, as remote processing does).
Without a graphics card Ollama still works, but much more slowly: fine only to try a few photos.

### Tests on other computers

Tests by **Luca Salviati** (09–10/12/2026) on 0.3.1, always with the same set of 28 real, mixed photos (JPG,
iPhone HEIC, PNG, night shots, trail camera, drone with thermal images), model `qwen3-vl:8b-instruct`:

| Computer | Memory used | Test (`prova`) | Average on the 28 photos | Result |
|---|---|---:|---:|---|
| MacBook Pro M2 Pro, 16 GB, macOS 27 (Ollama on the Mac) | 6.3 GB, 100% GPU (Metal) | 21–23 s | **43 s** | 28/28 |
| Windows PC with Quadro RTX 4000 **8 GB**, Ryzen 9 3950X, 128 GB RAM (Ollama over the network) | 7.66 of 8 GB, 80% GPU and 20% CPU | 22 s | **27 s** | 28/28 |
| Linux mini PC without GPU, Ryzen 5 PRO 4650GE, 12 virtual cores, 28 GB RAM | 7.1 GB of RAM, CPU only | 139 s | **5 min 14 s** | 27/28 (1 timeout at the first cold start, fixed in 0.4.0) |
| Credit-based remote processing (RTX 3080 Ti + RTX 4070 Ti) | none on the PC | — | **15 s** (median 10 s) | 24/28 (4 network timeouts, fixed in 0.4.0) |

What they show:
- **8 GB of video memory are enough** for the full model if the PC has at least 16 GB of RAM: part of the model
  runs in RAM and little is lost (27 s per photo). With games or graphics programs open the card is at its limit.
  From 0.4.0 the check recommends it by itself.
- A **16 GB Apple Silicon Mac** works first time with `sh tools/installa.sh`, even with Python 3.14; it is about
  half as fast as an NVIDIA card (43 s per photo, about 12 hours for 1,000 photos).
- **Without a graphics card** it really describes, but takes about 5 minutes per photo: fine for a few dozen photos.
  For an archive use the GPU of another computer (§3b) or remote processing (§14).
- Up to 0.3.1 `prova` measured the same photo twice and gave times about half the real ones: from 0.4.0 it
  measures three different photos.
**If you don't have a suitable GPU**, describing photos is too slow for a real archive: use the GPU of another
computer on your network (§3b) or credit-based remote processing (§14), which supports ctrlalt.museum. Search works
on any PC, even a 16 GB laptop without a graphics card.

## 2. Step-by-step installation (even if you have never used GitHub)

You don't need a GitHub account or programming skills: a browser and, once, the terminal are enough.

### 2.1 Download Labellula (same for everyone)
1. Open <https://github.com/dinobaldi/labellula>.
2. Click the green **Code** button, then **Download ZIP**.
3. Open your **Downloads** folder and extract the ZIP: the folder **`labellula-main`** appears.
   - Windows: right click on the ZIP › **Extract All…** › **Extract**.
   - macOS: double click on the ZIP.
   - Linux: right click › **Extract here** (or `unzip labellula-main.zip`).

You can move the folder wherever you like (for example to Documents), as long as you do it **before** installing.

### 2.2 Windows 10 and 11
1. Open the `labellula-main` folder. If it contains another folder with the same name (this happens with
   «Extract All»), open that one too: you are in the right place when you see **`Installa-Windows.cmd`** and the
   `tools` folder.
2. **Double click `Installa-Windows.cmd`.** A black window opens with the installer's questions.
   - If Windows shows «Windows protected your PC», click **More info** › **Run anyway**. If it says «The publisher
     could not be verified», click **Run**. This happens with every program downloaded from the internet without a
     digital signature.
   - Why not run `tools\installa.ps1` directly? Windows blocks PowerShell scripts downloaded from the internet
     («running scripts is disabled»). `Installa-Windows.cmd` allows only this installation, without changing the
     security settings of the PC.
3. Answer the questions with **S** (yes) or **N** (no) and Enter. If Python is missing, the installer offers to
   install it. Libraries go into a separate environment (the `.venv` folder inside Labellula), as on macOS and Linux:
   the PC's Python is not touched.
4. At the end you find **Labellula** on the desktop and the search page opens.

### 2.3 macOS
1. Press **⌘ + Space**, type **Terminal** and press Enter.
2. Type (or paste) and press Enter:
   ```sh
   cd ~/Downloads/labellula-main
   ```
3. Then:
   ```sh
   sh tools/installa.sh
   ```
4. Answer the questions with **s** or **n** and Enter.
   - If macOS offers to install the **Command Line Tools**, accept and run the command of step 3 again.
   - If Python 3.10 or newer is missing, download it from <https://www.python.org/downloads/macos/>, install it and
     run step 3 again.
5. At the end you find **Labellula.command** on the desktop: double click to open Labellula.
   Alternatively, from the Labellula folder: `sh avvia-labellula.sh` (it prepares the Python environment if missing).

### 2.4 Linux (Ubuntu, Debian, Mint and similar)
1. Open the **Terminal** (Ctrl + Alt + T).
2. If you don't have them yet, install Python and the venv module:
   ```sh
   sudo apt install python3 python3-venv python3-pip
   ```
3. Enter the folder and run the installer:
   ```sh
   cd ~/Downloads/labellula-main
   sh tools/installa.sh
   ```
4. Answer the questions. Installing Ollama asks for the administrator password.
5. At the end you find **Labellula** in the applications menu (and on the desktop, if there is one).
   Alternatively, from the Labellula folder: `sh avvia-labellula.sh` (also after a `git clone`: it prepares the Python environment by itself).

### 2.5 What the installer does, in short
The installer asks before everything it downloads or installs:
   1. **Python**: offers it if missing (Windows: winget; macOS: Homebrew) or explains where to download it. On macOS
      and Linux the libraries go into a separate `.venv` environment, without touching the system Python.
   2. **Hardware check** (`python -m labellula verifica --configura`): graphics card and video memory, RAM, free
      space in Ollama's model folder, Ollama already installed. It writes the engine (`ollama` or `processore`) and the
      right model in `config.yaml`.
   3. **Only if the computer is suitable**: installs Ollama, downloads **only** the models needed
      (`python -m labellula modelli`) and runs a speed test on an example photo (`python -m labellula prova`).
   4. **If the computer is not suitable**: no models to download, engine set to "processore": "Describe photos" writes dates, places, occasions, subjects and number of people, with no code (§14). If you want, you can install only
      search by meaning (Ollama plus 1.2 GB, fine without a GPU).
   5. Creates the double-click launcher (Windows: desktop shortcut; macOS: `Labellula.command` on the desktop;
      Linux: an entry in the applications menu) and opens Labellula.

### 2.6 How the check decides

| Hardware | Verdict | Model |
|---|---|---|
| NVIDIA with 11 GB or more (RTX 3060 12 GB, 3080 Ti, 4070…) | suitable | `qwen3-vl:8b-instruct` (6.2 GB) |
| NVIDIA with 8–11 GB and at least 16 GB of RAM (RTX 3060 Ti, 4060, Quadro RTX 4000…) | suitable | `qwen3-vl:8b-instruct`, partly in RAM: a bit slower |
| NVIDIA with 6–8 GB and little RAM | borderline | `qwen3-vl:4b-instruct` (3.3 GB), less rich records |
| Apple Silicon Mac (M1–M4) with 16 GB or more | suitable | `qwen3-vl:8b-instruct` |
| Apple Silicon Mac with 8 GB | borderline | `qwen3-vl:4b-instruct` |
| Recent AMD Radeon with 8 GB or more (Windows, or Linux with ROCm) | to be tested | depends on the test |
| Intel Mac (even with Radeon), cards under 6 GB, no GPU | not suitable | no models: the processor does the work; remote processing optional |

At least 8 GB of RAM and room for the models plus 2 GB are also needed. The thresholds are cautious: the **speed
test** (`python -m labellula prova`) decides, by really describing three different photos and telling how many hours
1,000 and 10,000 photos take. References: RTX 3080 Ti 5.2 s per photo, Quadro RTX 4000 8 GB 27 s, M2 Pro Mac 16 GB 43 s (§1). The result stays in `dati/hardware.json` and is shown in the **＋ Describe photos** window.

## 3. Manual installation

Windows:
```powershell
# Python 3.10+ from https://www.python.org/downloads/ (tick "Add python.exe to PATH")
# Ollama from https://ollama.com/download
cd labellula
python -m venv .venv                          # separate environment, as the installer does
.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m labellula verifica --configura      # is the PC suitable, and which model
python -m labellula modelli                   # downloads only the suitable models
python -m labellula prova                     # real speed on three example photos
python -m labellula server
```
exiftool (optional) from <https://exiftool.org/>, renamed `exiftool.exe` and placed in the PATH.

macOS and Linux:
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
exiftool: `brew install exiftool` (macOS) or `sudo apt install libimage-exiftool-perl` (Debian/Ubuntu).

## 3b. Using the GPU of another computer at home or in the office

Do you have a computer with a good graphics card (for example a desktop PC with an RTX) and another without one
(a laptop, an Intel Mac)? Labellula on the second can have photos described by the Ollama of the first, on the same
network. Records, index and search stay on the computer you work on; the GPU computer only receives the reduced
copy of each photo, without EXIF and GPS.

**On the computer with the GPU** (once):
1. Install Labellula, or at least Ollama and the models: `ollama pull qwen3-vl:8b-instruct` and `ollama pull bge-m3`.
2. Make Ollama listen on the network:
   - Windows: set the user environment variable `OLLAMA_HOST` = `0.0.0.0` (in PowerShell:
     `setx OLLAMA_HOST 0.0.0.0`), then quit and reopen Ollama from the icon near the clock;
   - macOS: `launchctl setenv OLLAMA_HOST 0.0.0.0` and reopen Ollama;
   - Linux (systemd service): `sudo systemctl edit ollama`, add `[Service]` and
     `Environment="OLLAMA_HOST=0.0.0.0"`, then `sudo systemctl restart ollama`.
3. Allow port **11434** in the firewall, **only** from the computer that will use it (Windows, PowerShell as
   administrator):
   `New-NetFirewallRule -DisplayName "Ollama for Labellula" -Direction Inbound -Protocol TCP -LocalPort 11434 -RemoteAddress 192.168.1.30 -Action Allow`
   (replace 192.168.1.30 with the address of the other computer).
4. Note the IP address of this computer: Windows `ipconfig` ("IPv4 Address"), macOS and Linux `ip a` or
   Settings › Network.

**On the computer without a GPU**, the easiest way is from the page: **＋ Describe photos** › field **Ollama on:** ›
type the address of the GPU computer (for example `192.168.1.20`) › **Test**. You get a confirmation with the
Ollama version and the available models, or the reason why it does not answer. If it works, **Use**: the address is
saved in `config.yaml` (with a `.bak` copy) and also applies to search by meaning. To go back to your own Ollama,
empty the field and press **Use**.

From the terminal, in the Labellula folder: `python -m labellula usa-ollama 192.168.1.20` (macOS and Linux:
`.venv/bin/python -m labellula usa-ollama 192.168.1.20`); `usa-ollama locale` to go back.

**Warning.** Ollama has no password: anyone who reaches port 11434 can use the graphics card (and manage the
models). Limit the firewall rule to the one computer that needs it, never on public networks. Reduced photos travel
unencrypted on the local network. Addresses on the internet are flagged: if the GPU computer is far away, use a VPN
(Tailscale, WireGuard) and its private address.

## 4. Configuration

At the first start `config.yaml` is created by copying `config.example.yaml` (Git never uploads it to GitHub: it
stays yours). The photo folder can be chosen from the page (**＋ Describe photos › Set as archive**) or by hand:

```yaml
archivio:
  radice: "D:/Photos"          # the folder that contains all your photos
```

The most useful keys:

| Key | What it is for |
|---|---|
| `archivio.estensioni` | photo formats: JPG, PNG and **HEIC/HEIF** (iPhone and many Android phones; needs `pillow-heif`, installed by the installer). HEIC photos show in every browser: the page converts them on the fly |
| `archivio.salta_cartelle` | folders not to process (names, lowercase) |
| `schede.cartella_txt` | `_txt` (visible, default) or `.txt` (hidden: by itself on macOS and Linux, with the «hidden» attribute on Windows). The installer asks; to change it later without redoing the records: `python -m labellula cartella-schede nascosta` (or `visibile`) renames the folders across the archive |
| `descrizione.lingua` | language of the records: `it`, `en`, `fr`, `de`, `es`; also from the language menu at the top of the page. To rewrite existing records in the new language: «＋ Describe photos» › «Update» |
| `descrizione.prompt` | `v5` (default) or `v4` |
| `descrizione.contesto` | who takes the photos and what they usually photograph, in one sentence. It helps the model but also conditions it: leave it empty for a varied archive |
| `descrizione.categorie` | the fixed list of categories the model chooses from |
| `descrizione.luoghi_noti` | names in your folders that only you can explain, e.g. `"Home": "photographer's house in Pavia"` |
| `dati.cartella` | where the search index and thumbnails live (they can always be rebuilt). Relative = next to `config.yaml`; also absolute, with `~` or variables, e.g. `~/.local/share/labellula` or `%LOCALAPPDATA%/Labellula`. The records are not here: they live next to the photos |
| `server.indirizzo` | `127.0.0.1` = this PC only (recommended) |
| `server.chiusura_automatica_minuti` | minutes after which the server closes when no page is open (default 3; 0 = always on) |
| `modello.domande` | model for **Ask** (empty = the one that describes the photos) |
| `iccd` | your institution's fixed values for ICCD drafts (§13) |
| `volti.attivo` | face module, off by default |

The web page can also change `archivio.radice` (**Set as archive** button): it first saves a copy
`config.yaml.bak-YYYYMMDD-hhmmss`.

**Moving or renaming the photo folder.** Records are text files in the `_txt` folder next to the photos, so they move with them. After moving, the page warns that the archive is gone: **＋ Describe photos** › choose the new location › **Set as archive**. The index is rebuilt from the records, without redoing them and without spending credits. Beware of temporary folders (`/tmp`, a Downloads folder emptied automatically): if the system deletes them, the records go with the photos.

## 5. First use from the web page

1. Start Labellula with the desktop shortcut, or `python -m labellula server`. <http://localhost:8765> opens.
   At the first start Labellula creates `config.yaml` (copying the example) and the search index, even if empty.
   With an empty archive the page offers the **demo archive** of ctrlalt.museum.
2. Click **＋ Describe photos**:
   - choose the folder (⬆ to go up, click to enter, or type the path and **Go**);
   - **Count photos** tells how many photos are left and how long it will take;
   - tick **Test: only the first 20 photos** and press **Start describing**.
3. The yellow bar shows the progress: current photo, model and prompt version, last record written, time left.
   **Stop** stops at the next photo: starting again resumes where you were.
   - **Model**: choose among the installed Ollama models that can see images; every record names the model that
     wrote it.
   - **Update**: rewrites only the records made with an older prompt. **In batches**: one subfolder at a time, with
     search updated after each; recommended for large archives.
   - During a job Windows does not go to sleep (without changing the power settings).
4. At the end search updates by itself. If the folder is outside the archive, **Set as archive**.
5. Search. Click a photo: full record, **Similar photos**, **Same folder**, **Copy record**, **Correct**; arrows
   ← → to browse.
6. **Ask**: type a question in the search field («when were we in Turin?») and press **Ask** (§6).
7. Filters: **Resolution** (up to 1, 1–3, 3–6, 6–10, over 10 megapixels) and **Sharpness** (sharp, slightly soft, blurred or shaken: a rough estimate) help pick the best photos to publish or to digitise again.
   **Device** (0.4.0) groups photos by what took them, read from the EXIF data: 📱 phones and tablets, 📷 cameras,
   🔭 telescopes, 🚁 drones, 🎥 action cams, 🖨️ scanners, 🌡️ thermal cameras. Pick a precise model («📱 Apple iPhone 12 Pro Max»)
   or a whole type («All: phones and tablets»); in the record the **Device** line is a button showing all the photos taken
   with that device. Names are cleaned up («NIKON CORPORATION NIKON D750» → «Nikon D750»).
8. Other tools: **Only to be checked** (records with doubts of the model), **☆ Save search**, **Export CSV**,
   **?** for help.
9. **Closing.** When you close the browser, Labellula closes by itself after 3 minutes (unless it is describing
   photos). To close it at once: **⏻ Close Labellula** at the bottom of the page. Reopen it with the desktop icon.
   With phone and tablet access on it stays on; `server.chiusura_automatica_minuti: 0` keeps it always on.

## 6. Command line

```powershell
python -m labellula descrivi --limite 20      # test on 20 photos of the archive
python -m labellula descrivi                  # the whole archive (Ctrl+C stops, run again to resume)
python -m labellula descrivi --cartella "D:/Photos/2024"   # one folder only
python -m labellula descrivi --aggiorna       # rewrites only records made with an older prompt
python -m labellula descrivi --rifai          # rewrites all records (not those corrected by hand)
python -m labellula descrivi --modello gemma3:12b --limite 20   # try another Ollama vision model
python -m labellula indicizza                 # word index (seconds)
python -m labellula vettori                   # search by meaning (GPU; then only new records)
python -m labellula server [--porta 8765] [--non-aprire] [--resta-acceso]
python -m labellula chiedi "when were we in Turin?"   # question to the archive, with the photos cited
python -m labellula xmp                       # XMP files next to the photos (digiKam, darktable, Bridge…)
python -m labellula iccd --scheda F           # ICCD F draft records (photography), §13
python -m labellula iccd --scheda PST         # ICCD PST draft records (scientific and technological objects)
python -m labellula doppioni                  # near-duplicate photos and the sharpest of each group (doppioni.csv)
python -m labellula valuta prepara --quante 200   # reference set to be rated by hand (valutazione.csv)
python -m labellula valuta riepilogo          # score per model
python -m labellula descrivi --modello gemma3:12b --cartella-schede _txt_gemma   # another model, real records untouched
```

**Correcting records.** In a photo's record, **Correct**: title, description, visible text, place, occasion, category
and keywords. The record gets the line «Corretta a mano» (corrected by hand) in its footer and from then on
`--aggiorna` and `--rifai` never rewrite it (to have the AI redo it, delete the record file). From the Labellula
computer you can also explain a name used in your folders: it is added to `luoghi_noti` and applies to the next
records.

**Ask.** Type a question in the search field and press **Ask**: Labellula finds the relevant records and a model
answers using only those, with the numbers of the photos it cites. The model is Ollama's (also on another PC of the
network) set in `modello.domande` (empty = the one that describes the photos).

**XMP.** `xmp` writes `PHOTO.xmp` next to each photo (the photo file is not touched) with title, description, keywords
and category, place and alt text: digiKam, darktable, Adobe Bridge, Photo Mechanic and other programs that use XMP
«sidecar» files read them. An `.xmp` written by another program is never modified.

**ICCD drafts** for museums and archives: see §13.

All commands accept `--config other.yaml`. Errors go to `dati/descrizione_errori.log`, records where the model
repeated itself to `dati/descrizione_da_verificare.txt`.

## 7. The records

For `D:/Photos/2024/2024-02-04 karate competition Turin/DSCF4846.JPG` the record is
`D:/Photos/2024/2024-02-04 karate competition Turin/_txt/DSCF4846.txt`. Italian records use Italian headings
(TITOLO, DESCRIZIONE…); records in English, French, German and Spanish use English headings:

```
TITLE: Karate competition in Turin with children and coaches
DESCRIPTION: ...
VISIBLE TEXT: ...
PLACE AND DATE: Turin, Piedmont (from the folder); 4 February 2024, afternoon (from EXIF)
OCCASION: karate competition (from the folder)
CATEGORY: ...
PEOPLE: ...
PHOTOGRAPHIC ASPECTS: ...
KEYWORDS: ...
DOUBTS: none

---
File: DSCF4846.JPG
Cartella: 2024/2024-02-04 karate competition Turin
Data: 04/02/2024 15:12 (da EXIF)
Fotocamera: FUJIFILM X-T4
Qualità: 26,1 MP (oltre 10 MP), nitida
Generato con: qwen3-vl:8b-instruct (prompt v5.5)
```

- Records are plain UTF-8 text: they can be read, corrected and copied together with the photos, without Labellula.
- Every piece of information about place and date states its source: EXIF, GPS, folder, file name, image.
- The footer gives the folder relative to the archive, not the full disk path, and a **Qualità** (quality) line: resolution in megapixels with its class and a sharpness estimate; the page filters use it.
- With the «museo» profile there is also an **OBJECT** section with cataloguing terminology (§13).
- Two photos with the same name and different extensions in the same folder (`IMG_1.jpg`, `IMG_1.png`) share the
  record name: the second is skipped and reported.

### Who writes what (0.4.0, prompt v6)

From 0.4.0 a record has two authors. Whatever can be worked out without a graphics card is computed by **the processor**; the model only writes what requires «looking» at the photo.

| Section | Written by |
|---|---|
| PLACE AND PERIOD, OCCASION | processor: GPS, EXIF, folder and file names (with the source) |
| SUBJECTS | processor: what is in the photo and, when recognisable, which one (SigLIP, locally) |
| PEOPLE | processor: how many recognisable faces (OpenCV YuNet, locally) |
| PHOTOGRAPHIC ASPECTS | processor: selfie, portrait, group, panorama, night, flash, format, quality, exposure |
| technical footer | processor |
| TITLE, DESCRIPTION, VISIBLE TEXT, CATEGORY, KEYWORDS, OBJECT, DOUBTS | model (graphics card, another PC or remote processing) |

- Without a graphics card the processor part is already enough to search by date, place, occasion and number of people: `python -m labellula.processore [folders]` (about 9 photos per second with 12 processes).
- The two parts can be written at different times, in any order: each creates the record if missing, fills in only its own sections and skips the photo if its part is already there. A `.lock` file prevents simultaneous writes.
- Each part signs the footer with the Labellula version («Analizzato con: …», «Generato con: …»). Records from earlier versions (prompts v3–v5) stay valid; hand-corrected records are never touched.
- **Converting old records without redoing the descriptions**: `python -m labellula.processore [folders] --converti --copia FOLDER`. The model's title, description, text, category, keywords and doubts stay; the processor recomputes place, occasion, people, aspects and technical data. The old PEOPLE text moves to the end of DESCRIPTION. A «Convertita:» line is added; `--copia` keeps the original records, `--prova` only counts.
- **SUBJECTS** (from 0.4.0): the processor looks at the photo with SigLIP, a small model that compares the image with sentences, and writes what is there: «dog (Beagle); flowers (sunflower, probable); beach». Two steps: the **sorter** recognises about 30 classes (dog, cat, bird, flowers, trees, car, motorbike, work vehicles, computer, calculators and typewriters, aeroplane, boat, train, beach, mountain, sunset, church, document…) and only for the classes found does it open the **pack** with precise names (dog and cat breeds, flowers, trees, birds, insects, car and motorbike makes and models, forklifts and construction machines, vintage computers, calculators, typewriters and office machines). A name is written only when it clearly prevails; «probable» when unsure. Computers, office machines, cars and motorbikes (many similar models) need more confidence and always stay «probable».
  - CPU only, no graphics card: about 0.1–0.2 s per photo and 210 MB of models, downloaded once into the models folder (sha256 checked). On the 3080 Ti with 6 processes, from 2.3 to 1.4 photos per second.
  - Subjects are searchable together with the keywords. Screenshots are skipped.
  - Each photo's SigLIP vector (1.5 KB) is kept in `vettori-soggetti.sqlite` in the data folder (`--vettori FILE` to change it), for finding similar photos and recognising new subjects later without reopening the photos.
  - Turn off with `soggetti: attivi: false` in the config or `--senza-soggetti`.
- The model writes about 30% less: on the same PC a photo goes from about 11 to about 8 seconds. `prompt: "v5"` now means v6; use `"v5.5"` for a record written entirely by the model.

## 8. Naming folders well

The model reads folder names and Labellula **checks** them before passing them on:
- **date**: `2024-02-04`, `20240204`, `2024-02` or `2024` at the start of the name, compared with the EXIF date
  (same day = confirmed; up to 45 days later or 15 earlier = consistent; otherwise in contrast);
- **place**: place names with a capital letter (`Torino`, `Castel San Giovanni`, `Geneva`), looked up in an offline
  list of about 145,000 places and compared with the GPS (within 30 km = confirmed);
- **event and people**: the rest of the name (`karate competition`, `Anna's birthday`) reaches the model as presumed
  information.

Good examples: `2024/2024-08-11 holiday Netherlands Belgium France/2024-08-23 Geneva/`,
`2022-03-19 Milan San Remo cycling race`. Names no list knows (`Home`, a company name) are explained in `luoghi_noti`.
The same goes for **villages with fewer than 1,000 inhabitants**, which the offline list does not contain, e.g.
`"Trail camera Gentè": "Genté, Charente, France"`.

Folders that tell neither the place nor the event are ignored (only their date, if any, is kept): brands and devices
(`Canon`, `Nikon`, `Apple`, `iPhone`, `Pixel`, `DJI`, `Drone`, `Telefono`), program folders (`DCIM`, `100APPLE`,
`Screenshots`, `WhatsApp Images`) and generic collections (`Misc`, `Backup`, `Family`). Before, a `Canon` folder
could be mistaken for the French village of Canon. File names exported by Apple Photos
(`29F7566D-FB49-…_1_102_o.jpeg`) are no longer taken as descriptions.

## 9. Updating Labellula

```powershell
cd labellula
git pull
.venv\Scripts\python -m pip install -r requirements.txt    # without .venv (installs up to 0.3): python -m pip …
```
Or download the ZIP again and rerun the installer: from 0.4.4 it looks for the folder of the previous version and offers to recover the
family tree, faces, index and `config.yaml` (the old folder is only read). If it does not find it:
`.venv/bin/python -m labellula.recupero --da OLD-FOLDER` (Windows: `.venv\Scripts\python`). Do not delete the old folder until you have
found everything again.
On Linux and macOS `sh avvia-labellula.sh` updates the libraries by itself when needed. If the new version requires it, the search index rebuilds itself at the first start.

Existing records stay valid. To apply the new prompt: **＋ Describe photos** › tick **Update records made with an older prompt**, or `python -m labellula descrivi --aggiorna` (records corrected by hand are never rewritten).

### Which version do I have? Is there an update?
- The version in use is shown at the bottom of the page («Labellula 0.3.1»), in the first line of the server log and with `python -m labellula --version`. Every record also states the version that wrote it («Labellula:» line in the footer).
- Once a day Labellula asks GitHub for the latest published version: if it is newer, the page says so, with a link to what's new. GitHub only receives the request, no data about photos or records. To turn the check off: `aggiornamenti.controlla: false` in `config.yaml`.
- How to read the numbers: **0.3.x** are fixes and small additions, update without worrying; **0.4** brings new features: read the [changelog](../CHANGELOG.md) before updating.

## 10. Common problems

| Problem | Solution |
|---|---|
| "Ollama non risponde" (Ollama does not answer) | start Ollama and try again; check with `ollama list` |
| "Modello non trovato" (model not found) | `ollama pull qwen3-vl:8b-instruct` |
| The page does not open | see `dati/server.log`; port 8765 may be busy: `--porta 8766` |
| "Indice non trovato" (index not found) | `python -m labellula indicizza` |
| Search by meaning not available | `ollama pull bge-m3` and `python -m labellula vettori` |
| Very slow | the model runs on the CPU: check the GPU with `ollama ps` (PROCESSOR column) |
| Wrong dates | the camera clock was wrong: the record says so ("in contrast") |
| After an update something is «not available» | the previous version is still open: close and reopen Labellula with the icon (it does so by itself) |
| Something is wrong and you don't know what | `python -m labellula diagnosi --cartella "path"`: Python, Pillow, HEIC support, archive, Ollama, open server and photos per format. Take a picture of the result and send it |
| `.heic` photos do not appear | run the installer again (it adds `pillow-heif`) and reopen Labellula |
| The model always sees the same things | remove or shorten `descrizione.contesto` |

## 11. Privacy and security

- Locally, photos never leave the PC. The model receives only a reduced copy (1344 px) **without EXIF and GPS**.
- The page answers only on `localhost`. Requests that start jobs or change the configuration need a special header
  and a local Host, so an external website open in the browser cannot use them.
- **Phone and tablet**: from the page, **? › Phone and tablet**, choose a password and press *Activate*; then close and
  reopen Labellula. From the phone, on the same Wi-Fi, open the address shown (e.g. `http://192.168.1.20:8765`) and
  enter the password. Alternatively: `python -m labellula rete attiva`.
  - From this computer no password is needed; from other devices it is, and without a password access stays closed.
  - The password is stored only as a hash (PBKDF2); after 5 wrong attempts the waiting time grows.
  - From the phone you can search, view photos and describe folders of the archive. Settings (archive, Ollama,
    language, network, remote code) change only from the Labellula computer, and the rest of the disk is not visible.
  - The home network connection is not encrypted (http): do not use it on public networks and do not open port 8765
    to the internet.
- `config.yaml`, the indexes (`dati/`), the records and the face registers are excluded from Git.
- The only connection to the internet in local use is the update check, once a day, to GitHub (§9): no data about photos or records; turn it off with `aggiornamenti.controlla: false`.

## 12. Family: faces, family tree and kinship (0.4.0)

The **👪 Family** button on the search page opens the section that recognises family members in your photos,
entirely on your PC and on the processor only (OpenCV with the YuNet and SFace models from OpenCV Zoo, about 40 MB
downloaded the first time). Steps: **find faces in photos** (hours for large archives; it can be stopped and resumed);
**people**, guided questions one at a time (you, spouse, children, parents and in-laws, siblings, grandparents,
others) that build a family tree, shown as a chart with lines linking parents, children and couples or as a list by generation; **who is it?**, naming groups of similar faces;
**check**, answering the doubtful cases; **update records**, which writes «Persone riconosciute: Paolo (figlio, 9 anni)»
at the end of each record so you can search by name or kinship. Tree, confirmations and faces live in `volti.cartella_db`
(default `dati/volti`) with automatic `.bak` copies. Biometric data are special category data under the GDPR
(art. 9): they always stay on your PC, even with remote processing or another computer's Ollama; the Family section
does not use the network (apart from downloading the two models the first time). The page shows a notice about this,
reopened from «Face privacy» at the bottom.

**Requirements**: no graphics card needed, and the section is part of the free version. A PC with 4 GB of memory and
a reasonably recent processor is enough. The face search uses half of the processor cores: about 9 photos per second
on a 16-core desktop, a few per second on a 4-core laptop. Let it run overnight for tens of thousands of photos.
«Update records» writes names only into existing records (photos already described), so searching by name needs the
photos to be described first. If you catalogue photos of people outside your family, get their consent first;
deleting the `volti.cartella_db` folder erases tree, confirmations and faces.

### 📖 Book: the staging folder for a photo book

The **📖 Book** button (with the number of chosen photos) opens `libro.html`. In the search, hovering a photo shows **＋📖**, and the open record has **＋ Book**: the photo is **copied** into the book folder with the shooting date and time at the start of the name, so the folder is already in order. HEIC becomes JPG; the original is never touched.
- The folder is set on the page (`libro.cartella` in the config; default Documents/«Libro - foto scelte»); it can never be inside the photo archive. Each folder is a book; photos copied there by hand count too.
- Removed photos go to `_tolte` (nothing is deleted). **Prepare for printing** copies everything into «Da stampare», numbered 001, 002… by date, ready for the photo book website.
- **Import the selection** adds the photos chosen in the `_sfoglia.html` page of a Time Book (`scelta_stampa.csv`).

## 13. Cataloguing for museums and archives: ICCD F and PST records

In Italy cultural heritage is catalogued with the standards of the **ICCD** (Istituto Centrale per il Catalogo e la
Documentazione, Ministry of Culture): each kind of object has its own **record type** (*scheda*), made of paragraphs,
fields and subfields identified by four-letter codes (TSK, OGTD, SGTI…), with vocabularies and mandatory fields. ICCD
records feed the national General Catalogue of Cultural Heritage (SIGECweb) and are the reference for museums,
archives and private collections too.

Filling in a record takes time, and for photographs and technological collections the slowest part is exactly what
Labellula already does: looking at the image, describing it, transcribing the writing, deriving date and place from
the metadata. **Labellula turns its records into draft ICCD records, version 4.00**, with the codes and vocabularies
of the standard, and lists for each draft the mandatory fields still to be completed.

### The «museo» profile

For museums, archives and collections use the **museo** profile (the installer asks; later:
`python -m labellula profilo museo`, and `profilo generale` to go back). Every new record gets an extra **OBJECT**
section, when the photo documents an object, written with cataloguing terminology (field names stay in Italian, as
in the ICCD standard):

```
OBJECT: Definizione: digital oscilloscope; Denominazione: LeCroy WaveAce 214; Costruttore: LeCroy;
Materia: plastic, metal; Tecnica: not determinable; Datazione: about 2010 (from known model)
```

- **Definizione**: the generic type in the singular, as in the ICCD vocabularies, not the trade name;
  **Denominazione**: the name or model. **Datazione** with the criterion in brackets.
- In the **PST** export these values go to OGTD, OGDN, AUTN (role «costruttore»), MTCM, MTCT and the chronology
  (DTZG, DTSI/DTSF, DTM), always flagged as proposals to check with the object in hand.

Records made before switching profile have a label without «+museo»: «＋ Describe photos» › «Update» redoes them.
Family and company archives keep the **generale** profile, without the OBJECT section.

### Which record type

| | **F – Photography** (*Fotografia*) | **PST – Scientific and technological heritage** |
|---|---|---|
| The catalogued object is | the photograph itself | the object in the photo (computer, instrument, machine) |
| Typical users | photo archives and collections, picture libraries, newspapers and magazines, studios, donated family archives | science and technology museums, university collections, company museums, ctrlalt.museum |
| The photo goes into | it is the object: subject, title, place and date of the shot, technical data of the file | the photographic documentation (FTA) of the object |
| Command | `iccd --scheda F` | `iccd --scheda PST` |

### What Labellula fills in

**F record**

| Code | ICCD field | Source |
|---|---|---|
| TSK, LIR | Record type, level | «F», «I» (inventory: the level of a draft) |
| OGTD, QNTN | Definition, quantity | «fotografia digitale» (digital photograph), 1 |
| SGTI, SGTD | Subject: identification, description | title and description of the Labellula record |
| SGLA, SGLS | Attributed title and its source | title; «del catalogatore» (by the cataloguer), proposed by Labellula, to be checked |
| DTZG, DTSI, DTSF, DTM, DTT | Chronology and its reason | year from the EXIF date («analisi tecnica») or from the folder name («documentazione»), century in the closed vocabulary (XX, XXI) |
| LRD, LRO | Date and occasion of the shot | EXIF date (YYYY/MM/DD), occasion from the record |
| LRCS, LRCR, LRLT | Place of the shot | from GPS: state, region, nearest place (to be checked: the official municipality may differ) |
| MTX, MTCT | Colour, technique | «BN» (black and white) or «C» (colour) by looking at the photo; «fotografia digitale/ Hard-Disk» |
| FVCF, FVCP, FVCC, FVCM | Digital photograph characteristics | format (.jpeg, .png, .heic), EXIF software, colour depth, size in pixels |
| ISEI | Inscriptions: transcription | text visible in the photo |
| FTAN, FTAX, FTAP, FTAK | Photographic documentation | path in the archive, «documentazione allegata» (attached), «fotografia digitale», file name |
| CMPD | Year of compilation | current year |
| OSS | Remarks | statement that this is a draft with the model used, proposed place and period, doubts of the model, corrections by hand |

**PST record**: TSK «PST», LIR «I», CTC (keywords), QNTN, DES (description), ISEI (brands, models, serial numbers
readable in the photo: often the key to identifying a technical object), FTAN, FTAX, FTAP, FTAM (caption), FTAD (date of
the photo), FTAK, CMPD, OSS. Definition and type of the object, maker, dating, material and dimensions are left to the
cataloguer, with the object in front of them: a photograph is not enough to establish them with certainty.

### Your institution's data, once

Values that are the same for every record go in `config.yaml`, section `iccd`, with the ICCD codes; they apply to every
draft and override the proposed values:

```yaml
iccd:
  NCTR: "03"                     # region code
  ESC: "S123"                    # cataloguing institution (ICCD code)
  ECP: "S123"                    # institution responsible for protection
  PVCS: "Italia"
  PVCR: "Lombardia"
  PVCP: "PV"
  PVCC: "Pavia"
  LDCT: "museo"
  LDCN: "ctrlalt.museum"
  CMPN: "Surname, Name"           # person responsible for research and compilation
  FUR: "Surname, Name"           # responsible official
```

### How to use it

```sh
python -m labellula iccd --scheda F                         # bozza_iccd_f.csv: one row per photo
python -m labellula iccd --scheda PST --cartella "D:/Museum/Commodore"
python -m labellula iccd --scheda F --formato testo         # bozza_iccd_f.txt: records with paragraphs and codes
```

- **CSV** (Excel, LibreOffice): one column per subfield, headed «CODE - Name», with `*` when mandatory; the last column,
  **DA_COMPLETARE** (to be completed), lists the mandatory codes still empty.
- **Text**: each record with its paragraphs (CD, OG, SG, DT, LR, MT…) and fields as in the examples of the ICCD
  rules; `[da compilare]` (to be filled in) next to empty mandatory fields. Easy to read, check and copy.

The field names in the drafts are in Italian, as in the ICCD standard itself.

Recommended workflow: 1) describe the photos; 2) correct wrong records from the page (**Correct**); 3) fill in the
`iccd` section of `config.yaml`; 4) export; 5) the cataloguer checks, completes and brings the records into their own
system (SIGECweb or another). Labellula sends nothing to the General Catalogue.

### Limits to know

- These are **drafts**: inventory level (LIR «I»), to be checked field by field. The model can get objects, places and
  writing wrong; transcriptions (ISEI) must be compared with the image.
- The EXIF date is the camera clock's; for a scan it is the date of the scan, not of the original shot: in that case
  OGTD (for example «positivo», print) and the chronology change.
- The GPS place is the nearest town with more than 1,000 inhabitants, not necessarily the official municipality.
- Codes (NCTN, ESC, ECP) are assigned by ICCD or by the institution: Labellula does not invent them.

### Reference standards

The official documents (data structure, compilation rules, vocabularies) are authoritative:

- ICCD, [Cataloguing standards](https://iccd.cultura.gov.it/it/normative): the full list, for every kind of heritage
- ICCD, [F – Fotografia, version 4.00](https://iccd.cultura.gov.it/it/ricercanormative/62/f-fotografia-4_00)
- ICCD, [PST – Patrimonio scientifico e tecnologico, version 4.00](https://iccd.cultura.gov.it/it/ricercanormative/66/pst-patrimonio-scientifico-e-tecnologico-4_00)
- ICCD, [Cross-cutting rules 4.00](https://iccd.cultura.gov.it/getFile.php?id=5739): sections common to every record
- ICCD, [Terminology tools](https://iccd.cultura.gov.it/it/strumenti-terminologici): vocabularies and thesauri
- IPTC, [Photo Metadata Standard](https://iptc.org/standards/photo-metadata/): the fields of the XMP files Labellula writes

## 14. Remote processing and other engines

- `motore: "processore"` (from 0.4.1, default without a suitable graphics card): free, no code, no Ollama. It writes the
  processor sections of the record, not title and description; the subject models (210 MB) are downloaded the first time.
- `motore: "remoto"`: **credit-based processing**, for those without a suitable graphics card (even a 16 GB laptop).
  From the page, **Remote processing** › type the code › **Use**: the remaining credits and the code's expiry date appear; **Turn off** to go
  back. **Service status** shows which graphics cards are on (available, working, paused, off), how many photos are queued and the estimated wait. The code is a gift for a donation to ctrlalt.museum: see §14.1 below. The
  service receives only the reduced copy without metadata, with a prompt without folders, file names and GPS (unless
  `descrizione.percorso_al_remoto: true`); the photo is not stored and the record is written on your PC. One photo
  described = one credit; errors cost nothing.
- `motore: "openai"` with `openai_url`: any service compatible with the OpenAI API (vLLM, LM Studio, llama.cpp,
  oai-gateway, cloud services). The key, if needed, is in an environment variable whose name goes in
  `openai_chiave_env`. On the internet the prompt contains no folders, file names or GPS.
- For those who run the service: relay and worker are in `labellula/servizio/`, installation in
  `tools/servizio/LEGGIMI.md` and `tools/lavoratore_windows.ps1`. The worker keeps the GPU busy at most 80% of the time
  and pauses if the card is too hot or the PC is being used for something else.

### 14.1 How to get a credit code *(experimental service)*

Credits are a **thank-you gift for supporting ctrlalt.museum**, the computer museum of the comPVter APS cultural association (Pavia, Italy), with a donation dedicated to Labellula.

1. Make a donation on the **[Diventa un ConTRoLALTer](https://ctrlalt.museum/ctrlalter/)** page, with one of the amounts below or any amount, and write **"Labellula"** as the reason, in the order notes or in the message.
2. Send the donation confirmation to **[dino@compvter.it](mailto:dino@compvter.it)**.
3. You receive by email a code `LBL-XXXX-XXXX-XXXX` with the gift credits. In Labellula: **Remote processing** › type the code › **Use**.

| Donation marked "Labellula" | Gift credits (1 credit = 1 described photo) |
|---|---|
| €5 | 500 |
| €45 | 5,000 |
| €90 | 10,000 |
| €150 | 20,000 |
| any amount | 100 per euro |

Donations for Labellula support the museum through the project: **instead of the benefits of the ConTRoLALTer packages** (membership card, admissions, guided tour, catalogue, postcards and playing cards) **you receive Labellula credits**. If you would also like those benefits, you can add a regular ConTRoLALTer donation.

The service is **experimental**: it runs on a few GPUs provided by volunteers, so at times it may be slow or unavailable, and availability is not guaranteed. The code is valid for **365 days** from delivery: after that, unused credits are reset. Photos that fail cost no credits. The code is personal: anyone who knows it can use its credits.

How photos, codes and feedback are handled: [Labellula and your data](PRIVACY.md).

### 14.2 Feedback

At the bottom of the page, **💬 Feedback** opens a window to send ideas, bugs or wrong records to the people who develop Labellula, **no account needed**. Only the message, your email if you write it, the Labellula version, the operating system and the engine in use are sent: never photos, records or folder names. If you have a credit code you can attach it: it arrives **masked** (`LBL-XXXX…XXXX`), so the developers know whom to contact but cannot use it. Internet is needed.
