#Requires -Version 5.1
<#
    pl_run.ps1 -- run scripts\pl_probe.py against the MTK Preloader.

    Starts the python probe, waits 4s, sends `adb reboot edl`, waits, then
    prints the probe output. The probe itself only reads memory unless you
    pass --write / --selftest.

    Usage:
      powershell -ExecutionPolicy Bypass -File scripts\pl_run.ps1 --read 0x40000000 0x40
      powershell -ExecutionPolicy Bypass -File scripts\pl_run.ps1 --selftest
      powershell -ExecutionPolicy Bypass -File scripts\pl_run.ps1 --scan 0x40000000 0x40000
#>
param(
    [int]$WaitSeconds = 28,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$PyArgs
)

$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root '.venv\Scripts\python.exe'
$script = Join-Path $root 'scripts\pl_probe.py'
$logDir = Join-Path $root 'raw'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$out = Join-Path $logDir 'pl_probe.out.log'
$err = Join-Path $logDir 'pl_probe.err.log'
Remove-Item $out, $err -ErrorAction SilentlyContinue

# If the preloader/brom is already enumerated, just attach to it (mtkclient
# disables the watchdog, so it stays alive indefinitely).
$already = Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue |
    Where-Object { $_.InstanceId -match 'VID_22D9&PID_0006|VID_0E8D&PID_0003' }
if ($already) {
    Write-Host ("[{0}] preloader/brom already present, skipping reboot" -f (Get-Date -Format 'HH:mm:ss')) -ForegroundColor Yellow
    $trigger = $false
} else {
    $trigger = $true
}

# make sure adb is up
$adbOk = $false
for ($i = 0; $i -lt 60; $i++) {
    if (((adb devices) -join "`n") -match '\tdevice') { $adbOk = $true; break }
    Start-Sleep -Seconds 1
}
if ($trigger -and -not $adbOk) {
    Write-Host 'adb not available, cannot trigger edl' -ForegroundColor Red
    exit 1
}

$argList = @($script) + $PyArgs
Write-Host ("python {0}" -f ($argList -join ' ')) -ForegroundColor Cyan
$p = Start-Process -FilePath $py -ArgumentList $argList -RedirectStandardOutput $out `
     -RedirectStandardError $err -PassThru -NoNewWindow

if ($trigger) {
    Start-Sleep -Seconds 4
    Write-Host ("[{0}] adb reboot edl" -f (Get-Date -Format 'HH:mm:ss')) -ForegroundColor Yellow
    adb reboot edl 2>&1 | Out-Null
} else {
    Start-Sleep -Seconds 2
}

$deadline = (Get-Date).AddSeconds($WaitSeconds)
while ((Get-Date) -lt $deadline) {
    if ($p.HasExited) { break }
    Start-Sleep -Milliseconds 500
}
if (-not $p.HasExited) {
    Write-Host 'probe still running, stopping it' -ForegroundColor Yellow
    Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
    Get-Process -Name python -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -like "$root*" } | Stop-Process -Force -ErrorAction SilentlyContinue
}

Write-Host '===== stdout =====' -ForegroundColor Green
Get-Content $out -ErrorAction SilentlyContinue
Write-Host '===== stderr (last 20) =====' -ForegroundColor Green
Get-Content $err -ErrorAction SilentlyContinue | Select-Object -Last 20
