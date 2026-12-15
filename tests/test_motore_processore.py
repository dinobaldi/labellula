"""Senza scheda video adatta: il processore è il motore predefinito e non chiede nessun codice."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from labellula.config import PREDEFINITI, Config, _unisci
from labellula.lavori import GestoreLavori
from labellula.motori import motore_in_uso, motore_predefinito

from .test_lavori import aspetta, foto


def config(base, **extra):
    return Config(dati=_unisci(PREDEFINITI, {"archivio": {"radice": str(base / "arch")}, "soggetti": {"attivi": False},
                                             **extra}), cartella_base=base)


class TestMotoreProcessore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name).resolve()
        for n in ("a.jpg", "sub/b.jpg", "sub2/c.jpg"):
            foto(self.base / "arch" / n)

    def tearDown(self):
        self.tmp.cleanup()

    def test_scelta_del_motore(self):
        remoto = {"modello": {"motore": "remoto"}}
        self.assertEqual(motore_in_uso(config(self.base, **remoto)), "processore")      # remoto senza codice
        con = config(self.base, **remoto, remoto={"codice": "LBL-AAAA-BBBB-CCCC"})
        self.assertEqual(motore_in_uso(con), "remoto")
        self.assertEqual(motore_predefinito(con, False), "remoto")                       # il codice non si perde
        self.assertEqual(motore_predefinito(config(self.base), False), "processore")
        self.assertEqual(motore_predefinito(config(self.base), True), "ollama")
        rete = config(self.base, modello={"ollama_url": "http://192.168.1.20:11434"})
        self.assertEqual(motore_predefinito(rete, False), "ollama")                      # Ollama di un altro PC

    def test_descrivi_senza_codice(self):
        g = GestoreLavori(config(self.base, modello={"motore": "remoto"}))
        arch = self.base / "arch"
        with mock.patch("labellula.processore.prepara_volti", return_value=False):
            self.assertEqual(g.conta(arch)["da_fare"], 3)
            g.avvia(str(arch), limite=2)
            st = aspetta(g, 60)
            self.assertEqual((st.get("fase"), st["risultato"]["fatte"]), ("finito", 2), st)
            g.avvia(str(arch), a_lotti=True)
            st = aspetta(g, 60)
        self.assertEqual((st.get("fase"), st["risultato"]["fatte"]), ("finito", 1), st)
        self.assertEqual(len(list(arch.rglob("_txt/*.txt"))), 3)
        self.assertEqual(g.conta(arch)["da_fare"], 0)


if __name__ == "__main__":
    unittest.main()
