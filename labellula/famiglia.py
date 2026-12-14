"""Famiglia: l'albero genealogico costruito con domande guidate, i nomi dati ai volti e le schede aggiornate.

È il motore della sezione «Famiglia» della finestra di Labellula (web/famiglia.html). Tutto resta sul PC, nella
cartella dei volti (config `volti.cartella_db`, altrimenti `<dati>/volti`):

    volti.sqlite     i volti trovati nelle foto, con l'impronta per riconoscerli (labellula.volti analizza)
    albero.json      le persone e i legami (formato «labellula-albero»), con «io»: chi usa Labellula
    conferme.json    {nome della persona: [id dei volti confermati]}; «Altro» = volti di estranei
    ritagli/         i ritagli dei volti mostrati nella pagina (si possono cancellare: si rifanno)

Il flusso della pagina:
1. le persone: domande una alla volta (tu, coniuge, figli, genitori, fratelli, nonni, altri) → albero.json;
2. «Chi è?»: gruppi di volti che ricorrono nelle foto e non hanno ancora un nome → conferme;
3. «Controlla»: i volti su cui il riconoscimento è incerto, con una previsione da confermare o correggere;
4. «Aggiorna le schede»: nomi e parentele nel registro, nelle schede e nella ricerca (labellula.volti persone).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import threading
import time
import unicodedata
from datetime import datetime
from pathlib import Path

FORMATO_ALBERO = "labellula-albero"
TIPI_LEGAME = ("genitore", "unione", "fratelli", "amicizia")
ESTRANEI = "Altro"                    # nelle conferme: volti di persone che non fanno parte della famiglia
DOMANDE = ("io", "coniuge", "figli", "genitori", "genitori_coniuge", "fratelli", "fratelli_coniuge", "nonni", "altri")
SOGLIA_ALLARGA = 0.62                 # «Chi è?»: oltre ai volti mostrati si confermano i membri del gruppo così simili


def albero_vuoto() -> dict:
    return {"formato": FORMATO_ALBERO, "versione": 1, "io": None, "persone": [], "legami": [], "domande": {}}


def _slug(testo: str) -> str:
    t = unicodedata.normalize("NFKD", testo).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_") or "persona"


def normalizza_nascita(valore) -> tuple[str | None, bool]:
    """«1974» → («1974-01-01», incerto); «04/05/1974» o «1974-05-04» → («1974-05-04», preciso); vuoto → (None, False).
    Con il solo anno il riconoscimento accetta le foto da gennaio di quell'anno e l'età si scrive «circa»."""
    s = str(valore or "").strip()
    if not s:
        return None, False
    m = re.fullmatch(r"(\d{4})", s)
    if m:
        anno = int(m.group(1))
        if not 1850 <= anno <= datetime.now().year:
            raise ValueError(f"anno di nascita non valido: {s}")
        return f"{anno}-01-01", True
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            d = datetime.strptime(s, fmt)
        except ValueError:
            continue
        if not 1850 <= d.year <= datetime.now().year:
            raise ValueError(f"data di nascita non valida: {s}")
        return d.strftime("%Y-%m-%d"), False
    m = re.fullmatch(r"(\d{1,2})[/.-](\d{4})", s)                      # «08/1982»: mese e anno
    if m and 1 <= int(m.group(1)) <= 12:
        return f"{m.group(2)}-{int(m.group(1)):02d}-01", True
    raise ValueError(f"data di nascita non riconosciuta: «{s}» (scrivi l'anno, per esempio 1974, o la data 04/05/1974)")


def normalizza_albero(nuovo: dict, vecchio: dict | None = None) -> tuple[dict, dict]:
    """Controlla e completa l'albero mandato dalla pagina. Restituisce (albero, rinomine {vecchio nome: nuovo}).

    - ogni persona ha un id unico (dal nome, se manca), un'etichetta (il nome con cui compare nelle schede),
      la «parola» da cercare nei nomi delle cartelle (il nome di battesimo) e la nascita normalizzata;
    - i legami devono collegare persone esistenti, senza doppioni né legami di una persona con sé stessa;
    - se un'etichetta cambia, le conferme della persona vanno spostate sul nome nuovo (rinomine)."""
    if not isinstance(nuovo, dict) or not isinstance(nuovo.get("persone"), list):
        raise ValueError("albero non valido")
    vecchie = {p["id"]: p for p in (vecchio or {}).get("persone", [])}
    persone, ids, etichette = [], set(), set()
    for p in nuovo["persone"]:
        if not isinstance(p, dict):
            raise ValueError("persona non valida")
        nome = str(p.get("nome") or "").strip()
        cognome = str(p.get("cognome") or "").strip()
        etichetta = str(p.get("etichetta") or "").strip() or " ".join(x for x in (nome, cognome) if x)
        if not etichetta:
            raise ValueError("ogni persona deve avere almeno un nome")
        if len(etichetta) > 80 or any(c in etichetta for c in ";|\n\r"):
            raise ValueError(f"nome non valido: «{etichetta[:40]}» (niente ; | e a capo)")
        if etichetta.lower() == ESTRANEI.lower():
            raise ValueError(f"«{ESTRANEI}» è riservato ai volti di estranei: scegli un altro nome")
        if etichetta.lower() in etichette:
            raise ValueError(f"due persone con lo stesso nome «{etichetta}»: aggiungi il cognome o un soprannome")
        etichette.add(etichetta.lower())
        pid = str(p.get("id") or "").strip() or _slug(etichetta)
        base, k = pid, 2
        while pid in ids:
            pid, k = f"{base}_{k}", k + 1
        ids.add(pid)
        sesso = str(p.get("sesso") or "").upper()[:1]
        if sesso not in ("M", "F", ""):
            raise ValueError(f"sesso non valido per {etichetta}")
        if "nato" in p and p.get("nato_testo") is None:
            nato, incerto = (p.get("nato") or None), bool(p.get("nato_incerto"))
            if nato:
                normalizza_nascita(nato)                    # solo controllo
        else:
            nato, incerto = normalizza_nascita(p.get("nato_testo"))
        parola = str(p.get("parola") or "").strip().lower() or (nome or etichetta).split()[0].lower()
        q = {"id": pid, "nome": nome or etichetta.split()[0], "cognome": cognome, "etichetta": etichetta,
             "sesso": sesso or None, "nato": nato, "nato_incerto": incerto, "parola": parola,
             "note": str(p.get("note") or "").strip()[:300]}
        for k_extra in ("vivo", "morto", "fonte"):
            if p.get(k_extra) not in (None, ""):
                q[k_extra] = p[k_extra]
        persone.append(q)
    legami, visti = [], set()
    for l in nuovo.get("legami") or []:
        t = l.get("tipo")
        if t not in TIPI_LEGAME:
            raise ValueError(f"legame non valido: {t}")
        a, b = (l.get("genitore"), l.get("figlio")) if t == "genitore" else (l.get("a"), l.get("b"))
        if a not in ids or b not in ids:
            continue                                         # persona tolta: via anche i suoi legami
        if a == b:
            raise ValueError("una persona non può essere legata a sé stessa")
        chiave = (t, a, b) if t == "genitore" else (t, *sorted((a, b)))
        if chiave in visti:
            continue
        visti.add(chiave)
        legami.append({"tipo": t, "genitore": a, "figlio": b} if t == "genitore" else {"tipo": t, "a": a, "b": b})
    # nessuno può essere genitore e figlio della stessa persona
    coppie = {(l["genitore"], l["figlio"]) for l in legami if l["tipo"] == "genitore"}
    if any((f, g) in coppie for g, f in coppie):
        raise ValueError("una persona risulta insieme genitore e figlio di un'altra: controlla i legami")
    io = nuovo.get("io") if nuovo.get("io") in ids else None
    domande = {k: v for k, v in (nuovo.get("domande") or {}).items() if k in DOMANDE and v in ("fatto", "no")}
    rinomine = {vecchie[p["id"]]["etichetta"]: p["etichetta"] for p in persone
                if p["id"] in vecchie and vecchie[p["id"]].get("etichetta") not in (None, p["etichetta"])}
    return {"formato": FORMATO_ALBERO, "versione": 1, "io": io, "persone": persone, "legami": legami,
            "domande": domande}, rinomine


def _scrivi_json(percorso: Path, dati, copie: int = 10) -> None:
    """Scrittura atomica, con una copia di sicurezza datata delle ultime `copie` versioni."""
    if percorso.exists():
        shutil.copy2(percorso, percorso.with_name(f"{percorso.stem}.bak-{datetime.now():%Y%m%d-%H%M%S-%f}{percorso.suffix}"))
        vecchie = sorted(percorso.parent.glob(f"{percorso.stem}.bak-*{percorso.suffix}"))
        for v in vecchie[:-copie]:
            v.unlink(missing_ok=True)
    tmp = percorso.with_name(percorso.name + ".tmp")
    tmp.write_text(json.dumps(dati, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(percorso)


class Famiglia:
    def __init__(self, cartella: Path, radice: Path, cartella_txt: str = "_txt", escludi=(), al_termine=None):
        """`cartella`: dove stanno volti.sqlite, albero.json e conferme.json. `radice`: l'archivio delle foto.
        `al_termine()` viene chiamata dopo «Aggiorna le schede» (per aggiornare la ricerca)."""
        self.cartella = Path(cartella)
        self.radice = Path(radice)
        self.cartella_txt = cartella_txt
        self.escludi = list(escludi)
        self.al_termine = al_termine
        self.f_albero = self.cartella / "albero.json"
        self.f_conferme = self.cartella / "conferme.json"
        self.f_db = self.cartella / "volti.sqlite"
        self._lock = threading.RLock()
        self._dati = None               # (firma del db, righe, X, date)
        self._seg = None                # (firma, stato, punteggi, persone)
        self._lavoro: dict = {"attivo": False}
        self._stop = threading.Event()

    # ------------------------------------------------------------------ albero e conferme
    def albero(self) -> dict:
        try:
            d = json.loads(self.f_albero.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return albero_vuoto()
        if d.get("formato") != FORMATO_ALBERO:
            raise ValueError(f"{self.f_albero} non è un albero di Labellula")
        d.setdefault("io", None)
        d.setdefault("domande", {})
        for p in d.get("persone", []):
            p.setdefault("etichetta", " ".join(x for x in (p.get("nome"), p.get("cognome")) if x))
        return d

    def salva_albero(self, nuovo: dict) -> dict:
        with self._lock:
            vecchio = self.albero()
            albero, rinomine = normalizza_albero(nuovo, vecchio)
            self.cartella.mkdir(parents=True, exist_ok=True)
            conf = self.conferme()
            presenti = {p["etichetta"] for p in albero["persone"]}
            cambiate = False
            for v, n in rinomine.items():
                if v in conf:
                    conf[n] = sorted(set(conf.get(n, [])) | set(conf.pop(v)))
                    cambiate = True
            # persona tolta dall'albero: i suoi volti non sono più confermati (né di altri)
            for nome in [n for n in conf if n != ESTRANEI and n not in presenti]:
                conf.pop(nome)
                cambiate = True
            _scrivi_json(self.f_albero, albero)
            if cambiate:
                _scrivi_json(self.f_conferme, conf)
            self._seg = None
            return albero

    def conferme(self) -> dict:
        try:
            return {k: [int(x) for x in v] for k, v in json.loads(self.f_conferme.read_text(encoding="utf-8")).items()}
        except FileNotFoundError:
            return {}

    def conferma(self, volti, persona: str) -> dict:
        """I volti sono di `persona` (una persona dell'albero, o «Altro» = estraneo); persona vuota = togli il nome."""
        volti = {int(v) for v in volti}
        if not volti:
            raise ValueError("nessun volto")
        with self._lock:
            if persona and persona != ESTRANEI and persona not in {p["etichetta"] for p in self.albero()["persone"]}:
                raise ValueError(f"«{persona}» non è nell'albero")
            conf = self.conferme()
            for nome in list(conf):
                conf[nome] = [v for v in conf[nome] if v not in volti]
                if not conf[nome]:
                    conf.pop(nome)
            if persona:
                conf[persona] = sorted(set(conf.get(persona, [])) | volti)
            self.cartella.mkdir(parents=True, exist_ok=True)
            _scrivi_json(self.f_conferme, conf, copie=20)
            self._seg = None
            return {n: len(v) for n, v in conf.items()}

    def conferma_gruppo(self, membri, accettati, esclusi, persona: str) -> dict:
        """«Chi è?»: conferma i volti mostrati e accettati, più i membri del gruppo molto simili alla loro media
        e lontani dai volti esclusi (quelli che nella pagina sono stati segnati come «non è lui»)."""
        import numpy as np
        accettati = [int(v) for v in accettati]
        esclusi = [int(v) for v in esclusi]
        if not accettati:
            raise ValueError("nessun volto accettato")
        scelti = set(accettati)
        if persona:
            righe, X, _ = self._carica()
            pos = {r[0]: i for i, r in enumerate(righe)}
            a = [pos[v] for v in accettati if v in pos]
            e = [pos[v] for v in esclusi if v in pos]
            m = [pos[int(v)] for v in membri if int(v) in pos]
            if a and m:
                centro = X[a].mean(axis=0)
                centro /= np.linalg.norm(centro) + 1e-9
                ok = X[m] @ centro >= SOGLIA_ALLARGA
                if e:
                    ok &= (X[m] @ X[e].T).max(axis=1) < 0.5
                scelti |= {righe[m[k]][0] for k in np.where(ok)[0]}
        conteggi = self.conferma(scelti, persona)
        if esclusi:
            # i volti esclusi non sono di questa persona: se erano confermati a lei, il nome si toglie
            conf = self.conferme()
            if persona in conf and set(conf[persona]) & set(esclusi):
                self.conferma([v for v in esclusi if v in set(conf[persona])], "")
        return {"confermati": len(scelti), "conteggi": conteggi}

    # ------------------------------------------------------------------ volti
    def _firma_db(self):
        try:
            st = self.f_db.stat()
            return (st.st_mtime_ns, st.st_size)
        except FileNotFoundError:
            return None

    def _carica(self):
        """righe, impronte normalizzate e date dei volti (copie escluse), tenuti in memoria finché il db non cambia."""
        from .volti import _carica, data_affidabile
        firma = self._firma_db()
        if firma is None:
            raise FileNotFoundError("I volti non sono ancora stati cercati nelle foto: avvia «Cerca i volti».")
        with self._lock:
            if self._dati and self._dati[0] == firma:
                return self._dati[1:]
            db = sqlite3.connect(f"file:{self.f_db.as_posix()}?mode=ro", uri=True, timeout=60)
            try:
                righe, X = _carica(db)
            finally:
                db.close()
            date = [data_affidabile(Path(r[2]), r[4], None) for r in righe]
            self._dati = (firma, righe, X, date)
            return righe, X, date

    def volti_confermati(self, persona: str, n: int = 120) -> dict:
        """I volti confermati di una persona (o di «Altro»), per rivederli e togliere quelli sbagliati.
        Prima i più recenti, con data e cartella."""
        vv = self.conferme().get(persona, [])
        scelti = sorted(vv, reverse=True)[:n]
        info = self._info_volti(scelti) if self._firma_db() is not None else {}
        return {"persona": persona, "totale": len(vv),
                "volti": [{"volto": v, "data": info.get(v, ("", ""))[0], "cartella": info.get(v, ("", ""))[1]}
                          for v in scelti]}

    def volto_jpg(self, volto_id: int, primo_piano: bool = False) -> bytes:
        """Il ritaglio del volto con un po' di contorno e un riquadro verde: per riconoscerlo a colpo d'occhio.
        primo_piano: solo il viso, senza riquadro (le foto tonde delle persone nell'albero)."""
        from . import volti as V
        volto_id = int(volto_id)
        cache = self.cartella / "ritagli" / f"{volto_id}{'-p' if primo_piano else ''}.jpg"
        if cache.exists():
            return cache.read_bytes()
        db = sqlite3.connect(f"file:{self.f_db.as_posix()}?mode=ro", uri=True, timeout=60)
        try:
            r = db.execute("SELECT v.id, v.foto_id, f.percorso, v.x, v.y, v.l, v.a FROM volto v JOIN foto f ON f.id = v.foto_id "
                           "WHERE v.id = ?", (volto_id,)).fetchone()
        finally:
            db.close()
        if not r:
            raise FileNotFoundError("volto non trovato")
        V.celle_box[r[0]] = tuple(r[3:7])
        dati = V._ritaglio_testa((r[0], r[1], r[2]), margine=0.3 if primo_piano else 1.0, riquadro=not primo_piano)
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(dati)
        return dati

    def _info_volti(self, ids) -> dict:
        """{id volto: (data, nome della cartella)} per le didascalie."""
        if not ids:
            return {}
        db = sqlite3.connect(f"file:{self.f_db.as_posix()}?mode=ro", uri=True, timeout=60)
        try:
            out = {}
            ids = list(ids)
            for a in range(0, len(ids), 500):
                parte = ids[a:a + 500]
                for vid, perc, data in db.execute(
                        f"SELECT v.id, f.percorso, f.data FROM volto v JOIN foto f ON f.id = v.foto_id "
                        f"WHERE v.id IN ({','.join('?' * len(parte))})", parte):
                    out[vid] = (data or "", Path(perc).parent.name)
            return out
        finally:
            db.close()

    def gruppi(self, n: int = 12, saltati=(), lato_min: int = 70, min_volti: int = 6, per_gruppo: int = 8) -> list[dict]:
        """«Chi è?»: gruppi di volti che si somigliano, ricorrono in più cartelle e non hanno ancora un nome.

        Veloce (niente riconoscimento completo): sono «senza nome» i volti non confermati e non simili a un volto
        confermato di nessuno; se il riconoscimento è già stato calcolato, anche quelli che ha già attribuito.
        Prima i gruppi più numerosi: sono le persone che contano di più nell'archivio."""
        import numpy as np
        from .volti import SOGLIA_GRUPPO, SOGLIA_NOTO
        righe, X, date = self._carica()
        conf = self.conferme()
        gia = {v for vv in conf.values() for v in vv} | {int(v) for v in saltati}
        pos = {r[0]: i for i, r in enumerate(righe)}
        liberi = np.array([i for i, r in enumerate(righe) if r[0] not in gia and min(r[5], r[6]) >= lato_min], int)
        if self._seg and self._seg[0] == self._firma_seg():
            assegnati = (self._seg[1] > 0).any(axis=0)
            liberi = liberi[~assegnati[liberi]]
        noti = [pos[v] for v in gia if v in pos]
        if noti and len(liberi):
            mx = np.concatenate([(X[liberi[a:a + 4096]] @ X[noti].T).max(axis=1) for a in range(0, len(liberi), 4096)])
            liberi = liberi[mx < SOGLIA_NOTO]
        if not len(liberi):
            return []
        Y = X[liberi]
        # i candidati centro: un campione (con archivi grandi contare i vicini di tutti costa troppo)
        rng = np.random.default_rng(11)
        prova = np.sort(rng.choice(len(liberi), min(4000, len(liberi)), replace=False))
        vicini = np.concatenate([(Y[prova[a:a + 512]] @ Y.T >= SOGLIA_GRUPPO).sum(axis=1)
                                 for a in range(0, len(prova), 512)])
        preso = np.zeros(len(liberi), bool)
        out = []
        for c in prova[np.argsort(-vicini)]:
            if len(out) >= n:
                break
            if preso[c]:
                continue
            membri = np.where((Y @ Y[c] >= SOGLIA_GRUPPO) & ~preso)[0]
            if len(membri) > 10:          # coerenza: ogni membro somiglia anche al nucleo, non solo al centro
                nucleo = membri[np.argsort(-(Y[membri] @ Y[c]))[:10]]
                membri = membri[(Y[membri] @ Y[nucleo].T).mean(axis=1) >= SOGLIA_GRUPPO - 0.05]
            preso[membri] = True
            cart = {os.path.dirname(righe[liberi[m]][2]) for m in membri}
            if len(membri) < min_volti or len(cart) < 2:
                continue
            per_cart = {}
            ordinati = sorted(membri, key=lambda m: -float(Y[m] @ Y[c]))
            for m in ordinati:
                per_cart.setdefault(os.path.dirname(righe[liberi[m]][2]), m)
            scelti = list(per_cart.values())
            # un volto per cartella (i più simili e i due più lontani, per vedere se il gruppo regge);
            # con poche cartelle si completa con altri volti, fino a per_gruppo
            camp = scelti[:per_gruppo - 2] + [m for m in scelti[::-1][:2] if m not in scelti[:per_gruppo - 2]]
            presi = set(camp)
            camp += [m for m in ordinati if m not in presi][:max(0, per_gruppo - len(camp))]
            camp = sorted(camp, key=lambda m: date[liberi[m]])
            anni = sorted(date[int(liberi[m])][:4] for m in membri)
            out.append({"volti": int(len(membri)), "cartelle": len(cart), "anni": [anni[0], anni[-1]],
                        "campioni": [{"volto": int(righe[liberi[m]][0]), "data": date[liberi[m]],
                                      "cartella": Path(righe[liberi[m]][2]).parent.name} for m in camp],
                        "membri": [int(righe[liberi[m]][0]) for m in membri]})
        out.sort(key=lambda g: -g["volti"])
        return out

    # ------------------------------------------------------------------ riconoscimento e controllo
    def _firma_seg(self):
        def mt(p):
            try:
                return p.stat().st_mtime_ns
            except FileNotFoundError:
                return 0
        return (self._firma_db(), mt(self.f_albero), mt(self.f_conferme))

    def _persone(self) -> list[dict]:
        """Le persone dell'albero per il riconoscimento; per prima quella con più volti confermati."""
        from .volti import persone_da_albero
        al = self.albero()
        if not al["persone"]:
            return []
        conf = self.conferme()
        per = max(al["persone"], key=lambda p: (len(conf.get(p["etichetta"], [])), p["id"] == al.get("io")))["id"]
        return persone_da_albero(str(self.f_albero), per)

    def _riconosci(self, avanzamento=lambda s: None):
        from .volti import _stime, segui
        firma = self._firma_seg()
        if self._seg and self._seg[0] == firma:
            return self._seg
        righe, X, date = self._carica()
        persone = self._persone()
        if not persone:
            raise ValueError("L'albero è vuoto: prima aggiungi le persone.")
        avanzamento(f"riconosco {len(persone)} persone in {len(righe)} volti…")
        db = sqlite3.connect(f"file:{self.f_db.as_posix()}?mode=ro", uri=True, timeout=60)
        try:
            stime = _stime(db)
        finally:
            db.close()
        def av(testo):
            m = re.match(r"giro (\d+) di (\d+)", testo)
            if m:
                self._aggiorna(fatte=int(m.group(1)), totale=int(m.group(2)))
                testo = testo.split(":")[0] + f" ({testo.rsplit(', ', 1)[-1]})"     # niente elenco di 30 nomi
            avanzamento(testo)
        stato, punt = segui(righe, X, date, persone, conferme=self.conferme(), tutti=True, stime=stime, avanzamento=av)
        self._seg = (firma, stato, punt, persone)
        return self._seg

    def controlla(self, n: int = 24, per_persona: int = 4) -> dict:
        """I volti più incerti, ognuno con la previsione del riconoscimento e l'alternativa più vicina.
        Serve il riconoscimento già calcolato (lavoro «riconosci»): se manca, lo dice."""
        import numpy as np
        from .volti import SOGLIA_PROBABILE, distanze_albero
        if not (self._seg and self._seg[0] == self._firma_seg()):
            return {"da_calcolare": True, "voci": []}
        _, stato, punt, persone = self._seg
        righe, X, date = self._carica()
        nomi = [p["nome"] for p in persone]
        dist = distanze_albero(str(self.f_albero))
        conf = self.conferme()
        gia = {v for vv in conf.values() for v in vv}
        pos = {r[0]: i for i, r in enumerate(righe)}
        presenti = {}
        for q in range(len(persone)):
            for i in np.where(stato[q] == 2)[0]:
                presenti.setdefault(os.path.dirname(righe[i][2]), set()).add(q)
        viste = {os.path.dirname(righe[pos[v]][2]) for v in gia if v in pos}
        cand = []
        P = len(persone)
        for i in range(len(righe)):
            if righe[i][0] in gia or min(righe[i][5], righe[i][6]) < 60:
                continue
            ordine = np.argsort(-punt[:, i])
            q1 = int(ordine[0])
            q2 = int(ordine[1]) if P > 1 else None
            if punt[q1, i] < SOGLIA_PROBABILE:
                continue
            cart = os.path.dirname(righe[i][2])
            vicini = presenti.get(cart, set()) - {q1}
            s1 = punt[q1, i]
            s2 = punt[q2, i] if q2 is not None else -1
            incertezza = -(s1 - s2) - (0.05 if stato[q1, i] == 1 else 0) + (0.02 if cart not in viste else 0)
            con = [nomi[o] for o in vicini if dist.get(nomi[q1], {}).get(nomi[o], 9) <= 2]
            cand.append((incertezza, i, q1, q2, con))
        estranei = [pos[v] for v in conf.get(ESTRANEI, []) if v in pos]
        if estranei and cand:
            ii = np.array([c[1] for c in cand])
            mx = np.concatenate([(X[ii[a:a + 2048]] @ X[estranei].T).max(axis=1) for a in range(0, len(ii), 2048)])
            cand = [c for c, m in zip(cand, mx) if m < SOGLIA_PROBABILE]
        cand.sort(key=lambda c: -c[0])
        voci, per_q, usate = [], {}, set()
        for inc, i, q1, q2, con in cand:
            cart = os.path.dirname(righe[i][2])
            if cart in usate or per_q.get(q1, 0) >= per_persona:
                continue
            usate.add(cart)
            per_q[q1] = per_q.get(q1, 0) + 1
            voci.append({"volto": int(righe[i][0]), "data": date[i], "cartella": Path(righe[i][2]).parent.name,
                         "previsione": nomi[q1], "alternativa": nomi[q2] if q2 is not None else "",
                         "sicura": bool(stato[q1, i] == 2), "con": con[:3]})
            if len(voci) >= n:
                break
        return {"da_calcolare": False, "voci": voci}

    # ------------------------------------------------------------------ stato
    def stato(self) -> dict:
        al = self.albero()
        conf = self.conferme()
        out = {"cartella": str(self.cartella), "albero": al, "conferme": {n: len(v) for n, v in conf.items()},
               "volti": None, "riconosciuti": {}, "parentele": {}, "avatar": {}, "lavoro": self.lavoro(),
               "opencv": _opencv(), "riconoscimento_pronto": bool(self._seg and self._seg[0] == self._firma_seg())}
        if al.get("io"):
            try:
                from .volti import parentele
                out["parentele"] = parentele(str(self.f_albero), al["io"]) if self.f_albero.exists() else {}
            except (SystemExit, Exception):
                out["parentele"] = {}
        for nome, vv in conf.items():
            if nome != ESTRANEI and vv:
                out["avatar"][nome] = vv[0]
        if self._firma_db() is not None:
            out["avatar"].update(self._avatar(conf))
            db = sqlite3.connect(f"file:{self.f_db.as_posix()}?mode=ro", uri=True, timeout=60)
            try:
                foto, con_volti = db.execute("SELECT count(*), sum(n_volti > 0) FROM foto").fetchone()
                volti = db.execute("SELECT count(*) FROM volto").fetchone()[0]
                radice = str(self.radice).rstrip("\\/")
                nell_archivio = db.execute("SELECT count(*) FROM foto WHERE substr(percorso, 1, ?) = ?",
                                           (len(radice) + 1, radice + os.sep)).fetchone()[0]
                out["volti"] = {"foto": foto, "foto_con_volti": con_volti or 0, "volti": volti,
                                "foto_archivio": nell_archivio}
                try:
                    out["riconosciuti"] = dict(db.execute(
                        "SELECT persona, count(DISTINCT percorso) FROM riconosciuto GROUP BY persona"))
                    out["aggiornate_il"] = db.execute("SELECT max(quando) FROM riconosciuto").fetchone()[0]
                except sqlite3.OperationalError:
                    pass
            finally:
                db.close()
        return out

    def _avatar(self, conf: dict) -> dict:
        """Per ogni persona il volto confermato migliore per la foto tonda: dei suoi ultimi anni, grande e nitido."""
        ids = [v for n, vv in conf.items() if n != ESTRANEI for v in vv]
        if not ids:
            return {}
        info = {}
        db = sqlite3.connect(f"file:{self.f_db.as_posix()}?mode=ro", uri=True, timeout=60)
        try:
            for a in range(0, len(ids), 500):
                parte = ids[a:a + 500]
                for vid, l, al, nit, data in db.execute(
                        f"SELECT v.id, v.l, v.a, v.nitidezza, f.data FROM volto v JOIN foto f ON f.id = v.foto_id "
                        f"WHERE v.id IN ({','.join('?' * len(parte))})", parte):
                    info[vid] = (min(l, al), nit or 0, (data or "0000")[:4])
        finally:
            db.close()
        out = {}
        for nome, vv in conf.items():
            vv = [v for v in vv if v in info]
            if nome == ESTRANEI or not vv:
                continue
            ultimo = max(info[v][2] for v in vv)
            recenti = [v for v in vv if info[v][2] >= str(int(ultimo) - 3)] if ultimo.isdigit() else vv
            out[nome] = max(recenti, key=lambda v: (min(info[v][0], 160), min(info[v][1], 400)))
        return out

    # ------------------------------------------------------------------ lavori in background
    def lavoro(self) -> dict:
        with self._lock:
            return dict(self._lavoro)

    def _aggiorna(self, **kv):
        with self._lock:
            self._lavoro.update(kv)

    def _messaggio(self, s: str):
        if not s:
            return
        with self._lock:
            m = self._lavoro.setdefault("messaggi", [])
            m.append(s)
            self._lavoro["messaggi"] = m[-8:]

    def avvia(self, tipo: str) -> dict:
        """tipo: «analizza» (cerca i volti nelle foto nuove dell'archivio), «riconosci» (prepara «Controlla»),
        «schede» (nomi e parentele in registro, schede e ricerca)."""
        if tipo not in ("analizza", "riconosci", "schede"):
            raise ValueError("lavoro sconosciuto")
        if tipo != "analizza" and not self.albero()["persone"]:
            raise ValueError("L'albero è vuoto: prima aggiungi le persone.")
        if tipo != "analizza" and self._firma_db() is None:
            raise ValueError("I volti non sono ancora stati cercati nelle foto: avvia «Cerca i volti».")
        if tipo == "analizza" and not self.radice.is_dir():
            raise FileNotFoundError(f"Archivio non trovato: {self.radice}")
        with self._lock:
            if self._lavoro.get("attivo"):
                raise RuntimeError("C'è già un lavoro della famiglia in corso: aspetta che finisca.")
            self._stop.clear()
            self._lavoro = {"attivo": True, "tipo": tipo, "fase": "in corso", "fatte": 0, "totale": None,
                            "messaggi": [], "iniziato": time.strftime("%H:%M:%S"), "esito": None}

        def lavora():
            try:
                if tipo == "analizza":
                    from .volti import analizza
                    self.cartella.mkdir(parents=True, exist_ok=True)

                    def av(fatte, totale, msg):
                        self._aggiorna(fatte=fatte, totale=totale)
                        self._messaggio(msg)
                    n = analizza([str(self.radice)], str(self.f_db), self.escludi + ["_txt", "_faces"],
                                 max(1, (os.cpu_count() or 2) // 2), avanzamento=av, fermati=self._stop.is_set)
                    self._aggiorna(esito={"foto_analizzate": n})
                elif tipo == "riconosci":
                    _, stato, _, persone = self._riconosci(self._messaggio)
                    self._aggiorna(esito={p["nome"]: int((stato[q] > 0).sum()) for q, p in enumerate(persone)})
                else:
                    from .volti import persone_nelle_schede
                    al = self.albero()
                    persone = self._persone()
                    r = persone_nelle_schede(str(self.f_db), str(self.f_albero), persone[0]["id"], al.get("io"),
                                             [str(self.radice)], self.conferme(), self.cartella_txt,
                                             avanzamento=self._messaggio)
                    self._aggiorna(esito=r)
                    if self.al_termine:
                        self._aggiorna(fase="aggiorno la ricerca")
                        self.al_termine(self._messaggio)
                self._aggiorna(fase="fermato" if self._stop.is_set() else "finito")
            except Exception as ex:
                self._aggiorna(fase="errore", errore=str(ex))
            finally:
                self._aggiorna(attivo=False, finito_alle=time.strftime("%H:%M:%S"))

        threading.Thread(target=lavora, name=f"labellula-famiglia-{tipo}", daemon=True).start()
        return self.lavoro()

    def ferma(self) -> dict:
        self._stop.set()
        self._aggiorna(fase="in arresto")
        return self.lavoro()


def _opencv() -> bool:
    try:
        import cv2  # noqa: F401
        return True
    except Exception:
        return False
