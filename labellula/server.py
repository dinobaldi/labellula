"""Server locale di Labellula: API di ricerca, miniature, foto originali, lavori e interfaccia web.

Usa solo la libreria standard di Python (http.server). Di default ascolta su 127.0.0.1,
quindi è raggiungibile solo da questo PC.

API GET (risposte JSON salvo immagini e CSV):
  /api/info                       stato dell'indice e configurazione pubblica (link, motore, archivio)
  /api/aggiornamento              versione in uso e ultima pubblicata su GitHub (controllo al massimo una volta al giorno)
  /api/filtri                     categorie, anni, persone disponibili
  /api/statistiche                schede, foto per anno, modelli usati, schede da verificare
  /api/cerca?q=&categoria=&anno_da=&anno_a=&persona=&strumento=&cartella=&verificare=1&pagina=&modo=misto|significato|parole
  /api/simili?id=<id_foto>        foto con la scheda più simile (serve l'indice per significato)
  /api/esporta.csv?<come cerca>   risultati con tutti i campi, per Excel/LibreOffice
  /api/scheda?id=<id_foto>        scheda completa di una foto
  /api/cartelle?percorso=         sottocartelle (vuoto = unità disco), con foto e schede presenti
  /api/conta?percorso=            foto da descrivere in una cartella (con le sottocartelle)
  /api/lavoro                     stato del lavoro di descrizione in corso
  /api/modelli                    modelli Ollama installati che sanno guardare le immagini
  /miniatura?id=<id_foto>[&lato=1280]  WebP ridotto a 400 px (o 1280 px per il pannello), in cache
  /foto?id=<id_foto>              foto originale
  /api/famiglia                   sezione «Famiglia»: albero, conferme, parentele, volti analizzati, lavoro in corso
  /api/famiglia/gruppi?n=         «Chi è?»: gruppi di volti simili ancora senza nome
  /api/famiglia/controlla?n=      volti dubbi con la previsione del riconoscimento
  /api/famiglia/confermati?persona=   volti confermati di una persona (per togliere quelli sbagliati)
  /api/famiglia/volto?id=         ritaglio JPEG di un volto
  /api/libro                      cartella di appoggio del libro: foto copiate, id delle foto già nel libro
  /api/libro/miniatura?nome=      miniatura JPEG di una foto del libro  ·  /api/libro/foto?nome=  la copia intera

API POST (corpo JSON, intestazione obbligatoria `X-Labellula: 1`):
  /api/lavoro      {"cartella": "...", "rifai": false, "aggiorna": false, "limite": 0, "modello": "", "a_lotti": false}
  /api/lavoro/ferma                                                  si ferma alla foto successiva
  /api/archivio    {"radice": "..."}   cambia la cartella dell'archivio (config.yaml, con copia .bak)
  /api/ollama/prova {"indirizzo": "192.168.1.20"}   prova un Ollama senza cambiare niente
  /api/ollama      {"indirizzo": "...", "modello": ""}   usa quell'Ollama (config.yaml, con copia .bak)
  /api/famiglia/albero {"albero": {...}}                     salva l'albero (controllato, con copie .bak)
  /api/famiglia/conferma {"volti": [...], "persona": ""}     i volti sono di persona («Altro» = estraneo, "" = togli)
  /api/famiglia/conferma_gruppo {"membri", "accettati", "esclusi", "persona"}
  /api/famiglia/lavoro {"tipo": "analizza|riconosci|schede"}   ·   /api/famiglia/lavoro/ferma
  /api/libro/aggiungi {"id": "..."}  ·  /api/libro/togli {"nome"|"id"}  ·  /api/libro/stampa
  /api/libro/cartella {"cartella": "..."}  ·  /api/libro/importa {"cartella_libro": "..."}  ·  /api/libro/apri

Protezioni: si accettano solo richieste con Host localhost/127.0.0.1 (contro il DNS rebinding) e le POST
richiedono un'intestazione personalizzata, che un sito esterno non può inviare senza permesso CORS.
Dalla rete di casa (con password) si cerca e si guarda; le impostazioni (archivio, Ollama, lingua, rete)
si cambiano solo da questo computer, e cartelle e lavori sono limitati all'archivio.
"""
from __future__ import annotations

import csv
import io
import json
import mimetypes
import os
import re
import sys
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .indice import Filtri, Indice
from .miniature import GRIGLIA, INTERA, PANNELLO, miniatura, pulisci_vecchie

WEB = Path(__file__).with_name("web")


def firma_codice() -> str:
    """Impronta dei file .py del programma: se cambia mentre il server gira, il server è "vecchio"
    (per esempio dopo aver scaricato una versione nuova senza chiudere quella aperta)."""
    import hashlib
    h = hashlib.sha1()
    for f in sorted(Path(__file__).parent.glob("*.py")):
        try:
            h.update(f.name.encode() + f.read_bytes())
        except OSError:
            pass
    return h.hexdigest()[:12]


FIRMA_AVVIO = firma_codice()
HOST_AMMESSI = {"localhost", "127.0.0.1", "[::1]"}
# Dalla rete di casa queste POST non sono ammesse: cambiano dove vanno le foto (Ollama), cosa si legge
# dal disco (archivio) o chi può entrare (rete). Si usano solo dal computer su cui gira Labellula.
CHIUSURA_AUTOMATICA_MINUTI = 3   # senza pagine aperte (e senza lavori) il server si chiude da solo
SOLO_DA_QUESTO_COMPUTER = {"/api/spegni", "/api/ollama", "/api/ollama/prova", "/api/archivio", "/api/lingua", "/api/rete",
                           "/api/remoto", "/api/luoghi_noti", "/api/libro/cartella", "/api/libro/importa",
                           "/api/libro/apri"}
CAMPI_CSV = ["id_foto", "cartella", "nome", "data", "anno", "categoria", "titolo", "descrizione", "testi",
             "luogo", "occasione", "persone_testo", "persone_riconosciute", "fotografia", "parole_chiave",
             "dubbi", "modello", "testo_alternativo"]


class LetturaScrittura:
    """Molte richieste possono leggere l'indice insieme; la sostituzione aspetta che abbiano finito
    (prima una ricerca poteva trovare il database già chiuso: «Cannot operate on a closed database»)."""

    def __init__(self):
        self._cond = threading.Condition()
        self._lettori = 0
        self._scrittore = False

    def leggi(self):
        lock = self

        class _L:
            def __enter__(self_):
                with lock._cond:
                    lock._cond.wait_for(lambda: not lock._scrittore)
                    lock._lettori += 1

            def __exit__(self_, *a):
                with lock._cond:
                    lock._lettori -= 1
                    lock._cond.notify_all()
        return _L()

    def scrivi(self):
        lock = self

        class _S:
            def __enter__(self_):
                with lock._cond:
                    lock._cond.wait_for(lambda: not lock._scrittore)
                    lock._scrittore = True          # dalle nuove letture in poi si aspetta
                    lock._cond.wait_for(lambda: lock._lettori == 0)

            def __exit__(self_, *a):
                with lock._cond:
                    lock._scrittore = False
                    lock._cond.notify_all()
        return _S()


class Applicazione:
    def __init__(self, radice: Path, indice: Indice, cache_miniature: Path, estensioni, semantico=None, cfg=None):
        self.radice = radice.resolve()
        self.semantico = semantico
        self.indice = indice
        self.cache = cache_miniature
        threading.Thread(target=pulisci_vecchie, args=(cache_miniature,), daemon=True).start()   # JPEG della 0.2
        self.estensioni = {e.lower() for e in estensioni}
        self.cfg = cfg
        self.lavori = None
        self.host_extra: set[str] = set()
        from .accesso import Sessioni
        self.sessioni = Sessioni()
        self.ascolto = "127.0.0.1"          # indirizzo su cui il server è stato avviato (avvia())
        self.porta = 8765
        self._lock_indice = LetturaScrittura()
        self._lock_aggiorna = threading.Lock()          # un aggiornamento della ricerca alla volta
        self.ultimo_contatto = time.time()              # ultima richiesta da una pagina aperta
        self.spegni = None                              # impostata da avvia(): chiude il server
        if cfg is not None:
            from .lavori import GestoreLavori
            self.lavori = GestoreLavori(cfg, al_termine=self.aggiorna_ricerca)

    # ---------------------------------------------------------------- famiglia
    @property
    def famiglia(self):
        """Il motore della sezione «Famiglia» (albero, volti, conferme), sulla radice dell'archivio in uso."""
        if self.cfg is None:
            raise RuntimeError("famiglia non disponibile senza configurazione")
        if getattr(self, "_famiglia", None) is None:
            from .famiglia import Famiglia
            cartella = self.cfg.cartella_db_volti or (self.cfg.cartella_dati / "volti")
            self._famiglia = Famiglia(cartella, self.radice, self.cfg["schede"]["cartella_txt"],
                                      escludi=self.cfg["archivio"]["salta_cartelle"],
                                      al_termine=lambda msg: self.aggiorna_ricerca(None, msg))
        self._famiglia.radice = self.radice
        return self._famiglia

    # ---------------------------------------------------------------- libro
    @property
    def libro(self):
        """La cartella di appoggio del libro (config `libro.cartella`, altrimenti Documenti/«Libro - foto scelte»)."""
        from .libro import Libro, cartella_predefinita
        c = ((self.cfg.dati.get("libro") if self.cfg else None) or {}).get("cartella") or ""
        if not c:
            c = cartella_predefinita()
            if self.nell_archivio(c) and self.cfg is not None:   # mai copie dentro l'archivio: finirebbero nella ricerca
                c = self.cfg.cartella_dati / "libro"
        return Libro(c)

    def cambia_cartella_libro(self, cartella: str) -> dict:
        """Cartella del libro scelta nella pagina (config `libro.cartella`, con copia .bak): mai dentro l'archivio."""
        from .config import imposta_valore
        from .libro import Libro
        p = Path(cartella.strip().strip('"')).expanduser()
        if not cartella.strip() or not p.is_absolute():
            raise ValueError("Scrivi il percorso completo della cartella (per esempio D:\\Libro Marco)")
        if self.nell_archivio(p):
            raise ValueError("La cartella del libro non può stare dentro l'archivio delle foto: scegline una fuori")
        p.mkdir(parents=True, exist_ok=True)
        self.cfg.dati.setdefault("libro", {})["cartella"] = str(p)
        if getattr(self.cfg, "file", None):
            imposta_valore(self.cfg.file, "libro", "cartella", str(p))
        return Libro(p).stato()

    # ---------------------------------------------------------------- foto
    def percorso_foto(self, fid: str) -> Path | None:
        """Percorso sicuro della foto: deve stare sotto la radice ed essere nell'indice."""
        if not fid or self.indice.scheda(fid) is None:
            return None
        p = (self.radice / fid).resolve()
        try:
            p.relative_to(self.radice)
        except ValueError:
            return None
        if p.suffix.lower() not in self.estensioni or not p.is_file():
            return None
        return p

    def nell_archivio(self, percorso: str | Path) -> bool:
        try:
            Path(percorso).resolve().relative_to(self.radice)
            return True
        except (ValueError, OSError):
            return False

    def rete(self, da_questo_computer: bool) -> dict:
        from .accesso import indirizzi_locali
        s = self.cfg["server"] if self.cfg else {}
        configurata = s.get("indirizzo", "127.0.0.1") not in ("127.0.0.1", "localhost")
        attiva = self.ascolto not in ("127.0.0.1", "localhost")
        return {"attiva": attiva, "configurata": configurata, "password": bool(s.get("password_hash")),
                "porta": self.porta, "da_questo_computer": da_questo_computer,
                "indirizzi": indirizzi_locali() if da_questo_computer else []}

    def info_pubblica(self) -> dict:
        s = (self.cfg.dati.get("servizio") if self.cfg else None) or {}
        m = self.cfg["modello"] if self.cfg else {}
        from .descrizione import Opzioni, etichetta
        prompt = etichetta(Opzioni.da_config(self.cfg).versione, Opzioni.da_config(self.cfg).lingua, Opzioni.da_config(self.cfg).profilo) if self.cfg else ""
        demo = Path(__file__).resolve().parent.parent / "examples" / "demo"
        from . import __version__
        from .motori import motore_in_uso
        return {"versione": __version__, "archivio": str(self.radice), "demo": str(demo) if demo.is_dir() else "",
                "in_demo": demo.is_dir() and self.radice == demo.resolve(),
                "archivio_mancante": not self.radice.is_dir(),      # spostato, rinominato o cancellato
                "motore": motore_in_uso(self.cfg) if self.cfg else "ollama", "modello": m.get("nome", ""),
                "prompt": prompt, "hardware": self.hardware(), "heic": self.heic(),
                "ollama_url": m.get("ollama_url", ""),
                "ollama_remoto": not any(h in m.get("ollama_url", "") for h in ("localhost", "127.0.0.1", "[::1]")),
                "url_acquisto": s.get("url_acquisto", ""), "url_donazioni": s.get("url_donazioni", ""),
                "lavori": self.lavori is not None}

    @staticmethod
    def heic() -> bool:
        from . import foto
        return foto.HEIC

    def hardware(self) -> dict:
        """Ultimo risultato di `python -m labellula verifica` e `prova` (dati/hardware.json), se c'è."""
        if not self.cfg:
            return {}
        f = self.cfg.cartella_dati / "hardware.json"
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        schede = ", ".join(f"{s['nome']} {s['vram_gb']} GB" for s in d.get("schede", []) if s.get("nome"))
        return {"verdetto": d.get("verdetto", ""), "consiglio": d.get("consiglio", ""), "schede": schede,
                "modello": d.get("modello_consigliato", ""), "prova": d.get("prova") or {}}

    # ----------------------------------------------------- aggiornare la ricerca
    def aggiorna_ricerca(self, cartella: Path | None = None, messaggio=print) -> None:
        """Ricostruisce l'indice per parole e aggiorna i vettori (solo quelli nuovi), poi li ricarica."""
        with self._lock_aggiorna:
            self._aggiorna_ricerca(cartella, messaggio)

    def _aggiorna_ricerca(self, cartella: Path | None, messaggio) -> None:
        from .indice import costruisci
        from .registro import NOME_FILE as REGISTRO
        cfg = self.cfg
        if cartella is not None:
            try:
                cartella.resolve().relative_to(self.radice)
            except ValueError:
                messaggio("La cartella è fuori dall'archivio: le nuove schede non entrano nella ricerca. "
                          "Usa «Imposta come archivio» per cercarle.")
                return
        dati = cfg.cartella_dati
        nuovo = dati / "indice.nuovo.sqlite3"
        messaggio("Aggiorno l'indice per parole…")
        registro = self.radice / REGISTRO if cfg["volti"]["attivo"] else None
        costruisci(self.radice, nuovo, cartella_txt=cfg["schede"]["cartella_txt"],
                   estensioni=cfg["archivio"]["estensioni"], salta_cartelle=cfg["archivio"]["salta_cartelle"],
                   registro_file=registro, avanzamento=messaggio)
        with self._lock_indice.scrivi():
            vecchio = self.indice
            vecchio.chiudi()                     # su Windows un file aperto non si può sostituire
            os.replace(nuovo, dati / "indice.sqlite3")
            self.indice = Indice(dati / "indice.sqlite3")
        try:
            from .semantico import ClientEmbedding, IndiceSemantico, costruisci as vettori
            messaggio("Aggiorno la ricerca per significato…")
            client = ClientEmbedding(cfg["modello"]["ollama_url"], cfg["modello"]["embedding"])
            vettori(dati / "indice.sqlite3", dati, client, avanzamento=messaggio)
            self.semantico = IndiceSemantico(dati, client)
        except Exception as ex:
            messaggio(f"Ricerca per significato non aggiornata: {ex}")
        messaggio("Ricerca aggiornata.")

    # ----------------------------------------------------- elaborazione remota
    def invia_suggerimento(self, corpo: dict, locale: bool, post=None) -> tuple[dict, int]:
        """Manda un suggerimento al servizio di Labellula, che apre una issue nel repository dei tester.
        Partono solo testo, email facoltativa, versione, sistema, motore e lingua; il codice dei crediti solo se
        chi scrive lo vuole e solo da questo computer (il relay lo scrive mascherato, con la nota del codice)."""
        import platform
        import requests
        from . import __version__
        from .motori import URL_REMOTO
        testo = str(corpo.get("testo") or "").strip()
        if len(testo) < 5:
            return {"errore": "Scrivi almeno qualche parola."}, HTTPStatus.BAD_REQUEST
        r = (self.cfg.dati.get("remoto") if self.cfg else None) or {}
        codice = str(r.get("codice") or "") if locale and corpo.get("con_codice") else ""
        m = self.cfg["modello"] if self.cfg else {}
        dati = {"testo": testo[:4000], "email": str(corpo.get("email") or "").strip()[:120],
                "versione": __version__, "sistema": f"{platform.system()} {platform.release()}"[:60],
                "motore": f"{m.get('motore', 'ollama')} {m.get('nome', '')}".strip()[:60],
                "lingua": str(corpo.get("lingua") or "")[:5]}
        try:
            risposta = (post or requests.post)(f"{(r.get('url') or URL_REMOTO).rstrip('/')}/v1/suggerimenti", json=dati,
                                               headers={"Authorization": f"Bearer {codice}"} if codice else {}, timeout=30)
            j = risposta.json()
        except Exception:
            return {"errore": "Il servizio non risponde: riprova più tardi (serve internet)."}, HTTPStatus.BAD_GATEWAY
        if risposta.status_code != 200:
            return {"errore": j.get("errore") or f"errore {risposta.status_code}"}, risposta.status_code
        return {"ok": True, "con_codice": bool(codice)}, HTTPStatus.OK

    def stato_remoto(self, verifica: bool = False) -> dict:
        """Motore in uso e, con un codice, crediti rimasti (chiedendoli al servizio solo se `verifica`)."""
        if not self.cfg:
            return {"attivo": False}
        from .motori import URL_REMOTO, motore_in_uso
        r = self.cfg.dati.get("remoto") or {}
        codice = str(r.get("codice") or "")
        out = {"attivo": motore_in_uso(self.cfg) == "remoto", "motore": motore_in_uso(self.cfg), "url": r.get("url") or URL_REMOTO,
               "codice": (codice[:8] + "…" + codice[-4:]) if codice else "", "crediti": None}
        if verifica:                      # stato pubblico: GPU accese, in pausa o spente, foto in coda
            try:
                import requests
                out["servizio"] = requests.get(f"{out['url'].rstrip('/')}/v1/servizio", timeout=8).json()
            except Exception:
                out["servizio"] = None
        if verifica and codice:
            from .motori import ErroreMotore, MotoreRemoto
            try:
                s = MotoreRemoto(out["url"], codice).stato()
                out.update(crediti=s.get("crediti"), lavoratori=s.get("lavoratori"), in_coda=s.get("in_coda"), scade=s.get("scade"))
            except ErroreMotore as ex:
                out["errore"] = str(ex)
        return out

    def imposta_remoto(self, codice: str, attiva: bool) -> dict:
        """Con `attiva`: prova il codice e, se è valido, lo salva e usa il motore remoto.
        Senza: torna a Ollama, o al solo processore se la scheda video non basta (il codice resta salvato)."""
        from .config import imposta_valore
        from .motori import URL_REMOTO, ErroreMotore, MotoreRemoto, ollama_di_casa
        r = self.cfg.dati.setdefault("remoto", {})
        s: dict = {}
        if attiva:
            codice = codice.strip().upper() or str(r.get("codice") or "")
            if not codice:
                return {"ok": False, "errore": "Scrivi il codice (LBL-XXXX-XXXX-XXXX)."}
            try:
                s = MotoreRemoto(r.get("url") or URL_REMOTO, codice).stato()
            except ErroreMotore as ex:
                return {"ok": False, "errore": str(ex)}
            r["codice"] = codice
            if self.cfg.file:
                imposta_valore(self.cfg.file, "remoto", "codice", codice)
        non_adatto = self.hardware().get("verdetto") == "insufficiente" and not ollama_di_casa(self.cfg)
        motore = "remoto" if attiva else "processore" if non_adatto else "ollama"
        self.cfg["modello"]["motore"] = motore
        if self.cfg.file:
            imposta_valore(self.cfg.file, "modello", "motore", motore)
        out = self.stato_remoto()
        out.update(ok=True, crediti=s.get("crediti"))
        return out

    # ----------------------------------------------------- correzioni a mano
    def correggi_scheda(self, fid: str, campi: dict) -> dict:
        """Corregge la scheda della foto `fid` e aggiorna la ricerca in sottofondo."""
        from .descrizione import file_scheda
        from .modifica import correggi
        foto = self.percorso_foto(fid)
        if foto is None:
            raise FileNotFoundError("foto non trovata")
        txt = file_scheda(foto, self.cfg["schede"]["cartella_txt"] if self.cfg else "_txt")
        if not txt.exists():
            raise FileNotFoundError("scheda non trovata")
        nuovi = correggi(txt, {k: v for k, v in campi.items() if v is not None})
        threading.Thread(target=self.aggiorna_ricerca, kwargs={"messaggio": lambda s: None},
                         name="labellula-correzione", daemon=True).start()
        return {"ok": True, "campi": nuovi}

    def ricorda_luogo(self, nome: str, spiegazione: str) -> dict:
        """Aggiunge a descrizione.luoghi_noti: il nome di una cartella e cosa significa (per le prossime schede)."""
        from .config import imposta_valore
        nome, spiegazione = " ".join(nome.split()), " ".join(spiegazione.split())
        if not nome or not spiegazione or len(nome) > 80 or len(spiegazione) > 200:
            raise ValueError("Scrivi il nome (come compare nelle cartelle) e cosa significa.")
        d = self.cfg.dati.setdefault("descrizione", {})
        noti = dict(d.get("luoghi_noti") or {})
        noti[nome] = spiegazione
        d["luoghi_noti"] = noti
        if self.cfg.file:
            imposta_valore(self.cfg.file, "descrizione", "luoghi_noti", noti)
        return {"ok": True, "luoghi_noti": noti}

    def cambia_archivio(self, radice: str) -> dict:
        """Scrive la nuova radice in config.yaml (con copia .bak) e ricostruisce la ricerca."""
        p = Path(radice)
        if not radice or not p.is_dir():
            raise FileNotFoundError(f"Cartella non trovata: {radice}")
        f = getattr(self.cfg, "file", None)
        if f and f.exists():
            testo = f.read_text(encoding="utf-8")
            (f.with_name(f.name + time.strftime(".bak-%Y%m%d-%H%M%S"))).write_text(testo, encoding="utf-8")
            nuovo, n = re.subn(r'(?m)^(\s*radice:\s*).*$', lambda m: m.group(1) + json.dumps(p.as_posix()), testo, 1)
            if n:
                f.write_text(nuovo, encoding="utf-8")
        self.cfg.dati["archivio"]["radice"] = str(p)
        self.radice = p.resolve()
        self.aggiorna_ricerca(None)
        return {"archivio": str(self.radice)}


def _filtri(q: dict) -> Filtri:
    return Filtri(
        testo=q.get("q", ""), categoria=q.get("categoria", ""),
        anno_da=int(q["anno_da"]) if q.get("anno_da") else None,
        anno_a=int(q["anno_a"]) if q.get("anno_a") else None,
        persona=q.get("persona", ""), strumento=q.get("strumento", ""), cartella=q.get("cartella", ""),
        da_verificare=q.get("verificare") == "1",
        risoluzione=q.get("risoluzione", ""), nitidezza=q.get("nitidezza", ""),
        ordine=q.get("ordine", ""),
    )


def crea_handler(app: Applicazione):
    class Handler(BaseHTTPRequestHandler):
        server_version = "Labellula"

        def log_message(self, fmt, *args):  # meno rumore nel terminale
            if "/api/" in (str(args[0]) if args else ""):
                sys.stderr.write("%s\n" % (fmt % args))

        def _json(self, dati, stato=HTTPStatus.OK):
            corpo = json.dumps(dati, ensure_ascii=False).encode("utf-8")
            self.send_response(stato)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(corpo)

        def _file(self, percorso: Path, tipo: str | None = None, cache_sec: int = 0):
            dati = percorso.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", tipo or mimetypes.guess_type(percorso.name)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(len(dati)))
            # pagina, script e stili: il browser ricontrolla sempre (dopo un aggiornamento niente versioni vecchie)
            self.send_header("Cache-Control", f"max-age={cache_sec}" if cache_sec else "no-cache")
            self.end_headers()
            self.wfile.write(dati)

        def _remoto(self) -> bool:
            from .accesso import e_locale
            return not e_locale(self.client_address[0])

        def _autorizzato(self) -> bool:
            """Da questo computer sempre; dalla rete solo con password impostata e sessione valida."""
            if not self._remoto():
                return True
            from .accesso import NOME_COOKIE, leggi_cookie  # noqa: F401
            if not (app.cfg and app.cfg["server"].get("password_hash")):
                return False
            return app.sessioni.valida(leggi_cookie(self.headers.get("Cookie")))

        def _html(self, testo: str, stato=HTTPStatus.OK, cookie: str | None = None, vai: str | None = None):
            corpo = testo.encode("utf-8")
            self.send_response(HTTPStatus.SEE_OTHER if vai else stato)
            if vai:
                self.send_header("Location", vai)
            if cookie:
                self.send_header("Set-Cookie", cookie)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(corpo)

        def _blocca_se_serve(self, percorso: str) -> bool:
            """Per le richieste dalla rete senza sessione: pagina di accesso, o pagina "chiusa". True = gestita."""
            if self._autorizzato():
                return False
            from .accesso import PAGINA_ACCESSO, PAGINA_CHIUSA
            if percorso in ("/marchio.svg",):
                return False
            if percorso.startswith("/api/") or percorso in ("/miniatura", "/foto"):
                self._json({"errore": "accesso richiesto"}, HTTPStatus.UNAUTHORIZED)
            elif not (app.cfg and app.cfg["server"].get("password_hash")):
                self._html(PAGINA_CHIUSA, HTTPStatus.FORBIDDEN)
            elif percorso == "/accesso":
                self._html(PAGINA_ACCESSO.format(errore=""))
            else:
                self._html("", vai="/accesso")
            return True

        def _host_ok(self) -> bool:
            import ipaddress
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0].lower().strip("[]")
            if host in HOST_AMMESSI or host in app.host_extra or host == "::1":
                return True
            if self._remoto() and app.ascolto not in ("127.0.0.1", "localhost"):
                try:                       # dalla rete: indirizzo IP diretto, o nome .local del computer
                    ipaddress.ip_address(host)
                    return True
                except ValueError:
                    if host.endswith(".local") or host.endswith(".lan"):
                        return True
            self._json({"errore": "host non ammesso"}, HTTPStatus.FORBIDDEN)
            return False

        def do_GET(self):
            if not self._host_ok():
                return
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            if self._blocca_se_serve(u.path):
                return
            app.ultimo_contatto = time.time()
            if u.path == "/api/vivo":                  # la pagina aperta dice ogni 20 s che c'è ancora
                return self._json({"ok": True})
            if u.path == "/esci":
                from .accesso import NOME_COOKIE
                return self._html("", cookie=f"{NOME_COOKIE}=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict", vai="/")
            try:
                with app._lock_indice.leggi():
                    return self._get(u, q)
            except (BrokenPipeError, ConnectionResetError):
                pass
            except FileNotFoundError as ex:
                self._json({"errore": str(ex)}, HTTPStatus.NOT_FOUND)
            except (ValueError, RuntimeError) as ex:
                self._json({"errore": self._messaggio(ex)}, HTTPStatus.CONFLICT)
            except Exception as ex:  # errore leggibile invece di una pagina vuota
                try:
                    self._json({"errore": self._messaggio(ex)}, HTTPStatus.INTERNAL_SERVER_ERROR)
                except Exception:
                    pass

        def _messaggio(self, ex: Exception) -> str:
            """Dalla rete niente dettagli interni (percorsi, moduli): solo il tipo di errore."""
            return str(ex) if not self._remoto() else f"errore interno ({type(ex).__name__})"

        def _get(self, u, q):
            if u.path == "/api/aggiornamento":
                from . import aggiornamenti
                attivo = bool(((app.cfg.dati.get("aggiornamenti") if app.cfg else None) or {}).get("controlla", True))
                return self._json(aggiornamenti.stato(app.cfg.cartella_dati if app.cfg else None, attivo))
            if u.path == "/api/info":
                info = app.indice.info()
                info["firma"] = FIRMA_AVVIO
                info["codice"] = str(Path(__file__).resolve().parent.parent)   # cartella di Labellula in uso
                rete = app.rete(not self._remoto())
                info["rete"] = rete
                info["riavvio_necessario"] = firma_codice() != FIRMA_AVVIO or rete["attiva"] != rete["configurata"]
                info["significato"] = app.semantico is not None
                info.update(app.info_pubblica())
                return self._json(info)
            if u.path == "/api/libro":
                return self._json(app.libro.stato())
            if u.path in ("/api/libro/miniatura", "/api/libro/foto"):
                from .libro import miniatura as miniatura_libro
                p = app.libro.percorso(q.get("nome", ""))
                dati = miniatura_libro(p) if u.path.endswith("miniatura") else p.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "image/jpeg" if u.path.endswith("miniatura")
                                 else mimetypes.guess_type(p.name)[0] or "application/octet-stream")
                self.send_header("Content-Length", str(len(dati)))
                self.send_header("Cache-Control", "max-age=300")
                self.end_headers()
                self.wfile.write(dati)
                return
            if u.path == "/api/famiglia":
                return self._json(app.famiglia.stato())
            if u.path == "/api/famiglia/lavoro":
                return self._json(app.famiglia.lavoro())
            if u.path == "/api/famiglia/gruppi":
                saltati = [int(x) for x in q.get("saltati", "").split(",") if x.strip().isdigit()]
                return self._json({"gruppi": app.famiglia.gruppi(min(int(q.get("n", 12)), 40), saltati)})
            if u.path == "/api/famiglia/controlla":
                return self._json(app.famiglia.controlla(min(int(q.get("n", 24)), 60)))
            if u.path == "/api/famiglia/confermati":
                return self._json(app.famiglia.volti_confermati(q.get("persona", ""), min(int(q.get("n", 120)), 500)))
            if u.path == "/api/famiglia/volto":
                dati = app.famiglia.volto_jpg(int(q.get("id", "0")), primo_piano=q.get("stile") == "primo_piano")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(dati)))
                self.send_header("Cache-Control", "max-age=86400")
                self.end_headers()
                self.wfile.write(dati)
                return
            if u.path == "/api/filtri":
                return self._json(app.indice.valori_filtri())
            if u.path == "/api/statistiche":
                return self._json(app.indice.statistiche())
            if u.path == "/api/cerca":
                return self._json(app.indice.cerca(_filtri(q), pagina=int(q.get("pagina", 1)),
                                                   semantico=app.semantico, modo=q.get("modo", "misto")))
            if u.path == "/api/simili":
                if app.semantico is None:
                    return self._json({"errore": "ricerca per significato non attiva"}, HTTPStatus.CONFLICT)
                r = app.indice.simili(q.get("id", ""), app.semantico)
                return self._json({"totale": len(r), "pagina": 1, "per_pagina": len(r), "modo": "simili",
                                   "risultati": r})
            if u.path == "/api/esporta.csv":
                righe = app.indice.tutte(_filtri(q), semantico=app.semantico, modo=q.get("modo", "misto"))
                buf = io.StringIO()
                w = csv.DictWriter(buf, fieldnames=CAMPI_CSV, extrasaction="ignore", delimiter=";")
                w.writeheader()
                w.writerows(righe)
                corpo = ("﻿" + buf.getvalue()).encode("utf-8")   # BOM: Excel riconosce l'UTF-8
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="labellula_risultati.csv"')
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)
                return
            if u.path == "/api/scheda":
                s = app.indice.scheda(q.get("id", ""))
                return self._json(s) if s else self._json({"errore": "non trovata"}, HTTPStatus.NOT_FOUND)
            if u.path == "/api/cartelle":
                from .lavori import elenca_cartelle
                percorso = q.get("percorso", "")
                if self._remoto():          # dalla rete si sfoglia solo l'archivio, non tutto il disco
                    percorso = percorso or str(app.radice)
                    if not app.nell_archivio(percorso):
                        return self._json({"errore": "dalla rete si vedono solo le cartelle dell'archivio"},
                                          HTTPStatus.FORBIDDEN)
                r = elenca_cartelle(percorso, app.estensioni,
                                    app.cfg["schede"]["cartella_txt"] if app.cfg else "_txt")
                if self._remoto() and Path(r["percorso"]).resolve() == app.radice:
                    r["padre"] = None
                return self._json(r)
            if u.path == "/api/conta":
                if not app.lavori:
                    return self._json({"errore": "lavori non disponibili"}, HTTPStatus.CONFLICT)
                if self._remoto() and not app.nell_archivio(q.get("percorso", "")):
                    return self._json({"errore": "dalla rete si lavora solo dentro l'archivio"},
                                      HTTPStatus.FORBIDDEN)
                percorso = Path(q.get("percorso", ""))
                risposta = app.lavori.conta(percorso, q.get("rifai") == "1", q.get("aggiorna") == "1",
                                            q.get("processore") == "1")
                try:
                    percorso.resolve().relative_to(app.radice)
                    risposta["in_archivio"] = True
                except (ValueError, OSError):
                    risposta["in_archivio"] = False
                risposta["in_demo"] = app.info_pubblica().get("in_demo", False)
                return self._json(risposta)
            if u.path == "/api/modelli":
                from .lavori import modelli_visione
                return self._json({"attuale": app.cfg["modello"]["nome"] if app.cfg else "",
                                   "modelli": modelli_visione(app.cfg["modello"]["ollama_url"]) if app.cfg else []})
            if u.path == "/api/lavoro":
                return self._json(app.lavori.stato() if app.lavori else {"attivo": False})
            if u.path == "/api/remoto":
                return self._json(app.stato_remoto(verifica=q.get("verifica") == "1" and not self._remoto()))
            if u.path == "/api/chiedi":
                if not app.cfg:
                    return self._json({"errore": "non disponibile"}, HTTPStatus.CONFLICT)
                from .domande import chiedi
                try:
                    return self._json(chiedi(q.get("q", ""), app.indice, app.semantico, app.cfg))
                except ValueError as ex:
                    return self._json({"errore": str(ex)}, HTTPStatus.BAD_REQUEST)
                except Exception as ex:
                    return self._json({"errore": "il modello per le domande non risponde: " + self._messaggio(ex)},
                                      HTTPStatus.BAD_GATEWAY)
            if u.path in ("/miniatura", "/foto"):
                p = app.percorso_foto(q.get("id", ""))
                if p is None:
                    return self._json({"errore": "foto non trovata"}, HTTPStatus.NOT_FOUND)
                if u.path == "/foto":
                    if p.suffix.lower() in (".heic", ".heif"):     # i browser (tranne Safari) non mostrano l'HEIC
                        return self._file(miniatura(p, app.cache, q["id"], INTERA), "image/webp", cache_sec=86400)
                    return self._file(p)
                lato = PANNELLO if q.get("lato") in ("1280", "1600") else GRIGLIA   # INTERA solo per le HEIC
                return self._file(miniatura(p, app.cache, q["id"], lato), "image/webp", cache_sec=86400)
            # file statici dell'interfaccia
            nome = "index.html" if u.path in ("", "/") else u.path.lstrip("/")
            f = (WEB / nome).resolve()
            if f.parent == WEB.resolve() and f.is_file():
                return self._file(f)
            return self._json({"errore": "non trovato"}, HTTPStatus.NOT_FOUND)

        def do_POST(self):
            if not self._host_ok():
                return
            u0 = urlparse(self.path).path
            if u0 == "/accesso" and self._remoto():
                return self._accesso()
            if self._blocca_se_serve(u0):
                return
            if self.headers.get("X-Labellula") != "1":
                return self._json({"errore": "richiesta non ammessa"}, HTTPStatus.FORBIDDEN)
            if not app.lavori:
                return self._json({"errore": "lavori non disponibili"}, HTTPStatus.CONFLICT)
            try:
                n = int(self.headers.get("Content-Length") or 0)
                corpo = json.loads(self.rfile.read(n) or b"{}") if n else {}
                u = urlparse(self.path)
                if self._remoto() and u.path in SOLO_DA_QUESTO_COMPUTER:
                    return self._json({"errore": "si imposta solo dal computer con Labellula"}, HTTPStatus.FORBIDDEN)
                if u.path == "/api/suggerimento":
                    return self._json(*app.invia_suggerimento(corpo, locale=not self._remoto()))
                if u.path == "/api/lavoro":
                    if self._remoto() and not app.nell_archivio(str(corpo.get("cartella", ""))):
                        return self._json({"errore": "dalla rete si descrivono solo cartelle dell'archivio"},
                                          HTTPStatus.FORBIDDEN)
                    return self._json(app.lavori.avvia(str(corpo.get("cartella", "")), bool(corpo.get("rifai")),
                                                       int(corpo.get("limite") or 0), bool(corpo.get("aggiorna")),
                                                       str(corpo.get("modello") or ""), bool(corpo.get("a_lotti")),
                                                       bool(corpo.get("processore"))))
                if u.path == "/api/lavoro/ferma":
                    return self._json(app.lavori.ferma(bool(corpo.get("subito"))))
                if u.path == "/api/ollama/prova":
                    from .ollama_rete import prova
                    return self._json(prova(str(corpo.get("indirizzo", ""))))
                if u.path == "/api/ollama":
                    if app.lavori.stato().get("attivo"):
                        return self._json({"errore": "aspetta la fine del lavoro in corso"}, HTTPStatus.CONFLICT)
                    from .ollama_rete import applica
                    r = applica(app.cfg, str(corpo.get("indirizzo", "")), str(corpo.get("modello", "")))
                    if r.get("ok") and app.semantico is not None:   # anche la ricerca per significato usa quell'Ollama
                        from .semantico import ClientEmbedding
                        app.semantico.client = ClientEmbedding(r["url"], app.cfg["modello"]["embedding"])
                    return self._json(r)
                if u.path == "/api/lingua":
                    from .config import imposta_valore
                    from .descrizione import LINGUE
                    lingua = str(corpo.get("lingua", ""))
                    if lingua not in LINGUE:
                        return self._json({"errore": "lingua non disponibile"}, HTTPStatus.CONFLICT)
                    for sezione in ("descrizione", "interfaccia"):
                        app.cfg.dati.setdefault(sezione, {})["lingua"] = lingua
                        if app.cfg.file:
                            imposta_valore(app.cfg.file, sezione, "lingua", lingua)
                    return self._json({"ok": True, "lingua": lingua})
                if u.path == "/api/spegni":
                    if app.lavori.stato().get("attivo"):
                        return self._json({"errore": "c'è un lavoro in corso: fermalo prima di chiudere"},
                                          HTTPStatus.CONFLICT)
                    self._json({"ok": True})
                    if app.spegni:
                        threading.Timer(0.5, app.spegni).start()
                    return
                if u.path == "/api/scheda/correggi":
                    return self._json(app.correggi_scheda(str(corpo.get("id", "")), dict(corpo.get("campi") or {})))
                if u.path == "/api/luoghi_noti":
                    return self._json(app.ricorda_luogo(str(corpo.get("nome", "")), str(corpo.get("spiegazione", ""))))
                if u.path == "/api/remoto":
                    if app.lavori.stato().get("attivo"):
                        return self._json({"errore": "aspetta la fine del lavoro in corso"}, HTTPStatus.CONFLICT)
                    return self._json(app.imposta_remoto(str(corpo.get("codice", "")), bool(corpo.get("attiva", True))))
                if u.path == "/api/libro/aggiungi":
                    fid = str(corpo.get("id", ""))
                    src = app.percorso_foto(fid)
                    if src is None:
                        raise FileNotFoundError("Foto non trovata nell'archivio")
                    s = app.indice.scheda(fid) or {}
                    r = app.libro.aggiungi(src, id_foto=fid, data=s.get("data") or "", didascalia=s.get("titolo") or "")
                    return self._json({**r, "ids": sorted(app.libro.ids())})
                if u.path == "/api/libro/togli":
                    r = app.libro.togli(str(corpo.get("nome", "")), str(corpo.get("id", "")))
                    return self._json({**r, "ids": sorted(app.libro.ids())})
                if u.path == "/api/libro/stampa":
                    return self._json(app.libro.prepara_stampa())
                if u.path == "/api/libro/cartella":
                    return self._json(app.cambia_cartella_libro(str(corpo.get("cartella", ""))))
                if u.path == "/api/libro/importa":
                    c = str(corpo.get("cartella_libro", "")).strip().strip('"')
                    if not c or not Path(c).is_dir():
                        raise FileNotFoundError(f"Cartella del Libro del tempo non trovata: {c}")
                    return self._json(app.libro.importa_scelta(Path(c)))
                if u.path == "/api/libro/apri":
                    c = app.libro.cartella
                    c.mkdir(parents=True, exist_ok=True)
                    if sys.platform.startswith("win"):
                        os.startfile(str(c))  # noqa: S606 - solo dal computer con Labellula
                    else:
                        import subprocess
                        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(c)])
                    return self._json({"ok": True})
                if u.path == "/api/famiglia/albero":
                    return self._json({"albero": app.famiglia.salva_albero(corpo.get("albero") or {})})
                if u.path == "/api/famiglia/conferma":
                    return self._json({"conteggi": app.famiglia.conferma(corpo.get("volti") or [],
                                                                         str(corpo.get("persona") or ""))})
                if u.path == "/api/famiglia/conferma_gruppo":
                    return self._json(app.famiglia.conferma_gruppo(corpo.get("membri") or [], corpo.get("accettati") or [],
                                                                   corpo.get("esclusi") or [],
                                                                   str(corpo.get("persona") or "")))
                if u.path == "/api/famiglia/lavoro":
                    return self._json(app.famiglia.avvia(str(corpo.get("tipo", ""))))
                if u.path == "/api/famiglia/lavoro/ferma":
                    return self._json(app.famiglia.ferma())
                if u.path == "/api/rete":
                    return self._json(self._imposta_rete(corpo))
                if u.path == "/api/archivio":
                    if app.lavori.stato().get("attivo"):
                        return self._json({"errore": "aspetta la fine del lavoro in corso"}, HTTPStatus.CONFLICT)
                    return self._json(app.cambia_archivio(str(corpo.get("radice", ""))))
                return self._json({"errore": "funzione non disponibile in questo server: chiudi e riapri Labellula"},
                                  HTTPStatus.NOT_FOUND)
            except (FileNotFoundError, RuntimeError, ValueError) as ex:
                return self._json({"errore": str(ex)}, HTTPStatus.CONFLICT)
            except Exception as ex:
                return self._json({"errore": self._messaggio(ex)}, HTTPStatus.INTERNAL_SERVER_ERROR)

        def _accesso(self):
            from urllib.parse import parse_qs as pq
            from .accesso import DURATA_SESSIONE, NOME_COOKIE, PAGINA_ACCESSO, verifica_password
            ip = self.client_address[0]
            n = min(int(self.headers.get("Content-Length") or 0), 4096)
            password = pq(self.rfile.read(n).decode("utf-8", "replace")).get("password", [""])[0]
            attesa = app.sessioni.attesa(ip)
            if attesa:
                return self._html(PAGINA_ACCESSO.format(errore=f"Troppi tentativi: riprova tra {attesa} secondi."),
                                  HTTPStatus.TOO_MANY_REQUESTS)
            memorizzata = (app.cfg["server"].get("password_hash") if app.cfg else "") or ""
            if memorizzata and verifica_password(password, memorizzata):
                app.sessioni.riuscito(ip)
                token = app.sessioni.crea()
                return self._html("", vai="/", cookie=f"{NOME_COOKIE}={token}; Path=/; Max-Age={DURATA_SESSIONE}; "
                                                    "HttpOnly; SameSite=Strict")
            app.sessioni.errore(ip)
            time.sleep(1)
            return self._html(PAGINA_ACCESSO.format(errore="Password sbagliata."), HTTPStatus.UNAUTHORIZED)

        def _imposta_rete(self, corpo: dict) -> dict:
            from .accesso import impronta, password_valida
            from .config import imposta_valore
            attiva = bool(corpo.get("attiva"))
            password = str(corpo.get("password") or "")
            s = app.cfg["server"]
            if attiva:
                if password:
                    motivo = password_valida(password)
                    if motivo:
                        return {"ok": False, "errore": motivo}
                    h = impronta(password)
                    s["password_hash"] = h
                    if app.cfg.file:
                        imposta_valore(app.cfg.file, "server", "password_hash", h)
                    app.sessioni.chiudi_tutte()
                elif not s.get("password_hash"):
                    return {"ok": False, "errore": "Scegli una password (almeno 8 caratteri)."}
            s["indirizzo"] = "0.0.0.0" if attiva else "127.0.0.1"
            if app.cfg.file:
                imposta_valore(app.cfg.file, "server", "indirizzo", s["indirizzo"])
            r = app.rete(True)
            r["ok"] = True
            r["riavvio"] = r["attiva"] != r["configurata"]
            return r

    return Handler


def sorveglia_chiusura(app: Applicazione, minuti: float, stampa=print) -> bool:
    """Vero se il server può chiudersi da solo: nessuna pagina da `minuti`, nessun lavoro, niente rete di casa
    (con il telefono attivo il server resta acceso: chi lo usa dalla rete non ha un'icona per riaprirlo)."""
    if minuti <= 0 or app.ascolto not in ("127.0.0.1", "localhost"):
        return False
    if app.lavori and app.lavori.stato().get("attivo"):
        app.ultimo_contatto = time.time()          # dopo un lavoro lungo si riparte da adesso
        return False
    return time.time() - app.ultimo_contatto > minuti * 60


def avvia(app: Applicazione, indirizzo: str = "127.0.0.1", porta: int = 8765, apri_browser: bool = True,
          chiusura_minuti: float = CHIUSURA_AUTOMATICA_MINUTI):
    srv = ThreadingHTTPServer((indirizzo, porta), crea_handler(app))
    app.ascolto, app.porta = indirizzo, porta
    app.spegni = srv.shutdown
    app.ultimo_contatto = time.time()

    def sorveglia():
        while True:
            time.sleep(15)
            if sorveglia_chiusura(app, chiusura_minuti):
                print(f"Nessuna pagina di Labellula aperta da {chiusura_minuti:g} minuti: chiudo il server "
                      "(si riapre con l'icona).", flush=True)
                srv.shutdown()
                return
    threading.Thread(target=sorveglia, name="labellula-chiusura", daemon=True).start()
    url = f"http://{'localhost' if indirizzo in ('127.0.0.1', '0.0.0.0') else indirizzo}:{porta}/"
    if indirizzo not in ("127.0.0.1", "localhost"):
        import socket
        app.host_extra |= {indirizzo, socket.gethostname().lower()}
        try:
            app.host_extra.add(socket.gethostbyname(socket.gethostname()))
        except OSError:
            pass
    from . import __version__
    print(f"Labellula {__version__} è in ascolto su {url}  (Ctrl+C per fermare)", flush=True)
    if indirizzo != "127.0.0.1":
        from .accesso import indirizzi_locali
        con_password = bool(app.cfg and app.cfg["server"].get("password_hash"))
        print("Accesso dalla rete: " + ("attivo, con password. Dal telefono: "
              + ", ".join(f"http://{ip}:{porta}" for ip in indirizzi_locali()) if con_password
              else "il server ascolta sulla rete ma senza password nessuno può entrare."), flush=True)
    if apri_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nServer fermato.")
    finally:
        srv.server_close()
        print("Labellula chiusa.", flush=True)
