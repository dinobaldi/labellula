"""Foto quasi uguali (raffiche, copie, versioni ritagliate) e, per ogni gruppo, la più nitida.

    python -m labellula doppioni [--distanza 6] [--uscita doppioni.csv]

Usa l'impronta percettiva (pHash, 64 bit) e l'indice di nitidezza già scritti nel piè delle schede:
non riapre le foto. Due foto sono «quasi uguali» se le impronte differiscono di al massimo `distanza` bit
(0 = identiche, 6 = stessa scena con piccole differenze). Non cancella e non sposta niente.
"""
from __future__ import annotations

import csv
import sqlite3
from pathlib import Path


def distanza(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def gruppi(file_indice: Path, massima: int = 6, stessa_cartella: bool = False) -> list[list[dict]]:
    """Gruppi di foto quasi uguali, dal più numeroso; in ogni gruppo la prima è la più nitida.
    `massima` al più 7 (oltre, il metodo veloce non garantisce di trovare tutte le coppie)."""
    massima = min(int(massima), 7)
    con = sqlite3.connect(f"file:{file_indice.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        righe = [dict(r) for r in con.execute(
            "SELECT id_foto, cartella, nome, titolo, phash, nitidezza, data FROM foto WHERE phash <> ''")]
    except sqlite3.OperationalError:
        raise SystemExit("L'indice è di una versione precedente: lancia prima «python -m labellula indicizza».")
    finally:
        con.close()
    # unione-ricerca; per non confrontare tutte le coppie si divide l'impronta in 8 pezzi da 8 bit:
    # se due impronte differiscono di al massimo 7 bit, almeno un pezzo è uguale (piccionaia)
    genitore = list(range(len(righe)))

    def radice(i):
        while genitore[i] != i:
            genitore[i] = genitore[genitore[i]]
            i = genitore[i]
        return i
    valori = [int(r["phash"], 16) for r in righe]
    secchi: dict[str, list[int]] = {}
    for i, r in enumerate(righe):
        for k in range(8):
            secchi.setdefault(f"{k}:{r['phash'][k * 2:(k + 1) * 2]}", []).append(i)
    for indici in secchi.values():
        for a in range(len(indici)):
            for b in range(a + 1, len(indici)):
                i, j = indici[a], indici[b]
                if stessa_cartella and righe[i]["cartella"] != righe[j]["cartella"]:
                    continue
                if bin(valori[i] ^ valori[j]).count("1") <= massima:
                    genitore[radice(i)] = radice(j)
    per_gruppo: dict[int, list[dict]] = {}
    for i, r in enumerate(righe):
        per_gruppo.setdefault(radice(i), []).append(r)
    out = [sorted(g, key=lambda r: -(r["nitidezza"] or 0)) for g in per_gruppo.values() if len(g) > 1]
    return sorted(out, key=len, reverse=True)


def esporta(file_indice: Path, uscita: Path, massima: int = 6, stampa=print) -> int:
    gg = gruppi(file_indice, massima)
    with uscita.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["gruppo", "consigliata", "id_foto", "titolo", "data", "nitidezza", "distanza_dalla_consigliata"])
        for n, g in enumerate(gg, 1):
            for k, r in enumerate(g):
                w.writerow([n, "sì" if k == 0 else "", r["id_foto"], r["titolo"] or "", r["data"] or "",
                            r["nitidezza"] if r["nitidezza"] is not None else "",
                            distanza(g[0]["phash"], r["phash"])])
    foto = sum(len(g) for g in gg)
    stampa(f"{len(gg)} gruppi di foto quasi uguali ({foto} foto, {foto - len(gg)} oltre alla più nitida di ogni gruppo) "
           f"in {uscita}. Non è stato cancellato niente.")
    return len(gg)
