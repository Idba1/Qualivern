#Requires -Version 7.0
# Project-local Windows x64 distribution. Changes neither PATH nor the global npm installation.
$ErrorActionPreference = 'Stop'
$version = '24.24.0'
$distribution = "node-v$version-win-x64"
$tools = Join-Path (Split-Path -Parent $PSScriptRoot) '.local/tools'
$target = Join-Path $tools $distribution

# Pinned from https://nodejs.org/dist/v24.24.0/SHASUMS256.txt
$zipHash = '97cde0e6f2bfc44422cdb37ea507ca06f257b8bd70852ee532d44684e46561fc'
$exeHash = '48d1892809ac34d21aed7b21b3fbf6d6a4273b34a6637215e02f2d8fcefcb38e'

if (-not $IsWindows -or [System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture -ne 'X64') {
    throw 'This bootstrap is for Windows x64 only.'
}

if (-not (Test-Path -LiteralPath $target)) {
    [void][System.IO.Directory]::CreateDirectory($tools)
    $archive = Join-Path $tools "$distribution.zip"
    if (-not (Test-Path -LiteralPath $archive)) {
        Invoke-WebRequest -Uri "https://nodejs.org/dist/v$version/$distribution.zip" -OutFile $archive
    }
    if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $zipHash) {
        throw 'Node archive failed SHA-256 verification. Inspect the cached download before retrying.'
    }
    [System.IO.Compression.ZipFile]::ExtractToDirectory($archive, $tools)
}

$node = Join-Path $target 'node.exe'
$npm = Join-Path $target 'npm.cmd'
if ((Get-FileHash -LiteralPath $node -Algorithm SHA256).Hash -ne $exeHash) {
    throw 'The local Node executable does not match the pinned release.'
}
if ((& $node --version) -ne "v$version" -or (& $npm --version) -ne '11.21.3') {
    throw 'Unexpected Node or npm version. Check the project tool directory.'
}
Write-Output "Node $version with npm 11.21.3 is ready in $target"
