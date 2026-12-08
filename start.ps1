[CmdletBinding()]
param(
    [string]$PackageDirectory,
    [string]$ConfigDirectory
)

& (Join-Path $PSScriptRoot 'desktop/start.ps1') @PSBoundParameters
