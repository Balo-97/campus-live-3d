@echo off
title Campus Live 3D - local server
cd /d "%~dp0"
set "PORT=8000"
set "URL=http://127.0.0.1:%PORT%/"
echo.
echo   Campus Live 3D: UNC Charlotte Campus Twin
echo   Serving %CD%
echo   at %URL%   (close this window to stop the server)
echo.

rem Find a Python: the py launcher, python on PATH, then common install places.
set "PY="
where py >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if not defined PY (
  python -c "import sys" >nul 2>nul
  if not errorlevel 1 set "PY=python"
)
if not defined PY if exist "%USERPROFILE%\anaconda3\python.exe" set "PY="%USERPROFILE%\anaconda3\python.exe""
if not defined PY if exist "%LOCALAPPDATA%\anaconda3\python.exe" set "PY="%LOCALAPPDATA%\anaconda3\python.exe""
if not defined PY if exist "%ProgramData%\anaconda3\python.exe" set "PY="%ProgramData%\anaconda3\python.exe""
if not defined PY if exist "%USERPROFILE%\miniconda3\python.exe" set "PY="%USERPROFILE%\miniconda3\python.exe""
if not defined PY for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set "PY="%%D\python.exe""

rem Open the browser two seconds from now, once the server is listening.
start "" /b cmd /c ping -n 3 127.0.0.1 ^>nul ^& start %URL%

if defined PY goto :python
echo   No Python found: using the PowerShell server in serve.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0serve.ps1" -Port %PORT%
goto :done

:python
echo   Using %PY%
%PY% -m http.server %PORT% --bind 127.0.0.1

:done
echo.
echo   The server stopped. If it says the port is in use, close the other server window and run this again.
pause
