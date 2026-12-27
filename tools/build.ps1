# Windows PowerShell 5.1 or pwsh. No Visual Studio or external NuGet packages.
[CmdletBinding()]
param([switch]$Test)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$out = Join-Path $root 'build'
$compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path -LiteralPath $compiler)) { throw 'Install the x64 .NET Framework 4.8 runtime.' }
New-Item -ItemType Directory -Force -Path $out | Out-Null
function Invoke-InboxCompiler([string[]]$Options) {
    $Options = @($Options | Where-Object { $_.StartsWith('/') }) + @($Options | Where-Object { -not $_.StartsWith('/') })
    & $compiler /nologo /platform:x64 /optimize+ /codepage:65001 /warnaserror+ @Options
    if ($LASTEXITCODE -ne 0) {throw 'C# compilation failed'}
}

Push-Location -LiteralPath $out
try {
    Invoke-InboxCompiler @('/r:System.Drawing.dll','/out:MakeIcon.exe','..\tools\MakeIcon.cs')
    & .\MakeIcon.exe
    if ($LASTEXITCODE) {throw 'Icon generation failed'}
    $shared = @('/win32icon:inbox.ico','/r:System.Drawing.dll','/r:System.Windows.Forms.dll')
    $quiet = $shared + @('/r:Microsoft.CSharp.dll','..\src\quiet\Rule.cs','..\src\quiet\Windows.cs','..\src\quiet\Guard.cs')
    Invoke-InboxCompiler ($quiet + @('/target:winexe','/main:Guard','/out:WeChatQuiet.exe'))
    if ($Test) {
        Invoke-InboxCompiler ($quiet + @('/main:Verify','/out:QuietTests.exe','..\tests\QuietTests.cs'))
        & .\QuietTests.exe
        if ($LASTEXITCODE) {throw 'Tray validation failed'}
    }
} finally {
    Pop-Location
}
