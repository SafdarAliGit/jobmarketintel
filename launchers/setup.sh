#!/usr/bin/env bash
# One-time (and repair) setup of the Django project: Python env, all packages, spaCy model,
# frontend build, data folder, database, reference data, administrator. Safe to run again.
. "$(dirname "$0")/common.sh"
export JMI_HOME="${JMI_HOME:-$ROOT/.jmi_dev}"
export DJANGO_SETTINGS_MODULE=backend.config.settings.prod PYTHONPATH="$ROOT"

ensure_venv
step "Installing Python packages"
pip_install -e ".[dev]" pip

step "spaCy language model"
if "$VENV_PY" -c "import en_core_web_sm" 2>/dev/null; then echo "already installed"
else "$VENV_PY" -m spacy download en_core_web_sm; fi

step "Frontend (React)"
if command -v npm >/dev/null 2>&1; then
  ( cd frontend
    if [ ! -d node_modules ] || [ package-lock.json -nt node_modules ]; then npm ci; fi
    npm run build )
elif [ -f frontend/dist/index.html ]; then
  echo "Node.js not found: keeping the existing frontend/dist build."
else
  echo "Node.js (npm) is required to build the frontend: install Node.js 22+ and run this again."; exit 1
fi

step "Data folder $JMI_HOME"
"$VENV_PY" - <<PY
from jmi_shared.paths import get_paths
from jmi_shared.config import update_config
get_paths().ensure()
update_config({"runtime": {"python": "$VENV_PY", "app_dir": "$ROOT", "project_dir": "$ROOT"}})
print("config.toml ready")
PY

step "Database and reference data"
"$VENV_PY" -m backend.manage migrate --noinput
"$VENV_PY" -m backend.manage seed_reference

step "Administrator account"
HAS_ADMIN="$("$VENV_PY" -m backend.manage shell -c \
  "from backend.apps.accounts.models import User; print(User.objects.filter(is_superuser=True).exists())" 2>/dev/null | tail -1)"
if [ "$HAS_ADMIN" = "True" ]; then echo "an administrator already exists"
elif [ -t 0 ]; then
  read -rp "Administrator user name [admin]: " ADMIN_USER; ADMIN_USER="${ADMIN_USER:-admin}"
  until
    read -rsp "Password for $ADMIN_USER (min. 12 chars, mixed): " JMI_ADMIN_PASSWORD; echo
    JMI_ADMIN_PASSWORD="$JMI_ADMIN_PASSWORD" "$VENV_PY" -m backend.manage create_admin --username "$ADMIN_USER"
  do echo "Try again."; done
else
  echo "no administrator yet: run this setup by double-click (in a terminal window) to create one"
fi
echo; echo "Setup complete. Double-click 'Run Application' to start the application."
