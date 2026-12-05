# Avvia la ricerca di Labellula su Windows e apre il browser.
# 1) cerca una porta tra 8765 e 8775 (salta altri programmi e altre installazioni di Labellula) e, se serve,
#    avvia il server in background (finestra nascosta);
#    il log va in dati\server.log
# 2) aspetta che risponda (al primo avvio carica indice e vettori: qualche secondo)
# 3) apre http://localhost:<porta> nel browser predefinito
# Per fermare il server: Gestione attività > python.exe, oppure
#   Get-NetTCPConnection -LocalPort 8765 -State Listen | % { Stop-Process -Id $_.OwningProcess }
# Per Ollama (ricerca per significato) serve che Ollama sia in esecuzione; senza, funziona la ricerca per parole.

$radice = Split-Path -Parent $PSScriptRoot          # cartella del repository
$config = Join-Path $radice "config.yaml"
# se config.yaml manca, il server lo crea copiando config.example.yaml
$dati = Join-Path $radice "dati"

# Stato di una porta: libera | nostra | vecchia (nostra, da riavviare) | altro.
# Un altro programma, o Labellula di un'altra cartella (due installazioni affiancate), non viene mai toccato.
function Stato-Porta($p) {
    try { $info = Invoke-RestMethod -TimeoutSec 2 "http://127.0.0.1:$p/api/info" }   # 127.0.0.1: niente attese su ::1
    catch {
        $occupata = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
        if ($occupata) { return "altro" } else { return "libera" }
    }
    if (-not $info.codice -or (-not $info.firma -and -not $info.archivio)) { return "altro" }
    if ((Resolve-Path $radice).Path.TrimEnd('\') -ne ([string]$info.codice).TrimEnd('\')) { return "altro" }
    if ($info.riavvio_necessario -or -not $info.firma) { return "vecchia" }
    return "nostra"
}

$porta = $null
foreach ($p in 8765..8775) {
    $s = Stato-Porta $p
    if ($s -eq "nostra" -or $s -eq "libera") { $porta = $p; break }
    if ($s -eq "vecchia") {
        # si chiude solo se il processo in ascolto è davvero Labellula di questa cartella
        Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue | ForEach-Object {
            $proc = Get-CimInstance Win32_Process -Filter "ProcessId = $($_.OwningProcess)" -ErrorAction SilentlyContinue
            if ($proc -and $proc.CommandLine -like "*labellula*") { Stop-Process -Id $_.OwningProcess -Force }
        }
        Start-Sleep 1
        if ((Stato-Porta $p) -eq "libera") { $porta = $p; break }
    }
}
if (-not $porta) {
    Add-Type -AssemblyName PresentationFramework
    [System.Windows.MessageBox]::Show("Nessuna porta libera tra 8765 e 8775.", "Labellula") | Out-Null
    exit 1
}
$indirizzo = "http://localhost:$porta/"

if ((Stato-Porta $porta) -ne "nostra") {
    $python = (Get-Command python -ErrorAction Stop).Source
    New-Item -ItemType Directory -Force $dati | Out-Null
    Start-Process -WindowStyle Hidden -WorkingDirectory $radice -FilePath $python `
        -ArgumentList @("-m", "labellula", "server", "--config", "`"$config`"", "--porta", "$porta", "--non-aprire") `
        -RedirectStandardOutput (Join-Path $dati "server.log") -RedirectStandardError (Join-Path $dati "server_errori.log")
    for ($i = 0; $i -lt 60 -and (Stato-Porta $porta) -ne "nostra"; $i++) { Start-Sleep -Milliseconds 500 }
    if ((Stato-Porta $porta) -ne "nostra") {
        Add-Type -AssemblyName PresentationFramework
        [System.Windows.MessageBox]::Show("Labellula non si è avviata. Guarda $dati\server_errori.log", "Labellula") | Out-Null
        exit 1
    }
}
Start-Process $indirizzo
