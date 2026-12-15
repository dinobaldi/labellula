#!/usr/bin/env sh
# Crea sul desktop del Mac «Labellula.command», l'avvio con doppio clic per questa cartella.
# Lo usano l'installatore e, la prima volta, l'avvio; a mano:   sh tools/crea_icona_mac.sh
RADICE=$(cd "$(dirname "$0")/.." && pwd)
F="$HOME/Desktop/Labellula.command"
mkdir -p "$RADICE/dati"
if { printf '#!/bin/sh\nexec sh "%s/tools/avvia_labellula.sh"\n' "$RADICE" > "$F"; } 2>/dev/null && chmod +x "$F"; then
  touch "$RADICE/dati/icona-creata"
  echo "Icona sul desktop: Labellula (Labellula.command). Se sposti la cartella di Labellula, ricreala con:  sh tools/crea_icona_mac.sh"
else
  echo "Non riesco a scrivere sul desktop. Consenti l'accesso in Impostazioni di Sistema › Privacy e sicurezza › File e cartelle › Terminale, poi:  sh tools/crea_icona_mac.sh"
  exit 1
fi
