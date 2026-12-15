@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem The local gate: unit tests plus the JsonMini self-test. Pass --quick to skip dotnet.
call "%~dp0forge.cmd" verify %*
exit /b %ERRORLEVEL%
