#Requires -Version 5.1
<#
    fastboot-probe.ps1
    Reboots the phone into bootloader and watches USB enumeration for N seconds,
    then waits for the phone to come back to Android.

    Read-only: no flash/unlock command is ever sent.
    Never calls `fastboot getvar` (it blocks forever when no driver is bound).

    Usage:
        powershell -ExecutionPolicy Bypass -File scripts\fastboot-probe.ps1
        powershell -ExecutionPolicy Bypass -File scripts\fastboot-probe.ps1 -Seconds 40
#>
param(
    [int]$Seconds = 30
)

$ErrorActionPreference = 'Stop'

Write-Host '== baseline USB devices ==' -ForegroundColor Cyan
$base = @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue |
          Where-Object { $_.InstanceId -match '^USB\\' } |
          Select-Object -ExpandProperty InstanceId)
Write-Host ("  {0} usb device(s)" -f $base.Count)

Write-Host '== adb reboot bootloader ==' -ForegroundColor Cyan
adb reboot bootloader

$seen = @{}
for ($i = 1; $i -le $Seconds; $i++) {
    Start-Sleep -Seconds 1
    $now = @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue |
             Where-Object { $_.InstanceId -match '^USB\\' })
    foreach ($d in $now) {
        if ($base -notcontains $d.InstanceId -and -not $seen.ContainsKey($d.InstanceId)) {
            $seen[$d.InstanceId] = $true
            Write-Host ("  T+{0,2}s  NEW  {1}" -f $i, $d.InstanceId) -ForegroundColor Yellow
            Write-Host ("         class={0}  name={1}" -f $d.Class, $d.FriendlyName)
        }
    }
    if ($now.Count -le $base.Count -and $i -ge 5) {
        # device left bootloader / not enumerated yet; keep watching until timeout
    }
}

Write-Host '== fastboot devices (non-blocking) ==' -ForegroundColor Cyan
$fb = (fastboot devices) 2>&1
if ([string]::IsNullOrWhiteSpace(($fb -join ''))) {
    Write-Host '  (empty) -> fastboot driver not bound or still booting' -ForegroundColor Red
} else {
    $fb | Write-Host
}

Write-Host '== waiting for Android to come back ==' -ForegroundColor Cyan
$ok = $false
for ($i = 0; $i -lt 90; $i++) {
    Start-Sleep -Seconds 1
    $d = (adb devices) -join "`n"
    if ($d -match '\tdevice') { $ok = $true; break }
}
if ($ok) {
    Write-Host '  adb is back' -ForegroundColor Green
    adb shell 'cat /proc/uptime' | Write-Host
} else {
    Write-Warning '  adb did not come back in 90s. Hold POWER 10-15s to force reboot.'
}

Write-Host '== summary ==' -ForegroundColor Cyan
if ($seen.Count -eq 0) {
    Write-Host '  no new USB device observed'
} else {
    $seen.Keys | ForEach-Object { Write-Host ("  {0}" -f $_) }
}
