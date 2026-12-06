@echo off
cd /d "%~dp0"
where pythonw >nul 2>&1
if %errorlevel%==0 (
    start "" pythonw "hub\desktop_app.py"
) else (
    start "" python "hub\desktop_app.py"
)
