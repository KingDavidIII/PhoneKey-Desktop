[CmdletBinding()]
param(
    [switch]$SkipBuild,
    [switch]$NoLaunch
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $Root

$Bundle = Join-Path $Root "dist\PhoneKey"
$SourceExecutable = Join-Path $Bundle "PhoneKey.exe"
$SourceRuntimeDirectory = Join-Path $Bundle "_internal"

if (-not $SkipBuild) {
    & (Join-Path $PSScriptRoot "build.ps1")
}

if (-not (Test-Path -LiteralPath $SourceExecutable -PathType Leaf)) {
    throw ("The PhoneKey executable was not found at '{0}'." -f $SourceExecutable)
}

if (-not (Test-Path -LiteralPath $SourceRuntimeDirectory -PathType Container)) {
    throw ("The PhoneKey runtime directory was not found at '{0}'." -f $SourceRuntimeDirectory)
}

$ProgramsDirectory = Join-Path $env:LOCALAPPDATA "Programs"
$InstallDirectory = Join-Path $ProgramsDirectory "PhoneKey"
$TransactionId = [Guid]::NewGuid().ToString("N")
$StagingDirectory = Join-Path $ProgramsDirectory ("PhoneKey.installing.{0}" -f $TransactionId)
$BackupDirectory = Join-Path $ProgramsDirectory ("PhoneKey.backup.{0}" -f $TransactionId)
$InstalledExecutable = Join-Path $InstallDirectory "PhoneKey.exe"
$StartMenuDirectory = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\PhoneKey"
$DesktopDirectory = [Environment]::GetFolderPath("Desktop")

New-Item -ItemType Directory -Path $ProgramsDirectory -Force | Out-Null

Get-Process -Name "PhoneKey" -ErrorAction SilentlyContinue |
    Stop-Process -Force -ErrorAction SilentlyContinue

New-Item -ItemType Directory -Path $StagingDirectory -Force | Out-Null

try {
    Copy-Item `
        -Path (Join-Path $Bundle "*") `
        -Destination $StagingDirectory `
        -Recurse `
        -Force

    $StagedExecutable = Join-Path $StagingDirectory "PhoneKey.exe"
    $StagedRuntimeDirectory = Join-Path $StagingDirectory "_internal"

    if (-not (Test-Path -LiteralPath $StagedExecutable -PathType Leaf)) {
        throw "The staged installation does not contain PhoneKey.exe."
    }

    if (-not (Test-Path -LiteralPath $StagedRuntimeDirectory -PathType Container)) {
        throw "The staged installation does not contain the bundled runtime."
    }

    if (Test-Path -LiteralPath $InstallDirectory) {
        Move-Item -LiteralPath $InstallDirectory -Destination $BackupDirectory
    }

    Move-Item -LiteralPath $StagingDirectory -Destination $InstallDirectory

    if (-not (Test-Path -LiteralPath $InstalledExecutable -PathType Leaf)) {
        throw "PhoneKey was copied, but the installed executable could not be verified."
    }

    Remove-Item -LiteralPath $BackupDirectory -Recurse -Force -ErrorAction SilentlyContinue
}
catch {
    Remove-Item -LiteralPath $StagingDirectory -Recurse -Force -ErrorAction SilentlyContinue

    if (
        -not (Test-Path -LiteralPath $InstallDirectory) -and
        (Test-Path -LiteralPath $BackupDirectory)
    ) {
        Move-Item -LiteralPath $BackupDirectory -Destination $InstallDirectory
    }

    throw
}

New-Item -ItemType Directory -Path $StartMenuDirectory -Force | Out-Null
$Shell = New-Object -ComObject "WScript.Shell"

$Shortcuts = @(
    [PSCustomObject]@{
        Path = Join-Path $StartMenuDirectory "PhoneKey.lnk"
        Description = "Use your phone as a wireless keyboard for this PC"
    },
    [PSCustomObject]@{
        Path = Join-Path $DesktopDirectory "PhoneKey.lnk"
        Description = "Use your phone as a wireless keyboard for this PC"
    }
)

foreach ($ShortcutDefinition in $Shortcuts) {
    $Shortcut = $Shell.CreateShortcut($ShortcutDefinition.Path)
    $Shortcut.TargetPath = $InstalledExecutable
    $Shortcut.WorkingDirectory = $InstallDirectory
    $Shortcut.IconLocation = ("{0},0" -f $InstalledExecutable)
    $Shortcut.Description = $ShortcutDefinition.Description
    $Shortcut.Save()
}

if (-not $NoLaunch) {
    Start-Process -FilePath $InstalledExecutable -WorkingDirectory $InstallDirectory
}

Write-Host ""
Write-Host "PhoneKey installed successfully." -ForegroundColor Green
Write-Host ("Installed executable: {0}" -f $InstalledExecutable) -ForegroundColor Cyan
