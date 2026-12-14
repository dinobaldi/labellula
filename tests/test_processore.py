"""Scheda a sezioni (0.4.0): il processore scrive la sua parte, la scheda video la sua, nessuno cancella l'altro."""
import tempfile
import unittest
from pathlib import Path

from labellula import foto as F
from labellula import processore as P
from labellula.descrizione import Opzioni, _versione_config, da_fare, esegui, file_scheda
from labellula.modifica import MARCA
from labellula.schede import leggi_file
from labellula.scrittura import Blocco, aggiorna_scheda, analizzata, descritta, scomponi
from tests.test_descrizione import MotoreFinto, foto_con_gps


class TestSchedaASezioni(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.radice = Path(self.tmp.name) / "archivio"
        (self.radice / "2022-05-12 museo Pavia - inaugurazione").mkdir(parents=True)
        self.foto = self.radice / "2022-05-12 museo Pavia - inaugurazione" / "PET.jpg"
        foto_con_gps(self.foto)
        self.dest = file_scheda(self.foto, "_txt")

    def tearDown(self):
        self.tmp.cleanup()

    def _processore(self):
        P._cfg.clear()
        P._inizializza(None, str(self.radice), "_txt", "it", False)      # senza modelli: niente conteggio volti
        return P.lavora_foto(str(self.foto))[1]

    def test_processore_crea_la_scheda_e_poi_la_salta(self):
        self.assertEqual(self._processore(), "fatta")
        s = leggi_file(self.dest)
        self.assertIn("Lombardy", s.luogo)
        self.assertIn("(dal GPS)", s.luogo)
        self.assertIn("inaugurazione", s.occasione)
        self.assertIn("foto orizzontale", s.fotografia)
        self.assertEqual(s.descrizione, "")
        self.assertTrue(analizzata(self.dest, P.VERSIONE_ANALISI))
        self.assertFalse(descritta(self.dest))
        self.assertEqual(self._processore(), "saltata")
        # la scheda video la considera ancora da fare
        _, lista, _ = da_fare(self.radice, [".jpg"], [], "_txt")
        self.assertEqual(lista, [self.foto])

    def test_scheda_video_aggiunge_la_sua_parte_e_non_tocca_il_resto(self):
        self._processore()
        aggiorna_scheda(self.dest, piede=["Persone riconosciute: Anna Rossi (moglie)"])
        luogo = leggi_file(self.dest).luogo
        r = esegui(self.radice, MotoreFinto(), Opzioni(radice=self.radice), [".jpg"], [], Path(self.tmp.name) / "d",
                   stampa=lambda s: None)
        self.assertEqual(r["fatte"], 1)
        s = leggi_file(self.dest)
        self.assertEqual(s.luogo, luogo)                     # «non determinabile» del modello ignorato
        self.assertIn("Commodore PET", s.descrizione)
        self.assertEqual(s.categoria, "hardware-vintage")
        self.assertEqual(s.piede.get("Persone riconosciute"), "Anna Rossi (moglie)")
        self.assertIn("Labellula", s.piede.get("Generato con", ""))
        self.assertTrue(descritta(self.dest) and analizzata(self.dest))
        _, lista, _ = da_fare(self.radice, [".jpg"], [], "_txt")
        self.assertEqual(lista, [])

    def test_scheda_v5_vecchia_resta_com_era(self):
        self.dest.parent.mkdir()
        self.dest.write_text("TITOLO: Vecchia\n\nLUOGO E PERIODO: Pavia (dalla cartella)\n\nPERSONE: due bambini\n\n---\n"
                             "File: PET.jpg\nGenerato con: m (prompt v5.5)\nLabellula: 0.3.1\n", encoding="utf-8")
        self._processore()
        s = leggi_file(self.dest)
        self.assertEqual((s.titolo, s.luogo, s.persone), ("Vecchia", "Pavia (dalla cartella)", "due bambini"))
        self.assertIn("inaugurazione", s.occasione)          # mancava: aggiunta
        self.assertEqual(s.piede.get("Labellula"), "0.3.1")  # la versione della descrizione resta

    def test_legacy_e_righe_sconosciute_restano(self):
        self.dest.parent.mkdir()
        testo = ("[ATTENZIONE: da controllare]\n\nDESCRIZIONE: x\n\n---\nFile: a.jpg\nCorretta a mano: no\n\n"
                 "NUMERO PERSONE RILEVATE: 2\nRICONOSCIMENTO BIOMETRICO\n- Paolo\n")
        self.dest.write_text(testo, encoding="utf-8")
        aggiorna_scheda(self.dest, sezioni={"OCCASIONE": "gita"})
        nuovo = self.dest.read_text(encoding="utf-8")
        self.assertIn("Corretta a mano: no", nuovo)
        self.assertIn("RICONOSCIMENTO BIOMETRICO\n- Paolo", nuovo)
        av, sez, _, _ = scomponi(nuovo)
        self.assertTrue(av.startswith("[ATTENZIONE"))
        self.assertEqual((sez["DESCRIZIONE"], sez["OCCASIONE"]), ("x", "gita"))

    def test_blocco(self):
        self.dest.parent.mkdir()
        with Blocco(self.dest):
            with self.assertRaises(TimeoutError):
                with Blocco(self.dest, attesa=0.2):
                    pass
        with Blocco(self.dest, attesa=0.2):                  # libero di nuovo
            pass

    def test_versione_del_config(self):
        self.assertEqual(_versione_config("v5"), "v6")       # «v5» prima della 0.4.0 = la predefinita
        self.assertEqual(_versione_config("v5.5"), "v5")
        self.assertEqual(_versione_config("v4"), "v4")
        self.assertEqual(_versione_config(None), "v6")

    def test_testi_del_processore(self):
        info, im = F.analizza(self.foto, self.radice)
        self.assertEqual(P.persone([], "it"), "nessun volto riconoscibile")
        self.assertEqual(P.persone([(120, 50.0, 0.95)], "it"), "1 persona, volto ben visibile")
        self.assertEqual(P.persone([(120, 5.0, 0.95)] * 5, "it"), "almeno 5 persone (5 volti, 5 ben visibili)")
        self.assertIn("foto di gruppo", P.aspetti(info, [(50, 1.0, 0.9)] * 5, "it"))
        self.assertIn("ritratto", P.aspetti(info, [(400, 80.0, 0.95)], "it"))
        self.assertIn("(from GPS)", P.sezioni(info, None, "en")["PLACE AND DATE"])


if __name__ == "__main__":
    unittest.main()


VECCHIA_V5 = """TITOLO: Commodore PET in vetrina

DESCRIZIONE: Un computer Commodore PET in una sala del museo.

TESTI VISIBILI: commodore

LUOGO E PERIODO: Pavia (dalla cartella); sala espositiva interna (dall'immagine)

OCCASIONE: inaugurazione (dalla cartella)

CATEGORIA: hardware-vintage

PERSONE: due visitatori osservano la vetrina

ASPETTI FOTOGRAFICI: luce artificiale

PAROLE CHIAVE: Commodore, PET, museo

DUBBI: nessuno

---
File: PET.jpg
Generato con: qwen3-vl:8b-instruct (prompt v5.5)
Labellula: 0.3.0
Persone riconosciute: Anna Rossi (moglie)
"""


class TestConversione(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.radice = Path(self.tmp.name) / "archivio"
        (self.radice / "2022-05-12 museo Pavia - inaugurazione").mkdir(parents=True)
        self.foto = self.radice / "2022-05-12 museo Pavia - inaugurazione" / "PET.jpg"
        foto_con_gps(self.foto)
        self.dest = file_scheda(self.foto, "_txt")
        self.dest.parent.mkdir()
        self.dest.write_text(VECCHIA_V5, encoding="utf-8")
        self.copia = Path(self.tmp.name) / "copia"

    def tearDown(self):
        self.tmp.cleanup()

    def _converti(self, prova=False):
        P._cfg.clear()
        P._inizializza(None, str(self.radice), "_txt", "it", False, True, str(self.copia), prova)
        return P.lavora_foto(str(self.foto))[1]

    def test_prova_non_scrive(self):
        self.assertEqual(self._converti(prova=True), "da convertire")
        self.assertEqual(self.dest.read_text(encoding="utf-8"), VECCHIA_V5)

    def test_converte_tiene_il_modello_e_ricalcola_il_processore(self):
        self.assertEqual(self._converti(), "convertita")
        s = leggi_file(self.dest)
        self.assertEqual(s.titolo, "Commodore PET in vetrina")
        self.assertEqual(s.categoria, "hardware-vintage")
        self.assertIn("Lombardy", s.luogo)                               # dal GPS, non più dal modello
        self.assertIn("Persone: due visitatori osservano la vetrina.", s.descrizione)
        self.assertNotIn("visitatori", s.persone)
        self.assertIn("da prompt v5.5 a v6", s.piede.get("Convertita", ""))
        self.assertEqual(s.piede.get("Persone riconosciute"), "Anna Rossi (moglie)")
        self.assertIn("(prompt v5.5)", s.piede.get("Generato con", ""))  # la descrizione resta quella
        self.assertTrue(analizzata(self.dest, P.VERSIONE_ANALISI) and descritta(self.dest))
        # copia della scheda com'era
        q = self.copia / self.dest.relative_to(self.radice)
        self.assertEqual(q.read_text(encoding="utf-8"), VECCHIA_V5)
        # una seconda volta non cambia niente; il processore normale la salta
        prima = self.dest.read_text(encoding="utf-8")
        self.assertEqual(self._converti(), "già nuova")
        self.assertEqual(self.dest.read_text(encoding="utf-8"), prima)

    def test_corretta_a_mano_non_si_tocca(self):
        self.dest.write_text(VECCHIA_V5 + MARCA + ": 08/12/2026\n", encoding="utf-8")
        self.assertEqual(self._converti(), "corretta a mano")

    def test_persone_vuote_non_vanno_in_descrizione(self):
        self.assertEqual(P.persone_in_descrizione({"PERSONE": "nessuna persona", "DESCRIZIONE": "x"}, "it"), {})
        self.assertEqual(P.persone_in_descrizione({"PEOPLE": "two kids", "DESCRIPTION": "A beach."}, "en"),
                         {"DESCRIPTION": "A beach. People: two kids."})


class TestOccasione(unittest.TestCase):
    def test_cartelle_generiche_non_sono_occasioni(self):
        for c in ("iPhone", "Pictures", "Download di Amazon Photos", "100APPLE", "WhatsApp Images", "2023", "Famiglia"):
            self.assertTrue(P._generica(c), c)
        for c in ("Cabina fotografica", "concerto De Focs Sommo", "ctrlalt.museum Pavia - inaugurazione"):
            self.assertFalse(P._generica(c), c)
