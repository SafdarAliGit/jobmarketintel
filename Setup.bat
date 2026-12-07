@echo off
rem Install Python env, packages, spaCy model, frontend, database and admin account
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0launchers\setup.ps1" %*
if errorlevel 1 (echo. & echo ==^> FAILED - read the messages above.) else (echo. & echo ==^> Finished successfully.)
pause
