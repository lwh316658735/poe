[CmdletBinding()]
param(
    [string]$Generator,
    [string]$BuildDirectory,
    [string]$OutputDirectory = (Join-Path $PSScriptRoot 'release'),
    [string[]]$CMakeOptions = @(),
    [string]$ToolchainDirectory = (Join-Path ([IO.Path]::GetTempPath()) 'poe-desktop-toolchain'),
    [switch]$SkipTests
)

$ErrorActionPreference = 'Stop'

function Invoke-NativeCommand([string]$Executable, [string[]]$Arguments) {
    # Windows PowerShell wraps redirected stderr as errors even when the tool exits successfully.
    $ErrorActionPreference = 'Continue'
    $previousEncoding = [Console]::OutputEncoding
    try {
        [Console]::OutputEncoding = [Text.Encoding]::UTF8
        & $Executable @Arguments 2>&1 | ForEach-Object {
            if ($_ -is [Management.Automation.ErrorRecord] -and
                $_.FullyQualifiedErrorId -notin @('NativeCommandError', 'NativeCommandErrorMessage')) {
                throw $_
            }
            [string]$_
        }
        if ($LASTEXITCODE -ne 0) { throw "$Executable 执行失败（退出码 $LASTEXITCODE）。" }
    }
    finally {
        [Console]::OutputEncoding = $previousEncoding
    }
}

function Test-Administrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    try {
        $principal = [Security.Principal.WindowsPrincipal]::new($identity)
        $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    }
    finally {
        $identity.Dispose()
    }
}

function Invoke-AdministratorBuild([string]$ScriptPath, [hashtable]$Arguments, [string]$Directory) {
    $logPath = Join-Path ([IO.Path]::GetTempPath()) "poe-desktop-build-$([guid]::NewGuid()).log"
    # Encode data separately so arrays and paths survive relaunch in both Windows PowerShell and PowerShell 7.
    $request = @{ script = $ScriptPath; directory = $Directory; parameters = $Arguments; log = $logPath } |
        ConvertTo-Json -Compress -Depth 4
    $requestData = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($request))
    $command = @'
$ErrorActionPreference = 'Stop'
$request = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('__REQUEST__')) | ConvertFrom-Json
$parameters = @{}
foreach ($entry in $request.parameters.PSObject.Properties) {
    $parameters[$entry.Name] = $entry.Value
}
$log = [IO.StreamWriter]::new($request.log)
try {
    Set-Location -LiteralPath $request.directory
    & $request.script @parameters *>&1 | ForEach-Object {
        $log.WriteLine([string]$_)
        $_
    } | Out-Default
}
catch {
    $log.WriteLine($_.Exception.Message)
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
finally {
    $log.Dispose()
}
'@
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($command.Replace('__REQUEST__', $requestData)))
    $shellName = if ($PSVersionTable.PSEdition -eq 'Core') { 'pwsh.exe' } else { 'powershell.exe' }
    try {
        $process = Start-Process -FilePath (Join-Path $PSHOME $shellName) -Verb RunAs `
            -ArgumentList @('-NoProfile', '-EncodedCommand', $encoded) -WorkingDirectory $Directory -PassThru -Wait
    }
    catch {
        throw "无法启动管理员构建。$($_.Exception.Message)"
    }
    if ($process.ExitCode -eq 0) { return }

    if (Test-Path -LiteralPath $logPath -PathType Leaf) {
        Get-Content -LiteralPath $logPath -Encoding UTF8 -Tail 40 | Write-Host
        throw "管理员构建失败（退出码 $($process.ExitCode)）。完整日志：$logPath"
    }
    throw "管理员构建失败（退出码 $($process.ExitCode)）。请在管理员 PowerShell 中重新运行构建命令以查看错误。"
}

function Find-Tool([string]$Name, [string[]]$Candidates) {
    foreach ($candidate in $Candidates) {
        if (Test-Path -LiteralPath $candidate -PathType Leaf) { return $candidate }
    }

    (Get-Command $Name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1).Source
}

function Find-VisualStudio2022 {
    $candidates = @()
    if (${env:ProgramFiles(x86)}) {
        $candidates = @(Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe')
    }
    $vswhere = Find-Tool 'vswhere.exe' $candidates
    if ($vswhere) {
        & $vswhere -latest -products '*' -version '[17.0,18.0)' `
            -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    }
}

function Get-NinjaOptions([string]$ToolchainRoot) {
    $ninja = Find-Tool 'ninja.exe' @((Join-Path $ToolchainRoot 'build/bin/ninja.exe'))
    if (-not $ninja) { throw '找不到 Ninja。请安装 Visual Studio 2022 的 C++ 构建工具，或在 PATH 中提供 Ninja。' }

    "-DCMAKE_MAKE_PROGRAM:FILEPATH=$($ninja.Replace('\', '/'))"
    if (Find-Tool 'cl.exe') { return }

    $llvmFolders = Get-ChildItem -LiteralPath $ToolchainRoot -Directory -Filter 'llvm-mingw-*-x86_64' -ErrorAction SilentlyContinue |
        Sort-Object Name -Descending
    foreach ($folder in $llvmFolders) {
        $compiler = Join-Path $folder.FullName 'bin/clang++.exe'
        $resourceCompiler = Join-Path $folder.FullName 'bin/x86_64-w64-mingw32-windres.exe'
        if ((Test-Path -LiteralPath $compiler -PathType Leaf) -and
            (Test-Path -LiteralPath $resourceCompiler -PathType Leaf)) {
            "-DCMAKE_CXX_COMPILER:FILEPATH=$($compiler.Replace('\', '/'))"
            "-DCMAKE_RC_COMPILER:FILEPATH=$($resourceCompiler.Replace('\', '/'))"
            return
        }
    }
}

function Build-WebAssets([string]$Npm, [string]$Node, [string]$WebDirectory) {
    $previousPath = $env:Path
    Push-Location -LiteralPath $WebDirectory
    try {
        $env:Path = "$(Split-Path -Parent $Node);$previousPath"
        Invoke-NativeCommand $Npm @('ci', '--no-fund')
        Invoke-NativeCommand $Npm @('run', 'build')
    }
    finally {
        $env:Path = $previousPath
        Pop-Location
    }
}

function Update-DesktopBundle([string]$Bundle, [string]$StagedBundle, [string]$Backup) {
    # Keep the executable absent while replacing the DLL and Web assets.
    $entries = @(Get-ChildItem -LiteralPath $StagedBundle -Force | Sort-Object { $_.Name -ne 'PoeDesktop.exe' })
    $installed = [Collections.Generic.List[string]]::new()
    try {
        foreach ($entry in $entries) {
            $destination = Join-Path $Bundle $entry.Name
            if (Test-Path -LiteralPath $destination) {
                Move-Item -LiteralPath $destination -Destination $Backup
            }
        }
        [Array]::Reverse($entries)
        foreach ($entry in $entries) {
            Move-Item -LiteralPath $entry.FullName -Destination $Bundle
            $installed.Add($entry.Name)
        }
    }
    catch {
        $publishError = $_
        try {
            foreach ($name in $installed) {
                Move-Item -LiteralPath (Join-Path $Bundle $name) -Destination $StagedBundle
            }
            $previous = Get-ChildItem -LiteralPath $Backup -Force | Sort-Object { $_.Name -eq 'PoeDesktop.exe' }
            foreach ($entry in $previous) {
                Move-Item -LiteralPath $entry.FullName -Destination $Bundle
            }
        }
        catch {
            throw "发布失败：$($publishError.Exception.Message)。恢复上一版时出错：$($_.Exception.Message)。备份目录：$Backup"
        }
        throw $publishError
    }
}

function Publish-DesktopBundle([string]$Bundle, [string]$CMake, [string]$Build, [string]$Node, [string]$Web) {
    $null = [IO.Directory]::CreateDirectory($Bundle)
    $lockPath = Join-Path $Bundle '.publish.lock'
    $work = Join-Path $Bundle ".publish-$([guid]::NewGuid())"
    $stage = Join-Path $work 'package'
    $backup = Join-Path $work 'backup'
    $published = $false
    $lock = [IO.FileStream]::new($lockPath, [IO.FileMode]::CreateNew, [IO.FileAccess]::ReadWrite,
        [IO.FileShare]::None, 4096, [IO.FileOptions]::DeleteOnClose)
    try {
        $null = [IO.Directory]::CreateDirectory($backup)
        Invoke-NativeCommand $CMake @('--install', $Build, '--config', 'Release', '--prefix', $stage)
        Invoke-NativeCommand $Node @((Join-Path $Web 'scripts/licenses.mjs'), (Join-Path $stage 'licenses'))
        Update-DesktopBundle $Bundle $stage $backup
        $published = $true
    }
    finally {
        try {
            $remainingBackup = if (Test-Path -LiteralPath $backup -PathType Container) {
                Get-ChildItem -LiteralPath $backup -Force | Select-Object -First 1
            }
            if (($published -or -not $remainingBackup) -and (Test-Path -LiteralPath $work -PathType Container)) {
                Remove-Item -LiteralPath $work -Recurse -Force
            }
        }
        finally {
            $lock.Dispose()
        }
    }
}

$resolvePath = $ExecutionContext.SessionState.Path
$output = $resolvePath.GetUnresolvedProviderPathFromPSPath($OutputDirectory)
$bundle = Join-Path $output 'PoeDesktop-win-x64'
if (-not (Test-Administrator)) {
    $forwarded = @{
        Generator = $Generator
        OutputDirectory = $output
        CMakeOptions = $CMakeOptions
        ToolchainDirectory = $resolvePath.GetUnresolvedProviderPathFromPSPath($ToolchainDirectory)
        SkipTests = $SkipTests.IsPresent
    }
    if ($BuildDirectory) { $forwarded.BuildDirectory = $resolvePath.GetUnresolvedProviderPathFromPSPath($BuildDirectory) }
    Write-Host '构建需要管理员权限，请确认 Windows 的 UAC 提示。'
    Invoke-AdministratorBuild $PSCommandPath $forwarded ($resolvePath.GetUnresolvedProviderPathFromPSPath('.'))
    Write-Output "构建完成，产物位于 $bundle"
    return
}

$toolchain = $resolvePath.GetUnresolvedProviderPathFromPSPath($ToolchainDirectory)
$nodeFolders = Get-ChildItem -LiteralPath $toolchain -Directory -Filter 'node-*-win-x64' -ErrorAction SilentlyContinue |
    Sort-Object Name -Descending
$npm = Find-Tool 'npm.cmd' @($nodeFolders | ForEach-Object { Join-Path $_.FullName 'npm.cmd' })
if (-not $npm) { throw '找不到 npm.cmd。请安装 Node.js 24，或使用 -ToolchainDirectory 指定已有工具缓存。' }
$node = Find-Tool 'node.exe' @((Join-Path (Split-Path -Parent $npm) 'node.exe'))
if (-not $node) { throw '找不到 node.exe。请检查 Node.js 安装。' }
$cmake = Find-Tool 'cmake.exe' @((Join-Path $toolchain 'build/cmake/data/bin/cmake.exe'))
if (-not $cmake) { throw '找不到 CMake。请安装 CMake 并将其加入 PATH，或使用 -ToolchainDirectory 指定已有工具缓存。' }

if (-not $Generator) {
    $Generator = if (Find-VisualStudio2022) { 'Visual Studio 17 2022' } else { 'Ninja' }
}
if (-not $BuildDirectory) {
    $generatorDirectory = $Generator.ToLowerInvariant() -replace '[^a-z0-9]+', '-'
    $BuildDirectory = Join-Path $PSScriptRoot "build/$generatorDirectory"
}
$build = $resolvePath.GetUnresolvedProviderPathFromPSPath($BuildDirectory)
$web = Join-Path $PSScriptRoot 'web'

$configure = @('-S', $PSScriptRoot, '-B', $build, '-G', $Generator, '-DCMAKE_BUILD_TYPE=Release', '-DPOE_BUILD_DESKTOP=ON')
if ($Generator.StartsWith('Visual Studio')) { $configure += @('-A', 'x64') }
if ($Generator -eq 'Ninja') { $configure += @(Get-NinjaOptions $toolchain) }
$webViewSdk = Join-Path $toolchain 'webview2-sdk'
if (Test-Path -LiteralPath (Join-Path $webViewSdk 'build/native/include/WebView2.h') -PathType Leaf) {
    $configure += "-DPOE_WEBVIEW2_SDK:PATH=$($webViewSdk.Replace('\', '/'))"
}
$configure += if ($SkipTests) { '-DBUILD_TESTING=OFF' } else { '-DBUILD_TESTING=ON' }

Write-Host "构建 PoeDesktop x64（$Generator）"
Build-WebAssets $npm $node $web
Invoke-NativeCommand $cmake ($configure + $CMakeOptions)
Invoke-NativeCommand $cmake @('--build', $build, '--config', 'Release', '--parallel')
if (-not $SkipTests) {
    $ctest = Join-Path (Split-Path -Parent $cmake) 'ctest.exe'
    Invoke-NativeCommand $ctest @('--test-dir', $build, '-C', 'Release', '--output-on-failure')
}

Publish-DesktopBundle $bundle $cmake $build $node $web
Write-Output "便携目录：$bundle"
Write-Output "启动文件：$(Join-Path $bundle 'PoeDesktop.exe')"
