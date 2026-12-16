<#
.SYNOPSIS
  Windows PowerShell launcher that delegates GAMuT setup/start into WSL2 Ubuntu.
.EXAMPLE
  .\gamut.ps1 start
  .\gamut.ps1 doctor
#>
param(
  [Parameter(Position = 0)]
  [string]$Command = "start",
  [Parameter(ValueFromRemainingArguments = $true)]
  [string[]]$ExtraArgs
)

$ErrorActionPreference = "Stop"

if (-not (Get-Command wsl.exe -ErrorAction SilentlyContinue)) {
  Write-Error "wsl.exe not found. Install WSL2 Ubuntu and Docker Desktop with WSL2 integration."
  exit 1
}

$winPath = $PSScriptRoot
$wslPath = (& wsl.exe -d Ubuntu -e wslpath -a ($winPath -replace '\\', '/')).Trim()
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($wslPath)) {
  Write-Error "Unable to resolve WSL2 Ubuntu path for $winPath. Ensure WSL2 Ubuntu is installed and store the repo on the WSL2 filesystem."
  exit 1
}

$escapedArgs = @()
if ($ExtraArgs) {
  foreach ($a in $ExtraArgs) {
    if (-not [string]::IsNullOrEmpty($a)) {
      $escapedArgs += "'$a'"
    }
  }
}
$argStr = $escapedArgs -join " "
$bashCmd = if ($argStr) { "cd '$wslPath' && ./gamut.sh '$Command' $argStr" } else { "cd '$wslPath' && ./gamut.sh '$Command'" }
& wsl.exe -d Ubuntu -e bash -lc $bashCmd
exit $LASTEXITCODE
