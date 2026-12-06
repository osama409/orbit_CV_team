@echo off
cd /d "%~dp0\.."
echo ============================================================
echo Installing ORBIT CV Command Hub dependencies for your laptop...
echo ============================================================
python -m pip install --upgrade fastapi uvicorn pydantic requests pywebview pillow
echo.
echo Done! Now double-click ORBIT_CV_Hub.bat in the main folder.
pause
