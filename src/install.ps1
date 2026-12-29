<#
Sets TerpPilot up. Everything goes into this folder (.venv, src/shell/node_modules, data/), except programs you say yes to and the speech
models, which go where their own makers put them. Running it again repairs or changes a setup, and goes on where a cut-off one stopped.

  install.cmd                                            asks what you want
  install.cmd -Brain claude -Voice chatgpt -Yes          your Claude and ChatGPT plans, no questions
  install.cmd -Brain local -Voice local -Yes             nothing leaves this PC. Finds Ollama, LM Studio, llama.cpp, Basalt or vLLM by itself
  install.cmd -Brain local -Model qwen3.6:35b -Address http://127.0.0.1:11434/v1 -Voice local -Yes
  install.cmd -Brain local -Key LLAMA_API_KEY -Voice local -Yes       your own server that wants a key: the NAME of the Windows variable that holds it, never the key
  install.cmd -Brain api -Address https://openrouter.ai/api/v1 -Key OPENROUTER_API_KEY -Model vendor/model -Voice local -Yes

  -Yes        no questions; also installs the missing programs below. Never accepts anything for you beyond that
  -Gpu        on, off or auto: speech recognition on an NVIDIA card (about 2.8 GB more to download)
  -Shortcut   puts TerpPilot on your desktop too. In the Start menu it always is
  -Keep       leaves data/setup.toml as it is
#>
param(
    [ValidateSet('', 'claude', 'chatgpt', 'api', 'local')][string]$Brain = '',
    [ValidateSet('', 'chatgpt', 'local', 'none')][string]$Voice = '',
    [string]$Model = '', [string]$Address = '', [string]$Key = '', [ValidateSet('', 'anthropic', 'openai')][string]$Maker = '',
    [ValidateSet('auto', 'on', 'off')][string]$Gpu = 'auto',
    [switch]$Yes, [switch]$Shortcut, [switch]$Keep
)
$ErrorActionPreference = 'Continue'
if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {        # "Windows PowerShell (x86)" from the Start menu: it does not see the 64-bit programs of this PC, such as the Visual C++ runtime and nvidia-smi
    $given = @(foreach ($p in $PSBoundParameters.GetEnumerator()) { if ($p.Value -isnot [switch]) { "-$($p.Key)"; $p.Value } elseif ($p.Value) { "-$($p.Key)" } })
    & "$env:SystemRoot\Sysnative\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File $PSCommandPath @given
    exit $LASTEXITCODE
}
$ProgressPreference = 'SilentlyContinue'        # its progress bar makes a download many times slower
$Root = Split-Path -Parent $PSScriptRoot
$Venv = Join-Path $Root '.venv'
$Py = Join-Path $Venv 'Scripts\python.exe'
$Half = Join-Path $Venv 'unfinished'            # there while packages go in. Still there at the next start: that was cut off
$User = $env:USERPROFILE                        # not $HOME, which is a network drive on some company PCs
$Stopped = 'The security software on this PC stopped this step. TerpPilot does not work around that.'
$Unknown = 'The lines above say why. Run this again once that is solved: what is here already stays.'
$env:PYTHONUTF8 = '1'
$env:PYTHONHOME = $env:PYTHONPATH = $null         # another Python on this PC may have set these for all of them, and then none but that one starts

function Say($text) { Write-Host ''; Write-Host "  $text" -ForegroundColor Green }
function Note($text) { Write-Host "    $text" -ForegroundColor DarkGray }
function Warn($text) { Write-Host "    $text" -ForegroundColor Yellow }
function Stop-Here($text) { Write-Host ''; Write-Host "  $text" -ForegroundColor Yellow; Write-Host ''; exit 1 }
function Ask-Yes($text) {       # Enter alone is a yes, as the big Y says. Anything else that is not one, "stop" or a word in his language, never counts as one: it asks again
    if ($Yes) { return $true }
    foreach ($time in 1..3) {
        if ([Console]::IsInputRedirected) {
            $said = [Console]::In.ReadLine()            # nobody there is a no
            Write-Host "    $text [Y/n] $(if ($null -eq $said) { 'nobody is here to answer, so no' } else { $said })"
            if ($null -eq $said) { return $false }
        }
        else { $said = Read-Host "    $text [Y/n]" }
        if ($said -eq '' -or "$said" -match '^\s*(y|yes|yeah|yep|ok|okay|sure|j|ja|o|oui|s|si|s\u00ed|sim|da|tak)\s*[.!]?\s*$') { return $true }
        if ("$said" -match '^\s*n') { return $false }
        if ($time -lt 3) { Note 'Please type y for yes or n for no.' }
    }
    Note 'That was neither, so it counts as a no.'
    return $false
}
function Ask-Card($exe, $what, $seconds = 20) {     # what nvidia-smi says, or nothing when it does not come back: with a driver that hangs it never does
    try {
        $how = New-Object Diagnostics.ProcessStartInfo $exe, "--query-gpu=$what --format=csv,noheader,nounits"
        $how.UseShellExecute = $false; $how.CreateNoWindow = $how.RedirectStandardOutput = $true
        $it = [Diagnostics.Process]::Start($how)
        $said = $it.StandardOutput.ReadToEndAsync()
        if ($said.Wait($seconds * 1000)) { return ,@($said.Result -split '\r?\n') }
        $it.Kill()
    }
    catch {}
}
function Find-Card($exe) {      # memory in MB of the largest card that can hear, whether there is only one too old for it, and whether nvidia-smi answered
    $mb = 0; $old = $false
    $said = Ask-Card $exe 'compute_cap,memory.total'
    if ($said -and -not ($said -match ',\s*\d+\s*$')) { $said = Ask-Card $exe 'memory.total' }         # an older driver does not know the first word; a broken one writes a sentence
    foreach ($line in $said) {
        if ($line -notmatch '^\s*(?:(?<kind>[^,]*),)?\s*(?<mb>\d+)\s*$') { continue }
        $has = [int]$Matches.mb; $kind = "$($Matches.kind)".Trim()
        if ($kind -match '^\d+\.\d+$' -and [version]$kind -lt [version]'6.1') { if ($has -ge 6000) { $old = $true }; continue }        # 6.1 is the GTX 10 series. Those before it cannot count the way the speech model needs
        if ($has -gt $mb) { $mb = $has }
    }
    return @{ mb = $mb; old = $old -and $mb -lt 6000; silent = $null -eq $said }
}
function Get-Why($text) {       # what usually stands behind a failed download, and what to do about it
    switch -Regex ($text) {
        'No space left|ENOSPC|WinError 112|not enough space|0x80070070|0x80070027' { return 'The disk is full. Make room and run this again.' }
        '\(407\)|failed: 407|407 Proxy' { return 'The proxy of your network wants a sign-in, and this step cannot give one. The variable HTTPS_PROXY does not help with that. Use another network, for example at home, or ask whoever manages this one to let this PC through without a sign-in. Then run this again.' }          # never with a password in that variable: everybody can read it there
        'ProxyError|Tunnel connection failed|ProxyNameResolution' { return 'The proxy of your network said no. Set the variable HTTPS_PROXY to its address (your IT knows it), open a new window and run this again.' }
        'CERTIFICATE_VERIFY|SSLError|TrustFailure|SecureChannel|trust relationship for the SSL' { return 'Something on the way opens the encrypted connection: a company network, an antivirus, or a Wi-Fi that wants you to sign in first. Open any page in your browser to see. If that is not it, try another network, or ask whoever manages this PC.' }
        'WinError (225|226|1260|4551)\b|0x800700E[12]|0x800704EC|0x800711C7|ScriptContainedMaliciousContent|malicious content|contains a virus|potentially unwanted' { return $Stopped }
        'WinError 206|WinError 3\]|Long Path' { return "The folder's name is too long for Windows. Move the folder to $User\TerpPilot and run install.cmd there." }
        'WinError 5\]|WinError 32\]|Errno 13\]|0x80070005|0x80070020|PermissionError|being used by another' { return 'Another program holds a file in this folder, often an antivirus that is still looking at it. Wait a minute and run this again.' }
        'NewConnectionError|getaddrinfo|timed out|ConnectionError|NameResolution|ConnectFailure|Timeout|ConnectionReset|IncompleteRead|SendFailure|ReceiveFailure|ConnectionClosed|KeepAliveFailure|remote name could not be resolved|Unable to connect to the remote server' { return 'The download did not get through. Check the internet connection and run this again: what is here already stays.' }
        'from versions: none' { return 'pypi.org did not answer, or has nothing for this Python. Check the internet connection and run this again. If it stays like this, install Python 3.11 (64-bit), delete the folder .venv and try once more.' }
        'No matching distribution|Microsoft Visual C\+\+' { return 'There is no ready-made package for this Python. Install Python 3.11 (64-bit) next to it, delete the folder .venv and run this again.' }
    }
    return $Unknown
}
function Get-Codes($e) {        # Windows says it in his language, so the numbers behind it tell Get-Why what it was
    $said = "$($e.Message)"
    foreach ($n in 225, 226, 1260, 4551) { if ($said.Contains((New-Object ComponentModel.Win32Exception $n).Message)) { "[WinError $n]" } }          # some errors carry only the words
    while ($e) { '0x{0:X8}' -f $e.HResult; $e = $e.InnerException }
}
function Update-Path {      # a program that was installed a moment ago is not on this window's path yet. Each folder once: cmd ignores a path that is too long
    $all = (@([Environment]::GetEnvironmentVariable('Path', 'Machine'), [Environment]::GetEnvironmentVariable('Path', 'User'), $env:Path) -join ';') -split ';'
    $env:Path = ($all | Where-Object { $_ } | ForEach-Object { $_.TrimEnd('\') } | Select-Object -Unique) -join ';'
}
function Get-Program($id, $name) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { return }
    if (-not (Ask-Yes "$name is missing. Install it with winget?")) { return }
    winget install -e --id $id --source winget --accept-source-agreements --accept-package-agreements | Out-Host          # without a source it asks the Microsoft Store as well, and stops when that one fails
    Update-Path
}
function Get-File($url, $to) {
    $temp = Join-Path ([IO.Path]::GetTempPath()) ('terppilot-' + [Guid]::NewGuid().ToString('N'))         # it cannot write into a folder with [ ] in its name
    try { Invoke-WebRequest -UseBasicParsing $url -OutFile $temp -ErrorAction Stop; Move-Item -LiteralPath $temp $to -Force -ErrorAction Stop; return $true }
    catch {
        Remove-Item -LiteralPath $temp -ErrorAction SilentlyContinue
        Note "$url : $($_.Exception.Message)"; Warn (Get-Why "$($_.Exception.Status) $(Get-Codes $_.Exception) $($_.Exception.Message)"); return $false }
}
# A big file, fetched while other things go on. It runs inside this process and ends with it, and what has come so far stays for the next time
$Fetch = {
    param($it)
    $out = $null
    $wait = {           # never longer than the setup itself: PowerShell would not close before this is over
        param($task)
        $end = [DateTime]::UtcNow.AddMinutes(1)
        while (-not $task.Wait(250)) {
            if ($it.main.RunspaceStateInfo.State -ne 'Opened') { $it.over = $true; throw 'the setup was stopped' }
            if ([DateTime]::UtcNow -gt $end) { throw 'Timeout: nothing came for a minute' }
        }
        $task.Result
    }
    try {
        $out = [IO.FileStream]::new($it.to, 'OpenOrCreate', 'Write', 'Read')
        $bytes = [byte[]]::new(256KB)
        for ($try = 0; $try -lt 5 -and -not $it.ok; $try++) {
            $ask = $web = $null
            $had = $at = $out.Length
            try {
                $ask = [Net.WebRequest]::Create($it.url)
                $ask.UserAgent = 'PowerShell'
                if ($at) { $ask.AddRange([long]$at) }
                $web = & $wait $ask.GetResponseAsync()
                if ([int]$web.StatusCode -ne 206 -or -not "$($web.Headers['Content-Range'])".StartsWith("bytes $at-")) { $at = 0 }           # it sends all of it again
                $out.SetLength($at); $null = $out.Seek($at, 'Begin')
                $it.resumed = $at -gt 0; $it.here = $at
                $it.all = if ($web.ContentLength -ge 0) { $at + $web.ContentLength } else { 0 }
                $from = $web.GetResponseStream()
                while (($n = & $wait $from.ReadAsync($bytes, 0, $bytes.Length)) -gt 0) { $out.Write($bytes, 0, $n); $it.here = $out.Position }
                $out.Flush()
                if ($it.here -lt $it.all) { throw 'ConnectionReset: it broke off' }
                $it.ok = $true
            }
            catch {
                $e = $_.Exception
                while ($e.InnerException -and $e -isnot [Net.WebException]) { $e = $e.InnerException }
                $it.why = "$($e.Status) $($e.Message)".Trim()
                if ($had -and $e.Response -and [int]$e.Response.StatusCode -eq 416) {          # nothing after that: it was all here already, or it is another file
                    if ("$($e.Response.Headers['Content-Range'])" -eq "bytes */$had") { $it.ok = $it.resumed = $true; $it.here = $it.all = $had } else { $out.SetLength(0) }
                }
                elseif ($it.over -or $out.Length -le $had) { break }         # not one byte further: once more would not help
            }
            finally { if ($ask -and -not $it.ok) { $ask.Abort() }; if ($web) { $web.Close() } }
        }
    }
    catch { $it.ok = $false; $it.why = $_.Exception.GetBaseException().Message }
    finally { if ($out) { $out.Dispose() } }
}
function Start-Fetch($url, $to) {
    $it = [hashtable]::Synchronized(@{ url = $url; to = $to; main = [runspace]::DefaultRunspace; over = $false; here = 0; all = 0; ok = $false; resumed = $false; why = '' })
    $it.shell = [PowerShell]::Create().AddScript($Fetch.ToString()).AddArgument($it)
    $it.run = $it.shell.BeginInvoke()
    return $it
}
function Wait-Fetch($it) {          # says how far it is: over and over in the same line, or now and then where that cannot be
    $live = -not [Console]::IsOutputRedirected
    $next = [DateTime]::UtcNow; $long = 0
    while (-not $it.run.IsCompleted) {
        if ($it.all -and [DateTime]::UtcNow -ge $next) {
            $text = '{0:0} of {1:0} MB' -f ($it.here / 1MB), ($it.all / 1MB)
            if ($live) { Write-Host "`r    $($text.PadRight($long))" -ForegroundColor DarkGray -NoNewline; $long = [Math]::Max($long, $text.Length) } else { Note $text }
            $next = [DateTime]::UtcNow.AddSeconds($(if ($live) { 0.5 } else { 15 }))
        }
        Start-Sleep -Milliseconds 100
    }
    if ($long) { Write-Host "`r$(' ' * ($long + 4))`r" -NoNewline }
    $it.shell.Dispose()
    if ($it.ok) { return $true }
    Note "$($it.url) : $($it.why)"; Warn (Get-Why $it.why)
    return $false
}
function Get-Known {        # why somebody else's installer failed, where that is known. Nothing for security software: Start-Theirs has said that
    $why = Get-Why ($script:Told -join "`n")
    if ($why -notin $Unknown, $Stopped) { return $why }
}
function Start-Theirs($name, $url, $page, [string[]]$More) {     # somebody else's own installer: saved where you can read it, then run from there
    $file = Join-Path $Root "data\installers\$name.ps1"
    $null = New-Item -ItemType Directory -Force (Split-Path $file)
    $script:Told = @()
    $script:Came = Get-File $url $file
    if ($script:Came) {
        Note "$url is saved as $file and runs from there. That can take a minute"
        $known = @()
        if ($More) {
            # Only the script's own switch parameters count, regardless of spacing or case.
            $parsed = [System.Management.Automation.Language.Parser]::ParseFile($file, [ref]$null, [ref]$null)
            $switches = foreach ($p in $parsed.ParamBlock.Parameters) {
                if ($p.StaticType -eq [switch]) { $p.Name.VariablePath.UserPath }
            }
            $known = @($More | Where-Object { $_ -and $_.TrimStart('-') -in $switches })
        }
        $run = @($file)
        if ($script:Proxied) {          # what this window may do at the proxy, a new one may not by itself
            $run = @((Join-Path (Split-Path $file) 'through-proxy.ps1'), $file)
            Set-Content -LiteralPath $run[0] -Encoding UTF8 @'
# The proxy of this network may want the Windows sign-in. This allows that for the maker's own script, and then starts it as it is
param($File)
[Net.WebRequest]::DefaultWebProxy.Credentials = [Net.CredentialCache]::DefaultNetworkCredentials
$with = @{}
foreach ($one in $args) { $with["$one".TrimStart('-')] = $true }
& $File @with
exit $LASTEXITCODE
'@
        }
        $told = @(powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File @run @known *>&1 | ForEach-Object { "$_" })           # what it asked would not be on the screen, and it would wait for ever
        $script:Told = $told
        $told | Set-Content -LiteralPath "$file.txt" -Encoding UTF8
        if (-not (Test-Path -LiteralPath $file) -or (Get-Why ($told -join "`n")) -eq $Stopped) { Warn $Stopped; $script:Blocked = $true }
        $told | Select-Object -Last 12 | ForEach-Object { Note $_ }
    }
    $script:Page = "The maker's own page shows other ways to get it: $page. Then run install.cmd -Keep."
}
function Find-Python {      # 64-bit, for Intel and AMD: the packages come for no other
    # And not the one from the Microsoft Store: what it writes to the registry and AppData goes into a copy of its own, so Windows never sees it
    $ask = 'import sys, sysconfig, ssl, ensurepip; print(sys.executable if ''windowsapps'' not in sys.base_prefix.lower() and (3, 11) <= sys.version_info[:2] <= (3, 14) and sysconfig.get_platform() == ''win-amd64'' else str())'
    $env:PYTHON_MANAGER_AUTOMATIC_INSTALL = 'false'         # the newer "py" would install what it does not find, without asking
    $places = @(foreach ($v in '3.11', '3.12', '3.13', '3.14') {
            , @('py', "-$v")
            foreach ($d in "$env:LOCALAPPDATA\Programs\Python", $env:ProgramFiles) { , @("$d\Python$($v.Replace('.', ''))\python.exe") }
        }) + , @('python')
    $was = [Console]::OutputEncoding
    try { [Console]::OutputEncoding = New-Object Text.UTF8Encoding $false } catch {}        # or a user name with an accent comes back broken
    try {
        foreach ($p in $places) {
            if (-not (Get-Command $p[0] -ErrorAction SilentlyContinue)) { continue }
            $exe = "$(& $p[0] @($p | Select-Object -Skip 1) -c $ask 2>$null)".Trim()
            if ($LASTEXITCODE -ne 0 -or -not $exe -or -not (Test-Path -LiteralPath $exe)) { continue }
            $path = $env:Path; $env:Path = "$env:SystemRoot\System32;$env:SystemRoot"         # Anaconda's can need its own window's path for these two, and the icon does not have that
            $null = & $exe -c 'import ssl, ctypes' 2>$null; $fits = $LASTEXITCODE -eq 0; $env:Path = $path
            if ($fits) { return $exe }
        }
    }
    finally { try { [Console]::OutputEncoding = $was } catch {} }
}
function Get-Python {       # one question for both ways. For this user only, so no administrator, and the Intel and AMD one also on an ARM PC, where winget would take the other
    $easy = [bool](Get-Command winget -ErrorAction SilentlyContinue)
    if (-not (Ask-Yes "Python 3.11 is missing. Install it for you alone, $(if ($easy) { 'with winget, or if that fails ' })from python.org (about 25 MB)?")) { return }
    if ($easy) {
        # without the py launcher: that one goes in for everybody on this PC, so Windows would ask for an administrator
        winget install -e --id Python.Python.3.11 --source winget --scope user --architecture x64 --custom Include_launcher=0 --accept-source-agreements --accept-package-agreements | Out-Host
        $code = $LASTEXITCODE
        Update-Path
        $exe = Find-Python
        if ($exe) { return $exe }
        if ($code -in -1978335174, -1978334961) { Stop-Here 'Whoever manages this PC does not allow winget to install Python. Ask them for Python 3.11 (64-bit), then run this again.' }
        if ($code -eq -1978335187) { Stop-Here $Stopped }           # winget's own numbers: a rule of the company, those two, and a virus scanner
        Note 'winget did not bring it. Getting it from python.org'
    }
    $own = Join-Path ([IO.Path]::GetTempPath()) ('terppilot-' + [Guid]::NewGuid().ToString('N'))          # new and empty: an installer takes parts from the folder it is started in, and that must not be one where downloads lie about
    $null = New-Item -ItemType Directory $own
    $file = Join-Path $own 'python-3.11.9-amd64.exe'
    try { Start-Python $file } finally { Remove-Item -LiteralPath $own -Recurse -Force -ErrorAction SilentlyContinue }
    return Find-Python
}
function Start-Python($file) {          # from python.org, and only if its makers signed it. Says nothing back
    if (-not (Get-File 'https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe' $file)) { return }
    $signed = Get-AuthenticodeSignature -LiteralPath $file -ErrorAction SilentlyContinue
    if (-not (Test-Path -LiteralPath $file)) { Stop-Here $Stopped }
    if ("$($signed.Status)" -ne 'Valid' -or $signed.SignerCertificate.Subject -notmatch '^CN=Python Software Foundation,') { Warn 'What came is not signed by the Python Software Foundation, so it was not started.' }
    else {
        Note 'Signed by the Python Software Foundation. Its installer shows how far it is'
        try {           # nothing for other programs: no py launcher, which would want an administrator, no .py files opened with it, no icons
            $done = Start-Process $file "/passive InstallAllUsers=0 Include_launcher=0 AssociateFiles=0 Shortcuts=0 PrependPath=0 Include_test=0 Include_doc=0 TargetDir=`"$env:LOCALAPPDATA\Programs\Python\Python311`"" -Wait -PassThru -ErrorAction Stop
            if ($done.ExitCode -eq 1625) { Stop-Here 'A rule on this PC does not allow Python to be installed without an administrator. Windows Server has it from the start, and some companies set it. Ask whoever manages this PC for Python 3.11 (64-bit), then run this again.' }
            if ($done.ExitCode -notin 0, 3010) { Warn "Python's installer did not finish. Its number for the reason: $($done.ExitCode)" }
        }
        catch {
            $why = Get-Why "$(Get-Codes $_.Exception) $($_.Exception.Message)"
            if ($why -eq $Stopped) { Stop-Here $Stopped }
            Warn $_.Exception.Message
        }
    }
}
function Get-Trust {        # pip 24.2 and newer goes by the certificates that Windows trusts, a company's own among them. Those since 23.3 can, when they are told to
    $site = Join-Path $Venv 'Lib\site-packages'
    if (-not (Test-Path -LiteralPath "$site\pip\_vendor\truststore")) { return }
    foreach ($it in Get-ChildItem -LiteralPath $site -Filter 'pip-*.dist-info') {
        if ($it.Name -match '^pip-(\d+\.\d+)' -and [version]$Matches[1] -lt [version]'24.2') { return '--use-feature=truststore' }
    }
}
function Install-Packages([string[]]$What) {        # says what is big, so that nobody thinks it hangs, and everything if it fails
    $all = New-Object 'Collections.Generic.List[string]'
    $null = New-Item -ItemType File -Force $Half
    $global:LASTEXITCODE = 1            # a program that cannot even start, because a scanner has just taken it, leaves the number of the one before it
    & $Py -m pip install --disable-pip-version-check --progress-bar off @What 2>&1 | ForEach-Object {
        $all.Add("$_")
        if ("$_" -match '^\s*Downloading (\S+?)-\d\S* \((\d[\d.]* MB)\)') { Note "$($Matches[1]), $($Matches[2])" }
        elseif ("$_" -match '^\s*Installing collected packages: (.+)') { Note "All of it is here and gets unpacked now ($(@($Matches[1] -split ',').Count) in all). Nothing moves on the screen until that is done" }
    }
    $ok = $LASTEXITCODE -eq 0
    Remove-Item -LiteralPath $Half -ErrorAction SilentlyContinue
    if ($ok) { return $true }
    $all | Where-Object { $_ -match 'error' } | Select-Object -Last 6 | ForEach-Object { Note $_ }
    $script:Why = Get-Why ($all -join "`n")
    $trust = Get-Trust
    if ($trust -and $What -notcontains $trust -and ($all -match 'CERTIFICATE_VERIFY')) {
        Note 'Trying once more with the certificates that Windows trusts. They are checked just as strictly'
        return Install-Packages (@($trust) + $What)
    }
    return $false
}

Write-Host ''
Write-Host "  TerpPilot $(Get-Content -LiteralPath (Join-Path $Root 'VERSION') -ErrorAction SilentlyContinue)".TrimEnd() -ForegroundColor Green -NoNewline; Write-Host '  Talk to your PC. It does the rest.'

# ---- can it work here at all? ----
if ($ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') { Stop-Here 'Whoever manages this PC has limited PowerShell, and this cannot work with that. Ask them to allow this folder, or use another PC.' }
if ([Environment]::OSVersion.Version.Build -lt 19041) { Stop-Here 'TerpPilot needs Windows 11, or at least Windows 10 version 2004. Run Windows Update first.' }
$chip = "$((Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Environment' -ErrorAction SilentlyContinue).PROCESSOR_ARCHITECTURE)"          # of the PC, not of this window
if ($chip -eq 'x86') { Stop-Here 'This is a 32-bit Windows, and what TerpPilot is made of exists only for 64-bit. It needs a PC with a 64-bit Windows.' }
if ($chip -eq 'ARM64') {
    if ([Environment]::OSVersion.Version.Build -lt 22000) { Stop-Here 'This PC has an ARM processor, and there only Windows 11 can run what TerpPilot is made of. Update to Windows 11 first.' }
    Note 'This PC has an ARM processor. TerpPilot is made for Intel and AMD, so Windows translates it, and it may be slower here'
}
if (-not [Environment]::Is64BitOperatingSystem) { Stop-Here 'TerpPilot needs a 64-bit Windows, and this one is 32-bit. Its parts are not made for that. Use another PC.' }
if ($Root.StartsWith('\\') -or (-not (Test-Path -LiteralPath $Venv) -and (New-Object IO.DriveInfo $Root).DriveType -eq 'Network')) { Stop-Here "This folder is on a network. Move it to this PC, for example to $User\TerpPilot, and run install.cmd there." }
$room = 105                     # the longest file inside has about 150 letters, and Windows stops at 259
if ($Root.Length -gt $room -and (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem' -ErrorAction SilentlyContinue).LongPathsEnabled -ne 1) {
    Stop-Here "The name of this folder is too long for Windows ($($Root.Length) letters, $room fit). Move it to $User\TerpPilot, for example, and run install.cmd there."
}
$test = Join-Path $Root ('.can-write-' + $PID)
try { [IO.File]::WriteAllText($test, ''); [IO.File]::Delete($test) }
catch { Stop-Here "Nothing can be written into $Root. Move the folder to $User\TerpPilot and run install.cmd there. You do not need to be an administrator." }
Set-Location -LiteralPath $Root
$me = [Security.Principal.WindowsIdentity]::GetCurrent()
if (([Security.Principal.WindowsPrincipal]$me).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {            # with somebody else's password? Then all of it would land in their account
    $desk = Get-CimInstance Win32_Process -Filter "Name='explorer.exe' and SessionId=$((Get-Process -Id $PID).SessionId)" -ErrorAction SilentlyContinue | Select-Object -First 1
    $whose = if ($desk) { (Invoke-CimMethod -InputObject $desk -MethodName GetOwner -ErrorAction SilentlyContinue).User }
    if ($whose -and $whose -ne $me.Name.Split('\')[-1]) { Stop-Here "This window runs as $($me.Name), but $whose is signed in to Windows and would not find it. Run install.cmd without 'as administrator': it does not need that." }
}
# Up to 0.4.22 an update that could not write one file left those before it new and the rest old. VERSION came last and still names the old one, CHANGELOG.md came early.
# Setup only brings the parts around the files, so it must not call such a copy ready
function Get-Mixed {
    if (Test-Path -LiteralPath (Join-Path $Root '.git')) { return }           # git knows better, and somebody who works on it may be between two versions
    $first = { param($name, $what) foreach ($line in Get-Content -LiteralPath (Join-Path $Root $name) -ErrorAction SilentlyContinue) { if ($line -match $what) { return $Matches[1] } } }
    $has, $news = (& $first 'VERSION' '^\s*(\d+(?:\.\d+)+)\s*$'), (& $first 'CHANGELOG.md' '^## (\d+(?:\.\d+)+)\s*$')
    if ($has -and $news -and $has -ne $news) { return "Some files here are of TerpPilot $has and some are of $news. An update broke off." }
    if (Test-Path -LiteralPath (Join-Path $Root '.update\half')) { return 'Some files here are of one version of TerpPilot and some of another. An update broke off.' }
}
$busy = @(Get-Process python, pythonw -ErrorAction SilentlyContinue | Where-Object { "$($_.Path)".StartsWith("$Venv\", 'OrdinalIgnoreCase') })
if ($busy) {
    $does = @(Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object { $busy.Id -contains $_.ProcessId -and $_.CommandLine -notmatch 'terppilot\.py' })
    if ($does.CommandLine -match ' -m (pip|venv) |src\\(configure|doctor|accounts)\.py') { Stop-Here 'Setup is running in another window already. Let it finish there, or close that window and run this again.' }
    if ($does) { Stop-Here 'TerpPilot is running. Right-click its icon next to the clock, choose Quit, then run this again.' }
    Stop-Here 'Another app, such as Claude or Codex, is using TerpPilot at the moment. Close that app, then run this again.'
}
if ($mixed = Get-Mixed) {
    Warn $mixed
    $how = 'Close what uses this folder and run update.cmd in it. That brings all files of one version and keeps your settings.'
    if ($env:TERPPILOT_MENDING -or -not (Ask-Yes 'Finish that update now? It needs the internet and keeps your settings')) { Stop-Here $how }
    $env:TERPPILOT_MENDING = '1'            # if that does not help, it does not begin again
    if ($env:TERPPILOT_STARTS -or $Yes) { $env:TERPPILOT_INSTALL = '-Yes' }           # start.cmd starts it itself after this, and -Yes does not start it at all
    $env:TERPPILOT_STARTS = $null
    powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Root 'get.ps1')
    exit $LASTEXITCODE
}
if (@($env:OneDrive, $env:OneDriveCommercial, $env:OneDriveConsumer | Where-Object { $_ -and $Root.StartsWith("$_\", 'OrdinalIgnoreCase') })) { Warn "OneDrive copies everything in this folder to the cloud, and thousands of files are coming. $User\TerpPilot is a better place for it." }
$drives = @($Root, $User | ForEach-Object { [IO.Path]::GetPathRoot($_) } | Where-Object { $_ -notlike '\\*' } | Select-Object -Unique)          # speech models go into the user folder
if (-not (Test-Path -LiteralPath $Venv)) {
    foreach ($d in $drives) {
        $free = (New-Object IO.DriveInfo $d).AvailableFreeSpace / 1GB
        if ($free -lt 3) { Stop-Here ('It needs about 3 GB, and drive {0} has {1:0.0} GB left. Make room, then run this again.' -f $d, $free) }
    }
}

if ([int][Net.ServicePointManager]::SecurityProtocol) { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 }       # some PCs still start with TLS 1.0, which nobody answers. 0 is: as Windows does it

# ---- a company's proxy stands in Windows' settings, where the programs below do not look ----
try {
    [Net.WebRequest]::DefaultWebProxy.Credentials = [Net.CredentialCache]::DefaultNetworkCredentials
    $way = "$([Net.WebRequest]::GetSystemWebProxy().GetProxy('https://pypi.org/'))".TrimEnd('/')
    $script:Proxied = $way -and $way -ne 'https://pypi.org'
    if ($script:Proxied -and -not $env:HTTPS_PROXY) {
        $env:HTTPS_PROXY = $way; $env:HTTP_PROXY = $way
        if (-not $env:NO_PROXY) { $env:NO_PROXY = 'localhost,127.0.0.1,::1' }
        Note "This PC goes out through a proxy, $way, and so does this setup. Claude Code and Codex may need the variable HTTPS_PROXY set to it later on"
    }
}
catch {}

# ---- a Python of its own ----
$good = $false
if ((Test-Path -LiteralPath $Py) -and -not (Test-Path -LiteralPath $Half)) { $null = & $Py -c 'import pip' 2>$null; $good = $LASTEXITCODE -eq 0 }
if (-not $good) {
    $found = Find-Python
    if (-not $found) { $found = Get-Python }
    if (-not $found) { Stop-Here "Python 3.11 is needed, next to any other Python you have. Get the 'Windows installer (64-bit)', also on a PC with an ARM processor, from https://www.python.org/downloads/release/python-3119/, click Install Now (no administrator needed), then run this again." }
    if (Test-Path -LiteralPath $Venv) { Say 'Its own Python was cut off halfway, or the one it came from is gone. Making it again' } else { Say 'Making a Python of its own, in .venv' }
    & $found -m venv --clear $Venv
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $Py)) { Stop-Here "That did not work. The lines above say why. If they say 'WinError 5' or 'Permission denied': move the folder to $User\TerpPilot and try there. Windows protects some folders, such as Documents." }
}

# ---- which parts. First, so that all questions come before the long wait ----
$configure = Join-Path $Root 'src\configure.py'
if (-not $Keep) {
    Say 'What it runs on'
    $choice = @()
    foreach ($p in @{ brain = $Brain; voice = $Voice; model = $Model; address = $Address; key = $Key; maker = $Maker }.GetEnumerator()) {
        if ($p.Value) { $choice += "--$($p.Key)"; $choice += $p.Value }
    }
    if ($Yes) { $choice += '--yes' }
    elseif (-not $choice.Count) { $choice += '--welcome' }
    & $Py $configure @choice
    if ($LASTEXITCODE -ne 0) { Stop-Here 'Nothing was changed in data/setup.toml. Do what stands above, then run this again: it goes on from here.' }
}
$uses = "$(& $Py $configure --uses)"
if ($LASTEXITCODE -ne 0) { Stop-Here "$($uses.Trim()) Correct it, or run install.cmd without -Keep and choose again." }
$uses = $uses -split '\s+'

# ---- what else is missing ----
$driver = Join-Path $env:LOCALAPPDATA 'Programs\Cua\cua-driver\bin\cua-driver.exe'
$cua = -not (Test-Path -LiteralPath $driver)
if ($cua) {
    Say 'To click and type in your apps, TerpPilot needs Cua Driver (open source, by Cua)'
    $cua = Ask-Yes 'Run its official installer, https://cua.ai/driver/install.ps1?'
    if (-not $cua) { Note 'Left out. Without it TerpPilot can talk, but not press or type anything.'; $env:TERPPILOT_HANDLESS = '1' }          # his own choice: the check at the end takes it as one
}
$accounts = Join-Path $Root 'src\accounts.py'
$plans = @{
    claude  = @{ name = 'Claude'; app = 'Claude Code'; what = 'Claude Code: your Claude plan is reached through it'; from = 'https://claude.ai/install.ps1'; page = 'https://code.claude.com/docs/en/setup'
        with = 'winget'; pack = 'install', '-e', '--source', 'winget', '--id', 'Anthropic.ClaudeCode', '--accept-source-agreements', '--accept-package-agreements' }
    chatgpt = @{ name = 'ChatGPT'; app = 'Codex'; what = 'Codex CLI: your ChatGPT plan and the live voice are reached through it'; from = 'https://chatgpt.com/codex/install.ps1'; page = 'https://learn.chatgpt.com/docs/codex/cli'
        with = 'npm.cmd'; pack = 'install', '-g', '@openai/codex' }
}
$get = @()
foreach ($who in 'claude', 'chatgpt') {
    if ($uses -notcontains $who -or "$(& $Py $accounts $who)" -ne 'missing') { continue }
    $p = $plans[$who]
    Say $p.what
    $p.easy = [bool](Get-Command $p.with -ErrorAction SilentlyContinue)
    if (Ask-Yes $(if ($p.easy) { "Install it with $($p.with.Replace('.cmd', '')), $($p.pack | Where-Object { $_ -match '[./]' }), or if that fails with its official installer, $($p.from)?" } else { "Run its official installer, $($p.from)?" })) { $get += $who }
    else { Note "Left out. TerpPilot cannot start without it: run install.cmd again for it, or to choose something else than $($p.name)." }
}
function Test-Room {         # for what the card needs, on top of the rest where that is not here yet
    foreach ($d in $drives) {
        $free = (New-Object IO.DriveInfo $d).AvailableFreeSpace / 1GB
        $need = $(if ($good) { 0 } else { 3 }) + $(if ($drives.Count -eq 1) { 2.8 } elseif ($Root.StartsWith($d, 'OrdinalIgnoreCase')) { 1.3 } else { 1.5 })
        if ($free -lt $need) {
            Warn ('Hearing with your NVIDIA card needs about {0:0.0} GB, and drive {1} has {2:0.0} GB left. So the processor does the hearing. Once there is room: install.cmd -Keep -Gpu on' -f $need, $d, $free)
            return $false
        }
    }
    return $true
}
$card = $Gpu -eq 'on'
if ($uses -contains 'ears') {
    if ($Gpu -eq 'auto' -and (Test-Path -LiteralPath (Join-Path $Venv 'Lib\site-packages\nvidia'))) { $card = $true }          # as it was
    elseif ($Gpu -eq 'auto' -and -not $Keep -and (Get-Command nvidia-smi -ErrorAction SilentlyContinue)) {
        $has = Find-Card (Get-Command nvidia-smi).Source; $mb = $has.mb
        if ($uses -contains 'home' -and $mb -ge 6000 -and $mb -lt 14000) { Say 'Speech recognition'; Note "Your card has $([Math]::Round($mb / 1024)) GB, and the model needs all of it. So the processor does the hearing. -Gpu on changes that." }
        elseif ($mb -ge 6000) { Say 'Speech recognition'; $card = (Test-Room) -and (Ask-Yes "Hear with your NVIDIA card? More accurate, about 2.8 GB more to download: 1.3 for its libraries, 1.5 for a bigger speech model. It takes 2.5 GB of the card's memory") }
        elseif ($has.old) { Say 'Speech recognition'; Note 'Your NVIDIA card is older than the GTX 10 series and cannot do it. So the processor does the hearing.' }
        elseif ($has.silent) { Say 'Speech recognition'; Note 'The driver of your NVIDIA card does not answer. So the processor does the hearing. Restart the PC, then install.cmd -Keep -Gpu on changes that.' }
    }
    elseif ($card -and -not (Test-Path -LiteralPath (Join-Path $Venv 'Lib\site-packages\nvidia')) -and -not (Test-Room)) { $card = $false }
}
if (-not (Test-Path "$env:SystemRoot\System32\msvcp140_1.dll")) {        # speech recognition is built with it, and a new Windows does not have it. With typing only as well: its package comes along, and the voice can be switched on later
    Say "Microsoft's Visual C++ runtime: speech recognition needs it"
    if (Get-Command winget -ErrorAction SilentlyContinue) { Note 'It goes in for the whole PC, so Windows asks for an administrator, in a window of its own. If nobody here can say yes to that, answer no' }
    Get-Program 'Microsoft.VCRedist.2015+.x64' "Microsoft's Visual C++ runtime"
    if (-not (Test-Path "$env:SystemRoot\System32\msvcp140_1.dll")) { Warn 'Not there yet. If the check at the end cannot load speech recognition, install https://aka.ms/vs/17/release/vc_redist.x64.exe' }
}

# ---- and now everything that takes time ----
$libraries = $uses -contains 'ears' -and $card -and -not (Test-Path -LiteralPath (Join-Path $Venv 'Lib\site-packages\nvidia'))
# Its window. Straight from Electron's own releases, checked against the list next to it. ELECTRON_MIRROR is another place to get it from, as with npm
$electron = Join-Path $Root 'src\shell\node_modules\electron'
$want = "$((Get-Content -LiteralPath (Join-Path $Root 'src\shell\package.json') -Raw | ConvertFrom-Json).devDependencies.electron)".TrimStart('^', '~')
$have = if (Test-Path -LiteralPath "$electron\dist\electron.exe") { "$(Get-Content -LiteralPath "$electron\dist\version" -ErrorAction SilentlyContinue)".Trim().TrimStart('v') }
$behind = Join-Path $Venv 'old window'       # there while the window is older than it should be: get.ps1 does not call that set up to the end
Remove-Item -LiteralPath $behind -ErrorAction SilentlyContinue
$window = $have -ne $want           # an update may ask for a newer one, for its security fixes
$script:At = 0
$Of = 1 + [int]$cua + $get.Count + [int]$libraries + [int]($uses -contains 'ears') + [int]$window
function Step($text) { $script:At++; Say "$At of $Of. $text" }

if ($window) {          # it only waits for the network, so it comes while the rest goes in, and is unpacked at the end
    $name = "electron-v$want-win32-x64.zip"
    $from = "$(if ($env:ELECTRON_MIRROR) { $env:ELECTRON_MIRROR.TrimEnd('/') } else { 'https://github.com/electron/electron/releases/download' })/v$want"
    $zip = "$electron\$name.part"
    $null = New-Item -ItemType Directory -Force $electron
    Get-ChildItem -LiteralPath $electron -Filter '*.part' | Where-Object { $_.Name -ne "$name.part" } | Remove-Item -Force -ErrorAction SilentlyContinue
    $coming = Start-Fetch "$from/$name" $zip
}

$long = if ($uses -notcontains 'ears') { 3 } elseif ($card) { 15 } else { 10 }          # as measured on new PCs, results/2026-12-23-setup-github.json. The one for a card is reckoned, from its 2.8 GB more
Say "$(if (-not $Yes) { 'No more questions until it is done. ' })$(if ($good) { "Much of it is here already, so it takes less than the $long minutes of a first time" } else { "It takes about $long minutes on a fast connection" })"

Step 'Python packages. The first time that is a few hundred MB, so it takes some minutes'
if (-not (Install-Packages @('-r', (Join-Path $Root 'requirements.txt')))) { Stop-Here $Why }
Note 'done'

if ($cua) {
    Step 'Cua Driver'
    $their = $env:CUA_DRIVER_RS_VERSION
    if (-not $their) { $env:CUA_DRIVER_RS_VERSION = '0.85.0' }         # the one this version was tested with: a newer one may do things another way overnight
    Start-Theirs 'cua-driver' 'https://cua.ai/driver/install.ps1' 'https://cua.ai/docs/cua-driver' @('-NoAutoStart', '-NoConnect', '-NoTest')         # TerpPilot starts it when it needs it, and nobody said yes to adding it to Claude Code, Codex and Cursor
    if (-not $their) { Remove-Item Env:CUA_DRIVER_RS_VERSION -ErrorAction SilentlyContinue }
    if (-not $their -and $Came -and -not $script:Blocked -and -not (Get-Known) -and -not (Test-Path -LiteralPath $driver)) {         # another version comes the same way: where that is closed, it would not help
        Note "$(if ($Told -match '\(404\)|\b404 Not Found') { 'That version is not there any more' } else { 'That version did not go in' }). Trying the newest one"
        Start-Theirs 'cua-driver' 'https://cua.ai/driver/install.ps1' 'https://cua.ai/docs/cua-driver' @('-NoAutoStart', '-NoConnect', '-NoTest')
    }
    if (Test-Path -LiteralPath $driver) {
        Note 'done. By its own defaults it sends Cua anonymous usage counts, never what is on your screen. To stop that: cua-driver telemetry disable'
    }
    else { if ($why = Get-Known) { Warn $why }; Warn "It is not there yet. $Page" }
}

# What came along and nobody here loads, about 70 MB: the windows' own menus in 50 languages, and OpenCV's reader for video files. If one stays, that is no harm
Get-ChildItem -LiteralPath "$electron\dist\locales" -Filter '*.pak' -ErrorAction SilentlyContinue | Where-Object { $_.Name -ne 'en-US.pak' } | Remove-Item -Force -ErrorAction SilentlyContinue
Get-ChildItem -LiteralPath (Join-Path $Venv 'Lib\site-packages\cv2') -Filter 'opencv_videoio_ffmpeg*.dll' -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue
try { & $Py -m compileall -q -x node_modules (Join-Path $Root 'src') 2>&1 | Out-Null } catch {}           # or the first start does it, while he waits

$env:CODEX_NON_INTERACTIVE = '1'        # or its installer asks whether to start Codex right away
foreach ($who in $get) {
    $p = $plans[$who]; $pack = $p.pack
    Step $p.app
    if ($p.easy) { & $p.with @pack | Out-Host; Update-Path }
    if ("$(& $Py $accounts $who)" -ne 'missing') { Note 'done'; continue }
    if ($p.easy) { Note 'That did not work. Its official installer is next' }
    Start-Theirs $who $p.from $p.page
    Update-Path
    if ("$(& $Py $accounts $who)" -eq 'missing') { if ($why = Get-Known) { Warn $why }; Warn "It is not there yet. $Page" } else { Note 'done' }
}

if ($uses -contains 'ears') {
    if ($libraries) {
        Step 'Libraries for speech recognition on your NVIDIA card (about 1.3 GB)'
        $card = Install-Packages @('nvidia-cublas-cu12', 'nvidia-cudnn-cu12>=9,<10')
        if ($card) { Note 'done' } else { Warn $Why; Note 'Until then the processor does the hearing. install.cmd -Keep -Gpu on tries again.' }
    }
    Step 'Speech recognition models (from Hugging Face)'
    $more = @(if ($Gpu -ne 'auto') { '--device' })          # said outright, so it goes into the settings too
    & $Py $configure --ears $(if ($card) { 'gpu' } else { 'cpu' }) @more
}

if ($window) {
    Step 'The window (Electron, about 160 MB). It has been downloading since the first step'
    Remove-Item -LiteralPath "$electron\new" -Recurse -Force -ErrorAction SilentlyContinue
    $null = New-Item -ItemType Directory -Force "$electron\new"
    try {
        if ((Wait-Fetch $coming) -and (Get-File "$from/SHASUMS256.txt" "$electron\new\sums.txt")) {
            $right = {
                $sum = (Get-FileHash -LiteralPath $zip -Algorithm SHA256 -ErrorAction Stop).Hash         # one that cannot be read has no sum, and is not right
                $sum -and (Select-String -LiteralPath "$electron\new\sums.txt" -SimpleMatch "$sum *$name" -Quiet)
            }
            $fine = & $right
            if (-not $fine -and $coming.resumed) {          # two halves that do not fit together. Once more, from the beginning
                Note 'The part from before does not fit. Getting all of it again'
                Remove-Item -LiteralPath $zip -Force -ErrorAction Stop
                $coming = Start-Fetch "$from/$name" $zip
                if (Wait-Fetch $coming) { $fine = & $right }
            }
            if (-not $fine) {
                if ($coming.ok) { Remove-Item -LiteralPath $zip -Force -ErrorAction SilentlyContinue; throw 'What came is not what Electron published. Run this again.' }
            }
            else {
                Add-Type -AssemblyName System.IO.Compression.FileSystem
                [IO.Compression.ZipFile]::ExtractToDirectory($zip, "$electron\new\dist")
                if (Test-Path -LiteralPath "$electron\dist") { Remove-Item -LiteralPath "$electron\dist" -Recurse -Force -ErrorAction Stop }
                Move-Item -LiteralPath "$electron\new\dist" "$electron\dist" -ErrorAction Stop
                Remove-Item -LiteralPath $zip -Force -ErrorAction SilentlyContinue
            }
        }
    }
    catch { Warn "$($_.Exception.Message)" }
    Remove-Item -LiteralPath "$electron\new" -Recurse -Force -ErrorAction SilentlyContinue
    if (Test-Path -LiteralPath "$electron\dist\electron.exe") {
        if ("$(Get-Content -LiteralPath "$electron\dist\version" -ErrorAction SilentlyContinue)".Trim().TrimStart('v') -eq $want) { Note 'done' }
        else { $null = New-Item -ItemType File -Force $behind; Note 'The one from before stays, and works. install.cmd -Keep tries again.' }
    }
    else { Note 'Not there. TerpPilot opens in Edge instead: it works, but without drawing on the screen. install.cmd -Keep tries again.'; if (Test-Path -LiteralPath $zip) { Note 'What has come of it so far stays, and it goes on from there.' } }
}

# ---- the icon ----
# Signing in is not asked for here: the app does that with a button, goes on by itself when it is done, and notices when it was not
$start = Join-Path $Root 'src\start.py'
$starts = Join-Path $Venv 'Scripts\pythonw.exe'
function Get-Icon($folder) {        # what the icon in there starts, or nothing without one
    if (-not $folder -or -not (Test-Path -LiteralPath (Join-Path $folder 'TerpPilot.lnk'))) { return }
    try { return "$((New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $folder 'TerpPilot.lnk')).TargetPath) " } catch { return ' ' }
}
function Set-Icon($folder) {
    try {
        $link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $folder 'TerpPilot.lnk'))
        $link.TargetPath = $starts
        $link.Arguments = '-E "' + $start + '"'         # not what another Python has set for all of them
        $link.WorkingDirectory = $Root
        $link.IconLocation = Join-Path $Root 'src\terppilot.ico'
        $link.Save()
        return $true
    }
    catch { return $false }
}
$places = @{}                       # where an icon of this copy is now
foreach ($where in 'Programs', 'Desktop') {
    $folder = [Environment]::GetFolderPath($where)
    $old = "$(Get-Icon $folder)"; $other = $old.Trim() -and $old.Trim() -ne $starts -and (Test-Path -LiteralPath $old.Trim())         # a second copy of TerpPilot, which is still there
    # The Start menu always has one, because that is where people look. On the desktop -Keep only repairs: he may have thrown it away
    $new = -not $old
    if (($where -eq 'Programs' -or $old -or $Shortcut) -and -not ($other -and ($Keep -or ($where -eq 'Desktop' -and -not $Shortcut)))) {
        $places[$where] = Set-Icon $folder
        if ($new -and $places[$where]) { Note "TerpPilot has an icon $(if ($where -eq 'Programs') { 'in your Start menu' } else { 'on your desktop' }) now. remove.cmd takes it away again" }
    }
}
if ($Shortcut -and -not $places.Desktop) { Warn 'The icon could not be put on your desktop.' }
$how = if ($places.Programs) { 'press the Windows key, type TerpPilot and press Enter' } elseif ($places.Desktop) { 'double-click TerpPilot on your desktop' } else { "double-click start.cmd in $Root" }

# ---- does all of it work, and what is the one next thing? ----
function Test-Health {              # shows what doctor.py says while it says it, and gives the first thing that is missing. A sign-in is not: the app asks for that
    $said = New-Object 'Collections.Generic.List[string]'; $end = $false
    $was = [Console]::OutputEncoding
    try { [Console]::OutputEncoding = New-Object Text.UTF8Encoding $false } catch {}
    $global:LASTEXITCODE = 1            # stays if it cannot even start: that is never a "Ready"
    # Setup and update run the same long, two-turn local model check as a clean install.
    # A CPU-only PC may need several minutes to read the first request.
    & $Py (Join-Path $Root 'src\doctor.py') --patience 720 | ForEach-Object {
        $said.Add("$_")
        if ("$_" -match '^    (Do this first, for: |All that )') { $end = $true }          # its last words are for somebody who runs it alone. Here the ones below say it
        if (-not $end) { Write-Host $_ }
    }
    $script:ok = $LASTEXITCODE      # 0 all there, 2 only a sign-in is missing
    try { [Console]::OutputEncoding = $was } catch {}
    foreach ($first in '^    Do this first, for: (.+)', '^\s+FIX\s+(?!Signed in to )(\S.*)') {          # it knows best what comes first: the line that failed first may only be a consequence
        for ($i = 0; $i -lt $said.Count; $i++) {
            if ($said[$i] -match $first) { return @{ what = $Matches[1].Trim(); fix = "$($said[$i + 1])".Trim() } }
        }
    }
}
while ($true) {
    Say 'Health check'
    $gap = Test-Health
    Write-Host ''
    if ($ok -in 0, 2) { break }
    Write-Host '  Almost. This is what to do next:' -ForegroundColor Yellow
    $again = $gap.fix -match 'install\.cmd -Keep(?: -Gpu (on|off))?'
    $hear = if ($again) { $Matches[1] }
    if (-not $gap) { Warn 'Run install.cmd -Keep in this folder. If it ends here again, docs\PROBLEMS.md helps.' }
    else {
        Warn $gap.what
        $held = $again -and $script:Blocked -and $gap.what -match 'Cua|Claude|Codex'            # trying the same once more is not for us to offer then
        if ($held) { Warn "$Stopped docs\PROBLEMS.md says what you can do." }
        else { Warn $gap.fix }
        if ($again -and -not $held -and -not $Yes -and (Ask-Yes 'Do that now? Your settings stay')) {
            $more = @{ Keep = $true }
            if ($hear) { $more.Gpu = $hear }
            & $PSCommandPath @more
            exit $LASTEXITCODE
        }
        if (-not $again -and -not $Yes -and (Ask-Yes 'Is that done? Then it looks again')) { continue }
    }
    Note 'Later: install.cmd -Keep looks again and leaves your settings alone.'
    Note 'Stuck? This makes a short report without private things, for asking: .venv\Scripts\python src\doctor.py --report'
    Write-Host ''
    exit 1
}
$voice = "$(& $Py -c 'import sys; sys.path.insert(0, sys.argv[1]); import parts; print(parts.read()[sys.argv[2]][sys.argv[3]])' (Join-Path $Root 'src') voice use)"
$first = "$(if ($ok -eq 2) { 'click Sign in on it, then ' })press $(if ($voice -eq 'none') { 'Ctrl+Alt+K and type' } else { 'Ctrl+Alt+L and say' }): Open YouTube"
Write-Host "  Ready$(if ($ok -eq 2) { ', except for signing in' })." -ForegroundColor Green
$goes = $false
if ($env:TERPPILOT_STARTS) {         # update.cmd and start.cmd start it themselves after this, so nobody is asked twice
    Write-Host "  When its small bar is at the bottom of your screen, $first" -ForegroundColor Green
    Note "Later on: $how."
    Write-Host ''
    exit 0
}
if (-not $Yes -and (Ask-Yes 'Start it now?')) {
    try { Start-Process $starts "`"$start`"" -ErrorAction Stop; $goes = $true }         # in this folder already. Said outright, the older PowerShell reads a [ ] in its name as a pattern and finds nothing
    catch { Warn "It did not start: $($_.Exception.Message)" }
}
Write-Host ''
if ($goes) {
    Write-Host '  It is starting. In a few seconds a small bar comes up at the bottom of your screen.' -ForegroundColor Green
    Write-Host "  When it is there, $first" -ForegroundColor Green
    Note "Next time: $how."
}
else { Write-Host "  To start it, $how." -ForegroundColor Green; Write-Host "  A small bar comes up at the bottom of your screen. When it is there, $first" -ForegroundColor Green }
Write-Host ''
exit 0
