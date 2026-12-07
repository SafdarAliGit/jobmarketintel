#!/bin/sh
set -e
python - <<'PY'
import os
from jmi_shared.config import update_config
db = {"engine": "postgresql", "pg_host": os.environ["PG_HOST"], "pg_port": int(os.environ.get("PG_PORT", 5432)),
      "pg_name": os.environ.get("PG_DB", "jmi"), "pg_user": os.environ.get("PG_USER", "jmi")} if os.environ.get("PG_HOST") else {"engine": "sqlite"}
if os.environ.get("PG_PASSWORD"):
    from jmi_shared.secrets import encrypt_str
    db["pg_password_encrypted"] = encrypt_str(os.environ["PG_PASSWORD"])
update_config({"database": db, "server": {"allow_lan": True, "nlp_port": 8741},
               "nlp": {"mode": os.environ.get("JMI_NLP_MODE", "inprocess")}, "frontend": {"dist_dir": "/app/frontend/dist"}})
PY
case "$1" in
  web)
    python backend/manage.py migrate --noinput
    python backend/manage.py seed_reference
    if [ -n "$JMI_ADMIN_PASSWORD" ]; then python backend/manage.py create_admin --username "${JMI_ADMIN_USER:-admin}" --reset || true; fi
    exec python -m waitress --listen=0.0.0.0:8740 --threads=8 backend.config.wsgi:application ;;
  worker) exec python backend/manage.py run_worker ;;
  collector) exec python backend/manage.py run_collector ;;
  nlp) exec python -m ai_engine.server --port 8741 ;;
  *) exec "$@" ;;
esac
