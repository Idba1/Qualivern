#Requires -Version 7.0
[CmdletBinding(DefaultParameterSetName='Run')]
param(
    [Parameter(ParameterSetName='Check')][switch] $Check,
    [Parameter(ParameterSetName='Defence')][switch] $Defence
)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    # Select the checkout's toolchain without changing machine defaults.
    $arguments = if ($Check) { '--check' } elseif ($Defence) { '--defence' } else { '--run' }
    & {
        & ./scripts/use-tools.ps1 -Android:([bool]($env:QV_CHECKOUT_LAB -and $arguments -eq '--run'))
        & ./scripts/local-tls.ps1
        & python ./scripts/start_local.py $arguments
        if ($LASTEXITCODE -ne 0) { throw "Qualivern startup or verification failed ($LASTEXITCODE)." }
    }
} finally {
    Pop-Location
}
