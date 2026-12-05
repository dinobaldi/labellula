"""Domande sull'archivio: «quando siamo stati a Torino?», «quali Commodore abbiamo fotografato al museo?».

Si cercano le schede più pertinenti (parole + significato, come nella ricerca) e un modello di testo risponde
usando SOLO quelle, citando le foto con [1], [2]... La risposta arriva con l'elenco delle foto citate.
Gira con lo stesso Ollama delle descrizioni (anche quello di un altro PC della rete) o con un motore "openai";
il modello si sceglie con modello.domande in config.yaml (vuoto = lo stesso che descrive le foto).
Il motore "remoto" a crediti non viene usato per le domande: le schede restano nella rete di casa.
"""
from __future__ import annotations

import re

import requests

from .indice import Filtri

ISTRUZIONI = """Sei l'archivista di un archivio fotografico privato. Rispondi alla domanda usando SOLO le schede qui sotto,
che descrivono alcune foto dell'archivio (titolo, data, cartella, luogo, descrizione).
- Rispondi in {lingua}, in modo breve e concreto (al massimo 6 frasi), con date e luoghi quando ci sono.
- Dopo ogni informazione cita la foto da cui viene con il suo numero tra parentesi quadre, per esempio [2].
- Se le schede non bastano per rispondere, dillo chiaramente e suggerisci cosa cercare. Non inventare niente.

DOMANDA: {domanda}

SCHEDE:
{schede}
"""
PAROLE_DOMANDA = set("""quando quanto quante quanti quale quali dove come cosa siamo stati stato stata state abbiamo
avete hanno fatto fatte foto fotografie fotografato fotografata immagini archivio tutte tutti delle della dello degli
nella nelle negli sono anche ancora qualche where when what which have been photos pictures""".split())
NOMI_LINGUE = {"it": "italiano", "en": "inglese", "fr": "francese", "de": "tedesco", "es": "spagnolo"}


def _riassunto(n: int, s: dict) -> str:
    descr = re.sub(r"\s+", " ", s.get("descrizione") or "")[:600]
    parti = [f"[{n}] {s.get('titolo') or s.get('nome')}",
             f"data: {s.get('data') or s.get('anno') or 'sconosciuta'}",
             f"cartella: {s.get('cartella') or '-'}"]
    if s.get("luogo"):
        parti.append(f"luogo: {s['luogo'][:200]}")
    if s.get("occasione"):
        parti.append(f"occasione: {s['occasione'][:150]}")
    return " | ".join(parti) + f"\n    {descr}"


def chiedi(domanda: str, indice, semantico, cfg, quante: int = 15, post=requests.post) -> dict:
    domanda = " ".join(domanda.split())[:500]
    if len(domanda) < 4:
        raise ValueError("Scrivi una domanda.")
    trovate = indice.cerca(Filtri(testo=domanda), per_pagina=quante, semantico=semantico, modo="misto")["risultati"]
    if len(trovate) < quante:                # domanda lunga: si aggiungono le foto di ogni parola importante
        visti = {r["id_foto"] for r in trovate}
        for w in [w for w in re.findall(r"\w{4,}", domanda) if w.lower() not in PAROLE_DOMANDA][:6]:
            for r in indice.cerca(Filtri(testo=w), per_pagina=quante, semantico=None, modo="parole")["risultati"]:
                if r["id_foto"] not in visti and len(trovate) < quante:
                    visti.add(r["id_foto"])
                    trovate.append(r)
    schede = [indice.scheda(r["id_foto"]) or r for r in trovate[:quante]]
    if not schede:
        return {"risposta": "Non ho trovato schede che riguardano la domanda: prova a cercare con altre parole.",
                "foto": [], "modello": ""}
    m = cfg["modello"]
    lingua = (cfg.dati.get("interfaccia") or {}).get("lingua") or (cfg.dati.get("descrizione") or {}).get("lingua") or "it"
    prompt = ISTRUZIONI.format(lingua=NOMI_LINGUE.get(lingua, "italiano"), domanda=domanda,
                               schede="\n".join(_riassunto(i, s) for i, s in enumerate(schede, 1)))
    nome = m.get("domande") or m["nome"]
    if m.get("motore") == "openai" and m.get("openai_url"):
        import os
        chiave = os.environ.get(m.get("openai_chiave_env") or "", "") if m.get("openai_chiave_env") else ""
        r = post(f"{m['openai_url'].rstrip('/')}/chat/completions", timeout=300,
                 headers={"Authorization": f"Bearer {chiave}"} if chiave else {},
                 json={"model": nome, "temperature": 0.1, "max_tokens": 600,
                       "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        testo = r.json()["choices"][0]["message"]["content"]
    else:
        r = post(f"{m['ollama_url'].rstrip('/')}/api/chat", timeout=300,
                 json={"model": nome, "stream": False, "keep_alive": "30m",
                       "options": {"temperature": 0.1, "num_ctx": 8192, "num_predict": 600},
                       "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        testo = r.json()["message"]["content"]
    testo = re.sub(r"<think>.*?</think>", "", testo, flags=re.S).strip()
    citate = sorted({int(n) for n in re.findall(r"\[(\d{1,2})\]", testo) if 1 <= int(n) <= len(schede)})
    foto = [{"n": n, "id_foto": schede[n - 1]["id_foto"], "titolo": schede[n - 1].get("titolo") or schede[n - 1].get("nome"),
             "data": schede[n - 1].get("data") or ""} for n in citate]
    return {"risposta": testo, "foto": foto, "modello": nome, "schede_lette": len(schede)}
