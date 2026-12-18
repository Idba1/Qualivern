#Requires -Version 7.0
# Run from PowerShell on Windows. Environment changes last only for this process.
param(
    [switch] $Android,
    [string] $JdkHome = $env:JAVA_HOME,
    [string] $SdkHome = $env:ANDROID_HOME
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$local = Join-Path $root '.local'
$node = Join-Path $local 'tools/node-v24.24.0-win-x64'
$venv = Join-Path $root 'services/api/.venv'
$pg = Join-Path $local 'tools/postgresql-18.7/bin'
$bins = @($node, "$venv/Scripts", $pg)

foreach ($exe in "$node/node.exe","$node/npm.cmd","$venv/Scripts/python.exe","$pg/psql.exe") {
    if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) {
        throw "Missing $exe. Run the three install scripts in docs/setup/local-development.md."
    }
}
if ($Android) {
    $paths = Join-Path $local 'android/paths.json'
    if (Test-Path -LiteralPath $paths) {
        $config = Get-Content -Raw -LiteralPath $paths | ConvertFrom-Json
        if (-not $PSBoundParameters.ContainsKey('JdkHome')) { $JdkHome = $config.jdk }
        if (-not $PSBoundParameters.ContainsKey('SdkHome')) { $SdkHome = $config.sdk }
    }
    foreach ($file in "$JdkHome/bin/javac.exe","$SdkHome/platforms/android-36/android.jar",
                      "$SdkHome/build-tools/36.0.0/aapt2.exe","$SdkHome/platform-tools/adb.exe") {
        if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
            throw 'Supply -JdkHome and -SdkHome pointing to JDK 17 and Android SDK 36 with build tools 36.0.0.'
        }
    }
    if ((& "$JdkHome/bin/javac.exe" -version) -notmatch '^javac 17\.') { throw 'JDK 17 is required.' }
    $env:JAVA_HOME = (Resolve-Path -LiteralPath $JdkHome).ProviderPath
    $env:ANDROID_HOME = (Resolve-Path -LiteralPath $SdkHome).ProviderPath
    $env:ANDROID_USER_HOME = Join-Path $local 'android/user'
    $env:GRADLE_USER_HOME = Join-Path $local 'android/gradle-home'
    $bins += "$env:JAVA_HOME/bin"
}
$env:VIRTUAL_ENV = $venv
$env:npm_config_cache = Join-Path $local 'npm-cache'
$env:Path = (($bins + ($env:Path -split ';')) | Select-Object -Unique) -join ';'
Write-Output 'Qualivern tools selected for this PowerShell process.'
