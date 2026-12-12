#Requires -Version 5.1
<#
    pl_brom_run.ps1 -- run scripts\pl_brom.py against a fresh Preloader.

    Usage:
      powershell -ExecutionPolicy Bypass -File scripts\pl_brom_run.ps1            (probe only)
      powershell -ExecutionPolicy Bypass -File scripts\pl_brom_run.ps1 --go       (write USBDL flag + reset to BROM)
      powershell -ExecutionPolicy Bypass -File scripts\pl_brom_run.ps1 --go --reenable
#>
param(
    [int]$WaitSeconds = 40,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$PyArgs
)

$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root '.venv\Scripts\python.exe'
$script = Join-Path $root 'scripts\pl_brom.py'
$logDir = Join-Path $root 'raw'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$out = Join-Path $logDir 'pl_brom.out.log'
$err = Join-Path $logDir 'pl_brom.err.log'
Remove-Item $out, $err -ErrorAction SilentlyContinue

$already = Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue |
    Where-Object { $_.InstanceId -match 'VID_22D9&PID_0006|VID_0E8D&PID_0003' }
if ($already) {
    Write-Host ("[{0}] preloader/brom already present, attaching" -f (Get-Date -Format 'HH:mm:ss')) -ForegroundColor Yellow
    $trigger = $false
} else {
    $trigger = $true
}

$adbOk = $false
for ($i = 0; $i -lt 60; $i++) {
    if (((adb devices) -join "`n") -match '\tdevice') { $adbOk = $true; break }
    Start-Sleep -Seconds 1
}
if ($trigger -and -not $adbOk) {
    Write-Host 'adb not available, cannot trigger edl (phone must be on desktop)' -ForegroundColor Red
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
    Write-Host 'pl_brom still running, stopping it' -ForegroundColor Yellow
    Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
}

Write-Host '===== stdout =====' -ForegroundColor Green
Get-Content $out -ErrorAction SilentlyContinue
Write-Host '===== stderr (last 15) =====' -ForegroundColor Green
Get-Content $err -ErrorAction SilentlyContinue | Select-Object -Last 15
Write-Host '===== PnP after =====' -ForegroundColor Green
Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue |
    Where-Object { $_.InstanceId -match 'VID_22D9|VID_0E8D' } |
    Select-Object Status, FriendlyName, InstanceId | Format-Table -AutoSize
