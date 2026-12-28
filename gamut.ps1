<#
.SYNOPSIS
  Native Windows PowerShell launcher for GAMuT (setup, start, status, doctor, verify-scanners, stop, reset).
.DESCRIPTION
  Runs GAMuT backend, worker, and frontend natively on Windows PowerShell while using
  Docker Desktop (Linux containers) for PostgreSQL and pinned security scanners.
  Does NOT require manually opening Ubuntu or operating WSL.
.EXAMPLE
  .\gamut.ps1 setup
  .\gamut.ps1 start
#>
param(
  [Parameter(Position = 0)]
  [string]$Command = "start",
  [Parameter(ValueFromRemainingArguments = $true)]
  [string[]]$ExtraArgs
)

$ErrorActionPreference = "Stop"
$RepoRoot = $PSScriptRoot

function Update-SessionPath {
  $machinePath = [Environment]::GetEnvironmentVariable("Path", "Machine")
  $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
  $candidates = @(
    (Join-Path $env:LOCALAPPDATA "Programs\Python\Python313"),
    (Join-Path $env:LOCALAPPDATA "Programs\Python\Python313\Scripts"),
    (Join-Path $env:USERPROFILE ".local\bin"),
    (Join-Path $env:ProgramFiles "nodejs"),
    (Join-Path $env:ProgramFiles "Docker\Docker\resources\bin")
  )
  $parts = @($env:Path, $userPath, $machinePath) + $candidates
  $joined = ($parts | Where-Object { -not [string]::IsNullOrWhiteSpace($_) }) -join ";"
  $env:Path = $joined
}

function Test-IsAdmin {
  $id = [Security.Principal.WindowsIdentity]::GetCurrent()
  $principal = New-Object Security.Principal.WindowsPrincipal($id)
  return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Save-SetupState([string]$Step, [string]$Message) {
  $runDir = Join-Path $RepoRoot ".gamut_run"
  if (-not (Test-Path $runDir)) {
    New-Item -ItemType Directory -Path $runDir -Force | Out-Null
  }
  $stateFile = Join-Path $runDir "setup_state.json"
  @{
    step = $Step
    message = $Message
    timestamp = (Get-Date).ToString("o")
  } | ConvertTo-Json | Set-Content -Path $stateFile -Encoding UTF8
}

function Resolve-PythonExecutable {
  $venvPy = Join-Path $RepoRoot ".venv\Scripts\python.exe"
  if (Test-Path $venvPy) {
    return $venvPy
  }
  $pyCmd = Get-Command python -ErrorAction SilentlyContinue
  if ($pyCmd) {
    try {
      $ver = & $pyCmd.Source -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
      if ($LASTEXITCODE -eq 0 -and ($ver -eq "3.13" -or $ver -eq "3.12" -or $ver -eq "3.11")) {
        return $pyCmd.Source
      }
    } catch {}
  }
  $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
  if ($pyLauncher) {
    return $pyLauncher.Source
  }
  return $null
}

function Install-WithWinget([string]$PackageId, [string]$Label) {
  $winget = Get-Command winget -ErrorAction SilentlyContinue
  if (-not $winget) {
    throw "winget is unavailable to install $Label automatically. Install $Label manually and re-run .\gamut.ps1 setup."
  }
  Write-Host "[bootstrap] Installing $Label via winget ($PackageId)..."
  & $winget.Source install --id $PackageId -e --accept-package-agreements --accept-source-agreements --silent
  if ($LASTEXITCODE -ne 0) {
    throw "winget failed to install $Label (exit $LASTEXITCODE). Install $Label manually and re-run .\gamut.ps1 setup."
  }
  Update-SessionPath
}

Update-SessionPath

$arch = [System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString()
if ($arch -ne "X64") {
  Write-Error "Unsupported Windows architecture '$arch'. Pinned GAMuT scanner containers require X64 (amd64)."
  exit 1
}

$needsBootstrap = @("setup", "start") -contains $Command
if ($needsBootstrap) {
  $pyExe = Resolve-PythonExecutable
  if (-not $pyExe) {
    Install-WithWinget -PackageId "Python.Python.3.13" -Label "Python 3.13"
    $pyExe = Resolve-PythonExecutable
    if (-not $pyExe) {
      throw "Python 3.13 installation completed but python.exe was not detected in PATH."
    }
  }

  if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    if (Get-Command winget -ErrorAction SilentlyContinue) {
      Install-WithWinget -PackageId "astral-sh.uv" -Label "uv"
    }
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
      Write-Host "[bootstrap] Installing uv via Python pip --user..."
      & $pyExe -m pip install --user --quiet uv
      Update-SessionPath
    }
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
      throw "uv could not be provisioned automatically. Install uv and re-run .\gamut.ps1 setup."
    }
  }

  $nodeOk = $false
  $nodeCmd = Get-Command node -ErrorAction SilentlyContinue
  if ($nodeCmd) {
    $nodeVerRaw = (& $nodeCmd.Source --version 2>$null).Trim().TrimStart("v")
    $major = 0
    if ([int]::TryParse(($nodeVerRaw -split "\.")[0], [ref]$major) -and $major -ge 20) {
      $nodeOk = $true
    }
  }
  if (-not $nodeOk) {
    Install-WithWinget -PackageId "OpenJS.NodeJS.LTS" -Label "Node.js LTS"
  }

  $dockerCmd = Get-Command docker -ErrorAction SilentlyContinue
  if (-not $dockerCmd) {
    Save-SetupState -Step "docker_missing" -Message "Docker Desktop required for PostgreSQL and Linux scanner containers."
    $msg = "Docker Desktop is not installed. Run `winget install -e --id Docker.DockerDesktop`, accept any admin/reboot prompt, start Docker Desktop (Linux containers), and resume with `.\gamut.ps1 setup`."
    if (Test-IsAdmin) {
      Write-Host "[bootstrap] Administrator detected; attempting Docker Desktop install via winget..."
      Install-WithWinget -PackageId "Docker.DockerDesktop" -Label "Docker Desktop"
      Write-Host "[bootstrap] Docker Desktop installed. A reboot or sign-out may be required before starting Docker Desktop, then resume with: .\gamut.ps1 setup"
      exit 1
    } else {
      Write-Error $msg
      exit 1
    }
  }

  $osType = (& $dockerCmd.Source info --format "{{.OSType}}" 2>$null)
  if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($osType)) {
    Save-SetupState -Step "docker_daemon_down" -Message "Docker Desktop daemon is not running."
    Write-Error "Docker daemon is not running. Start Docker Desktop (Linux containers), wait until it is ready, and resume with `.\gamut.ps1 setup`."
    exit 1
  }
  if ($osType.Trim().ToLower() -ne "linux") {
    Write-Error "Docker Desktop is running in '$($osType.Trim())' container mode. Switch Docker Desktop to Linux containers and re-run `.\gamut.ps1 setup`."
    exit 1
  }
}

$pyFinal = Resolve-PythonExecutable
if (-not $pyFinal) {
  Write-Error "Python 3.11-3.13 not found. Run `.\gamut.ps1 setup` first."
  exit 1
}

$devScript = Join-Path $RepoRoot "scripts\gamut_dev.py"
if ((Split-Path -Leaf $pyFinal) -ieq "py.exe") {
  & $pyFinal -3.13 $devScript $Command @ExtraArgs
} else {
  & $pyFinal $devScript $Command @ExtraArgs
}
exit $LASTEXITCODE
