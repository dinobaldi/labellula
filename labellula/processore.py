"""La parte della scheda che fa il processore, senza scheda video (versione gratuita, dalla 0.4.0).

    python -m labellula.processore <cartelle> [--processi N] [--lingua it] [--modelli CARTELLA] [--rifai]

Per ogni foto scrive (o crea) la scheda con:
- LUOGO E PERIODO: dal GPS, dall'EXIF e dalle cartelle, con la fonte tra parentesi;
- OCCASIONE: dalla cartella (o dal nome del file), così come l'ha scritta il fotografo;
- PERSONE: quanti volti si vedono e quanti sono ben visibili (OpenCV YuNet, nessun riconoscimento qui);
- ASPETTI FOTOGRAFICI: tipo di scatto riconoscibile dai dati (selfie, ritratto, foto di gruppo, panoramica,
  notturna, lunga esposizione, flash), formato, risoluzione, nitidezza, esposizione;
- il piè di pagina tecnico (file, data, GPS, fotocamera, dimensioni, qualità, hash…), firmato
  «Analizzato con: processore … · Labellula x.y.z».
TITOLO, DESCRIZIONE, TESTI VISIBILI, CATEGORIA, PAROLE CHIAVE e DUBBI restano alla scheda video (descrizione.py).
Le foto con la parte del processore già fatta si saltano; le schede corrette a mano non si toccano mai.
Sulle schede descritte prima della 0.4.0 (prompt v4/v5) si aggiungono solo le sezioni che mancano.
"""
from __future__ import annotations

import argparse
import os
import re
import threading
import time
from pathlib import Path

from . import foto as F
from . import indizi as I
from .scrittura import PIEDE_PROCESSORE, aggiorna_scheda, analizzata, coda

VERSIONE_ANALISI = "a3"           # cambia quando cambia ciò che il processore scrive
LATO_VOLTI = 1600                 # come volti.py
VOLTO_MIN = 40                    # px sul lato ridotto: sotto, il volto non si conta
VOLTO_BEN_VISIBILE = 70           # px: volto abbastanza grande da riconoscere la persona
PUNTEGGIO = 0.85

_det = None
_det_blocco = threading.Lock()     # il rilevatore non si può usare da più thread insieme
_sog = None                        # modello dei soggetti (soggetti.Soggetti), se attivo
_sog_blocco = threading.Lock()
_sog_provato = False               # dopo un tentativo fallito non si riprova a ogni foto
_ultimo_vettore = threading.local()


def prepara_soggetti(cartella_modelli: Path | None, thread: int = 2) -> bool:
    """Carica il modello dei soggetti (la prima volta lo scarica, circa 210 MB). False se non si può."""
    global _sog, _sog_provato
    if cartella_modelli is None:
        return False
    with _sog_blocco:
        if _sog is not None:
            return True
        if _sog_provato:
            return False
        _sog_provato = True
        try:
            from .soggetti import Soggetti
            _sog = Soggetti(Path(cartella_modelli), thread)
            return True
        except Exception as ex:
            print(f"soggetti non disponibili: {type(ex).__name__} {str(ex)[:150]}", flush=True)
            _sog = None
            return False


# ---------------------------------------------------------------- volti (solo quanti e quanto grandi)
def prepara_volti(cartella_modelli: Path | None) -> bool:
    """Carica il rilevatore di volti (scaricandolo la prima volta, circa 0,3 MB). False se non si può."""
    global _det
    if cartella_modelli is None:
        return False
    try:
        import cv2
        from .volti import scarica_modelli
        cv2.setNumThreads(1)
        modelli = scarica_modelli(Path(cartella_modelli))
        _det = cv2.FaceDetectorYN.create(modelli["yunet"], "", (320, 320), PUNTEGGIO, 0.3, 5000)
        return True
    except Exception:
        _det = None
        return False


def rileva_volti(im) -> list[tuple[int, int, float]] | None:
    """[(lato minore del volto in px, area in ‰ dell'immagine, punteggio)] o None se il rilevatore non c'è."""
    if _det is None:
        return None
    import cv2
    import numpy as np
    w, h = im.size
    s = min(1.0, LATO_VOLTI / max(w, h))
    piccola = im if s >= 1 else im.resize((max(1, int(w * s)), max(1, int(h * s))))
    a = cv2.cvtColor(np.asarray(piccola), cv2.COLOR_RGB2BGR)
    with _det_blocco:
        _det.setInputSize((a.shape[1], a.shape[0]))
        _, facce = _det.detect(a)
    out = []
    for f in facce if facce is not None else []:
        lato = int(min(f[2], f[3]))
        if lato >= VOLTO_MIN:
            out.append((lato, float(f[2] * f[3]) * 1000 / (a.shape[0] * a.shape[1]), float(f[14])))
    return out


# ---------------------------------------------------------------- testi delle sezioni
TESTI = {
    "it": {"soggetti": "SOGGETTI", "luogo": "LUOGO E PERIODO", "occasione": "OCCASIONE", "persone": "PERSONE", "aspetti": "ASPETTI FOTOGRAFICI",
           "gps": "dal GPS", "cartella": "dalla cartella", "nome": "dal nome del file", "exif": "da EXIF",
           "luogo_nd": "luogo non determinabile", "data_nd": "data non determinabile", "nd": "non determinabile",
           "nessuno": "nessun volto riconoscibile", "selfie": "selfie (fotocamera frontale)", "ritratto": "ritratto",
           "gruppo": "foto di gruppo", "panoramica": "panoramica", "digitale": "screenshot o immagine digitale",
           "lunga": "lunga esposizione", "notturna": "notturna", "flash": "con il flash",
           "formati": {"Panoramica": "foto panoramica", "Orizzontale": "foto orizzontale", "Verticale": "foto verticale",
                       "Quadrata": "foto quadrata"},
           "luce": ["molto scura (sottoesposta)", "scura", "esposizione equilibrata", "chiara", "molto chiara (sovraesposta)"]},
    "en": {"soggetti": "SUBJECTS", "luogo": "PLACE AND DATE", "occasione": "OCCASION", "persone": "PEOPLE", "aspetti": "PHOTOGRAPHIC ASPECTS",
           "gps": "from GPS", "cartella": "from the folder", "nome": "from the file name", "exif": "from EXIF",
           "luogo_nd": "place not determinable", "data_nd": "date not determinable", "nd": "not determinable",
           "nessuno": "no recognisable faces", "selfie": "selfie (front camera)", "ritratto": "portrait",
           "gruppo": "group photo", "panoramica": "panorama", "digitale": "screenshot or digital image",
           "lunga": "long exposure", "notturna": "night shot", "flash": "with flash",
           "formati": {"Panoramica": "panoramic photo", "Orizzontale": "landscape photo", "Verticale": "portrait-format photo",
                       "Quadrata": "square photo"},
           "luce": ["very dark (underexposed)", "dark", "balanced exposure", "bright", "very bright (overexposed)"]},
}
NITIDEZZA_EN = {"sfocata o mossa": "blurred or shaken", "poco nitida": "not very sharp", "nitida": "sharp",
                "immagine termica": "thermal image"}
STAGIONI_EN = {"inverno": "winter", "primavera": "spring", "estate": "summer", "autunno": "autumn",
               "alba o primo mattino": "dawn or early morning", "mattina": "morning", "mezzogiorno": "midday",
               "pomeriggio": "afternoon", "sera": "evening", "notte": "night"}


def _t(lingua: str) -> dict:
    return TESTI["it" if lingua in ("", "it") else "en"]


def luogo_e_periodo(info: F.InfoFoto, lingua: str = "it") -> str:
    t = _t(lingua)
    ind = info.indizi
    if info.gps:
        luogo = f"{info.gps.get('name')}, {info.gps.get('admin1')}, {info.gps.get('cc')} ({t['gps']})"
    elif info.luogo:                      # coordinate senza località
        luogo = f"{info.luogo} ({t['gps']})"
    elif ind and ind.luoghi:
        luogo = f"{'; '.join(ind.luoghi)} ({t['cartella']})"
    else:
        luogo = t["luogo_nd"]
    d = F.data_exif(info.exif)
    lat = info.exif.get("GPSLatitude") if isinstance(info.exif.get("GPSLatitude"), (int, float)) else None
    if d:
        sm = F.stagione_momento(d, lat)
        if t is TESTI["en"]:
            sm = ", ".join(STAGIONI_EN.get(x, x) for x in sm.split(", ")) if sm else ""
        ora = d.strftime("%d/%m/%Y %H:%M") if (d.hour or d.minute or d.second) else d.strftime("%d/%m/%Y")
        quando = f"{ora}{', ' + sm if sm else ''} ({t['exif']})"
    elif info.quando and "dal nome del file" in info.quando:
        quando = f"{info.quando.split(' (')[0]} ({t['nome']})"
    elif ind and ind.data_cartella:
        quando = f"{ind.data_testo()} ({t['cartella']})"
    else:
        quando = t["data_nd"]
    return f"{luogo}; {quando}"


# cartelle che non dicono niente dell'occasione: telefoni, marche, programmi, raccolte generiche (in indizi.py)
CARTELLE_GENERICHE = I.CARTELLE_GENERICHE
_generica = I.cartella_generica


def occasione(info: F.InfoFoto, lingua: str = "it") -> str:
    """La cartella più interna che non sia generica («iPhone», «Download»…), altrimenti il nome del file."""
    t = _t(lingua)
    ind = info.indizi
    utili = [c for c in (ind.cartelle if ind else []) if not _generica(c)]
    if utili:
        return f"«{utili[-1]}» ({t['cartella']})"
    if ind and ind.nome_file:
        return f"«{ind.nome_file}» ({t['nome']})"
    return t["nd"]


def persone(volti: list | None, lingua: str = "it") -> str | None:
    if volti is None:
        return None
    t = _t(lingua)
    n = len(volti)
    if n == 0:
        return t["nessuno"]
    ben = sum(1 for lato, _, p in volti if lato >= VOLTO_BEN_VISIBILE and p >= 0.9)
    if t is TESTI["en"]:
        return (f"1 person, face {'clearly visible' if ben else 'small or not sharp'}" if n == 1 else
                f"at least {n} people ({n} faces, {ben} clearly visible)")
    return (f"1 persona, volto {'ben visibile' if ben else 'piccolo o poco nitido'}" if n == 1 else
            f"almeno {n} persone ({n} volti, {ben} ben visibili)")


def aspetti(info: F.InfoFoto, volti: list | None, lingua: str = "it", estensione: str = "") -> str:
    t, e, m = _t(lingua), info.exif, info.metriche or {}
    tipo = []
    lente = str(e.get("LensModel") or "").lower()
    if "front" in lente:
        tipo.append(t["selfie"])
    elif volti and len(volti) == 1 and volti[0][1] >= 40:        # un volto che occupa almeno il 4% della foto
        tipo.append(t["ritratto"])
    if volti and len(volti) >= 4:
        tipo.append(t["gruppo"])
    if m.get("formato") == "Panoramica":
        tipo.append(t["panoramica"])
    if not (e.get("Make") or e.get("Model")) and estensione.lower() == ".png":
        tipo.append(t["digitale"])
    try:
        posa = float(e.get("ExposureTime") or 0)
    except (TypeError, ValueError):
        posa = 0
    if posa >= 1:
        tipo.append(t["lunga"])
    d = F.data_exif(e)
    lum = m.get("luminosita")
    if d and lum is not None and lum < 70 and (d.hour >= 21 or d.hour < 5):
        tipo.append(t["notturna"])
    try:
        if int(e.get("Flash") or 0) & 1:
            tipo.append(t["flash"])
    except (TypeError, ValueError):
        pass
    tecnica = [t["formati"].get(m.get("formato"), "")] if m.get("formato") else []
    if m.get("larghezza"):
        q = F.qualita(m["larghezza"], m["altezza"], m.get("nitidezza"), m.get("termica", False))
        if t is TESTI["en"]:
            for k, v in NITIDEZZA_EN.items():
                q = q.replace(k, v)
            q = q.replace(",", ".", 1).replace("fino a", "up to").replace("oltre", "over")
        tecnica.append(q)
    if lum is not None:
        tecnica.append(t["luce"][0 if lum < 45 else 1 if lum < 80 else 2 if lum <= 180 else 3 if lum <= 215 else 4])
    return "; ".join(x for x in (", ".join(tipo), ", ".join(x for x in tecnica if x)) if x)


def sezioni(info: F.InfoFoto, volti: list | None, lingua: str = "it", estensione: str = "",
            soggetti: str | None = None) -> dict[str, str]:
    t = _t(lingua)
    out = {t["luogo"]: luogo_e_periodo(info, lingua), t["occasione"]: occasione(info, lingua)}
    if soggetti is not False:                  # False: modello dei soggetti spento, la sezione resta com'è
        out[t["soggetti"]] = soggetti          # None: nessun soggetto (la sezione si toglie)
    p = persone(volti, lingua)
    if p is not None:
        out[t["persone"]] = p
    out[t["aspetti"]] = aspetti(info, volti, lingua, estensione)
    return out


def righe_piede(foto: Path, info: F.InfoFoto, radice: Path | None = None, volti: list | None = None,
                soggetti: bool = False) -> list[str]:
    """Il piè di pagina tecnico, firmato «Analizzato con»."""
    from .descrizione import cartella_relativa
    from . import __version__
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
    strumenti = ("EXIF, GPS, misure" + (", volti OpenCV YuNet" if volti is not None else "")
                 + (f", soggetti SigLIP {_versione_soggetti()}" if soggetti else ""))
    righe.append(f"Analizzato con: processore ({strumenti}; analisi {VERSIONE_ANALISI}) · Labellula {__version__}")
    righe.append(f"Labellula: {__version__}")
    return righe


def _versione_soggetti():
    from .soggetti import VERSIONE
    return VERSIONE


def schermata(info: F.InfoFoto, estensione: str) -> bool:
    e = info.exif
    return not (e.get("Make") or e.get("Model")) and estensione.lower() == ".png"


def parte_processore(foto: Path, info: F.InfoFoto, im, radice: Path | None, lingua: str = "it"):
    """(sezioni, righe del piè di pagina) del processore per una foto già aperta. Il vettore della foto
    (soggetti) resta in `_ultimo_vettore.v` per chi lo vuole conservare."""
    try:
        volti = rileva_volti(im)
    except Exception:
        volti = None
    sog: str | None | bool = False
    _ultimo_vettore.v = None
    if _sog is not None:
        try:
            from .soggetti import testo_soggetti
            voci, v = _sog.analizza(im, salta=schermata(info, foto.suffix))   # gli screenshot non si guardano
            sog, _ultimo_vettore.v = testo_soggetti(voci, lingua), v
        except Exception:
            sog = False
    return (sezioni(info, volti, lingua, foto.suffix, sog),
            righe_piede(foto, info, radice, volti, soggetti=sog is not False))


def scrivi_parte(dest: Path, sez: dict, piede: list[str]) -> bool:
    """Scrive la parte del processore. Sulle schede descritte con il prompt completo (v3-v5, non convertite)
    le sezioni già scritte dal modello restano: si aggiungono solo quelle che mancano."""
    c = coda(dest)
    if "\nLabellula:" in c:          # la versione che ha scritto la descrizione resta com'è
        piede = [r for r in piede if not r.startswith("Labellula:")]
    return aggiorna_scheda(dest, sezioni=sez, piede=piede, chiavi_piede=PIEDE_PROCESSORE, solo_se_mancano=vecchia(c))


# ---------------------------------------------------------------- conversione delle schede vecchie (v3-v5 → v6)
_RE_PROMPT = re.compile(r"\(prompt (v[345][0-9.]*)")


def vecchia(c: str) -> str:
    """Il prompt (es. «v5.5») se la scheda è stata scritta tutta dal modello e non è ancora convertita, altrimenti ""."""
    if "\nConvertita:" in c:
        return ""
    m = _RE_PROMPT.search(c)
    return m.group(1) if m else ""


def lingua_scheda(c: str, predefinita: str = "it") -> str:
    if "\nDESCRIPTION:" in "\n" + c or c.startswith("TITLE:"):
        return "en"
    if "\nDESCRIZIONE:" in "\n" + c or c.startswith("TITOLO:"):
        return "it"
    return predefinita


_NESSUNO = ("nessun", "non ", "none", "no ", "nobody", "not ")


def persone_in_descrizione(vecchie: dict, lingua: str) -> dict:
    """La vecchia sezione PERSONE scritta dal modello (chi c'è e cosa fa) non si perde: va in fondo alla
    DESCRIZIONE, dove la v6 mette le persone. {} se non c'è niente da spostare."""
    pers, desc = ("PEOPLE", "DESCRIPTION") if lingua == "en" else ("PERSONE", "DESCRIZIONE")
    testo = (vecchie.get(pers) or "").strip()
    d = (vecchie.get(desc) or "").strip()
    if not testo or testo.lower().startswith(_NESSUNO) or testo in d:
        return {}
    etichetta = "People" if lingua == "en" else "Persone"
    return {desc: (d.rstrip() + " " if d else "") + f"{etichetta}: {testo.rstrip('.')}."}


def converti_scheda(dest: Path, foto: Path, info, im, radice, copia: Path | None = None) -> str:
    """Porta una scheda v3-v5 allo standard v6 senza rifare la descrizione: titolo, descrizione, testi,
    categoria, parole chiave e dubbi restano quelli del modello; luogo, occasione, persone, aspetti e piè di
    pagina li riscrive il processore. Esito: «convertita», «già nuova» o «corretta a mano»."""
    from . import __version__
    from .modifica import corretta_a_mano
    if corretta_a_mano(dest):
        return "corretta a mano"
    c = coda(dest)
    da = vecchia(c)
    if not da:
        return "già nuova"
    testo = dest.read_text(encoding="utf-8", errors="replace")
    lingua = lingua_scheda(testo)
    if copia is not None:                 # copia della scheda com'era, con il percorso relativo alla radice
        try:
            rel = dest.relative_to(radice) if radice else Path(dest.drive.rstrip(":") or "_", *dest.parts[1:])
        except ValueError:
            rel = Path(*dest.parts[1:])
        q = Path(copia) / rel
        q.parent.mkdir(parents=True, exist_ok=True)
        if not q.exists():
            q.write_text(testo, encoding="utf-8")
    sez, piede = parte_processore(foto, info, im, radice, lingua)
    piede = [r for r in piede if not r.startswith("Labellula:")] + [
        f"Convertita: da prompt {da} a v6 (sezioni del processore ricalcolate) · Labellula {__version__}",
        f"Labellula: {__version__}"]

    def prima(attuali, attuale):
        if not vecchia(attuale[-2500:]):  # convertita da un altro processo nel frattempo
            return None
        return persone_in_descrizione(attuali, lingua)

    aggiorna_scheda(dest, sezioni=sez, piede=piede, chiavi_piede=PIEDE_PROCESSORE | {"Convertita", "Labellula"},
                    prima=prima)
    return "convertita"


# ---------------------------------------------------------------- lavoro su molte foto
_cfg: dict = {}


def _inizializza(cartella_modelli, radice, cartella_txt, lingua, rifai, converti=False, copia=None, prova=False,
                 soggetti=False):
    _cfg.update(radice=Path(radice) if radice else None, txt=cartella_txt, lingua=lingua, rifai=rifai,
                converti=converti, copia=Path(copia) if copia else None, prova=prova)
    prepara_volti(Path(cartella_modelli) if cartella_modelli else None)
    if soggetti and cartella_modelli and not prova:
        prepara_soggetti(Path(cartella_modelli))


def lavora_foto(percorso: str) -> tuple[str, str, bytes | None]:
    """(percorso, esito, vettore della foto in float16 o None)."""
    _ultimo_vettore.v = None
    p, esito = _lavora(percorso)
    v = getattr(_ultimo_vettore, "v", None)
    return p, esito, (v.astype("float16").tobytes() if v is not None else None)


def _lavora(percorso: str) -> tuple[str, str]:
    """(percorso, esito): «fatta», «saltata», «corretta a mano», «convertita», «già nuova», «da convertire»
    (con prova), «senza scheda» (conversione) o «errore: …»."""
    from .modifica import corretta_a_mano
    from .descrizione import file_scheda
    foto = Path(percorso)
    dest = file_scheda(foto, _cfg.get("txt", "_txt"))
    try:
        if _cfg.get("converti"):
            if not dest.exists():
                return percorso, "senza scheda"
            if corretta_a_mano(dest):
                return percorso, "corretta a mano"
            if not vecchia(coda(dest)):
                return percorso, "già nuova"
            if _cfg.get("prova"):
                return percorso, "da convertire"
            info, im = F.analizza(foto, _cfg.get("radice"))
            return percorso, converti_scheda(dest, foto, info, im, _cfg.get("radice"), _cfg.get("copia"))
        if dest.exists():
            if corretta_a_mano(dest):
                return percorso, "corretta a mano"
            if not _cfg.get("rifai") and analizzata(dest, VERSIONE_ANALISI):
                return percorso, "saltata"
        info, im = F.analizza(foto, _cfg.get("radice"))
        sez, piede = parte_processore(foto, info, im, _cfg.get("radice"), _cfg.get("lingua", "it"))
        scrivi_parte(dest, sez, piede)
        return percorso, "fatta"
    except Exception as ex:          # una foto rovinata non ferma il lavoro
        return percorso, f"errore: {type(ex).__name__} {str(ex)[:150]}"


def analizza(radici: list, estensioni, salta_cartelle, cartella_txt: str = "_txt", lingua: str = "it",
             cartella_modelli: Path | None = None, processi: int = 0, rifai: bool = False, radice: Path | None = None,
             avanzamento=print, fermati=None, converti: bool = False, copia: Path | None = None,
             prova: bool = False, soggetti: bool = True, vettori: Path | None = None,
             elenco: list | None = None, passo=None) -> dict:
    """La parte del processore per tutte le foto delle `radici`. `radice`: la radice dell'archivio (per le
    cartelle relative e gli indizi; predefinita: ogni radice). `soggetti`: riconosce i soggetti (SigLIP);
    `vettori`: database sqlite dove conservare il vettore di ogni foto. `elenco`: solo queste foto (con una sola
    radice); `passo(i, percorso, esito)` viene chiamata dopo ogni foto. Restituisce i conteggi."""
    from multiprocessing import Pool
    from .indice import trova_foto
    processi = processi or max(1, (os.cpu_count() or 2) // 2)
    conti = ({"convertita": 0, "da convertire": 0, "già nuova": 0, "senza scheda": 0, "corretta a mano": 0, "errori": 0}
             if converti else {"fatta": 0, "saltata": 0, "corretta a mano": 0, "errori": 0})
    t0 = time.time()
    if soggetti and cartella_modelli and not prova:
        try:                                   # i vettori dei nomi una volta sola, prima dei processi
            from .soggetti import vettori_testi
            vettori_testi(Path(cartella_modelli))
        except Exception as ex:
            avanzamento(f"soggetti non disponibili: {type(ex).__name__} {str(ex)[:150]}")
            soggetti = False
    db = _apri_vettori(vettori) if vettori and soggetti else None
    for r in radici:
        r = Path(r)
        foto = [str(f) for f in (trova_foto(r, estensioni, salta_cartelle) if elenco is None else elenco)]
        avanzamento(f"{r}: {len(foto)} foto, {processi} processi")
        with Pool(processi, initializer=_inizializza,
                  initargs=(str(cartella_modelli) if cartella_modelli else None, str(radice or r), cartella_txt,
                            lingua, rifai, converti, str(copia) if copia else None, prova, soggetti)) as pool:
            for i, (p, esito, vet) in enumerate(pool.imap_unordered(lavora_foto, foto, chunksize=8 if passo is None else 1), 1):
                if db is not None and vet:
                    db.execute("INSERT OR REPLACE INTO vettori VALUES (?, ?, ?, ?)", (p, "siglip-base", vet, time.time()))
                    if i % 200 == 0:
                        db.commit()
                if esito.startswith("errore"):
                    conti["errori"] += 1
                    avanzamento(f"  {p}: {esito}")
                else:
                    conti[esito] += 1
                if passo:
                    passo(i, p, esito)
                if i % 500 == 0 or i == len(foto):
                    v = i / max(1e-6, time.time() - t0)
                    avanzamento(f"  {i}/{len(foto)}  {v:.1f} foto/s  " + " · ".join(f"{k} {n}" for k, n in conti.items()))
                if fermati and fermati():
                    pool.terminate()
                    break
    if db is not None:
        db.commit()
        db.close()
    return conti


def da_analizzare(radice: Path, estensioni, salta_cartelle, cartella_txt: str = "_txt", rifai: bool = False,
                  ricorsiva: bool = True) -> tuple[int, list, list]:
    """(totale foto, foto a cui manca la parte del processore, foto con lo stesso nome di un'altra)."""
    from .descrizione import file_scheda
    from .indice import trova_foto
    from .modifica import corretta_a_mano
    totale, visti, lista, doppi = 0, set(), [], []
    for f in trova_foto(radice, estensioni, salta_cartelle, ricorsiva):
        totale += 1
        dest = file_scheda(f, cartella_txt)
        if dest in visti:
            doppi.append(f)
            continue
        visti.add(dest)
        if not dest.exists() or (not corretta_a_mano(dest) and (rifai or not analizzata(dest, VERSIONE_ANALISI))):
            lista.append(f)
    return totale, lista, doppi


def analizza_cartella(cfg, cartella: Path, limite: int = 0, rifai: bool = False, stampa=print, avanzamento=None,
                      fermati=None, ricorsiva: bool = True, radice: Path | None = None) -> dict:
    """La parte del processore per una cartella, con gli stessi risultati di `descrizione.esegui`: è il modo in
    cui «Descrivi foto» lavora sui computer senza scheda video. Non serve nessun codice."""
    a = cfg["archivio"]
    txt = cfg["schede"]["cartella_txt"]
    totale, lista, doppi = da_analizzare(cartella, a["estensioni"], a["salta_cartelle"], txt, rifai, ricorsiva)
    stampa(f"Trovate {totale} foto, da analizzare: {len(lista)}")
    if limite:
        lista = lista[:limite]
    t0 = time.time()
    conti = {"fatte": 0, "errori": 0}
    if avanzamento:
        avanzamento({"fatte": 0, "totale": len(lista), "foto": "", "esito": "", "secondi_mancanti": None,
                     "modello": "", "prompt": "", "titolo": "", "in_corso": "", "prepara": True})

    def passo(i, p, esito):
        conti["errori" if esito.startswith("errore") else "fatte"] += 1
        if avanzamento:
            avanzamento({"fatte": i, "prepara": False, "foto": Path(p).name, "esito": esito, "in_corso": Path(p).name,
                         "secondi_mancanti": round((time.time() - t0) / i * (len(lista) - i))})
    if lista:
        if radice is None:
            radice = cartella
            try:                                  # dentro l'archivio le cartelle superiori sono indizi
                cartella.resolve().relative_to(cfg.radice_archivio.resolve())
                radice = cfg.radice_archivio
            except (ValueError, OSError, TypeError):
                pass
        analizza([cartella], a["estensioni"], a["salta_cartelle"], txt,
                 str((cfg.dati.get("descrizione") or {}).get("lingua") or "it"),
                 (cfg.cartella_db_volti or cfg.cartella_dati / "volti") / "modelli", rifai=rifai, radice=radice,
                 avanzamento=stampa, fermati=fermati, soggetti=soggetti_attivi(cfg),
                 vettori=cfg.cartella_dati / "vettori-soggetti.sqlite", elenco=lista, passo=passo)
    return {"totale": totale, **conti, "da_verificare": 0, "doppi": len(doppi), "secondi": time.time() - t0}


def soggetti_attivi(cfg) -> bool:
    """`soggetti: attivi: false` nel config li spegne (predefinito: accesi)."""
    return bool(((cfg.dati.get("soggetti") or {}) if hasattr(cfg, "dati") else {}).get("attivi", True))


def _apri_vettori(percorso: Path):
    import sqlite3
    Path(percorso).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(percorso), timeout=60)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("CREATE TABLE IF NOT EXISTS vettori (percorso TEXT PRIMARY KEY, modello TEXT, vettore BLOB, quando REAL)")
    return db


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m labellula.processore",
                                 description="La parte della scheda fatta dal processore (senza scheda video).")
    ap.add_argument("cartelle", nargs="*", help="cartelle da analizzare (predefinita: l'archivio del config)")
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--processi", type=int, default=0)
    ap.add_argument("--lingua", default="")
    ap.add_argument("--modelli", default="", help="cartella dei modelli dei volti (predefinita: <volti>/modelli)")
    ap.add_argument("--radice", default="", help="radice dell'archivio (per cartelle relative e indizi)")
    ap.add_argument("--rifai", action="store_true", help="rifà anche le foto già analizzate")
    ap.add_argument("--converti", action="store_true",
                    help="porta le schede v3-v5 allo standard v6 senza rifare le descrizioni (serve --copia o --senza-copia)")
    ap.add_argument("--copia", default="", help="con --converti: cartella dove salvare le schede com'erano")
    ap.add_argument("--senza-copia", action="store_true", help="con --converti: nessuna copia delle schede vecchie")
    ap.add_argument("--prova", action="store_true", help="con --converti: conta soltanto, non scrive niente")
    ap.add_argument("--senza-soggetti", action="store_true", help="non riconoscere i soggetti (SigLIP)")
    ap.add_argument("--vettori", default="", help="database dove conservare i vettori delle foto "
                                                   "(predefinito: <dati>/vettori-soggetti.sqlite)")
    a = ap.parse_args(argv)
    from .config import carica_config
    cfg = carica_config(a.config)
    radice = Path(a.radice) if a.radice else Path(cfg["archivio"]["radice"]) if cfg["archivio"]["radice"] else None
    cartelle = a.cartelle or ([str(radice)] if radice else [])
    if not cartelle:
        ap.error("indica le cartelle o imposta archivio.radice nel config")
    modelli = Path(a.modelli) if a.modelli else (cfg.cartella_db_volti or cfg.cartella_dati / "volti") / "modelli"
    if a.converti and not (a.copia or a.senza_copia or a.prova):
        ap.error("con --converti indica --copia CARTELLA (consigliato) oppure --senza-copia")
    lingua = a.lingua or str((cfg.dati.get("descrizione") or {}).get("lingua") or "it")
    c = analizza(cartelle, cfg["archivio"]["estensioni"], cfg["archivio"]["salta_cartelle"], cfg["schede"]["cartella_txt"],
                 lingua, modelli, a.processi, a.rifai, radice, converti=a.converti,
                 copia=Path(a.copia) if a.copia else None, prova=a.prova,
                 avanzamento=lambda t: print(t, flush=True),
                 soggetti=not a.senza_soggetti and soggetti_attivi(cfg),
                 vettori=Path(a.vettori) if a.vettori else cfg.cartella_dati / "vettori-soggetti.sqlite")
    print(f"Fine: {c}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
