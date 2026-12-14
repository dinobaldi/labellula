"""Filtro «Strumento»: chi ha scattato la foto (telefono, fotocamera, telescopio…), dai dati EXIF."""
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from labellula.indice import Filtri, Indice, costruisci
from labellula.strumenti import icona, nome_strumento, tipo_strumento


class TestNomiETipi(unittest.TestCase):
    CASI = [
        ("NIKON CORPORATION NIKON D750 · 24-70mm", "Nikon D750", "fotocamera"),
        ("Canon Canon EOS R6", "Canon EOS R6", "fotocamera"),
        ("FUJIFILM X-T4 · XF16-80mmF4 R OIS WR", "Fujifilm X-T4", "fotocamera"),
        ("Apple iPhone 15 Pro · iPhone 15 Pro back camera", "Apple iPhone 15 Pro", "telefono"),
        ("Xiaomi M2007J3SY", "Xiaomi M2007J3SY", "telefono"),
        ("samsung SM-G991B", "Samsung SM-G991B", "telefono"),
        ("SAMSUNG NX300", "Samsung NX300", "fotocamera"),
        ("Sony XQ-AT51", "Sony XQ-AT51", "telefono"),
        ("SONY ILCE-7M3", "Sony ILCE-7M3", "fotocamera"),
        ("DJI FC3582", "DJI FC3582", "drone"),
        ("DJI OsmoPocket", "DJI OsmoPocket", "action"),
        ("ZWO Seestar S50", "ZWO Seestar S50", "telescopio"),
        ("GoPro HERO9 Black", "GoPro HERO9 Black", "action"),
        ("SEIKO EPSON CORP. Perfection V600", "Epson Perfection V600", "scanner"),
        ("FLIR Systems E8", "FLIR E8", "termocamera"),
        ("HMD Global Nokia 7.2", "Nokia 7.2", "telefono"),
        ("Strano Coso 3000", "Strano Coso 3000", "altro"),
        ("Xiaomi " + "\x00" * 25 + " M2004J19C" + "\x00" * 20, "Xiaomi M2004J19C", "telefono"),
    ]

    def test_casi(self):
        for exif, nome, tipo in self.CASI:
            self.assertEqual(nome_strumento(exif), nome, exif)
            self.assertEqual(tipo_strumento(nome), tipo, nome)
        self.assertEqual(nome_strumento(""), "")
        self.assertEqual(tipo_strumento(""), "")
        self.assertEqual(icona("telescopio"), "🔭")
        self.assertEqual(icona("sconosciuto"), "📸")


def scheda(fotocamera):
    riga = f"Fotocamera: {fotocamera}\n" if fotocamera else ""
    return f"TITOLO: prova\nDESCRIZIONE: una foto.\nCATEGORIA: altro\n\n---\nFile: x.jpg\n{riga}Generato con: finto\n"


class TestFiltro(unittest.TestCase):
    def test_filtro_e_valori(self):
        with tempfile.TemporaryDirectory() as d:
            radice = Path(d) / "archivio"
            foto = [("a", "Apple iPhone 15 Pro"), ("b", "Apple iPhone 15 Pro"), ("c", "Google Pixel 8 Pro"),
                    ("d", "NIKON CORPORATION NIKON D750 · 24-70mm"), ("e", "ZWO Seestar S50"), ("f", "")]
            for nome, cam in foto:
                c = radice / nome
                (c / "_txt").mkdir(parents=True)
                Image.new("RGB", (8, 8)).save(c / "IMG.jpg")
                (c / "_txt" / "IMG.txt").write_text(scheda(cam), encoding="utf-8")
            f = Path(d) / "indice.sqlite3"
            costruisci(radice, f, avanzamento=lambda *_: None)
            ix = Indice(f)
            self.addCleanup(ix.chiudi)
            self.assertEqual(ix.cerca(Filtri(strumento="Apple iPhone 15 Pro"))["totale"], 2)
            self.assertEqual(ix.cerca(Filtri(strumento="tipo:telefono"))["totale"], 3)
            self.assertEqual(ix.cerca(Filtri(strumento="tipo:telescopio"))["totale"], 1)
            self.assertEqual(ix.cerca(Filtri(strumento="Nikon D750"))["totale"], 1)
            self.assertEqual(ix.cerca(Filtri())["totale"], 6)
            v = ix.valori_filtri()
            self.assertEqual(v["strumenti"][0], {"valore": "Apple iPhone 15 Pro", "tipo": "telefono", "icona": "📱", "n": 2})
            self.assertEqual([t["tipo"] for t in v["tipi_strumento"]], ["telefono", "fotocamera", "telescopio"])
            self.assertEqual(v["tipi_strumento"][0]["n"], 3)
            s = ix.scheda("e/IMG.jpg")
            self.assertEqual((s["strumento"], s["tipo_strumento"], s["icona_strumento"]), ("ZWO Seestar S50", "telescopio", "🔭"))
            self.assertNotIn("icona_strumento", ix.scheda("f/IMG.jpg"))
            ix.chiudi()     # su Windows un file SQLite aperto non si può cancellare


if __name__ == "__main__":
    unittest.main()
