# Restore ColorOS partitions onto PHJ110 (MT6833) from OTA-extracted images.
# Preconditions: device in fastbootd (adb reboot fastboot), images under raw\ota.
# This recreates the 11 ColorOS-only logical partitions deleted by flash_gsi.ps1,
# flashes them + the stock system image, then reboots.
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File scripts\restore_coloros.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\restore_coloros.ps1 -DryRun

param(
    [string]$Slot = "b",
    [string]$OtaDir = "raw\ota",
    [switch]$SkipSystem,
    [switch]$DryRun
)

$ErrorActionPreference = 'Continue'

function Log([string]$m) { "[{0:HH:mm:ss}] {1}" -f (Get-Date), $m | Write-Host }

function FB([string[]]$a) {
    if ($DryRun) { Log ("> fastboot " + ($a -join ' ') + "   (dry-run)"); return 0 }
    $out = (& fastboot @a 2>&1 | Out-String)
    $code = $LASTEXITCODE
    ($out -split "`r?`n") | Where-Object { $_.Trim() -ne '' } | ForEach-Object { Write-Host "    $_" }
    return $code
}

# exact original sizes from super_layout_20261213.json
$parts = @(
    @{ n = 'my_engineering'; s = 335872;      img = 'my_engineering.img' },
    @{ n = 'my_company';     s = 335872;      img = 'my_company.img' },
    @{ n = 'my_carrier';     s = 335872;      img = 'my_carrier.img' },
    @{ n = 'my_manifest';    s = 442368;      img = 'my_manifest.img' },
    @{ n = 'product';        s = 2584576;     img = 'product.img' },
    @{ n = 'my_region';      s = 2732032;     img = 'my_region.img' },
    @{ n = 'my_product';     s = 276520960;   img = 'my_product.img' },
    @{ n = 'my_bigball';     s = 526360576;   img = 'my_bigball.img' },
    @{ n = 'my_heytap';      s = 1043333120;  img = 'my_heytap.img' },
    @{ n = 'my_preload';     s = 1239760896;  img = 'my_preload.img' },
    @{ n = 'my_stock';       s = 1812832256;  img = 'my_stock.img' }
)

$dev = (& fastboot devices 2>&1 | Out-String)
if ($dev -notmatch 'fastboot') { Log "ERROR: no fastboot device"; exit 3 }
if ((& fastboot getvar is-userspace 2>&1 | Out-String) -notmatch 'is-userspace:\s*yes') {
    Log "ERROR: not in fastbootd"; exit 3
}
Log "device: $(($dev -split "`r?`n")[0])  slot=$Slot"

$fail = 0
foreach ($p in $parts) {
    $name = "$($p.n)_$Slot"
    $img = Join-Path $OtaDir $p.img
    if (-not (Test-Path $img)) { Log "ERROR missing image $img"; $fail++; continue }
    Log "--- $name ($($p.s) bytes)"
    $c = FB @('create-logical-partition', $name, "$($p.s)")
    if ($c -ne 0) { Log "  create exit=$c (continuing; may already exist)" }
    $c = FB @('flash', $name, $img)
    if ($c -ne 0) { Log "  FLASH FAILED exit=$c"; $fail++ }
}

if (-not $SkipSystem) {
    Log "--- system_$Slot (stock)"
    $c = FB @('flash', "system_$Slot", (Join-Path $OtaDir 'system.img'))
    if ($c -ne 0) { Log "  FLASH FAILED exit=$c"; $fail++ }
}

Log "done, failures=$fail"
if ($fail -eq 0 -and -not $DryRun) { FB @('reboot') }
