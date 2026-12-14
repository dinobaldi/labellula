"""Soggetti riconosciuti dal processore (0.4.0): smistatore, pacchetti, sezione SOGGETTI nella scheda."""
import tempfile
import unittest
from pathlib import Path

import numpy as np

from labellula import processore as P
from labellula import soggetti as G
from labellula.descrizione import file_scheda
from labellula.schede import leggi_file, leggi_testo
from tests.test_descrizione import foto_con_gps


def modello_finto():
    """Un «modello» con vettori dei testi casuali ma fissi: basta per provare smistatore e pacchetti."""
    frasi = sorted({f for v in G.MACRO.values() for f in v[0]} | {f for p in G.PACCHETTI.values() for f, _, _ in p})
    rng = np.random.default_rng(1)
    m = object.__new__(G.Soggetti)
    m.indice = {f: i for i, f in enumerate(frasi)}
    m.testi = G._norm(rng.normal(size=(len(frasi), 768))).astype(np.float32)
    return m


class TestSmistatore(unittest.TestCase):
    def test_cane_e_razza(self):
        m = modello_finto()
        beagle = next(f for f, it, _ in G.PACCHETTI["cani"] if it == "Beagle")
        v = G._norm(m.testi[m.indice["a dog"]] + m.testi[m.indice[beagle]])
        voci = G.riconosci(m, v)
        self.assertEqual(voci[0]["classe"], "cane")
        self.assertEqual(voci[0]["nome_it"], "Beagle")
        self.assertEqual(G.testo_soggetti(voci[:1]), "cane (Beagle)")

    def test_niente_se_nessuna_classe_supera_le_soglie(self):
        m = modello_finto()
        v = G._norm(-m.testi.mean(axis=0))            # opposto a tutti i nomi
        self.assertEqual(G.riconosci(m, v), [])
        self.assertIsNone(G.testo_soggetti([]))

    def test_testo_probabile_e_inglese(self):
        voci = [{"classe": "fiori", "it": "fiori", "en": "flowers", "p": .2, "nome_it": "girasole",
                 "nome_en": "sunflower", "certo": False},
                {"classe": "spiaggia", "it": "spiaggia", "en": "beach", "p": .1, "nome_it": "", "nome_en": "", "certo": False}]
        self.assertEqual(G.testo_soggetti(voci), "fiori (girasole, probabile); spiaggia")
        self.assertEqual(G.testo_soggetti(voci, "en"), "flowers (sunflower, probable); beach")

    def test_ogni_pacchetto_ha_una_classe(self):
        usati = {v[3] for v in G.MACRO.values() if v[3]}
        self.assertEqual(usati, set(G.PACCHETTI))


class SoggettiFinti:
    def analizza(self, im, salta=False):
        if salta:
            return [], None
        return ([{"classe": "computer", "it": "computer", "en": "computer", "p": .7, "nome_it": "Commodore PET",
                  "nome_en": "Commodore PET", "certo": True}], np.ones(8, dtype=np.float32))


class TestSchedaConSoggetti(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.radice = Path(self.tmp.name)
        (self.radice / "museo").mkdir()
        self.foto = self.radice / "museo" / "PET.jpg"
        foto_con_gps(self.foto)
        P._cfg.clear()
        P._inizializza(None, str(self.radice), "_txt", "it", False)
        P._sog = SoggettiFinti()

    def tearDown(self):
        P._sog = None
        self.tmp.cleanup()

    def test_sezione_soggetti_firma_e_vettore(self):
        p, esito, vet = P.lavora_foto(str(self.foto))
        self.assertEqual(esito, "fatta")
        self.assertEqual(len(vet), 16)                          # 8 valori float16
        s = leggi_file(file_scheda(self.foto, "_txt"))
        self.assertEqual(s.soggetti, "computer (Commodore PET)")
        self.assertIn("soggetti SigLIP", s.piede.get("Analizzato con", ""))

    def test_soggetti_spariti_tolgono_la_sezione(self):
        P.lavora_foto(str(self.foto))
        P._sog = type("Vuoto", (), {"analizza": lambda self, im, salta=False: ([], None)})()
        P._cfg["rifai"] = True
        P.lavora_foto(str(self.foto))
        self.assertNotIn("SOGGETTI:", file_scheda(self.foto, "_txt").read_text(encoding="utf-8"))

    def test_lettura_sezione(self):
        self.assertEqual(leggi_testo("TITOLO: x\n\nSUBJECTS: dog (Beagle)\n\n---\nFile: a.jpg\n").soggetti, "dog (Beagle)")

    def test_database_vettori(self):
        db = P._apri_vettori(self.radice / "v.sqlite")
        db.execute("INSERT OR REPLACE INTO vettori VALUES (?, ?, ?, ?)", ("a.jpg", "siglip-base", b"\0\0", 1.0))
        db.commit()
        self.assertEqual(db.execute("SELECT count(*) FROM vettori").fetchone()[0], 1)
        db.close()
