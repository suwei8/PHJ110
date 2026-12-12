#Requires -Version 5.1
<#
    try-crash-modes.ps1
    For each mtkclient crash mode (1,2,3): start printgpt --mode N, trigger
    `adb reboot edl`, wait, then check whether a BROM device (VID 0E8D / PID 0003)
    appeared. Read-only (no write commands are issued by us).

    Usage: powershell -ExecutionPolicy Bypass -File scripts\try-crash-modes.ps1
#>
param(
    [int[]]$Modes = @(1, 2, 3)
)

$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root '.venv\Scripts\python.exe'
$mtk = Join-Path $root 'tools\mtkclient\mtk.py'
$logDir = Join-Path $root 'raw'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null

function Wait-Adb([int]$seconds) {
    for ($i = 0; $i -lt $seconds; $i++) {
        if (((adb devices) -join "`n") -match '\tdevice') { return $true }
        Start-Sleep -Seconds 1
    }
    return $false
}

foreach ($mode in $Modes) {
    Write-Host ("=== crash mode {0} ===" -f $mode) -ForegroundColor Cyan
    $out = Join-Path $logDir ("crash-mode-{0}.log" -f $mode)
    Remove-Item $out -ErrorAction SilentlyContinue

    if (-not (Wait-Adb 90)) {
        Write-Warning 'adb not available, skipping mode'
        continue
    }

    $p = Start-Process -FilePath $py -ArgumentList "`"$mtk`"", 'printgpt', '--mode', "$mode" `
         -RedirectStandardOutput $out -RedirectStandardError "$out.err" -PassThru -NoNewWindow
    Start-Sleep -Seconds 4
    adb reboot edl 2>&1 | Out-Null

    $brom = $false
    for ($i = 0; $i -lt 45; $i++) {
        Start-Sleep -Seconds 1
        $d = Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue |
             Where-Object { $_.InstanceId -match 'VID_0E8D' }
        if ($d) {
            $brom = $true
            Write-Host ("  BROM device seen at T+{0}s" -f $i) -ForegroundColor Green
            $d | Select-Object Status, Class, FriendlyName, InstanceId | Format-Table -AutoSize
            break
        }
    }
    if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue }
    Get-Process | Where-Object { $_.ProcessName -eq 'python' -and $_.Path -like "$root*" } |
        Stop-Process -Force -ErrorAction SilentlyContinue

    Get-Content $out -ErrorAction SilentlyContinue | Select-Object -Last 12 | ForEach-Object { "  $_" }
    Write-Host ("  brom={0}" -f $brom)
    if ($brom) { break }
    [void](Wait-Adb 90)
}
Write-Host 'done' -ForegroundColor Green
