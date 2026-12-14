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

# Un server di questa cartella già partito (per esempio mentre ricostruisce l'indice dopo un aggiornamento)
# non è ancora in ascolto: non se ne avvia un secondo, si aspetta quello.
function Server-In-Avvio {
    Get-CimInstance Win32_Process -Filter "Name like 'python%'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -like "*labellula*server*" -and $_.CommandLine -like "*$config*" } |
        Select-Object -First 1
}

$porta = $null
$gia = Server-In-Avvio
if ($gia -and $gia.CommandLine -match '--porta\s+(\d+)') { $porta = [int]$Matches[1] }
foreach ($p in $(if ($porta) { @() } else { 8765..8775 })) {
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
    $server = Server-In-Avvio
    if (-not $server) {
        $python = Join-Path $radice ".venv\Scripts\python.exe"      # ambiente dell'installatore, se c'è
        if (-not (Test-Path $python)) { $python = (Get-Command python -ErrorAction Stop).Source }
        New-Item -ItemType Directory -Force $dati | Out-Null
        $server = Start-Process -WindowStyle Hidden -WorkingDirectory $radice -FilePath $python -PassThru `
            -ArgumentList @("-m", "labellula", "server", "--config", "`"$config`"", "--porta", "$porta", "--non-aprire") `
            -RedirectStandardOutput (Join-Path $dati "server.log") -RedirectStandardError (Join-Path $dati "server_errori.log")
        $pid_server = $server.Id
    } else {
        $pid_server = $server.ProcessId
    }
    # Di solito risponde in pochi secondi. Dopo un aggiornamento ricostruisce l'indice di ricerca e, con molte
    # schede o un disco lento, può volerci parecchio: si avvisa una volta (senza bloccare) e si aspetta
    # finché il server è vivo, fino a 2 ore.
    $avvisato = $false
    $t0 = Get-Date
    while ((Stato-Porta $porta) -ne "nostra") {
        if (-not (Get-Process -Id $pid_server -ErrorAction SilentlyContinue)) { break }
        if (((Get-Date) - $t0).TotalHours -gt 2) { break }
        if (-not $avvisato -and ((Get-Date) - $t0).TotalSeconds -gt 15) {
            $msg = "Labellula sta preparando l'indice di ricerca (succede al primo avvio e dopo un aggiornamento).`n`n" +
                   "Con molte foto può richiedere diversi minuti: il browser si aprirà da solo quando è pronto.`n" +
                   "Non serve cliccare di nuovo l'icona."
            $cmd = "Add-Type -AssemblyName PresentationFramework; [System.Windows.MessageBox]::Show('" +
                   ($msg -replace "'", "''") + "', 'Labellula') | Out-Null"
            $enc = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($cmd))
            Start-Process -WindowStyle Hidden powershell -ArgumentList "-NoProfile -EncodedCommand $enc"
            $avvisato = $true
        }
        Start-Sleep -Milliseconds 1000
    }
    if ((Stato-Porta $porta) -ne "nostra") {
        Add-Type -AssemblyName PresentationFramework
        [System.Windows.MessageBox]::Show("Labellula non si è avviata. Guarda $dati\server_errori.log", "Labellula") | Out-Null
        exit 1
    }
}
Start-Process $indirizzo
