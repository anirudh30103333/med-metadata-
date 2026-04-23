@echo off
REM Starts the 4 OpenMDR Node.js services in separate console windows.
REM Search Service (port 3033) is skipped — requires Elasticsearch.
REM Prerequisite: MongoDB must be running on localhost:27017.

setlocal
set ROOT=%~dp0OpenMDRServer\Code\Code\MetadataRegistryServices

if not exist "%ROOT%\Storage Service\file" mkdir "%ROOT%\Storage Service\file"

echo Starting OpenMDR Node services...

start "Access Control :3030" cmd /k "cd /d "%ROOT%\Access Control Service" && node index.js"
timeout /t 2 /nobreak >nul

start "Storage :3032" cmd /k "cd /d "%ROOT%\Storage Service" && node index.js"
timeout /t 2 /nobreak >nul

start "Create :3031" cmd /k "cd /d "%ROOT%\Create Service" && node index.js"
timeout /t 2 /nobreak >nul

start "Registry UI :8080" cmd /k "cd /d "%ROOT%\Metadata Registry" && node index.js"

echo.
echo  Storage Service : http://localhost:3032
echo  Access Control  : http://localhost:3030
echo  Create Service  : http://localhost:3031
echo  Registry UI     : http://localhost:8080
echo.
echo Wait ~5 seconds for services to boot, then run:
echo     python openmdr_bridge.py
echo.
endlocal
