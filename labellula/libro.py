"""Cartella di appoggio del libro: le foto scelte per un fotolibro, copiate in una cartella sola.

Dalla pagina di Labellula (pulsante «📖 Libro» su ogni foto e pagina libro.html) si aggiungono e tolgono le foto;
qui si copiano. Le foto originali non si toccano mai: nella cartella di appoggio finisce una copia, chiamata con
data e ora di scatto («2015-08-14 16.33.12 DSCF0694.jpg») così l'ordine alfabetico è già l'ordine del libro.
Gli HEIC diventano JPG (i servizi di stampa spesso non li accettano).

Nella cartella:
  _libro.json        da dove viene ogni copia (per sapere se una foto è già nel libro)
  _tolte\\           le copie tolte dal libro (si possono rimettere a mano: niente viene cancellato)
  Da stampare\\      creata da «Prepara la stampa»: le stesse foto numerate 001, 002, … in ordine di data
Le foto copiate a mano nella cartella valgono come le altre.
"""
from __future__ import annotations

import csv
import json
import re
import shutil
import threading
import time
from datetime import datetime
from pathlib import Path

ESTENSIONI = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff", ".webp", ".raf", ".dng"}
MANIFESTO = "_libro.json"
TOLTE = "_tolte"
STAMPA = "Da stampare"
_blocco = threading.Lock()


def _pulito(s: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", s).strip(" .")[:150]


def data_scatto(p: Path) -> datetime | None:
    """Data e ora di scatto dall'EXIF (DateTimeOriginal, poi DateTime); None se non c'è."""
    try:
        from PIL import Image
        if p.suffix.lower() in (".heic", ".heif"):
            import pillow_heif
            pillow_heif.register_heif_opener()
        with Image.open(p) as im:
            ex = im.getexif()
            valore = ex.get_ifd(0x8769).get(0x9003) or ex.get(0x0132)
        if valore:
            return datetime.strptime(str(valore).strip()[:19], "%Y:%m:%d %H:%M:%S")
    except Exception:
        pass
    return None


def _data_da_testo(s: str) -> datetime | None:
    """«2015-08-14», «2015-08-14 16:33», «14/08/2015» all'inizio del testo."""
    s = (s or "").strip()
    for formato, n in (("%Y-%m-%d %H:%M:%S", 19), ("%Y-%m-%d %H:%M", 16), ("%Y-%m-%dT%H:%M:%S", 19),
                       ("%Y-%m-%d", 10), ("%d/%m/%Y %H:%M", 16), ("%d/%m/%Y", 10)):
        try:
            return datetime.strptime(s[:n], formato)
        except ValueError:
            continue
    return None


def copia_foto(src: Path, dest: Path) -> Path:
    """Copia per la stampa (stessa regola del Libro del tempo): HEIC → JPG, RAF → anteprima JPG; data ed EXIF
    conservati. Restituisce il file scritto (l'estensione può cambiare)."""
    from .volti import _copia_per_libro
    _copia_per_libro(src, dest)
    if dest.exists():
        return dest
    altro = dest.with_suffix(src.suffix.lower())
    return altro if altro.exists() else dest


class Libro:
    def __init__(self, cartella: str | Path):
        self.cartella = Path(cartella).expanduser()

    # ---------------------------------------------------------------- manifesto
    def _leggi(self) -> dict:
        try:
            d = json.loads((self.cartella / MANIFESTO).read_text(encoding="utf-8"))
            return d if isinstance(d, dict) and isinstance(d.get("foto"), dict) else {"foto": {}}
        except (OSError, ValueError):
            return {"foto": {}}

    def _scrivi(self, d: dict):
        self.cartella.mkdir(parents=True, exist_ok=True)
        tmp = self.cartella / (MANIFESTO + ".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.cartella / MANIFESTO)

    # ---------------------------------------------------------------- lettura
    def elenco(self) -> list[dict]:
        """Le foto nella cartella (anche quelle copiate a mano), in ordine di nome = ordine di data."""
        if not self.cartella.is_dir():
            return []
        man = self._leggi()["foto"]
        out = []
        for f in sorted(self.cartella.iterdir(), key=lambda x: x.name.lower()):
            if not f.is_file() or f.suffix.lower() not in ESTENSIONI or f.name.startswith("."):
                continue
            m = man.get(f.name, {})
            d = _data_da_testo(f.name.replace(".", ":", 2)) if re.match(r"\d{4}-\d\d-\d\d", f.name) else None
            out.append({"nome": f.name, "id_foto": m.get("id_foto", ""), "origine": m.get("origine", ""),
                        "didascalia": m.get("didascalia", ""), "anno": d.year if d else None,
                        "data": d.strftime("%Y-%m-%d") if d else "", "kb": f.stat().st_size // 1024})
        return out

    def ids(self) -> set[str]:
        """id_foto (percorso nell'archivio) delle foto già nel libro, se la copia c'è ancora."""
        man = self._leggi()["foto"]
        return {m["id_foto"] for nome, m in man.items() if m.get("id_foto") and (self.cartella / nome).exists()}

    def stato(self) -> dict:
        voci = self.elenco()
        return {"cartella": str(self.cartella), "esiste": self.cartella.is_dir(), "n": len(voci), "foto": voci,
                "ids": sorted(self.ids()), "da_stampare": (self.cartella / STAMPA).is_dir()}

    # ---------------------------------------------------------------- modifiche
    def aggiungi(self, src: Path, id_foto: str = "", data: str = "", didascalia: str = "") -> dict:
        """Copia la foto nella cartella del libro. Se c'è già (stessa origine) non la copia di nuovo."""
        src = Path(src)
        if not src.is_file():
            raise FileNotFoundError(f"Foto non trovata: {src}")
        with _blocco:
            d = self._leggi()
            origine = str(src.resolve())
            for nome, m in d["foto"].items():
                if m.get("origine") == origine and (self.cartella / nome).exists():
                    return {"nome": nome, "gia": True}
            quando = data_scatto(src) or _data_da_testo(data)
            prefisso = quando.strftime("%Y-%m-%d %H.%M.%S") if quando else "senza data"
            est = ".jpg" if src.suffix.lower() in (".heic", ".heif", ".raf", ".jpeg") else src.suffix.lower()
            base = _pulito(f"{prefisso} {src.stem}")
            dest, k = self.cartella / f"{base}{est}", 2
            while dest.exists() or dest.name in d["foto"]:
                dest, k = self.cartella / f"{base} ({k}){est}", k + 1
            scritto = copia_foto(src, dest)
            d["foto"][scritto.name] = {"origine": origine, "id_foto": id_foto, "didascalia": didascalia,
                                       "aggiunta": time.strftime("%Y-%m-%d %H:%M:%S")}
            self._scrivi(d)
            return {"nome": scritto.name, "gia": False}

    def _nome_sicuro(self, nome: str) -> Path:
        p = self.cartella / nome
        if not nome or Path(nome).name != nome or nome.startswith(".") or not p.is_file():
            raise FileNotFoundError(f"Non è nel libro: {nome}")
        return p

    def togli(self, nome: str = "", id_foto: str = "") -> dict:
        """Sposta la copia in _tolte (niente viene cancellato)."""
        with _blocco:
            d = self._leggi()
            if id_foto and not nome:
                nome = next((n for n, m in d["foto"].items() if m.get("id_foto") == id_foto
                             and (self.cartella / n).exists()), "")
            p = self._nome_sicuro(nome)
            tolte = self.cartella / TOLTE
            tolte.mkdir(exist_ok=True)
            dest, k = tolte / p.name, 2
            while dest.exists():
                dest, k = tolte / f"{p.stem} ({k}){p.suffix}", k + 1
            shutil.move(str(p), dest)
            d["foto"].pop(nome, None)
            self._scrivi(d)
            return {"tolta": nome}

    def percorso(self, nome: str) -> Path:
        return self._nome_sicuro(nome)

    def prepara_stampa(self) -> dict:
        """«Da stampare»: le foto del libro numerate 001, 002, … in ordine di data, pronte da caricare sul sito del
        fotolibro. Una «Da stampare» precedente non si cancella: passa in _tolte con data e ora."""
        voci = self.elenco()
        if not voci:
            raise ValueError("Il libro è vuoto: aggiungi prima qualche foto.")
        dest = self.cartella / STAMPA
        with _blocco:
            if dest.exists():
                (self.cartella / TOLTE).mkdir(exist_ok=True)
                shutil.move(str(dest), self.cartella / TOLTE / f"{STAMPA} {time.strftime('%Y-%m-%d %H.%M.%S')}")
            dest.mkdir()
            for n, v in enumerate(voci, 1):
                shutil.copy2(self.cartella / v["nome"], dest / f"{n:03d} {v['nome']}")
        return {"copiate": len(voci), "cartella": str(dest)}

    def importa_scelta(self, cartella_libro: Path, scelta: Path | None = None) -> dict:
        """Aggiunge le foto scelte in _sfoglia.html di un «Libro del tempo» (scelta_stampa.csv: colonne file;
        didascalia, percorsi relativi alla cartella di quel libro)."""
        cartella_libro = Path(cartella_libro)
        if scelta is None:
            cand = [cartella_libro / "scelta_stampa.csv", Path.home() / "Downloads" / "scelta_stampa.csv"]
            scelta = next((c for c in cand if c.exists()), None)
        if scelta is None or not Path(scelta).exists():
            raise FileNotFoundError("Non trovo scelta_stampa.csv: in _sfoglia.html premi «Esporta la scelta».")
        with open(scelta, encoding="utf-8-sig") as f:
            righe = list(csv.DictReader(f, delimiter=";"))
        nuove = gia = mancanti = 0
        for r in righe:
            src = cartella_libro / (r.get("file") or "")
            if not (r.get("file") and src.is_file()):
                mancanti += 1
                continue
            esito = self.aggiungi(src, data=r.get("didascalia", ""), didascalia=r.get("didascalia", ""))
            gia += esito["gia"]
            nuove += not esito["gia"]
        return {"nuove": nuove, "gia": gia, "mancanti": mancanti, "scelta": str(scelta)}


def miniatura(p: Path, lato: int = 360) -> bytes:
    """JPEG piccolo per la pagina del libro."""
    import io
    from PIL import Image, ImageOps
    if p.suffix.lower() in (".heic", ".heif"):
        import pillow_heif
        pillow_heif.register_heif_opener()
    with Image.open(p) as im:
        im.draft("RGB", (lato * 2, lato * 2))
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((lato, lato))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=82)
        return buf.getvalue()


def cartella_predefinita() -> Path:
    """Documenti/«Libro - foto scelte»: fuori dalle cartelle di foto, che spesso sono l'archivio."""
    documenti = Path.home() / "Documents"
    return (documenti if documenti.is_dir() else Path.home()) / "Libro - foto scelte"
