"""Lavoratore dell'elaborazione remota: gira sul PC con la GPU, prende le foto dal relay e le descrive
con l'Ollama locale.

    set LABELLULA_CHIAVE_LAVORATORE=...            (Windows; su macOS/Linux: export ...)
    python -m labellula.servizio.lavoratore --relay https://mqtt.baldisrl.com/labellula

È sempre il lavoratore a collegarsi al relay (in uscita): nessuna porta da aprire sul router.

Rispetto per il PC che lo ospita
- `--gpu-max 80`: dopo ogni foto si ferma il tempo necessario perché la GPU lavori al massimo l'80% del tempo
  (una foto da 6 s → 1,5 s di pausa). Se nvidia-smi c'è, controlla anche che l'utilizzo medio resti sotto.
- `--temperatura-max 80`: sopra questa temperatura (°C) aspetta che la scheda si raffreddi.
- Se la GPU è già occupata da altro (giochi, Labellula locale, altri programmi) aspetta: precedenza a chi usa il PC.
- `--orari 22-8`: lavora solo in quella fascia (facoltativo).
Il limite di potenza della scheda (nvidia-smi -pl) si imposta a parte, da amministratore: tools/lavoratore_windows.ps1.
"""
from __future__ import annotations

import argparse
import base64
import os
import platform
import shutil
import subprocess
import sys
import time

import requests

from ..motori import ErroreMotore, MotoreOllama


def leggi_gpu() -> dict | None:
    """Utilizzo (%), temperatura (°C), potenza e limite (W) della prima scheda NVIDIA; None senza nvidia-smi."""
    exe = shutil.which("nvidia-smi")
    if not exe and platform.system() == "Windows":
        p = r"C:\Windows\System32\nvidia-smi.exe"
        exe = p if os.path.exists(p) else None
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "--query-gpu=utilization.gpu,temperature.gpu,power.draw,power.limit,name",
                              "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        u, t, p, lim, *nome = [x.strip() for x in out.splitlines()[0].split(",")]
        num = lambda s: float(s) if s.replace(".", "", 1).isdigit() else 0.0
        return {"utilizzo": num(u), "temperatura": num(t), "potenza": num(p), "limite": num(lim),
                "nome": ",".join(nome).strip()}
    except Exception:
        return None


def pausa_per_limite(secondi_lavoro: float, gpu_max: float) -> float:
    """Pausa dopo un lavoro perché la GPU sia occupata al massimo `gpu_max`% del tempo."""
    if gpu_max >= 100 or secondi_lavoro <= 0:
        return 0.0
    return secondi_lavoro * (100.0 / max(gpu_max, 10) - 1.0)


def in_orario(orari: str, ora: int | None = None) -> bool:
    """'22-8' → dalle 22 alle 8; '' → sempre."""
    if not orari:
        return True
    ora = time.localtime().tm_hour if ora is None else ora
    da, a = (int(x) for x in orari.split("-"))
    return da <= ora < a if da < a else (ora >= da or ora < a)


class Lavoratore:
    def __init__(self, relay: str, chiave: str, ollama: str, modello: str, nome: str,
                 gpu_max: float = 80, temperatura_max: float = 80, orari: str = "", stampa=print):
        self.relay = relay.rstrip("/")
        self.chiave = chiave
        self.motore = MotoreOllama(ollama, modello)
        self.nome = nome
        self.gpu_max = gpu_max
        self.temperatura_max = temperatura_max
        self.orari = orari
        self.stampa = stampa
        self.fatte = 0
        self._ultimo_motivo = ""
        g = leggi_gpu()
        self.gpu = (g or {}).get("nome", "")             # «NVIDIA GeForce RTX 3080 Ti»: lo vedono gli utenti
        self._sessione = requests.Session()
        self._sessione.headers.update({"Authorization": f"Bearer {chiave}", "User-Agent": "LabellulaLavoratore"})

    def gpu_libera(self) -> tuple[bool, str]:
        g = leggi_gpu()
        if g is None:
            return True, ""
        if g["temperatura"] >= self.temperatura_max:
            return False, f"GPU a {g['temperatura']:.0f} °C (massimo {self.temperatura_max:.0f}): aspetto"
        if g["utilizzo"] >= 30:
            return False, f"GPU già occupata da altro ({g['utilizzo']:.0f}%): precedenza a chi usa il PC"
        return True, ""

    def un_giro(self) -> bool:
        """Prende e fa al massimo un lavoro. True se ne ha fatto uno."""
        if not in_orario(self.orari):
            self._segnala("fuori orario")
            time.sleep(60)
            return False
        libera, motivo = self.gpu_libera()
        if not libera:
            if motivo.split(" ")[:3] != self._ultimo_motivo.split(" ")[:3]:   # nel registro una volta sola, non ogni 30 s
                self.stampa(f"{time.strftime('%H:%M:%S')} {motivo}")
            self._ultimo_motivo = motivo
            self._segnala("GPU calda" if "°C" in motivo else "PC in uso")
            time.sleep(30)
            return False
        if self._ultimo_motivo:
            self.stampa(f"{time.strftime('%H:%M:%S')} GPU di nuovo libera: riprendo")
            self._ultimo_motivo = ""
        r = self._sessione.post(f"{self.relay}/lavoratore/prendi",
                                json={"nome": self.nome, "modello": self.motore.nome, "attesa": 25, "gpu": self.gpu},
                                timeout=60)
        r.raise_for_status()
        lavoro = r.json()
        if not lavoro.get("id"):
            return False
        t0 = time.time()
        try:
            risposta = self.motore.descrivi(base64.b64decode(lavoro["jpeg"]), lavoro["prompt"],
                                            ripetizioni=float(lavoro.get("ripetizioni", 1.1)),
                                            lunghezza=int(lavoro.get("lunghezza", 900)))
            esito = {"id": lavoro["id"], "nome": self.nome, "testo": risposta.testo,
                     "troncata": risposta.troncata, "modello": self.motore.nome}
        except Exception as ex:                       # l'errore torna al cliente, che non paga
            esito = {"id": lavoro["id"], "nome": self.nome, "errore": f"{type(ex).__name__}: {ex}"[:300]}
        secondi = time.time() - t0
        self._sessione.post(f"{self.relay}/lavoratore/risultato", json=esito, timeout=60)
        self.fatte += "errore" not in esito
        pausa = pausa_per_limite(secondi, self.gpu_max)
        self.stampa(f"{time.strftime('%H:%M:%S')} foto in {secondi:.1f} s "
                    f"{'OK' if 'errore' not in esito else 'ERRORE ' + esito['errore']}; pausa {pausa:.1f} s "
                    f"(totale {self.fatte})")
        time.sleep(pausa)
        return True

    def _segnala(self, motivo: str) -> None:
        """Dice al relay che questa GPU è accesa ma in pausa (gli utenti vedono «in pausa: PC in uso»)."""
        try:
            self._sessione.post(f"{self.relay}/lavoratore/stato",
                                json={"nome": self.nome, "motivo": motivo, "gpu": self.gpu}, timeout=15)
        except requests.RequestException:
            pass

    def gira(self) -> None:
        attesa = 10
        while True:                                   # all'accesso Ollama può partire dopo il lavoratore
            try:
                self.motore.controlla()
                break
            except ErroreMotore as ex:
                self.stampa(f"{time.strftime('%H:%M:%S')} {ex} Riprovo tra {attesa} s")
                time.sleep(attesa)
                attesa = min(attesa * 2, 300)
        self.stampa(f"Lavoratore «{self.nome}» collegato a {self.relay} con {self.motore.nome}; "
                    f"GPU al massimo {self.gpu_max:.0f}%, {self.temperatura_max:.0f} °C"
                    + (f", orari {self.orari}" if self.orari else "") + ". Ctrl+C per fermare.")
        attesa = 5
        while True:
            try:
                self.un_giro()
                attesa = 5
            except (requests.RequestException, ErroreMotore) as ex:
                self.stampa(f"{time.strftime('%H:%M:%S')} {ex}: riprovo tra {attesa} s")
                time.sleep(attesa)
                attesa = min(attesa * 2, 300)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Lavoratore dell'elaborazione remota di Labellula")
    ap.add_argument("--relay", required=True, help="es. https://mqtt.baldisrl.com/labellula")
    ap.add_argument("--ollama", default="http://localhost:11434")
    ap.add_argument("--modello", default="qwen3-vl:8b-instruct")
    ap.add_argument("--nome", default=platform.node() or "lavoratore")
    ap.add_argument("--gpu-max", type=float, default=80, help="percentuale massima di tempo GPU (default 80)")
    ap.add_argument("--temperatura-max", type=float, default=80, help="°C oltre cui si aspetta (default 80)")
    ap.add_argument("--orari", default="", help="es. 22-8: lavora solo in questa fascia")
    ap.add_argument("--registro", default="", help="file dove scrivere i messaggi (serve con pythonw, senza console)")
    args = ap.parse_args(argv)
    if args.registro:
        # Con pythonw (nessuna finestra) non c'è console: messaggi ed errori vanno in coda al file.
        registro = open(args.registro, "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = registro
    chiave = os.environ.get("LABELLULA_CHIAVE_LAVORATORE", "")
    if not chiave:
        print("Manca la variabile d'ambiente LABELLULA_CHIAVE_LAVORATORE.", file=sys.stderr)
        return 2
    try:
        Lavoratore(args.relay, chiave, args.ollama, args.modello, args.nome, args.gpu_max,
                   args.temperatura_max, args.orari, stampa=lambda s: print(s, flush=True)).gira()
    except KeyboardInterrupt:
        print("\nLavoratore fermato.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
