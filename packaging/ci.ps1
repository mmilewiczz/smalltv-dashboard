# Budowanie i testy na Windows (GitHub Actions). Pełne wyjście trafia do ci-log.txt.
$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
$Log = Join-Path $PWD "ci-log.txt"
Set-Content -Path $Log -Value "CI $(Get-Date -Format s)" -Encoding utf8

function Say([string]$t) { Write-Host $t; Add-Content -Path $Log -Value $t -Encoding utf8 }

function Native([string]$name, [scriptblock]$block) {
    Say "`n=== $name ==="
    $global:LASTEXITCODE = 0
    $prev = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $out = & $block 2>&1 | ForEach-Object { "$_" }
    $code = $LASTEXITCODE
    $ErrorActionPreference = $prev
    foreach ($line in $out) { Say $line }
    if ($code -ne 0) { throw "$name - kod wyjścia $code" }
}

function SelfTest([string]$exe, [string]$report) {
    Say "`n=== Autotest: $exe ==="
    if (Test-Path $report) { Remove-Item $report }
    $p = Start-Process -FilePath $exe -ArgumentList "--selftest", "`"$report`"" -Wait -PassThru
    if (Test-Path $report) { Get-Content $report -Encoding UTF8 | ForEach-Object { Say $_ } } else { Say "(brak raportu)" }
    if ($p.ExitCode -ne 0) { throw "autotest $exe - kod $($p.ExitCode)" }
}

try {
    Native "Python" { python --version }
    Native "Zależności" {
        python -m pip install --upgrade pip --quiet --disable-pip-version-check
        python -m pip install -r requirements.txt "pyinstaller>=6.6" --quiet --disable-pip-version-check
    }
    $ver = (python -c "import smalltv; print(smalltv.__version__)").Trim()
    Say "Wersja: $ver"

    Native "Testy" { python tests/test_app.py }
    Native "Autotest ze źródeł" { python run.py --selftest selftest-src.txt }

    Native "PyInstaller" {
        python -m PyInstaller --noconfirm --clean --windowed --name SmallTVDashboard `
            --icon packaging/icon.ico `
            --add-data "smalltv/assets;smalltv/assets" `
            --hidden-import pystray._win32 `
            --collect-all winrt `
            --collect-data tzdata `
            --log-level WARN `
            run.py
    }
    $exe = Resolve-Path "dist\SmallTVDashboard\SmallTVDashboard.exe"
    $size = (Get-ChildItem dist\SmallTVDashboard -Recurse | Measure-Object Length -Sum).Sum / 1MB
    Say ("Rozmiar aplikacji: {0:N1} MB" -f $size)
    SelfTest $exe "$PWD\selftest-exe.txt"
    Native "Test działania aplikacji" { python tests/smoke_exe.py $exe ci-shots }
    Say "`n=== Zrzuty okna ustawień ==="
    foreach ($v in @(@("pl", "light", "ui"), @("pl", "dark", "dark"), @("en", "light", "en"), @("zh", "dark", "zh"))) {
        $p = Start-Process -FilePath $exe -ArgumentList "--screenshots", "`"$PWD\ci-shots`"", "--lang", $v[0], `
            "--theme", $v[1], "--prefix", $v[2] -Wait -PassThru
        Say "$($v[2]): kod $($p.ExitCode), plików: $((Get-ChildItem ci-shots -Filter "$($v[2])_*.png" -ErrorAction SilentlyContinue).Count)"
    }
    $p = Start-Process -FilePath $exe -ArgumentList "--demo", "`"$PWD\ci-shots\demo-zh`"", "--lang", "zh" -Wait -PassThru
    Say "demo zh (czcionka Windows): kod $($p.ExitCode)"

    Native "Paczka przenośna" {
        Compress-Archive -Path dist\SmallTVDashboard -DestinationPath "dist\SmallTV-Dashboard-portable-$ver.zip" -Force
    }

    $iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
    if (-not (Test-Path $iscc)) { Native "Instalacja Inno Setup" { choco install innosetup -y --no-progress } }
    Native "Instalator" { & $iscc "/Q" "/DAppVersion=$ver" packaging\installer.iss }
    $setup = Resolve-Path "dist\SmallTV-Dashboard-Setup-$ver.exe"

    Say "`n=== Test instalatora ==="
    $p = Start-Process -FilePath $setup -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/TASKS=autostart" -Wait -PassThru
    if ($p.ExitCode -ne 0) { throw "instalator - kod $($p.ExitCode)" }
    $installed = "$env:LOCALAPPDATA\Programs\SmallTV Dashboard\SmallTVDashboard.exe"
    if (-not (Test-Path $installed)) { throw "brak zainstalowanego pliku $installed" }
    $run = (Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run").SmallTVDashboard
    Say "Autostart po instalacji: $run"
    if (-not $run) { throw "instalator nie dodał autostartu" }
    SelfTest $installed "$PWD\selftest-installed.txt"
    $un = "$env:LOCALAPPDATA\Programs\SmallTV Dashboard\unins000.exe"
    Start-Process -FilePath $un -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART" -Wait | Out-Null
    Start-Sleep -Seconds 3
    $run = (Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run" -ErrorAction SilentlyContinue).SmallTVDashboard
    if ($run) { throw "deinstalator nie usunął autostartu" }
    Say "Instalacja i deinstalacja OK"

    Get-ChildItem dist -File | ForEach-Object { Say ("Plik: {0} ({1:N1} MB)" -f $_.Name, ($_.Length / 1MB)) }
    Say "`nWSZYSTKO OK"
}
catch {
    Say "`nBŁĄD: $_"
    Say "$($_.ScriptStackTrace)"
    exit 1
}
