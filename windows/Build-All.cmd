@echo off
setlocal
pushd "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Build.ps1" -All %*
set "buildStatus=%ERRORLEVEL%"
popd
echo.
if not "%buildStatus%"=="0" echo Build did not complete. Please read the messages above.
pause
exit /b %buildStatus%
