#Requires -Version 5.1
<#
    edl-loop.ps1
    Repeatedly: wait for adb -> `adb reboot edl` -> wait, so the MTK Preloader
    (22D9:0006) keeps appearing. Use while clicking in Zadig.

    Read-only: only sends the reboot reason "edl".
#>
param(
    [int]$Minutes = 10
)

$ErrorActionPreference = 'Continue'
$log = Join-Path (Split-Path -Parent $PSScriptRoot) 'raw\edl-loop.log'
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $log) | Out-Null

function L([string]$s) {
    $line = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $s
    Write-Host $line
    Add-Content -Path $log -Value $line -Encoding UTF8
}

L "start (${Minutes} min)"
$deadline = (Get-Date).AddMinutes($Minutes)
$cycle = 0
while ((Get-Date) -lt $deadline) {
    # wait until adb is back (phone booted to Android)
    $ok = $false
    for ($i = 0; $i -lt 120; $i++) {
        if (((adb devices) -join "`n") -match '\tdevice') { $ok = $true; break }
        Start-Sleep -Seconds 1
    }
    if (-not $ok) {
        L 'adb never came back; waiting 10s'
        Start-Sleep -Seconds 10
        continue
    }
    $cycle++
    L "cycle $cycle : adb reboot edl"
    adb reboot edl 2>&1 | Out-Null
    # preloader window: roughly T+2s .. T+20s
    Start-Sleep -Seconds 26
}
L 'done'
