param(
    [switch]$SkipTests,
    [switch]$SkipApplicationBuild
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $Root

$EnvironmentPython = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $EnvironmentPython -PathType Leaf)) {
    & (Join-Path $PSScriptRoot "setup.ps1")
}

. (Join-Path $PSScriptRoot "resolve-python.ps1")
$Python = Resolve-PhoneKeyPython
$Version = (& $Python -c "from app import __version__; print(__version__)").Trim()

if (-not $SkipApplicationBuild) {
    if ($SkipTests) {
        & "$PSScriptRoot\build.ps1" -SkipTests
    }
    else {
        & "$PSScriptRoot\build.ps1"
    }
}

$Bundle = Join-Path $Root "dist\PhoneKey"
$Executable = Join-Path $Bundle "PhoneKey.exe"
if (-not (Test-Path $Executable)) {
    throw "The application bundle is missing. Build PhoneKey before creating a release."
}

$InnoCandidates = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
)
$InnoCommand = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if ($InnoCommand) {
    $InnoCandidates += $InnoCommand.Source
}
$ISCC = $InnoCandidates | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if (-not $ISCC) {
    throw "Inno Setup 6 was not found. Install it on a development computer, or use the included GitHub Actions workflow."
}

$ReleaseDir = Join-Path $Root "release"
New-Item -ItemType Directory -Force -Path $ReleaseDir | Out-Null
Remove-Item -Recurse -Force (Join-Path $ReleaseDir "*") -ErrorAction SilentlyContinue

& $ISCC "/DMyAppVersion=$Version" (Join-Path $Root "installer\PhoneKey.iss")
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup failed to create the installer."
}

$Portable = Join-Path $ReleaseDir "PhoneKey-Portable-$Version-x64.zip"
Compress-Archive -Path (Join-Path $Bundle "*") -DestinationPath $Portable -CompressionLevel Optimal -Force

$ReleaseFiles = Get-ChildItem -Path $ReleaseDir -File | Sort-Object Name
$Checksums = foreach ($file in $ReleaseFiles) {
    $hash = Get-FileHash -Algorithm SHA256 -Path $file.FullName
    "{0}  {1}" -f $hash.Hash.ToLowerInvariant(), $file.Name
}
$Checksums | Set-Content -Path (Join-Path $ReleaseDir "SHA256SUMS.txt") -Encoding ascii

Write-Host ""
Write-Host "Windows release complete:" -ForegroundColor Green
Get-ChildItem -Path $ReleaseDir -File | ForEach-Object {
    Write-Host "  $($_.FullName)" -ForegroundColor Cyan
}
