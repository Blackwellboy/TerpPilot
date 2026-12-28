param([switch]$Newest)
$ErrorActionPreference = 'Stop'

# GitHub runners use the same release as install.cmd, except for the explicit
# newest-driver probe. Downloading a new installer must not change the pin.
if (-not $Newest) {
    $source = Get-Content (Join-Path $PSScriptRoot '..\src\install.ps1') -Raw
    $pin = [regex]::Match($source, "CUA_DRIVER_RS_VERSION = '([\d.]+)'")
    if (-not $pin.Success) { throw 'Missing Cua Driver version in src/install.ps1' }
    $env:CUA_DRIVER_RS_VERSION = $pin.Groups[1].Value
} else {
    $env:CUA_DRIVER_RS_VERSION = $null
}

$file = Join-Path $env:RUNNER_TEMP 'cua-driver.ps1'
Invoke-WebRequest -UseBasicParsing https://cua.ai/driver/install.ps1 -OutFile $file -TimeoutSec 60

# New installers leave connecting agents to a separate setup command.
# Keep opting out on older installers. Inspect only top-level parameters.
$tokens = $errors = $null
$tree = [System.Management.Automation.Language.Parser]::ParseFile($file, [ref]$tokens, [ref]$errors)
if ($errors.Count -or -not $tree.ParamBlock) { throw 'Cannot read Cua Driver installer parameters' }
$names = $tree.ParamBlock.Parameters | ForEach-Object { $_.Name.VariablePath.UserPath }
if ($names -notcontains 'NoAutoStart') { throw 'Cannot disable Cua Driver startup' }
$options = @('-NoAutoStart')
foreach ($name in 'NoConnect', 'NoTest') {
    if ($names -contains $name) { $options += "-$name" }
}
powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $file @options
if ($LASTEXITCODE -ne 0) { throw "Cua Driver installer failed with exit code $LASTEXITCODE" }
if (-not (Test-Path "$env:LOCALAPPDATA\Programs\Cua\cua-driver\bin\cua-driver.exe" -PathType Leaf)) {
    throw 'Cua Driver is not there'
}
