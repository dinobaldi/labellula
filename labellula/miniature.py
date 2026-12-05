"""Miniature delle foto, create al primo uso e conservate in una cache su disco."""
from __future__ import annotations

import hashlib
import threading
from pathlib import Path

from PIL import Image, ImageOps

from . import foto as _foto  # noqa: F401  (registra l'apertura delle foto HEIC, se pillow-heif c'è)

Image.MAX_IMAGE_PIXELS = None
_lock = threading.Lock()


GRIGLIA, PANNELLO, INTERA = 400, 1280, 3000        # lato lungo in pixel


def qualita(lato: int) -> int:
    """WebP: ~1/3 del peso del JPEG a parità di aspetto (griglia ~10 KB, pannello ~50 KB)."""
    return 72 if lato <= 600 else 78 if lato <= 1600 else 85


def file_miniatura(cache: Path, fid: str, lato: int) -> Path:
    h = hashlib.sha1(f"{fid}|{lato}|webp".encode("utf-8")).hexdigest()
    return cache / h[:2] / f"{h}.webp"


def pulisci_vecchie(cache: Path) -> int:
    """Toglie le miniature JPEG delle versioni prima della 0.3.0 (ora sono WebP): si ricreano da sole."""
    n = 0
    for f in cache.glob("*/*.jpg") if cache.is_dir() else []:
        try:
            f.unlink()
            n += 1
        except OSError:
            pass
    return n


def miniatura(foto: Path, cache: Path, fid: str, lato: int = GRIGLIA) -> Path:
    dest = file_miniatura(cache, fid, lato)
    if dest.exists() and dest.stat().st_mtime >= foto.stat().st_mtime:
        return dest
    with Image.open(foto) as im:
        im.draft("RGB", (lato * 2, lato * 2))  # decodifica JPEG ridotta: molto più veloce
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((lato, lato))
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(f".{threading.get_ident()}.tmp")
        im.save(tmp, "WEBP", quality=qualita(lato), method=4)  # senza EXIF
    with _lock:
        tmp.replace(dest)
    return dest
