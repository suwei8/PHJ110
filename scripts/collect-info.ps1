#Requires -Version 5.1
<#
    collect-info.ps1
    Re-collects all read-only device facts into .\raw\.
    Safe: performs no changes on the phone.

    Usage:
        powershell -ExecutionPolicy Bypass -File scripts\collect-info.ps1
#>
param(
    [string]$Root = (Split-Path -Parent $PSScriptRoot)
)

$ErrorActionPreference = 'Stop'
$raw = Join-Path $Root 'raw'
New-Item -ItemType Directory -Force -Path $raw | Out-Null

function Write-File([string]$Name, [string]$Content) {
    $path = Join-Path $raw $Name
    [System.IO.File]::WriteAllText($path, $Content, [System.Text.Encoding]::UTF8)
    Write-Host ("  saved {0,-24} {1,8} bytes" -f $Name, $Content.Length)
}

Write-Host '== adb state ==' -ForegroundColor Cyan
$devices = @(adb devices)
$devices | Write-Host
$online = @($devices | Where-Object { $_ -match '^\S+\s+device\s*$' })
if ($online.Count -eq 0) {
    Write-Warning 'No authorized adb device. Unlock the phone and accept the USB debugging prompt.'
    exit 1
}

$serial = ($online[0] -split '\s+')[0]
Write-Host ("== device: {0} ==" -f $serial) -ForegroundColor Cyan

$stamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
Write-File 'meta.txt' @"
collected_at: $stamp
serial: $serial
adb_version: $((adb version) -join ' | ')
"@

Write-File 'device-properties.txt' ((adb shell getprop) -join "`n")
Write-File 'partitions-by-name.txt' ((adb shell 'ls -l /dev/block/by-name') -join "`n")
Write-File 'df.txt' ((adb shell 'df -h') -join "`n")
Write-File 'packages-all.txt' ((adb shell 'pm list packages') -join "`n")
Write-File 'packages-user.txt' ((adb shell 'pm list packages -3') -join "`n")
Write-File 'misc.txt' ((adb shell 'cat /proc/uptime; uname -a; getprop ro.boot.slot_suffix; getprop ro.boot.flash.locked') -join "`n")

Write-Host '== key values ==' -ForegroundColor Cyan
$props = [System.IO.File]::ReadAllLines((Join-Path $raw 'device-properties.txt'))
$keys = @(
    'ro.product.model','ro.product.device','ro.build.version.release','ro.build.display.id',
    'ro.board.platform','ro.soc.model','ro.boot.slot_suffix','ro.build.ab_update',
    'ro.boot.verifiedbootstate','ro.boot.flash.locked','ro.boot.veritymode',
    'ro.boot.dynamic_partitions','sys.oem_unlock_allowed','ro.build.version.security_patch'
)
foreach ($k in $keys) {
    $rx = '^\[' + [regex]::Escape($k) + '\]:'
    $line = $props | Where-Object { $_ -match $rx }
    if ($line) { Write-Host ("  {0,-34} {1}" -f $k, (($line -replace $rx,'').Trim() -join ', ')) }
}

Write-Host '== done (no changes made) ==' -ForegroundColor Green
