@echo off
cd /d "%~dp0"
where uv >nul 2>nul
if errorlevel 1 (
  echo Install uv first: https://docs.astral.sh/uv/getting-started/installation/
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" uv venv .venv --python 3.10
if errorlevel 1 exit /b 1
uv pip install --python .venv\Scripts\python.exe -r requirements-build.txt
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe tools\build.py
exit /b %errorlevel%
