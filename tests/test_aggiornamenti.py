import json
import tempfile
import time
import unittest
from pathlib import Path

from labellula import __version__, aggiornamenti as A


class TestAggiornamenti(unittest.TestCase):
    def test_confronto_versioni(self):
        self.assertTrue(A.piu_nuova("0.3.10", "0.3.9"))
        self.assertTrue(A.piu_nuova("v0.4.0", "0.3.1"))
        self.assertFalse(A.piu_nuova("0.3.1", "0.3.1"))
        self.assertFalse(A.piu_nuova("0.3.0", "0.3.1"))
        self.assertFalse(A.piu_nuova("", "0.3.1"))

    def test_disattivato_non_chiede(self):
        def mai():
            raise AssertionError("non deve chiedere a GitHub")
        s = A.stato(None, attivo=False, chiedi=mai)
        self.assertEqual(s["attuale"], __version__)
        self.assertFalse(s["nuova"])

    def test_cache_un_giorno(self):
        chiamate = []

        def finto():
            chiamate.append(1)
            return {"ultima": "99.0.0", "url": "https://example.invalid/r"}
        with tempfile.TemporaryDirectory() as d:
            s = A.stato(Path(d), chiedi=finto)
            self.assertTrue(s["nuova"])
            self.assertEqual(s["ultima"], "99.0.0")
            A.stato(Path(d), chiedi=finto)
            self.assertEqual(len(chiamate), 1)            # la seconda volta usa la cache
            f = Path(d) / "aggiornamento.json"
            dati = json.loads(f.read_text())
            dati["quando"] = time.time() - 2 * A.OGNI_SECONDI
            f.write_text(json.dumps(dati))
            A.stato(Path(d), chiedi=finto)
            self.assertEqual(len(chiamate), 2)            # scaduta: richiede

    def test_senza_rete_nessun_avviso(self):
        def giu():
            raise OSError("rete assente")
        with tempfile.TemporaryDirectory() as d:
            s = A.stato(Path(d), chiedi=giu)
            self.assertFalse(s["nuova"])
            self.assertEqual(s["ultima"], "")


if __name__ == "__main__":
    unittest.main()
