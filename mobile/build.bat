@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (
    python "%~dp0package.py"
) else (
    py -3 "%~dp0package.py"
)
exit /b %errorlevel%
