"""Descrizione delle foto: per ogni immagine scrive una scheda .txt nella sottocartella `_txt`.

    python -m labellula descrivi [--cartella X] [--limite N] [--rifai]

Il formato della scheda è lo stesso del codice legacy (prompt v4), così le schede vecchie e nuove
si leggono e si cercano allo stesso modo (vedi schede.py). Il lavoro si può interrompere e riprendere:
le foto che hanno già una scheda vengono saltate.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import foto as F
from .indice import trova_foto
from .modifica import corretta_a_mano
from .motori import Interrotta, Risposta
from .scrittura import descritta

VERSIONE_PROMPT = "v6"   # predefinita dalla 0.4.0; "v5" (scheda tutta del modello) e "v4" restano per confronto
# Etichetta scritta nelle schede: cambia a ogni modifica del testo del prompt, così si sa sempre cosa ha generato cosa
ETICHETTE = {"v4": "v4", "v5": "v5.5", "v6": "v6.0"}   # v5.3: senza cartelle niente «(dalla cartella)»; v5.4: EXIF non ripetuti, luce non inventata; v5.5: «non determinabile» senza fonte


LINGUE = {"it": "italiano", "en": "English", "fr": "français", "de": "Deutsch", "es": "español"}
NOMI_IN_INGLESE = {"it": "Italian", "en": "English", "fr": "French", "de": "German", "es": "Spanish"}


def etichetta(versione: str, lingua: str = "it", profilo: str = "") -> str:
    """'v5.5' per l'italiano, 'v5.5-en' per le altre lingue, '+museo' con il profilo museale:
    cambiare lingua o profilo = schede da aggiornare."""
    e = ETICHETTE.get(versione, versione)
    e = e if lingua in ("", "it") or versione == "v4" else f"{e}-{lingua}"
    return e + ("+museo" if profilo == "museo" and versione != "v4" else "")

CATEGORIE_PREDEFINITE = [
    "lavoro", "hardware-vintage", "famiglia-e-amici", "viaggi-e-vacanze",
    "insetti-e-natura", "astronomia", "documenti-e-libri", "altro",
]
CATEGORIE_PER_LINGUA = {
    "en": ["work", "vintage-hardware", "family-and-friends", "travel", "insects-and-nature", "astronomy",
           "documents-and-books", "other"],
    "fr": ["travail", "materiel-ancien", "famille-et-amis", "voyages", "insectes-et-nature", "astronomie",
           "documents-et-livres", "autre"],
    "de": ["arbeit", "historische-computer", "familie-und-freunde", "reisen", "insekten-und-natur", "astronomie",
           "dokumente-und-buecher", "sonstiges"],
    "es": ["trabajo", "hardware-antiguo", "familia-y-amigos", "viajes", "insectos-y-naturaleza", "astronomia",
           "documentos-y-libros", "otros"],
}

PROMPT = """Sei un archivista di fotografie. Descrivi in italiano, nel modo più dettagliato e fedele possibile, questa immagine.

Contesto (serve solo a orientarti: NON è scritto nell'immagine e NON va copiato nelle trascrizioni o nelle parole chiave, a meno che tu lo veda davvero):
{contesto}
Rispondi con testo semplice, senza markdown e senza asterischi, in queste sei sezioni:
DESCRIZIONE: soggetto principale, oggetti, ambiente, colori, azione in corso. Se ci sono persone, specifica se indossano divise scout, magliette di eventi (es. CoderDojo, fiere) o abbigliamenti particolari legati al contesto.
TESTI VISIBILI: trascrivi lettera per lettera scritte, marche, modelli ed etichette realmente leggibili. Sulle schede elettroniche NON trascrivere le serigrafie dei componenti minuscoli generici (es. CF1, R12, C3), ma solo i testi e le marche principali dei chip. Se non ce ne sono scrivi "nessuno".
LUOGO E PERIODO: dove e quando è stata scattata la foto. Nelle foto astronomiche, se è presente una cornice con testi (nome target, tempo di posa, coordinate), trascrivili fedelmente qui. Se non determinabile scrivi "non determinabile".
CATEGORIA: scegli una sola etichetta tra questo elenco fisso, scrivendola esattamente così: {categorie}
PERSONE: se non ci sono persone scrivi "nessuna". Se ci sono, scrivi solo quante e se i volti sono ben visibili. Non provare a indovinare chi sono e non inventare nomi.
PAROLE CHIAVE: da 8 a 15 parole chiave separate da virgole, solo su ciò che è nell'immagine. Niente parole generiche come "fotografia" o "archivio".

Regole:
- Descrivi solo ciò che vedi. Se un dettaglio non è chiaro, dillo invece di inventare.
- Parla dello stato di conservazione solo per oggetti e hardware vintage.
- Se c'è un carrello elevatore: marca, modello, portata, cabina, tipo di montante e targhetta.
- Se c'è hardware vintage: marca, modello esatto e periferiche. Specifica se sembra in fase di restauro (smontato, cavi a vista, ambiente da laboratorio) o in esposizione (stile museale o evento pubblico).
- Se c'è un insetto/animale: famiglia o ordine, ambiente.
- Se è una foto astronomica: soggetto, e se leggibili i dati strumentali in sovrimpressione.
- Non indovinare marche o modelli che non sono scritti o inequivocabili."""

PROMPT_V5 = """Sei un archivista fotografico esperto. Scrivi in italiano la scheda di catalogo di questa immagine: precisa, ricca di dettagli verificabili, utile a ritrovarla tra decine di migliaia di foto.

INFORMAZIONI SULLA FOTO (non sono scritte nell'immagine):
{contesto}
Come usarle:
- Le cartelle sono state scritte a mano dal fotografo: per luogo, data, evento e persone presenti sono di solito la fonte più affidabile. Usale, indicando sempre la fonte tra parentesi.
- Quando l'informazione è "confermata" puoi darla per certa. Quando è "presunta" usala come probabile. Quando è "in contrasto", riporta entrambe le versioni.
- Il profilo del fotografo dice cosa fotografa DI SOLITO: non usarlo per decidere cosa c'è in QUESTA foto.
- Se l'immagine contraddice le informazioni (per esempio la cartella dice "mare" ma vedi montagne), fidati dell'immagine e segnalalo in DUBBI.
- Se le informazioni danno un luogo, anche solo presunto, scrivilo in LUOGO E PERIODO: non scrivere "non determinabile" per il fatto che non lo vedi nell'immagine.
- Se il luogo preciso non è noto ma le cartelle o l'immagine indicano il tipo di luogo (casa, giardino, museo, palestra, aeroporto, cucina...), scrivi il tipo di luogo con la fonte, per esempio "soggiorno di un'abitazione (dedotto dall'immagine)", invece di "non determinabile".
- Scrivi "confermato" solo se qui sopra c'è scritto "confermato". Non dire mai che il GPS conferma qualcosa se il GPS non è indicato.

Rispondi con testo semplice, senza markdown e senza asterischi, con queste {quante} sezioni nell'ordine, ognuna che inizia con il nome della sezione seguito da due punti:
TITOLO: una riga di al massimo 12 parole: soggetto principale e, se noti, occasione e luogo. Esempio: "Commodore PET 2001 in esposizione a una mostra di computer storici".
DESCRIZIONE: da 4 a 8 frasi. Prima il soggetto principale, poi gli altri elementi dal primo piano allo sfondo, l'ambiente (interno o esterno, tipo di luogo), i colori dominanti, la luce, il momento della giornata e la stagione se riconoscibili, il meteo, l'azione in corso. Dai numeri quando puoi (quanti oggetti, quante persone). Nomina gli oggetti con il termine più preciso che sei sicuro di conoscere ("macchina da scrivere Olivetti" invece di "oggetto", "Vespa" solo se è chiaramente una Vespa).
TESTI VISIBILI: trascrivi fedelmente, separati da virgole, scritte, insegne, marche, modelli, cartelli di musei ed etichette realmente leggibili. Non trascrivere le sigle minuscole dei componenti elettronici (R12, C3). Se una scritta è leggibile solo in parte, scrivi la parte certa e "[...]". Se non ce ne sono: "nessuno".
LUOGO E PERIODO: dove e quando (data e ora esatte se note, più il momento della giornata), con la fonte tra parentesi per ogni informazione: (dalla cartella), (dalla cartella, confermato dal GPS), (dal GPS), (da EXIF), (dal nome del file), (dedotto dall'immagine). Esempio: "Torino, Piemonte (dalla cartella, confermato dal GPS); 4 febbraio 2024, mattina (da EXIF); palazzetto dello sport (dedotto dall'immagine)". Se niente è determinabile: "non determinabile". Ciò che non è determinabile non ha fonte: scrivi solo "non determinabile", mai "non determinabile (dalla cartella)".
OCCASIONE: l'evento o l'attività (gara, compleanno, vacanza, visita a un museo, lavoro, restauro, esperimento...), con la fonte tra parentesi. Se non si capisce: "non determinabile".
CATEGORIA: una sola etichetta di questo elenco, scritta esattamente così: {categorie}
PERSONE: "nessuna" se non ci sono persone. Altrimenti: quante sono, età approssimativa (bambino, ragazzo, adulto, anziano), cosa fanno, abbigliamento (divise, maglie di squadre o di eventi), se i volti sono ben visibili. Non riconoscere nessuno dal volto e non attribuire nomi a persone specifiche. Se le cartelle contengono nomi propri di persona, aggiungi alla fine "Le cartelle citano: ..." (es. "Le cartelle citano: Anna"); se non ne contengono non aggiungere niente.
ASPETTI FOTOGRAFICI: tipo di scatto (ritratto, panorama, macro, foto da drone, notturna, lunga esposizione, controluce, scansione di una stampa o di un documento, foto di uno schermo...), inquadratura e punto di vista, messa a fuoco, difetti evidenti (mossa, sfocata, sovraesposta, sottoesposta). Non ripetere fotocamera, obiettivo, focale, diaframma, tempi e ISO: sono già nella scheda (e con obiettivi manuali i dati EXIF possono essere sbagliati).
PAROLE CHIAVE: da 10 a 20 parole chiave separate da virgole: oggetti, marche e modelli, luogo, occasione, ambiente, colori principali. Comprendi il luogo e l'occasione delle cartelle se coerenti con l'immagine. Niente parole generiche come "fotografia", "immagine" o "archivio".
{oggetto}DUBBI: cosa non è sicuro o è in contrasto (immagine contro cartella, scritte poco leggibili, modello incerto). Se non ce ne sono: "nessuno".

Regole:
- Descrivi solo ciò che vedi o che le informazioni dichiarano, sempre con la fonte. Mai inventare.
- Scrivi tutto in italiano, anche i nomi degli animali e degli oggetti comuni (volpe, non fox).
- Non indovinare marche o modelli che non sono scritti o inequivocabili: scrivi "probabilmente" o descrivi la forma.
- Non dare nomi propri di luoghi (paese, chiesa, monte, edificio) solo perché l'immagine somiglia a un posto: scrivili solo se sono leggibili nella foto, se vengono dal GPS o dalle cartelle, o se il luogo è famosissimo e inconfondibile (Colosseo, Torre Eiffel). Altrimenti descrivi il tipo di luogo, per esempio "chiesa romanica con campanile in pietra in una valle alpina".
- Hardware e oggetti vintage: marca, modello esatto se leggibile, periferiche, stato di conservazione; specifica se sembra in restauro (smontato, cavi a vista, banco da laboratorio) o in esposizione (museo, fiera, evento pubblico).
- Veicoli, carrelli elevatori e macchinari: marca, modello, tipo, colore, targhe o targhette leggibili.
- Animali, insetti e piante: il nome comune e, se sicuro, la famiglia o l'ordine; l'ambiente.
- Astronomia: soggetto (Luna, pianeta, nebulosa, galassia, via lattea, scie di stelle) e i dati in sovrimpressione se leggibili. La luce di Luna, Sole, pianeti e stelle è naturale: non parlare di illuminazione artificiale.
- Luce: descrivi il tipo di luce (naturale, artificiale, flash) solo se si riconosce dall'immagine; se non si capisce, non dirlo.
- Documenti, libri e schermi: titolo, autore o editore se leggibili, lingua, tipo di documento. Non trascrivere dati personali come indirizzi, codici fiscali o numeri di documenti: scrivi "[dato personale]"."""

PROMPT_V5_EN = """You are an expert photo archivist. Write the catalogue record of this image in {lingua}: precise, rich in verifiable details, useful to find it again among tens of thousands of photos.

INFORMATION ABOUT THE PHOTO (not written in the image; some lines may be in Italian, read them as information):
{contesto}
How to use it:
- The folder names were written by hand by the photographer: for place, date, event and people present they are usually the most reliable source. Use them, always giving the source in brackets.
- When information is marked "confermata/confermato" (confirmed) you can treat it as certain. "Presunta/presunto" (presumed) means probable. "In contrasto" (conflicting) means you must report both versions.
- The photographer's profile says what they USUALLY photograph: do not use it to decide what is in THIS photo.
- If the image contradicts the information (for example the folder says "sea" but you see mountains), trust the image and say so in DOUBTS.
- If the information gives a place, even only presumed, write it in PLACE AND DATE: do not write "not determinable" just because you do not see it in the image.
- If the exact place is unknown but the folders or the image show the kind of place (home, garden, museum, gym, airport, kitchen...), write the kind of place with its source, for example "living room of a home (inferred from the image)".
- Write "confirmed" only if it says so above. Never say that GPS confirms something if no GPS is given.

Answer in plain text, no markdown and no asterisks, with these {quante} sections in this order. Keep the section names in English exactly as written; write the content in {lingua}:
TITLE: one line of at most 12 words: main subject and, if known, occasion and place.
DESCRIPTION: 4 to 8 sentences. First the main subject, then the other elements from foreground to background, the setting (indoors or outdoors, kind of place), dominant colours, light, time of day and season if recognisable, weather, the action taking place. Give numbers when you can. Name objects with the most precise term you are sure of.
VISIBLE TEXT: faithfully transcribe, separated by commas, the writings, signs, brands, models, museum labels and tags that are really legible. Do not transcribe the tiny codes of electronic components. If a writing is only partly legible, write the certain part and "[...]". If there is none: the word for "none" in {lingua}.
PLACE AND DATE: where and when (exact date and time if known, plus the time of day), with the source in brackets for each piece of information: (from the folder), (from the folder, confirmed by GPS), (from GPS), (from EXIF), (from the file name), (deduced from the image) – translated into {lingua}. If nothing can be determined, say so in {lingua}. What cannot be determined has no source: never add a source in brackets to "not determinable".
OCCASION: the event or activity, with the source in brackets. If unclear, say so in {lingua}.
CATEGORY: exactly one label from this fixed list, written exactly like this: {categorie}
PEOPLE: "none" (in {lingua}) if there are no people. Otherwise: how many, approximate age (child, young person, adult, elderly), what they are doing, clothing, whether faces are clearly visible. Do not recognise anyone by their face and do not attribute names to specific people. If the folders contain people's first names, add at the end the equivalent of "The folders mention: ..."; if they do not, add nothing.
PHOTOGRAPHIC ASPECTS: kind of shot (portrait, landscape, macro, drone photo, night, long exposure, backlight, scan of a print or document, photo of a screen...), framing and point of view, focus, obvious defects (blurred, out of focus, over- or underexposed). Do not repeat camera, lens, focal length, aperture, shutter speed and ISO: they are already in the record (and with manual lenses the EXIF data may be wrong).
KEYWORDS: 10 to 20 keywords separated by commas, in {lingua}: objects, brands and models, place, occasion, setting, main colours. Include the place and occasion from the folders if consistent with the image. No generic words like "photo", "image" or "archive".
{oggetto}DOUBTS: what is uncertain or conflicting. If nothing, the word for "none" in {lingua}.

Rules:
- Describe only what you see or what the information states, always with the source. Never invent.
- Write everything in {lingua}, including the names of animals and common objects.
- Do not guess brands or models that are not written or unmistakable: say "probably" or describe the shape.
- Do not give proper names of places (town, church, mountain, building) just because the image looks like a place: write them only if they are readable in the photo, come from GPS or folders, or the place is world-famous and unmistakable (Colosseum, Eiffel Tower). Otherwise describe the kind of place, for example "Romanesque church with a stone bell tower in an Alpine valley".
- Vintage hardware and objects: brand, exact model if legible, peripherals, condition; say whether it looks under restoration or on display (museum, fair, public event).
- Vehicles and machinery: brand, model, type, colour, legible plates or tags.
- Animals, insects and plants: common name and, if sure, family or order; the environment.
- Astronomy: subject and the overlaid data if legible. The light of the Moon, Sun, planets and stars is natural: do not speak of artificial lighting.
- Light: describe the kind of light (natural, artificial, flash) only if it can be recognised from the image; if not, do not mention it.
- Documents, books and screens: title, author or publisher if legible, language, kind of document. Do not transcribe personal data such as addresses or ID numbers: write "[personal data]"."""

# ---- prompt v6 (0.4.0): luogo e periodo, occasione, persone e aspetti fotografici li scrive il processore
# (processore.py), gratis e senza scheda video; il modello scrive solo ciò che richiede di «vedere» la foto.
SEZIONI_DEL_PROCESSORE = ("LUOGO E PERIODO:", "OCCASIONE:", "PERSONE:", "ASPETTI FOTOGRAFICI:",
                          "PLACE AND DATE:", "OCCASION:", "PEOPLE:", "PHOTOGRAPHIC ASPECTS:")


def _prompt_v6(p5: str, en: bool) -> str:
    righe = [r for r in p5.splitlines() if not r.startswith(SEZIONI_DEL_PROCESSORE)]
    out = []
    for r in righe:
        if r.startswith(("- Se le informazioni danno un luogo", "- If the information gives a place")):
            r = ("- Use the place and the occasion of the information, even if only presumed, in the TITLE and the "
                 "KEYWORDS when they are consistent with the image." if en else
                 "- Usa il luogo e l'occasione delle informazioni, anche se solo presunti, nel TITOLO e nelle PAROLE "
                 "CHIAVE quando sono coerenti con l'immagine.")
        elif r.startswith(("- Se il luogo preciso non è noto", "- If the exact place is unknown")):
            r = ("- Place and date, occasion, number of faces and technical aspects are already written in the record by "
                 "the program: do not write separate sections for them." if en else
                 "- Luogo e periodo, occasione, numero di volti e aspetti tecnici li scrive già il programma nella scheda: "
                 "non scrivere sezioni apposta.")
        elif r.startswith(("DESCRIZIONE:", "DESCRIPTION:")):
            r += (" If there are people: how many, approximate age, what they are doing and how they are dressed "
                  "(uniforms, team or event shirts); do not recognise anyone and do not give names." if en else
                  " Se ci sono persone: quante, età approssimativa, cosa fanno e come sono vestite (divise, maglie di "
                  "squadre o di eventi); non riconoscere nessuno e non dare nomi.")
        out.append(r)
    return "\n".join(out)


PROMPT_V6 = _prompt_v6(PROMPT_V5, False)
PROMPT_V6_EN = _prompt_v6(PROMPT_V5_EN, True)

AVVISO_RIPETIZIONE = (
    "[ATTENZIONE: il modello ha ripetuto una frase all'infinito e la risposta "
    "è stata troncata. Descrizione probabilmente incompleta, da rigenerare o "
    "controllare a mano.]\n\n"
)


# ---------------------------------------------------------------- prompt
def componi_prompt(foto: Path, info: F.InfoFoto, contesto_fotografo: str, categorie: list[str],
                   con_percorso: bool = True, versione: str = "v4", luoghi_noti: dict | None = None,
                   lingua: str = "it", profilo: str = "") -> str:
    """`con_percorso=False` toglie cartella, nome del file e luogo: da usare con un motore remoto
    se l'utente non vuole che quei dati escano dal PC. `lingua`: lingua della scheda (solo prompt v5).
    `profilo="museo"`: sezione OGGETTO con la terminologia catalografica (solo prompt v5)."""
    if versione in ("v5", "v6"):
        return _prompt_v5(info, contesto_fotografo, categorie, con_percorso, luoghi_noti, lingua, profilo, versione)
    righe = []
    if contesto_fotografo:
        righe.append(f"- Il fotografo: {contesto_fotografo}")
    if con_percorso:
        try:
            cartella = foto.parent.relative_to(foto.anchor).as_posix() or "(radice)"
        except ValueError:
            cartella = str(foto.parent)
        righe += [f"- Cartella: {cartella}", f"- Nome del file: {foto.name}"]
    righe.append(f"- Data: {info.quando}")
    if con_percorso:
        righe.append(f"- Luogo GPS: {info.luogo or 'non disponibile'}")
    return PROMPT.format(contesto="\n".join(righe) + "\n", categorie=", ".join(categorie))


def luoghi_noti_citati(indizi, luoghi_noti: dict) -> list[str]:
    """Voci del dizionario personale (config: descrizione.luoghi_noti) che compaiono nelle cartelle."""
    if not indizi or not luoghi_noti:
        return []
    import re
    testo = " ".join(indizi.cartelle).lower()
    return [f'"{k}" = {v}' for k, v in luoghi_noti.items()
            if re.search(r"(?<!\w)" + re.escape(str(k).lower()) + r"(?!\w)", testo)]


def ripulisci(testo: str, senza_cartelle: bool = False) -> str:
    """Toglie le frasi vuote che il modello aggiunge nonostante le istruzioni. Con `senza_cartelle`
    (le cartelle non sono state mandate al modello) toglie ogni «Le cartelle citano…»: sarebbe inventato."""
    import re
    if senza_cartelle:
        testo = re.sub(r"[ \t]*(Le cartelle citano|The folders mention)\b[^\n]*", "", testo, flags=re.I)
    # OGGETTO: «Definizione: …; …» → senza le virgolette che il modello copia dall'esempio
    testo = re.sub(r"^((?:OGGETTO|OBJECT):\s*)[«\"“']\s*(.*?)\s*[»\"”']?\s*$", r"\1\2", testo, flags=re.M)
    # ciò che non si sa non ha fonte: «non determinabile (dalla cartella)» → «non determinabile»
    testo = re.sub(r"((?:non determinabil[ei]|sconosciut[ao]|not determinable|unknown)[^;()\n]{0,40}?)\s*"
                   r"\((?:dall[ae]? |da |dal |dedott|from |inferred)[^)\n]*\)", r"\1", testo, flags=re.I)
    testo = re.sub(r"\s*Le cartelle citano:\s*(nessun[oa]?|non |\"|')[^\n]*", "", testo, flags=re.I)
    return re.sub(r"\s*The folders mention:\s*(none|no |nothing|\"|')[^\n]*", "", testo, flags=re.I)


NESSUNA_CARTELLA = ("- Cartelle: nessuna informazione (i nomi delle cartelle non sono stati forniti). Non usare mai la "
                    "fonte \"(dalla cartella)\" e non citare cartelle: luogo, data e occasione solo da EXIF, GPS o da ciò "
                    "che vedi (\"dedotto dall'immagine\"); se non si capiscono, \"non determinabile\".")
NESSUNA_CARTELLA_EN = ("- Folders: no information (folder names were not provided). Never use the source \"(from the folder)\" "
                       "and do not mention folders: place, date and occasion only from EXIF, GPS or what you see "
                       "(\"inferred from the image\"); if they cannot be told, \"not determinable\".")


OGGETTO = ("OGGETTO: solo se la foto documenta un oggetto (strumento, macchina, computer, opera, reperto), con la "
           "terminologia della catalogazione museale e su una riga, campi separati da punto e virgola: «Definizione: "
           "<tipologia generica al singolare, es. calcolatore elettronico da tavolo, macchina per scrivere, oscilloscopio>; "
           "Denominazione: <nome commerciale o modello se leggibile o inequivocabile>; Costruttore: <se leggibile>; "
           "Materia: <materiali visibili>; Tecnica: <se riconoscibile>; Datazione: <anno o periodo, con il criterio tra "
           "parentesi: da iscrizione, da modello noto, da confronto>». Per ciò che non si vede scrivi «non determinabile». "
           "Se la foto non documenta un oggetto: \"nessuno\".\n")
OGGETTO_EN = ("OBJECT: only if the photo documents an object (instrument, machine, computer, artwork, find), using museum "
              "cataloguing terminology on one line, fields separated by semicolons: «Definizione: <generic type in the "
              "singular, e.g. desktop electronic calculator, typewriter, oscilloscope>; Denominazione: <trade name or "
              "model if legible or unmistakable>; Costruttore: <if legible>; Materia: <visible materials>; Tecnica: <if "
              "recognisable>; Datazione: <year or period, with the criterion in brackets: from inscription, from known "
              "model, by comparison>». Keep the field names in Italian, write the values in {lingua}. For what cannot be "
              "seen write the word for \"not determinable\". If the photo does not document an object: the word for \"none\".\n")


def _prompt_v5(info: F.InfoFoto, contesto_fotografo: str, categorie: list[str], con_percorso: bool,
               luoghi_noti: dict | None = None, lingua: str = "it", profilo: str = "", versione: str = "v5") -> str:
    r = []
    if contesto_fotografo:
        r.append(f"- Profilo del fotografo: {contesto_fotografo}")
    museo = profilo == "museo"
    ha_cartelle = bool(con_percorso and info.indizi and not info.indizi.vuoti)
    if ha_cartelle:
        r += info.indizi.righe_prompt()
        noti = luoghi_noti_citati(info.indizi, luoghi_noti or {})
        if noti:
            r.append("- Nomi delle cartelle spiegati dal fotografo (affidabili): " + "; ".join(noti))
    if not ha_cartelle:      # elaborazione remota o nessun indizio: il modello non deve inventarsi una cartella
        r.append(NESSUNA_CARTELLA_EN if lingua not in ("", "it") else NESSUNA_CARTELLA)
    quando = info.quando if ha_cartelle else info.quando.replace(" (prova a dedurla dalla cartella)", "")
    r.append(f"- Data e ora dello scatto: {quando}")
    r.append(riga_data_odierna(lingua))
    lat = info.exif.get("GPSLatitude") if isinstance(info.exif.get("GPSLatitude"), (int, float)) else None
    sm = F.stagione_momento(F.data_exif(info.exif), lat)
    if sm:
        r.append(f"- Stagione e momento della giornata dalla data EXIF: {sm} (presunti: l'orologio della "
                 "fotocamera può essere sbagliato, controlla con luce, ombre e vegetazione e segnala in DUBBI se non tornano)")
    if con_percorso and info.luogo:
        r.append(f"- Luogo dal GPS: {info.luogo}")
    formato = (info.metriche or {}).get("formato")
    if formato:      # il modello vede l'immagine ma sbaglia spesso l'orientamento: glielo diciamo
        en = lingua not in ("", "it")
        nome = {"Panoramica": "panoramic", "Orizzontale": "landscape", "Verticale": "portrait", "Quadrata": "square"}.get(formato, formato) if en else formato.lower()
        r.append(f"- {'Image format' if en else 'Formato della foto'}: {nome} ({info.metriche.get('larghezza')}×{info.metriche.get('altezza')} px)")
    if (info.metriche or {}).get("termica"):
        r.append("- Thermal image (thermal camera): colours or greys show temperature, it is not a black-and-white "
                 "photo; the low resolution is normal for the sensor" if lingua not in ("", "it") else
                 "- Immagine termica (termocamera): colori o grigi indicano la temperatura, non è una foto in bianco "
                 "e nero; la bassa risoluzione è normale per il sensore")
    camera = " ".join(str(x) for x in (info.exif.get("Make"), info.exif.get("Model")) if x)
    tecnica = " · ".join(str(x) for x in (camera, info.exif.get("LensModel"), F.scatto(info.exif)) if x)
    if tecnica:
        r.append(f"- Fotocamera e scatto (dati EXIF, già scritti nella scheda: non ripeterli): {tecnica}")
    if lingua not in ("", "it"):
        nome = NOMI_IN_INGLESE.get(lingua, "English")
        if versione == "v6":
            return PROMPT_V6_EN.format(contesto="\n".join(r) + "\n", categorie=", ".join(categorie), lingua=nome,
                                       oggetto=OGGETTO_EN.format(lingua=nome) if museo else "",
                                       quante="seven" if museo else "six")
        return PROMPT_V5_EN.format(contesto="\n".join(r) + "\n", categorie=", ".join(categorie), lingua=nome,
                                   oggetto=OGGETTO_EN.format(lingua=nome) if museo else "",
                                   quante="eleven" if museo else "ten")
    if versione == "v6":
        return PROMPT_V6.format(contesto="\n".join(r) + "\n", categorie=", ".join(categorie),
                                oggetto=OGGETTO if museo else "", quante="sette" if museo else "sei")
    return PROMPT_V5.format(contesto="\n".join(r) + "\n", categorie=", ".join(categorie),
                            oggetto=OGGETTO if museo else "", quante="undici" if museo else "dieci")


def riga_data_odierna(lingua: str = "it", oggi=None) -> str:
    """Il modello ha una data di addestramento più vecchia e senza questa riga segnala in DUBBI le foto
    recenti come «data futura» (segnalazione di Luca Salviati)."""
    from datetime import date
    oggi = oggi or date.today()
    if lingua not in ("", "it"):
        return (f"- Today's date: {oggi:%d/%m/%Y}. Photos taken up to today are normal: never call a date "
                "up to today «future» or the camera clock wrong just because it is recent")
    return (f"- Data di oggi: {oggi:%d/%m/%Y}. Le foto scattate fino a oggi sono normali: non scrivere mai che "
            "una data fino a oggi è «futura» o che l'orologio è sbagliato solo perché è recente")


def degenerata(testo: str) -> bool:
    """True se il modello si è incantato (stessa frase ripetuta o elenchi infiniti di sigle)."""
    import re
    frasi = [r.strip() for r in re.split(r"[.\n]", testo) if len(r.strip()) > 8]
    if frasi:
        conta: dict[str, int] = {}
        for r in frasi:
            conta[r] = conta.get(r, 0) + 1
        if max(conta.values()) >= 4:
            return True
    return len(re.findall(r"\b[A-Z]{1,4}\d{1,4}\b", testo)) > 20


# ---------------------------------------------------------------- scheda
def cartella_relativa(foto: Path, radice: Path | None) -> str:
    """Cartella della foto rispetto alla radice dell'archivio, con barre "/" ("." se è la radice).
    Nella scheda non finisce il percorso completo del disco (nome utente, lettere di unità): la scheda
    resta valida se l'archivio si sposta e si può condividere senza rivelare com'è fatto il computer."""
    if radice is not None:
        try:
            return foto.parent.resolve().relative_to(Path(radice).resolve()).as_posix() or "."
        except (ValueError, OSError):
            pass
    return foto.parent.name or "."


def piede(foto: Path, info: F.InfoFoto, modello: str, versione: str = "v4", lingua: str = "it",
          radice: Path | None = None, profilo: str = "") -> list[str]:
    e, m = info.exif, info.metriche
    righe = [f"File: {foto.name}", f"Cartella: {cartella_relativa(foto, radice)}", f"Data: {info.quando}"]
    if info.luogo:
        righe.append(f"Luogo GPS: {info.luogo}")
    camera = " ".join(str(x) for x in (e.get("Make"), e.get("Model")) if x)
    if camera:
        righe.append("Fotocamera: " + camera + (f" · {e['LensModel']}" if e.get("LensModel") else ""))
    software = e.get("Software") or e.get("ProcessingSoftware")
    if software:
        righe.append(f"Software: {software}")
    s = F.scatto(e)
    if s:
        righe.append(f"Scatto: {s}")
    righe.append(f"Dimensioni: {m['larghezza']}x{m['altezza']} px ({m['formato']})")
    righe.append("Qualità: " + F.qualita(m["larghezza"], m["altezza"], m.get("nitidezza"), m.get("termica", False)))
    righe.append(f"Peso file: {m['peso_mb']:.2f} MB")
    righe.append(f"Luminosità media: {m['luminosita']:.1f}/255")
    if "phash" in m:
        righe.append(f"Hash percettivo: {m['phash']}")
    if "nitidezza" in m:
        righe.append(f"Nitidezza (indice): {m['nitidezza']:.1f}")
    if info.indizi and info.indizi.riga_piede():
        righe.append(f"Indizi dalle cartelle: {info.indizi.riga_piede()}")
    righe.append(f"Generato con: {modello} (prompt {etichetta(versione, lingua, profilo)})")
    from . import __version__
    righe.append(f"Labellula: {__version__}")
    return righe


def file_scheda(foto: Path, cartella_txt: str) -> Path:
    return foto.parent / cartella_txt / (foto.stem + ".txt")


def scrivi_scheda(dest: Path, testo: str, righe_piede: list[str]) -> None:
    if not dest.parent.exists():
        dest.parent.mkdir(exist_ok=True)
        from .cartella_schede import nascondi
        nascondi(dest.parent)          # «.txt» su Windows: attributo nascosto
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(testo + "\n\n---\n" + "\n".join(righe_piede) + "\n", encoding="utf-8")
    tmp.replace(dest)  # scrittura atomica: mai schede a metà


def descrivi_foto(foto: Path, motore, opzioni: "Opzioni") -> tuple[Path, bool, str]:
    """Descrive una foto e scrive la scheda. Restituisce (file scheda, da_verificare, titolo)."""
    info, im = F.analizza(foto, opzioni.radice)
    prompt = componi_prompt(foto, info, opzioni.contesto, opzioni.categorie,
                            con_percorso=motore.locale or opzioni.percorso_al_remoto, versione=opzioni.versione,
                            luoghi_noti=opzioni.luoghi_noti, lingua=opzioni.lingua, profilo=opzioni.profilo)
    jpeg = F.copia_ridotta(im, opzioni.lato_massimo)
    lunghezza = 900 if opzioni.versione == "v4" else 1500
    r: Risposta = motore.descrivi(jpeg, prompt, lunghezza=lunghezza)
    if len(r.testo) < 20:
        raise RuntimeError("risposta vuota o troppo corta dal modello")
    da_verificare = False
    if r.troncata or degenerata(r.testo):
        r = motore.descrivi(jpeg, prompt, ripetizioni=1.5, lunghezza=lunghezza)
        da_verificare = r.troncata or degenerata(r.testo)
    senza_cartelle = not (motore.locale or opzioni.percorso_al_remoto) or not info.indizi or info.indizi.vuoti
    testo = (AVVISO_RIPETIZIONE if da_verificare else "") + ripulisci(r.testo, senza_cartelle)
    dest = file_scheda(foto, opzioni.cartella_txt)
    if opzioni.versione == "v6":
        scrivi_parte_modello(dest, foto, info, im, testo, motore.nome, opzioni)
    else:
        # v4/v5: la scheda è tutta del modello; le righe aggiunte da altri (persone riconosciute…) restano
        from .scrittura import aggiorna_scheda, scomponi, ORDINE_IT, ORDINE_EN
        av, sez, _, _ = scomponi(testo + "\n\n---\n")
        righe = piede(foto, info, motore.nome, opzioni.versione, opzioni.lingua, opzioni.radice, opzioni.profilo)
        aggiorna_scheda(dest, sezioni=sez, piede=righe, avviso=av,
                        chiavi_piede=frozenset(r.split(":", 1)[0] for r in righe) | {"Analizzato con"},
                        togli_sezioni=frozenset(ORDINE_IT + ORDINE_EN + [""]))
    import re
    m = re.search(r"^\s*(?:TITOLO|TITLE):\s*(.+)$", testo, re.M)
    return dest, da_verificare, (m.group(1).strip() if m else "")


SEZIONI_DEL_MODELLO = {"TITOLO", "DESCRIZIONE", "TESTI VISIBILI", "CATEGORIA", "PAROLE CHIAVE", "OGGETTO", "DUBBI",
                       "TITLE", "DESCRIPTION", "VISIBLE TEXT", "CATEGORY", "KEYWORDS", "OBJECT", "DOUBTS"}


def scrivi_parte_modello(dest: Path, foto: Path, info: F.InfoFoto, im, testo: str, modello: str, opzioni: "Opzioni"):
    """v6: il modello scrive solo le sue sezioni. Se la parte del processore manca (foto nuova), la fa adesso:
    ha la precedenza e non costa niente alla scheda video."""
    from . import __version__
    from . import processore as P
    from .scrittura import PIEDE_PROCESSORE, aggiorna_scheda, analizzata, coda, scomponi
    av, sez, _, _ = scomponi(testo + "\n\n---\n")
    sez = {k: v for k, v in sez.items() if k in SEZIONI_DEL_MODELLO}       # se ne scrive altre, si ignorano
    righe = [f"Generato con: {modello} (prompt {etichetta(opzioni.versione, opzioni.lingua, opzioni.profilo)})"
             f" · Labellula {__version__}", f"Labellula: {__version__}"]
    chiavi = {"Generato con", "Labellula"}
    c = coda(dest)
    # anche le schede del prompt completo (v3-v5): quelle sezioni le aveva scritte il modello, ora le rifà il processore
    if not analizzata(dest) or any(f"(prompt v{n}" in c for n in (3, 4, 5)):
        if P._det is None and opzioni.cartella_modelli:
            P.prepara_volti(opzioni.cartella_modelli)
        if P._sog is None and opzioni.cartella_modelli and getattr(opzioni, "soggetti", True):
            P.prepara_soggetti(opzioni.cartella_modelli)
        sez_p, piede_p = P.parte_processore(foto, info, im, opzioni.radice, opzioni.lingua)
        sez = {**sez, **sez_p}
        righe = [r for r in piede_p if not r.startswith("Labellula:")] + righe
        chiavi |= PIEDE_PROCESSORE
    aggiorna_scheda(dest, sezioni=sez, piede=righe, chiavi_piede=chiavi, avviso=av,
                    togli_sezioni=frozenset(SEZIONI_DEL_MODELLO | {""}))


# ---------------------------------------------------------------- lotto
@dataclass
class Opzioni:
    cartella_txt: str = "_txt"
    lato_massimo: int = 1344
    contesto: str = ""
    categorie: list[str] = field(default_factory=lambda: list(CATEGORIE_PREDEFINITE))
    percorso_al_remoto: bool = False
    versione: str = VERSIONE_PROMPT
    radice: Path | None = None        # radice dell'archivio: le cartelle sotto di lei sono indizi
    luoghi_noti: dict = field(default_factory=dict)   # "Casa" -> "abitazione del fotografo a ..."
    lingua: str = "it"                                 # lingua delle schede: it, en, fr, de, es
    profilo: str = ""                                  # "museo": sezione OGGETTO con terminologia catalografica
    cartella_modelli: Path | None = None               # modelli dei volti (per contare le persone, v6)
    soggetti: bool = True                              # soggetti riconosciuti dal processore (SigLIP)

    @classmethod
    def da_config(cls, cfg) -> "Opzioni":
        d = cfg.dati.get("descrizione") or {}
        return cls(cartella_txt=cfg["schede"]["cartella_txt"],
                   lato_massimo=int(cfg["modello"]["lato_massimo_px"]),
                   contesto=(d.get("contesto") or "").strip(),
                   categorie=_categorie(d.get("categorie"), str(d.get("lingua") or "it")),
                   lingua=str(d.get("lingua") or "it") if str(d.get("lingua") or "it") in LINGUE else "it",
                   percorso_al_remoto=bool(d.get("percorso_al_remoto", False)),
                   versione=_versione_config(d.get("prompt")),
                   cartella_modelli=(cfg.cartella_db_volti or cfg.cartella_dati / "volti") / "modelli",
                   soggetti=bool((cfg.dati.get("soggetti") or {}).get("attivi", True)),
                   profilo="museo" if str(d.get("profilo") or "").lower() == "museo" else "",
                   luoghi_noti={str(k): str(v) for k, v in (d.get("luoghi_noti") or {}).items()})


def _versione_config(v) -> str:
    """«v5» nei config scritti prima della 0.4.0 voleva dire «la versione predefinita»: ora è la v6.
    Per la scheda tutta scritta dal modello si mette «v5.5»; «v4» resta la v4."""
    v = str(v or VERSIONE_PROMPT).strip().lower()
    return {"v5": VERSIONE_PROMPT, "v5.5": "v5", "": VERSIONE_PROMPT}.get(v, v if v in ETICHETTE else VERSIONE_PROMPT)


def generata_con(scheda: Path) -> str:
    """'(prompt v5.1)' o simile, letto dalla fine della scheda ('' se non c'è)."""
    try:
        with scheda.open("rb") as fh:
            fh.seek(0, 2)
            fh.seek(max(0, fh.tell() - 1500))
            coda = fh.read().decode("utf-8", "replace")
    except OSError:
        return ""
    import re
    m = re.search(r"Generato con: .*\(prompt ([^)]+)\)", coda)
    return m.group(1) if m else ""


def _categorie(da_config, lingua: str) -> list[str]:
    """Le categorie del config; se sono quelle predefinite italiane e la lingua è un'altra, quelle della lingua."""
    lista = list(da_config or CATEGORIE_PREDEFINITE)
    if lingua in CATEGORIE_PER_LINGUA and lista == CATEGORIE_PREDEFINITE:
        return list(CATEGORIE_PER_LINGUA[lingua])
    return lista


def da_fare(radice: Path, estensioni, salta_cartelle, cartella_txt: str, rifai: bool = False,
            aggiorna_a: str | None = None, ricorsiva: bool = True):
    """(totale foto, foto da descrivere, foto con lo stesso nome di un'altra nella stessa cartella).

    `aggiorna_a="v5.1"`: rifà solo le schede generate con un prompt diverso (si riprende da dove si era)."""
    totale, visti, lista, doppi = 0, set(), [], []
    for f in trova_foto(radice, estensioni, salta_cartelle, ricorsiva):
        totale += 1
        dest = file_scheda(f, cartella_txt)
        if dest in visti:   # es. IMG_1.jpg e IMG_1.png: una sola scheda possibile (limite del formato)
            doppi.append(f)
            continue
        visti.add(dest)
        if not dest.exists() or (not descritta(dest) and not corretta_a_mano(dest)):
            lista.append(f)             # senza scheda, o con la sola parte del processore
        elif (rifai or (aggiorna_a and generata_con(dest) != aggiorna_a)) and not corretta_a_mano(dest):
            lista.append(f)             # le schede corrette a mano non si riscrivono mai
    return totale, lista, doppi


def esegui(radice: Path, motore, opzioni: Opzioni, estensioni, salta_cartelle, cartella_log: Path,
           limite: int = 0, rifai: bool = False, stampa: Callable[[str], None] = print, aggiorna: bool = False,
           avanzamento: Callable[[dict], None] | None = None, fermati: Callable[[], bool] | None = None,
           ricorsiva: bool = True) -> dict:
    """`avanzamento` riceve un dizionario dopo ogni foto; se `fermati()` diventa vero il lotto si ferma
    alla foto successiva (le schede già scritte restano). `ricorsiva=False`: solo le foto direttamente
    nella cartella, non quelle delle sottocartelle."""
    motore.controlla()
    if opzioni.radice is None:          # copia: le opzioni di chi chiama restano com'erano
        opzioni = replace(opzioni, radice=radice)
    stampa(f"Cerco le foto in {radice} ... (modello {motore.nome}, prompt {etichetta(opzioni.versione, opzioni.lingua, opzioni.profilo)})")
    totale, lista, doppi = da_fare(radice, estensioni, salta_cartelle, opzioni.cartella_txt, rifai,
                                   aggiorna_a=etichetta(opzioni.versione, opzioni.lingua, opzioni.profilo) if aggiorna else None,
                                   ricorsiva=ricorsiva)
    stampa(f"Trovate {totale} foto, da descrivere: {len(lista)}"
           + (f" ({len(doppi)} saltate perché hanno lo stesso nome di un'altra)" if doppi else ""))
    if limite:
        lista = lista[:limite]
        stampa(f"(limite: ne descrivo {len(lista)})")

    cartella_log.mkdir(parents=True, exist_ok=True)
    log_errori = cartella_log / "descrizione_errori.log"
    log_verifica = cartella_log / "descrizione_da_verificare.txt"
    t0, fatte, errori, verificare = time.time(), 0, 0, 0
    if avanzamento:
        avanzamento({"fatte": 0, "totale": len(lista), "foto": "", "esito": "", "secondi_mancanti": None,
                     "modello": motore.nome, "prompt": etichetta(opzioni.versione, opzioni.lingua, opzioni.profilo), "titolo": "",
                     "in_corso": lista[0].name if lista else ""})
    try:
        for i, f in enumerate(lista, 1):
            if fermati and fermati():
                stampa("Fermato su richiesta.")
                break
            t1 = time.time()
            titolo = ""
            if avanzamento:
                avanzamento({"in_corso": f.name, "cartella_in_corso": f.parent.name})
            try:
                _, dubbio, titolo = descrivi_foto(f, motore, opzioni)
                fatte += 1
                esito = "OK"
                if dubbio:
                    verificare += 1
                    esito = "OK, da verificare (ripetizioni)"
                    with log_verifica.open("a", encoding="utf-8") as fh:
                        fh.write(f"{f}\n")
            except Interrotta:
                stampa(f"Interrotto subito: {f.name} non è stata descritta, si rifà al prossimo avvio.")
                break
            except Exception as ex:
                errori += 1
                esito = f"ERRORE: {ex}"
                with log_errori.open("a", encoding="utf-8") as fh:
                    fh.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}\t{f}\t{ex}\n")
            media = (time.time() - t0) / i
            resto = media * (len(lista) - i)
            stampa(f"[{i}/{len(lista)}] {time.time() - t1:4.1f}s  mancano ~{resto / 60:.0f} min  {esito}  {f.name}")
            if avanzamento:
                avanzamento({"fatte": i, "totale": len(lista), "foto": f.name, "esito": esito, "titolo": titolo,
                             "secondi_mancanti": round(resto), "errori": errori, "da_verificare": verificare,
                             "secondi_foto": round(time.time() - t1, 1)})
    except KeyboardInterrupt:
        stampa("Interrotto. Rilancia lo stesso comando per riprendere da dove eri.")
    secondi = round(time.time() - t0, 1)
    stampa(f"Fine: {fatte} schede scritte ({verificare} da verificare), {errori} errori, in {secondi} s.")
    if errori:
        stampa(f"Errori in {log_errori}")
    if verificare:
        stampa(f"Da controllare: {log_verifica}")
    stampa("Per cercarle: python -m labellula indicizza (e vettori, per la ricerca per significato).")
    return {"totale": totale, "fatte": fatte, "errori": errori, "da_verificare": verificare, "secondi": secondi}
