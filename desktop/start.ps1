[CmdletBinding()]
param(
    [string]$PackageDirectory,
    [string]$ConfigDirectory = (Join-Path $PSScriptRoot 'configs')
)

$ErrorActionPreference = 'Stop'

function Test-DesktopPackage([string]$Directory) {
    foreach ($file in @('PoeDesktop.exe', 'WebView2Loader.dll', 'web/index.html')) {
        if (-not (Test-Path -LiteralPath (Join-Path $Directory $file) -PathType Leaf)) { return $false }
    }
    return $true
}

function Find-DesktopBuild([string]$BuildRoot) {
    $candidates = foreach ($build in Get-ChildItem -LiteralPath $BuildRoot -Directory -ErrorAction SilentlyContinue) {
        $hostDirectory = Join-Path $build.FullName 'native/host'
        foreach ($directory in @($hostDirectory, (Join-Path $hostDirectory 'Release'))) {
            if (Test-DesktopPackage $directory) {
                Get-Item -LiteralPath (Join-Path $directory 'PoeDesktop.exe')
            }
        }
    }
    $latest = $candidates | Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 1
    if ($latest) { return $latest.DirectoryName }
}

if ($PackageDirectory) {
    $package = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($PackageDirectory)
    if (-not (Test-DesktopPackage $package)) { throw "指定目录缺少桌面版运行文件。$package" }
}
else {
    $release = Join-Path $PSScriptRoot 'release'
    $latest = Get-ChildItem -LiteralPath $release -Directory -Filter 'PoeDesktop-win-x64-*' -ErrorAction SilentlyContinue |
        Sort-Object Name -Descending |
        Where-Object { Test-DesktopPackage $_.FullName } |
        Select-Object -First 1
    $package = if ($latest) { $latest.FullName } else { Find-DesktopBuild (Join-Path $PSScriptRoot 'build') }
    if (-not $package) { throw '发布目录和构建目录中均缺少可启动的桌面版。请运行 .\desktop\build.ps1 -SkipTests，或用 -PackageDirectory 指定已解压的便携包。' }
}

$config = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ConfigDirectory)
# Start-Process 将参数拼接为 Windows 命令行，结束引号前的反斜杠需要转义。
$configArgument = '"' + ($config -replace '(\\+)$', '$1$1') + '"'
Start-Process -FilePath (Join-Path $package 'PoeDesktop.exe') -Verb RunAs -WorkingDirectory $package `
    -ArgumentList @('--config-dir', $configArgument)
