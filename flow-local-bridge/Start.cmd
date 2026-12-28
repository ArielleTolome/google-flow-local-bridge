@echo off
cd /d "%~dp0" || exit /b 1
where py >nul 2>nul
if errorlevel 1 (
    python flow_ext.py check
) else (
    py -3 flow_ext.py check
)
if errorlevel 1 echo See Installation in README.md for Python, FFmpeg and Chrome setup.
pause
