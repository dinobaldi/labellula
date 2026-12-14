"""Avviso di versione nuova: una volta al giorno chiede a GitHub qual è l'ultima versione pubblicata.

A GitHub arriva solo la richiesta (come aprire la pagina del progetto): nessun dato su foto, schede o uso.
Si spegne con `aggiornamenti.controlla: false` in config.yaml. Senza rete, o se GitHub non risponde, non succede
niente: la pagina semplicemente non mostra l'avviso.
"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from pathlib import Path

from . import __version__

URL_ULTIMA = "https://api.github.com/repos/dinobaldi/labellula/releases/latest"
URL_PROGETTO = "https://github.com/dinobaldi/labellula"
OGNI_SECONDI = 24 * 3600


def numeri(versione: str) -> tuple[int, ...]:
    """«v0.3.10» → (0, 3, 10); il resto (es. «-beta») viene ignorato."""
    return tuple(int(n) for n in re.findall(r"\d+", (versione or "").split("-")[0])[:3]) or (0,)


def piu_nuova(ultima: str, attuale: str = __version__) -> bool:
    return numeri(ultima) > numeri(attuale)


def _contesto_ssl():
    """Certificati di certifi se c'è (arriva con requests): il Python di python.org su macOS spesso non ha
    quelli di sistema finché non si lancia «Install Certificates», e la richiesta fallirebbe."""
    import ssl
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def _chiedi_a_github(timeout: float = 4) -> dict:
    req = urllib.request.Request(URL_ULTIMA, headers={"Accept": "application/vnd.github+json",
                                                      "User-Agent": f"Labellula/{__version__}"})
    with urllib.request.urlopen(req, timeout=timeout, context=_contesto_ssl()) as r:
        d = json.load(r)
    return {"ultima": str(d.get("tag_name", "")).lstrip("v"), "url": d.get("html_url") or URL_PROGETTO}


def stato(cartella_dati: Path | None, attivo: bool = True, chiedi=_chiedi_a_github) -> dict:
    """{attuale, ultima, nuova, url}; l'ultima risposta resta in dati/aggiornamento.json per 24 ore."""
    out = {"attuale": __version__, "ultima": "", "nuova": False, "url": URL_PROGETTO, "controllo": attivo}
    if not attivo:
        return out
    cache = Path(cartella_dati) / "aggiornamento.json" if cartella_dati else None
    dati = {}
    try:
        if cache and cache.is_file():
            dati = json.loads(cache.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        dati = {}
    if not dati.get("ultima") or time.time() - float(dati.get("quando", 0)) > OGNI_SECONDI:
        try:
            dati = dict(chiedi(), quando=time.time())
            if cache:
                cache.parent.mkdir(parents=True, exist_ok=True)
                cache.write_text(json.dumps(dati), encoding="utf-8")
        except Exception:
            pass        # niente rete o GitHub non risponde: si riprova al prossimo avvio della pagina
    if dati.get("ultima"):
        out.update(ultima=dati["ultima"], url=dati.get("url") or URL_PROGETTO, nuova=piu_nuova(dati["ultima"]))
    return out
