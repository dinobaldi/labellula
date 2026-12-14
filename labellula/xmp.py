"""File XMP accanto alle foto, con i dati delle schede: titolo, descrizione, parole chiave, luogo, testo alternativo.

    python -m labellula xmp [--cartella X] [--sovrascrivi]

Per FOTO.JPG scrive FOTO.xmp nella stessa cartella (il file della foto non viene toccato). Lo leggono
digiKam, darktable, Adobe Bridge, Photo Mechanic, Capture One e gli altri programmi che usano i «sidecar» XMP.
Campi: dc:title, photoshop:Headline (titolo), dc:description (descrizione), dc:subject (parole chiave e categoria),
Iptc4xmpCore:Location (luogo e periodo), Iptc4xmpCore:AltTextAccessibility (testo alternativo, IPTC 2021).

Un .xmp che esiste già e NON è stato scritto da Labellula (per esempio da Lightroom o darktable) non viene mai
toccato; quelli di Labellula si aggiornano solo con --sovrascrivi o se la scheda è più recente.
"""
from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

from .indice import trova_foto
from .modifica import testo_alternativo
from .schede import leggi_file

FIRMA = "Labellula"


def _alt(valore: str, lingua: str) -> str:
    return (f'<rdf:Alt><rdf:li xml:lang="x-default">{escape(valore)}</rdf:li>'
            f'<rdf:li xml:lang="{lingua}">{escape(valore)}</rdf:li></rdf:Alt>')


def persone_ritratte(s) -> list[str]:
    """I nomi certi da «Persone riconosciute: Marco Rossi (figlio, 9 anni); Paolo (figlio, probabile)» nel piè di
    pagina della scheda (scritta da `volti persone`). Le probabili non vanno nell'XMP: lì un nome è un'affermazione."""
    riga = (getattr(s, "piede", None) or {}).get("Persone riconosciute", "")
    out = []
    for pezzo in riga.split(";"):
        nome, _, det = pezzo.strip().partition(" (")
        if nome and "probabile" not in det:
            out.append(nome)
    return out


def componi(s, lingua: str = "it") -> str:
    parole = [p.strip() for p in (s.parole_chiave or "").split(",") if p.strip()]
    if s.categoria and s.categoria not in parole:
        parole.append(s.categoria)
    alt = testo_alternativo(s.titolo, s.descrizione)
    campi = []
    if s.titolo:
        campi.append(f"<dc:title>{_alt(s.titolo, lingua)}</dc:title>")
        campi.append(f"<photoshop:Headline>{escape(s.titolo)}</photoshop:Headline>")
    if s.descrizione:
        campi.append(f"<dc:description>{_alt(s.descrizione, lingua)}</dc:description>")
    if parole:
        campi.append("<dc:subject><rdf:Bag>" + "".join(f"<rdf:li>{escape(p)}</rdf:li>" for p in parole)
                     + "</rdf:Bag></dc:subject>")
    if s.luogo:
        campi.append(f"<Iptc4xmpCore:Location>{escape(s.luogo)}</Iptc4xmpCore:Location>")
    if alt:
        campi.append(f"<Iptc4xmpCore:AltTextAccessibility>{_alt(alt, lingua)}</Iptc4xmpCore:AltTextAccessibility>")
    persone = persone_ritratte(s)
    if persone:
        campi.append("<Iptc4xmpExt:PersonInImage><rdf:Bag>" + "".join(f"<rdf:li>{escape(p)}</rdf:li>" for p in persone)
                     + "</rdf:Bag></Iptc4xmpExt:PersonInImage>")
    if s.modello:
        campi.append(f"<xmp:CreatorTool>{FIRMA} ({escape(s.modello)})</xmp:CreatorTool>")
    else:
        campi.append(f"<xmp:CreatorTool>{FIRMA}</xmp:CreatorTool>")
    return ('<?xpacket begin="﻿" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'
            '<x:xmpmeta xmlns:x="adobe:ns:meta/">\n'
            ' <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">\n'
            '  <rdf:Description rdf:about=""\n'
            '    xmlns:dc="http://purl.org/dc/elements/1.1/"\n'
            '    xmlns:xmp="http://ns.adobe.com/xap/1.0/"\n'
            '    xmlns:photoshop="http://ns.adobe.com/photoshop/1.0/"\n'
            '    xmlns:Iptc4xmpCore="http://iptc.org/std/Iptc4xmpCore/1.0/xmlns/"\n'
            '    xmlns:Iptc4xmpExt="http://iptc.org/std/Iptc4xmpExt/2008-02-29/">\n   '
            + "\n   ".join(campi) +
            '\n  </rdf:Description>\n </rdf:RDF>\n</x:xmpmeta>\n<?xpacket end="w"?>\n')


def scrivi(radice: Path, cartella_txt: str, estensioni, salta_cartelle, sovrascrivi: bool = False,
           lingua: str = "it", stampa=print) -> dict:
    conta = {"scritti": 0, "saltati_altro_programma": 0, "senza_scheda": 0, "invariati": 0}
    for foto in trova_foto(radice, estensioni, salta_cartelle):
        txt = foto.parent / cartella_txt / (foto.stem + ".txt")
        if not txt.exists():
            conta["senza_scheda"] += 1
            continue
        dest = foto.with_suffix(".xmp")
        if dest.exists():
            vecchio = dest.read_text(encoding="utf-8", errors="replace")
            if f"<xmp:CreatorTool>{FIRMA}" not in vecchio:
                conta["saltati_altro_programma"] += 1        # XMP di un altro programma: non si tocca
                continue
            if not sovrascrivi and dest.stat().st_mtime >= txt.stat().st_mtime:
                conta["invariati"] += 1
                continue
        nuovo = componi(leggi_file(txt), lingua)
        tmp = dest.with_suffix(".xmp.tmp")
        tmp.write_text(nuovo, encoding="utf-8")
        tmp.replace(dest)
        conta["scritti"] += 1
    stampa(f"XMP scritti o aggiornati: {conta['scritti']}; invariati: {conta['invariati']}; "
           f"foto senza scheda: {conta['senza_scheda']}; lasciati com'erano perché di un altro programma: "
           f"{conta['saltati_altro_programma']}.")
    return conta
