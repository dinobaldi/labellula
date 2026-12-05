# Installa il lavoratore dell'elaborazione remota su questo PC Windows (quello con la GPU).
#
#   powershell -ExecutionPolicy Bypass -File tools\lavoratore_windows.ps1
#   powershell -ExecutionPolicy Bypass -File tools\lavoratore_windows.ps1 -Orari "22-8"
#   powershell -ExecutionPolicy Bypass -File tools\lavoratore_windows.ps1 -LimitePotenza 80   (da amministratore)
#   powershell -ExecutionPolicy Bypass -File tools\lavoratore_windows.ps1 -Rimuovi
#
# Cosa fa
# 1) chiede la chiave del relay e la salva come variabile d'ambiente dell'utente (LABELLULA_CHIAVE_LAVORATORE);
# 2) crea l'attività pianificata "Labellula lavoratore", che parte all'accesso senza aprire finestre (pythonw), e riparte se si ferma;
#    il registro va in dati\lavoratore.log;
# 3) con -LimitePotenza N (serve l'amministratore) crea anche l'attività "Labellula limite GPU", che a ogni avvio
#    del PC porta il limite di potenza della scheda al N% di quello di fabbrica (nvidia-smi -pl).
# Il lavoratore tiene comunque la GPU occupata al massimo -GpuMax % del tempo (predefinito 80) e si ferma sopra
# -TemperaturaMax °C (predefinito 80).
param(
    [string]$Relay = "https://mqtt.baldisrl.com/labellula",
    [string]$Modello = "qwen3-vl:8b-instruct",
    [int]$GpuMax = 80,
    [int]$TemperaturaMax = 80,
    [string]$Orari = "",
    [int]$LimitePotenza = 0,
    [switch]$Rimuovi
)
$ErrorActionPreference = "Stop"
$radice = Split-Path -Parent $PSScriptRoot
$nome = "Labellula lavoratore"

if ($Rimuovi) {
    Unregister-ScheduledTask -TaskName $nome -Confirm:$false -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName "Labellula limite GPU" -Confirm:$false -ErrorAction SilentlyContinue
    Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object { $_.CommandLine -like "*labellula.servizio.lavoratore*" } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
    Write-Host "Lavoratore rimosso. La variabile LABELLULA_CHIAVE_LAVORATORE resta: si toglie da Impostazioni > Variabili d'ambiente."
    exit 0
}

# Python di Labellula: prima quello dell'ambiente virtuale, poi quello di sistema
$python = Join-Path $radice ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $python)) { $python = (Get-Command pythonw -ErrorAction SilentlyContinue).Source }
if (-not $python) { throw "Non trovo Python: installa prima Labellula (Installa-Windows.cmd)." }

if (-not [Environment]::GetEnvironmentVariable("LABELLULA_CHIAVE_LAVORATORE", "User")) {
    $sicura = Read-Host "Chiave del relay (te la dà chi gestisce il servizio)" -AsSecureString
    $chiave = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sicura))
    if ($chiave.Length -lt 24) { throw "Chiave troppo corta." }
    [Environment]::SetEnvironmentVariable("LABELLULA_CHIAVE_LAVORATORE", $chiave, "User")
}

New-Item -ItemType Directory -Force (Join-Path $radice "dati") | Out-Null
$log = Join-Path $radice "dati\lavoratore.log"
$argomenti = "-m labellula.servizio.lavoratore --relay `"$Relay`" --modello `"$Modello`" --gpu-max $GpuMax --temperatura-max $TemperaturaMax --registro `"$log`""
if ($Orari) { $argomenti += " --orari $Orari" }
# pythonw non apre nessuna finestra; i messaggi vanno nel registro (--registro)
$azione = New-ScheduledTaskAction -Execute $python -WorkingDirectory $radice -Argument $argomenti
$avvio = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
# Ogni 5 minuti l'attività riparte se il lavoratore non c'è più: Windows non considera un errore
# un'uscita con Ctrl+C (0xC000013A), quindi «riavvia in caso di errore» da solo non basta.
# All'accesso, e poi ogni 5 minuti a partire da adesso (la ripetizione legata all'accesso partirebbe solo dal
# prossimo accesso): se il lavoratore non c'è più, l'attività lo riavvia; se c'è già, IgnoreNew non fa niente.
$ripeti = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5)
$impostazioni = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -Hidden `
    -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $nome -Action $azione -Trigger @($avvio, $ripeti) -Settings $impostazioni -Force | Out-Null
Start-ScheduledTask -TaskName $nome
Write-Host "Lavoratore installato e avviato: GPU al massimo $GpuMax% del tempo, pausa sopra $TemperaturaMax °C."
Write-Host "Registro: $log"

if ($LimitePotenza -gt 0) {
    $admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator)
    if (-not $admin) { Write-Warning "Per -LimitePotenza apri PowerShell come amministratore."; exit 1 }
    $smi = "C:\Windows\System32\nvidia-smi.exe"
    $fabbrica = [double](& $smi --query-gpu=power.default_limit --format=csv,noheader,nounits).Trim()
    $watt = [math]::Round($fabbrica * $LimitePotenza / 100)
    & $smi -pl $watt | Out-Null
    $a = New-ScheduledTaskAction -Execute $smi -Argument "-pl $watt"
    $t = New-ScheduledTaskTrigger -AtStartup
    $p = New-ScheduledTaskPrincipal -UserId "SYSTEM" -RunLevel Highest
    Register-ScheduledTask -TaskName "Labellula limite GPU" -Action $a -Trigger $t -Principal $p -Force | Out-Null
    Write-Host "Limite di potenza della scheda: $watt W ($LimitePotenza% di $fabbrica W), anche dopo ogni riavvio."
}
