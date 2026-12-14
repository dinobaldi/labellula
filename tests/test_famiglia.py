"""Sezione «Famiglia»: albero guidato, conferme dei volti, gruppi «Chi è?», controllo e schede aggiornate.

Archivio sintetico: tre persone (impronte simili tra loro, diverse dalle altre) in più cartelle, con foto vere
(piccole) perché i ritagli dei volti funzionino, e un estraneo che compare una volta sola."""
import json
import sqlite3
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import numpy as np
from PIL import Image

from labellula.famiglia import Famiglia, normalizza_albero, normalizza_nascita
from labellula.volti import SCHEMA

PERSONE = {"anna": 0, "piero": 1, "lia": 2}


def _archivio(base: Path):
    """Foto e volti sintetici: 3 persone × 4 cartelle × 3 foto, un volto ciascuna, più un estraneo."""
    rng = np.random.default_rng(3)
    centri = rng.normal(size=(4, 128))
    arch = base / "arch"
    db = sqlite3.connect(base / "volti" / "volti.sqlite")
    db.executescript(SCHEMA)
    k = 0
    for nome, q in list(PERSONE.items()) + [("estraneo", 3)]:
        cartelle = 1 if nome == "estraneo" else 4
        for c in range(cartelle):
            cart = arch / f"2015-0{c + 1}-10 gita {nome if c == 0 else 'mare'}"
            (cart / "_txt").mkdir(parents=True, exist_ok=True)
            for f in range(3):
                k += 1
                p = cart / f"IMG_{k:04d}.jpg"
                Image.new("RGB", (400, 300), (40 * q, 90, 140)).save(p, "JPEG")
                (cart / "_txt" / f"IMG_{k:04d}.txt").write_text(
                    "TITOLO: Una persona\nDESCRIZIONE: Una persona in gita.\nPERSONE: una persona\n\n---\n"
                    f"File: IMG_{k:04d}.jpg\nData: 10/0{c + 1}/2015 10:00 (da EXIF)\n", encoding="utf-8")
                cur = db.execute("INSERT INTO foto(percorso,chiave,byte,data,fonte_data,larghezza,altezza,n_volti)"
                                 " VALUES(?,?,?,?,?,?,?,1)", (str(p), f"img_{k:04d}.jpg|{k}", k,
                                                              f"2015-0{c + 1}-10", "exif", 400, 300))
                v = centri[q] + rng.normal(scale=0.45, size=128)
                db.execute("INSERT INTO volto(foto_id,n,x,y,l,a,punteggio,nitidezza,impronta) VALUES(?,?,?,?,?,?,?,?,?)",
                           (cur.lastrowid, 0, 120, 80, 100, 110, 0.95, 300.0, v.astype("float32").tobytes()))
    db.commit()
    db.close()
    return arch


def _volti_di(cartella_volti: Path, nome: str) -> list[int]:
    db = sqlite3.connect(cartella_volti / "volti.sqlite")
    try:
        return [v for (v,) in db.execute("SELECT v.id FROM volto v JOIN foto f ON f.id = v.foto_id "
                                         "WHERE f.percorso LIKE ? ORDER BY v.id",
                                         (f"%{nome}%",))]
    finally:
        db.close()


def _aspetta(fam: Famiglia, secondi=60):
    t0 = time.time()
    while fam.lavoro().get("attivo"):
        if time.time() - t0 > secondi:
            raise AssertionError("lavoro troppo lungo")
        time.sleep(0.05)
    return fam.lavoro()


ALBERO = {"io": "anna", "persone": [
    {"id": "anna", "nome": "Anna", "cognome": "Rossi", "sesso": "F", "nato_testo": "1980"},
    {"id": "piero", "nome": "Piero", "sesso": "M", "nato_testo": "12/03/2008"},
    {"id": "lia", "nome": "Lia", "sesso": "F", "nato_testo": "2010"}],
    "legami": [{"tipo": "genitore", "genitore": "anna", "figlio": "piero"},
               {"tipo": "genitore", "genitore": "anna", "figlio": "lia"}],
    "domande": {"io": "fatto", "figli": "fatto", "inventata": "fatto"}}


class TestNormalizza(unittest.TestCase):
    def test_nascita(self):
        self.assertEqual(normalizza_nascita("1974"), ("1974-01-01", True))
        self.assertEqual(normalizza_nascita("04/05/1974"), ("1974-05-04", False))
        self.assertEqual(normalizza_nascita("1974-05-04"), ("1974-05-04", False))
        self.assertEqual(normalizza_nascita("08/1982"), ("1982-08-01", True))
        self.assertEqual(normalizza_nascita(""), (None, False))
        for male in ("ieri", "3000", "31/02/2000", "1700"):
            with self.assertRaises(ValueError):
                normalizza_nascita(male)

    def test_albero(self):
        al, rin = normalizza_albero(ALBERO)
        anna = al["persone"][0]
        self.assertEqual(anna["etichetta"], "Anna Rossi")
        self.assertEqual(anna["parola"], "anna")
        self.assertEqual((anna["nato"], anna["nato_incerto"]), ("1980-01-01", True))
        self.assertEqual(al["io"], "anna")
        self.assertEqual(al["domande"], {"io": "fatto", "figli": "fatto"})
        self.assertEqual(rin, {})
        # id generato dal nome, doppioni di id risolti
        al2, _ = normalizza_albero({"persone": [{"nome": "Nonna Rosa"}, {"nome": "Rosa", "id": "nonna_rosa"}]})
        self.assertEqual([p["id"] for p in al2["persone"]], ["nonna_rosa", "nonna_rosa_2"])
        # legami verso persone che non ci sono più: tolti; doppioni: tolti
        al3, _ = normalizza_albero({"persone": [{"id": "a", "nome": "A"}, {"id": "b", "nome": "B"}],
                                    "legami": [{"tipo": "unione", "a": "a", "b": "b"}, {"tipo": "unione", "a": "b", "b": "a"},
                                               {"tipo": "genitore", "genitore": "a", "figlio": "x"}]})
        self.assertEqual(len(al3["legami"]), 1)
        # rinomina: «Piero» diventa «Pierino»
        vecchio, _ = normalizza_albero(ALBERO)
        nuovo = json.loads(json.dumps(vecchio))
        nuovo["persone"][1]["etichetta"] = "Pierino"
        _, rin = normalizza_albero(nuovo, vecchio)
        self.assertEqual(rin, {"Piero": "Pierino"})

    def test_errori(self):
        for male in ({"persone": [{"nome": ""}]},
                     {"persone": [{"nome": "Anna"}, {"nome": "anna"}]},
                     {"persone": [{"nome": "Altro"}]},
                     {"persone": [{"nome": "A;B"}]},
                     {"persone": [{"id": "a", "nome": "A"}], "legami": [{"tipo": "unione", "a": "a", "b": "a"}]},
                     {"persone": [{"id": "a", "nome": "A"}, {"id": "b", "nome": "B"}],
                      "legami": [{"tipo": "genitore", "genitore": "a", "figlio": "b"},
                                 {"tipo": "genitore", "genitore": "b", "figlio": "a"}]},
                     {"persone": [{"id": "a", "nome": "A"}], "legami": [{"tipo": "cugino", "a": "a", "b": "a"}]},
                     {"persone": "no"}):
            with self.assertRaises(ValueError, msg=str(male)):
                normalizza_albero(male)


class TestFamiglia(unittest.TestCase):
    def setUp(self):
        # su Windows un lavoro in sottofondo può tenere aperto volti.sqlite per un attimo: la pulizia non deve fallire
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        base = Path(self.tmp.name)
        (base / "volti").mkdir()
        self.arch = _archivio(base)
        self.cv = base / "volti"
        self.fam = Famiglia(self.cv, self.arch)

    def tearDown(self):
        self.tmp.cleanup()

    def test_vuota(self):
        f = Famiglia(Path(self.tmp.name) / "nuova", self.arch)
        s = f.stato()
        self.assertEqual(s["albero"]["persone"], [])
        self.assertIsNone(s["volti"])
        with self.assertRaises(FileNotFoundError):
            f.gruppi()
        with self.assertRaises(ValueError):
            f.avvia("schede")

    def test_flusso_completo(self):
        fam = self.fam
        al = fam.salva_albero(ALBERO)
        self.assertTrue((self.cv / "albero.json").exists())
        s = fam.stato()
        self.assertEqual(s["volti"]["foto"], 39)
        self.assertEqual(s["volti"]["foto_archivio"], 39)
        self.assertEqual(s["parentele"], {"Anna Rossi": "", "Piero": "figlio", "Lia": "figlia"})
        # «Chi è?»: tre gruppi (le tre persone), l'estraneo (una cartella sola) no
        g = fam.gruppi(min_volti=6)
        self.assertEqual(len(g), 3)
        self.assertTrue(all(x["volti"] == 12 and x["cartelle"] == 4 for x in g))
        piero = set(_volti_di(self.cv, "piero")) | set(_volti_di(self.cv, "mare")) & set()   # noqa: F841
        # il gruppo di Piero: quello che contiene il suo primo volto
        primo_piero = _volti_di(self.cv, "gita piero")[0]
        gp = next(x for x in g if primo_piero in x["membri"])
        camp = [c["volto"] for c in gp["campioni"]]
        r = fam.conferma_gruppo(gp["membri"], camp[:-1], camp[-1:], "Piero")
        self.assertGreaterEqual(r["confermati"], len(camp) - 1)
        self.assertNotIn(camp[-1], fam.conferme()["Piero"])
        # dopo la conferma Piero non è più un gruppo senza nome
        g2 = fam.gruppi(min_volti=6)
        self.assertEqual(len(g2), 2)
        self.assertFalse(any(primo_piero in x["membri"] for x in g2))
        # gli altri due gruppi: Anna e Lia
        for nome, etichetta in (("gita anna", "Anna Rossi"), ("gita lia", "Lia")):
            v = _volti_di(self.cv, nome)[0]
            gx = next(x for x in g2 if v in x["membri"])
            fam.conferma_gruppo(gx["membri"], [c["volto"] for c in gx["campioni"]], [], etichetta)
        self.assertEqual(fam.gruppi(min_volti=6), [])
        # l'estraneo: «non è di famiglia»
        est = _volti_di(self.cv, "estraneo")
        fam.conferma(est, "Altro")
        with self.assertRaises(ValueError):
            fam.conferma(est, "Sconosciuto")
        # controllo: serve prima il riconoscimento
        self.assertTrue(fam.controlla()["da_calcolare"])
        fam.avvia("riconosci")
        l = _aspetta(fam)
        self.assertEqual(l["fase"], "finito", l)
        self.assertGreaterEqual(l["esito"]["Piero"], 11)
        c = fam.controlla()
        self.assertFalse(c["da_calcolare"])
        for voce in c["voci"]:
            self.assertIn(voce["previsione"], ("Anna Rossi", "Piero", "Lia"))
        # schede: nomi e parentele
        aggiornata = []
        fam.al_termine = lambda msg: aggiornata.append(True)
        fam.avvia("schede")
        l = _aspetta(fam)
        self.assertEqual(l["fase"], "finito", l)
        self.assertTrue(aggiornata)
        txt = next((self.arch / "2015-02-10 gita mare").glob("_txt/*.txt"))
        righe = [r for r in txt.read_text(encoding="utf-8").splitlines() if r.startswith("Persone riconosciute:")]
        self.assertEqual(len(righe), 1)
        self.assertTrue(any(x in righe[0] for x in ("Piero (figlio, 6 anni)", "Lia (figlia, circa 5 anni)",
                                                   "Anna Rossi (circa 35 anni)")), righe[0])
        est_txt = next((self.arch / "2015-01-10 gita estraneo").glob("_txt/*.txt"))
        self.assertNotIn("Persone riconosciute", est_txt.read_text(encoding="utf-8"))
        self.assertTrue((self.arch / "labellula_identita.json").exists())
        s = fam.stato()
        self.assertEqual(s["riconosciuti"].get("Piero"), 12)
        self.assertIn("Piero", s["avatar"])
        # ritaglio del volto
        jpg = fam.volto_jpg(primo_piero)
        self.assertEqual(jpg[:2], b"\xff\xd8")
        self.assertTrue((self.cv / "ritagli" / f"{primo_piero}.jpg").exists())
        # rinomina: le conferme seguono il nuovo nome; persona tolta: conferme tolte
        al = fam.albero()
        al["persone"][1]["etichetta"] = "Pierino"
        al["persone"] = [p for p in al["persone"] if p["id"] != "lia"]
        fam.salva_albero(al)
        conf = fam.conferme()
        self.assertIn("Pierino", conf)
        self.assertNotIn("Piero", conf)
        self.assertNotIn("Lia", conf)
        self.assertIn("Altro", conf)
        self.assertTrue(list(self.cv.glob("albero.bak-*.json")))

    def test_un_lavoro_alla_volta(self):
        self.fam.salva_albero(ALBERO)
        self.fam.conferma(_volti_di(self.cv, "gita piero")[:3], "Piero")
        self.fam.avvia("riconosci")
        try:
            with self.assertRaises(RuntimeError):
                self.fam.avvia("riconosci")
        finally:
            _aspetta(self.fam)
        with self.assertRaises(ValueError):
            self.fam.avvia("cancella")


class TestFamigliaServer(unittest.TestCase):
    """Le richieste della pagina «Famiglia» passano dal server con le stesse protezioni delle altre."""

    @classmethod
    def setUpClass(cls):
        from labellula.config import PREDEFINITI, Config, _unisci
        from labellula.indice import Indice, costruisci
        from labellula.server import Applicazione, crea_handler
        cls.tmp = tempfile.TemporaryDirectory()
        base = Path(cls.tmp.name)
        (base / "volti").mkdir()
        cls.arch = _archivio(base)
        dati = base / "dati"
        dati.mkdir()
        costruisci(cls.arch, dati / "indice.sqlite3", estensioni=[".jpg"], avanzamento=lambda *a: None)
        cls.cfg = Config(dati=_unisci(PREDEFINITI, {"archivio": {"radice": str(cls.arch)}, "dati": {"cartella": str(dati)},
                                                    "volti": {"cartella_db": str(base / "volti")}}), cartella_base=base)
        cls.app = Applicazione(cls.arch, Indice(dati / "indice.sqlite3"), dati / "miniature", [".jpg"], cfg=cls.cfg)
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), crea_handler(cls.app))
        cls.url = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.app.indice.chiudi()
        cls.tmp.cleanup()

    def chiama(self, percorso, corpo=None, intestazione=True, grezzo=False):
        h = {"Host": "localhost"}
        if corpo is not None:
            h["Content-Type"] = "application/json"
            if intestazione:
                h["X-Labellula"] = "1"
        req = urllib.request.Request(self.url + percorso, headers=h,
                                     data=None if corpo is None else json.dumps(corpo).encode())
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                dati = r.read()
                return r.status, (dati if grezzo else json.loads(dati or b"{}"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def test_api(self):
        st, r = self.chiama("/api/famiglia")
        self.assertEqual(st, 200)
        self.assertEqual(r["volti"]["foto"], 39)
        st, r = self.chiama("/api/famiglia/albero", {"albero": ALBERO}, intestazione=False)
        self.assertEqual(st, 403)                         # senza l'intestazione della pagina: rifiutata
        st, r = self.chiama("/api/famiglia/albero", {"albero": {"persone": [{"nome": ""}]}})
        self.assertEqual(st, 409)
        self.assertIn("nome", r["errore"])
        st, r = self.chiama("/api/famiglia/albero", {"albero": ALBERO})
        self.assertEqual(st, 200)
        self.assertEqual(len(r["albero"]["persone"]), 3)
        st, r = self.chiama("/api/famiglia/gruppi?n=5")
        self.assertEqual(st, 200)
        self.assertEqual(len(r["gruppi"]), 3)
        v = r["gruppi"][0]["campioni"][0]["volto"]
        st, jpg = self.chiama(f"/api/famiglia/volto?id={v}", grezzo=True)
        self.assertEqual((st, jpg[:2]), (200, b"\xff\xd8"))
        st, r = self.chiama("/api/famiglia/volto?id=999999")
        self.assertEqual(st, 404)
        st, r = self.chiama("/api/famiglia/conferma", {"volti": [v], "persona": "Piero"})
        self.assertEqual((st, r["conteggi"]), (200, {"Piero": 1}))
        st, r = self.chiama("/api/famiglia/conferma", {"volti": [v], "persona": "Nessuno"})
        self.assertEqual(st, 409)
        st, r = self.chiama("/api/famiglia/controlla")
        self.assertEqual((st, r["da_calcolare"]), (200, True))
        st, r = self.chiama("/api/famiglia/lavoro", {"tipo": "riconosci"})
        self.assertEqual(st, 200)
        _aspetta(self.app.famiglia)
        st, r = self.chiama("/api/famiglia/controlla")
        self.assertEqual((st, r["da_calcolare"]), (200, False))
        st, r = self.chiama("/api/famiglia/lavoro", {"tipo": "sconosciuto"})
        self.assertEqual(st, 409)
        st, r = self.chiama("/famiglia.html", grezzo=True)
        self.assertEqual(st, 200)
        self.assertIn(b'data-vista="grafico"', r)       # albero grafico con le linee, oltre all'elenco
        self.assertIn(b'id="avviso-volti"', r)          # avviso: volti solo in locale, niente scheda video, consenso
        st, js = self.chiama("/famiglia.js", grezzo=True)
        self.assertEqual(st, 200)
        self.assertIn(b"api/famiglia/conferma_gruppo", js)
        self.assertIn(b"function disegnaGrafico", js)
        # volti confermati: si vedono e si possono togliere
        st, r = self.chiama("/api/famiglia/confermati?persona=Piero")
        self.assertEqual((st, r["totale"], r["volti"][0]["volto"]), (200, 1, v))
        self.assertTrue(r["volti"][0]["cartella"])
        st, r = self.chiama("/api/famiglia/conferma", {"volti": [v], "persona": ""})
        self.assertEqual((st, r["conteggi"]), (200, {}))
        st, r = self.chiama("/api/famiglia/confermati?persona=Piero")
        self.assertEqual((st, r["totale"], r["volti"]), (200, 0, []))


if __name__ == "__main__":
    unittest.main()
