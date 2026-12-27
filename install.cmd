@echo off
setlocal
where python.exe >nul 2>&1
if errorlevel 1 (
    py -3 -I -X utf8 "%~dp0install.py"
) else (
    python.exe -I -X utf8 "%~dp0install.py"
)
set "rc=%errorlevel%"
if not "%rc%"=="0" echo Setup stopped. Check the message above and the installation guide.
pause
exit /b %rc%
