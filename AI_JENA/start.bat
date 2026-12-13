@echo off
cd /d "%~dp0.."
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m AI_JENA.host
) else (
  python -m AI_JENA.host
)
