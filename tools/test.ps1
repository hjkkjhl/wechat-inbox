[CmdletBinding()]
param()
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $root
try {
    foreach ($suite in 'test_install','test_clipboard','test_archives') {
        & python.exe -I -B -X utf8 (Join-Path 'tests' "$suite.py")
        if ($LASTEXITCODE) { throw "Failed suite $suite" }
    }
    & .\tools\build.ps1 -Test
    & python.exe -I -B -X utf8 .\tools\package.py
    if ($LASTEXITCODE) { throw 'Packaging failed' }
} finally {
    Pop-Location
}
