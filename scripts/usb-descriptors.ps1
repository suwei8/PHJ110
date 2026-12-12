#Requires -Version 5.1
<#
    usb-descriptors.ps1
    Reboots into bootloader, waits for the OPPO bootloader USB device (22D9:2046),
    dumps its HardwareIds / CompatibleIds / Service / class info, then waits for Android.

    Read-only. Never calls `fastboot getvar`.
#>
param(
    [int]$WaitSeconds = 40,
    [string]$OutFile = ''
)

$ErrorActionPreference = 'Stop'
if (-not $OutFile) { $OutFile = Join-Path (Split-Path -Parent $PSScriptRoot) 'raw\bootloader-usb.txt' }

$log = New-Object System.Collections.Generic.List[string]
function L([string]$s) { $log.Add($s); Write-Host $s }

L ("# {0}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
L '# adb reboot bootloader'
adb reboot bootloader | Out-Null

$target = $null
for ($i = 1; $i -le $WaitSeconds; $i++) {
    Start-Sleep -Seconds 1
    $target = Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue |
              Where-Object { $_.InstanceId -match 'VID_22D9&PID_2046' } |
              Select-Object -First 1
    if ($target) { L ("seen at T+{0}s" -f $i); break }
}

if ($target) {
    Start-Sleep -Seconds 2
    $dev = Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -match 'VID_22D9&PID_2046' }
    foreach ($d in $dev) {
        L ''
        L ("INSTANCE   : {0}" -f $d.InstanceId)
        L ("STATUS     : {0}" -f $d.Status)
        L ("CLASS      : {0}" -f $d.Class)
        L ("NAME       : {0}" -f $d.FriendlyName)
        foreach ($prop in 'DEVPKEY_Device_HardwareIds','DEVPKEY_Device_CompatibleIds',
                          'DEVPKEY_Device_Service','DEVPKEY_Device_DriverDesc',
                          'DEVPKEY_Device_BusReportedDeviceDesc','DEVPKEY_Device_DriverProvider') {
            try {
                $v = (Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName $prop -ErrorAction Stop).Data
                if ($v -is [array]) { $v = $v -join ' ; ' }
                L ("{0,-34}: {1}" -f $prop.Replace('DEVPKEY_Device_',''), $v)
            } catch {}
        }
    }
} else {
    L 'bootloader USB device not seen'
}

L ''
L '# waiting for adb to come back'
$ok = $false
for ($i = 0; $i -lt 90; $i++) {
    Start-Sleep -Seconds 1
    if (((adb devices) -join "`n") -match '\tdevice') { $ok = $true; break }
}
L ("adb back: {0}" -f $ok)

New-Item -ItemType Directory -Force -Path (Split-Path -Parent $OutFile) | Out-Null
[System.IO.File]::WriteAllText($OutFile, ($log -join "`r`n"), [System.Text.Encoding]::UTF8)
Write-Host ("saved -> {0}" -f $OutFile) -ForegroundColor Green
