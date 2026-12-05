"""Motori di descrizione: chi guarda la foto e scrive il testo.

Un motore riceve la copia ridotta (JPEG senza metadati) e il prompt, e restituisce il testo.
Motori: Ollama (locale o di un altro PC della rete), qualsiasi servizio compatibile con l'API OpenAI,\ne il servizio remoto a crediti di Labellula.

    class Motore:
        nome: str            # es. "qwen3-vl:8b-instruct"
        locale: bool         # True = la foto non lascia il PC
        def controlla(self) -> None: ...                       # solleva ErroreMotore se non è pronto
        def descrivi(self, jpeg: bytes, prompt: str, ripetizioni: float = 1.1, lunghezza: int = 900) -> Risposta: ...
"""
from __future__ import annotations

import base64
import re
from dataclasses import dataclass

import requests


class ErroreMotore(RuntimeError):
    pass


@dataclass
class Risposta:
    testo: str
    troncata: bool = False      # il modello ha esaurito i token


class MotoreOllama:
    locale = True

    def __init__(self, url: str, modello: str, timeout: int = 600):
        self.url = url.rstrip("/")
        self.nome = modello
        self.timeout = timeout

    def controlla(self) -> None:
        try:
            tags = requests.get(f"{self.url}/api/tags", timeout=5).json()
        except Exception:
            raise ErroreMotore("Ollama non risponde: avvialo (icona vicino all'orologio) e riprova.")
        nomi = [m["name"] for m in tags.get("models", [])]
        if self.nome not in nomi:
            raise ErroreMotore(f"Modello '{self.nome}' non trovato in Ollama (ollama pull {self.nome}). "
                               f"Presenti: {', '.join(nomi) or 'nessuno'}")

    def descrivi(self, jpeg: bytes, prompt: str, ripetizioni: float = 1.1, lunghezza: int = 900) -> Risposta:
        r = requests.post(
            f"{self.url}/api/chat",
            json={
                "model": self.nome, "stream": False, "keep_alive": "30m",
                "options": {"temperature": 0.2, "num_ctx": 8192, "num_predict": lunghezza,
                            "repeat_penalty": ripetizioni, "repeat_last_n": 256},
                "messages": [{"role": "user", "content": prompt,
                              "images": [base64.b64encode(jpeg).decode()]}],
            },
            timeout=self.timeout,
        )
        r.raise_for_status()
        j = r.json()
        testo = re.sub(r"<think>.*?</think>", "", j["message"]["content"], flags=re.S).strip()
        return Risposta(testo, j.get("done_reason") == "length")


class MotoreOpenAI:
    """Qualsiasi servizio con l'API «chat completions» di OpenAI: Ollama (/v1), vLLM, LM Studio, llama.cpp,
    oai-gateway, servizi in cloud. `url` è la base, per esempio http://192.168.1.29:11434/v1.
    La chiave, se serve, si legge da una variabile d'ambiente (non si scrive in config.yaml)."""

    def __init__(self, url: str, modello: str, chiave: str = "", timeout: int = 600):
        from .ollama_rete import tipo_rete
        self.url = url.rstrip("/")
        self.nome = modello
        self.chiave = chiave
        self.timeout = timeout
        self.locale = tipo_rete(self.url) in ("locale", "privata")   # su internet: niente percorsi nel prompt

    def _intestazioni(self) -> dict:
        return {"Authorization": f"Bearer {self.chiave}"} if self.chiave else {}

    def controlla(self) -> None:
        try:
            r = requests.get(f"{self.url}/models", headers=self._intestazioni(), timeout=10)
        except Exception:
            raise ErroreMotore(f"Il servizio {self.url} non risponde.")
        if r.status_code in (401, 403):
            raise ErroreMotore(f"Il servizio {self.url} rifiuta la chiave (variabile d'ambiente in modello.openai_chiave_env).")
        try:
            nomi = [m.get("id", "") for m in r.json().get("data", [])]
        except ValueError:
            nomi = []
        if nomi and self.nome not in nomi:       # alcuni servizi non elencano i modelli: si prova lo stesso
            raise ErroreMotore(f"Modello '{self.nome}' non disponibile su {self.url}. Presenti: {', '.join(nomi[:12])}")

    def descrivi(self, jpeg: bytes, prompt: str, ripetizioni: float = 1.1, lunghezza: int = 900) -> Risposta:
        corpo = {
            "model": self.nome, "temperature": 0.2, "max_tokens": lunghezza,
            # l'API OpenAI non ha repeat_penalty: la penalità di frequenza ne fa le veci
            "frequency_penalty": round(min(2.0, max(0.0, (ripetizioni - 1.0) * 2)), 2),
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()}},
            ]}],
        }
        r = requests.post(f"{self.url}/chat/completions", json=corpo, headers=self._intestazioni(), timeout=self.timeout)
        if r.status_code >= 400:
            raise ErroreMotore(f"{self.url}: errore {r.status_code} {r.text[:200]}")
        scelta = r.json()["choices"][0]
        testo = re.sub(r"<think>.*?</think>", "", scelta["message"].get("content") or "", flags=re.S).strip()
        return Risposta(testo, scelta.get("finish_reason") == "length")


class MotoreRemoto:
    """Elaborazione remota a crediti (servizio di Labellula). Al servizio arrivano solo la copia ridotta
    senza metadati e il prompt (senza cartelle, nomi di file e GPS, salvo `percorso_al_remoto`);
    la foto non viene salvata e la scheda viene scritta qui, accanto alla foto."""
    locale = False

    def __init__(self, url: str, codice: str, timeout: int = 900):
        self.url = url.rstrip("/")
        self.codice = codice.strip()
        self.timeout = timeout
        self.nome = "remoto"
        self.crediti: int | None = None

    def _intestazioni(self) -> dict:
        return {"Authorization": f"Bearer {self.codice}", "User-Agent": "Labellula"}

    def stato(self) -> dict:
        try:
            r = requests.get(f"{self.url}/v1/stato", headers=self._intestazioni(), timeout=10)
        except Exception:
            raise ErroreMotore("Il servizio di elaborazione remota non risponde: riprova più tardi.")
        if r.status_code == 401:
            raise ErroreMotore("Codice non valido. Controlla di averlo scritto bene (Elaborazione remota).")
        r.raise_for_status()
        return r.json()

    def controlla(self) -> None:
        if not self.codice:
            raise ErroreMotore("Per l'elaborazione remota serve un codice: pulsante «Elaborazione remota» nella pagina.")
        s = self.stato()
        self.crediti = s.get("crediti")
        if s.get("modello"):
            self.nome = f"{s['modello']} (remoto)"
        if not self.crediti:
            raise ErroreMotore("Crediti esauriti per questo codice. Per altri crediti: donazione su ctrlalt.museum/ctrlalter/ e conferma a dino@compvter.it.")

    def descrivi(self, jpeg: bytes, prompt: str, ripetizioni: float = 1.1, lunghezza: int = 900) -> Risposta:
        import time
        corpo = {"jpeg": base64.b64encode(jpeg).decode(), "prompt": prompt,
                 "ripetizioni": ripetizioni, "lunghezza": lunghezza}
        try:
            r = requests.post(f"{self.url}/v1/descrivi", json=corpo, headers=self._intestazioni(), timeout=120)
            fine = time.time() + self.timeout
            while r.status_code == 202:                  # in coda: si aspetta il risultato
                if time.time() > fine:
                    raise ErroreMotore("Il servizio remoto non ha risposto in tempo.")
                time.sleep(2)
                r = requests.get(f"{self.url}/v1/lavori/{r.json()['id']}", headers=self._intestazioni(), timeout=60)
        except requests.RequestException as ex:
            raise ErroreMotore(f"Servizio remoto non raggiungibile: {ex}")
        if r.status_code == 402:
            raise ErroreMotore("Crediti esauriti per questo codice.")
        if r.status_code == 401:
            raise ErroreMotore("Codice non valido.")
        if r.status_code >= 400:
            raise ErroreMotore(f"Servizio remoto: {r.json().get('errore', r.status_code) if r.content else r.status_code}")
        j = r.json()
        self.crediti = j.get("crediti", self.crediti)
        if j.get("modello"):
            self.nome = f"{j['modello']} (remoto)"
        return Risposta(j.get("testo", ""), bool(j.get("troncata")))


def crea_motore(cfg):
    import os
    m = cfg["modello"]
    tipo = m.get("motore", "ollama")
    if tipo == "ollama":
        return MotoreOllama(m["ollama_url"], m["nome"])
    if tipo == "openai":
        if not m.get("openai_url"):
            raise ErroreMotore("Motore 'openai': manca modello.openai_url in config.yaml (es. http://192.168.1.29:11434/v1).")
        chiave = os.environ.get(m.get("openai_chiave_env") or "", "") if m.get("openai_chiave_env") else ""
        return MotoreOpenAI(m["openai_url"], m["nome"], chiave)
    if tipo == "remoto":
        r = cfg.dati.get("remoto") or {}
        return MotoreRemoto(r.get("url") or URL_REMOTO, r.get("codice") or "")
    raise ErroreMotore(f"Motore '{tipo}' non disponibile (ollama, openai, remoto).")


URL_REMOTO = "https://mqtt.baldisrl.com/labellula"
