$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$compiler = @("$env:LOCALAPPDATA/Programs/Inno Setup 6/ISCC.exe", "${env:ProgramFiles(x86)}/Inno Setup 6/ISCC.exe", (Get-Command ISCC.exe -ErrorAction SilentlyContinue).Source) | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
if (!$compiler) { throw 'Install Inno Setup 6 and retry.' }
if (!(Test-Path '.venv/Scripts/python.exe')) { if ($env:GITHUB_ACTIONS) { python -m venv .venv } else { py -3.12 -m venv .venv } }
& ./.venv/Scripts/python.exe -m pip install --only-binary=:all: --require-hashes -r requirements-build.lock -r requirements.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
& ./.venv/Scripts/python.exe -m unittest discover -s tests -v
if ($LASTEXITCODE) { throw 'Tests failed' }
& ./.venv/Scripts/python.exe -m PyInstaller --log-level WARN --noconfirm --windowed --version-file version_info.txt --collect-all winrt --onedir --icon queue.ico --add-data "queue.ico:." --name TFTQueue --distpath dist/v1.0 --workpath build/v1.0 app.py
if ($LASTEXITCODE) { throw 'Build failed' }
& ./.venv/Scripts/python.exe notices.py
if ($LASTEXITCODE) { throw "License collection failed" }
Copy-Item -LiteralPath START-HERE.txt -Destination dist/v1.0/TFTQueue -Force
& $compiler /Q installer.iss
if ($LASTEXITCODE) { throw 'Installer compilation failed' }
Copy-Item -LiteralPath dist/TFTQueue-1.0-Setup-x64.exe -Destination dist/TFTQueue-Setup-x64.exe -Force
Compress-Archive -Path dist/v1.0/TFTQueue -DestinationPath dist/TFTQueue-1.0-portable-x64.zip -Force

$files = 'TFTQueue-Setup-x64.exe', 'TFTQueue-1.0-portable-x64.zip'
$files | ForEach-Object {
    $digest = (Get-FileHash -Algorithm SHA256 -LiteralPath "dist/$_").Hash.ToLowerInvariant()
    "$digest  $_"
} | Set-Content -Encoding ascii -LiteralPath dist/SHA256SUMS.txt
