@echo off
rem Start the AI Job Market Intelligence app and open it in the browser
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0launchers\run.ps1" %*
if errorlevel 1 (echo. & echo ==^> FAILED - read the messages above.) else (echo. & echo ==^> Finished successfully.)
pause
