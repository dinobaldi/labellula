"""Recupero dei dati dalla versione precedente (aggiornamento con lo ZIP)."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from labellula.recupero import cerca_precedenti, recupera, serve


class TestRecupero(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name).resolve()
        for n in ("labellula-0.3.1", "labellula-0.4.0", "labellula-0.4.4"):
            (self.base / n / "labellula").mkdir(parents=True)
            (self.base / n / "labellula" / "__init__.py").write_text("")
        self.nuova, self.vecchia = self.base / "labellula-0.4.4", self.base / "labellula-0.4.0"
        (self.base / "labellula-0.3.1" / "config.yaml").write_text("più recente ma senza albero")
        v = self.vecchia / "dati" / "volti"
        v.mkdir(parents=True)
        (v / "albero.json").write_text('{"persone": []}')
        (self.vecchia / "config.yaml").write_text("vecchio")
        (self.vecchia / "dati" / "server.pid").write_text("1")
        self.db = sqlite3.connect(str(v / "volti.sqlite"))       # ancora aperto, come se Labellula fosse in uso
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("CREATE TABLE volto (id INTEGER)")
        self.db.execute("INSERT INTO volto VALUES (7)")
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_trova_e_recupera(self):
        self.assertEqual(cerca_precedenti(self.nuova, [self.base])[0], self.vecchia)   # prima quella con l'albero
        self.assertTrue(serve(self.nuova))
        (self.nuova / "config.yaml").write_text("nuovo")
        (self.nuova / "dati").mkdir()
        (self.nuova / "dati" / "x").write_text("x")
        r = recupera(self.vecchia, self.nuova)
        self.assertTrue(r["albero"] and r["volti"])
        self.assertFalse(serve(self.nuova))
        self.assertEqual((self.nuova / "config.yaml").read_text(), "vecchio")
        self.assertEqual(len(list(self.nuova.glob("config.yaml.bak-*"))), 1)
        self.assertEqual(len(list(self.nuova.glob("dati-prima-*/x"))), 1)
        self.assertFalse((self.nuova / "dati" / "server.pid").exists())
        db = sqlite3.connect(str(self.nuova / "dati" / "volti" / "volti.sqlite"))
        self.assertEqual(db.execute("SELECT id FROM volto").fetchall(), [(7,)])
        db.close()
        self.assertTrue((self.vecchia / "dati" / "volti" / "albero.json").is_file())

    def test_cartella_sbagliata(self):
        with self.assertRaises(FileNotFoundError):
            recupera(self.base, self.nuova)
        with self.assertRaises(ValueError):
            recupera(self.nuova, self.nuova)


if __name__ == "__main__":
    unittest.main()
