# Elaborazione remota: relay e lavoratore

```
Labellula del cliente ──HTTPS──► relay (srvubt, Docker, dietro Caddy) ◄──HTTPS── lavoratore (PC con la GPU)
   copia ridotta + prompt            codici, coda in memoria                 si collega lui: nessuna porta aperta
```

- **Relay** (`labellula/servizio/relay.py`): codici e contatori in SQLite, foto **solo in memoria** e cancellate
  appena arriva la scheda (al massimo 15 minuti). Un credito = una foto descritta; gli errori non costano.
- **Lavoratore** (`labellula/servizio/lavoratore.py`): sul PC con la 3080 Ti; GPU al massimo l'80% del tempo,
  pausa sopra gli 80 °C, precedenza a chi usa il PC, fasce orarie facoltative.

## Relay su srvubt

```
cd ~/labellula-sviluppo && git pull
cd tools/servizio
echo "LABELLULA_CHIAVE_LAVORATORE=$(python3 -c 'import secrets;print(secrets.token_urlsafe(32))')" > .env
chmod 600 .env
docker compose up -d --build
```

Poi in `~/caddy/Caddyfile` il blocco di `Caddyfile.esempio` e `docker exec caddy caddy reload --config /etc/caddy/Caddyfile`.
Prova: `curl https://mqtt.baldisrl.com/labellula/salute` → `{"ok": true}`.

Codici (un codice per persona; i crediti si aggiungono con `ricarica`):

```
docker exec labellula-relay python -m labellula.servizio.relay codici crea --crediti 500 --note "beta Giulio"
docker exec labellula-relay python -m labellula.servizio.relay codici elenco
docker exec labellula-relay python -m labellula.servizio.relay codici ricarica LBL-XXXX-XXXX-XXXX 1000
```

Donazioni: chi dona su <https://ctrlalt.museum/ctrlalter/> con causale «Labellula» (al posto dei vantaggi ConTRoLALTer) manda la conferma a dino@compvter.it e riceve un codice
con i crediti in omaggio (per ora a mano, con `codici crea`; nella nota: nome, data e importo della donazione).
Crediti: 5 € → 500, 45 € → 5.000, 90 € → 10.000, 150 € → 20.000, donazione libera → 100 per euro. Validità annunciata:
365 giorni dalla consegna: il relay la applica da solo (`codici elenco` mostra la scadenza; `codici proroga CODICE 30` la allunga; `codici crea --giorni N` per durate diverse).

## Suggerimenti → issue su GitHub

La finestra **💬 Suggerimenti** di Labellula manda i messaggi al relay (`POST /v1/suggerimenti`, senza account,
5 all'ora per indirizzo). Il relay li salva sempre nel suo database
(`docker exec labellula-relay python -m labellula.servizio.relay suggerimenti`) e, se c'è il token, apre una
issue in `dinobaldi/labellula-beta` con il codice del mittente **mascherato**, la nota del codice e i crediti usati.

Token (una volta sola, da dinobaldi): GitHub › Settings › Developer settings › Fine-grained tokens › Generate new token;
Repository access: *Only select repositories* → `labellula-beta`; Permissions › Repository › **Issues: Read and write**
(nient'altro); scadenza a scelta. Poi su srvubt, in `~/labellula-relay/tools/servizio/.env`:

```
LABELLULA_GITHUB_TOKEN=github_pat_...
LABELLULA_GITHUB_REPO=dinobaldi/labellula-beta
```

e `docker compose up -d` per ricaricarlo. Senza token i suggerimenti restano solo nel database del relay.

## Lavoratore sul PC Windows

Da PowerShell, nella cartella di Labellula: `powershell -ExecutionPolicy Bypass -File tools\lavoratore_windows.ps1`
(chiede la chiave del relay, la salva come variabile dell'utente e crea l'attività che parte all'accesso).
Con `-LimitePotenza 80` (da amministratore) limita anche la potenza della scheda all'80% a ogni avvio.

## Numeri (28/11/2026, RTX 3080 Ti, qwen3-vl:8b-instruct)

~6 s a foto + 1,5 s di pausa per restare all'80% → ~480 foto all'ora, ~11.500 al giorno.
Corrente: ~0,2 € ogni 1.000 foto (350 W, 0,30 €/kWh).
