"""Bozze di catalogazione secondo gli standard dell'ICCD (Istituto Centrale per il Catalogo e la Documentazione).

    python -m labellula iccd --scheda F   [--cartella X] [--uscita bozza.csv] [--formato csv|testo]
    python -m labellula iccd --scheda PST [...]

Normative di riferimento (ICCD, versione 4.00): «F - Fotografia» (struttura dei dati e norme di compilazione,
https://iccd.cultura.gov.it/it/ricercanormative/62/f-fotografia-4_00) e «PST - Patrimonio scientifico e
tecnologico» (https://iccd.cultura.gov.it/it/ricercanormative/66/pst-patrimonio-scientifico-e-tecnologico-4_00).

- Scheda F: il bene da catalogare è la FOTOGRAFIA (archivi e fondi fotografici, fototeche, giornali, studi).
- Scheda PST: la foto DOCUMENTA un oggetto scientifico o tecnologico (computer, strumenti, macchine): il bene è
  l'oggetto, e la foto finisce nella documentazione fotografica (FTA). È il caso di ctrlalt.museum.

Cosa fa Labellula e cosa resta a chi cataloga
- Compila i campi che si ricavano dalla scheda, dal file e dall'EXIF, con i termini dei vocabolari ICCD dove ci sono
  (es. MTX «BN»/«C», OGTD «fotografia digitale», DTM «analisi tecnica», FTAX «documentazione allegata»).
- I valori uguali per tutte le schede (codice regione, ente schedatore, ente competente, compilatore, funzionario,
  collocazione, profilo di accesso...) si scrivono UNA volta in config.yaml, sezione `iccd:`, con le sigle ICCD:
        iccd:
          NCTR: "03"
          ESC: "S123"
          CMPN: "Cognome, Nome"
- Tutti i campi OBBLIGATORI del tracciato compaiono anche se vuoti, e la colonna DA_COMPLETARE elenca quelli
  ancora da compilare: niente si perde e si vede subito quanto manca.
- È una BOZZA da verificare: ogni scheda lo dichiara in OSS (Osservazioni), con il modello che ha scritto la
  descrizione. I codici assegnati dall'ICCD (NCTN) e i giudizi del catalogatore restano a lui.

Formati: CSV (separatore «;», UTF-8 con BOM: si apre con Excel e LibreOffice; una riga per foto, una colonna per
sottocampo, intestazione «SIGLA - Nome», con «*» se obbligatorio) oppure testo nel formato degli esempi delle
norme ICCD (paragrafi, campi e sottocampi con le sigle), comodo da leggere e da ricopiare.
"""
from __future__ import annotations

import csv
import re
import time
from pathlib import Path

from .ids import id_foto
from .indice import trova_foto
from .schede import leggi_file

# Struttura: (paragrafo, nome, [(sigla, nome, obbligatorio)]) nell'ordine del tracciato ICCD 4.00.
# "obbligatorio" = obbligatorietà assoluta (*) del tracciato; le obbligatorietà alternative o di contesto ((*), *n)
# sono indicate con "alt" e conteggiate come da completare solo se nessuna alternativa è compilata.
STRUTTURA_F = [
    ("CD", "CODICI", [("TSK", "Tipo scheda", True), ("LIR", "Livello catalogazione", True),
                      ("NCTR", "Codice Regione", True), ("NCTN", "Numero catalogo generale", True),
                      ("ESC", "Ente schedatore", True), ("ECP", "Ente competente per tutela", True)]),
    ("OG", "BENE CULTURALE", [("AMB", "Ambito di tutela MiC", True), ("CTG", "Categoria", True),
                              ("OGTD", "Definizione", True), ("QNTN", "Quantità degli esemplari", "alt"),
                              ("OGCT", "Trattamento catalografico", True)]),
    ("LC", "LOCALIZZAZIONE GEOGRAFICO-AMMINISTRATIVA", [
        ("PVCS", "Stato", True), ("PVCR", "Regione", "alt"), ("PVCP", "Provincia", "alt"),
        ("PVCC", "Comune", "alt"), ("LDCT", "Tipologia contenitore fisico", True),
        ("LDCN", "Denominazione contenitore fisico", False), ("LDCU", "Indicazioni viabilistiche", True)]),
    ("UB", "DATI PATRIMONIALI/INVENTARI/COLLEZIONI", [("UBFC", "Collocazione", "alt")]),
    ("AU", "DEFINIZIONE CULTURALE", [("AUTN", "Nome di persona o ente", True), ("AUTP", "Tipo intestazione", True),
                                     ("AUTR", "Ruolo", True), ("AUTM", "Motivazione/fonte", True)]),
    ("SG", "SOGGETTO", [("SGTI", "Identificazione", True), ("SGTD", "Indicazioni sul soggetto", False),
                        ("SGLA", "Titolo attribuito", "alt"), ("SGLS", "Specifiche titolo", True)]),
    ("DT", "CRONOLOGIA", [("DTZG", "Fascia cronologica/periodo", True), ("DTSI", "Da", "alt"),
                          ("DTSF", "A", "alt"), ("DTM", "Motivazione/fonte", True), ("DTT", "Note", False)]),
    ("LR", "LUOGO E DATA DELLA RIPRESA", [
        ("LRCS", "Stato", False), ("LRCR", "Regione", False), ("LRCP", "Provincia", False),
        ("LRCC", "Comune", False), ("LRCL", "Località", False), ("LRLT", "Toponimo", False),
        ("LRO", "Occasione", False), ("LRD", "Data della ripresa", False)]),
    ("MT", "DATI TECNICI", [("MTX", "Indicazione di colore", True), ("MTCT", "Tecnica", True),
                            ("FVCF", "Formato di compressione/estensione file", "alt"),
                            ("FVCP", "Programma di visualizzazione, memorizzazione ed elaborazione", "alt"),
                            ("FVCC", "Profondità di colore e metodo di memorizzazione", "alt"),
                            ("FVCM", "Misure fotografia digitale", "alt")]),
    ("CO", "CONSERVAZIONE E INTERVENTI", [("STCC", "Stato di conservazione", True)]),
    ("DA", "DATI ANALITICI", [("ISEI", "Iscrizioni: trascrizione", False)]),
    ("TU", "CONDIZIONE GIURIDICA E PROVVEDIMENTI DI TUTELA", [("CDGG", "Indicazione generica", True),
                                                             ("BPT", "Provvedimenti di tutela - sintesi", True)]),
    ("DO", "DOCUMENTAZIONE", [("FTAN", "Codice identificativo", True), ("FTAX", "Genere", True),
                              ("FTAP", "Tipo", True), ("FTAK", "Nome file digitale", False)]),
    ("AD", "ACCESSO AI DATI", [("ADSP", "Profilo di accesso", True), ("ADSM", "Motivazione", True)]),
    ("CM", "CERTIFICAZIONE E GESTIONE DEI DATI", [("CMPD", "Anno di redazione", True),
                                                 ("CMPN", "Responsabile ricerca e redazione", True),
                                                 ("FUR", "Funzionario responsabile", True)]),
    ("AN", "ANNOTAZIONI", [("OSS", "Osservazioni", False)]),
]
STRUTTURA_PST = [
    ("CD", "CODICI", [("TSK", "Tipo scheda", True), ("LIR", "Livello catalogazione", True),
                      ("NCTR", "Codice Regione", True), ("NCTN", "Numero catalogo generale", True),
                      ("ESC", "Ente schedatore", True), ("ECP", "Ente competente per tutela", True)]),
    ("OG", "BENE CULTURALE", [("AMB", "Ambito di tutela MiC", True), ("CTG", "Categoria", False),
                              ("CTC", "Parole chiave", False), ("OGTD", "Definizione", True),
                              ("OGTT", "Tipologia", False), ("OGDN", "Altra definizione/denominazione", False),
                              ("QNTN", "Quantità degli esemplari/oggetti componenti", "alt")]),
    ("LC", "LOCALIZZAZIONE GEOGRAFICO-AMMINISTRATIVA", [
        ("PVCS", "Stato", True), ("PVCR", "Regione", "alt"), ("PVCP", "Provincia", "alt"),
        ("PVCC", "Comune", "alt"), ("LDCT", "Tipologia contenitore fisico", True),
        ("LDCN", "Denominazione contenitore fisico", False), ("LDCU", "Indicazioni viabilistiche", True)]),
    ("DT", "CRONOLOGIA", [("DTZG", "Fascia cronologica/periodo", True), ("DTSI", "Da", "alt"),
                          ("DTSF", "A", "alt"), ("DTM", "Motivazione/fonte", True), ("DTT", "Note", False)]),
    ("AU", "DEFINIZIONE CULTURALE", [("AUTN", "Nome di persona o ente (costruttore, autore)", False),
                                     ("AUTR", "Ruolo", False), ("AUTM", "Motivazione/fonte", False)]),
    ("DA", "DATI ANALITICI", [("DES", "Descrizione", False), ("ISEI", "Iscrizioni/marchi: trascrizione", False),
                              ("NSC", "Notizie storico-critiche", False)]),
    ("MT", "DATI TECNICI", [("MTCM", "Materia", "alt"), ("MTCT", "Tecnica", "alt"),
                            ("MNR", "Misure non rilevate/misure varie", "alt")]),
    ("CO", "CONSERVAZIONE E INTERVENTI", [("STCC", "Stato di conservazione", True)]),
    ("TU", "CONDIZIONE GIURIDICA E PROVVEDIMENTI DI TUTELA", [("CDGG", "Indicazione generica", True),
                                                             ("BPT", "Provvedimenti di tutela - sintesi", True)]),
    ("DO", "DOCUMENTAZIONE", [("FTAN", "Codice identificativo", True), ("FTAX", "Genere", True),
                              ("FTAP", "Tipo", True), ("FTAM", "Titolo/didascalia", False),
                              ("FTAD", "Riferimento cronologico", False), ("FTAK", "Nome file digitale", False)]),
    ("AD", "ACCESSO AI DATI", [("ADSP", "Profilo di accesso", True), ("ADSM", "Motivazione", True)]),
    ("CM", "CERTIFICAZIONE E GESTIONE DEI DATI", [("CMPD", "Anno di redazione", True),
                                                 ("CMPN", "Responsabile ricerca e redazione", True),
                                                 ("FUR", "Funzionario responsabile", True)]),
    ("AN", "ANNOTAZIONI", [("OSS", "Osservazioni", False)]),
]
STRUTTURE = {"F": STRUTTURA_F, "PST": STRUTTURA_PST}
STATI = {"IT": "Italia", "CH": "Svizzera", "FR": "Francia", "DE": "Germania", "AT": "Austria", "ES": "Spagna",
         "SM": "San Marino", "VA": "Città del Vaticano", "SI": "Slovenia", "GB": "Regno Unito", "PT": "Portogallo",
         "BE": "Belgio", "NL": "Paesi Bassi", "GR": "Grecia", "HR": "Croazia", "PL": "Polonia", "CZ": "Repubblica Ceca"}
REGIONI = {"Lombardy": "Lombardia", "Piedmont": "Piemonte", "Tuscany": "Toscana", "Sicily": "Sicilia",
           "Sardinia": "Sardegna", "Apulia": "Puglia", "Aosta Valley": "Valle d'Aosta", "Trentino-Alto Adige": "Trentino-Alto Adige"}
FORMATI = {".jpg": ".jpeg", ".jpeg": ".jpeg", ".jfif": ".jpeg", ".png": ".png", ".heic": ".heic", ".heif": ".heif",
           ".tif": ".tiff", ".tiff": ".tiff"}
_RE_GPS = re.compile(r"^(?P<nome>[^,]+), (?P<regione>[^,]+), (?P<cc>[A-Z]{2}) \(")
_RE_DATA = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})")


def secolo(anno: int | None) -> str:
    """Vocabolario chiuso di DTZG: «XX», «XXI»..."""
    if not anno:
        return ""
    romani = {17: "XVII", 18: "XVIII", 19: "XIX", 20: "XX", 21: "XXI"}
    return romani.get((anno - 1) // 100 + 1, "")


def colore(foto: Path) -> tuple[str, str]:
    """(MTX, FVCC): «BN» o «C» e la profondità di colore, guardando una copia piccolissima della foto."""
    try:
        from PIL import Image, ImageStat
        with Image.open(foto) as im:
            modo = im.mode
            im.thumbnail((64, 64))
            sat = ImageStat.Stat(im.convert("RGB").convert("HSV").getchannel("S")).mean[0]
    except Exception:
        return "", ""
    profondita = {"L": "scala di grigio (8 bit)", "1": "bitmap", "RGB": "RGB (24 bit)", "RGBA": "RGB (24 bit)",
                  "CMYK": "CMYK (32 bit)", "I;16": "scala di grigio (16 bit)"}.get(modo, "")
    return ("BN" if sat < 12 or modo in ("L", "1", "I;16") else "C"), profondita


def _data_iccd(s) -> tuple[str, str, str]:
    """(data AAAA/MM/GG, anno, fonte) dalla riga «Data:» del piè della scheda."""
    d = s.piede.get("Data", "")
    m = _RE_DATA.search(d)
    if not m:
        return "", "", ""
    fonte = "exif" if "EXIF" in d.upper() else ("cartella" if "cartella" in d.lower() else "altro")
    return f"{m.group(3)}/{int(m.group(2)):02d}/{int(m.group(1)):02d}", m.group(3), fonte


def _vuoto(testo: str) -> bool:
    return not testo or bool(re.match(r"^(nessun[oa]?|non (determinabile|ce ne sono|visibil)|none|not determinable)",
                                      testo.strip(), re.I))


def campi_oggetto(testo: str) -> dict:
    """«Definizione: oscilloscopio; Denominazione: LeCroy WaveAce 214; …» (sezione OGGETTO del profilo museo)
    → {"definizione": "oscilloscopio", ...}; i valori «non determinabile» restano vuoti."""
    out = {}
    for parte in re.split(r"\s*;\s*", (testo or "").strip().strip("«»\"“”'")):
        k, _, val = parte.partition(":")
        val = val.strip().rstrip(".")
        if val and not _vuoto(val):
            out[k.strip().lower()] = val
    return out


def valori(s, fid: str, foto: Path, tipo: str, fissi: dict) -> dict:
    """Valori proposti per una foto (dict sigla -> testo). `fissi`: i valori della sezione iccd di config.yaml."""
    data, anno, fonte_data = _data_iccd(s)
    if not anno:
        a = s.anno(fid.rsplit("/", 1)[0] if "/" in fid else "")
        anno, fonte_data = (str(a), "cartella") if a else ("", "")
    dtm = {"exif": "analisi tecnica", "cartella": "documentazione"}.get(fonte_data, "dato non disponibile")
    dtt = {"exif": "Data di scatto registrata nei metadati EXIF del file.",
           "cartella": "Data ricavata dal nome della cartella dell'archivio."}.get(fonte_data, "")
    modello = s.modello or "un modello di intelligenza artificiale locale"
    oss = [f"Bozza generata con Labellula ({modello}) a partire dalla fotografia: da verificare prima dell'uso."]
    if not _vuoto(s.luogo):
        oss.append(f"Luogo e periodo proposti: {s.luogo}")
    if not _vuoto(s.dubbi):
        oss.append(f"Dubbi segnalati dal modello: {s.dubbi}")
    if s.piede.get("Corretta a mano"):
        oss.append(f"Scheda di Labellula corretta a mano il {s.piede['Corretta a mano']}.")
    testi = "" if _vuoto(s.testi) else s.testi
    parole = [p.strip() for p in (s.parole_chiave or "").split(",") if p.strip()]
    nome_file = foto.name
    v: dict[str, str] = {"TSK": tipo, "LIR": "I", "CMPD": time.strftime("%Y"), "FTAN": fid,
                         "FTAX": "documentazione allegata", "FTAK": nome_file}
    if tipo == "F":
        mtx, fvcc = colore(foto)
        dim = s.piede.get("Dimensioni", "")
        m = re.match(r"(\d+)x(\d+)", dim)
        gps = _RE_GPS.match(s.piede.get("Luogo GPS", ""))
        v.update({
            "OGTD": "fotografia digitale", "QNTN": "1",
            "SGTI": s.titolo, "SGTD": s.descrizione, "SGLA": s.titolo,
            "SGLS": "del catalogatore (titolo proposto da Labellula, da verificare)" if s.titolo else "",
            "DTZG": secolo(int(anno)) if anno else "", "DTSI": anno, "DTSF": anno, "DTM": dtm if anno else "",
            "DTT": dtt, "LRD": data, "LRO": "" if _vuoto(s.occasione) else s.occasione,
            "MTX": mtx, "MTCT": "fotografia digitale/ Hard-Disk",
            "FVCF": FORMATI.get(foto.suffix.lower(), foto.suffix.lower()),
            "FVCP": s.piede.get("Software", ""), "FVCC": fvcc,
            "FVCM": f"{m.group(1)}, {m.group(2)}" if m else "", "ISEI": testi,
            "FTAP": "fotografia digitale", "OSS": " ".join(oss),
        })
        if gps:
            v["LRCS"] = STATI.get(gps["cc"], gps["cc"])
            v["LRCR"] = REGIONI.get(gps["regione"], gps["regione"]) if gps["cc"] == "IT" else ""
            v["LRLT"] = gps["nome"]
            oss.insert(1, "Luogo della ripresa dal GPS (località più vicina con più di 1000 abitanti): "
                          "verificare comune e località.")
            v["OSS"] = " ".join(oss)
    else:
        o = campi_oggetto(getattr(s, "oggetto", ""))
        if o:                     # profilo museo: la scheda ha già definizione, costruttore, materia, datazione
            dat = o.get("datazione", "")
            anno_o = re.search(r"\b(1[5-9]\d\d|20\d\d)\b", dat)
            v.update({"OGTD": o.get("definizione", ""), "OGDN": o.get("denominazione", ""),
                      "AUTN": o.get("costruttore", ""), "AUTR": "costruttore" if o.get("costruttore") else "",
                      "AUTM": "proposta di Labellula dalla fotografia, da verificare" if o.get("costruttore") else "",
                      "MTCM": o.get("materia", ""), "MTCT": o.get("tecnica", ""),
                      "DTZG": secolo(int(anno_o.group(1))) if anno_o else "",
                      "DTSI": anno_o.group(1) if anno_o else "", "DTSF": anno_o.group(1) if anno_o else "",
                      "DTM": ("iscrizione" if "iscrizion" in dat.lower() else "confronto") if anno_o else "",
                      "DTT": f"Datazione proposta da Labellula: {dat}" if dat else ""})
        v.update({
            "CTC": " | ".join(parole), "QNTN": "1",
            "DES": s.descrizione, "ISEI": testi,
            "FTAP": "fotografia digitale", "FTAM": s.titolo, "FTAD": data or anno,
            "OSS": " ".join(oss + [("Definizione, costruttore, materia e datazione sono proposti da Labellula dalla "
                                    "sola fotografia (profilo museo): vanno verificati con l'oggetto davanti; le misure "
                                    "vanno rilevate." if o else
                                    "Definizione, tipologia, costruttore, datazione, materia e misure dell'oggetto "
                                    "vanno compilati da chi cataloga, con l'oggetto davanti.") +
                                   " Le iscrizioni (ISEI) riportano i testi leggibili nella foto: marchi, modelli, matricole."]),
        })
    for k, val in fissi.items():          # i valori dell'ente vincono sui valori proposti
        if val not in (None, ""):
            v[str(k).upper()] = str(val)
    return v


def da_completare(struttura, v: dict) -> list[str]:
    """Sigle obbligatorie ancora vuote. Per i gruppi alternativi basta un elemento compilato del paragrafo."""
    out = []
    for _, _, campi in struttura:
        alt = [s for s, _, o in campi if o == "alt"]
        for sigla, _, obb in campi:
            if obb is True and not v.get(sigla):
                out.append(sigla)
        if alt and not any(v.get(s) for s in alt):
            out.append("/".join(alt))
    return out


def testo_scheda(struttura, v: dict, titolo: str) -> str:
    righe = [f"=== {titolo}"]
    for par, nome_par, campi in struttura:
        righe.append(f"{par} - {nome_par}")
        for sigla, nome, obb in campi:
            val = v.get(sigla, "")
            segno = "*" if obb is True else ("(*)" if obb == "alt" else "")
            righe.append(f"  {segno}{sigla} {nome}: {val if val else '[da compilare]' if obb is True else ''}".rstrip())
    mancano = da_completare(struttura, v)
    righe.append(f"DA COMPLETARE: {', '.join(mancano) if mancano else 'niente'}")
    return "\n".join(righe) + "\n"


def esporta(radice: Path, uscita: Path, scheda: str, cartella_txt: str, estensioni, salta_cartelle,
            base: Path | None = None, fissi: dict | None = None, formato: str = "csv", stampa=print) -> int:
    tipo = scheda.upper()
    struttura = STRUTTURE[tipo]
    sigle = [(s, n, o) for _, _, campi in struttura for s, n, o in campi]
    base = base or radice
    n, mancanti_tot = 0, 0
    with uscita.open("w", encoding="utf-8-sig" if formato == "csv" else "utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter=";") if formato == "csv" else None
        if w:
            w.writerow([f"{s} - {nome}{' *' if o is True else ''}" for s, nome, o in sigle] + ["DA_COMPLETARE"])
        else:
            fh.write(f"Bozze di schede ICCD {tipo} 4.00 generate da Labellula il {time.strftime('%d/%m/%Y')}.\n"
                     "* = obbligatorio; (*) = obbligatorio in alternativa ad altri campi dello stesso paragrafo.\n\n")
        for foto in trova_foto(radice, estensioni, salta_cartelle):
            txt = foto.parent / cartella_txt / (foto.stem + ".txt")
            if not txt.exists():
                continue
            try:
                fid = id_foto(base, foto)
            except ValueError:
                fid = foto.name
            v = valori(leggi_file(txt), fid, foto, tipo, fissi or {})
            mancano = da_completare(struttura, v)
            mancanti_tot += len(mancano)
            if w:
                w.writerow([v.get(s, "") for s, _, _ in sigle] + [", ".join(mancano)])
            else:
                fh.write(testo_scheda(struttura, v, fid) + "\n")
            n += 1
    media = round(mancanti_tot / n, 1) if n else 0
    stampa(f"Bozze ICCD scheda {tipo} 4.00: {n} in {uscita}. In media {media} campi obbligatori da completare per "
           "scheda (colonna DA_COMPLETARE). Sono bozze: vanno verificate prima dell'uso.")
    return n
