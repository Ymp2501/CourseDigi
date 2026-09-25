# CourseDigi admin on your own Windows laptop - one command, everything on this computer only.
# Run it by double-clicking start-admin.bat in the repo folder (or: powershell -ExecutionPolicy Bypass -File deploy\start-admin.ps1).
# First run: installs what it needs (~5 minutes) and asks you to choose your admin password.
# Every run: loads the latest data from this folder, then opens http://localhost:8000/admin/ .
# Stop it with Ctrl+C (or close the window).

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root 'backend'
$Admin = Join-Path $Root 'admin'

function Step($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Fail($msg) { Write-Host "`nPROBLEM: $msg" -ForegroundColor Red; Read-Host 'Press Enter to close'; exit 1 }

# --- 1. Check the tools -------------------------------------------------------------
Step 'Checking Python and Node.js'
$py = Get-Command py -ErrorAction SilentlyContinue
if ($py) { $Python = 'py'; $PyArgs = @('-3') } else {
  $py = Get-Command python -ErrorAction SilentlyContinue
  if (-not $py) { Fail 'Python is not installed. Install Python 3.11+ from https://www.python.org/downloads/ (tick "Add python.exe to PATH").' }
  $Python = 'python'; $PyArgs = @()
}
$ver = & $Python @PyArgs -c "import sys; print('%d.%d' % sys.version_info[:2])"
if ([version]$ver -lt [version]'3.11') { Fail "Python $ver found, but 3.11 or newer is needed. Install it from https://www.python.org/downloads/" }
Write-Host "Python $ver OK"
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
  Fail 'Node.js is not installed. Install the LTS version from https://nodejs.org/ , then close this window and double-click start-admin.bat again.'
}
$nodeMajor = [int]((node --version).TrimStart('v').Split('.')[0])
if ($nodeMajor -lt 20) { Fail "Node.js v$nodeMajor found, but v20 or newer is needed. Install the LTS version from https://nodejs.org/" }
Write-Host "Node.js v$nodeMajor OK"

# --- 2. Back end (Python) -----------------------------------------------------------
Set-Location $Backend
$Cli = Join-Path $Backend '.venv\Scripts\coursedigi-backend.exe'
if (-not (Test-Path $Cli)) {
  Step 'First run: installing the back end (a few minutes)'
  & $Python @PyArgs -m venv .venv
  & (Join-Path $Backend '.venv\Scripts\python.exe') -m pip install --upgrade pip
  & (Join-Path $Backend '.venv\Scripts\python.exe') -m pip install -e .
  if ($LASTEXITCODE -ne 0) { Fail 'Installing the back end failed - see the messages above.' }
}

# Settings for this laptop only: a local database file (never uploaded) and cookies that work on http://localhost.
$env:DATABASE_URL = 'sqlite:///local.db'
$env:ADMIN_COOKIE_SECURE = 'false'

Step 'Preparing the database and loading the latest data'
& $Cli db upgrade
if ($LASTEXITCODE -ne 0) { Fail 'Database setup failed - see the messages above.' }
& $Cli load all
if ($LASTEXITCODE -ne 0) { Fail 'Loading the data failed - see the messages above.' }

$users = (& $Cli admin list-users) -join "`n"
if ($users -match '^no admin users') {
  Step 'First run: create your admin account'
  $name = Read-Host 'Admin username (press Enter for AdminVardaan)'
  if (-not $name) { $name = 'AdminVardaan' }
  Write-Host 'Now type your password (you will not see it while typing), then type it again.'
  & $Cli admin create-user --username $name
  if ($LASTEXITCODE -ne 0) { Fail 'Creating the admin account failed - see the message above.' }
}

# --- 3. Admin page (Node) -----------------------------------------------------------
Set-Location $Admin
if (-not (Test-Path (Join-Path $Admin 'node_modules'))) {
  Step 'First run: installing the admin page (a few minutes)'
  npm install
  if ($LASTEXITCODE -ne 0) { Fail 'npm install failed - see the messages above.' }
}
Step 'Building the admin page'
npm run build
if ($LASTEXITCODE -ne 0) { Fail 'Building the admin page failed - see the messages above.' }

# --- 4. Start ------------------------------------------------------------------------
Set-Location $Backend
$env:ADMIN_STATIC_DIR = Join-Path $Admin 'dist'
Step 'Starting. Your admin page: http://localhost:8000/admin/   (keep this window open; Ctrl+C to stop)'
Start-Job -ScriptBlock { Start-Sleep -Seconds 4; Start-Process 'http://localhost:8000/admin/' } | Out-Null
& $Cli serve
