"""Relay dell'elaborazione remota: riceve le foto dai Labellula dei clienti e le passa ai lavoratori.

    python -m labellula.servizio.relay avvia --porta 8790 --db relay.sqlite3
    python -m labellula.servizio.relay codici crea --crediti 500 --note "beta vRoby" --db relay.sqlite3
    python -m labellula.servizio.relay codici elenco --db relay.sqlite3
    python -m labellula.servizio.relay codici ricarica LBL-XXXX-XXXX-XXXX 1000 --db relay.sqlite3

Come funziona
- Il cliente (MotoreRemoto) manda copia ridotta senza metadati + prompt con il suo codice.
- Il lavoratore (labellula/servizio/lavoratore.py, sul PC con la GPU) chiede lavoro al relay: è sempre lui
  a collegarsi, quindi a casa o in ufficio non si apre nessuna porta.
- Le foto restano SOLO in memoria e si cancellano appena arriva la scheda (o dopo 15 minuti).
  Sul disco ci sono solo i codici e i contatori (quante foto per codice e per giorno, niente immagini né testi).
- Un credito = una foto descritta. Si scala solo quando la scheda arriva; un errore non costa niente.

Suggerimenti: POST /v1/suggerimenti (dalla finestra «Suggerimenti» di Labellula, senza account) li salva qui e,
se c'è LABELLULA_GITHUB_TOKEN, apre una issue in LABELLULA_GITHUB_REPO (predefinito dinobaldi/labellula-beta)
con il codice del mittente MASCHERATO e la sua nota, così si sa chi ricontattare.

Variabili d'ambiente: LABELLULA_CHIAVE_LAVORATORE (obbligatoria: la chiave dei lavoratori),
LABELLULA_DB (alternativa a --db), LABELLULA_GITHUB_TOKEN e LABELLULA_GITHUB_REPO (facoltative). Dietro Caddy/nginx l'IP del cliente si legge da X-Forwarded-For.
Solo libreria standard.
"""
from __future__ import annotations

import argparse
import base64
import hmac
import json
import os
import re
import secrets
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from collections import deque
from dataclasses import dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MAX_JPEG = 3 * 1024 * 1024          # la copia ridotta pesa ~200-400 KB
MAX_PROMPT = 30_000
MAX_CODA_PER_CODICE = 4             # foto in attesa per codice (Labellula ne manda una alla volta)
MAX_CODA = 300
ATTESA_CLIENTE = 60                 # secondi: poi 202 e il cliente richiede (ben sotto i 120 s dei clienti 0.3)
ATTESA_LAVORATORE = 25              # long polling del lavoratore
SCADENZA_PRESO = 300                # un lavoro preso e non restituito torna in coda (lavoratore caduto)
SCADENZA_LAVORO = 900               # dopo 15 minuti un lavoro (e la sua foto) viene dimenticato
ALFABETO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # senza 0/O e 1/I
MAX_SUGGERIMENTO = 4000
SUGGERIMENTI_ORA = 5                # per indirizzo IP
REPO_SUGGERIMENTI = "dinobaldi/labellula-beta"
VALIDITA_GIORNI = 365               # un codice vale un anno dalla consegna (annunciato nelle guide)


def nuovo_codice() -> str:
    return "LBL-" + "-".join("".join(secrets.choice(ALFABETO) for _ in range(4)) for _ in range(3))


def maschera(codice: str) -> str:
    """LBL-3LB2-7FLQ-R6TH → LBL-3LB2…R6TH: basta per riconoscerlo in `codici elenco`, non per usarlo."""
    return f"{codice[:8]}…{codice[-4:]}" if len(codice) > 12 else "…"


def _neutro(testo: str) -> str:
    """Niente @menzioni né #riferimenti involontari su GitHub."""
    return testo.replace("@", "@\u200b").replace("#", "#\u200b")


def testo_issue(d: dict, mittente: dict | None) -> tuple[str, str]:
    """Titolo e corpo della issue di un suggerimento."""
    testo = _neutro(str(d.get("testo") or "").strip())
    prima = next((l.strip() for l in testo.splitlines() if l.strip()), "suggerimento")
    titolo = "💬 " + (prima[:70] + ("…" if len(prima) > 70 else ""))
    if mittente:
        da = f"`{maschera(mittente['codice'])}` ({_neutro(mittente['note']) or 'senza nota'}), " \
             f"crediti usati {mittente['usati']}/{mittente['crediti']}"
    else:
        da = "nessun codice" + (" (codice non riconosciuto)" if d.get("codice") else "")
    email = _neutro(str(d.get("email") or "").strip())
    righe = [testo, "", "---", f"**Da:** {da}"]
    if email:
        righe.append(f"**Email:** {email}")
    info = " · ".join(_neutro(str(d.get(k) or "")[:60]) for k in ("versione", "sistema", "motore", "lingua") if d.get(k))
    if info:
        righe.append(f"**Labellula:** {info}")
    righe.append(f"*Arrivato dalla finestra «Suggerimenti» il {time.strftime('%d/%m/%Y %H:%M')}.*")
    return titolo, "\n".join(righe)


def apri_issue(titolo: str, corpo: str, token: str, repo: str, apri=urllib.request.urlopen) -> str:
    """Apre la issue su GitHub e ne restituisce l'indirizzo. Prova con l'etichetta «suggerimento», poi senza."""
    for etichette in (["suggerimento"], []):
        req = urllib.request.Request(
            f"https://api.github.com/repos/{repo}/issues", method="POST",
            data=json.dumps({"title": titolo, "body": corpo, **({"labels": etichette} if etichette else {})}).encode(),
            headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                     "User-Agent": "LabellulaRelay", "Content-Type": "application/json"})
        try:
            with apri(req, timeout=20) as risposta:
                return json.loads(risposta.read()).get("html_url", "")
        except urllib.error.HTTPError as ex:
            if not etichette or ex.code not in (403, 422):
                raise
    return ""


# ---------------------------------------------------------------- codici (SQLite)
class Codici:
    def __init__(self, file: Path):
        self._con = sqlite3.connect(str(file), check_same_thread=False, isolation_level=None)
        self._lock = threading.Lock()
        self._con.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS codici (codice TEXT PRIMARY KEY, crediti INTEGER NOT NULL,
                usati INTEGER NOT NULL DEFAULT 0, creato TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
                attivo INTEGER NOT NULL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS uso (codice TEXT NOT NULL, giorno TEXT NOT NULL, foto INTEGER NOT NULL,
                secondi REAL NOT NULL DEFAULT 0, PRIMARY KEY (codice, giorno));
            CREATE TABLE IF NOT EXISTS suggerimenti (id INTEGER PRIMARY KEY AUTOINCREMENT, creato TEXT NOT NULL,
                titolo TEXT NOT NULL, corpo TEXT NOT NULL, issue TEXT NOT NULL DEFAULT '');
        """)
        colonne = {r[1] for r in self._con.execute("PRAGMA table_info(codici)")}
        if "scade" not in colonne:                          # database della 0.3.0 beta: scadenza = creato + 1 anno
            self._con.execute("ALTER TABLE codici ADD COLUMN scade TEXT NOT NULL DEFAULT ''")
            self._con.execute("UPDATE codici SET scade = date(substr(creato, 1, 10), '+%d days')" % VALIDITA_GIORNI)

    def chiudi(self) -> None:
        with self._lock:
            self._con.close()

    def crea(self, crediti: int, note: str = "", giorni: int = VALIDITA_GIORNI) -> str:
        scade = time.strftime("%Y-%m-%d", time.localtime(time.time() + giorni * 86400))
        with self._lock:
            while True:
                c = nuovo_codice()
                try:
                    self._con.execute("INSERT INTO codici (codice, crediti, creato, note, scade) VALUES (?, ?, ?, ?, ?)",
                                      (c, int(crediti), time.strftime("%Y-%m-%d %H:%M"), note, scade))
                    return c
                except sqlite3.IntegrityError:
                    continue

    def ricarica(self, codice: str, crediti: int) -> bool:
        with self._lock:
            return self._con.execute("UPDATE codici SET crediti = crediti + ? WHERE codice = ?",
                                     (int(crediti), codice)).rowcount == 1

    def disattiva(self, codice: str) -> bool:
        with self._lock:
            return self._con.execute("UPDATE codici SET attivo = 0 WHERE codice = ?", (codice,)).rowcount == 1

    def proroga(self, codice: str, giorni: int) -> bool:
        with self._lock:
            return self._con.execute("UPDATE codici SET scade = date(max(scade, date('now', 'localtime')), ?) "
                                     "WHERE codice = ?", (f"+{int(giorni)} days", codice)).rowcount == 1

    def scadenza(self, codice: str) -> str | None:
        with self._lock:
            r = self._con.execute("SELECT scade FROM codici WHERE codice = ?", (codice,)).fetchone()
        return r[0] if r else None

    def rimasti(self, codice: str) -> int | None:
        """Crediti rimasti, None se il codice non esiste, è disattivato o è scaduto."""
        with self._lock:
            r = self._con.execute("SELECT crediti - usati FROM codici WHERE codice = ? AND attivo = 1 "
                                  "AND scade >= date('now', 'localtime')", (codice,)).fetchone()
        return None if r is None else int(r[0])

    def scala(self, codice: str, secondi: float) -> int:
        with self._lock:
            self._con.execute("UPDATE codici SET usati = usati + 1 WHERE codice = ?", (codice,))
            self._con.execute("INSERT INTO uso (codice, giorno, foto, secondi) VALUES (?, ?, 1, ?) "
                              "ON CONFLICT(codice, giorno) DO UPDATE SET foto = foto + 1, secondi = secondi + ?",
                              (codice, time.strftime("%Y-%m-%d"), secondi, secondi))
            r = self._con.execute("SELECT crediti - usati FROM codici WHERE codice = ?", (codice,)).fetchone()
        return int(r[0]) if r else 0

    def dettagli(self, codice: str) -> dict | None:
        with self._lock:
            r = self._con.execute("SELECT codice, crediti, usati, note, attivo FROM codici WHERE codice = ?",
                                  (codice,)).fetchone()
        return dict(zip(("codice", "crediti", "usati", "note", "attivo"), r)) if r else None

    def salva_suggerimento(self, titolo: str, corpo: str) -> int:
        with self._lock:
            return self._con.execute("INSERT INTO suggerimenti (creato, titolo, corpo) VALUES (?, ?, ?)",
                                     (time.strftime("%Y-%m-%d %H:%M"), titolo, corpo)).lastrowid

    def segna_issue(self, n: int, url: str) -> None:
        with self._lock:
            self._con.execute("UPDATE suggerimenti SET issue = ? WHERE id = ?", (url, n))

    def suggerimenti(self, quanti: int = 50) -> list[dict]:
        with self._lock:
            righe = self._con.execute("SELECT id, creato, titolo, corpo, issue FROM suggerimenti "
                                      "ORDER BY id DESC LIMIT ?", (quanti,)).fetchall()
        return [dict(zip(("id", "creato", "titolo", "corpo", "issue"), r)) for r in righe]

    def elenco(self) -> list[dict]:
        with self._lock:
            righe = self._con.execute("SELECT codice, crediti, usati, creato, note, attivo, scade FROM codici "
                                      "ORDER BY creato").fetchall()
        return [dict(zip(("codice", "crediti", "usati", "creato", "note", "attivo", "scade"), r)) for r in righe]


# ---------------------------------------------------------------- coda (solo memoria)
@dataclass
class Lavoro:
    codice: str
    jpeg: bytes
    prompt: str
    ripetizioni: float
    lunghezza: int
    richiesta: str = ""                 # identificativo scelto dal cliente: se ripete la richiesta, stesso lavoro
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    stato: str = "coda"                 # coda, preso, fatto, errore
    creato: float = field(default_factory=time.time)
    preso_alle: float = 0.0
    risultato: dict = field(default_factory=dict)
    pronto: threading.Event = field(default_factory=threading.Event)


class Coda:
    def __init__(self, codici: Codici):
        self.codici = codici
        self._cond = threading.Condition()
        self._attesa: deque[str] = deque()
        self._lavori: dict[str, Lavoro] = {}
        self.lavoratori: dict[str, dict] = {}       # nome -> {visto, modello, fatte, gpu, stato, motivo}
        self._durate: deque[float] = deque(maxlen=30)  # secondi delle ultime foto, per stimare l'attesa

    def _pulisci(self) -> None:
        ora = time.time()
        for lid, l in list(self._lavori.items()):
            if l.stato == "preso" and ora - l.preso_alle > SCADENZA_PRESO:
                l.stato = "coda"                     # il lavoratore è caduto: si riprova
                self._attesa.appendleft(lid)
            if ora - l.creato > SCADENZA_LAVORO:
                l.jpeg = b""
                if l.stato in ("coda", "preso"):
                    l.stato, l.risultato = "errore", {"errore": "tempo scaduto: nessun lavoratore disponibile"}
                    l.pronto.set()
                if ora - l.creato > SCADENZA_LAVORO * 2:
                    self._lavori.pop(lid, None)
                    if lid in self._attesa:
                        self._attesa.remove(lid)

    def aggiungi(self, l: Lavoro) -> Lavoro:
        """Mette in coda il lavoro. Se il cliente ripete una richiesta (stesso codice e stesso `richiesta`,
        per esempio dopo un timeout di rete) restituisce il lavoro già esistente: nessun doppione, nessun
        credito scalato due volte, e il risultato già pronto non va perso."""
        with self._cond:
            self._pulisci()
            if l.richiesta:
                for x in self._lavori.values():
                    if x.richiesta == l.richiesta and x.codice == l.codice:
                        return x
            if len(self._attesa) >= MAX_CODA:
                raise OverflowError("servizio molto occupato: riprova tra qualche minuto")
            mie = sum(1 for x in self._lavori.values() if x.codice == l.codice and x.stato in ("coda", "preso"))
            if mie >= MAX_CODA_PER_CODICE:
                raise OverflowError("troppe foto in coda per questo codice")
            rimasti = self.codici.rimasti(l.codice) or 0
            if rimasti - mie <= 0:
                raise PermissionError("crediti esauriti")
            self._lavori[l.id] = l
            self._attesa.append(l.id)
            self._cond.notify_all()
            return l

    def lavoro(self, lid: str) -> Lavoro | None:
        with self._cond:
            return self._lavori.get(lid)

    def _vista(self, nome: str, **campi) -> None:
        v = self.lavoratori.setdefault(nome, {"fatte": 0, "gpu": "", "stato": "libera", "motivo": ""})
        v.update(visto=time.time(), **{k: x for k, x in campi.items() if x is not None})

    def segnala(self, nome: str, stato: str, motivo: str = "", gpu: str = "") -> None:
        """Il lavoratore dice che è in pausa (PC usato da altro, GPU calda, fuori orario): resta «accesa»."""
        with self._cond:
            self._vista(nome, stato=stato, motivo=motivo, gpu=gpu or None)

    def prendi(self, nome: str, modello: str, attesa: float, gpu: str = "") -> Lavoro | None:
        fine = time.time() + attesa
        with self._cond:
            self._vista(nome, modello=modello, gpu=gpu or None, stato="libera", motivo="")
            while True:
                self._pulisci()
                while self._attesa:
                    l = self._lavori.get(self._attesa.popleft())
                    if l and l.stato == "coda" and l.jpeg:
                        l.stato, l.preso_alle = "preso", time.time()
                        self._vista(nome, stato="al lavoro")
                        return l
                resto = fine - time.time()
                if resto <= 0:
                    return None
                self._cond.wait(min(resto, 5))

    def consegna(self, lid: str, nome: str, risultato: dict) -> bool:
        with self._cond:
            l = self._lavori.get(lid)
            if not l or l.stato != "preso":
                return False
            l.jpeg = b""                              # la foto non serve più: si dimentica subito
            if risultato.get("errore"):
                l.stato, l.risultato = "errore", {"errore": str(risultato["errore"])[:300]}
            else:
                secondi = time.time() - l.preso_alle
                self._durate.append(secondi)
                l.stato = "fatto"
                l.risultato = {"testo": str(risultato.get("testo", "")), "troncata": bool(risultato.get("troncata")),
                               "modello": str(risultato.get("modello", ""))[:80],
                               "crediti": self.codici.scala(l.codice, secondi)}
                if nome in self.lavoratori:
                    self.lavoratori[nome]["fatte"] = self.lavoratori[nome].get("fatte", 0) + 1
            if nome in self.lavoratori:
                self._vista(nome, stato="libera", motivo="")
            l.pronto.set()
            return True

    def stato(self) -> dict:
        with self._cond:
            self._pulisci()
            attivi = {n: v for n, v in self.lavoratori.items() if time.time() - v["visto"] < 90}
            return {"in_coda": len(self._attesa), "lavoratori": len(attivi),
                    "modello": next((v.get("modello", "") for v in attivi.values()), ""), **self._servizio()}

    def _servizio(self) -> dict:
        """Stato pubblico del servizio: per ogni GPU solo il modello della scheda (mai il nome del PC)."""
        ora = time.time()
        for n in [n for n, v in self.lavoratori.items() if ora - v["visto"] > 86400]:
            del self.lavoratori[n]                       # sparito da un giorno: non si mostra più
        gpu, visti = [], {}
        for n, v in sorted(self.lavoratori.items(), key=lambda x: x[1].get("gpu") or x[0]):
            nome = (v.get("gpu") or "GPU").replace("NVIDIA GeForce ", "").replace("NVIDIA ", "")
            visti[nome] = visti.get(nome, 0) + 1
            stato = "spenta" if ora - v["visto"] > 90 else v.get("stato") or "libera"
            gpu.append({"gpu": nome + (f" ({visti[nome]})" if visti[nome] > 1 else ""), "stato": stato,
                        "motivo": v.get("motivo", "") if stato == "in pausa" else "", "fatte": v.get("fatte", 0)})
        pronte = sum(1 for g in gpu if g["stato"] in ("libera", "al lavoro"))
        media = sum(self._durate) / len(self._durate) if self._durate else 8.0
        attesa = round(len(self._attesa) * media / pronte) if pronte else None
        return {"gpu": gpu, "secondi_a_foto": round(media, 1), "attesa_stimata_s": attesa}

    def servizio(self) -> dict:
        with self._cond:
            self._pulisci()
            return {"in_coda": len(self._attesa), **self._servizio()}


# ---------------------------------------------------------------- HTTP
def crea_handler(coda: Coda, chiave_lavoratore: str, github: tuple[str, str] | None = None, apri=None):
    tentativi: dict[str, list[float]] = {}
    suggeriti: dict[str, list[float]] = {}

    class Handler(BaseHTTPRequestHandler):
        server_version = "LabellulaRelay"
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):     # niente codici nei log: solo metodo, percorso, esito
            sys.stderr.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), fmt % args))

        def _ip(self) -> str:
            return (self.headers.get("X-Forwarded-For") or self.client_address[0]).split(",")[0].strip()

        def _json(self, dati, stato=HTTPStatus.OK):
            corpo = json.dumps(dati, ensure_ascii=False).encode("utf-8")
            self.send_response(stato)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(corpo)

        def _leggi(self) -> bool:
            """Legge tutto il corpo prima di rispondere (con HTTP/1.1 un corpo non letto finirebbe
            nella richiesta successiva della stessa connessione)."""
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_JPEG * 2:
                self.close_connection = True
                self._json({"errore": "richiesta troppo grande"}, HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
                return False
            self._grezzo = self.rfile.read(n) if n else b""
            return True

        def _corpo(self) -> dict:
            return json.loads(self._grezzo or b"{}")

        def _token(self) -> str:
            h = self.headers.get("Authorization") or ""
            return h[7:].strip() if h.startswith("Bearer ") else ""

        def _troppi_errori(self) -> bool:
            ora = time.time()
            t = [x for x in tentativi.get(self._ip(), []) if ora - x < 600]
            tentativi[self._ip()] = t
            return len(t) >= 20

        def _codice(self) -> str | None:
            """Codice del cliente se valido (anche a crediti finiti), altrimenti risponde 401/429."""
            if self._troppi_errori():
                self._json({"errore": "troppi tentativi, riprova più tardi"}, HTTPStatus.TOO_MANY_REQUESTS)
                return None
            c = self._token().upper()
            if c and coda.codici.rimasti(c) is not None:
                return c
            scade = coda.codici.scadenza(c) if c else None
            if scade:                                   # esiste ma è scaduto o disattivato: lo si dice chiaramente
                self._json({"errore": f"codice scaduto o disattivato (valido fino al {scade[8:10]}/{scade[5:7]}/{scade[:4]})"},
                           HTTPStatus.UNAUTHORIZED)
                return None
            tentativi.setdefault(self._ip(), []).append(time.time())
            self._json({"errore": "codice non valido"}, HTTPStatus.UNAUTHORIZED)
            return None

        def _lavoratore(self) -> bool:
            if chiave_lavoratore and hmac.compare_digest(self._token(), chiave_lavoratore):
                return True
            tentativi.setdefault(self._ip(), []).append(time.time())
            self._json({"errore": "non autorizzato"}, HTTPStatus.UNAUTHORIZED)
            return False

        def _risposta_lavoro(self, l: Lavoro, attesa: float):
            if not l.pronto.wait(attesa):
                return self._json({"id": l.id, "stato": l.stato}, HTTPStatus.ACCEPTED)
            if l.stato == "errore":
                return self._json(l.risultato, HTTPStatus.BAD_GATEWAY)
            return self._json(l.risultato)

        def do_GET(self):
            try:
                if self.path == "/salute":
                    return self._json({"ok": True})
                if self.path == "/v1/servizio":          # pubblico: GPU accese, in pausa o spente, coda
                    return self._json(coda.servizio())
                if self.path == "/v1/stato":
                    c = self._codice()
                    if c:
                        self._json({"crediti": coda.codici.rimasti(c), "scade": coda.codici.scadenza(c), **coda.stato()})
                    return
                if self.path.startswith("/v1/lavori/"):
                    c = self._codice()
                    if not c:
                        return
                    l = coda.lavoro(self.path.rsplit("/", 1)[-1])
                    if not l or not hmac.compare_digest(l.codice, c):
                        return self._json({"errore": "lavoro non trovato"}, HTTPStatus.NOT_FOUND)
                    return self._risposta_lavoro(l, 50)
                self._json({"errore": "non trovato"}, HTTPStatus.NOT_FOUND)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_POST(self):
            try:
                if not self._leggi():
                    return
                if self.path == "/v1/descrivi":
                    c = self._codice()
                    if not c:
                        return
                    d = self._corpo()
                    jpeg = base64.b64decode(d.get("jpeg") or "", validate=True)
                    prompt = str(d.get("prompt") or "")
                    if not jpeg.startswith(b"\xff\xd8") or len(jpeg) > MAX_JPEG:
                        return self._json({"errore": "immagine non valida o troppo grande"}, HTTPStatus.BAD_REQUEST)
                    if not prompt or len(prompt) > MAX_PROMPT:
                        return self._json({"errore": "prompt non valido"}, HTTPStatus.BAD_REQUEST)
                    l = Lavoro(c, jpeg, prompt, float(d.get("ripetizioni") or 1.1),
                               max(100, min(int(d.get("lunghezza") or 900), 2000)),
                               re.sub(r"[^0-9A-Za-z_-]", "", str(d.get("richiesta") or ""))[:64])
                    try:
                        l = coda.aggiungi(l)
                    except PermissionError as ex:
                        return self._json({"errore": str(ex)}, HTTPStatus.PAYMENT_REQUIRED)
                    except OverflowError as ex:
                        return self._json({"errore": str(ex)}, HTTPStatus.TOO_MANY_REQUESTS)
                    return self._risposta_lavoro(l, ATTESA_CLIENTE)
                if self.path == "/v1/suggerimenti":
                    return self._suggerimento()
                if self.path == "/lavoratore/prendi":
                    if not self._lavoratore():
                        return
                    d = self._corpo()
                    l = coda.prendi(str(d.get("nome") or self._ip())[:60], str(d.get("modello") or "")[:80],
                                    min(float(d.get("attesa") or ATTESA_LAVORATORE), 60), str(d.get("gpu") or "")[:60])
                    if not l:
                        return self._json({}, HTTPStatus.OK)
                    return self._json({"id": l.id, "jpeg": base64.b64encode(l.jpeg).decode(), "prompt": l.prompt,
                                       "ripetizioni": l.ripetizioni, "lunghezza": l.lunghezza})
                if self.path == "/lavoratore/stato":
                    if not self._lavoratore():
                        return
                    d = self._corpo()
                    coda.segnala(str(d.get("nome") or self._ip())[:60], "in pausa", str(d.get("motivo") or "")[:40],
                                 str(d.get("gpu") or "")[:60])
                    return self._json({"ok": True})
                if self.path == "/lavoratore/risultato":
                    if not self._lavoratore():
                        return
                    d = self._corpo()
                    ok = coda.consegna(str(d.get("id") or ""), str(d.get("nome") or self._ip())[:60], d)
                    return self._json({"ok": ok}, HTTPStatus.OK if ok else HTTPStatus.CONFLICT)
                self._json({"errore": "non trovato"}, HTTPStatus.NOT_FOUND)
            except (BrokenPipeError, ConnectionResetError):
                pass
            except (ValueError, TypeError) as ex:
                self._json({"errore": f"richiesta non valida: {type(ex).__name__}"}, HTTPStatus.BAD_REQUEST)

        def _suggerimento(self):
            ora = time.time()
            recenti = [x for x in suggeriti.get(self._ip(), []) if ora - x < 3600]
            if len(recenti) >= SUGGERIMENTI_ORA:
                return self._json({"errore": "troppi suggerimenti in poco tempo: riprova tra un'ora"},
                                  HTTPStatus.TOO_MANY_REQUESTS)
            d = self._corpo()
            testo = str(d.get("testo") or "").strip()
            if not 5 <= len(testo) <= MAX_SUGGERIMENTO:
                return self._json({"errore": f"scrivi da 5 a {MAX_SUGGERIMENTO} caratteri"}, HTTPStatus.BAD_REQUEST)
            email = str(d.get("email") or "").strip()
            if email and ("@" not in email or len(email) > 120 or any(c in email for c in " <>\n")):
                return self._json({"errore": "email non valida"}, HTTPStatus.BAD_REQUEST)
            suggeriti[self._ip()] = recenti + [ora]
            codice = (self._token() or str(d.get("codice") or "")).strip().upper()
            mittente = coda.codici.dettagli(codice) if codice else None
            titolo, corpo = testo_issue({**d, "codice": codice, "email": email}, mittente)
            n = coda.codici.salva_suggerimento(titolo, corpo)
            url = ""
            if github:
                try:
                    url = apri_issue(titolo, corpo, *github, **({"apri": apri} if apri else {}))
                    coda.codici.segna_issue(n, url)
                except Exception as ex:          # resta comunque salvato nel database del relay
                    sys.stderr.write(f"suggerimento {n}: issue non creata ({type(ex).__name__})\n")
            return self._json({"ok": True, "issue": bool(url)})

    return Handler


def avvia(db: Path, porta: int, indirizzo: str = "0.0.0.0") -> ThreadingHTTPServer:
    chiave = os.environ.get("LABELLULA_CHIAVE_LAVORATORE", "")
    if len(chiave) < 24:
        raise SystemExit("Imposta LABELLULA_CHIAVE_LAVORATORE (almeno 24 caratteri, es. python -c "
                         "\"import secrets; print(secrets.token_urlsafe(32))\").")
    coda = Coda(Codici(db))
    token = os.environ.get("LABELLULA_GITHUB_TOKEN", "")
    github = (token, os.environ.get("LABELLULA_GITHUB_REPO") or REPO_SUGGERIMENTI) if token else None
    srv = ThreadingHTTPServer((indirizzo, porta), crea_handler(coda, chiave, github))
    srv.daemon_threads = True
    srv.coda = coda                      # per chiudere il database (test, arresto)
    return srv


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Relay dell'elaborazione remota di Labellula")
    ap.add_argument("--db", default=os.environ.get("LABELLULA_DB", "relay.sqlite3"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("avvia")
    a.add_argument("--porta", type=int, default=8790)
    a.add_argument("--indirizzo", default="0.0.0.0")
    c = sub.add_parser("codici")
    cs = c.add_subparsers(dest="azione", required=True)
    cr = cs.add_parser("crea")
    cr.add_argument("--crediti", type=int, required=True)
    cr.add_argument("--note", default="")
    cr.add_argument("--quanti", type=int, default=1)
    cr.add_argument("--giorni", type=int, default=VALIDITA_GIORNI, help="validità (predefinito 365)")
    cs.add_parser("elenco")
    ri = cs.add_parser("ricarica")
    ri.add_argument("codice")
    ri.add_argument("crediti", type=int)
    di = cs.add_parser("disattiva")
    di.add_argument("codice")
    pr = cs.add_parser("proroga")
    pr.add_argument("codice")
    pr.add_argument("giorni", type=int)
    sg = sub.add_parser("suggerimenti")
    sg.add_argument("--quanti", type=int, default=20)
    args = ap.parse_args(argv)
    db = Path(args.db)
    if args.cmd == "avvia":
        srv = avvia(db, args.porta, args.indirizzo)
        print(f"Relay in ascolto su {args.indirizzo}:{args.porta} (db {db})", flush=True)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
        return 0
    codici = Codici(db)
    if args.cmd == "suggerimenti":
        for x in codici.suggerimenti(args.quanti):
            print(f"#{x['id']}  {x['creato']}  {x['titolo']}  {x['issue'] or '(solo qui)'}\n{x['corpo']}\n")
        return 0
    if args.azione == "crea":
        for _ in range(args.quanti):
            print(codici.crea(args.crediti, args.note, args.giorni))
    elif args.azione == "elenco":
        for r in codici.elenco():
            stato = "DISATTIVO" if not r["attivo"] else "SCADUTO" if r["scade"] < time.strftime("%Y-%m-%d") else "attivo"
            print(f"{r['codice']}  {r['usati']:>6}/{r['crediti']:<6} {stato:9} creato {r['creato']}  scade {r['scade']}  {r['note']}")
    elif args.azione == "ricarica":
        print("ricaricato" if codici.ricarica(args.codice.upper(), args.crediti) else "codice non trovato")
    elif args.azione == "proroga":
        print("prorogato" if codici.proroga(args.codice.upper(), args.giorni) else "codice non trovato")
    elif args.azione == "disattiva":
        print("disattivato" if codici.disattiva(args.codice.upper()) else "codice non trovato")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
