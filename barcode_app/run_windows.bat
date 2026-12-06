@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt
start "" /b python app.py
timeout /t 3 >nul
rem Chrome kiosk printing: prints straight to the DEFAULT printer, no dialog, no page title/URL.
set CHROME="%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not exist %CHROME% set CHROME="%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
if exist %CHROME% (
  %CHROME% --kiosk-printing --user-data-dir="%~dp0chrome_profile" --app=http://localhost:5000
) else (
  start "" http://localhost:5000
)
pause
