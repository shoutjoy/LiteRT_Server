@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe tools\bridge.py --watch --build
