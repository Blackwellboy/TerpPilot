<#
Gets the newest release of TerpPilot, checks that it arrived as it was released, says which one it is, and sets it up. In PowerShell:

  irm https://raw.githubusercontent.com/OnlyTerp/TerpPilot/main/get.ps1 | iex

It goes to a folder called TerpPilot in your user folder ($env:TERPPILOT_HOME chooses another one) and then asks what you want to run on
($env:TERPPILOT_INSTALL = '-Brain local -Voice local -Yes' answers that beforehand, for scripts and agents;
$env:TERPPILOT_VERSION = '0.2.0' takes that release, and 'main' the newest state of the project, which nobody has released or checked). Run inside an existing copy, which is what
update.cmd does, it brings that copy up to date. Your settings, sign-ins and history in data/ and your own add-ons in addons/ are left alone.
#>
& {
    param($Here)
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'
    $repo = 'https://github.com/OnlyTerp/TerpPilot'
    function Say($text) { Write-Host ''; Write-Host "  $text" -ForegroundColor Green }
    function Stop-Here($text) { Write-Host ''; Write-Host "  $text" -ForegroundColor Yellow; Write-Host ''; $global:LASTEXITCODE = 1 }
    $offline = 'That did not get through. Check the internet connection, and that https://github.com opens in your browser: some company networks block it. Then run this again.'
    function Get-Web($url, $to) {           # a line that drops, or a hiccup at GitHub, is not the end: three tries
        $said = 0
        foreach ($wait in 2, 4, 0) {
            try { return Invoke-WebRequest -UseBasicParsing $url -OutFile $to -ErrorAction Stop }
            catch {
                $code = [int]$_.Exception.Response.StatusCode           # 0: nobody answered
                if ($code) { $said = $code }
                if ($code -eq 404) { throw [IO.FileNotFoundException]"$url is not there." }
                Write-Host "    $($_.Exception.Message)" -ForegroundColor DarkGray
                if ($code -eq 407) { throw [ApplicationException]'The proxy of your network wants a sign-in, and the one from Windows was not enough. Ask whoever manages the network, or use another one. Then run this again.' }
                if ($code -in 403, 429) { throw [ApplicationException]"GitHub, or your network, refused the download ($code). It can be too many downloads from one network: run this again in an hour. If it stays like this, try another network." }
                if ($wait) { Write-Host '    Trying again in a moment' -ForegroundColor DarkGray; Start-Sleep $wait }
            }
        }
        if ($said -ge 500) { throw [ApplicationException]"GitHub has trouble at the moment ($said). It is not your PC. Run this again in a few minutes; https://www.githubstatus.com shows how it is." }
        throw [ApplicationException]$offline
    }
    function Get-Open { Get-Process python, pythonw -ErrorAction SilentlyContinue | Where-Object { "$($_.Path)".StartsWith((Join-Path $to '.venv\'), 'OrdinalIgnoreCase') } }
    function Wait-Closed {                  # nothing is ever closed for him: it says what is open, and goes on by itself once that is gone. True: all is closed
        $until, $told = (Get-Date).AddSeconds($(if ($alone) { 15 } else { 1800 })), ''
        while ($open = @(Get-Open)) {
            $does = @(Get-CimInstance Win32_Process -Filter "Name like 'python%'" -ErrorAction SilentlyContinue | Where-Object { $open.Id -contains $_.ProcessId })
            $text = if ($does.CommandLine -match ' -m (pip|venv) |src\\(configure|doctor|accounts)\.py') { 'Setup is running in another window. Let it finish there.' }
            elseif ($does -and -not ($does.CommandLine -notmatch 'terppilot\.py')) { 'Another app, such as Claude or Codex, is using TerpPilot. Close that app.' }
            else { 'TerpPilot is open. Right-click its icon next to the clock and choose Quit.' }
            if ($text -ne $told) { Write-Host ''; Write-Host "  $text" -ForegroundColor Yellow; Write-Host '    This waits, and goes on by itself after that.' -ForegroundColor DarkGray; $told = $text }
            if ((Get-Date) -gt $until) { return $false }
            Start-Sleep 1
        }
        return $true
    }
    function Get-Version($folder) {         # '' for a copy from before there were versions
        [regex]::Match("$(Get-Content -LiteralPath (Join-Path $folder 'VERSION') -ErrorAction SilentlyContinue)", '\d+(\.\d+)+').Value
    }
    function Get-Release($temp) {           # which one to take: its version, and the checksum that was released with its ZIP
        if ($want -eq 'main') { return @{ version = 'main' } }
        $sums = Join-Path $temp 'sums.txt'
        try { Get-Web $(if ($want) { "$repo/releases/download/v$want/SHA256SUMS.txt" } else { "$repo/releases/latest/download/SHA256SUMS.txt" }) $sums }
        catch [IO.FileNotFoundException] {
            if ($want) { throw [ApplicationException]"There is no release $want. All of them: $repo/releases" }
            # In the first minutes after a release GitHub's short way to the newest one can lead nowhere, and one day it may lead to one for the Mac. The list says which there are
            Get-Web 'https://api.github.com/repos/OnlyTerp/TerpPilot/releases' (Join-Path $temp 'all.txt')
            try { $all = @(ConvertFrom-Json "$(Get-Content -LiteralPath (Join-Path $temp 'all.txt') -Raw -Encoding UTF8)" | ForEach-Object { $_ }) } catch { throw [ApplicationException]$offline }
            if (-not $all) { return @{ version = 'main' } }         # only before the very first release
            $tag = $all | Where-Object { "$($_.tag_name)" -match '^v\d{1,6}(\.\d{1,6}){1,3}$' -and -not $_.draft -and -not $_.prerelease } | ForEach-Object { $_.tag_name } | Sort-Object { [version]$_.Substring(1) } | Select-Object -Last 1
            try { Get-Web $(if ($tag) { "$repo/releases/download/$tag/SHA256SUMS.txt" } else { throw [IO.FileNotFoundException]'none' }) $sums }
            catch [IO.FileNotFoundException] { throw [ApplicationException]"The newest release has no checksum, so it was not taken. Please tell us: $repo/issues" }
        }
        $line = [regex]::Match("$(Get-Content -LiteralPath $sums -Raw)", '(?m)^([0-9a-f]{64}) [ *]TerpPilot-(\d+(?:\.\d+)+)\.zip\s*$')
        if (-not $line.Success -or ($want -and $line.Groups[2].Value -ne $want)) { throw [ApplicationException]"The list of checksums cannot be read, so nothing was taken. Please tell us: $repo/issues" }
        return @{ version = $line.Groups[2].Value; sum = $line.Groups[1].Value }
    }
    function Get-Zip($temp, $to) {          # its files, into $to. Nothing is unpacked before the checksum is right
        $main, $zip = ($it.version -eq 'main'), (Join-Path $temp 'it.zip')
        foreach ($last in $false, $true) {
            Get-Web $(if ($main) { "$repo/archive/refs/heads/main.zip" } else { "$repo/releases/download/v$($it.version)/TerpPilot-$($it.version).zip" }) $zip
            if ($main -or (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -eq $it.sum) { break }
            if ($last) { throw [ApplicationException]"What arrived is not what was released: its checksum is another one. Nothing was unpacked. Run this again, and if that does not help, please tell us: $repo/issues" }
            Write-Host '    It did not arrive whole. Getting it once more' -ForegroundColor DarkGray           # Windows does not always say when a download broke off
        }
        Expand-Archive -LiteralPath $zip (Join-Path $temp 'files') -ErrorAction Stop
        Copy-Over (Join-Path $temp $(if ($main) { 'files\TerpPilot-main' } else { 'files\TerpPilot' })) $to (Join-Path $temp 'old')
    }
    function Get-Names($folder, $before = '') {             # every file in there, by its way from there
        foreach ($x in Get-ChildItem -LiteralPath $folder -Force -ErrorAction Stop) { if ($x.PSIsContainer) { Get-Names $x.FullName "$before$($x.Name)\" } else { "$before$($x.Name)" } }
    }
    function Get-Sum($file) {               # '' where it is missing or cannot be read
        try {
            $sha, $in = [Security.Cryptography.SHA256]::Create(), [IO.File]::Open($file, 'Open', 'Read', 'ReadWrite, Delete')
            try { return [BitConverter]::ToString($sha.ComputeHash($in)) } finally { $in.Dispose(); $sha.Dispose() }
        } catch { return '' }
    }
    function Get-Odd {                      # the files here that are not as the version $now was released. $null: nothing says how that was, so nobody knows
        $list = try { [IO.File]::ReadAllLines($files) } catch { @() }
        if ($list.Count -lt 2 -or $list[0] -ne $now) { return $null }
        return , @(foreach ($line in $list | Select-Object -Skip 1) { $sum, $f = $line -split ' ', 2; if ((Get-Sum (Join-Path $to $f)) -ne $sum) { $f } })
    }
    function Test-Recovery($folder) {
        # Only the installed app can decide which copy of its plan is usable and whose edits must stay.
        try { $attributes = [IO.File]::GetAttributes($folder) }
        catch [IO.DirectoryNotFoundException], [IO.FileNotFoundException] { return $false }
        catch { return $true }
        if (-not ($attributes -band [IO.FileAttributes]::Directory) -or ($attributes -band [IO.FileAttributes]::ReparsePoint)) { return $true }
        try { return [bool](@(Get-ChildItem -LiteralPath $folder -Force -Name -ErrorAction Stop) -match '^(plan\.json|spare\.json|old)$') }
        catch { return $true }
    }
    $recover = 'An earlier update may need recovery. Start the installed TerpPilot and let it finish, then quit and run this again. If it cannot recover, keep the .update folder and back up your edits before repairing the installation.'
    function Copy-Over($from, $to, $old) {  # all files or none: half of a new version on top of half of an old one may not start. What stood there waits in $old until the last one is in
        $done, $was, $fresh, $whole = $false, @(), @(), (-not $torn)
        $half, $hold = (Join-Path $to '.update\half'), $null         # stays behind if the power goes: src\start.py then offers to run this again
        if (Test-Recovery (Split-Path $half)) { throw [ApplicationException]$recover }
        Remove-Item -LiteralPath $mark, $files -ErrorAction SilentlyContinue
        try {
            $null = New-Item -ItemType Directory -Force (Split-Path $half) -ErrorAction Stop
            Set-Content -LiteralPath $half $it.version -ErrorAction Stop
            try { $hold = [IO.File]::Open($half, 'Open', 'Read', 'Read') } catch { }         # held as long as this runs: so start.py knows whether to wait or to offer it
            foreach ($f in Get-Names $from | Sort-Object { $_ -eq 'VERSION' }) {            # VERSION last: a copy that was cut off does not say it is the new one
                $at, $back = (Join-Path $to $f), (Join-Path $old $f)
                foreach ($d in (Split-Path $at), (Split-Path $back)) { if (-not (Test-Path -LiteralPath $d)) { $null = New-Item -ItemType Directory -Force $d -ErrorAction Stop } }
                $there, $safe = (Test-Path -LiteralPath $at), $false
                if (-not $there) { $fresh += $f }
                foreach ($wait in 1, 2, 0) {                # an antivirus holds a file for a moment
                    try {
                        if ($there -and -not $safe) { Copy-Item -LiteralPath $at -Destination $back -Force -ErrorAction Stop; $was += $f; $safe = $true }
                        Copy-Item -LiteralPath (Join-Path $from $f) -Destination $at -Force -ErrorAction Stop
                        break
                    }
                    catch { if ($wait) { Start-Sleep $wait } else { Write-Host "    $f" -ForegroundColor DarkGray; throw } }
                }
            }
            $it.files = @(foreach ($f in Get-Names $from) { "$(Get-Sum (Join-Path $from $f)) $f" })
            $done = $true
        }
        finally {                           # also after Ctrl+C
            if (-not $done) {
                foreach ($f in $fresh) { Remove-Item -LiteralPath (Join-Path $to $f) -Force -ErrorAction SilentlyContinue }
                foreach ($f in $was) { try { Copy-Item -LiteralPath (Join-Path $old $f) -Destination (Join-Path $to $f) -Force -ErrorAction Stop } catch { $whole = $false; Write-Host "    $f could not be put back" -ForegroundColor DarkGray } }
            }
            if ($hold) { $hold.Dispose() }
            if ($done -or $whole) {
                Remove-Item -LiteralPath $half -Force -ErrorAction SilentlyContinue
                try { [IO.Directory]::Delete((Split-Path $half)) } catch {}    # only if empty. Never delete another update's files
            }
        }
        if (Test-Recovery (Split-Path $half)) { throw [ApplicationException]$recover }
    }
    function Ask-Start {                    # after an update he wants it back, not a hint where to click
        if ($alone -or (Read-Host '  Start TerpPilot now? [Y/n]') -match '^\s*n') { return }
        Start-Process (Join-Path $to '.venv\Scripts\pythonw.exe') "-E `"$(Join-Path $to 'src\start.py')`""
    }
    function Show-News($from) {             # what there is to try since the version $from, out of CHANGELOG.md
        $take, $new = $false, @()
        foreach ($line in Get-Content -LiteralPath (Join-Path $to 'CHANGELOG.md') -Encoding UTF8 -ErrorAction SilentlyContinue) {
            if ($line -match '^## (\d+(?:\.\d+)+)') { $take = if ($from) { [version]$Matches[1] -gt [version]$from } else { -not $new } }
            elseif ($take -and $line -match '^- \*\*(.+?)\*\*.*(Try this: ".+?")') { $new += "$($Matches[1]) $($Matches[2])" }
        }
        if (-not $new) { return }
        Write-Host '  New:' -ForegroundColor Green
        $new | Select-Object -First 5 | ForEach-Object { Write-Host "    $_" }
        Write-Host "    All of it: $(Join-Path $to 'CHANGELOG.md')" -ForegroundColor DarkGray; Write-Host ''
    }
    function Show-Planned {                 # back to a version from before backups and planned starts: they stay in Windows' scheduler, and that version can neither show nor end them
        try {
            $clock = New-Object -ComObject Schedule.Service; $clock.Connect()
            $does = @(foreach ($t in @($clock.GetFolder('\TerpPilot').GetTasks(1))) {
                $a = $t.Definition.Actions.Item(1)
                if ($t.Enabled -and "$($a.Path) $($a.Arguments)".IndexOf("$to\", [StringComparison]::OrdinalIgnoreCase) -ge 0) { "$($t.Name): $($t.Definition.RegistrationInfo.Description -replace '\. To end it.*', '')" }
            })
        } catch { return }                  # there is none
        if (-not $does) { return }
        Write-Host "  Windows goes on with this, and TerpPilot $now can neither show nor end it:" -ForegroundColor Yellow
        $does | ForEach-Object { Write-Host "    $_" }
        Write-Host '    To end one, delete it in Windows Task Scheduler, in the folder TerpPilot.' -ForegroundColor DarkGray; Write-Host ''
    }
    if ($ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') { return Stop-Here 'Whoever manages this PC has limited PowerShell, and this cannot work with that. Ask them to allow it, or use another PC.' }
    if (-not $Here) {           # the pasted line runs all the same, but the installer is a script in a file. Said now, not after the download
        foreach ($k in 'HKLM:', 'HKCU:') {
            $rule = Get-ItemProperty "$k\SOFTWARE\Policies\Microsoft\Windows\PowerShell" -ErrorAction SilentlyContinue
            if ($null -eq $rule.EnableScripts) { continue }
            if ($rule.EnableScripts -eq 0 -or $rule.ExecutionPolicy -eq 'AllSigned') { return Stop-Here "Whoever manages this PC does not allow PowerShell scripts, and the installer is one. Nothing was downloaded. Ask them about it, or follow 'Setting it up by hand' in $repo/blob/main/docs/PROBLEMS.md" }
            break
        }
    }

    $alone = [Console]::IsInputRedirected -or $env:TERPPILOT_INSTALL            # a script or an agent runs this: nobody to wait for long, or to ask
    $want = "$env:TERPPILOT_VERSION".Trim().TrimStart('v')
    if ($want -notmatch '^(main|\d+(\.\d+)+)?$') { return Stop-Here "TERPPILOT_VERSION is '$want'. It has to be a release such as 0.2.0, or main." }
    $new = -not ($Here -and (Test-Path -LiteralPath (Join-Path $Here 'src\app.py')))
    if ($Here -and $new -and (Test-Recovery (Join-Path $Here '.update'))) { return Stop-Here $recover }
    # not $HOME: on some company PCs that is a network drive
    $to = if (-not $new) { $Here } elseif ($env:TERPPILOT_HOME) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($env:TERPPILOT_HOME).TrimEnd('\') } else { Join-Path $env:USERPROFILE 'TerpPilot' }
    if ($new -and (Test-Path -LiteralPath (Join-Path $to 'src\app.py'))) { $new = $false }
    $update = Join-Path $to '.update'
    if (Test-Recovery $update) { return Stop-Here $recover }
    if ($new -and (Test-Path -LiteralPath $to) -and (Get-ChildItem -LiteralPath $to -Force | Select-Object -First 1)) {
        return Stop-Here "$to is there already and is not a whole TerpPilot. Rename or delete that folder, or choose another place, for example: `$env:TERPPILOT_HOME = '$to-2'. Then run this again."
    }
    try { [Net.WebRequest]::DefaultWebProxy.Credentials = [Net.CredentialCache]::DefaultNetworkCredentials } catch {}        # a company's proxy often wants the Windows sign-in
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $mark = Join-Path $to '.venv\ready'         # which version was set up here to the end. Gone while anything is being changed
    $files = Join-Path $to '.venv\files'        # that version again, and the checksum of each of its files. A number alone does not say that all of them arrived
    $kept = -not $new -and (Test-Path -LiteralPath (Join-Path $to 'data\setup.toml'))
    if ($kept -and -not $want -and -not (Test-Path -LiteralPath (Join-Path $to '.update\half')) -and "$(Get-Content -LiteralPath $mark -ErrorAction SilentlyContinue)" -eq (Get-Version $to) -and (Test-Path -LiteralPath $mark) -and
        -not (Test-Path -LiteralPath (Join-Path $to '.venv\unfinished')) -and -not (Test-Path -LiteralPath (Join-Path $to '.git'))) {
        $look = Join-Path ([IO.Path]::GetTempPath()) ('terppilot-' + [Guid]::NewGuid().ToString('N'))
        try {                               # first whether there is anything to do: nobody has to close it for nothing, or sit through a setup that changes nothing
            $null = New-Item -ItemType Directory $look
            $it, $now = (Get-Release $look), (Get-Version $to)
            if (Test-Recovery $update) { return Stop-Here $recover }
            $newest = $it.version -ne 'main' -and [version]$now -ge [version]$it.version
            $odd = @()
            if ($newest -and [version]$now -eq [version]$it.version) { $odd = Get-Odd }          # one that is newer than the newest release cannot be fetched again
            if ($newest -and $null -eq $odd) { Say "This says it is TerpPilot $now, but not whether all of its files arrived. Getting them once more, to be sure" }
            elseif ($odd.Count) {
                Say "This is TerpPilot $now, but not all of its files are as they were released. These are put back:"
                $odd | Select-Object -First 5 | ForEach-Object { Write-Host "    $_" -ForegroundColor DarkGray }
                if ($odd.Count -gt 5) { Write-Host "    and $($odd.Count - 5) more" -ForegroundColor DarkGray }
                # they may be his own changes. A script is not asked: it runs this to have it whole
                if (-not $alone -and (Read-Host '  Changes you made in them yourself are lost. Go on? [Y/n]') -match '^\s*n') { Write-Host '  Nothing was changed.'; $global:LASTEXITCODE = 0; return }
            }
            elseif ($newest) {
                Say "This is TerpPilot $now, the newest there is, and it is set up. Nothing had to be done."
                Write-Host "    Something does not work? install.cmd -Keep in $to puts back what is missing." -ForegroundColor DarkGray; Write-Host ''
                if (-not (Get-Open)) { Ask-Start }
                $global:LASTEXITCODE = 0
                return
            }
        }
        catch { return Stop-Here $_.Exception.Message }
        finally { Remove-Item -LiteralPath $look -Recurse -Force -ErrorAction SilentlyContinue }
    }
    if (-not $new -and -not (Wait-Closed)) { return Stop-Here 'It is still open, so nothing was changed. Close it, then run this again.' }

    if (Test-Recovery $update) { return Stop-Here $recover }         # it may have begun while we waited for the app to close
    $torn = Test-Path -LiteralPath (Join-Path $update 'half')          # this was putting the files in place, and that was cut off: some are of one version, some of another, until all of them are here

    $had = if (-not $new) { Get-Version $to }
    # up to 0.4.22 an update that could not write one file left those before it new. VERSION came last and still names the old one, CHANGELOG.md came early
    $says = if ($had -and -not (Test-Path -LiteralPath (Join-Path $to '.git'))) { Get-Content -LiteralPath (Join-Path $to 'CHANGELOG.md') -ErrorAction SilentlyContinue | Where-Object { $_ -match '^## \d+(\.\d+)+\s*$' } | Select-Object -First 1 }
    if ($says -and [version]$had -lt [version]$says.Substring(3).Trim()) { $torn = $true }
    $temp = Join-Path ([IO.Path]::GetTempPath()) ('terppilot-' + [Guid]::NewGuid().ToString('N'))
    $null = New-Item -ItemType Directory $temp
    try {
        $it = Get-Release $temp
        $name = if ($it.version -eq 'main') { 'the newest state of TerpPilot, which is not a release and has no checksum' } else { "TerpPilot $($it.version)" }
        if ($had -and -not $want -and -not $torn -and $it.version -ne 'main' -and [version]$had -gt [version]$it.version) { Say "This copy is $had, newer than the newest release, $($it.version). It stays as it is" }
        elseif (-not $new -and (Test-Path -LiteralPath (Join-Path $to '.git'))) {
            if (-not (Get-Command git -ErrorAction SilentlyContinue)) { return Stop-Here 'This copy was made with git, and git is not on this PC any more. Get it from https://git-scm.com/download/win and run this again.' }
            Say "Bringing $to to $name"
            $ErrorActionPreference = 'Continue'
            $ref = if ($it.version -eq 'main') { 'refs/heads/main' } else { "refs/tags/v$($it.version)" }
            git -C $to fetch --quiet "$repo.git" $ref           # git checks what it gets by itself
            if ($LASTEXITCODE -ne 0) { return Stop-Here $offline }
            $null = git -C $to merge-base HEAD FETCH_HEAD
            if ($LASTEXITCODE -ne 0 -and (Test-Path -LiteralPath (Join-Path $to '.git\shallow'))) { git -C $to fetch --quiet --unshallow "$repo.git" $ref }         # it came without its history, so git cannot tell which of the two is newer
            if (Test-Recovery $update) { return Stop-Here $recover }
            git -C $to merge --ff-only FETCH_HEAD
            if ($LASTEXITCODE -ne 0) {
                if (git -C $to status --porcelain --untracked-files=no) { return Stop-Here 'You changed files that the new version changes too. Commit them, or put them aside with: git stash. Then run this again.' }
                if ("$(git -C $to log 'FETCH_HEAD..' --oneline)") { return Stop-Here 'This copy has commits of its own, so it cannot simply take the new version. Bring them together with: git rebase FETCH_HEAD' }
                return Stop-Here 'Git could not update it. The lines above say what is in the way. Move that, then run this again.'
            }
        }
        else {
            Say "Getting $name into $to"
            # A new one arrives next to its place and is moved there when it is whole, so a cut-off download never stands in the way
            $part = if ($new) { "$to.part" } else { $to }
            if ($new) { Remove-Item -LiteralPath $part -Recurse -Force -ErrorAction SilentlyContinue }
            Get-Zip $temp $part
            if ($new) {
                try { if (Test-Path -LiteralPath $to) { Remove-Item -LiteralPath $to }; Move-Item -LiteralPath $part $to }
                catch { throw [ApplicationException]"It could not be moved to $to : $($_.Exception.Message) Close what uses that folder and run this again." }
            }
        }
    }
    catch {
        if ($_.Exception -is [ApplicationException] -or $_.Exception -is [IO.FileNotFoundException]) { return Stop-Here $_.Exception.Message }
        Write-Host "    $($_.Exception.Message)" -ForegroundColor DarkGray
        return Stop-Here "The files could not be written into $to$(if ($torn) { ', so the update is still half done' } elseif (-not $new) { ', so it is still the version from before' }). Make room on the disk, close what uses that folder, and run this again."
    }
    finally { Remove-Item -LiteralPath $temp -Recurse -Force -ErrorAction SilentlyContinue }
    $ErrorActionPreference = 'Continue'
    $choice = @(if ($kept) { '-Keep' } elseif ($env:TERPPILOT_INSTALL) { -split $env:TERPPILOT_INSTALL } else { '-Shortcut' })          # an update asks before it installs a program that is missing
    if ($kept) { $env:TERPPILOT_STARTS = '1' }          # the question whether to start it comes from here, after the news
    $was = $env:PSModulePath; $env:PSModulePath = $null         # PowerShell 7 would send the older one to the wrong place
    Remove-Item -LiteralPath $mark -ErrorAction SilentlyContinue
    if (-not (Get-Command powershell -ErrorAction SilentlyContinue)) { $env:PATH = "$env:PATH;$env:SystemRoot\System32;$env:SystemRoot\System32\WindowsPowerShell\v1.0" }          # some program's setup has damaged the PATH
    powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $to 'src\install.ps1') @choice
    $code = $LASTEXITCODE; $env:PSModulePath = $was; $env:TERPPILOT_STARTS = $null
    $now = Get-Version $to
    if ($code -eq 0 -and $it.version -ne 'main' -and -not (Test-Path -LiteralPath (Join-Path $to '.venv\old window'))) {
        if ($it.files) { try { [IO.File]::WriteAllLines($files, [string[]](@($now) + $it.files)) } catch { } }
        Set-Content -LiteralPath $mark $now -ErrorAction SilentlyContinue
    }
    if ($it.version -eq 'main') { $now = "$now and later changes".Trim() }
    if ($new) {             # setup has just said how it starts and what to press, and that stays the last thing he is told to do
        if ($code -eq 0) { Write-Host "    For later: TerpPilot $now is in $to. In there, install.cmd repairs or changes it, and remove.cmd takes it away." -ForegroundColor DarkGray }
        else { Write-Host "  TerpPilot $now is in $to, but setting it up did not finish. The lines above say why. Solve that, then run install.cmd in there: it goes on from where it was." -ForegroundColor Yellow }
        Write-Host ''
    }
    else {
        Write-Host "  This is TerpPilot $now$(if ($had -ne $now) { ". Before, it was $(if ($had) { $had } else { 'one without a number' })" })." -ForegroundColor Green; Write-Host ''
        if ($want -and $want -ne 'main' -and $now -ne $want) { Write-Host "  You asked for $want. This copy was made with git and is newer; go back with: git checkout FETCH_HEAD" -ForegroundColor Yellow; Write-Host '' }
        if ($had -ne $now) { Show-News $had }
        if ($now -match '^[\d.]+$' -and [version]$now -lt [version]'0.5.0') { Show-Planned }
        if ($code -ne 0) { Write-Host '  The new files are in, but setting them up did not finish, so it may not start yet. The lines above say why. Solve that, then run this again.' -ForegroundColor Yellow; Write-Host '' }
        elseif ($kept) { Ask-Start }        # else setup has asked that itself
    }
    $global:LASTEXITCODE = $code
} $PSScriptRoot
if ($PSScriptRoot) { exit $LASTEXITCODE }
