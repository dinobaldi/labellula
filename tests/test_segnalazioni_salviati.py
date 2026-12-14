"""Correzioni dalle prove di Luca Salviati sulla 0.3.1 (Mac M2 Pro, Quadro RTX 4000 8 GB, PC senza GPU, remoto)."""
import importlib.util
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import requests
from PIL import Image

from labellula import foto as F
from labellula.descrizione import riga_data_odierna
from labellula.indizi import cartella_generica, descrizione_nome_file, raccogli
from labellula.motori import MotoreOllama

R = Path("/archivio")
CHERAC = {"name": "Cherac", "admin1": "Nouvelle-Aquitaine", "admin2": "Charente-Maritime", "cc": "FR",
          "lat": "45.70", "lon": "-0.43"}


class TestIndizi(unittest.TestCase):
    def test_cartelle_di_marche_e_dispositivi(self):
        for c in ("Canon", "Telefono", "Apple", "Drone", "Screenshots", "DJI", "100CANON", "iPhone"):
            self.assertTrue(cartella_generica(c), c)
        for c in ("101_PANA", "100MSDCF", "DJI_001", "100OLYMP"):
            self.assertTrue(cartella_generica(c), c)
        for c in ("Fototrappola Gentè", "2024-08-23 Ginevra", "gara karate Torino", "Canonica", "Sonya", "Applausi"):
            self.assertFalse(cartella_generica(c), c)

    def test_canon_non_e_un_comune_francese(self):
        ind = raccogli(R / "Canon/5Q7A1866.jpg", R, None, CHERAC)
        self.assertEqual(ind.cartelle, [])
        self.assertEqual(ind.luoghi, [])
        self.assertEqual(ind.verifica_luogo, "")
        self.assertEqual(ind.righe_prompt(), [])

    @unittest.skipUnless(importlib.util.find_spec("reverse_geocoder"), "reverse_geocoder non installato")
    def test_marca_dentro_un_nome_di_cartella(self):
        from labellula.indizi import cerca_luoghi
        self.assertEqual([r["name"] for r in cerca_luoghi("Canon Ginevra")], ["Geneve"])
        self.assertEqual(cerca_luoghi("Canon"), [])

    def test_la_cartella_generica_tiene_la_data(self):
        ind = raccogli(R / "2026-11-02 Drone/DJI_0020_V.JPG", R, None, None)
        self.assertEqual(ind.data_cartella, date(2026, 11, 2))
        self.assertEqual(ind.cartelle, [])

    def test_luogo_dal_gps_non_dalla_cartella(self):
        ind = raccogli(R / "Fototrappola Gentè/IMG_1.jpg", R, None, CHERAC)
        self.assertIn("(dal GPS)", ind.verifica_luogo)
        self.assertIn("non il luogo", ind.verifica_luogo)

    def test_uuid_di_apple_foto(self):
        self.assertEqual(descrizione_nome_file("29F7566D-FB49-4892-9F53-BEB99B34E954_1_102_o.jpeg"), "")
        self.assertEqual(descrizione_nome_file("29F7566D-FB49-4892-9F53-BEB99B34E954 tramonto.jpg"), "tramonto")
        self.assertEqual(descrizione_nome_file("a1b2c3d4 gita al lago.jpg"), "gita al lago")
        self.assertEqual(descrizione_nome_file("Festa CAFE 2024.jpg"), "Festa CAFE")   # parole vere restano
        self.assertEqual(descrizione_nome_file("Tramonto sul Po 2.jpg"), "Tramonto sul Po")


class TestPrompt(unittest.TestCase):
    def test_data_di_oggi(self):
        r = riga_data_odierna("it", date(2026, 12, 12))
        self.assertIn("12/12/2026", r)
        self.assertIn("futura", r)
        self.assertIn("Today's date: 12/12/2026", riga_data_odierna("en", date(2026, 12, 12)))

    def test_data_di_oggi_nel_prompt(self):
        from labellula.descrizione import _prompt_v5
        info = F.InfoFoto(quando="07/12/2026 16:34 (da EXIF)", metriche={"termica": True})
        for versione in ("v5", "v6"):
            p = _prompt_v5(info, "", ["altro"], False, versione=versione)
            self.assertIn(f"Data di oggi: {date.today():%d/%m/%Y}", p)
            self.assertIn("Immagine termica", p)
        self.assertIn("Today's date", _prompt_v5(info, "", ["other"], False, lingua="en", versione="v6"))


class TestTermiche(unittest.TestCase):
    def test_riconosce_la_termica_dji(self):
        im = Image.new("L", (640, 512))
        self.assertTrue(F.termica(Path("DJI_20261029111916_0024_T.JPG"), {"Make": "DJI"}, im))
        self.assertFalse(F.termica(Path("DJI_20261029112014_0028_V.JPG"), {"Make": "DJI"}, Image.new("RGB", (4000, 3000))))
        self.assertFalse(F.termica(Path("IMG_T.JPG"), {"Make": "Apple"}, im))
        self.assertTrue(F.termica(Path("x.jpg"), {"Make": "FLIR Systems"}, im))

    def test_qualita_senza_nitidezza(self):
        self.assertEqual(F.qualita(640, 512, 50.0, termica=True), "0,3 MP (fino a 1 MP), immagine termica")
        self.assertIn("sfocata", F.qualita(640, 512, 50.0))


class Risposta:
    def __init__(self, j, status=200):
        self._j, self.status_code = j, status

    def json(self):
        return self._j

    def raise_for_status(self):
        pass


class TestOllamaAFreddo(unittest.TestCase):
    CHAT = {"message": {"content": "TITOLO: prova"}, "done_reason": "stop"}

    def test_precarica_il_modello_una_volta(self):
        m = MotoreOllama("http://ollama:11434", "qwen3-vl:8b-instruct")
        chiamate = []

        def post(url, **k):
            chiamate.append(url.rsplit("/", 1)[-1])
            return Risposta(self.CHAT)
        with mock.patch("labellula.motori.requests.get", return_value=Risposta({"models": []})), \
                mock.patch("labellula.motori.requests.post", side_effect=post):
            m.descrivi(b"x", "p")
            m.descrivi(b"x", "p")
        self.assertEqual(chiamate, ["generate", "chat", "chat"])

    def test_gia_in_memoria_niente_precarica(self):
        m = MotoreOllama("http://ollama:11434", "qwen3-vl:8b-instruct")
        caricato = Risposta({"models": [{"name": "qwen3-vl:8b-instruct"}]})
        with mock.patch("labellula.motori.requests.get", return_value=caricato), \
                mock.patch("labellula.motori.requests.post", return_value=Risposta(self.CHAT)) as post:
            m.descrivi(b"x", "p")
        self.assertEqual([c.args[0].rsplit("/", 1)[-1] for c in post.call_args_list], ["chat"])

    def test_timeout_perche_il_modello_era_sparito(self):
        m = MotoreOllama("http://ollama:11434", "qwen3-vl:8b-instruct")
        m._caldo = True
        esiti = [requests.ReadTimeout("Read timed out (read timeout=600)"), Risposta({}), Risposta(self.CHAT)]

        def post(url, **k):
            x = esiti.pop(0)
            if isinstance(x, Exception):
                raise x
            return x
        with mock.patch("labellula.motori.requests.get", return_value=Risposta({"models": []})), \
                mock.patch("labellula.motori.requests.post", side_effect=post):
            self.assertEqual(m.descrivi(b"x", "p").testo, "TITOLO: prova")

    def test_timeout_con_il_modello_caricato_non_si_ripete(self):
        m = MotoreOllama("http://ollama:11434", "qwen3-vl:8b-instruct")
        m._caldo = True
        caricato = Risposta({"models": [{"name": "qwen3-vl:8b-instruct"}]})
        with mock.patch("labellula.motori.requests.get", return_value=caricato), \
                mock.patch("labellula.motori.requests.post", side_effect=requests.ReadTimeout("lento")):
            with self.assertRaises(requests.ReadTimeout):
                m.descrivi(b"x", "p")


class TestProva(unittest.TestCase):
    def test_foto_diverse_dal_riscaldamento(self):
        from labellula.__main__ import PROVA_FOTO
        cartella = Path(__file__).resolve().parent.parent / "examples" / "foto"
        self.assertNotIn("03_hardware-vintage.jpg", PROVA_FOTO)
        for n in PROVA_FOTO:
            self.assertTrue((cartella / n).exists(), n)


if __name__ == "__main__":
    unittest.main()
