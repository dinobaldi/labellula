"""Cartella delle schede: visibile (`_txt`, predefinita) o nascosta (`.txt`, come suggerito da vRoby).

    python -m labellula cartella-schede              # dice quale si usa
    python -m labellula cartella-schede nascosta     # _txt → .txt in tutto l'archivio, e config.yaml aggiornato
    python -m labellula cartella-schede visibile     # .txt → _txt

Su macOS e Linux le cartelle che iniziano con il punto sono nascoste da sole; su Windows Labellula mette anche
l'attributo «nascosto». Le schede non si rifanno: le cartelle vengono solo rinominate.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

NOMI = {"visibile": "_txt", "nascosta": ".txt"}


def nascondi(cartella: Path) -> None:
    """Su Windows mette l'attributo «nascosto» alle cartelle che iniziano con il punto (altrove non serve)."""
    if os.name != "nt" or not cartella.name.startswith("."):
        return
    try:
        import ctypes
        k = ctypes.windll.kernel32
        attributi = k.GetFileAttributesW(str(cartella))
        if attributi != -1 and not attributi & 0x2:
            k.SetFileAttributesW(str(cartella), attributi | 0x2)
    except Exception:
        pass


def cambia(radice: Path, vecchia: str, nuova: str) -> dict:
    """Rinomina tutte le cartelle `vecchia` in `nuova` sotto `radice`. Se `nuova` c'è già, sposta dentro
    le schede che mancano e lascia dove sono quelle doppie (le conta in `doppie`)."""
    out = {"rinominate": 0, "unite": 0, "doppie": 0}
    for cartella, sotto, _ in os.walk(radice):
        if vecchia not in sotto:
            continue
        sorgente, dest = Path(cartella) / vecchia, Path(cartella) / nuova
        if not dest.exists():
            sorgente.rename(dest)
            out["rinominate"] += 1
        else:
            for f in sorgente.iterdir():
                if (dest / f.name).exists():
                    out["doppie"] += 1
                else:
                    shutil.move(str(f), str(dest / f.name))
            if not any(sorgente.iterdir()):
                sorgente.rmdir()
            out["unite"] += 1
        nascondi(dest)
        sotto.remove(vecchia)
    return out
