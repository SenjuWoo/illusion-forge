@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "ROOT=%~dp0"
set "PYTHONPATH=%ROOT%src"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"
if not exist "%ROOT%.venv\Scripts\python.exe" goto no_venv
rem -P: the caller's working directory cannot shadow the package.
"%ROOT%.venv\Scripts\python.exe" -P -m illusionforge %*
exit /b %ERRORLEVEL%
:no_venv
echo {"ok":false,"error":"no_venv","message":"forge.cmd needs .venv beside it","fix":"create it with Install.ps1 in the forge folder","next":"powershell -NoProfile -ExecutionPolicy Bypass -File Install.ps1"}
exit /b 4
