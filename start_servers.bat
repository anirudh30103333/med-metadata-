@echo off
REM Starts the Flask dashboard (5000) and the Registry UI (8080).

setlocal
set ROOT=%~dp0

echo Starting Flask Dashboard (localhost:5000)...
start "Flask Dashboard :5000" cmd /k "cd /d "%ROOT%" && python openmdr_server.py --serve"

echo Starting Registry UI (localhost:8080)...
start "Registry UI :8080" cmd /k "cd /d "%ROOT%" && python openmdr_registry.py"

echo.
echo  Flask Dashboard : http://localhost:5000
echo  Registry UI     : http://localhost:8080
echo.
endlocal
