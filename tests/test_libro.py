"""Cartella di appoggio del libro: copie in ordine di data, niente cancellato, API della pagina «Libro»."""
from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from PIL import Image

from labellula.libro import STAMPA, TOLTE, Libro
from tests.test_famiglia import _archivio


def _jpg(p: Path, data: str | None = None, colore=(200, 30, 30)):
    p.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", (64, 48), colore)
    if data:
        ex = Image.Exif()
        ex[0x0132] = data
        im.save(p, "JPEG", exif=ex.tobytes())
    else:
        im.save(p, "JPEG")
    return p


class TestLibro(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.libro = Libro(self.base / "libro")

    def tearDown(self):
        self.tmp.cleanup()

    def test_copia_con_data_e_ordine(self):
        b = _jpg(self.base / "foto" / "B.JPG", "2019:05:01 10:00:00")
        a = _jpg(self.base / "foto" / "A.jpg", "2015:08:14 16:33:12")
        c = _jpg(self.base / "foto" / "C.jpg")
        self.libro.aggiungi(b, id_foto="foto/B.JPG")
        self.libro.aggiungi(a)
        self.libro.aggiungi(c, data="2017-02-03")
        nomi = [v["nome"] for v in self.libro.elenco()]
        self.assertEqual(nomi, ["2015-08-14 16.33.12 A.jpg", "2017-02-03 00.00.00 C.jpg", "2019-05-01 10.00.00 B.jpg"])
        self.assertEqual([v["anno"] for v in self.libro.elenco()], [2015, 2017, 2019])
        self.assertTrue(b.exists() and a.exists())            # gli originali restano
        self.assertEqual(self.libro.ids(), {"foto/B.JPG"})
        self.assertTrue(self.libro.aggiungi(b)["gia"])         # la stessa foto non si copia due volte
        self.assertEqual(len(self.libro.elenco()), 3)

    def test_stesso_nome_e_togli_senza_cancellare(self):
        x = _jpg(self.base / "uno" / "IMG.jpg", "2020:01:01 12:00:00")
        y = _jpg(self.base / "due" / "IMG.jpg", "2020:01:01 12:00:00", (0, 0, 200))
        n1 = self.libro.aggiungi(x, id_foto="uno/IMG.jpg")["nome"]
        n2 = self.libro.aggiungi(y)["nome"]
        self.assertNotEqual(n1, n2)
        self.libro.togli(id_foto="uno/IMG.jpg")
        self.assertTrue((self.libro.cartella / TOLTE / n1).exists())
        self.assertEqual([v["nome"] for v in self.libro.elenco()], [n2])
        self.assertEqual(self.libro.ids(), set())
        with self.assertRaises(FileNotFoundError):
            self.libro.togli("../fuori.jpg")

    def test_foto_copiate_a_mano_e_stampa(self):
        _jpg(self.libro.cartella / "mia.jpg")
        _jpg(self.libro.cartella / "2001-01-01 10.00.00 prima.jpg")
        r = self.libro.prepara_stampa()
        self.assertEqual(r["copiate"], 2)
        self.assertEqual(sorted(p.name for p in (self.libro.cartella / STAMPA).iterdir()),
                         ["001 2001-01-01 10.00.00 prima.jpg", "002 mia.jpg"])
        self.libro.prepara_stampa()                             # rifatta: la precedente va in _tolte
        self.assertEqual(len(list((self.libro.cartella / TOLTE).glob(STAMPA + " *"))), 1)
        self.assertEqual(len(self.libro.elenco()), 2)          # «Da stampare» non conta come foto del libro

    def test_importa_scelta_del_libro_del_tempo(self):
        tempo = self.base / "Libro del tempo"
        _jpg(tempo / "2015 - 7 anni" / "a.jpg")
        _jpg(tempo / "2016 - 8 anni" / "b.jpg")
        (tempo / "scelta_stampa.csv").write_text(
            '﻿file;didascalia;viaggio\n"2015 - 7 anni/a.jpg";"2015-06-01 mare";""\n'
            '"2016 - 8 anni/b.jpg";"2016-07-02";""\n"manca.jpg";"";""\n', encoding="utf-8")
        r = self.libro.importa_scelta(tempo)
        self.assertEqual((r["nuove"], r["gia"], r["mancanti"]), (2, 0, 1))
        self.assertEqual(self.libro.importa_scelta(tempo)["gia"], 2)
        self.assertEqual([v["anno"] for v in self.libro.elenco()], [2015, 2016])


class TestLibroServer(unittest.TestCase):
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
        cls.libro = base / "libro"
        cls.cfg = Config(dati=_unisci(PREDEFINITI, {"archivio": {"radice": str(cls.arch)}, "dati": {"cartella": str(dati)},
                                                    "libro": {"cartella": str(cls.libro)}}), cartella_base=base)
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

    def chiama(self, percorso, corpo=None, grezzo=False):
        h = {"Host": "localhost"}
        if corpo is not None:
            h.update({"Content-Type": "application/json", "X-Labellula": "1"})
        req = urllib.request.Request(self.url + percorso, headers=h, data=None if corpo is None else json.dumps(corpo).encode())
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                d = r.read()
                return r.status, (d if grezzo else json.loads(d or b"{}"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def test_aggiungi_togli_stampa(self):
        st, r = self.chiama("/api/libro")
        self.assertEqual((st, r["n"]), (200, 0))
        fid = self.app.indice.cerca(__import__("labellula.indice", fromlist=["Filtri"]).Filtri())["risultati"][0]["id_foto"]
        st, img = self.chiama("/miniatura?id=" + urllib.request.quote(fid), grezzo=True)
        self.assertEqual(st, 200)                               # le miniature della ricerca funzionano ancora
        st, r = self.chiama("/api/libro/aggiungi", {"id": fid})
        self.assertEqual(st, 200, r)
        self.assertEqual(r["ids"], [fid])
        st, r = self.chiama("/api/libro/aggiungi", {"id": "../fuori.jpg"})
        self.assertEqual(st, 409)
        st, s = self.chiama("/api/libro")
        self.assertEqual(s["n"], 1)
        st, img = self.chiama("/api/libro/miniatura?nome=" + urllib.request.quote(s["foto"][0]["nome"]), grezzo=True)
        self.assertEqual((st, img[:2]), (200, b"\xff\xd8"))
        st, r = self.chiama("/api/libro/stampa", {})
        self.assertEqual(r["copiate"], 1)
        st, r = self.chiama("/api/libro/togli", {"id": fid})
        self.assertEqual(r["ids"], [])
        self.assertTrue((self.arch / fid).exists())
        st, r = self.chiama("/api/libro/cartella", {"cartella": str(self.arch / "dentro")})
        self.assertEqual(st, 409)                               # mai dentro l'archivio delle foto

    def test_pagina(self):
        st, html = self.chiama("/libro.html", grezzo=True)
        self.assertEqual(st, 200)
        self.assertIn(b"libro.js", html)


if __name__ == "__main__":
    unittest.main()


class TestOrdine(unittest.TestCase):
    """Ordinamento dei risultati: per data, nome, cartella, anche dopo la ricerca per significato."""

    @classmethod
    def setUpClass(cls):
        from labellula.indice import Indice, costruisci
        cls.tmp = tempfile.TemporaryDirectory()
        base = Path(cls.tmp.name)
        (base / "volti").mkdir()
        arch = _archivio(base)
        costruisci(arch, base / "i.sqlite3", estensioni=[".jpg"], avanzamento=lambda *a: None)
        cls.ind = Indice(base / "i.sqlite3")

    @classmethod
    def tearDownClass(cls):
        cls.ind.chiudi()
        cls.tmp.cleanup()

    def test_ordini(self):
        from labellula.indice import ORDINI, Filtri
        for o in ORDINI:
            r = self.ind.cerca(Filtri(ordine=o), per_pagina=500)["risultati"]
            self.assertTrue(r)
            ids = [x["id_foto"] for x in r]
            self.assertEqual(self.ind._riordina(list(reversed(ids)), o), ids, o)   # SQL e Python d'accordo
        r = self.ind.cerca(Filtri(ordine="data_vecchie"), per_pagina=500)["risultati"]
        date = [x["data"] or "" for x in r]
        piene = [d for d in date if d]
        self.assertEqual(date[:len(piene)], sorted(piene))     # senza data in fondo
        r = self.ind.cerca(Filtri(ordine="nome"), per_pagina=500)["risultati"]
        self.assertEqual([x["nome"].lower() for x in r], sorted(x["nome"].lower() for x in r))
