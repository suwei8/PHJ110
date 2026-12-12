#Requires -Version 5.1
<#
    mtk_wait.ps1 -- start mtk.py and just wait for the device to be plugged in.
    No adb trigger: used for physical-button BROM/PL entry.
#>
param(
    [int]$WaitSeconds = 180,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$PyArgs
)

$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root '.venv\Scripts\python.exe'
$mtk = Join-Path $root 'tools\mtkclient\mtk.py'
$logDir = Join-Path $root 'raw'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$out = Join-Path $logDir 'mtk_wait.out.log'
$err = Join-Path $logDir 'mtk_wait.err.log'
Remove-Item $out, $err -ErrorAction SilentlyContinue

$argList = @("`"$mtk`"") + $PyArgs
Write-Host ("python mtk.py {0}  (waiting up to {1}s for device)" -f ($PyArgs -join ' '), $WaitSeconds) -ForegroundColor Cyan
$p = Start-Process -FilePath $py -ArgumentList $argList -RedirectStandardOutput $out `
     -RedirectStandardError $err -PassThru -NoNewWindow

$deadline = (Get-Date).AddSeconds($WaitSeconds)
while ((Get-Date) -lt $deadline) {
    if ($p.HasExited) { break }
    Start-Sleep -Milliseconds 500
}
if (-not $p.HasExited) {
    Write-Host 'timeout, stopping mtkclient' -ForegroundColor Yellow
    Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
    Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -match 'mtk\.py' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}

Write-Host '===== stdout =====' -ForegroundColor Green
Get-Content $out -ErrorAction SilentlyContinue
Write-Host '===== stderr (last 15) =====' -ForegroundColor Green
Get-Content $err -ErrorAction SilentlyContinue | Select-Object -Last 15
Write-Host '===== done =====' -ForegroundColor Green
