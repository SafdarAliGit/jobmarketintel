# One-time (and repair) setup of the Django project. Safe to run again.
. "$PSScriptRoot\common.ps1"
if (-not $env:JMI_HOME) { $env:JMI_HOME = "$Root\.jmi_dev" }
$env:DJANGO_SETTINGS_MODULE = "backend.config.settings.prod"; $env:PYTHONPATH = $Root
Ensure-Venv
Step "Installing Python packages"; Pip-Install -e ".[dev]" pip
Step "spaCy language model"
& $VenvPy -c "import en_core_web_sm" 2>$null
if ($LASTEXITCODE -ne 0) { & $VenvPy -m spacy download en_core_web_sm; Check "spaCy model download" } else { "already installed" }
Step "Frontend (React)"
if (Get-Command npm -ErrorAction SilentlyContinue) {
  Push-Location frontend
  if (-not (Test-Path node_modules)) { npm ci; Check "npm ci" }
  npm run build; Check "frontend build"; Pop-Location
} elseif (Test-Path frontend\dist\index.html) { "Node.js not found: keeping the existing frontend\dist build." }
else { throw "Node.js (npm) is required to build the frontend: install Node.js 22+ from nodejs.org and run this again." }
Step "Data folder $env:JMI_HOME"
$cfg = "from jmi_shared.paths import get_paths; from jmi_shared.config import update_config; get_paths().ensure(); " +
       "import sys; update_config({'runtime': {'python': sys.argv[1], 'app_dir': sys.argv[2], 'project_dir': sys.argv[2]}}); print('config.toml ready')"
& $VenvPy -c $cfg $VenvPy $Root; Check "config"
Step "Database and reference data"
& $VenvPy -m backend.manage migrate --noinput; Check "migrate"
& $VenvPy -m backend.manage seed_reference; Check "seed_reference"
Step "Administrator account"
$has = & $VenvPy -m backend.manage shell -c "from backend.apps.accounts.models import User; print(User.objects.filter(is_superuser=True).exists())" 2>$null | Select-Object -Last 1
if ($has -eq "True") { "an administrator already exists" } else {
  $user = Read-Host "Administrator user name [admin]"; if (-not $user) { $user = "admin" }
  while ($true) {
    $sec = Read-Host "Password for $user (min. 12 chars, mixed)" -AsSecureString
    $env:JMI_ADMIN_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
    & $VenvPy -m backend.manage create_admin --username $user
    if ($LASTEXITCODE -eq 0) { break }; "Try again."
  }
  Remove-Item Env:JMI_ADMIN_PASSWORD
}
"`nSetup complete. Double-click 'Run.bat' to start the application."
