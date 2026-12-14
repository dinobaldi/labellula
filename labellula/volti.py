"""Volti (0.4.0): trova i volti con OpenCV (YuNet) e ne calcola l'impronta (SFace), solo in locale.

Niente AI generativa e niente token: due piccoli modelli ONNX dell'OpenCV Zoo, che girano anche sulla CPU.
I risultati vanno in un database SQLite a parte (`volti.sqlite`): le schede delle foto non vengono toccate.

    python -m labellula.volti analizza --db C:/Labellula-volti/volti.sqlite F:/Foto
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import struct
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

MODELLI = {
    "yunet": ("face_detection_yunet_2023mar.onnx",
              "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"),
    "sface": ("face_recognition_sface_2021dec.onnx",
              "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx"),
}
ESTENSIONI = {".jpg", ".jpeg", ".png", ".heic", ".raf", ".tif", ".tiff"}
LATO_MAX = 1600          # l'immagine viene ridotta a questo lato prima di cercare i volti
VOLTO_MIN = 40           # pixel (sull'immagine ridotta)
PUNTEGGIO_MIN = 0.85

SCHEMA = """
CREATE TABLE IF NOT EXISTS foto (id INTEGER PRIMARY KEY, percorso TEXT UNIQUE, chiave TEXT, byte INTEGER,
  data TEXT, fonte_data TEXT, larghezza INTEGER, altezza INTEGER, n_volti INTEGER, errore TEXT);
CREATE TABLE IF NOT EXISTS volto (id INTEGER PRIMARY KEY, foto_id INTEGER, n INTEGER, x INTEGER, y INTEGER,
  l INTEGER, a INTEGER, punteggio REAL, nitidezza REAL, impronta BLOB);
CREATE INDEX IF NOT EXISTS volto_foto ON volto(foto_id);
CREATE INDEX IF NOT EXISTS foto_chiave ON foto(chiave);
"""


def scarica_modelli(cartella: Path) -> dict:
    cartella.mkdir(parents=True, exist_ok=True)
    out = {}
    for k, (nome, url) in MODELLI.items():
        p = cartella / nome
        if not p.is_file() or p.stat().st_size < 10000:
            print(f"scarico {nome}…", flush=True)
            # requests usa i certificati di certifi: urllib su macOS (Python di python.org) spesso non li trova
            import requests
            tmp = p.with_suffix(".parziale")
            try:
                with requests.get(url, stream=True, timeout=60) as r:
                    r.raise_for_status()
                    with tmp.open("wb") as f:
                        for blocco in r.iter_content(1 << 20):
                            f.write(blocco)
                tmp.replace(p)
            except Exception as ex:
                tmp.unlink(missing_ok=True)
                raise RuntimeError(f"Non riesco a scaricare il modello dei volti {nome} (la prima volta serve internet): "
                                   f"{ex}") from ex
        out[k] = str(p)
    return out


# ---------- data della foto ----------
_RE_DATA = re.compile(r"(19[89]\d|20[0-3]\d)[-_. ]?(0[1-9]|1[0-2])[-_. ]?(0[1-9]|[12]\d|3[01])")
_RE_ANNO = re.compile(r"(?<!\d)(19[89]\d|20[0-3]\d)(?!\d)")


def data_foto(p: Path, dati_exif: str | None) -> tuple[str, str]:
    """(AAAA-MM-GG, fonte): EXIF, poi nome file/cartella, poi data del file."""
    if dati_exif:
        m = re.match(r"(\d{4}):(\d{2}):(\d{2})", dati_exif)
        if m and m.group(1) > "1980":
            return f"{m.group(1)}-{m.group(2)}-{m.group(3)}", "exif"
    for parte in [p.name] + [x for x in reversed(p.parent.parts)]:
        m = _RE_DATA.search(parte)
        if m:
            return f"{m.group(1)}-{m.group(2)}-{m.group(3)}", "nome"
    for parte in reversed(p.parent.parts):
        m = _RE_ANNO.search(parte)
        if m:
            return f"{m.group(1)}-07-01", "anno-cartella"
    return datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d"), "file"


def _exif_data(p: Path) -> str | None:
    try:
        from PIL import Image
        with Image.open(p) as im:
            ex = im.getexif()
            v = ex.get_ifd(0x8769).get(36867) or ex.get(306)
            return str(v) if v else None
    except Exception:
        return None


def anteprima_raf(p: Path) -> bytes | None:
    """JPEG a piena risoluzione contenuto nei RAW Fujifilm (offset e lunghezza a 84 e 88, big-endian)."""
    with open(p, "rb") as f:
        testa = f.read(100)
        if not testa.startswith(b"FUJIFILMCCD-RAW"):
            return None
        off, lung = struct.unpack(">II", testa[84:92])
        f.seek(off)
        return f.read(lung)


# ---------- lavoro su una foto (in un processo separato) ----------
_det = _rec = None


def _inizializza(modelli: dict):
    global _det, _rec
    import cv2
    cv2.setNumThreads(1)
    _det = cv2.FaceDetectorYN.create(modelli["yunet"], "", (320, 320), PUNTEGGIO_MIN, 0.3, 5000)
    _rec = cv2.FaceRecognizerSF.create(modelli["sface"], "")


def analizza_foto(percorso: str):
    import cv2
    import numpy as np
    p = Path(percorso)
    try:
        if p.suffix.lower() == ".raf":
            dati = anteprima_raf(p)
            buf = np.frombuffer(dati or b"", np.uint8)
            exif = None
            if dati:
                try:
                    import io
                    from PIL import Image
                    exif = str(Image.open(io.BytesIO(dati)).getexif().get_ifd(0x8769).get(36867) or "") or None
                except Exception:
                    pass
        elif p.suffix.lower() == ".heic":
            import io
            from PIL import Image
            import pillow_heif
            pillow_heif.register_heif_opener()
            with Image.open(p) as im:
                ex = im.getexif()
                exif = str(ex.get_ifd(0x8769).get(36867) or ex.get(306) or "") or None
                b = io.BytesIO()
                im.convert("RGB").save(b, "JPEG", quality=92)
            buf = np.frombuffer(b.getvalue(), np.uint8)
        else:
            buf = np.fromfile(str(p), np.uint8)
            exif = _exif_data(p)
        data, fonte = data_foto(p, exif)
        img = cv2.imdecode(buf, cv2.IMREAD_REDUCED_COLOR_2) if buf.size > 3_000_000 else cv2.imdecode(buf, cv2.IMREAD_COLOR)
        if img is None:
            return percorso, data, fonte, 0, 0, [], "non leggibile"
        h, w = img.shape[:2]
        s = LATO_MAX / max(h, w)
        if s < 1:
            img = cv2.resize(img, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
        h2, w2 = img.shape[:2]
        _det.setInputSize((w2, h2))
        _, facce = _det.detect(img)
        volti = []
        for i, f in enumerate(facce if facce is not None else []):
            x, y, l, a = (int(v) for v in f[:4])
            if min(l, a) < VOLTO_MIN:
                continue
            ritaglio = _rec.alignCrop(img, f)
            imp = _rec.feature(ritaglio).astype("float32").tobytes()
            grigio = cv2.cvtColor(ritaglio, cv2.COLOR_BGR2GRAY)
            nit = float(cv2.Laplacian(grigio, cv2.CV_64F).var())
            volti.append((i, x, y, l, a, float(f[14]), nit, imp))
        return percorso, data, fonte, w, h, volti, None
    except Exception as e:  # una foto rovinata non ferma il lavoro
        return percorso, None, None, 0, 0, [], str(e)[:200]


def elenca(radici: list[str], escludi: list[str]):
    escl = [e.lower() for e in escludi]
    for r in radici:
        for cart, sotto, files in os.walk(r):
            sotto[:] = [d for d in sotto if not d.startswith(("$", ".")) and not any(e in d.lower() for e in escl)]
            nomi = {f.lower() for f in files}
            for f in files:
                est = os.path.splitext(f)[1].lower()
                if est not in ESTENSIONI or f.startswith("._"):
                    continue
                # RAW Fuji con il JPEG accanto: basta il JPEG
                if est == ".raf" and (os.path.splitext(f)[0] + ".jpg").lower() in nomi:
                    continue
                yield os.path.join(cart, f)


def analizza(radici, db_path, escludi, processi, avanzamento=None, fermati=None):
    """Trova i volti nelle foto nuove delle radici (quelle già analizzate si saltano) e ne salva le impronte.
    `avanzamento(fatte, totale, messaggio)` riceve i progressi; `fermati()` vero = si ferma alla foto successiva."""
    from multiprocessing import Pool
    db = sqlite3.connect(db_path, timeout=300)
    db.executescript(SCHEMA)
    fatte = {r[0] for r in db.execute("SELECT percorso FROM foto")}
    if avanzamento:
        avanzamento(0, None, "scarico i modelli dei volti (la prima volta, circa 40 MB)…")
    modelli = scarica_modelli(Path(db_path).parent / "modelli")
    lista = [p for p in elenca(radici, escludi) if p not in fatte]
    print(f"{len(fatte)} foto già analizzate, {len(lista)} da fare, {processi} processi", flush=True)
    if avanzamento:
        avanzamento(0, len(lista), f"{len(fatte)} foto già analizzate, {len(lista)} da fare")
    t0, n = time.time(), 0
    with Pool(processi, _inizializza, (modelli,)) as pool:
        for percorso, data, fonte, w, h, volti, err in pool.imap_unordered(analizza_foto, lista, chunksize=8):
            if fermati and fermati():
                pool.terminate()
                break
            st = os.stat(percorso)
            cur = db.execute("INSERT OR REPLACE INTO foto(percorso,chiave,byte,data,fonte_data,larghezza,altezza,n_volti,errore)"
                             " VALUES(?,?,?,?,?,?,?,?,?)", (percorso, f"{os.path.basename(percorso).lower()}|{st.st_size}",
                                                            st.st_size, data, fonte, w, h, len(volti), err))
            db.executemany("INSERT INTO volto(foto_id,n,x,y,l,a,punteggio,nitidezza,impronta) VALUES(?,?,?,?,?,?,?,?,?)",
                           [(cur.lastrowid, *v) for v in volti])
            n += 1
            if avanzamento and n % 20 == 0:
                avanzamento(n, len(lista), "")
            if n % 500 == 0:
                db.commit()
                v = n / (time.time() - t0)
                print(f"{n}/{len(lista)}  {v:.1f} foto/s  mancano {(len(lista) - n) / v / 3600:.1f} h", flush=True)
    db.commit()
    db.close()
    if avanzamento:
        avanzamento(n, len(lista), f"{n} foto analizzate")
    print("fine:", n, "foto", flush=True)
    return n


# ---------- Libro del tempo: una persona seguita negli anni ----------
SOGLIA_CERTA = 0.52      # somiglianza coseno SFace (la soglia "stessa persona" dell'OpenCV Zoo è 0,363: qui più severa,
SOGLIA_PROBABILE = 0.45  # perché fratelli e bambini piccoli si somigliano)
MARGINE = 0.04           # un volto va a una persona solo se le somiglia più che agli altri familiari seguiti
SOGLIA_SEME = 0.50
FINESTRA_ANNI = 2.0      # si confronta un volto solo con quelli della stessa persona entro ±2 anni


def _stime(db) -> dict:
    try:
        return {v: (sx, e) for v, sx, e in db.execute("SELECT volto_id, sesso, eta FROM stima_ai")}
    except sqlite3.OperationalError:
        return {}


def _carica(db):
    import numpy as np
    righe = db.execute("SELECT v.id, v.foto_id, f.percorso, f.chiave, f.data, v.l, v.a, v.nitidezza, v.punteggio, v.impronta "
                       "FROM volto v JOIN foto f ON f.id = v.foto_id WHERE f.data IS NOT NULL").fetchall()
    # le copie della stessa foto (stesso nome e dimensione) contano una volta sola
    prima = {}
    for r in righe:
        prima.setdefault(r[3], r[1])
    righe = [r for r in righe if prima[r[3]] == r[1]]
    X = np.frombuffer(b"".join(r[9] for r in righe), np.float32).reshape(-1, 128).copy()
    X /= np.linalg.norm(X, axis=1, keepdims=True) + 1e-9
    return righe, X


DATE_DI_FABBRICA = {"1970-01-01", "1980-01-01", "1998-12-31", "1999-12-31", "2000-01-01", "2001-01-01", "2002-01-01",
                    "2003-01-01", "2004-01-01", "2005-01-01", "2006-01-01", "2010-01-01", "2012-01-01", "2014-01-01"}


def data_affidabile(p: Path, d: str, nato: str | None) -> str:
    """Se la data della foto è prima della nascita ma quella della cartella no, vale la cartella. Le date «di fabbrica»
    delle fotocamere con l'orologio mai regolato (es. 31/12/1998) valgono solo se la cartella non dice altro."""
    if d in DATE_DI_FABBRICA:
        dc = data_cartella(p)
        if dc:
            return dc
    if nato and d < nato:
        dc = data_cartella(p)
        if dc and dc >= nato:
            return dc
    return d


def _fascia(anni: float) -> int:
    return 0 if anni < 2 else 1 if anni < 6 else 2 if anni < 11 else 3 if anni < 16 else 4


def _semi(righe, X, date, persona):
    """Semi di una persona: nelle cartelle col suo nome, per ogni fascia d'età il volto che ricorre nel maggior
    numero di cartelle diverse (niente catene: tutti i semi devono somigliare direttamente a quel volto)."""
    import numpy as np
    nato = persona["nato"]
    if len(persona.get("parola") or "") < 3:      # senza una parola da cercare nelle cartelle contano solo le conferme
        return []
    idx = [i for i, r in enumerate(righe) if persona["parola"] in r[2].lower()
           and not (persona.get("escludi") and persona["escludi"] in r[2].lower()) and (not nato or date[i] >= nato)]
    semi = []
    fasce = {}
    for i in idx:
        anni = (datetime.strptime(date[i], "%Y-%m-%d") - datetime.strptime(nato, "%Y-%m-%d")).days / 365.25 if nato else 30
        fasce.setdefault(_fascia(anni), []).append(i)
    for fascia, ii in sorted(fasce.items()):
        S = X[ii] @ X[ii].T
        cart = [os.path.dirname(righe[i][2]) for i in ii]
        voti = [(len({cart[k] for k in np.where(S[j] >= SOGLIA_SEME)[0]}), int((S[j] >= SOGLIA_SEME).sum())) for j in range(len(ii))]
        j = max(range(len(ii)), key=lambda q: voti[q])
        if voti[j][1] < 3 or voti[j][0] < 2:      # un volto in una sola cartella non basta (es. il nonno alla nascita)
            continue
        g = [ii[k] for k in np.where(S[j] >= SOGLIA_SEME)[0]]
        print(f"  {persona['nome']}, fascia {fascia}: {len(g)} semi in {voti[j][0]} cartelle", flush=True)
        semi += g
    return semi


def segui(righe, X, date, persone, giri=12, conferme=None, tutti=False, stime=None, avanzamento=None):
    """Segue più familiari insieme: ogni volto va alla persona a cui somiglia di più (media dei 3 volti migliori
    della stessa persona entro ±2 anni), mai prima della sua nascita, al massimo una volta per foto.
    avanzamento(testo): riceve le stesse righe stampate (la pagina «Famiglia» le mostra)."""
    import numpy as np

    def dire(testo):
        print(testo, flush=True)
        if avanzamento:
            avanzamento(testo.strip())
    n, P = len(righe), len(persone)
    t = np.array([datetime.strptime(d, "%Y-%m-%d").toordinal() / 365.25 for d in date])
    ammessi = np.ones((P, n), bool)
    for q, pe in enumerate(persone):
        if pe["nato"]:
            ammessi[q] = np.array([d >= pe["nato"] for d in date])
    # età e sesso stimati dal modello d'immagine (quando ci sono): un neonato nel 2015 non può essere Marco
    for i, r in enumerate(righe):
        sx, e = (stime or {}).get(r[0], ("", None))
        if e is None and not sx:
            continue
        for q, pe in enumerate(persone):
            if not pe["nato"]:
                continue
            attesa = (t[i] * 365.25 - datetime.strptime(pe["nato"], "%Y-%m-%d").toordinal()) / 365.25
            if eta_compatibile(attesa, e) == 0 or (pe.get("sesso") and sx in ("M", "F") and sx != pe["sesso"] and attesa >= 10):
                ammessi[q, i] = False
    semi = [np.array(_semi(righe, X, date, pe), int) for pe in persone]
    # conferme di chi conosce le persone: quel volto è di quella persona, e di nessun'altra
    pos = {r[0]: i for i, r in enumerate(righe)}
    for q, pe in enumerate(persone):
        ii = [pos[v] for v in (conferme or {}).get(pe["nome"], []) if v in pos]
        if ii:
            dire(f"  {pe['nome']}: {len(ii)} volti confermati")
            ammessi[:, ii] = False
            ammessi[q, ii] = True
    nomi = {pe["nome"] for pe in persone}
    for nome_c, vv in (conferme or {}).items():          # «Altro»: persona fuori famiglia, di nessuno dei seguiti
        if nome_c not in nomi:
            ammessi[:, [pos[v] for v in vv if v in pos]] = False
    for q, pe in enumerate(persone):
        ii = [pos[v] for v in (conferme or {}).get(pe["nome"], []) if v in pos]
        auto = np.array([i for i in semi[q] if ammessi[q, i]], int)
        if len(ii) >= 5:          # abbastanza conferme: i semi automatici (dalle cartelle) non servono più
            auto = np.array([], int)
        # via i semi automatici che somigliano a un volto confermato di un altro familiare (es. Paolo preso per Marco)
        altri = [pos[v] for nome, vv in (conferme or {}).items() if nome != pe["nome"] for v in vv if v in pos]
        if len(auto) and altri:
            auto = auto[(X[auto] @ X[altri].T).max(axis=1) < SOGLIA_SEME]
        semi[q] = np.array(list(auto) + ii, int)
    # i semi degli altri familiari non devono somigliare alla persona del libro (es. Marco nel backup di papà)
    if len(semi[0]):
        for q in range(1, P):
            if len(semi[q]):
                conf_q = {pos[v] for v in (conferme or {}).get(persone[q]["nome"], []) if v in pos}
                tieni = (X[semi[q]] @ X[semi[0]].T).max(axis=1) < SOGLIA_PROBABILE
                semi[q] = semi[q][tieni | np.isin(semi[q], list(conf_q))]
    stato = np.zeros((P, n), np.int8)
    for q in range(P):
        stato[q, semi[q]] = 2
    punteggi = np.full((P, n), -1, np.float32)
    for giro in range(giri):
        for q in range(P):
            acc = np.where(stato[q] == 2)[0]
            if not len(acc):
                continue
            for a in range(0, n, 4096):
                b = min(a + 4096, n)
                S = np.where(np.abs(t[a:b, None] - t[None, acc]) <= FINESTRA_ANNI, X[a:b] @ X[acc].T, -1)
                # un volto non conta come prova di sé stesso
                S[np.arange(a, b)[:, None] == acc[None, :]] = -1
                k = min(3, S.shape[1])
                punteggi[q, a:b] = np.sort(S, axis=1)[:, -k:].mean(axis=1)
        punteggi[~ammessi] = -1
        nuovo = np.zeros_like(stato)
        for q in range(P):
            altri = np.delete(punteggi, q, axis=0).max(axis=0) if P > 1 else np.full(n, -1)
            vince = punteggi[q] - altri >= MARGINE
            nuovo[q] = np.where(vince & (punteggi[q] >= SOGLIA_CERTA), 2, np.where(vince & (punteggi[q] >= SOGLIA_PROBABILE), 1, 0))
            nuovo[q, semi[q]] = 2
            migliore = {}
            for i in np.where(nuovo[q] > 0)[0]:
                f = righe[i][1]
                if f not in migliore or punteggi[q, i] > punteggi[q, migliore[f]]:
                    migliore[f] = i
            tenuti = np.zeros(n, bool)
            tenuti[list(migliore.values())] = True
            nuovo[q, ~tenuti] = 0
        cambiati = int((nuovo != stato).sum())
        stato = nuovo
        dire(f"  giro {giro + 1} di {giri}: " + ", ".join(f"{pe['nome']} {int((stato[q] == 2).sum())}+{int((stato[q] == 1).sum())}"
                                                          for q, pe in enumerate(persone)) + f", cambiate {cambiati}")
        if cambiati == 0:
            break
    return (stato, punteggi) if tutti else (stato[0], punteggi[0])


def mosaico(righe, scelti, file_out, lato=96, per_riga=16):
    """Foglio di controllo: i volti scelti, ritagliati, in ordine di tempo."""
    import cv2
    import numpy as np
    celle = []
    for i in scelti:
        r = righe[i]
        try:
            p = Path(r[2])
            buf = np.frombuffer(anteprima_raf(p) or b"", np.uint8) if p.suffix.lower() == ".raf" else np.fromfile(str(p), np.uint8)
            img = cv2.imdecode(buf, cv2.IMREAD_REDUCED_COLOR_2) if buf.size > 3_000_000 else cv2.imdecode(buf, cv2.IMREAD_COLOR)
            h, w = img.shape[:2]
            s = min(1.0, LATO_MAX / max(h, w))
            if s < 1:
                img = cv2.resize(img, (int(w * s), int(h * s)))
            vid = r[0]
            x, y, l, a = celle_box[vid]
            c = img[max(0, y):y + a, max(0, x):x + l]
            c = cv2.resize(c, (lato, lato))
            cv2.putText(c, (data_mosaico.get(i) or r[4])[:4], (2, lato - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1)
            celle.append(c)
        except Exception:
            continue
    if not celle:
        return
    while len(celle) % per_riga:
        celle.append(np.zeros((lato, lato, 3), np.uint8))
    righe_img = [np.hstack(celle[k:k + per_riga]) for k in range(0, len(celle), per_riga)]
    cv2.imencode(".jpg", np.vstack(righe_img))[1].tofile(file_out)


celle_box: dict = {}
data_mosaico: dict = {}


def data_cartella(p: Path) -> str | None:
    """Data scritta nel nome della cartella (o anno: AAAA-07-01), senza guardare l'EXIF."""
    for parte in reversed(p.parent.parts):
        m = _RE_DATA.search(parte)
        if m:
            return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    for parte in reversed(p.parent.parts):
        m = _RE_ANNO.search(parte)
        if m:
            return f"{m.group(1)}-07-01"
    return None


def pagina_verifica(righe, candidati, data_usata, nascita, cartella: Path, n, nome):
    """N foto numerate, sparse negli anni, con il volto riquadrato: per far confermare la persona a chi la conosce."""
    import cv2
    import html
    import numpy as np
    cartella.mkdir(parents=True, exist_ok=True)
    per_anno = {}
    for i in candidati:
        per_anno.setdefault(data_usata[i][:4], []).append(i)
    scelte, k = [], 0
    while len(scelte) < n and any(per_anno.values()):
        for anno in sorted(per_anno):
            if per_anno[anno] and len(scelte) < n:
                lista = per_anno[anno]
                scelte.append(lista.pop((len(lista) // 2 + k * 7) % len(lista)))
        k += 1
    scelte.sort(key=lambda i: data_usata[i])
    import json as js
    (cartella / "verifica.json").write_text(js.dumps([{"n": k, "volto": int(righe[i][0]), "foto": righe[i][2]}
                                                       for k, i in enumerate(scelte, 1)], ensure_ascii=False, indent=1),
                                             encoding="utf-8")
    voci = []
    for num, i in enumerate(scelte, 1):
        r = righe[i]
        p = Path(r[2])
        buf = np.frombuffer(anteprima_raf(p) or b"", np.uint8) if p.suffix.lower() == ".raf" else np.fromfile(str(p), np.uint8)
        img = cv2.imdecode(buf, cv2.IMREAD_REDUCED_COLOR_2) if buf.size > 3_000_000 else cv2.imdecode(buf, cv2.IMREAD_COLOR)
        h, w = img.shape[:2]
        s = min(1.0, LATO_MAX / max(h, w))
        if s < 1:
            img = cv2.resize(img, (int(w * s), int(h * s)))
        x, y, l, a = celle_box[r[0]]
        cv2.rectangle(img, (x, y), (x + l, y + a), (0, 220, 0), max(2, img.shape[1] // 400))
        s2 = 900 / max(img.shape[:2])
        img = cv2.resize(img, (int(img.shape[1] * s2), int(img.shape[0] * s2)), interpolation=cv2.INTER_AREA)
        cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tofile(str(cartella / f"{num:02d}.jpg"))
        d = datetime.strptime(data_usata[i], "%Y-%m-%d")
        eta = d.year - nascita.year - ((d.month, d.day) < (nascita.month, nascita.day))
        voci.append(f'<figure><img src="{num:02d}.jpg"><figcaption><b>{num}</b> · {data_usata[i]} · {eta} anni<br>'
                    f'<small>{html.escape(p.parent.name)}</small></figcaption></figure>')
    (cartella / "index.html").write_text(
        f'<!DOCTYPE html><meta charset="utf-8"><title>Verifica: {html.escape(nome)}</title><style>'
        'body{font-family:system-ui;margin:16px;background:#f4f4f4}h1{font-size:20px}'
        'main{display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:14px}'
        'figure{margin:0;background:#fff;padding:8px;border-radius:8px}img{width:100%;border-radius:4px}'
        'b{font-size:22px;color:#c00}</style>'
        f'<h1>{html.escape(nome)}: è lui nel riquadro verde? Segnala i numeri sbagliati.</h1><main>{"".join(voci)}</main>',
        encoding="utf-8")


def _ritaglio_testa(r, margine=0.9, riquadro=False):
    """Volto con un po' di contorno (capelli, spalle), ridotto: per il controllo con il modello d'immagine."""
    import cv2
    import numpy as np
    p = Path(r[2])
    if p.suffix.lower() == ".raf":
        buf = np.frombuffer(anteprima_raf(p) or b"", np.uint8)
    elif p.suffix.lower() in (".heic", ".heif"):      # come in analizza_foto: stessa scala, stesse coordinate
        import io
        from PIL import Image
        import pillow_heif
        pillow_heif.register_heif_opener()
        with Image.open(p) as im:
            b = io.BytesIO()
            im.convert("RGB").save(b, "JPEG", quality=92)
        buf = np.frombuffer(b.getvalue(), np.uint8)
    else:
        buf = np.fromfile(str(p), np.uint8)
    img = cv2.imdecode(buf, cv2.IMREAD_REDUCED_COLOR_2) if buf.size > 3_000_000 else cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"foto non leggibile: {p.name}")
    h, w = img.shape[:2]
    s = min(1.0, LATO_MAX / max(h, w))
    if s < 1:
        img = cv2.resize(img, (int(w * s), int(h * s)))
    x, y, l, a = celle_box[r[0]]
    if riquadro:          # con più volti vicini si capisce subito di chi si parla
        cv2.rectangle(img, (x, y), (x + l, y + a), (0, 220, 0), max(2, l // 40))
    m = int(max(l, a) * margine)
    c = img[max(0, y - m):y + a + m, max(0, x - m):x + l + m]
    c = cv2.resize(c, (384, int(384 * c.shape[0] / max(1, c.shape[1]))), interpolation=cv2.INTER_AREA)
    return cv2.imencode(".jpg", c, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()


def stima_ai(db, righe, indici, modello, url="http://127.0.0.1:11434", gpu_max=80):
    """Sesso ed età apparente di ogni volto, chiesti al modello d'immagine locale (Ollama). Restano in volti.sqlite.
    Pausa dopo ogni volto perché la scheda video lavori al massimo gpu_max% del tempo."""
    import base64
    import json as js
    db.execute("CREATE TABLE IF NOT EXISTS stima_ai (volto_id INTEGER PRIMARY KEY, sesso TEXT, eta REAL, modello TEXT)")
    fatte = {v: (sx, e) for v, sx, e in db.execute("SELECT volto_id, sesso, eta FROM stima_ai")}
    domanda = ("Look at the person in the CENTER of this photo crop. Reply only with JSON: "
               '{"sex": "M" or "F", "age": estimated age in years as a number}')
    da_fare = [i for i in indici if righe[i][0] not in fatte]
    print(f"controllo con {modello}: {len(da_fare)} volti da stimare ({len(indici) - len(da_fare)} già fatti)", flush=True)
    t0 = time.time()
    for n, i in enumerate(da_fare, 1):
        try:
            img = base64.b64encode(_ritaglio_testa(righe[i])).decode()
            corpo = js.dumps({"model": modello, "prompt": domanda, "images": [img], "stream": False, "format": "json",
                              "keep_alive": "30m",
                              # stesso contesto delle schede di Labellula: se cambia, Ollama ricarica il modello
                              # a ogni alternanza (lento, e su Windows apre ogni volta una finestra)
                              "options": {"temperature": 0, "num_predict": 40, "num_ctx": 8192}}).encode()
            t = time.time()
            req = urllib.request.Request(url + "/api/generate", corpo, {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as risp:
                d = js.loads(js.load(risp).get("response") or "{}")
            durata = time.time() - t
            sx = str(d.get("sex", "")).upper()[:1]
            eta = float(d.get("age")) if str(d.get("age", "")).replace(".", "", 1).isdigit() else None
        except Exception as e:
            print("  errore:", str(e)[:120], flush=True)
            continue
        db.execute("INSERT OR REPLACE INTO stima_ai VALUES (?,?,?,?)", (righe[i][0], sx, eta, modello))
        db.commit()           # subito: altri comandi (libro, campioni) usano lo stesso database
        fatte[righe[i][0]] = (sx, eta)
        time.sleep(durata * (100 - gpu_max) / gpu_max)
        if n % 100 == 0:
            db.commit()
            v = n / (time.time() - t0)
            print(f"  {n}/{len(da_fare)}  mancano {(len(da_fare) - n) / v / 60:.0f} min", flush=True)
    db.commit()
    return fatte


def eta_compatibile(attesa: float, stimata: float | None) -> int:
    """2 = compatibile, 1 = dubbia, 0 = impossibile (es. un adulto al posto di un bambino)."""
    if stimata is None:
        return 1
    toll = 3 if attesa < 6 else 5 if attesa < 14 else 8
    diff = abs(stimata - attesa)
    return 2 if diff <= toll else 1 if diff <= toll * 2 else 0


def campioni(db_path, persone, uscita, conferme=None, per_persona=10, ignoti=12):
    """Volti da far marcare a chi conosce la famiglia: per ogni persona alcuni volti sparsi negli anni (prima i più
    incerti), più alcuni volti ricorrenti ancora senza nome. Scrive ritagli e campioni.json per la pagina."""
    import numpy as np
    db = sqlite3.connect(db_path, timeout=300)
    righe, X = _carica(db)
    date = [data_affidabile(Path(r[2]), r[4], persone[0]["nato"]) for r in righe]
    for vid, x, y, l, a in db.execute("SELECT id,x,y,l,a FROM volto"):
        celle_box[vid] = (x, y, l, a)
    stato, punteggi = segui(righe, X, date, persone, conferme=conferme, tutti=True, stime=_stime(db))
    gia = {v for vv in (conferme or {}).values() for v in vv}
    # cartelle già viste: lì le altre foto sono quasi sempre la stessa scena; meglio chiedere di cartelle nuove
    per_id = {r[0]: r for r in righe}
    viste = {os.path.dirname(per_id[v][2]) for v in gia if v in per_id}
    usate = set()

    def nuova(i):
        c = os.path.dirname(righe[i][2])
        return c not in viste and c not in usate
    out = Path(uscita)
    out.mkdir(parents=True, exist_ok=True)
    scelte = []
    for q, pe in enumerate(persone):
        cand = [i for i in np.where(stato[q] > 0)[0] if righe[i][0] not in gia and min(righe[i][5], righe[i][6]) >= 60
                and nuova(i)]
        per_anno = {}
        for i in sorted(cand, key=lambda i: punteggi[q, i]):          # prima i più incerti
            per_anno.setdefault(date[i][:4], []).append(i)
        anni = sorted(per_anno)
        passo = max(1, len(anni) // per_persona)
        for anno in anni[::passo][:per_persona]:
            lista = [i for i in per_anno[anno] if nuova(i)]
            if lista:
                i = lista[len(lista) // 2]       # sicurezza media, non i casi limite
                usate.add(os.path.dirname(righe[i][2]))
                scelte.append((i, pe["nome"]))
    # volti grandi senza nome, che somigliano ad altri volti (persone ricorrenti)
    assegnati = (stato > 0).any(axis=0)
    liberi = [i for i in range(len(righe)) if not assegnati[i] and righe[i][0] not in gia and min(righe[i][5], righe[i][6]) >= 80
              and nuova(i)]
    if liberi:
        rng = np.random.default_rng(7)
        prova = rng.choice(liberi, min(2000, len(liberi)), replace=False)
        vicini = (X[prova] @ X[liberi].T >= SOGLIA_CERTA).sum(axis=1)
        presi = 0
        for i in prova[np.argsort(-vicini)]:
            if presi >= ignoti:
                break
            if nuova(int(i)):
                usate.add(os.path.dirname(righe[int(i)][2]))
                scelte.append((int(i), ""))
                presi += 1
    voci = []
    for k, (i, proposta) in enumerate(scelte, 1):
        r = righe[i]
        try:
            (out / f"v{k:03d}.jpg").write_bytes(_ritaglio_testa(r, margine=1.0, riquadro=True))
        except Exception:
            continue
        voci.append({"n": k, "volto": int(r[0]), "data": date[i], "proposta": proposta, "cartella": Path(r[2]).parent.name})
    (out / "campioni.json").write_text(json.dumps(voci, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(voci)} volti da marcare in {out}", flush=True)


SOGLIA_GRUPPO = 0.58      # più severa di quella del riconoscimento: un gruppo misto fa più danni di un gruppo piccolo
SOGLIA_NOTO = 0.45        # un volto così simile a un volto già confermato di qualcuno non è «nuovo»


def parenti(db_path, persone, uscita, conferme=None, gruppi_max=24, min_volti=8, per_gruppo=8, gia_visti=()):
    """Cerca parente: gruppi di volti che si somigliano, ricorrono in più cartelle e non sono di nessuna delle
    persone già note. Per ognuno alcuni ritagli da cartelle diverse, per dargli un nome e un posto nell'albero."""
    import numpy as np
    db = sqlite3.connect(db_path, timeout=300)
    righe, X = _carica(db)
    date = [data_affidabile(Path(r[2]), r[4], None) for r in righe]
    for vid, x, y, l, a in db.execute("SELECT id,x,y,l,a FROM volto"):
        celle_box[vid] = (x, y, l, a)
    stato, _ = segui(righe, X, date, persone, conferme=conferme, tutti=True, stime=_stime(db))
    gia = {v for vv in (conferme or {}).values() for v in vv}
    visti = set(gia_visti)
    liberi = np.array([i for i in range(len(righe)) if not (stato[:, i] > 0).any() and righe[i][0] not in gia
                       and righe[i][0] not in visti and min(righe[i][5], righe[i][6]) >= 70], int)
    # via anche i volti che somigliano molto a un volto confermato (di chiunque, estranei compresi)
    pos = {r[0]: i for i, r in enumerate(righe)}
    noti = [pos[v] for v in gia if v in pos]
    if noti and len(liberi):
        mx = np.concatenate([(X[liberi[a:a + 2048]] @ X[noti].T).max(axis=1) for a in range(0, len(liberi), 2048)])
        liberi = liberi[mx < SOGLIA_NOTO]
    print(f"{len(liberi)} volti grandi senza nome", flush=True)
    Y = X[liberi]
    vicini = np.zeros(len(liberi), int)
    for a in range(0, len(liberi), 2048):
        vicini[a:a + 2048] = (Y[a:a + 2048] @ Y.T >= SOGLIA_GRUPPO).sum(axis=1)
    preso = np.zeros(len(liberi), bool)
    gruppi = []
    for c in np.argsort(-vicini):
        if len(gruppi) >= gruppi_max or vicini[c] < min_volti:
            break
        if preso[c]:
            continue
        membri = np.where((Y @ Y[c] >= SOGLIA_GRUPPO) & ~preso)[0]
        # coerenza: ogni membro deve somigliare anche al «nucleo» (i 10 più vicini al centro), non solo al centro
        if len(membri) > 10:
            nucleo = membri[np.argsort(-(Y[membri] @ Y[c]))[:10]]
            membri = membri[(Y[membri] @ Y[nucleo].T).mean(axis=1) >= SOGLIA_GRUPPO - 0.05]
        cart = {os.path.dirname(righe[liberi[m]][2]) for m in membri}
        preso[membri] = True
        if len(membri) < min_volti or len(cart) < 3:
            continue
        # campioni: il più simile al centro per ogni cartella, poi in ordine di tempo
        per_cart = {}
        for m in sorted(membri, key=lambda m: -float(Y[m] @ Y[c])):
            per_cart.setdefault(os.path.dirname(righe[liberi[m]][2]), m)
        scelti = list(per_cart.values())
        # 6 tra i più tipici e 2 tra i meno simili: se il gruppo è misto, si vede subito
        camp = scelti[:per_gruppo - 2] + [m for m in scelti[::-1][:2] if m not in scelti[:per_gruppo - 2]]
        camp = sorted(camp, key=lambda m: date[liberi[m]])
        gruppi.append((membri, camp, cart))
    out = Path(uscita)
    out.mkdir(parents=True, exist_ok=True)
    elenco = []
    for g, (membri, camp, cart) in enumerate(gruppi, 1):
        voci = []
        for k, m in enumerate(camp, 1):
            i = int(liberi[m])
            nome = f"g{g:02d}_{k}.jpg"
            try:
                (out / nome).write_bytes(_ritaglio_testa(righe[i], margine=1.0, riquadro=True))
            except Exception:
                continue
            voci.append({"volto": int(righe[i][0]), "file": nome, "data": date[i], "cartella": Path(righe[i][2]).parent.name})
        anni = sorted(date[int(liberi[m])][:4] for m in membri)
        elenco.append({"gruppo": g, "volti": len(membri), "cartelle": len(cart), "anni": [anni[0], anni[-1]],
                       "campioni": voci, "membri": [int(righe[int(liberi[m])][0]) for m in membri]})
    (out / "gruppi.json").write_text(json.dumps(elenco, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(elenco)} gruppi di volti ricorrenti senza nome in {out}", flush=True)


def persone_da_albero(percorso: str, per: str) -> list[dict]:
    """Le persone dell'albero di famiglia (albero.json) con almeno una foto possibile; quella del libro per prima."""
    al = json.loads(Path(percorso).read_text(encoding="utf-8"))
    out = []
    for p in al["persone"]:
        if "nessuna foto" in (p.get("note") or ""):
            continue
        out.append({"nome": p["etichetta"], "parola": p.get("parola") or "", "nato": p.get("nato"), "sesso": p.get("sesso"),
                    "id": p["id"]})
    out.sort(key=lambda x: x["id"] != per)
    for pe in out[1:]:
        pe["escludi"] = out[0]["parola"]
    return out


def distanze_albero(percorso: str) -> dict:
    """Distanza di parentela tra le persone (per etichetta): 1 = genitore/figlio/coppia/fratelli, 2 = nonni, zii, cognati…"""
    al = json.loads(Path(percorso).read_text(encoding="utf-8"))
    et = {p["id"]: p["etichetta"] for p in al["persone"]}
    vic = {i: set() for i in et}
    for l in al["legami"]:
        a, b = (l.get("genitore"), l.get("figlio")) if l["tipo"] == "genitore" else (l.get("a"), l.get("b"))
        if l["tipo"] != "amicizia" and a in vic and b in vic:
            vic[a].add(b); vic[b].add(a)
    dist = {}
    for s in et:
        d, coda = {s: 0}, [s]
        while coda:
            x = coda.pop(0)
            for y in vic[x]:
                if y not in d:
                    d[y] = d[x] + 1; coda.append(y)
        dist[et[s]] = {et[y]: v for y, v in d.items()}
    return dist


def rafforza(db_path, persone, albero, uscita, conferme=None, n=48, per_persona=6):
    """Rafforza: i volti su cui il riconoscimento è meno sicuro, ognuno con una previsione da confermare o smentire.
    Il contesto aiuta: se nella stessa cartella ci sono parenti stretti di una persona, è più probabile che sia lei."""
    import numpy as np
    db = sqlite3.connect(db_path, timeout=300)
    righe, X = _carica(db)
    date = [data_affidabile(Path(r[2]), r[4], None) for r in righe]
    for vid, x, y, l, a in db.execute("SELECT id,x,y,l,a FROM volto"):
        celle_box[vid] = (x, y, l, a)
    stato, punt = segui(righe, X, date, persone, conferme=conferme, tutti=True, stime=_stime(db))
    dist = distanze_albero(albero)
    nomi = [pe["nome"] for pe in persone]
    gia = {v for vv in (conferme or {}).values() for v in vv}
    # chi è presente in ogni cartella (volti sicuri o confermati)
    presenti = {}
    pos = {r[0]: i for i, r in enumerate(righe)}
    for q in range(len(persone)):
        for i in np.where(stato[q] == 2)[0]:
            presenti.setdefault(os.path.dirname(righe[i][2]), set()).add(q)
    viste = {os.path.dirname(righe[pos[v]][2]) for v in gia if v in pos}
    cand = []
    for i in range(len(righe)):
        if righe[i][0] in gia or min(righe[i][5], righe[i][6]) < 60:
            continue
        ordine = np.argsort(-punt[:, i])
        q1, q2 = int(ordine[0]), int(ordine[1])
        if punt[q1, i] < SOGLIA_PROBABILE:
            continue
        cart = os.path.dirname(righe[i][2])
        vicini = presenti.get(cart, set()) - {q1}
        bonus = lambda q: 0.03 * min(2, sum(1 for o in vicini if dist.get(nomi[q], {}).get(nomi[o], 9) <= 2))
        s1, s2 = punt[q1, i] + bonus(q1), punt[q2, i] + bonus(q2)
        if s2 > s1:
            q1, q2, s1, s2 = q2, q1, s2, s1
        incertezza = -(s1 - s2) - (0.05 if stato[q1, i] == 1 else 0) + (0.02 if cart not in viste else 0)
        motivo = ", ".join(nomi[o] for o in vicini if dist.get(nomi[q1], {}).get(nomi[o], 9) <= 2)
        cand.append((incertezza, i, q1, q2, motivo))
    # volti che somigliano a un estraneo già segnato («Altro»): quasi sempre è di nuovo lui, non chiederlo
    estranei = [pos[v] for v in (conferme or {}).get("Altro", []) if v in pos]
    if estranei and cand:
        ii = np.array([c[1] for c in cand])
        mx = np.concatenate([(X[ii[a:a + 2048]] @ X[estranei].T).max(axis=1) for a in range(0, len(ii), 2048)])
        cand = [c for c, m in zip(cand, mx) if m < SOGLIA_PROBABILE]
    cand.sort(reverse=True)
    scelti, per_q, usate = [], {}, set()
    for inc, i, q1, q2, motivo in cand:
        cart = os.path.dirname(righe[i][2])
        if cart in usate or per_q.get(q1, 0) >= per_persona:
            continue
        scelti.append((i, q1, q2, motivo)); usate.add(cart); per_q[q1] = per_q.get(q1, 0) + 1
        if len(scelti) >= n:
            break
    out = Path(uscita)
    out.mkdir(parents=True, exist_ok=True)
    voci = []
    for k, (i, q1, q2, motivo) in enumerate(scelti, 1):
        try:
            (out / f"r{k:03d}.jpg").write_bytes(_ritaglio_testa(righe[i], margine=1.0, riquadro=True))
        except Exception:
            continue
        voci.append({"n": k, "volto": int(righe[i][0]), "file": f"r{k:03d}.jpg", "data": date[i],
                     "cartella": Path(righe[i][2]).parent.name, "previsione": nomi[q1], "alternativa": nomi[q2],
                     "con": motivo})
    (out / "rafforza.json").write_text(json.dumps(voci, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(voci)} volti da rafforzare in {out}", flush=True)


# ---------- viaggi: i luoghi visitati sono capitoli del racconto ----------
CASA = None                     # «lat,lon» di casa con --casa: senza, contano solo le cartelle «vacanza», «viaggio»…
PAROLE_VIAGGIO = ("vacanz", "viaggi", "gita", "weekend", "week-end", "ferie", "trip", "holiday", "crociera", "campeggio",
                  "settimana bianca", "tour", "visita a", "escursion")
CARTELLE_GENERICHE = re.compile(r"^(dcim|\d{3}[a-z_]*|camera|fotocamera|pictures|immagini|iphone.*|foto.*|backup.*|"
                                r"download.*|whatsapp.*|screenshots?|_txt|\d{4}|[a-z]:\\?|photos?|amazon.*|originals|"
                                r"masters|.*\.photoslibrary|[0-9a-f]{1,2}|dropbox|google.*|onedrive|icloud.*|telefono|"
                                r"cellulare|\d{4}\s*[-_ ]?\s*(iphone|ipad|android|samsung|cellulare|telefono|foto|"
                                r"fotocamera|camera|dcim|backup|varie)\w*)$", re.I)


def nome_bello(n: str) -> str:
    """«VacanzeToscana» → «Vacanze Toscana», «gita_al_lago» → «gita al lago»: i nomi delle cartelle diventano titoli."""
    n = re.sub(r"[_]+", " ", n)
    n = re.sub(r"(?<=[a-zàèéìòù])(?=[A-Z])", " ", n)
    n = re.sub(r"(?<=[A-Za-z])(?=\d{4}\b)|(?<=\d)(?=[A-Za-z]{3})", " ", n)
    return re.sub(r"\s+", " ", n).strip(" -.")
PAESI = {"IT": "Italia", "FR": "Francia", "CH": "Svizzera", "AT": "Austria", "DE": "Germania", "ES": "Spagna",
         "PT": "Portogallo", "GB": "Regno Unito", "IE": "Irlanda", "NL": "Paesi Bassi", "BE": "Belgio", "GR": "Grecia",
         "HR": "Croazia", "SI": "Slovenia", "MT": "Malta", "MC": "Monaco", "SM": "San Marino", "VA": "Vaticano",
         "US": "Stati Uniti", "CZ": "Repubblica Ceca", "HU": "Ungheria", "PL": "Polonia", "DK": "Danimarca",
         "NO": "Norvegia", "SE": "Svezia", "FI": "Finlandia", "IS": "Islanda", "TR": "Turchia", "EG": "Egitto",
         "MA": "Marocco", "TN": "Tunisia", "GI": "Gibilterra", "LU": "Lussemburgo", "LI": "Liechtenstein",
         "AD": "Andorra", "SK": "Slovacchia", "RO": "Romania", "BG": "Bulgaria", "RS": "Serbia", "ME": "Montenegro",
         "AL": "Albania", "BA": "Bosnia ed Erzegovina", "CY": "Cipro", "EE": "Estonia", "LV": "Lettonia", "LT": "Lituania",
         "CA": "Canada", "MX": "Messico", "BR": "Brasile", "AU": "Australia", "IN": "India", "IL": "Israele", "JO": "Giordania", "JP": "Giappone", "CN": "Cina", "TH": "Thailandia", "AE": "Emirati Arabi"}


def gps_foto(p: Path):
    """(lat, lon) dall'EXIF, o None. Funziona anche con HEIC se c'è pillow-heif."""
    try:
        from PIL import Image
        if p.suffix.lower() in (".heic", ".heif"):
            import pillow_heif
            pillow_heif.register_heif_opener()
        with Image.open(p) as im:
            g = im.getexif().get_ifd(0x8825)
        if not g or 2 not in g or 4 not in g:
            return None
        gradi = lambda v: float(v[0]) + float(v[1]) / 60 + float(v[2]) / 3600
        lat, lon = gradi(g[2]), gradi(g[4])
        lat, lon = (-lat if g.get(1) == "S" else lat), (-lon if g.get(3) == "W" else lon)
        return (lat, lon) if abs(lat) > 0.01 or abs(lon) > 0.01 else None
    except Exception:
        return None


def _km(a, b):
    from math import asin, cos, radians, sin, sqrt
    la1, lo1, la2, lo2 = map(radians, (*a, *b))
    h = sin((la2 - la1) / 2) ** 2 + cos(la1) * cos(la2) * sin((lo2 - lo1) / 2) ** 2
    return 12742 * asin(sqrt(h))


def _nome_cartella(p: Path) -> str:
    """Il nome del viaggio dalle cartelle (fino a 3 livelli sopra la foto), senza la data davanti; "" se sono generiche.

    Preferisce la cartella più esterna che inizia con una data o parla di viaggio («2022-08-13 Aprica con Elena»
    e non la sottocartella del singolo giorno «2022-08-14 Diga di Gera»)."""
    utili = []
    for c in list(p.parents)[:3]:
        n = re.sub(r"^\d{4}[-_ .]?\d{2}[-_ .]?\d{2}\s*[-_ ]?\s*", "", c.name).strip(" -_")
        if n and not CARTELLE_GENERICHE.match(n) and not CARTELLE_GENERICHE.match(c.name):
            forte = bool(re.match(r"^\d{4}[-_ .]?\d{2}", c.name)) or any(k in c.name.lower() for k in PAROLE_VIAGGIO)
            utili.append((n, forte))
    forti = [n for n, f in utili if f]
    return nome_bello(forti[-1] if forti else (utili[0][0] if utili else ""))


def trova_viaggi(percorsi_date: dict, casa=CASA, km_min=60, min_foto=5):
    """{percorso: (viaggio, luogo, paese)} per le foto scattate in viaggio, e l'elenco dei viaggi.

    In viaggio = lontano da casa (GPS a più di `km_min` km) o cartella con «vacanza», «viaggio», «gita»…
    I giorni di viaggio vicini (al massimo 2 giorni di pausa) formano un unico viaggio, che prende il nome
    dalla cartella più usata o, se le cartelle sono generiche (es. iPhone), dal luogo più fotografato."""
    try:
        import reverse_geocoder as rg
    except Exception:
        rg = None
    info = {}
    for p, d in percorsi_date.items():
        pp = Path(p)
        g = gps_foto(pp)
        cart = " / ".join(c.name.lower() for c in list(pp.parents)[:3])
        lontano = g is not None and casa is not None and _km(g, casa) > km_min
        parola = any(k in cart for k in PAROLE_VIAGGIO)
        if lontano or parola:
            info[p] = {"data": d, "gps": g, "cartella": _nome_cartella(pp)}
    if rg and info:
        con_gps = [p for p in info if info[p]["gps"]]
        if con_gps:
            for p, r in zip(con_gps, rg.search([info[p]["gps"] for p in con_gps], mode=1, verbose=False)):
                info[p]["luogo"] = r.get("name", "")
                info[p]["paese"] = PAESI.get(r.get("cc", ""), r.get("cc", ""))
    # giorni vicini → un viaggio
    giorni = sorted({v["data"] for v in info.values()})
    gruppi, attuale, prec = [], [], None
    for g in giorni:
        dg = datetime.strptime(g, "%Y-%m-%d")
        if prec and (dg - prec).days > 3:
            gruppi.append(attuale)
            attuale = []
        attuale.append(g)
        prec = dg
    if attuale:
        gruppi.append(attuale)
    viaggi, esito = [], {}
    from collections import Counter
    for gg in gruppi:
        foto = [p for p in info if info[p]["data"] in gg]
        if len(foto) < min_foto:          # una gita con 2-3 foto resta nell'anno: un capitolo sarebbe troppo
            continue
        cartelle = Counter(info[p]["cartella"] for p in foto if info[p]["cartella"])
        luoghi = Counter(info[p].get("luogo") for p in foto if info[p].get("luogo"))
        paesi = Counter(info[p].get("paese") for p in foto if info[p].get("paese"))
        nome = cartelle.most_common(1)[0][0] if cartelle else (luoghi.most_common(1)[0][0] if luoghi else "viaggio")
        if paesi and not cartelle:
            nome += f" ({paesi.most_common(1)[0][0]})"
        v = {"nome": nome, "dal": gg[0], "al": gg[-1], "foto": len(foto), "paesi": [k for k, _ in paesi.most_common()],
             "luoghi": [k for k, _ in luoghi.most_common(5)], "cartelle": sorted({str(Path(p).parent) for p in foto})}
        viaggi.append(v)
        for p in foto:
            esito[p] = (v, info[p].get("luogo", ""), info[p].get("paese", ""))
    return esito, viaggi


def _ora_dal_nome(p: Path):
    """Data e ora scritte nel nome (iPhone «2023-05-01_12-00-00», Android «IMG_20230501_120000», photo booth…)."""
    m = re.search(r"(19|20)(\d\d)-?(\d\d)-?(\d\d)[_ T-](\d\d)[-.:]?(\d\d)[-.:]?(\d\d)", p.name)
    if not m:
        return None
    try:
        return datetime(int(m.group(1) + m.group(2)), *(int(m.group(k)) for k in range(3, 8)))
    except ValueError:
        return None


def serie_simili(righe, X, indici, voto, soglia=0.90, soglia_vicine=0.85, secondi=90):
    """Raffiche e scatti quasi uguali: {indice: indice della foto migliore della serie} per quelle da mettere da parte.

    Stessa cartella e stesso giorno; il volto quasi identico (coseno ≥ `soglia`) o molto simile e scattato a meno di
    `secondi` di distanza secondo il nome del file. Nel libro resta la foto con il voto più alto."""
    gruppi = {}
    for i in indici:
        gruppi.setdefault((str(Path(righe[i][2]).parent), righe[i][4]), []).append(i)
    capo = {}
    # la stessa foto in due posti con nomi diversi (es. originale sull'archivio e copia scaricata da Amazon):
    # stesso giorno e volto praticamente identico, in qualunque cartella
    per_giorno = {}
    for i in indici:
        per_giorno.setdefault(righe[i][4], []).append(i)
    for g in per_giorno.values():
        if len(g) < 2:
            continue
        g = sorted(g, key=voto, reverse=True)
        sim = X[g] @ X[g].T
        for a, i in enumerate(g):
            if i in capo:
                continue
            for b in range(a + 1, len(g)):
                if g[b] not in capo and sim[a, b] >= 0.985:
                    capo[g[b]] = i
    for g in gruppi.values():
        g = [i for i in g if i not in capo]
        if len(g) < 2:
            continue
        g = sorted(g, key=voto, reverse=True)
        ore = {i: _ora_dal_nome(Path(righe[i][2])) for i in g}
        sim = X[g] @ X[g].T
        for a, i in enumerate(g):
            if i in capo:
                continue
            for b in range(a + 1, len(g)):
                j = g[b]
                if j in capo:
                    continue
                vicine = ore[i] and ore[j] and abs((ore[i] - ore[j]).total_seconds()) <= secondi
                if sim[a, b] >= soglia or (vicine and sim[a, b] >= soglia_vicine):
                    capo[j] = i
    return capo


def _copia_per_libro(src: Path, dest: Path):
    """Copia per il fotolibro: JPG così com'è, RAF con l'anteprima interna, HEIC convertito in JPG (i servizi di
    stampa spesso non lo accettano), con data e EXIF conservati."""
    import shutil
    dest.parent.mkdir(parents=True, exist_ok=True)
    suf = src.suffix.lower()
    if suf == ".raf":
        dest.write_bytes(anteprima_raf(src) or b"")
    elif suf in (".jpg", ".jpeg"):
        shutil.copy2(src, dest)
    elif suf in (".heic", ".heif"):
        try:
            import pillow_heif
            pillow_heif.register_heif_opener()
            from PIL import Image, ImageOps
            with Image.open(src) as im:
                exif = im.info.get("exif")
                ImageOps.exif_transpose(im).convert("RGB").save(dest, "JPEG", quality=93, **({"exif": exif} if exif else {}))
            shutil.copystat(src, dest)
        except Exception:
            shutil.copy2(src, dest.with_suffix(suf))
    else:
        shutil.copy2(src, dest.with_suffix(suf))


def pagina_sfoglia(out: Path, nome: str, voci, viaggi=()):
    """_sfoglia.html: sfogliare il Libro del tempo e scegliere le foto da stampare (servizi di fotolibri online).

    Funziona aperta con un doppio clic, senza server: le scelte restano nel browser e «Esporta la scelta» scarica
    scelta_stampa.csv, che «Prepara la stampa» usa per copiare le foto numerate in ordine nella cartella «Da stampare».
    «Proponi una scelta» parte dalle foto migliori di ogni anno e di ogni viaggio: si conferma o si corregge."""
    dati = {"nome": nome, "voci": sorted(voci, key=lambda v: v["rel"]), "viaggi": list(viaggi)}
    modello = (Path(__file__).with_name("sfoglia.html") if Path(__file__).with_name("sfoglia.html").exists() else None)
    html = modello.read_text(encoding="utf-8") if modello else PAGINA_SFOGLIA
    (out / "_sfoglia.html").write_text(html.replace("/*DATI*/null", json.dumps(dati, ensure_ascii=False, default=lambda o: o.item() if hasattr(o, "item") else str(o))), encoding="utf-8")


PAGINA_SFOGLIA = r"""<!DOCTYPE html><meta charset="utf-8"><title>Libro del tempo</title>
<style>
body{font-family:system-ui;margin:0;background:#f5f3ef;color:#222}
header{position:sticky;top:0;background:#fff;padding:10px 18px;box-shadow:0 1px 6px #0002;z-index:2;display:flex;flex-wrap:wrap;gap:10px;align-items:center}
h1{font-size:20px;margin:0 12px 0 0}button{font:inherit;padding:5px 11px;border-radius:7px;border:1px solid #bbb;background:#fff;cursor:pointer}
button.p{background:#2a7;color:#fff;border-color:#2a7}#cont{font-weight:600}main{padding:0 18px 40px}
h2{margin:26px 0 6px;font-size:18px}h2 small,h3 small{color:#777;font-weight:400}h3{margin:14px 0 6px;font-size:15px;color:#b5482b}
.g{display:flex;flex-wrap:wrap;gap:6px}.f{width:170px;font-size:11px;color:#555;position:relative;cursor:pointer}
.f img{width:170px;height:170px;object-fit:cover;border-radius:6px;border:4px solid #fff;display:block}
.f.dub img{border-color:#e9a23b}.f.sel img{border-color:#2a7;box-shadow:0 0 0 2px #2a7}.f.sel:after{content:"✓";position:absolute;top:6px;right:8px;
background:#2a7;color:#fff;border-radius:50%;width:24px;height:24px;text-align:center;line-height:24px;font-size:15px}
.f a{position:absolute;bottom:22px;right:6px;background:#fffc;border-radius:5px;padding:0 5px;font-size:12px;text-decoration:none}
#viaggi{background:#fff;border-radius:10px;padding:10px 14px;margin-top:16px;font-size:14px}#viaggi li{margin:2px 0}
.nas{display:none}label{font-size:14px}
</style>
<header><h1 id="tit"></h1>
<label>Foto da stampare: <input id="obi" type="number" min="10" step="10" style="width:70px"></label>
<button class="p" onclick="proponi()">Proponi una scelta</button>
<button onclick="if(confirm('Togliere tutte le foto scelte?')){sel.clear();salva()}">Azzera</button>
<label><input type="checkbox" id="solo" onchange="filtra()"> solo le scelte</label>
<label><input type="checkbox" id="nodub" onchange="filtra()"> nascondi «da controllare»</label>
<span id="cont"></span><button class="p" onclick="esporta()">Esporta la scelta</button></header>
<main><div id="viaggi"></div><div id="corpo"></div></main>
<script>
const D=/*DATI*/null, K="libro-scelta:"+D.nome, sel=new Set(JSON.parse(localStorage[K]||"[]"));
document.title=document.getElementById("tit").textContent="Libro del tempo di "+D.nome;
const obi=document.getElementById("obi");obi.value=localStorage[K+":n"]||100;obi.onchange=()=>{localStorage[K+":n"]=obi.value;conta()};
const anni={};D.voci.forEach(v=>(anni[v.anno]=anni[v.anno]||[]).push(v));
const esc=s=>String(s).replace(/[&<>"']/g,c=>"&#"+c.charCodeAt(0)+";");
let h="";Object.keys(anni).sort().forEach(a=>{const vv=anni[a];
 h+=`<h2 id="${esc(a)}">${esc(a)} <small>(${vv.filter(v=>!v.paesaggio).length} foto · <span class="ca"></span> scelte)</small></h2>`;
 const gr={};vv.forEach(v=>(gr[v.viaggio||""]=gr[v.viaggio||""]||[]).push(v));
 Object.keys(gr).sort().forEach(g=>{if(g)h+=`<h3>✈ ${esc(g)} <small>(${gr[g].length})</small></h3>`;
  h+='<div class="g">'+gr[g].sort((x,y)=>(x.paesaggio?1:0)-(y.paesaggio?1:0)||(!x.certa)-(!y.certa)||y.voto-x.voto).map(v=>
  `<div class="f${v.certa?"":" dub"}" data-r="${esc(v.rel)}"><img loading="lazy" src="${esc(v.rel)}"><a href="${esc(v.rel)}" target="_blank" onclick="event.stopPropagation()">⤢</a>${esc(v.didascalia)}</div>`).join("")+"</div>"})});
document.getElementById("corpo").innerHTML=h;
if(D.viaggi.length)document.getElementById("viaggi").innerHTML="<b>Viaggi e luoghi</b> ("+D.viaggi.length+")"+
 (()=>{const p=[...new Set(D.viaggi.flatMap(v=>v.paesi))];return p.length?" · paesi: "+esc(p.join(", ")):""})()+
 "<ul>"+D.viaggi.map(v=>`<li>${esc(v.dal)}${v.al!==v.dal?" → "+esc(v.al):""} · <b>${esc(v.nome)}</b> · ${v.foto} foto${v.luoghi.length?" · "+esc(v.luoghi.join(", ")):""}</li>`).join("")+"</ul>";
document.querySelectorAll(".f").forEach(f=>f.onclick=()=>{const r=f.dataset.r;sel.has(r)?sel.delete(r):sel.add(r);salva()});
function salva(){localStorage[K]=JSON.stringify([...sel]);document.querySelectorAll(".f").forEach(f=>f.classList.toggle("sel",sel.has(f.dataset.r)));conta();filtra()}
function conta(){document.getElementById("cont").textContent=sel.size+" / "+obi.value+" scelte";
 document.querySelectorAll("h2").forEach(h=>{const a=h.id;h.querySelector(".ca").textContent=(anni[a]||[]).filter(v=>sel.has(v.rel)).length})}
function filtra(){const s=document.getElementById("solo").checked,n=document.getElementById("nodub").checked;
 document.querySelectorAll(".f").forEach(f=>f.classList.toggle("nas",(s&&!f.classList.contains("sel"))||(n&&f.classList.contains("dub"))))}
// proposta: quota per anno in proporzione alle foto (almeno 2), dentro ogni anno le migliori certe,
// per ogni viaggio almeno 2 foto e 1 paesaggio; mai due foto dello stesso giorno se si può evitare
function proponi(){if(sel.size&&!confirm("Sostituire la scelta attuale con una proposta?"))return;sel.clear();
 const N=+obi.value,A=Object.keys(anni),tot=D.voci.filter(v=>!v.paesaggio).length;
 A.forEach(a=>{const vv=anni[a].filter(v=>!v.paesaggio&&v.certa).sort((x,y)=>y.voto-x.voto);
  const q=Math.max(2,Math.round(N*anni[a].filter(v=>!v.paesaggio).length/tot)),giorni=new Set();let n=0;
  const vg={};anni[a].forEach(v=>{if(v.viaggio)(vg[v.viaggio]=vg[v.viaggio]||[]).push(v)});
  Object.values(vg).forEach(l=>{l.filter(v=>!v.paesaggio&&v.certa).sort((x,y)=>y.voto-x.voto).slice(0,2).forEach(v=>{sel.add(v.rel);n++;giorni.add(v.didascalia.slice(0,10))});
   const p=l.find(v=>v.paesaggio);if(p)sel.add(p.rel)});
  for(const v of vv){if(n>=q)break;const g=v.didascalia.slice(0,10);if(!giorni.has(g)){sel.add(v.rel);giorni.add(g);n++}}
  for(const v of vv){if(n>=q)break;if(!sel.has(v.rel)){sel.add(v.rel);n++}}});
 salva()}
function esporta(){const r=D.voci.filter(v=>sel.has(v.rel)).sort((x,y)=>x.didascalia.localeCompare(y.didascalia));
 const csv="file;didascalia;viaggio\n"+r.map(v=>[v.rel,v.didascalia,v.viaggio||""].map(x=>'"'+String(x).replace(/"/g,'""')+'"').join(";")).join("\n");
 const a=document.createElement("a");a.href=URL.createObjectURL(new Blob(["\ufeff"+csv],{type:"text/csv"}));a.download="scelta_stampa.csv";a.click();
 alert("Salvato scelta_stampa.csv nei Download.\nPortalo nella cartella del libro e fai doppio clic su «Prepara la stampa».")}
salva();
</script>"""


def scrivi_prepara_stampa(out: Path):
    """Nella cartella del libro: «Prepara la stampa.cmd» (doppio clic) e lo script che usa, solo librerie standard:
    funziona con qualunque Python, anche se la cartella è stata copiata su un altro disco o PC."""
    import inspect
    sorgente = "import csv, re, shutil, sys\nfrom pathlib import Path\n\n" + inspect.getsource(prepara_stampa) + (
        "\n\nif __name__ == '__main__':\n    r = prepara_stampa(Path(__file__).parent)\n"
        "    input('\\nPremi Invio per chiudere…')\n    sys.exit(r)\n")
    (out / "_prepara_stampa.py").write_text(sorgente, encoding="utf-8")
    (out / "Prepara la stampa.cmd").write_text(
        "@echo off\r\nrem Copia le foto scelte in _sfoglia.html nella cartella «Da stampare», numerate in ordine.\r\n"
        "cd /d \"%~dp0\"\r\nwhere py >nul 2>nul && (py -3 _prepara_stampa.py) || (python _prepara_stampa.py)\r\n",
        encoding="utf-8")


def prepara_stampa(cartella: Path, scelta: Path | None = None):
    """Copia le foto scelte (scelta_stampa.csv) in «Da stampare», numerate in ordine di data: pronte da caricare
    sul sito del fotolibro. Non tocca né sposta le foto del libro."""
    import csv
    import shutil
    cartella = Path(cartella)
    if scelta is None:
        cand = [cartella / "scelta_stampa.csv", Path.home() / "Downloads" / "scelta_stampa.csv"]
        scelta = next((c for c in cand if c.exists()), None)
        if scelta is None:
            print("Non trovo scelta_stampa.csv: usa «Esporta la scelta» nella pagina _sfoglia.html.")
            return 1
    righe = list(csv.DictReader(open(scelta, encoding="utf-8-sig"), delimiter=";"))
    dest = cartella / "Da stampare"
    dest.mkdir(exist_ok=True)
    for n, r in enumerate(righe, 1):
        src = cartella / r["file"]
        if src.exists():
            nome = re.sub(r'[<>:"/\\|?*]', "_", f"{n:03d} - {r['didascalia']}")[:120] + src.suffix.lower()
            shutil.copy2(src, dest / nome)
    print(f"{len(righe)} foto copiate in {dest}")
    return 0


def libro(db_path, persone, uscita, copia=False, verifica=0, modello="", conferme=None, casa=CASA):
    import csv
    import shutil
    import numpy as np
    db = sqlite3.connect(db_path, timeout=300)
    righe, X = _carica(db)
    nome, nato = persone[0]["nome"], persone[0]["nato"]
    date = [data_affidabile(Path(r[2]), r[4], nato) for r in righe]
    for vid, x, y, l, a in db.execute("SELECT id,x,y,l,a FROM volto"):
        celle_box[vid] = (x, y, l, a)
    print(f"{len(righe)} volti (copie escluse)", flush=True)
    stato, punteggi = segui(righe, X, date, persone, conferme=conferme, stime=_stime(db))
    confermati = {v for v in (conferme or {}).get(nome, [])}
    sesso = persone[0].get("sesso")
    if modello:
        cand = [i for i in np.where(stato > 0)[0]]
        stime = stima_ai(db, righe, cand, modello)
        nascita0 = datetime.strptime(nato, "%Y-%m-%d")
        tolti = dubbi = 0
        for i in cand:
            sx, e = stime.get(righe[i][0], ("", None))
            attesa = (datetime.strptime(date[i], "%Y-%m-%d") - nascita0).days / 365.25
            ok = eta_compatibile(attesa, e)
            if sesso and sx in ("M", "F") and sx != sesso and attesa >= 5:
                ok = min(ok, 0 if attesa >= 10 else 1)
            # fratelli dello stesso sesso: se l'età stimata è molto più vicina a quella dell'altro, non è lui
            for pe in persone[1:]:
                if e is not None and pe.get("nato") and pe.get("sesso") == sesso:
                    altra = (datetime.strptime(date[i], "%Y-%m-%d") - datetime.strptime(pe["nato"], "%Y-%m-%d")).days / 365.25
                    if 0 <= altra < 25:
                        vantaggio = abs(e - attesa) - abs(e - altra)
                        ok = min(ok, 0 if vantaggio >= 3 else 1 if vantaggio >= 1.5 else 2)
            if righe[i][0] in confermati:
                ok = 2
            if ok == 0:
                stato[i] = 0
                tolti += 1
            elif ok == 1 and stato[i] == 2:
                stato[i] = 1
                dubbi += 1
        print(f"controllo età e sesso: {tolti} tolte, {dubbi} spostate in «da controllare»", flush=True)
    nascita = datetime.strptime(nato, "%Y-%m-%d")
    out = Path(uscita)
    out.mkdir(parents=True, exist_ok=True)
    # la data di nascita fa da conferma: una foto «prima della nascita» o con EXIF e cartella in disaccordo
    # viene segnalata; se l'EXIF è impossibile ma la cartella è plausibile, vale la cartella
    data_usata, avvisi = {}, {}
    for i in np.where(stato > 0)[0]:
        r = righe[i]
        dc = data_cartella(Path(r[2]))
        d, av = date[i], ""
        if dc and dc[:4] != d[:4]:
            av = f"data foto {d} diversa dalla cartella ({dc[:4] if dc[5:] == '07-01' else dc})"
        if d != r[4]:
            av = f"data foto {r[4]} prima della nascita: uso quella della cartella"
        data_usata[i], avvisi[i] = d, av
    scelti = sorted(data_usata, key=lambda i: data_usata[i])
    viaggio_di, elenco_viaggi = trova_viaggi({righe[i][2]: data_usata[i] for i in scelti}, casa=casa)
    print(f"viaggi: {len(elenco_viaggi)}, con {len(viaggio_di)} foto; paesi: "
          f"{', '.join(sorted({p for v in elenco_viaggi for p in v['paesi']})) or '—'}", flush=True)
    data_mosaico.update(data_usata)
    # foglio di controllo: fino a 12 volti per anno, certi e probabili separati
    for tipo, val in (("certe", 2), ("probabili", 1)):
        per_anno = {}
        for i in scelti:
            if stato[i] == val:
                per_anno.setdefault(righe[i][4][:4], []).append(i)
        campione = [i for anno in sorted(per_anno) for i in per_anno[anno][:: max(1, len(per_anno[anno]) // 12)][:12]]
        mosaico(righe, campione, str(out / f"_controllo_{tipo}.jpg"))
    # voto per scegliere la foto migliore di una serie: volto grande e nitido, riconoscimento sicuro
    def voto(i):
        r = righe[i]
        return (2 if stato[i] == 2 else 1) * min(r[5], r[6]) * min(float(r[7] or 0), 400) ** 0.5 * (1 + float(punteggi[i]))
    capo = serie_simili(righe, X, scelti, voto)
    print(f"serie di scatti quasi uguali: {len(capo)} foto messe in «simili»", flush=True)
    voci = []
    with open(out / "_elenco.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["data", "eta", "sicurezza", "punteggio", "nitidezza_volto", "lato_volto", "voto", "serie_di",
                    "viaggio", "luogo", "paese", "originale", "copia", "avviso"])
        for i in scelti:
            r = righe[i]
            d = datetime.strptime(data_usata[i], "%Y-%m-%d")
            eta = d.year - nascita.year - ((d.month, d.day) < (nascita.month, nascita.day))
            cart = f"{d.year} - {eta} ann{'o' if eta == 1 else 'i'}" if eta >= 1 else f"{d.year} - primo anno"
            vg, luogo, paese = viaggio_di.get(r[2], (None, "", ""))
            if vg:
                cart += os.sep + "Viaggio - " + re.sub(r'[<>:"/\\|?*]', "_", vg["nome"])[:80]
            if stato[i] == 1:
                cart += os.sep + "da controllare"
            if i in capo:
                cart += os.sep + "simili"
            src = Path(r[2])
            orig = re.sub(r"^\d{4}[-_ ]?\d{2}[-_ ]?\d{2}\s*", "", src.parent.name).strip() or src.parent.name
            nome_file = f"{data_usata[i]} - {orig} - {src.stem}.jpg"
            dest = out / cart / re.sub(r'[<>:"/\\|?*]', "_", nome_file)
            if src.suffix.lower() not in (".jpg", ".jpeg", ".raf", ".heic", ".heif"):
                dest = dest.with_suffix(src.suffix.lower())
            w.writerow([data_usata[i], eta, "certa" if stato[i] == 2 else "probabile", f"{punteggi[i]:.3f}",
                        f"{r[7]:.0f}", min(r[5], r[6]), f"{voto(i):.0f}", Path(righe[capo[i]][2]).name if i in capo else "",
                        vg["nome"] if vg else "", luogo, paese, str(src), str(dest), avvisi[i]])
            if eta < 0:
                continue
            if copia and not dest.exists():
                _copia_per_libro(src, dest)
            if i not in capo:
                voci.append({"anno": cart.split(os.sep)[0], "certa": bool(stato[i] == 2), "voto": round(float(voto(i)), 1),
                             "rel": dest.relative_to(out).as_posix(), "viaggio": vg["nome"] if vg else "",
                             "didascalia": f"{data_usata[i]} · {luogo + ', ' + paese if luogo else orig}"})
    # paesaggi dei viaggi: qualche foto senza volti dalle cartelle del viaggio, per raccontare dove si era
    for v in elenco_viaggi:
        specifiche = [c for c in v["cartelle"] if _nome_cartella(Path(c) / "x")]
        if not specifiche:
            continue
        cand = [Path(x) for (x,) in db.execute(
            f"SELECT percorso FROM foto WHERE n_volti = 0 AND data BETWEEN ? AND ? AND "
            f"rtrim(percorso, replace(percorso, '\\', '')) IN ({','.join(['?'] * len(specifiche))}) ORDER BY percorso",
            (v["dal"], v["al"], *[c.rstrip("\\") + "\\" for c in specifiche]))]
        scelte = cand[:: max(1, len(cand) // 6)][:6]
        d0 = datetime.strptime(v["dal"], "%Y-%m-%d")
        eta = d0.year - nascita.year - ((d0.month, d0.day) < (nascita.month, nascita.day))
        cart = (f"{d0.year} - {eta} ann{'o' if eta == 1 else 'i'}" if eta >= 1 else f"{d0.year} - primo anno")
        cart += os.sep + "Viaggio - " + re.sub(r'[<>:"/\\|?*]', "_", v["nome"])[:80] + os.sep + "paesaggi"
        v["paesaggi"] = len(scelte)
        for src in scelte:
            dest = out / cart / re.sub(r'[<>:"/\\|?*]', "_", f"{v['dal']} - {src.stem}.jpg")
            if src.suffix.lower() not in (".jpg", ".jpeg", ".raf", ".heic", ".heif"):
                dest = dest.with_suffix(src.suffix.lower())
            if copia and not dest.exists():
                _copia_per_libro(src, dest)
            voci.append({"anno": cart.split(os.sep)[0], "certa": True, "voto": 0, "viaggio": v["nome"], "paesaggio": True,
                         "rel": dest.relative_to(out).as_posix(), "didascalia": f"{v['dal']} · paesaggio"})
    (out / "_viaggi.json").write_text(json.dumps(elenco_viaggi, ensure_ascii=False, indent=1), encoding="utf-8")
    pagina_sfoglia(out, nome, voci, elenco_viaggi)
    scrivi_prepara_stampa(out)
    print(f"date da verificare: {sum(1 for i in scelti if avvisi[i])} (colonna «avviso» di _elenco.csv)", flush=True)
    if verifica:
        pagina_verifica(righe, [i for i in scelti if stato[i] == 2 and data_usata[i] >= nato], data_usata, nascita,
                        out / "_verifica", verifica, nome)
    print(f"{nome}: {int((stato == 2).sum())} certe, {int((stato == 1).sum())} da controllare, in {out}", flush=True)


# ---------- persone nelle schede: nomi e parentele per la ricerca, le schede e l'XMP ----------
_NOMI_PARENTELA = {   # passi dall'«io»: S su (genitore), G giù (figlio), U unione, F fratelli, A amicizia
    "S": ("padre", "madre"), "G": ("figlio", "figlia"), "U": ("marito", "moglie"), "F": ("fratello", "sorella"),
    "SS": ("nonno", "nonna"), "GG": ("nipote", "nipote"), "SSS": ("bisnonno", "bisnonna"),
    "SF": ("zio", "zia"), "SFU": ("zio", "zia"), "SFG": ("cugino", "cugina"), "FG": ("nipote", "nipote"),
    "US": ("suocero", "suocera"), "UF": ("cognato", "cognata"), "FU": ("cognato", "cognata"),
    "USF": ("zio acquisito", "zia acquisita"), "UFG": ("nipote acquisito", "nipote acquisita"),
    "GU": ("genero", "nuora"), "SU": ("patrigno", "matrigna"), "UG": ("figliastro", "figliastra"),
    "SSF": ("prozio", "prozia"), "SSFG": ("cugino", "cugina"), "SFGG": ("cugino", "cugina"),
    "SSG": ("zio", "zia"), "SSGG": ("cugino", "cugina"), "SSGU": ("zio", "zia"), "SGU": ("cognato", "cognata"),
    "SGG": ("nipote", "nipote"), "SSGGU": ("cugino acquisito", "cugina acquisita"),
    "A": ("amico", "amica"),
}


def parentele(percorso_albero: str, io: str) -> dict:
    """{etichetta: parentela rispetto a «io»}: «figlio», «moglie», «suocera», «cugino»… ("" per l'io stesso).

    I fratelli si riconoscono anche dai genitori in comune (S+G = F). Le parentele senza un nome semplice diventano
    «parente», le amicizie dei familiari «amico di famiglia»."""
    al = json.loads(Path(percorso_albero).read_text(encoding="utf-8"))
    per_id = {p["id"]: p for p in al["persone"]}
    if io not in per_id:
        raise SystemExit(f"--io {io!r} non è nell'albero (id disponibili: {', '.join(per_id)})")
    archi = {i: [] for i in per_id}
    for l in al["legami"]:
        if l["tipo"] == "genitore":
            g, f = l.get("genitore"), l.get("figlio")
            if g in archi and f in archi:
                archi[f].append((g, "S")); archi[g].append((f, "G"))
        else:
            a, b = l.get("a"), l.get("b")
            passo = {"unione": "U", "fratelli": "F", "amicizia": "A"}.get(l["tipo"])
            if passo and a in archi and b in archi:
                archi[a].append((b, passo)); archi[b].append((a, passo))
    cammino, prima, coda = {io: ""}, {io: None}, [io]
    while coda:                                  # il cammino più corto; a pari lunghezza vale il primo trovato
        x = coda.pop(0)
        for y, passo in archi[x]:
            if y not in cammino:
                cammino[y], prima[y] = cammino[x] + passo, x
                coda.append(y)

    def nome_di(c, f):
        c = "F" + c[2:] if c.startswith("SG") else c          # figlio dei miei genitori = fratello
        return _NOMI_PARENTELA[c][f] if c in _NOMI_PARENTELA else ""

    out = {}
    for i, p in per_id.items():
        c = cammino.get(i)
        if c is None:
            continue
        f = 1 if p.get("sesso") == "F" else 0
        if c == "":
            out[p["etichetta"]] = ""
        elif nome_di(c, f):
            out[p["etichetta"]] = nome_di(c, f)
        elif c.endswith("A"):                                  # amico di un familiare: «amico di Paolo»
            out[p["etichetta"]] = ("amica di " if f else "amico di ") + per_id[prima[i]]["etichetta"]
        elif c.startswith("U") and nome_di(c[1:], f):          # parenti del coniuge: «nonno di Anna»
            coniuge = next(y for y, passo in archi[io] if passo == "U" and cammino.get(y) == "U")
            out[p["etichetta"]] = nome_di(c[1:], f) + " di " + per_id[coniuge]["etichetta"]
        else:
            out[p["etichetta"]] = "parente"
    return out


def _eta_testo(data: str, nato: str | None, preciso: bool = True) -> str:
    """Età alla data della foto: «9 anni», «11 mesi», «neonato»; con la sola data di nascita approssimata «circa 9 anni»."""
    if not nato or not data:
        return ""
    if not preciso:
        try:
            anni = int(data[:4]) - int(nato[:4])
        except ValueError:
            return ""
        return f"circa {anni} ann{'o' if anni == 1 else 'i'}" if anni >= 1 else ""
    try:
        d, n = datetime.strptime(data[:10], "%Y-%m-%d"), datetime.strptime(nato, "%Y-%m-%d")
    except ValueError:
        return ""
    anni = d.year - n.year - ((d.month, d.day) < (n.month, n.day))
    if anni < 0:
        return ""
    if anni == 0:
        mesi = (d.year - n.year) * 12 + d.month - n.month - (d.day < n.day)
        return "neonato" if mesi < 1 else f"{mesi} mes{'e' if mesi == 1 else 'i'}"
    return f"{anni} ann{'o' if anni == 1 else 'i'}"


def riga_persone(voci) -> str:
    """voci: [(nome, parentela, età, probabile)] → «Marco Rossi (figlio, 9 anni); Paolo (figlio, 13 anni, probabile)»."""
    pezzi = []
    for nome, par, eta, prob in sorted(voci, key=lambda v: (v[3], v[0])):
        det = [x for x in (par, eta, "probabile" if prob else "") if x]
        pezzi.append(nome + (f" ({', '.join(det)})" if det else ""))
    return "; ".join(pezzi)


ETICHETTA_PIEDE = "Persone riconosciute"


def metti_persone_in_scheda(txt: Path, riga: str) -> bool:
    """Scrive (o toglie, se riga è vuota) «Persone riconosciute: …» nel piè di pagina della scheda. True se cambiata.
    Nel piè di pagina le versioni precedenti di Labellula la ignorano senza danni. Passa dal blocco della scheda
    (scrittura.py): processore e scheda video possono scrivere la stessa scheda nello stesso momento."""
    from .scrittura import aggiorna_scheda
    if not txt.exists():
        raise FileNotFoundError(txt)
    return aggiorna_scheda(txt, piede=[f"{ETICHETTA_PIEDE}: {riga}"] if riga else [],
                           chiavi_piede=frozenset({ETICHETTA_PIEDE}))


def persone_nelle_schede(db_path, albero, per, io, radici, conferme=None, cartella_txt="_txt", prova=False,
                         avanzamento=print):
    """Riconosce tutta la famiglia dell'albero in tutte le foto analizzate e lo rende utile:
    - tabella «riconosciuto» in volti.sqlite (volto, persona, certa/probabile);
    - registro delle identità (labellula_identita.json) in ogni radice: l'indice lo usa per la ricerca per nome
      e per parentela («Marco», «moglie», «cugina»…);
    - riga «Persone riconosciute: …» nel piè di pagina di ogni scheda, con parentela ed età: va anche nell'XMP
      (IPTC «Persona ritratta»), così i nomi seguono la foto in Lightroom, digiKam, Foto…
    Si può rilanciare quando si vuole: rifà tutto da capo, tiene conto delle nuove conferme e toglie i nomi tolti."""
    from collections import defaultdict
    import numpy as np
    from .ids import id_foto as _id_foto, id_volto
    from .registro import Registro, carica, salva, NOME_FILE
    db = sqlite3.connect(db_path, timeout=300)
    al = json.loads(Path(albero).read_text(encoding="utf-8"))
    io = io or al.get("io")
    persone = persone_da_albero(albero, per or io or "")
    parentela = parentele(albero, io) if io else {}
    nati = {pe["nome"]: pe.get("nato") for pe in persone}
    precisi = {p["etichetta"]: not p.get("nato_incerto") for p in al["persone"]}
    righe, X = _carica(db)
    date = [data_affidabile(Path(r[2]), r[4], None) for r in righe]
    avanzamento(f"{len(righe)} volti (copie escluse), {len(persone)} persone dell'albero")
    if persone and len(righe):
        stato, punteggi = segui(righe, X, date, persone, conferme=conferme, tutti=True, stime=_stime(db),
                                avanzamento=avanzamento)
    else:
        stato = np.zeros((0, len(righe)), np.int8)
        punteggi = np.zeros((0, len(righe)), np.float32)
    # una foto copiata in più posti (Amazon e 8 TB) ha la stessa «chiave»: il nome va su tutte le copie
    copie = defaultdict(list)
    for fid, perc, chiave, data in db.execute("SELECT id, percorso, chiave, data FROM foto WHERE n_volti > 0"):
        copie[chiave].append((perc, data))
    n_volto = dict(db.execute("SELECT id, n FROM volto"))
    trovati = []      # (percorso, n volto, persona, sicurezza, punteggio, data)
    for q, pe in enumerate(persone):
        for i in np.nonzero(stato[q])[0]:
            r = righe[i]
            for perc, data in copie.get(r[3], [(r[2], r[4])]):
                trovati.append((perc, n_volto[r[0]], pe["nome"], int(stato[q, i]), float(punteggi[q, i]), data))
    conta = defaultdict(lambda: [0, 0])
    for t in trovati:
        conta[t[2]][0 if t[3] == 2 else 1] += 1
    avanzamento("riconosciuti (certi + probabili, copie comprese): " + (", ".join(
        f"{n} {c[0]}+{c[1]}" for n, c in sorted(conta.items(), key=lambda x: -sum(x[1]))) or "nessuno"))
    if prova:
        return {"trovati": len(trovati), "radici": [],
                "per_persona": {n: {"certi": c[0], "probabili": c[1]} for n, c in conta.items()}}
    db.execute("DROP TABLE IF EXISTS riconosciuto")
    db.execute("CREATE TABLE riconosciuto (percorso TEXT, n INTEGER, persona TEXT, sicurezza INTEGER, punteggio REAL, "
               "data TEXT, quando TEXT)")
    adesso = time.strftime("%Y-%m-%d %H:%M:%S")
    db.executemany("INSERT INTO riconosciuto VALUES (?,?,?,?,?,?,?)", [t + (adesso,) for t in trovati])
    db.commit()
    info = {pe["nome"]: {"parentela": parentela.get(pe["nome"], ""), "nato": pe.get("nato")} for pe in persone}
    esiti = []
    for radice in map(Path, radici):
        per_foto = defaultdict(list)
        reg_nuovo = Registro(origine="labellula.volti persone", note={"io": io, "persone": info, "probabili": []})
        for perc, n, nome, sic, _, data in trovati:
            try:
                fid = _id_foto(radice, perc)
            except ValueError:
                continue
            vid = id_volto(radice, perc, n)
            reg_nuovo.assegnati[vid] = nome
            if sic == 1:
                reg_nuovo.note["probabili"].append(vid)
            per_foto[perc].append((nome, parentela.get(nome, ""), _eta_testo(data, nati.get(nome), precisi.get(nome, True)),
                                   sic == 1))
        file_reg = radice / NOME_FILE
        if file_reg.exists():                                   # tiene le assegnazioni fatte a mano e gli ignorati
            vecchio = carica(file_reg)
            reg_nuovo.ignorati = vecchio.ignorati
            for vid, nome in vecchio.assegnati.items():
                if vecchio.origine != reg_nuovo.origine and vid not in reg_nuovo.assegnati:
                    reg_nuovo.assegnati[vid] = nome
        salva(reg_nuovo, file_reg)
        # schede: si aggiorna la riga dove serve e si toglie dove non c'è più nessuno
        cambiate = senza = 0
        gia = set()
        for perc, voci in per_foto.items():
            p = Path(perc)
            txt = p.parent / cartella_txt / (p.stem + ".txt")
            gia.add(str(txt).lower())
            if not txt.exists():
                senza += 1
                continue
            uniche = {v[0]: v for v in sorted(voci, key=lambda v: v[3], reverse=True)}   # certa prima di probabile
            cambiate += metti_persone_in_scheda(txt, riga_persone(uniche.values()))
        tolte = 0
        for txt in radice.rglob(f"{cartella_txt}/*.txt"):
            if str(txt).lower() in gia:
                continue
            with open(txt, encoding="utf-8", errors="replace") as f:
                if f"\n{ETICHETTA_PIEDE}:" not in f.read():
                    continue
            tolte += metti_persone_in_scheda(txt, "")
        avanzamento(f"{radice}: {len(reg_nuovo.assegnati)} volti con nome in {len(per_foto)} foto; schede aggiornate "
                    f"{cambiate}, foto ancora senza scheda {senza}, nomi tolti da {tolte} schede")
        esiti.append({"radice": str(radice), "volti": len(reg_nuovo.assegnati), "foto": len(per_foto),
                      "schede_aggiornate": cambiate, "senza_scheda": senza, "nomi_tolti": tolte})
    return {"trovati": len(trovati), "radici": esiti,
            "per_persona": {n: {"certi": c[0], "probabili": c[1]} for n, c in conta.items()}}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m labellula.volti")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analizza", help="trova i volti e ne salva le impronte")
    a.add_argument("radici", nargs="+")
    a.add_argument("--db", required=True)
    a.add_argument("--escludi", action="append", default=[], help="parte del nome di cartelle da saltare")
    a.add_argument("--processi", type=int, default=max(1, (os.cpu_count() or 4) // 2))
    a.add_argument("--registro", default="")
    b = sub.add_parser("libro", help="Libro del tempo: le foto di una persona, anno per anno")
    b.add_argument("--db", required=True)
    b.add_argument("--albero", default="", help="albero.json della famiglia: sostituisce le --persona")
    b.add_argument("--per", default="", help="id della persona del libro nell'albero")
    b.add_argument("--persona", action="append", default=[],
                   help="«Nome Cognome|parola delle cartelle|AAAA-MM-GG di nascita»; la prima è quella del libro, "
                        "le altre (fratelli, genitori) servono a non confonderla con loro")
    b.add_argument("--uscita", required=True)
    b.add_argument("--copia", action="store_true", help="copia davvero le foto (senza: solo elenco e fogli di controllo)")
    b.add_argument("--modello", default="", help="modello d'immagine Ollama per il controllo di età e sesso, es. qwen3-vl:8b-instruct")
    b.add_argument("--conferme", default="", help="file JSON {persona: [id volto, …]} con i volti confermati a mano")
    b.add_argument("--verifica", type=int, default=0, help="pagina con N foto numerate da far confermare")
    b.add_argument("--registro", default="")
    b.add_argument("--casa", default="", help="«lat,lon» di casa: le foto lontane (oltre 60 km) sono viaggi")
    c = sub.add_parser("campioni", help="volti da far marcare (persone note e volti ricorrenti senza nome)")
    c.add_argument("--db", required=True)
    c.add_argument("--persona", action="append", required=True)
    c.add_argument("--conferme", default="")
    c.add_argument("--uscita", required=True)
    c.add_argument("--per-persona", type=int, default=10)
    g = sub.add_parser("parenti", help="Cerca parente: volti ricorrenti che non sono di nessuna persona nota")
    g.add_argument("--db", required=True)
    g.add_argument("--persona", action="append", default=[])
    g.add_argument("--albero", default="")
    g.add_argument("--visti", default="", help="gruppi.json di un giro precedente: quei volti non si ripropongono")
    g.add_argument("--conferme", default="")
    g.add_argument("--uscita", required=True)
    f = sub.add_parser("rafforza", help="volti incerti con una previsione da confermare o smentire")
    f.add_argument("--db", required=True)
    f.add_argument("--albero", required=True)
    f.add_argument("--conferme", default="")
    f.add_argument("--uscita", required=True)
    t = sub.add_parser("stampa", help="copia le foto scelte in _sfoglia.html nella cartella «Da stampare»")
    t.add_argument("cartella", help="la cartella del Libro del tempo")
    t.add_argument("--scelta", default="", help="scelta_stampa.csv (di solito nei Download)")
    h = sub.add_parser("persone", help="nomi e parentele di tutta la famiglia nelle schede, nel registro e nella ricerca")
    h.add_argument("--db", required=True)
    h.add_argument("--albero", required=True)
    h.add_argument("--per", default="", help="id della persona con più foto (fa da riferimento; predefinito: l'io)")
    h.add_argument("--io", default="", help="id dell'albero rispetto a cui si scrive la parentela (predefinito: «io» dell'albero)")
    h.add_argument("--conferme", default="")
    h.add_argument("--radice", action="append", required=True, help="radice dell'archivio (anche più volte)")
    h.add_argument("--cartella-txt", default="_txt")
    h.add_argument("--prova", action="store_true", help="solo i conteggi: non scrive niente")
    h.add_argument("--registro", default="")
    e = sub.add_parser("stima", help="età e sesso apparenti di tutti i volti grandi (modello d'immagine locale)")
    e.add_argument("--db", required=True)
    e.add_argument("--modello", required=True)
    e.add_argument("--lato-min", type=int, default=60)
    e.add_argument("--gpu-max", type=float, default=80)
    e.add_argument("--registro", default="")
    args = ap.parse_args(argv)
    if args.cmd == "stampa":
        return prepara_stampa(Path(args.cartella), Path(args.scelta) if args.scelta else None)
    if args.cmd == "rafforza":
        conf = json.loads(Path(args.conferme).read_text(encoding="utf-8")) if args.conferme else None
        return rafforza(args.db, persone_da_albero(args.albero, "matteo"), args.albero, args.uscita, conf)
    if args.cmd == "stima":
        if args.registro:
            sys.stdout = sys.stderr = open(args.registro, "a", encoding="utf-8", buffering=1)
        db = sqlite3.connect(args.db, timeout=300)
        righe, _ = _carica(db)
        for vid, x, y, l, a in db.execute("SELECT id,x,y,l,a FROM volto"):
            celle_box[vid] = (x, y, l, a)
        grandi = [i for i, r in enumerate(righe) if min(r[5], r[6]) >= args.lato_min]
        stima_ai(db, righe, grandi, args.modello, gpu_max=args.gpu_max)
        return print("fine stima", flush=True)
    if args.cmd in ("campioni", "parenti") and args.cmd == "parenti":
        persone = []
        for v in args.persona:
            nome, parola, nato, sx = (v.split("|") + ["", "", ""])[:4]
            persone.append({"nome": nome, "parola": (parola or nome.split()[0]).lower(), "nato": nato or None,
                            "sesso": sx.upper()[:1] or None, "escludi": None})
        conf = json.loads(Path(args.conferme).read_text(encoding="utf-8")) if args.conferme else None
        visti = []
        if args.visti:
            for x in json.loads(Path(args.visti).read_text(encoding="utf-8")):
                visti += x["membri"]
        if args.albero:
            persone = persone_da_albero(args.albero, "matteo")
        return parenti(args.db, persone, args.uscita, conf, gia_visti=visti)
    if args.cmd == "campioni":
        persone = []
        for v in args.persona:
            nome, parola, nato, sx = (v.split("|") + ["", "", ""])[:4]
            persone.append({"nome": nome, "parola": (parola or nome.split()[0]).lower(), "nato": nato or None,
                            "sesso": sx.upper()[:1] or None})
        for pe in persone[1:]:
            pe["escludi"] = persone[0]["parola"]
        conf = json.loads(Path(args.conferme).read_text(encoding="utf-8")) if args.conferme else None
        return campioni(args.db, persone, args.uscita, conf, args.per_persona)
    if args.cmd == "libro":
        if args.registro:
            sys.stdout = sys.stderr = open(args.registro, "a", encoding="utf-8", buffering=1)
        persone = []
        for v in args.persona:
            nome, parola, nato, sx = (v.split("|") + ["", "", ""])[:4]
            persone.append({"nome": nome, "parola": (parola or nome.split()[0]).lower(), "nato": nato or None,
                            "sesso": sx.upper()[:1] or None})
        for pe in persone[1:]:      # i semi degli altri non vengono dalle cartelle della persona del libro
            pe["escludi"] = persone[0]["parola"]
        if args.albero:
            persone = persone_da_albero(args.albero, args.per)
        return libro(args.db, persone, args.uscita, args.copia, args.verifica, args.modello,
                     json.loads(Path(args.conferme).read_text(encoding="utf-8")) if args.conferme else None,
                     casa=tuple(float(x) for x in args.casa.split(",")) if args.casa else CASA)
    if args.registro:
        sys.stdout = sys.stderr = open(args.registro, "a", encoding="utf-8", buffering=1)
    if args.cmd == "persone":
        conf = json.loads(Path(args.conferme).read_text(encoding="utf-8")) if args.conferme else None
        persone_nelle_schede(args.db, args.albero, args.per, args.io, args.radice, conf, args.cartella_txt, args.prova)
        return
    if args.cmd == "analizza":
        analizza(args.radici, args.db, args.escludi, args.processi)


if __name__ == "__main__":
    main()
