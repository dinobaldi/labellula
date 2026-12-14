"""Persone riconosciute: parentele dall'albero, riga nel piè di pagina della scheda, XMP e indice."""
import json
import tempfile
import unittest
from pathlib import Path

from labellula.schede import leggi_testo
from labellula.volti import _eta_testo, metti_persone_in_scheda, parentele, riga_persone
from labellula.xmp import componi, persone_ritratte

ALBERO = {"formato": "labellula-albero", "versione": 1, "persone": [
    {"id": "io", "etichetta": "Io", "sesso": "M"}, {"id": "moglie", "etichetta": "Anna", "sesso": "F"},
    {"id": "figlio", "etichetta": "Piero", "sesso": "M"}, {"id": "figlia", "etichetta": "Lia", "sesso": "F"},
    {"id": "nonna", "etichetta": "Rosa", "sesso": "F"}, {"id": "suocero", "etichetta": "Gino", "sesso": "M"},
    {"id": "fratello", "etichetta": "Ugo", "sesso": "M"}, {"id": "nipote", "etichetta": "Ada", "sesso": "F"},
    {"id": "papa", "etichetta": "Bruno", "sesso": "M"}, {"id": "amico", "etichetta": "Teo", "sesso": "M"},
    {"id": "estraneo", "etichetta": "Zed", "sesso": "M"}],
    "legami": [
    {"tipo": "unione", "a": "io", "b": "moglie"}, {"tipo": "genitore", "genitore": "io", "figlio": "figlio"},
    {"tipo": "genitore", "genitore": "moglie", "figlia": "x", "figlio": "figlia"},
    {"tipo": "genitore", "genitore": "papa", "figlio": "io"}, {"tipo": "genitore", "genitore": "nonna", "figlio": "papa"},
    {"tipo": "genitore", "genitore": "suocero", "figlio": "moglie"}, {"tipo": "genitore", "genitore": "papa", "figlio": "fratello"},
    {"tipo": "genitore", "genitore": "fratello", "figlio": "nipote"}, {"tipo": "amicizia", "a": "figlio", "b": "amico"}]}


class TestPersone(unittest.TestCase):
    def test_parentele(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "albero.json"
            p.write_text(json.dumps(ALBERO), encoding="utf-8")
            par = parentele(str(p), "io")
        self.assertEqual(par["Io"], "")
        self.assertEqual(par["Anna"], "moglie")
        self.assertEqual(par["Piero"], "figlio")
        self.assertEqual(par["Lia"], "figliastra")      # legata solo alla moglie
        self.assertEqual(par["Rosa"], "nonna")
        self.assertEqual(par["Gino"], "suocero")
        self.assertEqual(par["Ugo"], "fratello")        # genitore in comune
        self.assertEqual(par["Ada"], "nipote")
        self.assertEqual(par["Teo"], "amico di Piero")
        self.assertNotIn("Zed", par)

    def test_eta(self):
        self.assertEqual(_eta_testo("2017-08-01", "2008-08-01"), "9 anni")
        self.assertEqual(_eta_testo("2009-07-31", "2008-08-01"), "11 mesi")
        self.assertEqual(_eta_testo("2008-08-10", "2008-08-01"), "neonato")
        self.assertEqual(_eta_testo("2007-01-01", "2008-08-01"), "")

    def test_scheda_xmp(self):
        riga = riga_persone([("Piero", "figlio", "9 anni", False), ("Lia", "figlia", "4 anni", True)])
        self.assertEqual(riga, "Piero (figlio, 9 anni); Lia (figlia, 4 anni, probabile)")
        with tempfile.TemporaryDirectory() as d:
            t = Path(d) / "f.txt"
            t.write_text("DESCRIZIONE: Due bambini.\nPERSONE: due bambini\n\n---\nFile: f.jpg\n", encoding="utf-8")
            self.assertTrue(metti_persone_in_scheda(t, riga))
            self.assertFalse(metti_persone_in_scheda(t, riga))
            s = leggi_testo(t.read_text(encoding="utf-8"))
            self.assertEqual(s.persone, "due bambini")
            self.assertEqual(s.piede["Persone riconosciute"], riga)
            self.assertEqual(persone_ritratte(s), ["Piero"])
            self.assertIn("<Iptc4xmpExt:PersonInImage><rdf:Bag><rdf:li>Piero</rdf:li>", componi(s))
            self.assertTrue(metti_persone_in_scheda(t, ""))
            self.assertNotIn("Persone riconosciute", t.read_text(encoding="utf-8"))



class TestFiltroPersone(unittest.TestCase):
    def test_una_voce_per_persona(self):
        """Il menu «Persona» della ricerca: una voce per nome, non una per età; il filtro trova tutte le età."""
        import tempfile
        from PIL import Image
        from labellula.indice import Filtri, Indice, costruisci
        righe = ["Marco Rossi (figlio, 9 anni); Anna (moglie, circa 43 anni)",
                 "Marco Rossi (figlio, 10 anni, probabile)",
                 "Anna (moglie, 44 anni)",
                 "Marco Rossi (figlio, 7 mesi)"]
        with tempfile.TemporaryDirectory() as d:
            radice = Path(d) / "arch"
            (radice / "_txt").mkdir(parents=True)
            for k, riga in enumerate(righe):
                Image.new("RGB", (40, 30)).save(radice / f"f{k}.jpg")
                (radice / "_txt" / f"f{k}.txt").write_text(
                    f"DESCRIZIONE: una foto\n\n---\nFile: f{k}.jpg\nPersone riconosciute: {riga}\n", encoding="utf-8")
            f = Path(d) / "indice.sqlite3"
            costruisci(radice, f, avanzamento=lambda *_: None)
            ix = Indice(f)
            try:
                pp = ix.valori_filtri()["persone"]
                self.assertEqual([(p["valore"], p["etichetta"], p["n"]) for p in pp],
                                 [("Marco Rossi", "Marco Rossi (figlio)", 3), ("Anna", "Anna (moglie)", 2)])
                self.assertEqual(ix.cerca(Filtri(persona="Marco Rossi"))["totale"], 3)
                self.assertEqual(ix.cerca(Filtri(persona="Anna (moglie, 44 anni)"))["totale"], 2)
            finally:
                ix.chiudi()

if __name__ == "__main__":
    unittest.main()
