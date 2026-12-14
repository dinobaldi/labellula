import tempfile
import unittest
from pathlib import Path
from unittest import mock

from labellula.indice import costruisci


class TestRicostruzioneInCorso(unittest.TestCase):
    def test_file_temporaneo_occupato_da_un_messaggio_chiaro(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            d = Path(d)
            (d / "foto").mkdir()
            indice = d / "dati" / "indice.sqlite3"
            indice.parent.mkdir()
            (indice.parent / "indice.sqlite3.tmp").write_bytes(b"")
            with mock.patch.object(Path, "unlink", side_effect=PermissionError("in uso")):
                with self.assertRaises(RuntimeError) as ctx:
                    costruisci(d / "foto", indice, avanzamento=lambda *a: None)
            self.assertIn("già in corso", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
