<p align="center"><img src="docs/logo/labellula-logo.svg" alt="Labellula: a dragonfly half turned into letters" width="560"></p>

<p align="center"><b>Your photo archive, finally searchable.</b><br>
<a href="README.md">Italiano</a> · <b>English</b></p>

<p align="center">
  <a href="LICENSE"><img alt="License AGPL-3.0" src="https://img.shields.io/badge/license-AGPL--3.0-0b7a75"></a>
  <img alt="Free locally with a 12 GB GPU" src="https://img.shields.io/badge/local-12%20GB%20GPU-0b7a75">
  <img alt="No GPU: remote processing with credits" src="https://img.shields.io/badge/no%20GPU-remote%20processing-0b7a75">
  <img alt="Five languages" src="https://img.shields.io/badge/languages-IT%20EN%20FR%20DE%20ES-0b7a75">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-555">
  <img alt="Ollama" src="https://img.shields.io/badge/models-Ollama-555">
</p>

# Labellula

**AI cataloguing for photo archives, made in Italy, speaking the language of museums.** Labellula looks at every photo with a vision model running on your own computer and writes a catalogue record: title, description, legible text, place and date with the **source of every piece of information**, occasion, keywords and doubts. Then you search the whole archive like a search engine, by words or by meaning.

The records are **plain text files next to your photos** (in a `_txt` folder, or a hidden `.txt` one if you prefer): they stay yours, open with any program and outlive Labellula.

<p align="center"><img src="docs/schermate/ricerca.jpg" alt="Labellula searching the ctrlalt.museum demo archive" width="900"></p>

**For museums, archives and collections** it prepares **draft records following the Italian national cataloguing standard ICCD 4.00** (Ministry of Culture: **F – Photography** and **PST – Scientific and technological heritage**) with the official codes, vocabularies and mandatory fields, plus **IPTC/XMP** metadata. A **«museo» profile** adds an OBJECT section to every record with cataloguing terminology (definition, name/model, maker, material, technique, dating with its criterion). Reference standards: [ICCD cataloguing standards](https://iccd.cultura.gov.it/it/normative), [F 4.00](https://iccd.cultura.gov.it/it/ricercanormative/62/f-fotografia-4_00), [PST 4.00](https://iccd.cultura.gov.it/it/ricercanormative/66/pst-patrimonio-scientifico-e-tecnologico-4_00), [ICCD terminology tools](https://iccd.cultura.gov.it/it/strumenti-terminologici), [IPTC Photo Metadata](https://iptc.org/standards/photo-metadata/). Details in the [guide, §13](docs/GUIDE.md#13-cataloguing-for-museums-and-archives-iccd-f-and-pst-records).

## Why Labellula

- **Your photos stay yours.** Locally, nothing leaves your computer. No third-party cloud, no subscription.
- **Records with judgement.** Each statement says where it comes from (EXIF, GPS, folder name, the image itself) and what is uncertain. The model proposes, a person decides (**Correct** button, never overwritten).
- **Your folder names are gold.** `2024-02-04 karate competition Turin` is already cataloguing: Labellula reads it, checks it against date and GPS, and uses it.
- **Records in 5 languages**: Italian, English, French, German, Spanish. The interface too.
- **For museums and archives**: draft records following the Italian national standard **ICCD 4.00** (F – Photography, PST – Scientific and technological heritage), XMP sidecars for Lightroom and digiKam, near-duplicate finder, **Ask** questions about the archive with cited photos.
- **Family and faces** *(0.4.0, optional)*: a family tree built with guided questions and names for faces; every record says who is there, with kinship and age at the date of the photo. All on your computer, never sent to remote processing. **📖 Book** copies the chosen photos into a folder for your photo book.
- **Search your way**: by words and by meaning, filters by category, years, folder, person, **device** (phone, camera, telescope, drone…), resolution and sharpness.
- **Open formats, free software** (AGPL-3.0).

## What you need

- **Free on your PC** with a **graphics card with about 12 GB of memory** (NVIDIA RTX 3060 12 GB or better; tested on RTX 3080 Ti and 4070 Ti: 5–7 s per photo), also **8 GB** cards if the PC has at least 16 GB of RAM (tested on a Quadro RTX 4000: ~27 s per photo), or an Apple Silicon Mac with 16 GB or more (tested on an M2 Pro: ~43 s per photo). Tests by Luca Salviati in the [guide](docs/GUIDE.md#tests-on-other-computers). Without a suitable GPU Labellula still installs and search works, but describing photos is too slow.
- **No suitable GPU?** Use **remote processing with credits** *(experimental)*: only a reduced copy without metadata is sent, it is not stored, and the record comes straight back to your computer. Or use the GPU of another computer on your network.

## Quick start

Download the project (**Code › Download ZIP**, or `git clone https://github.com/dinobaldi/labellula.git`) and run the installer:

| System | Command |
|---|---|
| Windows | double-click `Installa-Windows.cmd` |
| macOS / Linux | in a terminal, in the Labellula folder: `sh tools/installa.sh` |

The installer **checks your hardware first** and asks before every download. At the end the page <http://localhost:8765> opens: start from the demo archive, then **＋ Describe photos** › choose your folder › **Set as archive** › try 20 photos.

## Remote processing and the museum

Labellula was born to catalogue the thousands of photos of vintage computers at [**ctrlalt.museum**](https://ctrlalt.museum/), the computer museum of the comPVter cultural association in Pavia, Italy.

Remote credits are a **thank-you gift for a donation to the museum** marked "Labellula" (instead of the usual ConTRoLALTer benefits): donate on <https://ctrlalt.museum/ctrlalter/> and send the confirmation to dino@compvter.it.

| Donation | Gift credits (1 credit = 1 described photo) |
|---|---|
| €5 | 500 |
| €45 | 5,000 |
| €90 | 10,000 |
| €150 | 20,000 |
| any amount | 100 per euro |

The service is experimental and runs on a few volunteer GPUs; codes are valid for 365 days. Details in the [English guide](docs/GUIDE.md#141-how-to-get-a-credit-code-experimental-service).

## Documentation

- [Full guide in English](docs/GUIDE.md) ([PDF](docs/Labellula-Guide.pdf)): installation, configuration, use, ICCD records, remote processing, troubleshooting.
- [Changelog](CHANGELOG.md) (in Italian). The version in use is shown at the bottom of the page, which tells you when a new one is out. **0.3.x** = fixes, just update; **0.4** = new features, read the changelog first · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)
- [Labellula and your data](docs/PRIVACY.md) (privacy, in Italian and English)
- Ideas, bugs, wrong records: the **💬 Feedback** button at the bottom of the page, no account needed.

## License and author

Code under [AGPL-3.0](LICENSE). The ctrlalt.museum and comPVter logos are trademarks of the association; the example photos are CC BY 4.0 (see [examples](examples/README.md)).

**Dino Baldi**, Pavia · for [ctrlalt.museum](https://ctrlalt.museum/) and the [comPVter](https://ctrlalt.museum/compvter/) association. Like the project? A star on GitHub helps, and a [donation to the museum](https://ctrlalt.museum/ctrlalter/) keeps the computers that made history running.
