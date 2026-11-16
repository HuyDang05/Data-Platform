# Remove leftover pytest/cache temp directories that ordinary accounts cannot
# delete (created by another sandbox account with a restrictive ACL).
#
# Run from an elevated PowerShell (Run as Administrator):
#   powershell -ExecutionPolicy Bypass -File scripts\cleanup_locked_test_dirs.ps1
# Add -WhatIf to only list the targets.
[CmdletBinding(SupportsShouldProcess = $true)]
param()

$ErrorActionPreference = "Continue"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

$rootPatterns = @(".p5-*", ".p7-*", ".pytest-*", ".pytest_cache", "pytest-*", ".tmp", "build",
    "test-artifacts", ".mypy_cache", ".ruff_cache")
$targets = @()
foreach ($pattern in $rootPatterns) {
    $targets += Get-ChildItem -LiteralPath $root -Force -Directory -Filter $pattern -ErrorAction SilentlyContinue
}
foreach ($sub in @(".runtime", "artifacts", "artifacts\f000")) {
    $folder = Join-Path $root $sub
    if (Test-Path -LiteralPath $folder) {
        $targets += Get-ChildItem -LiteralPath $folder -Force -Directory -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -like "pytest*" -or $_.Name -like "l5m02-pytest*" }
    }
}

$account = "$env:USERDOMAIN\$env:USERNAME"
foreach ($target in ($targets | Sort-Object FullName -Unique)) {
    $path = $target.FullName
    if (-not $path.StartsWith($root, [StringComparison]::OrdinalIgnoreCase) -or $path -eq $root) {
        Write-Warning "skip unsafe target: $path"
        continue
    }
    if ($PSCmdlet.ShouldProcess($path, "take ownership and delete")) {
        & takeown.exe /F "$path" /R /D Y *> $null
        & icacls.exe "$path" /grant "${account}:(OI)(CI)F" /T /C /Q *> $null
        Remove-Item -LiteralPath $path -Recurse -Force -ErrorAction SilentlyContinue
        if (Test-Path -LiteralPath $path) { Write-Warning "could not remove: $path" }
        else { Write-Host "removed $path" }
    }
}
