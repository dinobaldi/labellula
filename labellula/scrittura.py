"""Scrittura di una scheda «a sezioni»: più programmi scrivono la stessa scheda, ognuno solo la sua parte.

Dalla 0.4.0 la scheda ha due autori:
- il **processore** (gratuito, senza scheda video): LUOGO E PERIODO, OCCASIONE, PERSONE, ASPETTI FOTOGRAFICI
  e il piè di pagina tecnico (file, data, GPS, dimensioni, qualità, hash…), firmato «Analizzato con: …»;
- la **scheda video** (o i crediti): TITOLO, DESCRIZIONE, TESTI VISIBILI, CATEGORIA, PAROLE CHIAVE, OGGETTO e
  DUBBI, firmati «Generato con: …».
Il riconoscimento dei volti aggiunge «Persone riconosciute: …» nel piè di pagina.

Ognuno aggiorna solo le sezioni e le righe che passa ad `aggiorna_scheda`; il resto della scheda resta com'è.
Un piccolo file «.lock» accanto alla scheda evita che due programmi la scrivano nello stesso momento.
Il formato resta quello di sempre: le versioni precedenti di Labellula leggono queste schede senza problemi.
"""
from __future__ import annotations

import os
import re
import time
from pathlib import Path

# ordine delle sezioni nella scheda (intestazioni italiane e inglesi: le schede in fr/de/es usano quelle inglesi)
ORDINE_IT = ["TITOLO", "DESCRIZIONE", "TESTI VISIBILI", "LUOGO E PERIODO", "OCCASIONE", "CATEGORIA", "SOGGETTI", "PERSONE",
             "ASPETTI FOTOGRAFICI", "PAROLE CHIAVE", "OGGETTO", "DUBBI"]
ORDINE_EN = ["TITLE", "DESCRIPTION", "VISIBLE TEXT", "PLACE AND DATE", "OCCASION", "CATEGORY", "SUBJECTS", "PEOPLE",
             "PHOTOGRAPHIC ASPECTS", "KEYWORDS", "OBJECT", "DOUBTS"]
_TUTTE = ORDINE_IT + ORDINE_EN + ["NUMERO PERSONE RILEVATE"]     # quest'ultima: v4 legacy, solo per non perderla
_RE_SEZ = re.compile(r"^\s*(" + "|".join(re.escape(s) for s in sorted(_TUTTE, key=len, reverse=True)) + r")\s*:\s?(.*)$")

# sezioni del processore e della scheda video (nelle due lingue delle intestazioni)
SEZIONI_PROCESSORE = {"LUOGO E PERIODO", "OCCASIONE", "SOGGETTI", "PERSONE", "ASPETTI FOTOGRAFICI",
                      "PLACE AND DATE", "OCCASION", "SUBJECTS", "PEOPLE", "PHOTOGRAPHIC ASPECTS"}

# righe del piè di pagina: in quest'ordine; le altre (es. «Corretta a mano») restano dopo, come sono
ORDINE_PIEDE = ["File", "Cartella", "Data", "Luogo GPS", "Fotocamera", "Software", "Scatto", "Dimensioni", "Qualità",
                "Peso file", "Luminosità media", "Hash percettivo", "Nitidezza (indice)", "Indizi dalle cartelle",
                "Analizzato con", "Generato con", "Convertita", "Labellula", "Persone riconosciute"]
PIEDE_PROCESSORE = set(ORDINE_PIEDE[:15])                      # da «File» ad «Analizzato con»
_LEGACY = ("NUMERO PERSONE RILEVATE", "RICONOSCIMENTO BIOMETRICO", "NUMBER OF PERSONS", "BIOMETRIC IDENTITY")
AVVISO = "[ATTENZIONE"


def scomponi(testo: str) -> tuple[str, dict[str, str], list[str], list[str]]:
    """(avviso iniziale, {sezione: testo}, righe del piè di pagina, righe legacy in fondo)."""
    corpo, sep, piede = testo.partition("\n---\n")
    if not sep:
        corpo, piede = testo, ""
    avviso, sezioni, corrente = "", {}, None
    righe = corpo.splitlines()
    if corpo.lstrip().startswith(AVVISO):
        # l'avviso sta in testa, fino alla prima riga vuota
        fine = next((i for i, r in enumerate(righe) if not r.strip() and i > 0), len(righe))
        avviso, righe = "\n".join(righe[:fine]).strip(), righe[fine:]
    for r in righe:
        m = _RE_SEZ.match(r)
        if m:
            corrente = m.group(1)
            sezioni[corrente] = m.group(2).rstrip()
        elif corrente is not None:
            sezioni[corrente] += "\n" + r.rstrip()
        elif r.strip():                                  # testo prima della prima sezione: si conserva
            sezioni[""] = (sezioni.get("", "") + "\n" + r.rstrip()).strip("\n")
    sezioni = {k: v.strip() for k, v in sezioni.items()}
    p, legacy = [], []
    for r in piede.splitlines():
        if legacy or r.strip().upper().startswith(_LEGACY):
            legacy.append(r)
        elif r.strip():
            p.append(r.strip())
    return avviso, sezioni, p, legacy


def chiave(riga: str) -> str:
    return riga.split(":", 1)[0].strip()


def componi(avviso: str, sezioni: dict[str, str], piede: list[str], legacy: list[str] | None = None) -> str:
    ordine = {s: i for i, s in enumerate(ORDINE_IT)} | {s: i for i, s in enumerate(ORDINE_EN)}
    nomi = sorted(sezioni, key=lambda s: -1 if s == "" else ordine.get(s, 99))
    corpo = "\n\n".join((sezioni[s] if s == "" else f"{s}: {sezioni[s]}") for s in nomi if sezioni[s] is not None)
    op = {k: i for i, k in enumerate(ORDINE_PIEDE)}
    righe = sorted(piede, key=lambda r: op.get(chiave(r), len(ORDINE_PIEDE)))
    testo = (avviso + "\n\n" if avviso else "") + corpo + "\n\n---\n" + "\n".join(righe) + "\n"
    if legacy:
        testo += "\n".join(legacy).rstrip("\n") + "\n"
    return testo


class Blocco:
    """Blocco su una scheda tra processi diversi (anche su Windows): un file «.lock» creato in modo esclusivo.
    Un blocco più vecchio di 2 minuti è di un programma interrotto e si toglie."""

    def __init__(self, scheda: Path, attesa: float = 60):
        self.file = scheda.with_name(scheda.name + ".lock")
        self.attesa = attesa

    def __enter__(self):
        fine = time.time() + self.attesa
        while True:
            try:
                fd = os.open(self.file, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                return self
            except FileExistsError:
                try:
                    if time.time() - self.file.stat().st_mtime > 120:
                        self.file.unlink(missing_ok=True)
                        continue
                except OSError:
                    pass
                if time.time() > fine:
                    raise TimeoutError(f"scheda occupata da un altro programma: {self.file.name[:-5]}")
                time.sleep(0.05)

    def __exit__(self, *_):
        try:
            self.file.unlink(missing_ok=True)
        except OSError:
            pass


def aggiorna_scheda(dest: Path, sezioni: dict[str, str] | None = None, piede: list[str] | None = None,
                    chiavi_piede: set[str] | frozenset = frozenset(), avviso: str | None = None,
                    togli_sezioni: set[str] | frozenset = frozenset(), solo_se_mancano: bool = False,
                    prima=None) -> bool:
    """Scrive nella scheda solo le `sezioni` date e le righe di `piede` le cui chiavi sono in `chiavi_piede`
    (le vecchie righe con quelle chiavi si tolgono). Crea la scheda (e la cartella `_txt`) se non c'è.
    `avviso`: None = lascia quello che c'è, "" = toglilo. `solo_se_mancano`: non tocca sezioni già presenti.
    `prima(sezioni_attuali, testo_attuale)`: chiamata dentro il blocco; restituisce altre sezioni da scrivere
    (oppure None per lasciare la scheda com'è).
    Restituisce True se la scheda è cambiata."""
    if not dest.parent.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        from .cartella_schede import nascondi
        nascondi(dest.parent)          # «_txt» su Windows: attributo nascosto
    with Blocco(dest):
        try:
            vecchio = dest.read_text(encoding="utf-8", errors="replace")
        except FileNotFoundError:
            vecchio = ""
        av, sez, p, legacy = scomponi(vecchio) if vecchio else ("", {}, [], [])
        if prima is not None:
            extra = prima(dict(sez), vecchio)
            if extra is None:
                return False
            sezioni = {**(sezioni or {}), **extra}
        for s in togli_sezioni:
            sez.pop(s, None)
        for s, v in (sezioni or {}).items():
            if solo_se_mancano and sez.get(s):
                continue
            sez[s] = v
        if piede is not None:
            togli = set(chiavi_piede) | {chiave(r) for r in piede}
            p = [r for r in p if chiave(r) not in togli] + list(piede)
        if avviso is not None:
            av = avviso
        nuovo = componi(av, sez, p, legacy)
        if nuovo == vecchio:
            return False
        tmp = dest.with_name(dest.name + ".tmp")
        tmp.write_text(nuovo, encoding="utf-8")
        tmp.replace(dest)              # scrittura atomica: mai schede a metà
        return True


def coda(dest: Path, byte: int = 2500) -> str:
    try:
        with dest.open("rb") as fh:
            fh.seek(0, 2)
            fh.seek(max(0, fh.tell() - byte))
            return fh.read().decode("utf-8", "replace")
    except OSError:
        return ""


def descritta(dest: Path) -> bool:
    """La scheda ha la parte della scheda video («Generato con: …»)."""
    return "\nGenerato con:" in coda(dest)


def analizzata(dest: Path, versione: str = "") -> bool:
    """La scheda ha la parte del processore («Analizzato con: …», della `versione` se data)."""
    m = re.search(r"\nAnalizzato con: ([^\n]*)", coda(dest))
    return bool(m) and (not versione or versione in m.group(1))
