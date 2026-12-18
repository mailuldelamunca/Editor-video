$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSCommandPath
Push-Location $projectRoot
try {
    $buildEnvironment = Join-Path $env:LOCALAPPDATA "OrganizareMedia\Varianta08\build-env"
    $buildPython = Join-Path $buildEnvironment "Scripts\python.exe"
    if (-not (Test-Path -LiteralPath $buildPython -PathType Leaf)) {
        & py -3.13 -m venv $buildEnvironment
        if ($LASTEXITCODE -ne 0) {
            throw "Nu am putut crea mediul Python 3.13. Instalează Python 3.13 și rulează din nou build.ps1."
        }
    }
    & $buildPython -m pip install --disable-pip-version-check -r requirements-build.txt
    if ($LASTEXITCODE -ne 0) {
        throw "Instalarea dependențelor de build a eșuat cu codul $LASTEXITCODE."
    }

    $ffmpegCommand = Get-Command ffmpeg.exe -ErrorAction Stop
    $ffprobeCommand = Get-Command ffprobe.exe -ErrorAction Stop
    $ffmpegPath = $ffmpegCommand.Source
    $ffprobePath = $ffprobeCommand.Source

    foreach ($toolPathName in @("ffmpegPath", "ffprobePath")) {
        $toolPath = Get-Variable -Name $toolPathName -ValueOnly
        $toolItem = Get-Item -LiteralPath $toolPath
        if ($toolItem.LinkType -eq "SymbolicLink" -and $toolItem.Target) {
            Set-Variable -Name $toolPathName -Value $toolItem.Target
        }
    }

    foreach ($toolPath in @($ffmpegPath, $ffprobePath)) {
        if (-not (Test-Path -LiteralPath $toolPath -PathType Leaf)) {
            throw "Nu am găsit executabilul media necesar: $toolPath"
        }
    }

    & $buildPython -m PyInstaller --noconfirm --clean --onefile --windowed `
        --name OrganizareMedia-Varianta08-v8.6.0 `
        --icon "assets\app.ico" `
        --add-data "assets\app.ico;assets" `
        --add-data "transcriere_whisper.py;." `
        --add-data "analiza_miscare.py;." `
        --add-data "analiza_referinte.py;." `
        --add-binary "$ffmpegPath;bin" `
        --add-binary "$ffprobePath;bin" `
        app_gui.py
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller a eșuat cu codul $LASTEXITCODE."
    }

    $compilerPath = (Get-Command ISCC.exe -ErrorAction SilentlyContinue).Source
    if (-not $compilerPath) {
        foreach ($candidate in @(
            "$env:LOCALAPPDATA\Programs\Inno Setup 7\ISCC.exe",
            "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
            "${env:ProgramFiles(x86)}\Inno Setup 7\ISCC.exe",
            "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
            "$env:ProgramFiles\Inno Setup 7\ISCC.exe",
            "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
        )) {
            if (Test-Path -LiteralPath $candidate -PathType Leaf) {
                $compilerPath = $candidate
                break
            }
        }
    }
    if (-not $compilerPath) {
        throw "Aplicația .exe a fost creată, dar lipsește Inno Setup. Instalează Inno Setup 7 și rulează din nou build.ps1 pentru a genera installer-ul."
    }

    & $compilerPath "installer.iss"
    if ($LASTEXITCODE -ne 0) {
        throw "Compilarea installer-ului Inno Setup a eșuat cu codul $LASTEXITCODE."
    }

    Write-Host "Build complet: dist\OrganizareMedia-Varianta08-v8.6.0.exe și dist\OrganizareMedia-Varianta08-v8.6.0-Setup.exe"
}
finally {
    Pop-Location
}
