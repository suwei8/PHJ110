#Requires -Version 5.1
<#
    mtk_run.ps1 -- run mtkclient against the phone, with an automatic EDL trigger.

    Starts mtk.py with the given arguments, waits 4s, sends `adb reboot edl`
    (unless a preloader/brom device is already enumerated), waits, then prints
    the captured output.

    Usage:
      powershell -ExecutionPolicy Bypass -File scripts\mtk_run.ps1 -WaitSeconds 90 printgpt --loader tools\downloads\MT6833_WO.bin
      powershell -ExecutionPolicy Bypass -File scripts\mtk_run.ps1 -WaitSeconds 60 r boot1 raw\boot1.bin --parttype boot1 --loader tools\downloads\MT6833_WO.bin
#>
param(
    [int]$WaitSeconds = 90,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$PyArgs
)

$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root '.venv\Scripts\python.exe'
$mtk = Join-Path $root 'tools\mtkclient\mtk.py'
$logDir = Join-Path $root 'raw'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$out = Join-Path $logDir 'mtk_run.out.log'
$err = Join-Path $logDir 'mtk_run.err.log'
Remove-Item $out, $err -ErrorAction SilentlyContinue

$already = Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue |
    Where-Object { $_.InstanceId -match 'VID_22D9&PID_0006|VID_0E8D&PID_0003' }
if ($already) {
    Write-Host ("[{0}] preloader/brom already present, skipping reboot" -f (Get-Date -Format 'HH:mm:ss')) -ForegroundColor Yellow
    $trigger = $false
} else {
    $trigger = $true
}

if ($trigger) {
    $adbOk = $false
    for ($i = 0; $i -lt 90; $i++) {
        if (((adb devices) -join "`n") -match '\tdevice') { $adbOk = $true; break }
        Start-Sleep -Seconds 1
    }
    if (-not $adbOk) {
        Write-Host 'adb not available, cannot trigger edl' -ForegroundColor Red
        exit 1
    }
}

$argList = @("`"$mtk`"") + $PyArgs
Write-Host ("python mtk.py {0}" -f ($PyArgs -join ' ')) -ForegroundColor Cyan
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
    Write-Host 'mtkclient still running, stopping it' -ForegroundColor Yellow
    Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
    Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -match 'mtk\.py' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}

Write-Host '===== stdout =====' -ForegroundColor Green
Get-Content $out -ErrorAction SilentlyContinue
Write-Host '===== stderr (last 15) =====' -ForegroundColor Green
Get-Content $err -ErrorAction SilentlyContinue | Select-Object -Last 15
