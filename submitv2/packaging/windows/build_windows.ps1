param(
    [switch]$SkipTests,
    [switch]$SkipInstall
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Resolve-Path (Join-Path $ScriptDir "..\..")
$VenvDir = Join-Path $RepoRoot ".venv-win"
$Python = Join-Path $VenvDir "Scripts\python.exe"
$SpecFile = Join-Path $ScriptDir "MathVideoGenerator.spec"
$DistDir = Join-Path $RepoRoot "dist\MathVideoGenerator"
$TmpDir = Join-Path $RepoRoot ".tmp"
$PyInstallerWorkDir = Join-Path $TmpDir "pyinstaller-build"
$RuntimeBackupDir = Join-Path $TmpDir ("MathVideoGenerator-runtime-" + [guid]::NewGuid())

function Backup-RuntimeFiles {
    if (-not (Test-Path $DistDir)) {
        return
    }

    New-Item -ItemType Directory -Force -Path $RuntimeBackupDir | Out-Null
    foreach ($Name in @(".env", "data")) {
        $Source = Join-Path $DistDir $Name
        if (Test-Path $Source) {
            Copy-Item $Source $RuntimeBackupDir -Recurse -Force
        }
    }
}

function Restore-RuntimeFiles {
    if (-not (Test-Path $RuntimeBackupDir)) {
        return
    }

    New-Item -ItemType Directory -Force -Path $DistDir | Out-Null
    foreach ($Name in @(".env", "data")) {
        $Source = Join-Path $RuntimeBackupDir $Name
        if (Test-Path $Source) {
            Copy-Item $Source $DistDir -Recurse -Force
        }
    }

    Remove-Item $RuntimeBackupDir -Recurse -Force
}

Set-Location $RepoRoot
New-Item -ItemType Directory -Force -Path $TmpDir | Out-Null
$env:TEMP = $TmpDir
$env:TMP = $TmpDir

if (-not (Test-Path $Python)) {
    $VenvCreated = $false
    $PythonExecutable = $null

    if (Get-Command py -ErrorAction SilentlyContinue) {
        $Runtimes = & py -0p
        foreach ($Runtime in $Runtimes) {
            if ($Runtime -match "-V:3\.(1[1-9]|[2-9][0-9])\s+\*?\s*(.+python\.exe)") {
                $PythonExecutable = $Matches[2].Trim()
                break
            }
        }
    }

    if (-not $PythonExecutable) {
        foreach ($Candidate in @(
            (Join-Path $env:LOCALAPPDATA "Programs\Python\Python313\python.exe"),
            (Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"),
            (Join-Path $env:LOCALAPPDATA "Programs\Python\Python311\python.exe"),
            (Join-Path $env:ProgramFiles "Python313\python.exe"),
            (Join-Path $env:ProgramFiles "Python312\python.exe"),
            (Join-Path $env:ProgramFiles "Python311\python.exe")
        )) {
            if (Test-Path $Candidate) {
                $PythonExecutable = $Candidate
                break
            }
        }
    }

    if ($PythonExecutable) {
        & $PythonExecutable -m venv $VenvDir
        $VenvCreated = $true
    }

    if (-not $VenvCreated) {
        foreach ($Command in @("python", "python3")) {
            if (-not (Get-Command $Command -ErrorAction SilentlyContinue)) {
                continue
            }

            & $Command --version *> $null
            if ($LASTEXITCODE -eq 0) {
                & $Command -m venv $VenvDir
                $VenvCreated = $true
                break
            }
        }
    }

    if (-not $VenvCreated) {
        throw "Python 3.11+ is required to build the Windows package."
    }
}

if (-not $SkipInstall) {
    & $Python -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }

    & $Python -m pip install -e ".[dev,windows]"
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
}

if (-not $SkipTests) {
    & $Python -m pytest -p no:cacheprovider -q
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
}

Backup-RuntimeFiles
New-Item -ItemType Directory -Force -Path $PyInstallerWorkDir | Out-Null
& $Python -m PyInstaller --noconfirm --clean --workpath $PyInstallerWorkDir $SpecFile
if ($LASTEXITCODE -ne 0) {
    Restore-RuntimeFiles
    exit $LASTEXITCODE
}

New-Item -ItemType Directory -Force -Path (Join-Path $DistDir "data") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $DistDir "outputs") | Out-Null

Copy-Item (Join-Path $RepoRoot ".env.example") (Join-Path $DistDir ".env.example") -Force
if (-not (Test-Path (Join-Path $DistDir ".env"))) {
    Copy-Item (Join-Path $RepoRoot ".env.example") (Join-Path $DistDir ".env") -Force
}

Restore-RuntimeFiles

Write-Host ""
Write-Host "Build complete:"
Write-Host "  $DistDir"
Write-Host "Run:"
Write-Host "  $DistDir\MathVideoGenerator.exe"
