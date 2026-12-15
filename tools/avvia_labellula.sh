#!/usr/bin/env sh
# Avvia la ricerca di Labellula su macOS e Linux e apre il browser.
# Cerca una porta tra 8765 e 8775: se c'è già Labellula di QUESTA cartella apre solo il browser; se è una sua
# versione precedente la chiude e la riavvia; un altro programma, o Labellula di un'altra cartella (due
# installazioni affiancate), non viene mai toccato: si usa la porta successiva.
# Se l'ambiente Python manca lo crea, e aggiorna le librerie quando requirements.txt cambia.
# Log in dati/server.log. Per fermarlo: pulsante «Chiudi Labellula» nella pagina, oppure kill $(cat dati/server.pid)
cd "$(dirname "$0")/.." || exit 1
CONFIG=config.yaml
# se config.yaml manca, il server lo crea copiando config.example.yaml
mkdir -p dati

# Un avvio alla volta (doppio clic ripetuto, avvio automatico): blocco con una cartella, che è atomica ovunque.
# Un blocco più vecchio di 5 minuti è di un avvio interrotto: si toglie. (Idea di vRoby, che usava flock.)
if ! mkdir dati/avvio.lock 2>/dev/null; then
  if [ -n "$(find dati/avvio.lock -maxdepth 0 -mmin +5 2>/dev/null)" ]; then rmdir dati/avvio.lock; mkdir dati/avvio.lock
  else echo "Labellula si sta già avviando: un attimo."; exit 0; fi
fi
trap 'rmdir dati/avvio.lock 2>/dev/null' EXIT INT TERM

# Sul Mac l'icona si crea anche qui, una volta sola: se l'installazione si era interrotta prima dell'ultimo passo mancava.
if [ "$(uname -s)" = "Darwin" ] && [ ! -f dati/icona-creata ]; then sh tools/crea_icona_mac.sh || true; fi

# Ambiente Python: se manca lo crea; se requirements.txt è cambiato (per esempio dopo un git pull) aggiorna le
# librerie. Così si parte anche senza aver lanciato l'installatore. (Idea di vRoby.)
if [ ! -x .venv/bin/python ]; then
  echo "Preparo l'ambiente Python (solo la prima volta, qualche minuto)…"
  "$(command -v python3 || command -v python)" -m venv .venv || { echo "Serve Python 3.10 o più recente: vedi la guida."; exit 1; }
fi
PY=.venv/bin/python
if [ ! -f .venv/.requisiti-installati ] || [ requirements.txt -nt .venv/.requisiti-installati ]; then
  echo "Installo o aggiorno le librerie di Labellula…"
  "$PY" -m pip install --disable-pip-version-check -q -r requirements.txt || { echo "Installazione delle librerie non riuscita."; exit 1; }
  "$PY" -m pip install --disable-pip-version-check -q --prefer-binary pillow-heif 2>/dev/null || true   # foto HEIC, facoltativo
  touch .venv/.requisiti-installati
fi

# Stato della porta: libera | nostra | vecchia (nostra, ma da riavviare) | altro
stato() { "$PY" - "$1" <<'EOF' 2>/dev/null
import json, os, socket, sys, urllib.request
porta = int(sys.argv[1])
try:
    d = json.load(urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/info", timeout=2))
except Exception:
    s = socket.socket(); s.settimeout(1)
    libera = s.connect_ex(("127.0.0.1", porta)) != 0
    s.close()
    print("libera" if libera else "altro"); sys.exit()
codice = d.get("codice")
if not codice or ("firma" not in d and "archivio" not in d):
    print("altro")                                    # risponde, ma non è Labellula
elif os.path.realpath(codice) != os.path.realpath("."):
    print("altro")                                    # Labellula di un'altra cartella: non si tocca
else:
    print("vecchia" if d.get("riavvio_necessario") or not d.get("firma") else "nostra")
EOF
}

risponde() { [ "$(stato "$1")" = "nostra" ]; }

PORTA=""
for p in 8765 8766 8767 8768 8769 8770 8771 8772 8773 8774 8775; do
  s=$(stato $p)
  if [ "$s" = "nostra" ] || [ "$s" = "libera" ]; then PORTA=$p; break; fi
  if [ "$s" = "vecchia" ]; then
    echo "Chiudo la versione precedente di Labellula ancora aperta (porta $p)…"
    PID=$(cat dati/server.pid 2>/dev/null)
    # solo se quel processo è davvero Labellula
    if [ -n "$PID" ] && ps -p "$PID" -o command= 2>/dev/null | grep -q "labellula"; then kill "$PID" 2>/dev/null; sleep 1; fi
    [ "$(stato $p)" = "libera" ] && { PORTA=$p; break; }
  fi
done
[ -z "$PORTA" ] && { echo "Nessuna porta libera tra 8765 e 8775."; exit 1; }

if ! risponde "$PORTA"; then
  # Un server di questa cartella già partito (per esempio mentre ricostruisce l'indice dopo un aggiornamento)
  # non è ancora in ascolto: si aspetta quello invece di avviarne un secondo.
  PID=$(cat dati/server.pid 2>/dev/null)
  if [ -n "$PID" ] && ps -p "$PID" -o command= 2>/dev/null | grep -q "labellula server"; then
    P=$(ps -p "$PID" -o command= | sed -n 's/.*--porta \([0-9]*\).*/\1/p'); [ -n "$P" ] && PORTA=$P
  else
    nohup "$PY" -m labellula server --config "$CONFIG" --porta "$PORTA" --non-aprire > dati/server.log 2>&1 &
    PID=$!
    echo $PID > dati/server.pid
  fi
  # Di solito risponde in pochi secondi; dopo un aggiornamento ricostruisce l'indice di ricerca e con molte schede
  # o un disco lento può volerci parecchio: si aspetta finché il server è vivo, fino a 2 ore.
  i=0
  while ! risponde "$PORTA" && kill -0 "$PID" 2>/dev/null && [ $i -lt 7200 ]; do
    [ $i -eq 15 ] && echo "Labellula sta preparando l'indice di ricerca (primo avvio o dopo un aggiornamento): può richiedere diversi minuti, il browser si aprirà da solo."
    [ $((i % 60)) -eq 0 ] && touch dati/avvio.lock 2>/dev/null       # il blocco resta «fresco» mentre si aspetta
    sleep 1; i=$((i + 1))
  done
  risponde "$PORTA" || { echo "Labellula non si è avviata: guarda dati/server.log"; exit 1; }
fi
URL="http://localhost:$PORTA/"
[ "$PORTA" != 8765 ] && echo "Labellula è su $URL (la porta 8765 è usata da un altro programma o da un'altra installazione)."
if command -v open >/dev/null 2>&1; then open "$URL"; else xdg-open "$URL" >/dev/null 2>&1 || echo "Apri $URL"; fi
