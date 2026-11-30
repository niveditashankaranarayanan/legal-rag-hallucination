# One-time setup on Windows: virtual environment, packages, tests, then the
# pre-flight check. Run from the project folder in PowerShell:
#   powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

function Run($exe, $arguments) {
    & $exe @arguments
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

if (-not (Test-Path ".venv")) {
    $base = $null
    foreach ($candidate in @("py", "python")) {
        if (Get-Command $candidate -ErrorAction SilentlyContinue) { $base = $candidate; break }
    }
    if (-not $base) {
        Write-Host "Python not found. Install Python 3.10+ from python.org (tick 'Add python.exe to PATH'), then rerun."
        exit 1
    }
    Write-Host "Creating virtual environment in .venv ..."
    if ($base -eq "py") { Run "py" @("-3", "-m", "venv", ".venv") } else { Run "python" @("-m", "venv", ".venv") }
}
$py = ".\.venv\Scripts\python.exe"
& $py -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
if ($LASTEXITCODE -ne 0) {
    Write-Host "The .venv folder uses Python older than 3.10. Install Python 3.12 or newer"
    Write-Host "from python.org, delete the .venv folder, and run this script again."
    exit 1
}
Write-Host "Installing packages (a minute or two the first time) ..."
Run $py @("-m", "pip", "install", "--quiet", "--upgrade", "pip")
Run $py @("-m", "pip", "install", "--quiet", "--upgrade", "-r", "requirements.txt")

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host ""
    Write-Host "Created .env. Open it, paste your two API keys, save, and run this script again."
    exit 0
}

Write-Host "Running offline tests ..."
Run $py @("-m", "pytest", "-q")
Write-Host ""
Write-Host "Running pre-flight checks ..."
Run $py (@("src\00_check_setup.py") + $args)
