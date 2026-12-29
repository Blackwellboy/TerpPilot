<#
Takes TerpPilot off this PC. remove.cmd starts it. It asks about each thing, and nobody there to answer is a no.
Only what TerpPilot itself brought into its folder is deleted, by name. Anything else in there stays, and so does the folder then.
#>
$ErrorActionPreference = 'Continue'
$Root = Split-Path -Parent $PSScriptRoot
$Venv = Join-Path $Root '.venv'
$Ours = '.venv', '.update', 'docs', 'kit', 'lab', 'licences', 'mac', 'results', 'seen', '.github', '.git', '.gitignore', '.gitattributes', 'README.md', 'CHANGELOG.md', 'VERSION', 'LICENSE', 'NOTICE', 'AGENTS.md', 'CLAUDE.md',
    'CONTRIBUTING.md', 'SECURITY.md', 'requirements.txt', 'setup.example.toml', 'get.ps1', 'install.cmd', 'start.cmd', 'update.cmd', 'src', 'remove.cmd'         # .venv first: if something is still running, it shows there. The last two are what goes on if this is cut off
$Yours = 'data', 'addons'

function Say($text) { Write-Host ''; Write-Host "  $text" -ForegroundColor Green }
function Note($text) { Write-Host "    $text" -ForegroundColor DarkGray }
function Stop-Here($text) { Write-Host ''; Write-Host "  $text" -ForegroundColor Yellow; Write-Host ''; exit 1 }
function Ask-Yes($text) {       # only a clear yes
    if ([Console]::IsInputRedirected) {
        $said = [Console]::In.ReadLine()
        Write-Host "    $text [y/N] $said"
    } else { $said = Read-Host "    $text [y/N]" }
    return "$said" -match '^\s*(y|yes)\s*$'
}
function Test-In($name) { Test-Path -LiteralPath (Join-Path $Root $name) }
function Set-Writable($folder) {        # some files are read-only, all of git's for one. What a link leads to is not touched
    foreach ($f in [IO.Directory]::GetFiles($folder)) { [IO.File]::SetAttributes($f, 'Normal') }
    foreach ($d in [IO.Directory]::GetDirectories($folder)) { if (-not ([IO.File]::GetAttributes($d) -band [IO.FileAttributes]::ReparsePoint)) { Set-Writable $d } }
}
function Remove-All($path) {    # .NET takes a link away without following it
    if (Test-Path -LiteralPath $path -PathType Leaf) { Remove-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue }
    elseif (Test-Path -LiteralPath $path) {
        try { [IO.Directory]::Delete($path, $true) }
        catch { try { Set-Writable $path; [IO.Directory]::Delete($path, $true) } catch { Note "$($_.Exception.InnerException.Message)" } }
    }
    return -not (Test-Path -LiteralPath $path)
}

if (-not (Test-In 'src\app.py') -and -not (Test-In 'src\install.ps1')) { Stop-Here "$Root is not a TerpPilot folder. Nothing was removed." }
if (Get-Process python, pythonw -ErrorAction SilentlyContinue | Where-Object { "$($_.Path)".StartsWith("$Venv\", 'OrdinalIgnoreCase') }) {
    Stop-Here 'TerpPilot is running, or another app such as Claude or Codex is using it. Right-click its icon next to the clock and choose Quit, or close that app, then run this again.'
}

Say 'Remove TerpPilot from this PC'
Note "The program is in $Root"
$claude = Join-Path $(if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path $env:USERPROFILE '.claude' }) 'settings.json'        # only read
if ((Test-Path -LiteralPath $claude) -and (Select-String -LiteralPath $claude -SimpleMatch 'terppilot.py' -Quiet)) { Note "Claude Code still asks you here. Turn off 'Answer Claude Code here' in TerpPilot's settings first, or its line with terppilot.py stays in $claude" }
if (-not (Ask-Yes 'Delete it, with everything you changed in its code?')) { Note 'Nothing was removed.'; exit 0 }
$mine = @($Yours | Where-Object { Test-In $_ })
$all = $mine -and (Ask-Yes "Also delete your settings, calls and memory, and add-ons of your own ($($mine -join ', '))? They cannot be brought back")

$hub = if ($env:HF_HUB_CACHE) { $env:HF_HUB_CACHE } elseif ($env:HF_HOME) { Join-Path $env:HF_HOME 'hub' } else { Join-Path $env:USERPROFILE '.cache\huggingface\hub' }
# the last three hear other languages than English
$ears = @('Systran--faster-whisper-base.en', 'Systran--faster-whisper-small.en', 'Systran--faster-whisper-tiny.en', 'Systran--faster-distil-whisper-large-v3', 'Systran--faster-whisper-small', 'Systran--faster-whisper-tiny', 'mobiuslabsgmbh--faster-whisper-large-v3-turbo' |
    ForEach-Object { Join-Path $hub "models--$_" } | Where-Object { Test-Path -LiteralPath $_ })
if ($ears -and -not (Ask-Yes "Delete the $($ears.Count) speech recognition models too? Another program that uses the same ones would download them again")) { $ears = @() }

$copies = @()
try { $copies = @((Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 2).models.name | Where-Object { $_ -like 'terppilot-*' }) } catch {}
if ($copies -and -not (Ask-Yes "Delete the second names that TerpPilot made in Ollama ($($copies -join ', '))? Your own models stay")) { $copies = @() }

$driver = Join-Path $env:LOCALAPPDATA 'Programs\Cua\cua-driver'           # only a link. What it leads to is in the user folder
$cua = (Test-Path -LiteralPath $driver) -and (Ask-Yes 'Delete Cua Driver, which did the clicking? Another program may be using it')

$work = Join-Path $env:USERPROFILE 'TerpPilot'          # what background agents made is in here, and that is his. The two are copies of Python and Node, which TerpPilot makes again when it needs them
$tools = @('.tools', '.tools-new' | ForEach-Object { Join-Path $work $_ } | Where-Object { Test-Path -LiteralPath $_ })
if ($tools -and -not (Ask-Yes 'Delete the copies of Python and Node that background agents worked with? What the agents made for you stays')) { $tools = @() }

# These source folders can also hold local builds, signing keys or unrelated work.
# Never assume ownership from the folder name or the answer about call history.
foreach ($platform in 'linux', 'android') {
    if (-not (Test-In $platform)) { continue }
    $path = Join-Path $Root $platform
    if (([IO.File]::GetAttributes($path) -band [IO.FileAttributes]::ReparsePoint) -or
        -not (Ask-Yes "Also delete the whole $path folder, including any local projects and signing keys inside it?")) {
        Note "Kept $path"
    } else {
        $Ours = @($platform) + $Ours
    }
}

Say 'Removing'
try {                           # backups and the like in Windows' scheduler: only those that start this copy
    $clock = New-Object -ComObject Schedule.Service; $clock.Connect(); $tasks = $clock.GetFolder('\TerpPilot')
    foreach ($t in @($tasks.GetTasks(1))) {
        $a = $t.Definition.Actions.Item(1)
        if ("$($a.Path) $($a.Arguments)".IndexOf("$Root\", [StringComparison]::OrdinalIgnoreCase) -ge 0) { $tasks.DeleteTask($t.Name, 0); Note "Off Windows' schedule: $($t.Name)" }
    }
    if (-not $tasks.GetTasks(1).Count) { $clock.GetFolder('\').DeleteFolder('TerpPilot', 0) }
} catch {}                      # there is none
foreach ($n in $Ours) {
    if ((Test-In $n) -and -not (Remove-All (Join-Path $Root $n))) { Stop-Here "$n could not be deleted, because something still uses it. Close other programs or restart Windows, then run this again." }
}
if ($all) { foreach ($n in $mine) { $null = Remove-All (Join-Path $Root $n) } }
foreach ($p in $ears) { $null = Remove-All $p }
$bell = 'HKCU:\Software\Classes\AppUserModelId\OnlyTerp.TerpPilot'          # its name for Windows' notifications, only if it is this copy's
if ("$((Get-ItemProperty -LiteralPath $bell -ErrorAction SilentlyContinue).IconUri)".StartsWith("$Root\", 'OrdinalIgnoreCase')) { Remove-Item -LiteralPath $bell -Recurse -ErrorAction SilentlyContinue }
foreach ($m in $copies) {
    try { $null = Invoke-RestMethod 'http://127.0.0.1:11434/api/delete' -Method Delete -ContentType 'application/json' -Body (@{ model = $m } | ConvertTo-Json) -TimeoutSec 20 }
    catch { Note "Ollama kept $m. This removes it: ollama rm $m" }
}
if ($cua) {
    $exe = Join-Path $driver 'bin\cua-driver.exe'
    if (Test-Path -LiteralPath $exe) { $null = & $exe autostart disable 2>&1; $null = & $exe stop 2>&1 }
    foreach ($p in $driver, (Join-Path $env:USERPROFILE '.cua-driver')) { if (-not (Remove-All $p)) { Note "Cua Driver is still in use. Delete $p after the next restart." } }
    if (-not (Test-Path -LiteralPath $driver)) {            # its installer put it on this user's path. The other entries stay as they are written, with their %variables%
        try {
            $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
            $was = "$($key.GetValue('Path', '', 'DoNotExpandEnvironmentNames'))"
            $now = @($was -split ';' | Where-Object { $_.TrimEnd('\') -ne (Join-Path $driver 'bin') }) -join ';'
            if ($now -ne $was) { $key.SetValue('Path', $now, $key.GetValueKind('Path')) }
            $key.Close()
        } catch { Note "Its folder is still on your path: $($_.Exception.Message)" }
    }
}
$places = [Environment]::GetFolderPath('Programs'), [Environment]::GetFolderPath('Desktop'), "$env:USERPROFILE\Desktop", $(if ($env:OneDrive) { "$env:OneDrive\Desktop" })          # OneDrive may have taken the desktop over, or given it back, since the icon was made
foreach ($icon in $places | Where-Object { $_ } | Select-Object -Unique | ForEach-Object { Join-Path $_ 'TerpPilot.lnk' }) {
    if (-not (Test-Path -LiteralPath $icon)) { continue }
    if ("$((New-Object -ComObject WScript.Shell).CreateShortcut($icon).TargetPath)".StartsWith("$Root\", 'OrdinalIgnoreCase')) { Remove-Item -LiteralPath $icon -Force }         # only if it starts this copy
}
if ($tools) { $null = Remove-All (Join-Path $work '.tools\ready') }          # first: another copy of TerpPilot then knows that it has to make them anew, also if some of it is in use
foreach ($t in $tools) { if (-not (Remove-All $t)) { Note "Still in use: $t. Delete it after the next restart." } }
if ((Test-Path -LiteralPath $work) -and -not (Test-Path -LiteralPath (Join-Path $work 'src'))) {         # with src it is a copy of the program itself
    if (Get-ChildItem -LiteralPath $work -Force -ErrorAction SilentlyContinue) { Note "What background agents made for you stays in $work" } else { $null = Remove-All $work }
}
$name = 'HKCU:\Software\Classes\AppUserModelId\OnlyTerp.TerpPilot'          # its name and picture on Windows' notifications
if ("$((Get-ItemProperty -LiteralPath $name -ErrorAction SilentlyContinue).IconUri)".StartsWith("$Root\", 'OrdinalIgnoreCase')) { Remove-Item -LiteralPath $name -Recurse -Force -ErrorAction SilentlyContinue }      # another copy of it keeps it
$left = @(Get-ChildItem -LiteralPath $Root -Force -ErrorAction SilentlyContinue)
if (-not $left) { Remove-Item -LiteralPath $Root -Force -ErrorAction SilentlyContinue }

Say 'Done'
if ($left) { Note "Still in $Root, because it is yours: $(($left.Name | Select-Object -First 8) -join ', ')" }
elseif (Test-Path -LiteralPath $Root) { Note "The empty folder $Root is open somewhere. Delete it when that is closed." }
Note 'Python, Claude Code and Codex stay, because other programs may need them. Windows Settings, Apps lists what can be uninstalled there.'
Note 'Gave Claude Code or Codex access to it? claude mcp remove terppilot    or    codex mcp remove terppilot'
Write-Host ''
