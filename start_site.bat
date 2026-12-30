@echo off
setlocal
chcp 437 >nul
cd /d "%~dp0"

set "PORT=8000"
set "URL=http://localhost:8000"

rem Check whether something is already listening on the port
netstat -ano -p tcp | findstr /r /c:":%PORT% .*LISTENING" >nul 2>&1
if errorlevel 1 goto :start_server

rem Port is busy: only open the browser if our own API responds with HTTP 200
set "API_OK=0"
for /f %%A in ('powershell -NoProfile -Command "try { (Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:%PORT%/api/state' -TimeoutSec 2).StatusCode } catch { 0 }"') do set "API_OK=%%A"
if "%API_OK%"=="200" goto :open_existing

echo.
echo WARNING: port %PORT% is already in use by another program
echo and http://127.0.0.1:%PORT%/api/state does not respond with HTTP 200.
echo Close the program using port %PORT%, or start the server on another port:
echo     python serve.py 8080
echo.
pause
exit /b 1

:open_existing
echo Server is already running on port %PORT%. Opening %URL% ...
start "" "%URL%"
exit /b 0

:start_server

rem Activate virtual environment if it exists in the project folder
if exist ".venv\Scripts\activate.bat" call ".venv\Scripts\activate.bat"
if exist "venv\Scripts\activate.bat" call "venv\Scripts\activate.bat"

rem Check required Python dependencies and install them if missing
python -c "import httpx, bs4, pypdf, pdfplumber" >nul 2>&1
if errorlevel 1 (
    echo Installing required dependencies...
    python -m pip install -r requirements.txt
    if errorlevel 1 (
        echo Failed to install dependencies. Please check Python and pip.
        pause
        exit /b 1
    )
)

rem Open the site in the default browser after 2 seconds
start "" /min cmd /c "timeout /t 2 /nobreak >nul & start %URL%"

rem Start the local server with the update API on port 8000
python serve.py %PORT%

echo.
echo Server stopped.
pause
