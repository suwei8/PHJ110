#Requires -Version 5.1
<#
    rpmb_run.ps1 -- run scripts\rpmb_ops.py against a fresh DA session.

    Usage:
      powershell -ExecutionPolicy Bypass -File scripts\rpmb_run.ps1 --scan
      powershell -ExecutionPolicy Bypass -File scripts\rpmb_run.ps1 --read 0x8000 raw\rpmb_lock_backup.bin
      powershell -ExecutionPolicy Bypass -File scripts\rpmb_run.ps1 --write 0x8000 raw\rpmb_lock_unlock.bin
#>
param(
    [int]$WaitSeconds = 110,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$PyArgs
)

$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root '.venv\Scripts\python.exe'
$script = Join-Path $root 'scripts\rpmb_ops.py'
$env:PYTHONPATH = Join-Path $root 'tools\mtkclient'
$env:PYTHONUTF8 = '1'
$logDir = Join-Path $root 'raw'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$out = Join-Path $logDir 'rpmb_ops.out.log'
$err = Join-Path $logDir 'rpmb_ops.err.log'
Remove-Item $out, $err -ErrorAction SilentlyContinue

$already = Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue |
    Where-Object { $_.InstanceId -match 'VID_22D9&PID_0006|VID_0E8D&PID_0003' }

# Prefer adb: a preloader USB node that is still enumerated may be a *dead*
# preloader left over from an aborted session (handshake times out).  Only attach
# without triggering when there is no adb and no way to reboot the phone.
$adbOk = $false
for ($i = 0; $i -lt 10; $i++) {
    if (((adb devices) -join "`n") -match '\tdevice') { $adbOk = $true; break }
    Start-Sleep -Seconds 1
}
if ($adbOk) {
    $trigger = $true
    Write-Host ("[{0}] adb device found, will trigger edl" -f (Get-Date -Format 'HH:mm:ss')) -ForegroundColor Yellow
} elseif ($already) {
    $trigger = $false
    Write-Host ("[{0}] no adb, preloader/brom present, attaching" -f (Get-Date -Format 'HH:mm:ss')) -ForegroundColor Yellow
} else {
    Write-Host 'Neither adb nor preloader/brom available (phone must be on desktop)' -ForegroundColor Red
    exit 1
}

$argList = @($script) + $PyArgs
Write-Host ("python {0}" -f ($argList -join ' ')) -ForegroundColor Cyan
$p = Start-Process -FilePath $py -ArgumentList $argList -RedirectStandardOutput $out `
     -RedirectStandardError $err -PassThru -NoNewWindow

if ($trigger) {
    # Wait until the Python side is actually sitting in the preloader handshake
    # ("Waiting for PreLoader") before resetting the phone into EDL.
    $deadline = (Get-Date).AddSeconds(30)
    $sawWait = $false
    while ((Get-Date) -lt $deadline) {
        if ($p.HasExited) { break }
        if (Test-Path $out) {
            if ((Get-Content $out -Raw -ErrorAction SilentlyContinue) -match 'Waiting for PreLoader') {
                $sawWait = $true
                break
            }
        }
        Start-Sleep -Milliseconds 300
    }
    Write-Host ("[{0}] trigger edl (saw_wait={1})" -f (Get-Date -Format 'HH:mm:ss'), $sawWait) -ForegroundColor Yellow
    if (-not $sawWait) { Start-Sleep -Seconds 3 }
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
    Write-Host 'rpmb_ops still running, stopping it' -ForegroundColor Yellow
    Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
    Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -match 'rpmb_ops\.py' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}

Write-Host '===== stdout =====' -ForegroundColor Green
Get-Content $out -ErrorAction SilentlyContinue
Write-Host '===== stderr (last 15) =====' -ForegroundColor Green
Get-Content $err -ErrorAction SilentlyContinue | Select-Object -Last 15
