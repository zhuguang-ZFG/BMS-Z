# Install the two external runtimes required by scripts/local-gates.ps1.
# The CI workflow pins the same Playwright browser and whiteboard-engine commit.
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$pin = '696a7243c0e6ffb6827676e539c2ca5ebae2bf6b'
$engineUrl = 'https://github.com/geeklee/srt-whiteboard-animation.git'
$engine = Join-Path $root 'tmp/srt-whiteboard-animation'

$py = $null
foreach ($candidate in @('python', 'python3', 'py')) {
    try {
        $resolved = & $candidate -c 'import sys; print(sys.executable)' 2>$null
        if ($LASTEXITCODE -eq 0 -and $resolved) {
            $py = ($resolved | Select-Object -Last 1).Trim()
            break
        }
    } catch { }
}
if (-not $py) {
    throw 'python/python3/py is required'
}

& $py -c 'import playwright' 2>$null
if ($LASTEXITCODE -ne 0) {
    throw "Playwright is not installed. Run: $py -m pip install -r analog/analog-book/requirements.txt"
}
& $py -m playwright install chromium
if ($LASTEXITCODE -ne 0) { throw 'Playwright Chromium installation failed' }

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw 'git is required to fetch the pinned whiteboard engine'
}
New-Item -ItemType Directory -Force -Path (Join-Path $root 'tmp') | Out-Null
if (-not (Test-Path (Join-Path $engine '.git'))) {
    & git init $engine
    if ($LASTEXITCODE -ne 0) { throw 'git init failed' }
}
$current = & git -C $engine rev-parse HEAD 2>$null
if ($current -ne $pin) {
    & git -C $engine fetch --depth=1 $engineUrl $pin
    if ($LASTEXITCODE -ne 0) { throw 'whiteboard engine fetch failed' }
    & git -C $engine checkout --detach FETCH_HEAD
    if ($LASTEXITCODE -ne 0) { throw 'whiteboard engine checkout failed' }
}
$current = (& git -C $engine rev-parse HEAD).Trim()
if ($current -ne $pin) { throw "whiteboard engine is $current, expected $pin" }
Write-Host "local gate dependencies ready: Playwright Chromium + $pin"
