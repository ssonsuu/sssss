@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install_miktex.ps1"
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" echo Setup failed.
if "%RESULT%"=="0" echo Setup completed. Restart applications to refresh PATH.
pause
exit /b %RESULT%
