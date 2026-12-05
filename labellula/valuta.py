"""Set di riferimento: valutare a mano la qualità delle schede e confrontare i modelli.

    python -m labellula valuta prepara --quante 200 [--schede _txt,_txt_gemma] [--uscita valutazione.csv]
    python -m labellula valuta riepilogo valutazione.csv

1. `prepara` sceglie N foto a caso (sempre le stesse a parità di --seme), equamente tra le categorie, e scrive un
   CSV con una riga per foto e per cartella di schede (una cartella per modello: per descrivere con un altro modello
   senza toccare le schede vere usa `descrivi --modello X --cartella-schede _txt_X`).
2. Si apre il CSV con Excel o LibreOffice, si guarda la foto e si mettono i voti: 0 = sbagliato, 1 = parziale,
   2 = giusto, per titolo, descrizione, luogo_data e testi; errore_grave = 1 se la scheda dice qualcosa di falso
   che inganna chi cerca (persona, luogo o oggetto inventato).
3. `riepilogo` calcola per ogni modello la media dei voti (in centesimi) e la percentuale di errori gravi.
"""
from __future__ import annotations

import csv
import random
from collections import defaultdict
from pathlib import Path

from .ids import id_foto
from .indice import trova_foto
from .schede import leggi_file

VOTI = ["titolo", "descrizione", "luogo_data", "testi"]


def prepara(radice: Path, uscita: Path, estensioni, salta_cartelle, cartelle_schede: list[str],
            quante: int = 200, seme: int = 2026, stampa=print) -> int:
    per_categoria: dict[str, list[Path]] = defaultdict(list)
    for foto in trova_foto(radice, estensioni, salta_cartelle):
        txt = foto.parent / cartelle_schede[0] / (foto.stem + ".txt")
        if all((foto.parent / c / (foto.stem + ".txt")).exists() for c in cartelle_schede):
            per_categoria[leggi_file(txt).categoria or "altro"].append(foto)
    caso = random.Random(seme)
    scelte: list[Path] = []
    gruppi = {k: caso.sample(v, len(v)) for k, v in sorted(per_categoria.items())}
    while len(scelte) < quante and any(gruppi.values()):          # a turno dalle categorie
        for k in list(gruppi):
            if gruppi[k] and len(scelte) < quante:
                scelte.append(gruppi[k].pop())
    with uscita.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["id_foto", "schede", "modello", "titolo_scheda", "descrizione_scheda", "luogo_scheda", "testi_scheda",
                    *VOTI, "errore_grave", "note"])
        for foto in scelte:
            for c in cartelle_schede:
                s = leggi_file(foto.parent / c / (foto.stem + ".txt"))
                w.writerow([id_foto(radice, foto), c, s.modello, s.titolo, s.descrizione, s.luogo, s.testi,
                            *[""] * len(VOTI), "", ""])
    stampa(f"{len(scelte)} foto ({len(scelte) * len(cartelle_schede)} righe da valutare) in {uscita}.")
    return len(scelte)


def riepilogo(file: Path, stampa=print) -> dict:
    somme: dict[str, dict] = {}
    with file.open(encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            voti = [int(r[v]) for v in VOTI if (r.get(v) or "").strip().isdigit()]
            if not voti:
                continue
            chi = f"{r['modello'] or '?'} [{r['schede']}]"
            s = somme.setdefault(chi, {"righe": 0, "punti": 0, "massimo": 0, "gravi": 0})
            s["righe"] += 1
            s["punti"] += sum(voti)
            s["massimo"] += 2 * len(voti)
            s["gravi"] += (r.get("errore_grave") or "").strip() in ("1", "sì", "si", "x", "X")
    out = {k: {"foto": v["righe"], "punteggio": round(100 * v["punti"] / v["massimo"]) if v["massimo"] else 0,
               "errori_gravi_%": round(100 * v["gravi"] / v["righe"], 1)} for k, v in somme.items()}
    for k, v in sorted(out.items(), key=lambda kv: -kv[1]["punteggio"]):
        stampa(f"{k}: {v['punteggio']}/100 su {v['foto']} foto, errori gravi {v['errori_gravi_%']}%")
    return out
