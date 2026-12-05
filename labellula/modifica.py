"""Schede corrette a mano e campi derivati (testo alternativo).

Una scheda corretta dalla pagina riceve nel piè la riga «Corretta a mano: AAAA-MM-GG HH:MM»: da quel momento
`descrivi --aggiorna` e `--rifai` non la riscrivono più (per farla rifare all'AI basta cancellarla).
"""
from __future__ import annotations

import re
import time
from pathlib import Path

from .schede import SEZIONI, leggi_testo

MARCA = "Corretta a mano"
# ordine e intestazioni con cui la scheda viene riscritta (come il prompt v5)
ORDINE_IT = [("titolo", "TITOLO"), ("descrizione", "DESCRIZIONE"), ("testi", "TESTI VISIBILI"),
             ("luogo", "LUOGO E PERIODO"), ("occasione", "OCCASIONE"), ("categoria", "CATEGORIA"),
             ("persone", "PERSONE"), ("fotografia", "ASPETTI FOTOGRAFICI"), ("parole_chiave", "PAROLE CHIAVE"),
             ("dubbi", "DUBBI")]
ORDINE_EN = [("titolo", "TITLE"), ("descrizione", "DESCRIPTION"), ("testi", "VISIBLE TEXT"),
             ("luogo", "PLACE AND DATE"), ("occasione", "OCCASION"), ("categoria", "CATEGORY"),
             ("persone", "PEOPLE"), ("fotografia", "PHOTOGRAPHIC ASPECTS"), ("parole_chiave", "KEYWORDS"),
             ("dubbi", "DOUBTS")]
CAMPI_MODIFICABILI = {c for c, _ in ORDINE_IT}
_LEGACY = re.compile(r"^(NUMERO PERSONE RILEVATE|RICONOSCIMENTO BIOMETRICO|NUMBER OF PERSONS|BIOMETRIC IDENTITY)", re.M)


def corretta_a_mano(scheda: Path) -> bool:
    """Vero se la scheda è stata corretta dalla pagina (si legge solo la coda del file)."""
    try:
        with scheda.open("rb") as fh:
            fh.seek(0, 2)
            fh.seek(max(0, fh.tell() - 2500))
            return (MARCA + ":").encode() in fh.read()
    except OSError:
        return False


def correggi(scheda: Path, campi: dict) -> dict:
    """Riscrive i campi indicati (gli altri restano), aggiunge «Corretta a mano» nel piè e conserva
    tutto il resto del piè. Scrittura atomica. Restituisce i campi della scheda dopo la correzione."""
    testo = scheda.read_text(encoding="utf-8", errors="replace")
    corpo, sep, piede = testo.partition("\n---\n")
    if not sep:
        corpo, piede = testo, ""
    inglese = bool(re.search(r"^\s*(TITLE|DESCRIPTION)\s*:", corpo, re.M | re.I))
    s = leggi_testo(testo)
    for k, v in campi.items():
        if k not in CAMPI_MODIFICABILI:
            raise ValueError(f"campo non modificabile: {k}")
        v = " ".join(str(v).split())                       # una riga per campo: niente intestazioni finte
        if re.match(r"^(" + "|".join(SEZIONI) + r")\s*:", v, re.I):
            v = "- " + v
        setattr(s, k, v.lower() if k == "categoria" else v)
    righe = [f"{intest}: {getattr(s, campo)}" for campo, intest in (ORDINE_EN if inglese else ORDINE_IT)
             if getattr(s, campo)]
    # piè: riga «Corretta a mano» aggiornata, prima di eventuali blocchi legacy
    m = _LEGACY.search(piede)
    testa, coda = (piede[:m.start()], piede[m.start():]) if m else (piede, "")
    testa = "\n".join(r for r in testa.rstrip("\n").splitlines() if not r.startswith(MARCA + ":"))
    testa += ("\n" if testa else "") + f"{MARCA}: {time.strftime('%Y-%m-%d %H:%M')}\n"
    nuovo = "\n\n".join(righe) + "\n\n---\n" + testa + coda
    tmp = scheda.with_suffix(".tmp")
    tmp.write_text(nuovo, encoding="utf-8")
    tmp.replace(scheda)
    return {campo: getattr(s, campo) for campo, _ in ORDINE_IT}


def testo_alternativo(titolo: str, descrizione: str, massimo: int = 200) -> str:
    """Testo alternativo (attributo alt, lettori di schermo): il titolo e, se c'è spazio, la prima frase
    della descrizione. Niente «L'immagine mostra»: chi usa un lettore di schermo sa già che è un'immagine."""
    prima = re.split(r"(?<=[.!?])\s+", (descrizione or "").strip(), maxsplit=1)[0]
    prima = re.sub(r"^(L['’]immagine|La foto(grafia)?|The (image|photo)|This (image|photo))\s+(mostra|ritrae|raffigura|"
                   r"shows|depicts)\s+", "", prima, flags=re.I)
    prima = prima[:1].upper() + prima[1:]
    t = (titolo or "").strip().rstrip(".")
    if not t:
        out = prima
    elif not prima or len(t) + len(prima) + 2 > massimo:
        out = t + "."
    else:
        out = f"{t}. {prima}"
    return out if len(out) <= massimo else out[:massimo - 1].rsplit(" ", 1)[0] + "…"
