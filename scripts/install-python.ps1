#Requires -Version 7.0
# Workspace-only CPython and API dependencies. Does not change PATH.
$ErrorActionPreference = 'Stop'
if (-not $IsWindows -or [System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture -ne 'X64') {
    throw 'This bootstrap and the wheel locks target Windows x64.'
}
$root = Split-Path -Parent $PSScriptRoot
$tools = Join-Path $root '.local/tools'
$api = Join-Path $root 'services/api'
$version = '3.14.11'
$package = Join-Path $tools "python.$version.nupkg"
$target = Join-Path $tools "python-$version"
$python = Join-Path $target 'tools/python.exe'
$venv = Join-Path $api '.venv'
$localPython = Join-Path $venv 'Scripts/python.exe'

# NuGet's catalog SHA-512, converted from Base64 to hexadecimal.
# https://api.nuget.org/v3/catalog0/data/2026.12.08.15.19.29/python.3.14.11.json
$packageHash = 'C2E960C7B0BEFB50D5B10687731D870ECDD690959FD0AE23613876312FE59A03D7D1C87FA6DE15152E585760A732AE732D0FD15236E9C2F654794A2805A4B739'
if (-not (Test-Path -LiteralPath $target)) {
    [void][System.IO.Directory]::CreateDirectory($tools)
    if (-not (Test-Path -LiteralPath $package)) {
        Invoke-WebRequest -Uri "https://api.nuget.org/v3-flatcontainer/python/$version/python.$version.nupkg" -OutFile $package
    }
    if ((Get-FileHash -LiteralPath $package -Algorithm SHA512).Hash -ne $packageHash) {
        throw 'Cached Python package failed SHA-512 verification.'
    }
    [System.IO.Compression.ZipFile]::ExtractToDirectory($package, $target)
}
if ((Get-FileHash -LiteralPath $python).Hash -ne 'FC50E7DA042C5AFDF66DE615DDEB8AEEA12BBFE098EDD81B82340DBD9D8D0DA6' -or
    (Get-FileHash -LiteralPath (Join-Path $target 'tools/python314.dll')).Hash -ne 'B197419FE856549A3615D2040DE386ACA089B8C4A76905079DD2FED2BAD528B4') {
    throw 'Local Python binaries do not match the pinned distribution.'
}
if (-not (Test-Path -LiteralPath $venv)) {
    & $python -I -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw 'API virtual environment creation failed.' }
}
& $localPython -I -c 'import sys, pathlib; sys.exit(sys.prefix == sys.base_prefix or not pathlib.Path(sys._base_executable).samefile(sys.argv[1]))' $python
if ($LASTEXITCODE -ne 0) { throw 'Expected a virtual environment based on workspace CPython 3.14.11.' }
& $localPython -I -m pip --isolated --disable-pip-version --no-cache-dir install --no-input --quiet --index-url https://pypi.org/simple --only-binary=:all: --require-hashes -r (Join-Path $api 'requirements-dev.lock')
if ($LASTEXITCODE -ne 0) { throw 'Installing locked API wheels failed.' }
& $localPython -I -m pip --isolated --disable-pip-version check
if ($LASTEXITCODE -ne 0) { throw 'API dependency check failed.' }
Write-Output "Python $version is ready in $venv"
