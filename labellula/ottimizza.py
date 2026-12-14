"""Ottimizza: trova i file uguali (copie di backup ripetute) e quanto spazio si libererebbe. NON cancella niente.

Prima raggruppa per dimensione, poi confronta un'impronta veloce (inizio e fine del file) e infine l'impronta
completa (BLAKE2b) solo dei candidati. Il risultato è un rapporto da leggere con calma:

    python -m labellula.ottimizza F:/ --uscita C:/Labellula-volti/ottimizza
      → doppioni.csv (ogni gruppo di file identici, con quello che proporrebbe di tenere)
      → cartelle.csv (coppie di cartelle che si ripetono, con i GB doppi)
      → riepilogo.txt
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

SALTA = {"$recycle.bin", "system volume information", ".fseventsd", ".spotlight-v100", ".temporaryitems"}
MIN_BYTE = 100 * 1024
# dove preferire l'originale (prima = più importante); le copie in cartelle di backup sono le prime da togliere
PRIORITA = ["foto e video\\famiglia", "foto e video", "documenti", "musica", "film"]


def _impronta(p: str, intera: bool, blocco: int = 1 << 20) -> str:
    h = hashlib.blake2b(digest_size=20)
    with open(p, "rb") as f:
        if not intera:
            h.update(f.read(65536))
            try:
                f.seek(-65536, 2)
            except OSError:
                pass
            h.update(f.read(65536))
        else:
            while b := f.read(blocco):
                h.update(b)
    return h.hexdigest()


def _rango(p: str) -> tuple:
    b = p.lower()
    cestino = ".trashes" in b or "cancellabile" in b
    for k, pref in enumerate(PRIORITA):
        if pref in b:
            return (cestino, k, len(p))
    return (cestino, len(PRIORITA), len(p))


def cartella_breve(p: str, livelli: int = 3) -> str:
    parti = Path(p).parent.parts
    return str(Path(*parti[:livelli])) if parti else p


def analizza(radici, uscita: Path):
    uscita.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    per_dim = defaultdict(list)
    n = 0
    cestini = defaultdict(int)
    for r in radici:
        for cart, sotto, files in os.walk(r):
            basso = cart.lower()
            sotto[:] = [d for d in sotto if d.lower() not in SALTA]
            for f in files:
                p = os.path.join(cart, f)
                try:
                    s = os.path.getsize(p)
                except OSError:
                    continue
                n += 1
                if ".trashes" in basso:
                    cestini[".Trashes (cestino del Mac)"] += s
                if s >= MIN_BYTE and not f.startswith("._"):
                    per_dim[s].append(p)
            if n and n % 100000 < len(files):
                print(f"elencati {n} file…", flush=True)
    cand = {s: ps for s, ps in per_dim.items() if len(ps) > 1}
    print(f"{n} file, {sum(len(v) for v in cand.values())} con la stessa dimensione di un altro", flush=True)
    gruppi = []
    fatti = 0
    for s, ps in sorted(cand.items(), key=lambda x: -x[0]):
        veloce = defaultdict(list)
        for p in ps:
            try:
                veloce[_impronta(p, False)].append(p)
            except OSError:
                pass
        for v in veloce.values():
            if len(v) < 2:
                continue
            piena = defaultdict(list)
            for p in v:
                try:
                    piena[_impronta(p, True)].append(p)
                except OSError:
                    pass
            for h, uguali in piena.items():
                if len(uguali) > 1:
                    gruppi.append((h, s, sorted(uguali, key=_rango)))
        fatti += 1
        if fatti % 2000 == 0:
            print(f"  confrontati {fatti}/{len(cand)} gruppi, {(time.time() - t0) / 60:.0f} min", flush=True)
    # rapporto
    spreco = sum(s * (len(u) - 1) for _, s, u in gruppi)
    coppie = defaultdict(lambda: [0, 0])
    with open(uscita / "doppioni.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["gruppo", "MB", "da_tenere", "copia"])
        for k, (h, s, u) in enumerate(sorted(gruppi, key=lambda g: -g[1] * (len(g[2]) - 1)), 1):
            for c in u[1:]:
                w.writerow([k, round(s / 1e6, 2), u[0], c])
                cp = coppie[(cartella_breve(c), cartella_breve(u[0]))]
                cp[0] += s
                cp[1] += 1
    with open(uscita / "cartelle.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["GB_doppi", "file", "cartella_con_le_copie", "originali_in"])
        for (c, o), (b, k) in sorted(coppie.items(), key=lambda x: -x[1][0]):
            w.writerow([round(b / 1e9, 2), k, c, o])
    righe = [f"File esaminati: {n}", f"Gruppi di file identici: {len(gruppi)}",
             f"Spazio occupato dalle copie in più: {spreco / 1e9:.1f} GB"]
    righe += [f"{k}: {v / 1e9:.1f} GB" for k, v in cestini.items()]
    righe += ["", "Cartelle con più copie (GB doppi → dove sono gli originali):"]
    for (c, o), (b, k) in sorted(coppie.items(), key=lambda x: -x[1][0])[:25]:
        righe.append(f"  {b / 1e9:7.1f} GB  {k:6d} file  {c}  →  {o}")
    righe.append(f"\nTempo: {(time.time() - t0) / 60:.0f} min. Nessun file è stato toccato.")
    (uscita / "riepilogo.txt").write_text("\n".join(righe), encoding="utf-8")
    print("\n".join(righe), flush=True)


def copertura(sorgente: str, archivio: str, uscita: Path):
    """Ogni file di `sorgente` (es. un vecchio disco di copia) ha un gemello identico in `archivio`?
    Se sì, il disco di copia si può liberare senza perdere niente. Non tocca nessun file."""
    uscita.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    def elenco(r):
        out = []
        for cart, sotto, files in os.walk(r):
            sotto[:] = [d for d in sotto if d.lower() not in SALTA]
            for f in files:
                p = os.path.join(cart, f)
                try:
                    out.append((p, os.path.getsize(p)))
                except OSError:
                    pass
        return out
    src = elenco(sorgente)
    print(f"{sorgente}: {len(src)} file", flush=True)
    dimensioni = {s for _, s in src}
    arch = defaultdict(list)
    for p, s in elenco(archivio):
        if s in dimensioni:
            arch[s].append(p)
    print(f"{archivio}: elencato, {(time.time() - t0) / 60:.0f} min", flush=True)
    cache = {}

    def imp(p):
        if p not in cache:
            cache[p] = _impronta(p, True)
        return cache[p]
    coperti, mancanti = 0, []
    byte_c = byte_m = 0
    for n, (p, s) in enumerate(src, 1):
        trovato = None
        try:
            if s == 0:
                trovato = "vuoto"
            else:
                h = imp(p)
                # prima i file con lo stesso nome, poi gli altri della stessa dimensione
                cand = sorted(arch.get(s, []), key=lambda c: os.path.basename(c).lower() != os.path.basename(p).lower())
                for c in cand:
                    if os.path.basename(c).lower() == os.path.basename(p).lower() or len(cand) <= 20:
                        if imp(c) == h:
                            trovato = c
                            break
        except OSError:
            pass
        if trovato:
            coperti += 1
            byte_c += s
        else:
            mancanti.append((p, s))
            byte_m += s
        if n % 5000 == 0:
            print(f"  {n}/{len(src)}  coperti {coperti}  mancanti {len(mancanti)}", flush=True)
    with open(uscita / "mancanti.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["MB", "file_senza_copia_identica"])
        for p, s in sorted(mancanti):
            w.writerow([round(s / 1e6, 2), p])
    righe = [f"{sorgente} confrontato con {archivio}",
             f"File con una copia identica: {coperti} ({byte_c / 1e9:.1f} GB)",
             f"File SENZA copia identica: {len(mancanti)} ({byte_m / 1e9:.1f} GB) → mancanti.csv",
             f"Tempo: {(time.time() - t0) / 60:.0f} min. Nessun file è stato toccato."]
    (uscita / "riepilogo.txt").write_text("\n".join(righe), encoding="utf-8")
    print("\n".join(righe), flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m labellula.ottimizza")
    ap.add_argument("radici", nargs="+")
    ap.add_argument("--uscita", required=True)
    ap.add_argument("--registro", default="")
    ap.add_argument("--copertura", default="", help="archivio in cui cercare le copie dei file delle radici (es. F:/)")
    a = ap.parse_args(argv)
    if a.registro:
        sys.stdout = sys.stderr = open(a.registro, "a", encoding="utf-8", buffering=1)
    if a.copertura:
        return copertura(a.radici[0], a.copertura, Path(a.uscita))
    analizza(a.radici, Path(a.uscita))


if __name__ == "__main__":
    main()
