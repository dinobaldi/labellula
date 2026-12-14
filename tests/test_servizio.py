"""Elaborazione remota: relay, lavoratore e motore remoto, con un modello finto."""
import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import requests

from labellula.motori import ErroreMotore, MotoreOpenAI, MotoreRemoto
from labellula.servizio import relay as R
from labellula.servizio.lavoratore import Lavoratore, in_orario, pausa_per_limite

from .test_descrizione import MotoreFinto

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 100
CHIAVE = "chiave-di-prova-lunga-abbastanza-1234"


class TestRelay(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        with mock.patch.dict(os.environ, {"LABELLULA_CHIAVE_LAVORATORE": CHIAVE}):
            self.srv = R.avvia(Path(self.tmp.name) / "relay.sqlite3", 0, "127.0.0.1")
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.codici = R.Codici(Path(self.tmp.name) / "relay.sqlite3")
        self.lav = Lavoratore(self.url, CHIAVE, "http://localhost:1", "finto:1", "prova", gpu_max=100,
                              stampa=lambda s: None)
        self.lav.motore = MotoreFinto()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.srv.coda.codici.chiudi()     # su Windows un database aperto non si può cancellare
        self.codici.chiudi()
        self.tmp.cleanup()

    def lavora_in_sottofondo(self, quante=1):
        def gira():
            fatte = 0
            while fatte < quante:
                fatte += self.lav.un_giro()
        t = threading.Thread(target=gira, daemon=True)
        t.start()
        return t

    def test_giro_completo_e_crediti(self):
        codice = self.codici.crea(2, "prova")
        m = MotoreRemoto(self.url, codice)
        with mock.patch("labellula.servizio.lavoratore.leggi_gpu", return_value=None):
            t = self.lavora_in_sottofondo(2)
            m.controlla()
            self.assertEqual(m.crediti, 2)
            r = m.descrivi(JPEG, "descrivi")
            self.assertIn("Commodore", r.testo)
            self.assertEqual(m.crediti, 1)
            self.assertEqual(m.nome, "finto:1 (remoto)")
            m.descrivi(JPEG, "descrivi")
            t.join(5)
        self.assertEqual(m.crediti, 0)
        with self.assertRaises(ErroreMotore):        # crediti finiti
            m.descrivi(JPEG, "descrivi")
        with self.assertRaises(ErroreMotore):
            m.controlla()
        self.assertEqual(self.codici.elenco()[0]["usati"], 2)

    def test_risposta_persa_non_costa_due_volte(self):
        """Segnalazione di Luca Salviati: la richiesta va in timeout dopo che il servizio l'ha già
        elaborata. Il cliente ripete la stessa richiesta e riceve la stessa scheda, un solo credito."""
        codice = self.codici.crea(5, "prova")
        m = MotoreRemoto(self.url, codice)
        vero_post, chiamate = requests.post, []

        def post_che_perde_la_prima_risposta(*a, **k):
            chiamate.append(k["json"]["richiesta"])
            r = vero_post(*a, **k)
            if len(chiamate) == 1:
                raise requests.ReadTimeout("Read timed out (read timeout=120)")
            return r
        with mock.patch("labellula.servizio.lavoratore.leggi_gpu", return_value=None), \
                mock.patch("labellula.motori.requests.post", side_effect=post_che_perde_la_prima_risposta):
            t = self.lavora_in_sottofondo(1)
            r = m.descrivi(JPEG, "descrivi")
            t.join(5)
        self.assertIn("Commodore", r.testo)
        self.assertEqual(len(chiamate), 2)
        self.assertEqual(chiamate[0], chiamate[1])            # stessa richiesta ripetuta
        self.assertEqual(self.codici.elenco()[0]["usati"], 1)  # un solo credito scalato
        self.assertEqual(m.crediti, 4)

    def test_rete_sempre_giu(self):
        m = MotoreRemoto(self.url, "LBL-AAAA-BBBB-CCCC")
        with mock.patch("labellula.motori.requests.post", side_effect=requests.ConnectionError("giù")), \
                mock.patch("time.sleep"):
            with self.assertRaises(ErroreMotore) as e:
                m.descrivi(JPEG, "x")
        self.assertIn("4 tentativi", str(e.exception))

    def test_stessa_richiesta_stesso_lavoro(self):
        codice = self.codici.crea(5, "prova")
        a = R.Lavoro(codice, JPEG, "p", 1.1, 900, "abc")
        b = R.Lavoro(codice, JPEG, "p", 1.1, 900, "abc")
        c = R.Lavoro(codice, JPEG, "p", 1.1, 900, "")
        self.assertIs(self.srv.coda.aggiungi(a), a)
        self.assertIs(self.srv.coda.aggiungi(b), a)
        self.assertIs(self.srv.coda.aggiungi(c), c)            # senza identificativo: lavoro nuovo
        altro = self.codici.crea(5, "altro")                   # stesso identificativo, altro codice: lavoro nuovo
        d = R.Lavoro(altro, JPEG, "p", 1.1, 900, "abc")
        self.assertIs(self.srv.coda.aggiungi(d), d)

    def test_codice_sbagliato(self):
        with self.assertRaises(ErroreMotore) as e:
            MotoreRemoto(self.url, "LBL-AAAA-BBBB-CCCC").controlla()
        self.assertIn("non valido", str(e.exception))

    def test_lavoratore_senza_chiave(self):
        r = requests.post(f"{self.url}/lavoratore/prendi", json={}, headers={"Authorization": "Bearer x"})
        self.assertEqual(r.status_code, 401)

    def test_immagine_non_jpeg_rifiutata(self):
        codice = self.codici.crea(5)
        r = requests.post(f"{self.url}/v1/descrivi", json={"jpeg": "aGVsbG8=", "prompt": "x"},
                          headers={"Authorization": f"Bearer {codice}"})
        self.assertEqual(r.status_code, 400)

    def test_errore_del_modello_non_costa(self):
        codice = self.codici.crea(1)

        class Rotto(MotoreFinto):
            def descrivi(self, *a, **k):
                raise RuntimeError("GPU esplosa")
        self.lav.motore = Rotto()
        with mock.patch("labellula.servizio.lavoratore.leggi_gpu", return_value=None):
            self.lavora_in_sottofondo(1)
            with self.assertRaises(ErroreMotore):
                MotoreRemoto(self.url, codice).descrivi(JPEG, "x")
        self.assertEqual(self.codici.rimasti(codice), 1)

    def test_la_foto_non_resta_in_memoria(self):
        codice = self.codici.crea(1)
        coda = R.Coda(self.codici)
        lav = R.Lavoro(codice, JPEG, "x", 1.1, 900)
        coda.aggiungi(lav)
        preso = coda.prendi("p", "m", 1)
        coda.consegna(preso.id, "p", {"testo": "ok"})
        self.assertEqual(lav.jpeg, b"")


class TestLavoratore(unittest.TestCase):
    def test_pausa_per_restare_all_80_percento(self):
        self.assertAlmostEqual(pausa_per_limite(8.0, 80), 2.0)
        self.assertEqual(pausa_per_limite(8.0, 100), 0.0)
        lavoro, pausa = 6.0, pausa_per_limite(6.0, 80)
        self.assertAlmostEqual(lavoro / (lavoro + pausa), 0.8)

    def test_orari(self):
        self.assertTrue(in_orario("22-8", 23))
        self.assertTrue(in_orario("22-8", 3))
        self.assertFalse(in_orario("22-8", 12))
        self.assertTrue(in_orario("9-18", 10))
        self.assertTrue(in_orario("", 12))

    def test_gpu_calda_o_occupata(self):
        lav = Lavoratore("http://x", CHIAVE, "http://localhost:1", "m", "p", temperatura_max=80)
        with mock.patch("labellula.servizio.lavoratore.leggi_gpu",
                        return_value={"utilizzo": 5, "temperatura": 84, "potenza": 100, "limite": 350}):
            self.assertFalse(lav.gpu_libera()[0])
        with mock.patch("labellula.servizio.lavoratore.leggi_gpu",
                        return_value={"utilizzo": 95, "temperatura": 60, "potenza": 300, "limite": 350}):
            self.assertFalse(lav.gpu_libera()[0])
        with mock.patch("labellula.servizio.lavoratore.leggi_gpu",
                        return_value={"utilizzo": 2, "temperatura": 45, "potenza": 30, "limite": 350}):
            self.assertTrue(lav.gpu_libera()[0])

    def test_gpu_occupata_scritta_una_volta(self):
        righe = []
        lav = Lavoratore("http://x", CHIAVE, "http://localhost:1", "m", "p", stampa=righe.append)
        occupata = {"utilizzo": 95, "temperatura": 60, "potenza": 300, "limite": 350}
        with mock.patch("labellula.servizio.lavoratore.leggi_gpu", return_value=occupata), \
                mock.patch("labellula.servizio.lavoratore.time.sleep"):
            for _ in range(5):
                self.assertFalse(lav.un_giro())
            occupata["utilizzo"] = 70
            lav.un_giro()
        self.assertEqual(len(righe), 1)

    def test_aspetta_ollama_all_avvio(self):
        righe = []
        lav = Lavoratore("http://x", CHIAVE, "http://localhost:1", "m", "p", stampa=righe.append)
        chiamate = {"n": 0}

        def controlla():
            chiamate["n"] += 1
            if chiamate["n"] < 3:
                raise ErroreMotore("Ollama non risponde.")

        class Fine(Exception):
            pass
        with mock.patch.object(lav.motore, "controlla", controlla), \
                mock.patch("labellula.servizio.lavoratore.time.sleep"), \
                mock.patch.object(lav, "un_giro", side_effect=Fine):
            with self.assertRaises(Fine):
                lav.gira()
        self.assertEqual(chiamate["n"], 3)


class TestMotoreOpenAI(unittest.TestCase):
    def test_richiesta_compatibile(self):
        inviate = []

        class R:
            status_code = 200

            @staticmethod
            def json():
                return {"choices": [{"message": {"content": "<think>x</think>DESCRIZIONE: ok"},
                                     "finish_reason": "stop"}]}

        def post(url, json=None, headers=None, timeout=None):
            inviate.append((url, json, headers))
            return R()
        m = MotoreOpenAI("http://192.168.1.29:11434/v1/", "qwen3-vl:8b-instruct", chiave="segreta")
        with mock.patch("labellula.motori.requests.post", post):
            r = m.descrivi(JPEG, "descrivi", ripetizioni=1.3)
        url, corpo, intest = inviate[0]
        self.assertEqual(url, "http://192.168.1.29:11434/v1/chat/completions")
        self.assertEqual(r.testo, "DESCRIZIONE: ok")
        self.assertEqual(intest["Authorization"], "Bearer segreta")
        self.assertTrue(corpo["messages"][0]["content"][1]["image_url"]["url"].startswith("data:image/jpeg;base64,"))
        self.assertAlmostEqual(corpo["frequency_penalty"], 0.6)
        self.assertTrue(m.locale)                                   # rete di casa
        self.assertFalse(MotoreOpenAI("https://api.esempio.com/v1", "m").locale)


if __name__ == "__main__":
    unittest.main()


class TestSuggerimenti(unittest.TestCase):
    """Suggerimenti dalla finestra di Labellula: salvati nel relay e, con il token, issue su GitHub."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "relay.sqlite3"
        self.issue = []

        class Risposta:
            def __init__(s, dati): s.dati = dati
            def __enter__(s): return s
            def __exit__(s, *a): return False
            def read(s): return s.dati

        def apri(req, timeout=0):
            self.issue.append((req.full_url, req.headers.get("Authorization"), json.loads(req.data)))
            return Risposta(b'{"html_url": "https://github.com/x/y/issues/1"}')

        with mock.patch.dict(os.environ, {"LABELLULA_CHIAVE_LAVORATORE": CHIAVE}):
            self.srv = R.avvia(self.db, 0, "127.0.0.1")
        self.srv.RequestHandlerClass = R.crea_handler(self.srv.coda, CHIAVE, ("tok", "dinobaldi/labellula-beta"), apri)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.srv.coda.codici.chiudi()
        self.tmp.cleanup()

    def test_con_codice_mascherato_e_nota(self):
        c = self.srv.coda.codici.crea(500, "beta Tester @qualcuno")
        r = requests.post(f"{self.url}/v1/suggerimenti", headers={"Authorization": f"Bearer {c}"},
                          json={"testo": "La griglia a sinistra\npotrebbe stringersi", "email": "a@b.it", "versione": "0.3.0"})
        self.assertEqual(r.json(), {"ok": True, "issue": True})
        url, auth, corpo = self.issue[0]
        self.assertEqual(url, "https://api.github.com/repos/dinobaldi/labellula-beta/issues")
        self.assertEqual(auth, "Bearer tok")
        self.assertEqual(corpo["title"], "💬 La griglia a sinistra")
        self.assertIn(R.maschera(c), corpo["body"])
        self.assertNotIn(c, corpo["body"])                       # il codice intero non finisce mai nella issue
        self.assertIn("beta Tester @​qualcuno", corpo["body"])   # niente menzioni involontarie
        self.assertIn("0/500", corpo["body"])
        self.assertEqual(self.srv.coda.codici.suggerimenti()[0]["issue"], "https://github.com/x/y/issues/1")

    def test_senza_codice_e_limiti(self):
        r = requests.post(f"{self.url}/v1/suggerimenti", json={"testo": "no"})
        self.assertEqual(r.status_code, 400)
        for _ in range(R.SUGGERIMENTI_ORA):
            self.assertEqual(requests.post(f"{self.url}/v1/suggerimenti", json={"testo": "un'idea qualsiasi"}).status_code, 200)
        self.assertEqual(requests.post(f"{self.url}/v1/suggerimenti", json={"testo": "un'altra idea"}).status_code, 429)
        self.assertIn("nessun codice", self.issue[0][2]["body"])

    def test_server_locale_inoltra(self):
        from labellula.server import Applicazione as App
        inviati = []

        class Risp:
            status_code = 200
            def json(s): return {"ok": True, "issue": True}

        def post(url, json=None, headers=None, timeout=0):
            inviati.append((url, json, headers))
            return Risp()
        app = App.__new__(App)
        app.cfg = mock.MagicMock()
        app.cfg.dati = {"remoto": {"url": "https://relay.test/labellula", "codice": "LBL-AAAA-BBBB-CCCC"}}
        app.cfg.__getitem__.side_effect = lambda k: {"motore": "remoto", "nome": "qwen3-vl:8b-instruct"}
        r, stato = app.invia_suggerimento({"testo": "bella idea", "con_codice": True}, locale=True, post=post)
        self.assertEqual((r["ok"], stato), (True, 200))
        self.assertEqual(inviati[0][0], "https://relay.test/labellula/v1/suggerimenti")
        self.assertEqual(inviati[0][2], {"Authorization": "Bearer LBL-AAAA-BBBB-CCCC"})
        self.assertNotIn("codice", inviati[0][1])
        app.invia_suggerimento({"testo": "dalla rete", "con_codice": True}, locale=False, post=post)
        self.assertEqual(inviati[1][2], {})                     # dalla rete di casa il codice non parte


class TestStatoServizio(unittest.TestCase):
    def test_gpu_accese_in_pausa_spente(self):
        with tempfile.TemporaryDirectory() as d:
            codici = R.Codici(Path(d) / "r.sqlite3")
            coda = R.Coda(codici)
            self.assertIsNone(coda.prendi("DESKTOP-SEGRETO", "m", 0, "NVIDIA GeForce RTX 3080 Ti"))
            coda.segnala("Asus", "in pausa", "PC in uso", "NVIDIA GeForce RTX 4070 Ti")
            coda.prendi("vecchio", "m", 0, "NVIDIA GeForce RTX 3060")
            coda.lavoratori["vecchio"]["visto"] -= 600                     # non si sente da 10 minuti
            s = coda.servizio()
            self.assertEqual([(g["gpu"], g["stato"], g["motivo"]) for g in s["gpu"]],
                             [("RTX 3060", "spenta", ""), ("RTX 3080 Ti", "libera", ""), ("RTX 4070 Ti", "in pausa", "PC in uso")])
            self.assertNotIn("DESKTOP-SEGRETO", json.dumps(s))                 # mai il nome del PC
            self.assertEqual(s["in_coda"], 0)
            codici.chiudi()

    def test_endpoint_pubblico(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"LABELLULA_CHIAVE_LAVORATORE": CHIAVE}):
            srv = R.avvia(Path(d) / "r.sqlite3", 0, "127.0.0.1")
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{srv.server_address[1]}"
            requests.post(f"{url}/lavoratore/stato", headers={"Authorization": f"Bearer {CHIAVE}"},
                          json={"nome": "pc", "motivo": "GPU calda", "gpu": "NVIDIA GeForce RTX 4070 Ti"})
            j = requests.get(f"{url}/v1/servizio").json()
            self.assertEqual(j["gpu"][0]["stato"], "in pausa")
            self.assertEqual(requests.post(f"{url}/lavoratore/stato", json={"nome": "x"}).status_code, 401)
            srv.shutdown(); srv.server_close(); srv.coda.codici.chiudi()


class TestScadenza(unittest.TestCase):
    def test_scade_dopo_un_anno_e_proroga(self):
        with tempfile.TemporaryDirectory() as d:
            c = R.Codici(Path(d) / "r.sqlite3")
            k = c.crea(10, "prova")
            self.assertEqual(c.rimasti(k), 10)
            self.assertEqual(c.scadenza(k), time.strftime("%Y-%m-%d", time.localtime(time.time() + 365 * 86400)))
            c._con.execute("UPDATE codici SET scade = date('now', '-1 day') WHERE codice = ?", (k,))
            self.assertIsNone(c.rimasti(k))                    # scaduto: non vale più
            self.assertTrue(c.proroga(k, 30))
            self.assertEqual(c.rimasti(k), 10)
            c.chiudi()

    def test_migrazione_database_vecchio(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "r.sqlite3"
            con = sqlite3.connect(f)
            con.execute("CREATE TABLE codici (codice TEXT PRIMARY KEY, crediti INTEGER NOT NULL, usati INTEGER NOT NULL "
                        "DEFAULT 0, creato TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', attivo INTEGER NOT NULL DEFAULT 1)")
            con.execute("INSERT INTO codici (codice, crediti, creato) VALUES ('LBL-A', 5, '2026-11-28 16:31')")
            con.commit(); con.close()
            c = R.Codici(f)
            self.assertEqual(c.scadenza("LBL-A"), "2027-11-28")
            c.chiudi()
