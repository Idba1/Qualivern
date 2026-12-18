#Requires -Version 7.0
# Portable binaries only. No installer, registered service, pgAdmin or global PATH changes.
$ErrorActionPreference = 'Stop'
if (-not $IsWindows -or [System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture -ne 'X64') {
    throw 'This bootstrap requires Windows x64.'
}

$tools = Join-Path (Split-Path -Parent $PSScriptRoot) '.local/tools'
$target = Join-Path $tools 'postgresql-18.7'
$file = 'postgresql-18.7-1-windows-x64-binaries.zip'
$archive = Join-Path $tools $file
# Published by EDB at the download URL with .sha256 appended.
$sha256 = 'ead0bbc27fb678fa24dcf86b738981323042abd073c744103bf7f3aed23f9a33'

if (-not (Test-Path -LiteralPath $target)) {
    [void][IO.Directory]::CreateDirectory($tools)
    if (-not (Test-Path -LiteralPath $archive)) {
        Invoke-WebRequest "https://get.enterprisedb.com/postgresql/$file" -OutFile $archive
    }
    if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $sha256) {
        throw 'PostgreSQL archive failed SHA-256 verification. Inspect the cached download.'
    }
    [void](New-Item -ItemType Directory -Path $target)
    tar.exe -xf $archive -C $target --strip-components=1 pgsql/bin pgsql/lib pgsql/share pgsql/server_license.txt pgsql/commandlinetools_3rd_party_licenses.txt
    if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL extraction failed. Check the local tools directory.' }
}

foreach ($program in 'postgres','initdb','pg_ctl','psql','pg_dump','pg_restore') {
    $version = & (Join-Path $target "bin/$program.exe") --version
    if ($LASTEXITCODE -ne 0 -or $version -notmatch 'PostgreSQL\) 18\.7$') {
        throw "Unexpected $program version. Inspect the local PostgreSQL tools."
    }
}
Write-Output 'Project-local PostgreSQL 18.7 binaries verified.'
