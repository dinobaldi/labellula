#!/bin/sh
# Avvia Labellula su Linux e macOS (doppio clic o:  sh avvia-labellula.sh).
# La prima volta prepara da solo l'ambiente Python; per la configurazione completa (verifica dell'hardware,
# Ollama e modelli) c'è l'installatore:  sh tools/installa.sh
exec sh "$(dirname "$0")/tools/avvia_labellula.sh" "$@"
