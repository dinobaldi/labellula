"""Correzioni a mano, testo alternativo, XMP, bozza ICCD, doppioni, domande, valutazione."""
import csv
import io
import sqlite3
import tempfile
import unittest
from unittest import mock
import xml.dom.minidom
from pathlib import Path

from PIL import Image

from labellula.config import PREDEFINITI, Config, _unisci, imposta_valore
from labellula.descrizione import Opzioni, da_fare, esegui
from labellula.indice import Indice, costruisci
from labellula.modifica import correggi, corretta_a_mano, testo_alternativo
from labellula.schede import leggi_file

from .test_descrizione import MotoreFinto

SCHEDA = """TITOLO: Commodore PET in esposizione

DESCRIZIONE: L'immagine mostra un computer Commodore PET su un tavolo. Accanto c'è un cartellino.

TESTI VISIBILI: commodore

LUOGO E PERIODO: museo, primavera

CATEGORIA: hardware-vintage

PAROLE CHIAVE: Commodore, PET, computer

---
File: pet.jpg
Cartella: museo
Data: 12/05/2022 10:00 (da EXIF)
Dimensioni: 1600x1067 px (Orizzontale)
Hash percettivo: ef6ad4d0d4a1986a
Nitidezza (indice): 340.2
Generato con: qwen3-vl:8b-instruct (prompt v5.5)
"""


def archivio(base: Path) -> Path:
    arch = base / "arch"
    (arch / "museo" / "_txt").mkdir(parents=True)
    for nome, phash, nit in (("pet", "ef6ad4d0d4a1986a", "340.2"), ("pet2", "ef6ad4d0d4a1986b", "500.0"),
                             ("altro", "0123456789abcdef", "100")):
        Image.new("RGB", (64, 48)).save(arch / "museo" / f"{nome}.jpg", "JPEG")
        (arch / "museo" / "_txt" / f"{nome}.txt").write_text(
            SCHEDA.replace("ef6ad4d0d4a1986a", phash).replace("340.2", nit), encoding="utf-8")
    return arch


class TestCorrezioni(unittest.TestCase):
    def test_correggi_conserva_il_resto_e_marca(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "x.txt"
            f.write_text(SCHEDA + "\nNUMERO PERSONE RILEVATE: 0\n", encoding="utf-8")
            correggi(f, {"luogo": "ctrlalt.museum, Pavia\nTITOLO: finto", "categoria": "Museo"})
            s = leggi_file(f)
            self.assertEqual(s.luogo, "ctrlalt.museum, Pavia TITOLO: finto")      # a capo tolto
            self.assertEqual(s.titolo, "Commodore PET in esposizione")     # nessuna intestazione finta
            self.assertEqual(s.categoria, "museo")
            self.assertEqual(s.piede["Generato con"], "qwen3-vl:8b-instruct (prompt v5.5)")
            self.assertTrue(corretta_a_mano(f))
            self.assertIn("NUMERO PERSONE RILEVATE", f.read_text(encoding="utf-8").split("Corretta a mano")[1])
            correggi(f, {"titolo": "Commodore PET 2001"})                   # una sola riga «Corretta a mano»
            self.assertEqual(f.read_text(encoding="utf-8").count("Corretta a mano:"), 1)
            with self.assertRaises(ValueError):
                correggi(f, {"piede": "x"})

    def test_le_correzioni_non_si_riscrivono(self):
        with tempfile.TemporaryDirectory() as t:
            arch = archivio(Path(t))
            correggi(arch / "museo" / "_txt" / "pet.txt", {"titolo": "Corretto"})
            _, lista, _ = da_fare(arch, [".jpg"], [], "_txt", rifai=True)
            self.assertEqual(sorted(f.name for f in lista), ["altro.jpg", "pet2.jpg"])
            esegui(arch, MotoreFinto(), Opzioni(), [".jpg"], [], Path(t) / "dati", rifai=True, stampa=lambda s: None)
            self.assertEqual(leggi_file(arch / "museo" / "_txt" / "pet.txt").titolo, "Corretto")

    def test_testo_alternativo(self):
        self.assertEqual(testo_alternativo("Commodore PET in esposizione",
                                           "L'immagine mostra un computer su un tavolo. Altro."),
                         "Commodore PET in esposizione. Un computer su un tavolo.")
        self.assertLessEqual(len(testo_alternativo("t", "parola " * 100)), 200)
        self.assertEqual(testo_alternativo("", ""), "")

    def test_config_valore_su_piu_righe(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "c.yaml"
            f.write_text('descrizione:\n  luoghi_noti:\n    Casa: "a"\n    Zio: "b"\n\n  lingua: "it"\n', encoding="utf-8")
            imposta_valore(f, "descrizione", "luoghi_noti", {"Casa": "abitazione"})
            import yaml
            d = yaml.safe_load(f.read_text(encoding="utf-8"))
            self.assertEqual(d["descrizione"], {"luoghi_noti": {"Casa": "abitazione"}, "lingua": "it"})


class TestEsportazioni(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.arch = archivio(self.base)

    def tearDown(self):
        self.tmp.cleanup()

    def test_xmp(self):
        from labellula.xmp import scrivi
        altro = self.arch / "museo" / "altro.xmp"
        altro.write_text("<x:xmpmeta>di Lightroom</x:xmpmeta>", encoding="utf-8")
        c = scrivi(self.arch, "_txt", [".jpg"], [], stampa=lambda s: None)
        self.assertEqual((c["scritti"], c["saltati_altro_programma"]), (2, 1))
        self.assertEqual(altro.read_text(encoding="utf-8"), "<x:xmpmeta>di Lightroom</x:xmpmeta>")
        x = xml.dom.minidom.parse(str(self.arch / "museo" / "pet.xmp"))
        parole = [n.firstChild.data for n in x.getElementsByTagName("dc:subject")[0].getElementsByTagName("rdf:li")]
        self.assertIn("hardware-vintage", parole)
        self.assertEqual(scrivi(self.arch, "_txt", [".jpg"], [], stampa=lambda s: None)["invariati"], 2)

    def test_iccd(self):
        from labellula.iccd import esporta
        for tipo in ("F", "PST"):
            out = self.base / f"{tipo}.csv"
            self.assertEqual(esporta(self.arch, out, tipo, "_txt", [".jpg"], [], fissi={"NCTR": "03", "cmpn": "Cognome, Nome"},
                                     stampa=lambda s: None), 3)
            righe = list(csv.reader(io.StringIO(out.read_text(encoding="utf-8-sig")), delimiter=";"))
            self.assertTrue(righe[0][0].startswith("TSK - Tipo scheda *"))
            self.assertEqual(righe[1][0], tipo)
            self.assertIn("da verificare", ";".join(righe[1]))
        f = {k.split(" - ")[0]: v for k, v in
             list(csv.DictReader(io.StringIO((self.base / "F.csv").read_text(encoding="utf-8-sig")), delimiter=";"))[0].items()}
        self.assertEqual((f["LRD"], f["DTSI"], f["DTZG"], f["DTM"]), ("2022/05/12", "2022", "XXI", "analisi tecnica"))
        self.assertEqual((f["OGTD"], f["MTX"], f["FVCF"], f["FVCM"]), ("fotografia digitale", "BN", ".jpeg", "1600, 1067"))
        self.assertEqual((f["SGTI"], f["NCTR"], f["CMPN"]), ("Commodore PET in esposizione", "03", "Cognome, Nome"))
        self.assertIn("NCTN", f["DA_COMPLETARE"])
        self.assertNotIn("NCTR", f["DA_COMPLETARE"].split(", "))
        p = {k.split(" - ")[0]: v for k, v in
             list(csv.DictReader(io.StringIO((self.base / "PST.csv").read_text(encoding="utf-8-sig")), delimiter=";"))[0].items()}
        self.assertEqual(p["CTC"], "Commodore | PET | computer")
        self.assertEqual((p["ISEI"], p["FTAX"]), ("commodore", "documentazione allegata"))
        self.assertIn("OGTD", p["DA_COMPLETARE"])
        out = self.base / "F.txt"
        esporta(self.arch, out, "F", "_txt", [".jpg"], [], formato="testo", stampa=lambda s: None)
        testo = out.read_text(encoding="utf-8")
        self.assertIn("SG - SOGGETTO", testo)
        self.assertIn("*NCTN Numero catalogo generale: [da compilare]", testo)

    def test_doppioni(self):
        from labellula.doppioni import gruppi
        idx = self.base / "indice.sqlite3"
        costruisci(self.arch, idx, estensioni=[".jpg"], avanzamento=lambda *a: None)
        g = gruppi(idx)
        self.assertEqual(len(g), 1)
        self.assertEqual([r["nome"] for r in g[0]], ["pet2.jpg", "pet.jpg"])     # prima la più nitida
        con = sqlite3.connect(idx)
        self.assertEqual(con.execute("SELECT phash FROM foto WHERE nome='altro.jpg'").fetchone()[0], "0123456789abcdef")
        con.close()

    def test_domande(self):
        from labellula.domande import chiedi
        idx = self.base / "indice.sqlite3"
        costruisci(self.arch, idx, estensioni=[".jpg"], avanzamento=lambda *a: None)
        cfg = Config(dati=_unisci(PREDEFINITI, {}), cartella_base=self.base)
        inviati = []

        class R:
            @staticmethod
            def raise_for_status():
                pass

            @staticmethod
            def json():
                return {"message": {"content": "Un Commodore PET al museo [1], e niente altro [9]."}}

        def post(url, json=None, timeout=None, headers=None):
            inviati.append(json)
            return R()
        ind = Indice(idx)
        r = chiedi("quali computer Commodore abbiamo fotografato?", ind, None, cfg, post=post)
        ind.chiudi()
        self.assertEqual([f["n"] for f in r["foto"]], [1])                       # [9] non esiste: ignorato
        self.assertIn("SCHEDE:", inviati[0]["messages"][0]["content"])
        self.assertIn("Commodore PET in esposizione", inviati[0]["messages"][0]["content"])

    def test_valutazione(self):
        from labellula.valuta import prepara, riepilogo
        out = self.base / "v.csv"
        self.assertEqual(prepara(self.arch, out, [".jpg"], [], ["_txt"], quante=2, stampa=lambda s: None), 2)
        righe = list(csv.DictReader(io.StringIO(out.read_text(encoding="utf-8-sig")), delimiter=";"))
        righe[0].update(titolo="2", descrizione="1", luogo_data="2", testi="1", errore_grave="")
        righe[1].update(titolo="0", descrizione="0", luogo_data="0", testi="0", errore_grave="1")
        with out.open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(righe[0]), delimiter=";")
            w.writeheader()
            w.writerows(righe)
        r = riepilogo(out, stampa=lambda s: None)
        v = next(iter(r.values()))
        self.assertEqual((v["foto"], v["punteggio"], v["errori_gravi_%"]), (2, 38, 50.0))


if __name__ == "__main__":
    unittest.main()


class TestMiniatureWebP(unittest.TestCase):
    def test_webp_leggere_e_pulizia(self):
        from labellula.miniature import GRIGLIA, PANNELLO, miniatura, pulisci_vecchie
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            foto = d / "f.jpg"
            Image.new("RGB", (4000, 3000), (120, 160, 200)).save(foto, quality=95)
            (d / "cache" / "ab").mkdir(parents=True)
            (d / "cache" / "ab" / "vecchia.jpg").write_bytes(b"x")
            self.assertEqual(pulisci_vecchie(d / "cache"), 1)
            g = miniatura(foto, d / "cache", "f.jpg", GRIGLIA)
            p = miniatura(foto, d / "cache", "f.jpg", PANNELLO)
            with Image.open(g) as a, Image.open(p) as b:
                self.assertEqual((a.format, max(a.size)), ("WEBP", 400))
                self.assertEqual((b.format, max(b.size)), ("WEBP", 1280))


class TestCartellaDati(unittest.TestCase):
    def test_tilde_e_variabili(self):
        import os
        from labellula.config import carica_config
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"LBL_PROVA": d}):
            (Path(d) / "config.yaml").write_text('dati:\n  cartella: "$LBL_PROVA/dati"\n', encoding="utf-8")
            self.assertEqual(carica_config(Path(d) / "config.yaml").cartella_dati, Path(d) / "dati")
            (Path(d) / "config.yaml").write_text('dati:\n  cartella: "~/labellula-dati"\n', encoding="utf-8")
            self.assertEqual(carica_config(Path(d) / "config.yaml").cartella_dati, Path.home() / "labellula-dati")


class TestCartellaSchede(unittest.TestCase):
    def test_nascosta_e_ritorno(self):
        from labellula.cartella_schede import cambia
        from labellula.indice import trova_foto
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for sotto in ("a", "a/b"):
                (d / sotto / "_txt").mkdir(parents=True)
                (d / sotto / "_txt" / "f.txt").write_text("TITOLO: x", encoding="utf-8")
                Image.new("RGB", (10, 10)).save(d / sotto / "f.jpg")
            (d / "a" / ".txt").mkdir()                                   # già esistente: si unisce
            (d / "a" / ".txt" / "f.txt").write_text("TITOLO: y", encoding="utf-8")
            r = cambia(d, "_txt", ".txt")
            self.assertEqual((r["rinominate"], r["unite"], r["doppie"]), (1, 1, 1))
            self.assertTrue((d / "a" / "b" / ".txt" / "f.txt").exists())
            self.assertEqual(len(list(trova_foto(d, [".jpg"], []))), 2)       # le cartelle .txt non sono foto
            r = cambia(d, ".txt", "_txt")      # in «a» era rimasta la scheda doppia in _txt: lì si unisce
            self.assertEqual((r["rinominate"], r["unite"]), (1, 1))


class TestQualita(unittest.TestCase):
    def test_classi_e_filtri(self):
        from labellula.foto import qualita
        from labellula.indice import Filtri, Indice, costruisci
        self.assertEqual(qualita(4032, 3024, 914.4), "12,2 MP (oltre 10 MP), nitida")
        self.assertEqual(qualita(800, 600, 50), "0,5 MP (fino a 1 MP), sfocata o mossa")
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for nome, (w, h), nit in (("grande", (4000, 3000), 900.0), ("piccola", (800, 600), 50.0)):
                Image.new("RGB", (10, 10)).save(d / f"{nome}.jpg")
                (d / "_txt").mkdir(exist_ok=True)
                (d / "_txt" / f"{nome}.txt").write_text(
                    f"TITOLO: {nome}\nDESCRIZIONE: x\n\n---\nDimensioni: {w}x{h} px (Orizzontale)\n"
                    f"Nitidezza (indice): {nit}\n", encoding="utf-8")
            costruisci(d, d / "i.sqlite3", estensioni=[".jpg"], salta_cartelle=[])
            ix = Indice(d / "i.sqlite3")
            nomi = lambda f: [r["nome"] for r in ix.cerca(f)["risultati"]]
            self.assertEqual(nomi(Filtri(risoluzione="10+")), ["grande.jpg"])
            self.assertEqual(nomi(Filtri(risoluzione="1")), ["piccola.jpg"])
            self.assertEqual(nomi(Filtri(nitidezza="sfocata")), ["piccola.jpg"])
            self.assertEqual(ix.scheda("grande.jpg")["megapixel"], 12.0)
            ix.chiudi()


class TestSchemaIndice(unittest.TestCase):
    def test_indice_vecchio_da_ricostruire(self):
        import sqlite3
        from labellula.indice import costruisci, da_ricostruire
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            self.assertTrue(da_ricostruire(d / "i.sqlite3"))
            costruisci(d, d / "i.sqlite3", estensioni=[".jpg"], salta_cartelle=[])
            self.assertFalse(da_ricostruire(d / "i.sqlite3"))
            con = sqlite3.connect(d / "i.sqlite3"); con.execute("DELETE FROM info WHERE chiave = 'schema'"); con.commit(); con.close()
            self.assertTrue(da_ricostruire(d / "i.sqlite3"))              # indice della 0.2


class TestProfiloMuseo(unittest.TestCase):
    def test_prompt_ed_etichetta(self):
        from labellula.descrizione import _prompt_v5, etichetta
        from labellula.foto import InfoFoto
        museo = _prompt_v5(InfoFoto(), "", ["altro"], con_percorso=False, profilo="museo")
        self.assertIn("undici sezioni", museo)
        self.assertIn("OGGETTO: solo se la foto documenta un oggetto", museo)
        generale = _prompt_v5(InfoFoto(), "", ["altro"], con_percorso=False)
        self.assertIn("dieci sezioni", generale)
        self.assertNotIn("OGGETTO", generale)
        self.assertIn("OBJECT:", _prompt_v5(InfoFoto(), "", ["other"], con_percorso=False, lingua="en", profilo="museo"))
        self.assertEqual(etichetta("v5", "it", "museo"), "v5.5+museo")
        self.assertEqual(etichetta("v5", "en", "museo"), "v5.5-en+museo")
        self.assertEqual(etichetta("v4", "it", "museo"), "v4")

    def test_iccd_pst_dall_oggetto(self):
        from labellula.iccd import campi_oggetto, valori
        from labellula.schede import leggi_testo as leggi
        testo = ("TITOLO: Oscilloscopio in laboratorio\nDESCRIZIONE: Un oscilloscopio.\n"
                 "OGGETTO: Definizione: oscilloscopio digitale; Denominazione: LeCroy WaveAce 214; Costruttore: LeCroy; "
                 "Materia: plastica, metallo; Tecnica: non determinabile; Datazione: 2010 circa (da modello noto)\n"
                 "DUBBI: nessuno\n\n---\nDimensioni: 2000x1500 px (Orizzontale)\n")
        s = leggi(testo)
        self.assertTrue(s.oggetto.startswith("Definizione: oscilloscopio digitale"))
        self.assertNotIn("tecnica", campi_oggetto(s.oggetto))
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "o.jpg"
            Image.new("RGB", (10, 10)).save(f)
            v = valori(s, "o.jpg", f, "PST", {})
        self.assertEqual((v["OGTD"], v["OGDN"], v["AUTN"], v["MTCM"]), ("oscilloscopio digitale", "LeCroy WaveAce 214", "LeCroy", "plastica, metallo"))
        self.assertEqual((v["DTSI"], v["DTZG"], v["DTM"]), ("2010", "XXI", "confronto"))

    def test_oggetto_tra_virgolette(self):
        from labellula.descrizione import ripulisci
        from labellula.iccd import campi_oggetto
        t = "OGGETTO: «Definizione: console da gioco; Costruttore: Nintendo; Datazione: anni '80 (da modello noto)»\nDUBBI: nessuno"
        self.assertEqual(ripulisci(t).splitlines()[0],
                         "OGGETTO: Definizione: console da gioco; Costruttore: Nintendo; Datazione: anni '80 (da modello noto)")
        self.assertEqual(campi_oggetto("«Definizione: console da gioco; Costruttore: Nintendo»")["definizione"], "console da gioco")

