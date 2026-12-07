#!/usr/bin/env bash
# Start the application (AI/NLP engine, background worker, web server) and open it in the browser.
# Close this window or press Ctrl+C to stop everything.
. "$(dirname "$0")/common.sh"
export JMI_HOME="${JMI_HOME:-$ROOT/.jmi_dev}"
if [ ! -x "$VENV_PY" ] || [ ! -f "$JMI_HOME/config/config.toml" ]; then
  echo "First start: running setup."; JMI_NO_PAUSE=1 bash "$ROOT/launchers/setup.sh"
fi
export DJANGO_SETTINGS_MODULE=backend.config.settings.prod PYTHONPATH="$ROOT" PYTHONUNBUFFERED=1
read -r WEB NLP HOST < <("$VENV_PY" -c "from jmi_shared.config import load_config as l; s=l()['server']; \
print(s['web_port'], s['nlp_port'], '0.0.0.0' if s['allow_lan'] else '127.0.0.1')")
mkdir -p "$JMI_HOME/logs"
PIDS=()
stop_all() {
  [ ${#PIDS[@]} -eq 0 ] && return
  echo; echo "==> Stopping services..."
  touch "$JMI_HOME/run/worker.stop" 2>/dev/null || true
  kill "${PIDS[@]}" 2>/dev/null || true; wait "${PIDS[@]}" 2>/dev/null || true
  rm -f "$JMI_HOME/run/worker.stop"; PIDS=()
}
trap 'stop_all; _finish' EXIT
trap 'exit 0' INT TERM HUP

step "Starting AI/NLP engine on port $NLP"
"$VENV_PY" -m ai_engine.server --port "$NLP" >>"$JMI_HOME/logs/launcher-nlp.log" 2>&1 & PIDS+=($!)
step "Starting background worker"
rm -f "$JMI_HOME/run/worker.stop"
"$VENV_PY" -m backend.manage run_worker >>"$JMI_HOME/logs/launcher-worker.log" 2>&1 & PIDS+=($!)
step "Starting web server on http://127.0.0.1:$WEB"
"$VENV_PY" -m waitress --listen="$HOST:$WEB" --threads=8 --channel-timeout=300 backend.config.wsgi:application \
  >>"$JMI_HOME/logs/launcher-web.log" 2>&1 & PIDS+=($!)

for _ in $(seq 60); do
  curl -fs "http://127.0.0.1:$WEB/api/v1/health" >/dev/null 2>&1 && break; sleep 1
done
if curl -fs "http://127.0.0.1:$WEB/api/v1/health" >/dev/null 2>&1; then
  echo; echo "==> Running: http://127.0.0.1:$WEB   (logs: $JMI_HOME/logs)"
  xdg-open "http://127.0.0.1:$WEB" >/dev/null 2>&1 || true
else
  echo "Web server did not answer; last log lines:"; tail -20 "$JMI_HOME/logs/launcher-web.log"; exit 1
fi
echo "Keep this window open. Press Ctrl+C or close it to stop the application."
wait -n "${PIDS[@]}" || true
echo "A service stopped unexpectedly; see the logs in $JMI_HOME/logs."; exit 1
