$ErrorActionPreference = 'Stop'

$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$DistDir = Join-Path $ProjectDir 'dist'
$BuildDir = Join-Path $ProjectDir 'build'
$IconPath = Join-Path $ProjectDir 'assets\mouse_battery.ico'
$IconPng = Join-Path $ProjectDir 'assets\mouse_battery.png'
$UiShell = Join-Path $ProjectDir 'assets\ui_shell.png'
$VersionFile = Join-Path $ProjectDir 'version_info.txt'

if (-not (Test-Path -LiteralPath $IconPath) -or -not (Test-Path -LiteralPath $IconPng) -or -not (Test-Path -LiteralPath $UiShell)) {
    python (Join-Path $ProjectDir 'make_icon.py')
    if ($LASTEXITCODE -ne 0) {
        throw "Icon generation failed with exit code $LASTEXITCODE"
    }
}

python -m PyInstaller `
    --noconfirm `
    --clean `
    --windowed `
    --onefile `
    --name MouseBattery `
    --icon $IconPath `
    --version-file $VersionFile `
    --add-data "$IconPng;assets" `
    --add-data "$UiShell;assets" `
    --distpath $DistDir `
    --workpath $BuildDir `
    --specpath $BuildDir `
    (Join-Path $ProjectDir 'app.pyw')

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE"
}

$ExePath = Join-Path $DistDir 'MouseBattery.exe'
if (-not (Test-Path -LiteralPath $ExePath)) {
    throw "Build completed without producing $ExePath"
}
$LegacyExe = Join-Path $DistDir 'LogitechBattery.exe'
if (Test-Path -LiteralPath $LegacyExe) {
    try {
        Remove-Item -LiteralPath $LegacyExe -Force -ErrorAction Stop
    }
    catch {
        Write-Warning "Legacy executable is still in use and was not removed: $LegacyExe"
    }
}
Write-Host "Built: $ExePath"
