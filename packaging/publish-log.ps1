# Publikuje log z CI na gałęzi "ci-logs" (łatwy podgląd bez logowania do GitHub Actions).
$ErrorActionPreference = "Continue"
$dir = Join-Path $env:RUNNER_TEMP "cilog"
Remove-Item $dir -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Path $dir | Out-Null
Get-ChildItem -Path . -File | Where-Object { $_.Name -like "ci-log.txt" -or $_.Name -like "selftest*.txt" } |
    Copy-Item -Destination $dir
if (Test-Path ci-shots) { Copy-Item ci-shots -Destination (Join-Path $dir "shots") -Recurse }
"sha=$env:GITHUB_SHA`nref=$env:GITHUB_REF`nrun=$env:GITHUB_SERVER_URL/$env:GITHUB_REPOSITORY/actions/runs/$env:GITHUB_RUN_ID`nstatus=$env:JOB_STATUS" |
    Out-File (Join-Path $dir "info.txt") -Encoding utf8
Set-Location $dir
git init -q
git checkout -q -b ci-logs
git config user.name "ci"
git config user.email "ci@users.noreply.github.com"
git add -A
git commit -q -m "CI $env:GITHUB_SHA"
git push -q -f "https://x-access-token:$env:GITHUB_TOKEN@github.com/$env:GITHUB_REPOSITORY.git" ci-logs
exit 0
