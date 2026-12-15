@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "ROOT=%~dp0"
echo Illusion Forge. Cards are written only where you point --dest.
echo The maker plugin is not copied into a game by this script.
echo.
call "%ROOT%forge.cmd" doctor
echo.
echo Next: forge.cmd make "koikatsu woman with black hair" --dry-run
echo        forge.cmd compile "honey select 2 female with blue eyes and a wide face"
echo        forge.cmd apply --source card.png --dest out\card.png --spec spec.json
echo        forge.cmd plan "what you want"
echo Debug log: set ILLUSIONFORGE_DEBUG=1
