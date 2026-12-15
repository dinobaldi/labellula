"""Recupero dalla versione precedente: albero di famiglia, volti, impostazioni e indice.

Chi aggiorna scaricando lo ZIP si ritrova una cartella nuova e vuota: albero, conferme e volti stanno in `dati/`
della cartella vecchia, le impostazioni nel suo config.yaml. L'installatore lancia questo modulo, che cerca la
versione precedente e, se si dice di sì, ne copia i dati. La cartella vecchia viene solo letta.

    python -m labellula.recupero                    cerca la versione precedente e chiede conferma
    python -m labellula.recupero --da CARTELLA      recupera da quella cartella
"""
from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
import time
from pathlib import Path

ALBERO = Path("dati") / "volti" / "albero.json"
NON_COPIARE = {"avvio.lock", "server.pid", "server.log", "icona-creata", "hardware.json"}


def _e_labellula(p: Path) -> bool:
    return (p / "labellula" / "__init__.py").is_file()


def _ha_famiglia(p: Path) -> bool:
    """C'è un albero con delle persone, o dei volti analizzati? (aprire «Famiglia» non basta)"""
    try:
        if json.loads((p / ALBERO).read_text(encoding="utf-8")).get("persone"):
            return True
    except (OSError, ValueError, AttributeError):
        pass
    try:
        db = sqlite3.connect(f"{(p / 'dati' / 'volti' / 'volti.sqlite').resolve().as_uri()}?mode=ro", uri=True, timeout=10)
        try:
            return db.execute("SELECT 1 FROM volto LIMIT 1").fetchone() is not None
        finally:
            db.close()
    except (OSError, sqlite3.Error):
        return False


def _quando(p: Path) -> float:
    """Ultimo uso: la data più recente tra albero, volti, conferme, indice e impostazioni."""
    v = p / "dati" / "volti"
    tempi = [0.0]
    for f in (p / ALBERO, v / "conferme.json", v / "volti.sqlite", p / "dati" / "indice.sqlite3", p / "config.yaml"):
        try:
            tempi.append(f.stat().st_mtime)
        except OSError:
            pass
    return max(tempi)


def cerca_precedenti(nuova: Path, luoghi=None) -> list[Path]:
    """Le altre installazioni di Labellula con qualcosa da recuperare: prima quelle con l'albero, poi le più recenti."""
    nuova = nuova.resolve()
    casa = Path.home()
    luoghi = luoghi or [nuova.parent, nuova.parent.parent, casa, casa / "Downloads", casa / "Documents", casa / "Desktop"]
    trovate = set()
    for luogo in luoghi:
        try:
            sotto = [x for x in luogo.iterdir() if x.name.lower().startswith("labellula") and x.is_dir()]
        except OSError:
            continue
        for x in sotto:
            try:             # lo ZIP di Windows mette spesso una cartella dentro l'altra con lo stesso nome
                for y in [x, *(z for z in x.iterdir() if z.name.lower().startswith("labellula-") and z.is_dir())]:
                    if _e_labellula(y) and y.resolve() != nuova and ((y / "config.yaml").is_file() or (y / ALBERO).is_file()):
                        trovate.add(y.resolve())
            except OSError:
                continue
    return sorted(trovate, key=lambda p: (_ha_famiglia(p), _quando(p)), reverse=True)


def serve(nuova: Path) -> bool:
    """Qui non c'è ancora niente da perdere: né albero né volti."""
    return not _ha_famiglia(nuova)


def _copia(da: Path, a: Path) -> None:
    a.parent.mkdir(parents=True, exist_ok=True)
    if da.suffix in (".sqlite", ".sqlite3"):        # copia coerente anche se la versione vecchia è ancora aperta
        origine = sqlite3.connect(f"{da.resolve().as_uri()}?mode=ro", uri=True, timeout=30)
        try:
            copia = sqlite3.connect(str(a))
            try:
                origine.backup(copia)
            finally:
                copia.close()
        finally:
            origine.close()
        shutil.copystat(da, a)
    else:
        shutil.copy2(da, a)


def recupera(vecchia: Path, nuova: Path) -> dict:
    """Copia dati/ e config.yaml da `vecchia` a `nuova`. Quello che c'era in `nuova` resta in una copia datata."""
    vecchia, nuova = Path(vecchia).expanduser().resolve(), Path(nuova).resolve()
    if vecchia == nuova:
        raise ValueError("È la stessa cartella: indica quella della versione precedente.")
    if not (vecchia / "dati").is_dir() and not (vecchia / "config.yaml").is_file():
        raise FileNotFoundError(f"In {vecchia} non ci sono dati di Labellula.")
    ora = time.strftime("%Y%m%d-%H%M%S")
    provvisoria = nuova / f"dati-in-arrivo-{ora}"     # si copia tutto a parte e si scambia solo alla fine
    copiati = 0
    try:
        provvisoria.mkdir(parents=True)
        for f in sorted((vecchia / "dati").rglob("*")) if (vecchia / "dati").is_dir() else []:
            rel = f.relative_to(vecchia / "dati")
            if rel.parts[0] in NON_COPIARE or f.name.endswith(("-wal", "-shm", "-journal")) or not f.is_file():
                continue
            _copia(f, provvisoria / rel)
            copiati += 1
    except BaseException:
        shutil.rmtree(provvisoria, ignore_errors=True)
        raise
    dati = nuova / "dati"
    if dati.exists():
        dati.rename(nuova / f"dati-prima-{ora}")
    provvisoria.rename(dati)
    if (vecchia / "config.yaml").is_file():
        if (nuova / "config.yaml").is_file():
            shutil.copy2(nuova / "config.yaml", nuova / f"config.yaml.bak-{ora}")
        shutil.copy2(vecchia / "config.yaml", nuova / "config.yaml")
    return {"file": copiati, "albero": (nuova / ALBERO).is_file(), "volti": (dati / "volti" / "volti.sqlite").is_file()}


def main(argv=None) -> int:
    for flusso in (sys.stdout, sys.stderr):
        if hasattr(flusso, "reconfigure"):
            flusso.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(prog="python -m labellula.recupero",
                                 description="Recupera albero di famiglia, volti e impostazioni dalla versione precedente.")
    ap.add_argument("--da", default="", help="cartella della versione precedente (predefinita: la cerca)")
    a = ap.parse_args(argv)
    nuova = Path(__file__).resolve().parent.parent
    if a.da:
        vecchia = Path(a.da)
    else:
        precedenti = cerca_precedenti(nuova) if serve(nuova) else []
        if not precedenti:
            print("Nessuna versione precedente da cui recuperare i dati.")
            return 0
        vecchia = precedenti[0]
        cosa = "albero di famiglia, volti, ricerca e impostazioni" if _ha_famiglia(vecchia) else "ricerca e impostazioni"
        print(f"Ho trovato una versione precedente di Labellula:\n  {vecchia}\n  ultimo uso: "
              + time.strftime("%d/%m/%Y %H:%M", time.localtime(_quando(vecchia))))
        try:
            risposta = input(f"Recupero da lì {cosa}? La cartella vecchia non viene toccata. [S/n] ")
        except EOFError:
            risposta = "n"
        if risposta.strip().lower().startswith("n"):
            print("Non recupero niente. Per farlo più tardi:  python -m labellula.recupero")
            return 0
    try:
        r = recupera(vecchia, nuova)
    except (OSError, ValueError, sqlite3.Error) as ex:
        print(f"Recupero non riuscito: {ex}")
        return 1
    print(f"RECUPERATO: {r['file']} file" + (", albero di famiglia" if r["albero"] else "") + (", volti" if r["volti"] else "") + ".")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
