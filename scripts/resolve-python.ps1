function Resolve-PhoneKeyPython {
    $candidates = @()

    if ($env:VIRTUAL_ENV) {
        $candidates += (Join-Path $env:VIRTUAL_ENV "Scripts\python.exe")
    }

    $root = Split-Path -Parent $PSScriptRoot
    $candidates += (Join-Path $root ".venv\Scripts\python.exe")

    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path $candidate)) {
            return (Resolve-Path $candidate).Path
        }
    }

    $python = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($python) {
        return $python.Source
    }

    throw "Python 3.11 was not found. Use the GitHub Actions release workflow or run scripts/setup.ps1 on a development computer."
}
