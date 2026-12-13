# Flash a GSI system image into the active-slot dynamic partition on PHJ110 (MT6833).
# Destructive: deletes ColorOS-only logical partitions, resizes system_<slot>, flashes
# system + vbmeta (verity/verification disabled), optionally wipes data.
#
# Usage (device must already be in fastbootd: adb reboot fastboot):
#   powershell -ExecutionPolicy Bypass -File scripts\flash_gsi.ps1 `
#       -Image tools\downloads\lineage-20.0-20251021-arm64_bvN.img `
#       -Vbmeta raw\vbmeta_b_stock_20261213_120921.bin -Wipe

param(
    [Parameter(Mandatory = $true)][string]$Image,
    [string]$Vbmeta = "raw\vbmeta_b_stock_20261213_120921.bin",
    [string]$Slot = "b",
    [switch]$Wipe,
    [switch]$SkipDelete,
    [switch]$DryRun
)

$ErrorActionPreference = 'Continue'

function Log([string]$msg) {
    "[{0:HH:mm:ss}] {1}" -f (Get-Date), $msg | Write-Host
}

function Run-Fastboot([string[]]$fbArgs) {
    $cmd = "fastboot " + ($fbArgs -join ' ')
    Log "> $cmd"
    if ($DryRun) { return @{ Code = 0; Out = "(dry-run)" } }
    $out = (& fastboot @fbArgs 2>&1 | Out-String)
    $code = $LASTEXITCODE
    ($out -split "`r?`n") | Where-Object { $_.Trim() -ne '' } | ForEach-Object { Write-Host "    $_" }
    return @{ Code = $code; Out = $out }
}

# --- sanity -------------------------------------------------------------
if (-not (Test-Path $Image)) { Log "ERROR image not found: $Image"; exit 2 }
if (-not (Test-Path $Vbmeta)) { Log "ERROR vbmeta not found: $Vbmeta"; exit 2 }

$img = Get-Item $Image
$imgSize = $img.Length
$imgSizeAligned = [int64]([math]::Ceiling($imgSize / 4096.0) * 4096)
Log ("image: {0} ({1:N0} bytes, aligned {2:N0})" -f $img.FullName, $imgSize, $imgSizeAligned)
Log ("vbmeta: {0} ({1:N0} bytes)" -f (Resolve-Path $Vbmeta), (Get-Item $Vbmeta).Length)
Log "slot: $Slot  wipe=$Wipe  skipDelete=$SkipDelete  dryRun=$DryRun"

$dev = (& fastboot devices 2>&1 | Out-String)
if ($dev -notmatch 'fastboot') {
    Log "ERROR no fastboot device. Run: adb reboot fastboot"
    exit 3
}
Log ("fastboot device: " + (($dev -split "`r?`n")[0]))

$issetvar = (& fastboot getvar is-userspace 2>&1 | Out-String)
if ($issetvar -notmatch 'is-userspace:\s*yes') {
    Log "ERROR not in fastbootd (userspace fastboot). adb reboot fastboot first."
    exit 3
}

# --- free space by removing ColorOS-only logical partitions -------------
if (-not $SkipDelete) {
    $targets = @(
        "my_engineering_$Slot", "my_product_$Slot", "my_stock_$Slot",
        "my_heytap_$Slot", "my_company_$Slot", "my_carrier_$Slot",
        "my_region_$Slot", "my_preload_$Slot", "my_bigball_$Slot",
        "my_manifest_$Slot", "product_$Slot"
    )
    foreach ($t in $targets) {
        $r = Run-Fastboot @('delete-logical-partition', $t)
        if ($r.Code -ne 0) { Log "  (skip $t, exit=$($r.Code))" }
    }
}

# --- resize system_<slot> ----------------------------------------------
$sysName = "system_$Slot"
$before = (& fastboot getvar "partition-size:$sysName" 2>&1 | Out-String)
Log "before: $($before.Trim())"
if (-not $DryRun) {
    $r = Run-Fastboot @('resize-logical-partition', $sysName, "$imgSizeAligned")
    if ($r.Code -ne 0) { Log "ERROR resize failed (exit=$($r.Code))"; exit 4 }
}
$after = (& fastboot getvar "partition-size:$sysName" 2>&1 | Out-String)
Log "after:  $($after.Trim())"

# --- vbmeta: disable verity + verification -----------------------------
$r = Run-Fastboot @('--disable-verity', '--disable-verification', 'flash', "vbmeta_$Slot", $Vbmeta)
if ($r.Code -ne 0) { Log "ERROR vbmeta flash failed (exit=$($r.Code))"; exit 5 }
Log "vbmeta flashed with verity/verification disabled"

# --- flash the GSI -----------------------------------------------------
$r = Run-Fastboot @('flash', $sysName, $Image)
if ($r.Code -ne 0) { Log "ERROR system flash failed (exit=$($r.Code))"; exit 6 }
if ($r.Out -notmatch 'Finished') { Log "WARN no 'Finished' in flash output" }
Log "system flashed"

# --- optional wipe -----------------------------------------------------
if ($Wipe) {
    $r = Run-Fastboot @('-w')
    if ($r.Code -ne 0) {
        Log "WARN '-w' failed (exit=$($r.Code)); trying erase userdata/metadata"
        Run-Fastboot @('erase', 'userdata') | Out-Null
        Run-Fastboot @('erase', 'metadata') | Out-Null
    }
}

if ($DryRun) { Log "DRY RUN done"; exit 0 }
Log "FLASH_GSI_DONE  -> run: fastboot reboot"
