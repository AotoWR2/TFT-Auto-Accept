param(
    [ValidatePattern('^[0-9A-Fa-f]{40}$')][string]$SigningThumbprint,
    [string]$TimestampServer
)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if ($SigningThumbprint) {
    if ($TimestampServer -notmatch '^https?://') { throw 'Specify a timestamp server from your signing provider.' }
    $cert = Get-ChildItem Cert:\CurrentUser\My,Cert:\LocalMachine\My -CodeSigningCert |
        Where-Object { $_.Thumbprint -eq $SigningThumbprint -and $_.HasPrivateKey -and $_.NotAfter -gt (Get-Date) } |
        Select-Object -First 1
    if (!$cert) { throw 'Requested signing certificate with private key not available.' }
} else {
    Write-Warning 'Unsigned build. No Windows signing certificate selected.'
}
function Set-ReleaseSignature([string]$File) {
    if (!$SigningThumbprint) { return }
    $null = Set-AuthenticodeSignature -LiteralPath $File -Certificate $cert -HashAlgorithm SHA256 -TimestampServer $TimestampServer
    $signature = Get-AuthenticodeSignature -LiteralPath $File
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Thumbprint -ne $SigningThumbprint -or !$signature.TimeStamperCertificate) {
        throw 'Windows signing or timestamp verification failed.'
    }
}
$compiler = @("$env:LOCALAPPDATA/Programs/Inno Setup 6/ISCC.exe", "${env:ProgramFiles(x86)}/Inno Setup 6/ISCC.exe", (Get-Command ISCC.exe -ErrorAction SilentlyContinue).Source) | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
if (!$compiler) { throw 'Install Inno Setup 6 and retry.' }
if (!(Test-Path '.venv/Scripts/python.exe')) { if ($env:GITHUB_ACTIONS) { python -m venv .venv } else { py -3.12 -m venv .venv } }
& ./.venv/Scripts/python.exe -m pip install --only-binary=:all: --require-hashes -r requirements-build.lock -r requirements.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
& ./.venv/Scripts/python.exe -m unittest discover -s tests -v
if ($LASTEXITCODE) { throw 'Tests failed' }
& ./.venv/Scripts/python.exe -m PyInstaller --log-level WARN --noconfirm --windowed --version-file version_info.txt --collect-all winrt --onedir --icon queue.ico --add-data "queue.ico:." --name TFTQueue --distpath dist/v1.1 --workpath build/v1.1 app.py
if ($LASTEXITCODE) { throw 'Build failed' }
& ./.venv/Scripts/python.exe notices.py
if ($LASTEXITCODE) { throw "License collection failed" }
Copy-Item -LiteralPath START-HERE.txt -Destination dist/v1.1/TFTQueue -Force
Set-ReleaseSignature 'dist/v1.1/TFTQueue/TFTQueue.exe'
& ./.venv/Scripts/python.exe payload.py
if ($LASTEXITCODE) { throw 'Payload verification manifest failed' }
& $compiler /Q installer.iss
if ($LASTEXITCODE) { throw 'Installer compilation failed' }
Set-ReleaseSignature 'dist/TFTQueue-1.1-Setup-x64.exe'
Copy-Item -LiteralPath dist/TFTQueue-1.1-Setup-x64.exe -Destination dist/TFTQueue-Setup-x64.exe -Force
Compress-Archive -Path dist/v1.1/TFTQueue -DestinationPath dist/TFTQueue-1.1-portable-x64.zip -Force

foreach ($name in 'dist/v1.1/TFTQueue/TFTQueue.exe','dist/TFTQueue-Setup-x64.exe') {
    $metadata = (Get-Item -LiteralPath $name).VersionInfo
    if ($metadata.ProductName.TrimEnd() -cne 'TFT Queue' -or $metadata.ProductVersion.TrimEnd() -cne '1.1.0.0' -or
        $metadata.FileVersion.TrimEnd() -cne '1.1.0.0' -or $metadata.OriginalFilename.TrimEnd() -cne (Split-Path -Leaf $name)) {
        throw "Unexpected Windows version metadata in $name"
    }
}
& ./.venv/Scripts/python.exe payload.py --verify
if ($LASTEXITCODE) { throw 'Release content verification failed' }
$files = 'TFTQueue-Setup-x64.exe', 'TFTQueue-1.1-portable-x64.zip'
$files | ForEach-Object {
    $digest = (Get-FileHash -Algorithm SHA256 -LiteralPath "dist/$_").Hash.ToLowerInvariant()
    "$digest  $_"
} | Set-Content -Encoding ascii -LiteralPath dist/SHA256SUMS.txt
