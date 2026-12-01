# Budowanie i testy na Windows (GitHub Actions). Log trafia do ci-log.txt.
$ErrorActionPreference = "Stop"
Start-Transcript -Path ci-log.txt -Force | Out-Null

function Run([string]$name, [scriptblock]$block) {
    Write-Host "`n=== $name ==="
    $global:LASTEXITCODE = 0
    & $block
    if ($LASTEXITCODE -ne 0) { throw "$name - kod wyjścia $LASTEXITCODE" }
}

function SelfTest([string]$exe, [string]$report) {
    if (Test-Path $report) { Remove-Item $report }
    $p = Start-Process -FilePath $exe -ArgumentList "--selftest", "`"$report`"" -Wait -PassThru
    if (Test-Path $report) { Get-Content $report -Encoding UTF8 | Write-Host } else { Write-Host "(brak raportu)" }
    if ($p.ExitCode -ne 0) { throw "selftest $exe - kod $($p.ExitCode)" }
}

try {
    Run "Python" { python --version }
    Run "Zależności" {
        python -m pip install --upgrade pip --quiet
        python -m pip install -r requirements.txt "pyinstaller>=6.6" --quiet
    }
    $ver = (python -c "import smalltv; print(smalltv.__version__)").Trim()
    Write-Host "Wersja: $ver"

    Run "Testy" { python tests/test_app.py }
    Run "Autotest ze źródeł" {
        python run.py --selftest selftest-src.txt
        $c = $LASTEXITCODE
        Get-Content selftest-src.txt -Encoding UTF8 | Write-Host
        $global:LASTEXITCODE = $c
    }

    Run "PyInstaller" {
        python -m PyInstaller --noconfirm --clean --windowed --name SmallTVDashboard `
            --icon packaging/icon.ico `
            --add-data "smalltv/assets;smalltv/assets" `
            --hidden-import pystray._win32 `
            --collect-all winrt `
            --collect-data tzdata `
            run.py
    }
    $exe = "dist\SmallTVDashboard\SmallTVDashboard.exe"
    Write-Host "Rozmiar: $([math]::Round((Get-ChildItem dist\SmallTVDashboard -Recurse | Measure-Object Length -Sum).Sum / 1MB, 1)) MB"
    SelfTest (Resolve-Path $exe) "$PWD\selftest-exe.txt"

    Run "Paczka przenośna" {
        Compress-Archive -Path dist\SmallTVDashboard -DestinationPath "dist\SmallTV-Dashboard-portable-$ver.zip" -Force
    }

    $iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
    if (-not (Test-Path $iscc)) {
        Run "Instalacja Inno Setup" { choco install innosetup -y --no-progress | Out-Null }
    }
    Run "Instalator" { & $iscc "/DAppVersion=$ver" packaging\installer.iss }
    $setup = "dist\SmallTV-Dashboard-Setup-$ver.exe"

    Run "Test instalatora" {
        $p = Start-Process -FilePath (Resolve-Path $setup) -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/TASKS=autostart" -Wait -PassThru
        if ($p.ExitCode -ne 0) { throw "instalator - kod $($p.ExitCode)" }
        $installed = "$env:LOCALAPPDATA\Programs\SmallTV Dashboard\SmallTVDashboard.exe"
        if (-not (Test-Path $installed)) { throw "brak zainstalowanego pliku $installed" }
        $run = (Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run").SmallTVDashboard
        Write-Host "Autostart: $run"
        if (-not $run) { throw "instalator nie dodał autostartu" }
        SelfTest $installed "$PWD\selftest-installed.txt"
        $un = "$env:LOCALAPPDATA\Programs\SmallTV Dashboard\unins000.exe"
        $p = Start-Process -FilePath $un -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART" -Wait -PassThru
        Start-Sleep -Seconds 3
        $run = (Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run" -ErrorAction SilentlyContinue).SmallTVDashboard
        if ($run) { throw "deinstalator nie usunął autostartu" }
        Write-Host "Instalacja i deinstalacja OK"
        $global:LASTEXITCODE = 0
    }
    Get-ChildItem dist -File | ForEach-Object { Write-Host "Plik: $($_.Name) ($([math]::Round($_.Length / 1MB, 1)) MB)" }
    Write-Host "`nWSZYSTKO OK"
}
catch {
    Write-Host "`nBŁĄD: $_"
    Write-Host $_.ScriptStackTrace
    Stop-Transcript | Out-Null
    exit 1
}
Stop-Transcript | Out-Null
