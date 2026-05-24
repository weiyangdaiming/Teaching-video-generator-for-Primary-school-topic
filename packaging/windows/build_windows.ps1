param(
    [switch]$SkipTests
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Resolve-Path (Join-Path $ScriptDir "..\..")
$VenvDir = Join-Path $RepoRoot ".venv-win"
$Python = Join-Path $VenvDir "Scripts\python.exe"
$SpecFile = Join-Path $ScriptDir "MathVideoGenerator.spec"
$DistDir = Join-Path $RepoRoot "dist\MathVideoGenerator"

Set-Location $RepoRoot

if (-not (Test-Path $Python)) {
    py -3.11 -m venv $VenvDir
}

& $Python -m pip install --upgrade pip
& $Python -m pip install -e ".[dev,windows]"

if (-not $SkipTests) {
    & $Python -m pytest -q
}

& $Python -m PyInstaller --noconfirm --clean $SpecFile

New-Item -ItemType Directory -Force -Path (Join-Path $DistDir "data") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $DistDir "outputs") | Out-Null

Copy-Item (Join-Path $RepoRoot ".env.example") (Join-Path $DistDir ".env.example") -Force
if (-not (Test-Path (Join-Path $DistDir ".env"))) {
    Copy-Item (Join-Path $RepoRoot ".env.example") (Join-Path $DistDir ".env") -Force
}

Write-Host ""
Write-Host "Build complete:"
Write-Host "  $DistDir"
Write-Host "Run:"
Write-Host "  $DistDir\MathVideoGenerator.exe"
