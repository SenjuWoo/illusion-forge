# Install Illusion Forge from this checkout.
#
# 1. Create .venv from a base Python 3.11+ when it is missing, and install the
#    dependencies (kkloader, Pillow, and setuptools for the sdist test) into it.
#    forge.cmd runs that .venv.
# 2. Copy skills\illusion-forge into each agent skill folder that exists
#    (~\.claude\skills, ~\.agents\skills; ILLUSIONFORGE_SKILL_ROOTS overrides).
# 3. Run `forge.cmd verify --quick`, build the maker bridge only when dotnet and
#    a game with BepInEx are present, then run doctor.
#
# The plugin is copied into a game only with -Approve together with -Game kk|hs2.
# -SkipBridge skips the bridge build. Debug log: $env:ILLUSIONFORGE_DEBUG = "1"

[CmdletBinding()]
param(
    [ValidateSet("kk", "hs2")]
    [string]$Game,
    [switch]$Approve,
    [switch]$SkipBridge
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $Root
$env:PYTHONPATH = Join-Path $Root "src"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
$Venv = Join-Path $Root ".venv"
$Python = Join-Path $Venv "Scripts\python.exe"
$Forge = Join-Path $Root "forge.cmd"

function Find-BasePython {
    # Probe by capability (3.11+ for the launcher's -P flag), not by a pinned path.
    $probe = "import sys; print(getattr(sys, '_base_executable', sys.executable) if sys.version_info >= (3, 11) else '')"
    $candidates = @(@("py", "-3"), @("python"), @("python3"))
    foreach ($candidate in $candidates) {
        $exe = $candidate[0]
        if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
        $rest = @($candidate | Select-Object -Skip 1)
        try { $found = (& $exe @rest -c $probe 2>$null | Select-Object -Last 1) } catch { continue }
        if ($LASTEXITCODE -eq 0 -and $found -and (Test-Path -LiteralPath $found.Trim())) { return $found.Trim() }
    }
    return $null
}

if (-not (Test-Path -LiteralPath $Python)) {
    $base = Find-BasePython
    if (-not $base) {
        Write-Output '{"ok":false,"error":"no_python","fix":"install Python 3.11 or newer, then run Install.ps1 again"}'
        exit 4
    }
    Write-Host "Creating .venv from $base"
    & $base -m venv $Venv
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

# find_spec prints nothing, so Windows PowerShell 5.1 has no stderr to turn into an error.
& $Python -c "import importlib.util as u, sys; sys.exit(0 if all(u.find_spec(m) for m in ('kkloader', 'PIL')) else 1)"
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installing kkloader and Pillow into .venv"
    & $Python -m pip install --disable-pip-version-check -r (Join-Path $Root "requirements.txt")
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
# setuptools is the build backend; the gate builds the sdist offline to check its contents.
& $Python -c "import importlib.util as u, sys; sys.exit(0 if u.find_spec('setuptools') else 1)"
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installing setuptools into .venv"
    & $Python -m pip install --disable-pip-version-check "setuptools>=68"
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

# Skill copies: replace the whole folder so a removed file does not linger.
$SkillSource = Join-Path $Root "skills\illusion-forge"
# ILLUSIONFORGE_SKILL_ROOTS (;-separated) replaces the defaults, the same override doctor reads.
if ($null -ne $env:ILLUSIONFORGE_SKILL_ROOTS) {
    $SkillRoots = @($env:ILLUSIONFORGE_SKILL_ROOTS -split ";" | Where-Object { $_.Trim() })
} else {
    $SkillRoots = @(
        (Join-Path $env:USERPROFILE ".claude\skills"),
        (Join-Path $env:USERPROFILE ".agents\skills")
    )
}
$SkillRoots = @($SkillRoots | Where-Object { Test-Path -LiteralPath $_ })
foreach ($skillRoot in $SkillRoots) {
    $dest = Join-Path $skillRoot "illusion-forge"
    if (Test-Path -LiteralPath $dest) { Remove-Item -LiteralPath $dest -Recurse -Force }
    Copy-Item -LiteralPath $SkillSource -Destination $dest -Recurse
    Write-Host "Skill copied to $dest"
}

& $Forge verify --quick
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$bridge = "skipped: -SkipBridge"
if (-not $SkipBridge) {
    if (-not (Get-Command dotnet -ErrorAction SilentlyContinue)) {
        $bridge = "skipped: dotnet not found"
    } else {
        $games = (& $Forge doctor | ConvertFrom-Json).games
        $withBepInEx = @($games.PSObject.Properties | Where-Object { $_.Value.bepinex })
        if ($withBepInEx.Count -eq 0) {
            $bridge = "skipped: no game with BepInEx"
        } else {
            & $Forge build-bridge
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
            $bridge = "built"
        }
    }
}
Write-Host "Maker bridge: $bridge"

if ($Approve) {
    if (-not $Game) { throw "-Approve requires -Game kk or -Game hs2" }
    & $Forge install-bridge --game $Game --approve
    exit $LASTEXITCODE
}

& $Forge doctor
Write-Host "Install finished. The plugin was not copied into a game."
