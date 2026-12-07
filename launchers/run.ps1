# Start the application (AI/NLP engine, worker, web server) and open the browser. Ctrl+C stops everything.
. "$PSScriptRoot\common.ps1"
if (-not $env:JMI_HOME) { $env:JMI_HOME = "$Root\.jmi_dev" }
if (-not (Test-Path $VenvPy) -or -not (Test-Path "$env:JMI_HOME\config\config.toml")) {
  "First start: running setup."; & "$PSScriptRoot\setup.ps1"
}
$env:DJANGO_SETTINGS_MODULE = "backend.config.settings.prod"; $env:PYTHONPATH = $Root; $env:PYTHONUNBUFFERED = "1"
$env:PYTHONIOENCODING = "utf-8"
$web, $nlp, $hostIp = (& $VenvPy -c "from jmi_shared.config import load_config as l; s=l()['server']; print(s['web_port'], s['nlp_port'], '0.0.0.0' if s['allow_lan'] else '127.0.0.1')").Split(" ")
$logs = "$env:JMI_HOME\logs"; New-Item -ItemType Directory -Force $logs | Out-Null
Remove-Item "$env:JMI_HOME\run\worker.stop" -ErrorAction SilentlyContinue
function Start-Svc($name, [string[]]$a) {
  Start-Process -FilePath $VenvPy -ArgumentList $a -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput "$logs\launcher-$name.log" -RedirectStandardError "$logs\launcher-$name.err.log"
}
$procs = @()
try {
  Step "Starting AI/NLP engine on port $nlp"; $procs += Start-Svc nlp @("-m", "ai_engine.server", "--port", $nlp)
  Step "Starting background worker";          $procs += Start-Svc worker @("-m", "backend.manage", "run_worker")
  Step "Starting web server on http://127.0.0.1:$web"
  $procs += Start-Svc web @("-m", "waitress", "--listen=${hostIp}:$web", "--threads=8", "--channel-timeout=300", "backend.config.wsgi:application")
  $ok = $false
  for ($i = 0; $i -lt 60 -and -not $ok; $i++) {
    try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "http://127.0.0.1:$web/api/v1/health" | Out-Null; $ok = $true } catch { Start-Sleep 1 }
  }
  if (-not $ok) { Get-Content "$logs\launcher-web.err.log" -Tail 20; throw "web server did not answer" }
  "`n==> Running: http://127.0.0.1:$web   (logs: $logs)"; Start-Process "http://127.0.0.1:$web"
  "Keep this window open. Press Ctrl+C to stop the application."
  while (-not ($procs | Where-Object HasExited)) { Start-Sleep 2 }
  throw "a service stopped unexpectedly; see the logs in $logs"
} finally {
  "`n==> Stopping services..."
  New-Item -ItemType File -Force "$env:JMI_HOME\run\worker.stop" | Out-Null
  Start-Sleep 2
  foreach ($p in $procs) { if (-not $p.HasExited) { taskkill /PID $p.Id /T /F | Out-Null } }
  Remove-Item "$env:JMI_HOME\run\worker.stop" -ErrorAction SilentlyContinue
}
