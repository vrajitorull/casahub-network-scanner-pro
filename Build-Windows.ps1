$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
# Requires Python 3.12 and Go 1.24+ on the build PC only.
New-Item -ItemType Directory -Force build,build/wheels,deliver | Out-Null
if (!(Test-Path build/python.zip)) {
  Invoke-WebRequest 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip' -OutFile build/python.zip
}
python -m pip download --only-binary=:all: --platform win_amd64 --python-version 312 --implementation cp --abi cp312 --dest build/wheels PySide6-Essentials==6.8.3 psutil==7.0.0
if ($LASTEXITCODE) { throw 'Dependency download failed' }
New-Item -ItemType Directory -Force build/tools | Out-Null
$env:GOBIN = (Resolve-Path build/tools).Path
go install github.com/akavel/rsrc@v0.10.2
if ($LASTEXITCODE) { throw 'Resource compiler setup failed' }
# The native compiler produces distinct setup and portable targets, each with an icon.
python build_native.py launcher
if ($LASTEXITCODE) { throw 'Launcher build failed' }
python build_payload.py
if ($LASTEXITCODE) { throw 'Packaging failed' }
python build_native.py setup
if ($LASTEXITCODE) { throw 'Setup or portable build failed' }
Get-FileHash deliver/*.exe -Algorithm SHA256
