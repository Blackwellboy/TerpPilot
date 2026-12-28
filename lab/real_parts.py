"""The parts of real_test.py: what is prepared on Windows, what TerpPilot is asked, and what Windows has to say afterwards.

A part does nothing by itself. It only tells t what to do: in a run t does it, and in the list t only writes it down, so the list cannot leave anything out.
    t.do(what, command)                     prepares something, as administrator
    t.ask(words, no=True, steps=[...])      says it to TerpPilot. steps: what the missing model answers, one list for each time it is asked. no: the answer to TerpPilot's question
    t.fact(what, command, pattern, wait)    asks Windows until the whole answer fits. t.still(...): it fits, and stays so
"""
PARTS = {}
APP, SHELL = "OnlyTerp.TerpPilot", r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"


def part(f):
    PARTS[f.__name__] = f
    return f


# ---- how Windows is asked. Nothing here goes through TerpPilot ---------------------
UNINSTALL = r"Microsoft\Windows\CurrentVersion\Uninstall\*"


def installed(name):
    return (rf"$x = Get-ItemProperty HKLM:\SOFTWARE\{UNINSTALL}, HKLM:\SOFTWARE\WOW6432Node\{UNINSTALL}, HKCU:\SOFTWARE\{UNINSTALL} -EA 0 | Where-Object DisplayName -like '{name}*' | "
            "ForEach-Object { \"$($_.DisplayName), version $($_.DisplayVersion)\" }; $x = $x -join ' and '; if ($x) { $x } else { 'not installed' }")


def winget(id, more=""):
    return f"winget install -e --id {id} {more} --source winget --silent --accept-source-agreements --accept-package-agreements --disable-interactivity | Select-Object -Last 3"


def toasts(app, which, more=""):
    """The texts of notifications, from Windows' own list of them."""
    return (f"{WINRT}; $m = [Windows.UI.Notifications.ToastNotificationManager]; $id = '{app}'; $x = @({which} | Where-Object {{ $_ }}); "
            f"if ($x) {{ ($x | ForEach-Object {{ {more}(@($_.Content.GetElementsByTagName('text') | ForEach-Object InnerText) -join ' | ') }}) -join ' and ' }} else {{ 'none' }}")


WINRT = "[void][Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]; [void][Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom, ContentType = WindowsRuntime]"
PLUS, SPOOLER = installed("Notepad++"), "\"$((Get-Service Spooler).Status)\""
SINCE = f"$now = & {{ {PLUS} }}; if ($now -eq '<old>') {{ \"still $now\" }} else {{ \"now $now\" }}"          # <old>: what t.keep("old", ...) got
POLICY = r"HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System"
CONSENT = "if (Get-Process consent -EA 0) { 'Windows is asking' } else { 'Windows is not asking' }"
SPARE = "Get-NetAdapter -Name 'vEthernet*' -EA 0 | Sort-Object Name | Select-Object -First 1"
SAVES = (rf"$g = ({SPARE}).InterfaceGuid; $k = Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{{4d36e972-e325-11ce-bfc1-08002be10318}}' -EA 0 | Where-Object {{ $_.GetValue('NetCfgInstanceId') -eq $g }}; "
         "if (-not $k) { 'has no such setting'; return }; $v = $k.GetValue('PnPCapabilities'); if ($null -eq $v) { 'may be switched off' } elseif ($v -band 8) { 'stays on' } else { \"may be switched off, $v\" }")
SHOWN = r"""Add-Type -Namespace T -Name S -MemberDefinition '[StructLayout(LayoutKind.Sequential, CharSet=CharSet.Unicode)] public struct I { public IntPtr a; public int b; public uint c;
[MarshalAs(UnmanagedType.ByValTStr, SizeConst=260)] public string name; [MarshalAs(UnmanagedType.ByValTStr, SizeConst=80)] public string kind; }
[DllImport("shell32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr SHGetFileInfo(string p, uint a, ref I i, uint n, uint f);'
$i = New-Object T.S+I; [void][T.S]::SHGetFileInfo("$env:PUBLIC\real probe.txt", 0, [ref]$i, [Runtime.InteropServices.Marshal]::SizeOf($i), 0x200); $i.name"""
QUIET = """Add-Type -Namespace T -Name N -MemberDefinition '[DllImport("ntdll.dll")] public static extern int NtQueryWnfStateData(ref ulong s, IntPtr t, IntPtr x, out uint stamp, out uint value, ref uint size);'
$s = [uint64]0x0D83063EA3BF1C75; $a = [uint32]0; $v = [uint32]0; $n = [uint32]4; $r = [T.N]::NtQueryWnfStateData([ref]$s, [IntPtr]::Zero, [IntPtr]::Zero, [ref]$a, [ref]$v, [ref]$n)
if ($r) { "Windows does not say, error $r" } else { @('off', 'priority only', 'alarms only')[$v] }"""
RIGHT = """Add-Type -Namespace T -Name M -MemberDefinition '[DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y); [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, UIntPtr e);
[DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr FindWindow(string c, string t); [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h); [DllImport("user32.dll")] public static extern void keybd_event(byte k, byte s, uint f, UIntPtr e);'
(New-Object -ComObject Shell.Application).MinimizeAll(); Start-Sleep 2; $z = [UIntPtr]::Zero; [void][T.M]::SetCursorPos(500, 400); [T.M]::mouse_event(8, 0, 0, 0, $z); [T.M]::mouse_event(16, 0, 0, 0, $z); Start-Sleep 2
$h = [T.M]::FindWindow('#32768', [NullString]::Value); if ($h -ne [IntPtr]::Zero -and [T.M]::IsWindowVisible($h)) { 'the old menu is open' } else { 'the old menu is not there' }; [T.M]::keybd_event(27, 0, 0, $z); [T.M]::keybd_event(27, 0, 2, $z)"""


# ---- programs ----------------------------------------------------------------------
@part
def install(t):
    """A new program: a no leaves it out, a yes brings it in."""
    t.fact("Notepad++ before", PLUS, "not installed")
    t.ask("install Notepad++", no=True)
    t.still("Notepad++", PLUS, "not installed")
    t.ask("install Notepad++")
    t.fact("Notepad++", PLUS, r"Notepad\+\+.*version \d.*", 300)


@part
def update(t):
    """An old version becomes the newest one, after a yes."""
    t.do("puts an older Notepad++ on the PC", r"$v = @(winget show -e --id Notepad++.Notepad++ --versions --source winget --accept-source-agreements | Where-Object { $_ -match '^\d+(\.\d+)+\s*$' })[4].Trim(); " + winget("Notepad++.Notepad++", "--version $v"))
    t.fact("Notepad++ before", PLUS, r"Notepad\+\+.*")
    t.keep("old", PLUS)
    newer = [[dict(do="program", act="update", name="Notepad++")], [dict(do="done", say="It is on its way.")]]         # "update" and a name can be about anything, so that one is for the model
    t.ask("update Notepad++", no=True, steps=newer)
    t.still("Notepad++", SINCE, "still .*")
    t.ask("update Notepad++", steps=newer)
    t.fact("Notepad++", SINCE, r"now Notepad\+\+.*", 300)


@part
def remove(t):
    """A program goes, after a yes."""
    t.do("puts Notepad++ on the PC", winget("Notepad++.Notepad++"))
    t.fact("Notepad++ before", PLUS, r"Notepad\+\+.*")
    t.ask("uninstall Notepad++", no=True)
    t.still("Notepad++", PLUS, r"Notepad\+\+.*")
    t.ask("uninstall Notepad++")
    t.fact("Notepad++", PLUS, "not installed", 180)


@part
def halt(t):
    """Stop, while a big program is still being downloaded."""
    runs = "if (Get-CimInstance Win32_Process -Filter \"Name='winget.exe'\" | Where-Object CommandLine -match ' install ') { 'winget is at work on it' } else { 'winget has ended' }"         # it is also asked what there is, and that is no download
    t.do("makes Windows download slowly, so there is time to stop", r"$k = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization'; $null = New-Item -Force $k; Set-ItemProperty $k DOMaxForegroundDownloadBandwidth 2048 -Type DWord; Restart-Service DoSvc -Force -EA 0; 'done'")
    t.ask("install LibreOffice")
    t.fact("the download has begun", runs, "winget is at work on it", 90)
    t.ask("stop the installation")
    t.fact("the download", runs, "winget has ended", 30)
    t.still("LibreOffice", installed("LibreOffice"), "not installed", 60)


# ---- repairs -------------------------------------------------------------------------
@part
def printer(t):
    """The print service was stopped: a no, then a yes."""
    t.do("stops the print service", "Stop-Service Spooler -Force; " + SPOOLER)
    t.ask("fix my printer", no=True)
    t.still("the print service", SPOOLER, "Stopped")
    t.ask("fix my printer")
    t.fact("the print service", SPOOLER, "Running", 60)


@part
def question(t):
    """The same repair where Windows itself asks for the administrator. Nobody ever answers that question here: first comes a stop, then nothing at all."""
    t.do("stops the print service, and lets Windows ask before every administrator step", f"Stop-Service Spooler -Force; Set-ItemProperty '{POLICY}' ConsentPromptBehaviorAdmin 2; Set-ItemProperty '{POLICY}' PromptOnSecureDesktop 1; {SPOOLER}")
    t.ask("fix my printer", leave=True)
    t.fact("its own question", CONSENT, "Windows is asking", 40)
    t.stop()
    t.still("the print service after the stop", SPOOLER, "Stopped")
    t.fact("its own question ends by itself", CONSENT, "Windows is not asking", 180)
    t.still("the print service", SPOOLER, "Stopped")
    t.ask("fix my printer", leave=True)
    t.fact("its own question", CONSENT, "Windows is asking", 40)
    t.fact("its own question ends by itself", CONSENT, "Windows is not asking", 180)
    t.still("the print service, when nobody answers", SPOOLER, "Stopped")


@part
def network(t):
    """A network card that is off, and one that Windows may switch off to save power. These machines have no Wi-Fi, so TerpPilot is shown a spare network card as its Wi-Fi card."""
    state = f"\"$(({SPARE}).Status)\""
    t.do("makes a spare network card if there is none", f"if (-not ({SPARE})) {{ try {{ $null = New-VMSwitch -Name spare -SwitchType Internal -EA Stop }} catch {{ docker network create -d nat spare }} }}; ({SPARE}).Name")
    t.do("switches the spare card off", f"{SPARE} | Disable-NetAdapter -Confirm:$false; {state}")
    t.stand("the spare network card is the Wi-Fi card", card=True)
    t.ask("fix my wifi", no=True)
    t.still("the spare card", state, "Disabled")
    t.ask("fix my wifi")
    t.fact("the spare card", state, "Up", 60)
    t.only("the power saving of the spare card", SAVES, "(?!has no such setting).+", "the spare network card of this machine is one that Windows never switches off")
    t.stand("the connection was lost an hour ago", card=True, lost=True)
    t.ask("fix my wifi", no=True)
    t.still("the power saving of the spare card", SAVES, "may be switched off.*")
    t.ask("fix my wifi")
    t.fact("the power saving of the spare card", SAVES, "stays on", 60)
    t.fact("the spare card", state, "Up", 60)
    t.ask("undo that")
    t.fact("the power saving after undo", SAVES, "may be switched off.*", 60)


@part
def updates(t):
    """The update service that somebody switched off, and an update whose download is broken."""
    how = "$s = Get-Service wuauserv; \"$($s.Status), $($s.StartType)\""
    where = r"""$x = (Get-ChildItem "$env:SystemRoot\SoftwareDistribution" -Recurse -Filter broken.cab -EA 0).Directory.Name; if ($x) { "in $x" } else { 'gone' }"""
    t.do("switches the update service off", "Set-Service wuauserv -StartupType Disabled; Stop-Service wuauserv -Force; " + how)
    t.ask("windows update fails", no=True)
    t.still("the update service", how, "Stopped, Disabled")
    t.ask("windows update fails")
    t.fact("the update service", how, "(Running|Stopped), Manual", 90)
    t.do("lays a file among the update downloads", r"""$d = "$env:SystemRoot\SoftwareDistribution\Download"; $null = New-Item -ItemType Directory -Force $d; Set-Content "$d\broken.cab" broken; """ + where)
    t.stand("an update failed an hour ago because its download is damaged", broken=True)
    t.ask("windows update fails", no=True)
    t.still("the broken download", where, "in Download")
    t.ask("windows update fails")
    t.fact("the broken download", where, r"in Download\.old-[\d-]+", 120)


# ---- what other programs show and take ------------------------------------------------
@part
def terminal(t):
    """A command in Windows Terminal: it is typed only after a yes."""
    there = r"if (Test-Path $env:PUBLIC\from-terminal) { 'the folder is there' } else { 'no folder' }"
    typed = [[dict(do="type", text="mkdir %PUBLIC%\\from-terminal\n"), dict(do="look")], [dict(do="done", say="I ran the command.")]]
    typed.append(typed[-1])  # No folder listing in the terminal. Only the independent disk check can prove it.
    t.do("which Windows Terminal is here", "(Get-AppxPackage Microsoft.WindowsTerminal).Version; (Get-Command wt.exe -EA 0).Source")
    t.start("Windows Terminal", ["wt.exe", "cmd.exe", "/d", "/k", "title real terminal"], title="real terminal")
    t.ask("make a folder in this terminal", no=True, steps=typed)
    t.still("the folder", there, "no folder")
    t.ask("make a folder in this terminal", steps=typed, expect="unproven")
    t.fact("the folder", there, "the folder is there", 20)


@part
def notes(t):
    """A notification of another program: TerpPilot reads it only once it may."""
    word, has = t.word(), toasts(SHELL, "$m::History.GetHistory($id)")
    t.do("lets programs read notifications in Windows' own settings, which is on in a usual Windows", r"""$k = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\userNotificationListener'
$null = New-Item -Force $k, "$k\NonPackaged"; Set-ItemProperty $k Value Allow; Set-ItemProperty "$k\NonPackaged" Value Allow; (Get-ItemProperty $k).Value""")
    t.do("shows a notification", f"""{WINRT}; $x = New-Object Windows.Data.Xml.Dom.XmlDocument
$x.LoadXml('<toast><visual><binding template="ToastGeneric"><text>Maya</text><text>The parcel is at {word}</text></binding></visual></toast>')
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{SHELL}').Show([Windows.UI.Notifications.ToastNotification]::new($x))""")
    t.fact("its list of notifications", has, f".*{word}.*", 20)
    t.ask("read my Windows notifications")
    t.heard("while the setting is off", has, word, False)
    t.set("Read my notifications is on", inbox=True)
    t.ask("read my Windows notifications")
    t.heard("while the setting is on", has, word, True)


@part
def alarm(t):
    """An alarm that rings although TerpPilot was closed."""
    t.ask(f"set an alarm for {t.clock(4)}")
    t.fact("what is planned", toasts(APP, "$m::CreateToastNotifier($id).GetScheduledToastNotifications()", "$_.DeliveryTime.LocalDateTime.ToString('HH:mm') + ' ' + "), r"\d\d:\d\d .+")
    t.close()
    t.fact("what has rung", toasts(APP, "$m::History.GetHistory($id)"), "(?!none$).+", 330)
    t.picture("rings")


@part
def quiet(t):
    """Do Not Disturb while OBS is live, and off again afterwards. A small program that is only called obs64.exe writes the line that OBS writes."""
    log, live = r"$env:APPDATA\obs-studio\logs\2026-01-01 10-00-00.txt", "==== Streaming {} ==============="
    t.do("starts a stand-in for OBS", r"""$d = "$env:PUBLIC\obs-studio\bin\64bit"; $null = New-Item -ItemType Directory -Force $d, "$env:APPDATA\obs-studio\logs"
Add-Type -TypeDefinition 'class P { static void Main() { System.Threading.Thread.Sleep(1500000); } }' -OutputAssembly "$d\obs64.exe" -OutputType WindowsApplication; Start-Process "$d\obs64.exe"; """ + f"Set-Content \"{log}\" '10:00:00.000: OBS'")
    t.stand("Do Not Disturb is off at the start, which it is not on these machines", loud=True)
    t.fact("Do Not Disturb before", QUIET, "off")
    # Add-Content requests an exclusive handle. OBS writes while TerpPilot reads.
    def mark(what, at, event):
        line = f"10:00:0{at}.000: {live.format(event)}"
        t.do(what, f'[IO.File]::AppendAllText("{log}", "{line}`r`n")')
        t.fact("OBS wrote " + event, f'Get-Content -LiteralPath "{log}" -Tail 1', line.replace(".", r"\."))
    mark("OBS goes live", 1, "Start")
    t.fact("Do Not Disturb while live", QUIET, "priority only", 60)
    mark("OBS stops", 2, "Stop")
    t.fact("Do Not Disturb afterwards", QUIET, "off", 60)


# ---- Windows' own settings ---------------------------------------------------------------
@part
def explorer(t):
    """File endings and the old right-click menu, and both back again."""
    again = "Stop-Process -Name explorer -Force; Start-Sleep 6; if (-not (Get-Process explorer -EA 0)) { Start-Process explorer; Start-Sleep 6 }"
    t.do("hides file endings, as on a new PC, and makes a file to look at", r"""Set-ItemProperty HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced HideFileExt 1; Set-Content "$env:PUBLIC\real probe.txt" x""")
    t.fact("the file's name before", SHOWN, "real probe")
    t.ask("show file endings")
    t.fact("the file's name", SHOWN, r"real probe\.txt")
    t.ask("undo that")
    t.fact("the file's name after undo", SHOWN, "real probe")
    t.do("which menu a right click brings now", RIGHT)
    t.ask("bring back the old right-click menu")
    t.do("starts the desktop again", again)
    t.fact("a right click on the desktop", RIGHT, "the old menu is open")
    t.picture("old-menu")
    t.ask("undo that")
    t.fact("what was written for the old menu", r"if (Test-Path 'HKCU:\Software\Classes\CLSID\{86ca1aa0-34aa-4e8b-a509-50c905bae2a2}\InprocServer32') { 'still there' } else { 'gone' }", "gone")


@part
def later(t):
    """A backup that Windows' own scheduler starts, also while TerpPilot is closed."""
    tasks = "$x = Get-ScheduledTask -EA 0 | Where-Object TaskPath -like '*TerpPilot*' | ForEach-Object { \"$($_.TaskPath)$($_.TaskName) next at $((Get-ScheduledTaskInfo $_).NextRunTime)\" }; $x = $x -join ' and '; if ($x) { $x } else { 'no task' }"
    copies = r"$x = Get-ChildItem $env:PUBLIC\copies -Recurse -Filter plan.txt -EA 0 | ForEach-Object { Get-Content $_.FullName }; if ($x) { $x } else { 'no copy' }"
    t.needs("backup")
    t.do("makes a folder to back up", r"$d = [Environment]::GetFolderPath('MyDocuments'); $null = New-Item -ItemType Directory -Force $d, $env:PUBLIC\copies; Set-Content $d\plan.txt 'the plan of today'")
    words, at = f"back up my documents to {t.public('copies')} every day at {t.clock(5)}", t.clock(5, True)
    steps = lambda: [[dict(do="backup", what="documents", to=t.public("copies"), days="daily", at=at)], [dict(do="done", say="It is planned.")]]
    t.ask(words, no=True, steps=steps())
    t.still("its scheduler", tasks, "no task")
    t.ask(words, steps=steps())
    t.fact("its scheduler", tasks, ".*TerpPilot.*next at .*")
    t.close()
    t.fact("the copy, made while TerpPilot was closed", copies, "the plan of today", 420)
    t.open()
    t.ask("stop my backup")
    t.fact("its scheduler after the stop", tasks, "no task", 30)
    t.still("the copy", copies, "the plan of today")


# ---- in programs ---------------------------------------------------------------------------
@part
def pdf(t):
    """A text from Notepad through Windows' print window into a PDF."""
    made = r"""$f = "$env:PUBLIC\real.pdf"; if (Test-Path $f) { $b = [IO.File]::ReadAllBytes($f); [Text.Encoding]::ASCII.GetString($b, 0, 5) + " $($b.Length) bytes" } else { 'no file' }"""
    t.do("makes Windows' PDF printer the usual one, and a text to print", r"""$null = Enable-WindowsOptionalFeature -Online -NoRestart -FeatureName Printing-PrintToPDFServices-Features -EA 0
(New-Object -ComObject WScript.Network).SetDefaultPrinter('Microsoft Print to PDF'); Set-Content "$env:PUBLIC\letter.txt" 'A letter for the real printer test'; (Get-CimInstance Win32_Printer | Where-Object Default).Name""")
    t.start("Notepad", ["notepad.exe", t.public("letter.txt")], title="letter")
    t.ask("print this into a PDF called real", steps=[[dict(do="key", keys="ctrl+p"), dict(do="look")], [dict(do="click", id="Print"), dict(do="look")],
                                                      [{"do": "pick", "act": "save", "name": "real", "in": t.public("")}, dict(do="look")], [dict(do="done", say="It is saved.")]])
    t.fact("the file", made, r"%PDF- \d{4,} bytes", 40)


@part
def vscode(t):
    """Write into a file in VS Code and save it."""
    word = t.word()
    t.do("installs VS Code and makes a file", winget("Microsoft.VisualStudioCode") + r"; Set-Content $env:PUBLIC\real.md 'first line'")
    t.fact("VS Code", installed("Microsoft Visual Studio Code"), "Microsoft Visual Studio Code.*")
    t.start("VS Code", [r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe", "--skip-welcome", "--skip-release-notes", "--disable-workspace-trust", t.public("real.md")], title="real.md")
    saved = [dict(do="done", say="I pressed Save.")]
    t.ask("write the word at the end and save", steps=[[dict(do="key", keys="ctrl+end"), dict(do="type", text=f"\n{word}"), dict(do="key", keys="ctrl+s"), dict(do="look")], saved, saved], expect="unproven")
    t.fact("the file", r"(Get-Content $env:PUBLIC\real.md) -join ' / '", f"first line.*{word}.*", 20)


def browser(t, name, line):
    word = t.word()
    got = f"$f = '{t.home('sent.txt')}'; if (Test-Path $f) {{ (Get-Content $f) -join ' and ' }} else {{ 'nothing was sent' }}"
    form = [[dict(do="set", id="Name", value=word), dict(do="look")], [dict(do="click", id="Send"), dict(do="look")], [dict(do="done", expect=[dict(shows="Thank you")], say="It is sent.")]]
    url = t.page()
    t.start(f"{name} with a new profile on a practice page", [*line, url], title="Practice order", firefox_form=url if name == "Firefox" else "")
    t.ask("put the word into Name and send it", no=True, steps=form, expect="declined")
    t.still("what the page's own server got", got, "nothing was sent")
    t.ask("put the word into Name and send it", steps=form, expect="done")
    t.fact("what the page's own server got", got, f"name={word}", 20)


def tour(t, name, line, private, tools=None):
    """What people do in a browser, with three tabs and nobody's profile. What came of it is told by the pages themselves. Each request to be done once: a second press would be in the row, too."""
    done, told = [dict(do="done", say="It is done.")], [[dict(do="answer", say="It is the practice page.")]]
    def does(step, proof=None):
        # If asked to verify the count, repeat only the check, never the input.
        ending = [dict(do="done", expect=[proof], say="It is done.")] if proof else done
        return [[step, dict(do="look")], ending, ending]
    text = t.word()
    t.start(f"{name} with three tabs", [*line[:-1], t.page("Mail"), t.page("Notes"), t.page("Shop")], title="Practice")
    t.do("gives the browser a moment: right after its start Vivaldi puts another tab in front by itself", "Start-Sleep 4; 'done'")
    t.ask("switch to the tab Practice Notes", steps=[[dict(do="tab", id="Practice Notes", say="Here it is.")]]); t.saw("the page", "Notes: shown")
    t.ask("go to the tab with Practice Shop"); t.saw("the page", "Shop: shown")
    t.ask("which page is this and what does it say", steps=told, expect="answer"); t.knew("Shop")
    t.ask("press Order", steps=does(dict(do="click", id="Order"), dict(shows="Order received")), expect="done"); t.saw("the page", "Shop: pressed Order")
    t.ask("put the word into Your name", steps=does(dict(do="set", id="Your name", value=text), dict(shows=text)), expect="done"); t.saw("the field", f"Shop: name is {text}")
    t.ask("write two lines into the letter", steps=does(dict(do="set", id="Letter", value=f"Dear {text}\nthank you"), dict(shows=f"Dear {text}\nthank you")), expect="done"); t.saw("the editor", f"(Shop: letter is .* and )?Shop: letter is Dear {text} / thank you")
    t.ask("make the colour blue", steps=does(dict(do="set", id="Colour", value="blue"), dict(shows="blue")), expect="done"); t.saw("the drop-down", "Shop: colour is blue")
    t.ask("scroll down"); t.saw("the page", "Shop: scrolled down")
    t.ask("find lighthouse on this page"); t.saw("the page", "(Shop: scrolled down and )*Shop: lighthouse in view( and Shop: scrolled down)*")
    t.ask("scroll to the top"); t.saw("the page", "(Shop: .* and )?Shop: at the top")
    t.ask("open Next page", steps=does(dict(do="click", id="Next page"), dict(address=t.page("Next"))), expect="done"); t.saw("the page", "Next: shown")
    t.ask("go back"); t.saw("the page", "Shop: shown( and Shop: .*)?")
    t.do("makes a file in Downloads", r"$null = New-Item -ItemType Directory -Force $env:USERPROFILE\Downloads; Set-Content $env:USERPROFILE\Downloads\ticket.txt ticket; 'done'")
    t.ask("choose the ticket as the file", steps=does({"do": "pick", "act": "file", "words": "ticket", "with": "Choose a file"}))
    t.saw("the page", "(Shop: shown and )?Shop: file is ticket.txt")
    t.ask("go to the garden page", steps=does(dict(do="go", url=t.page("Garden")))); t.saw("the address field, in the same tab", "Garden: shown")
    t.private(False)
    t.start("a second window", [*line, t.page("Office")], title="Practice Office")
    t.ask("press Order", steps=does(dict(do="click", id="Order"), dict(shows="Order received")), expect="done"); t.saw("the page in the window in front", "Office: pressed Order")
    t.start("a private window", [*line[:-1], *private, t.page("Secret")], title="Practice Secret")
    t.private(True)
    if tools:
        t.start("a window with the developer tools open", [*tools, t.page("Tools")], title="Practice Tools"); t.saw("the page has come up", "(.* and )?Tools: shown")
        t.do("gives the tools a moment: Firefox moves the page about while they come up", "Start-Sleep 3; 'done'")
        t.ask("which page is this and what does it say", steps=told, expect="answer"); t.knew("Tools")
        t.ask("press Order", steps=does(dict(do="click", id="Order"), dict(shows="Order received")), expect="done"); t.saw("the page beside the tools", "Tools: pressed Order")
    t.untried("tabs in a group", "pinned tabs", "tabs that are asleep", "a split view", "an address in a new tab, because this browser is not the usual one of that machine")


BROWSERS = ["chrome", "edge", "brave", "vivaldi", "opera", "firefox"]          # "browsers" is short for all of them


def chromium(t, name, paths, id, choco, private="--incognito"):
    exe = t.have(name, paths, [winget(id), f"choco install {choco} -y --no-progress | Select-Object -Last 3"])
    line = lambda folder, *more: [exe, "--user-data-dir=" + t.home(folder, True), "--no-first-run", "--no-default-browser-check", *more, "--new-window"]
    tour(t, name, line(name), [private], line(name + "-tools", "--auto-open-devtools-for-tabs"))
    t.untried("tabs on the side")
    return line(name)


@part
def chrome(t):
    """Chrome, to compare the others with: tabs, reading, pressing, typing, scrolling, a file, two windows, a private one, the developer tools."""
    chromium(t, "Chrome", [r"C:\Program Files\Google\Chrome\Application\chrome.exe"], "Google.Chrome", "googlechrome")


@part
def edge(t):
    """Edge: a form is sent only after a yes, and once. Then the same as in Chrome."""
    exe = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    browser(t, "Edge", [exe, "--user-data-dir=" + t.home("edge", True), "--no-first-run", "--new-window"])
    t.end("Practice order")
    chromium(t, "Edge", [exe], "Microsoft.Edge", "microsoft-edge", "--inprivate")


@part
def brave(t):
    """Brave: the same as in Chrome."""
    chromium(t, "Brave", [r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe", r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application\brave.exe"], "Brave.Brave", "brave")


@part
def vivaldi(t):
    """Vivaldi, which draws its own window as a page: the same as in Chrome."""
    chromium(t, "Vivaldi", [r"%LOCALAPPDATA%\Vivaldi\Application\vivaldi.exe", r"C:\Program Files\Vivaldi\Application\vivaldi.exe"], "Vivaldi.Vivaldi", "vivaldi")


@part
def opera(t):
    """Opera: the same as in Chrome."""
    chromium(t, "Opera", [r"%LOCALAPPDATA%\Programs\Opera\opera.exe", r"C:\Program Files\Opera\opera.exe"], "Opera.Opera", "opera", "--private")


@part
def firefox(t):
    """Firefox: a form is sent only after a yes, and once. Then the same as in Chrome, and once more with its tabs on the side."""
    exe = t.have("Firefox", [r"C:\Program Files\Mozilla Firefox\firefox.exe"], [winget("Mozilla.Firefox"), "choco install firefox -y --no-progress | Select-Object -Last 3"])
    calm = "browser.aboutwelcome.enabled false;browser.shell.checkDefaultBrowser false;datareporting.policy.dataSubmissionPolicyBypassNotification true;termsofuse.bypassNotification true"

    def line(folder, prefs=calm, *more):
        at = t.home(folder, True)
        t.do("a new profile without the pages of welcome", f"'{prefs}' -split ';' | ForEach-Object {{ $n, $v = $_ -split ' '; \"user_pref(`\"$n`\", $v);\" }} | Set-Content -Encoding ascii '{at}\\user.js'; 'done'")
        return [exe, "-no-remote", "-profile", at, *more, "-new-window"]
    browser(t, "Firefox", line("fox-form"))
    t.end("Practice order")
    # a second window has to go to the Firefox that is open, so not with -no-remote
    here = [x for x in line("fox") if x != "-no-remote"]
    tour(t, "Firefox", here, ["-private-window"], line("fox-tools", calm, "-devtools"))
    t.start("Firefox with its tabs on the side", [*line("fox-side", calm + ";sidebar.revamp true;sidebar.verticalTabs true")[:-1], t.page("Left"), t.page("Right")], title="Practice Left"); t.saw("the page has come up", "(.* and )?Left: shown")
    t.ask("go to the tab with Practice Right"); t.saw("the page", "Right: shown")
    t.ask("which page is this and what does it say", steps=[[dict(do="answer", say="It is the practice page.")]]); t.knew("Right")


@part
def fulldrive(t):
    """TerpPilot's own folder is on a drive that is full: what was there stays whole, and with room again it goes on."""
    items = r"$x = Get-ChildItem R:\folder\lists -File -EA 0 | ForEach-Object { Get-Content $_.FullName }; if ($x) { $x -join ', ' } else { 'no list' }"
    free = "\"$([math]::Round((Get-PSDrive R).Free / 1KB)) KB free\""
    t.close()
    t.do("makes a small drive and puts TerpPilot's folder there", rf"""$v = "$env:PUBLIC\small.vhdx"; "create vdisk file=`"$v`" maximum=300 type=fixed", "select vdisk file=`"$v`"", 'attach vdisk', 'create partition primary', 'format fs=ntfs quick label=small', 'assign letter=R' | Set-Content -Encoding ascii "$env:PUBLIC\small.txt"
diskpart /s "$env:PUBLIC\small.txt" | Select-Object -Last 2; Copy-Item -Recurse '{t.data()}' R:\folder; Remove-Item -Recurse -Force '{t.data()}'; $null = New-Item -ItemType Junction -Path '{t.data()}' -Target R:\folder; {free}""")
    t.open()
    t.ask("add milk to my shopping list")
    t.fact("the list", items, ".*milk.*", 20)
    t.do("fills the drive to the last byte", r"""foreach ($size in 1MB, 4KB, 512) { $s = [IO.File]::Open("R:\folder-fill$size", 'Create'); try { $b = New-Object byte[] $size; while ($true) { $s.Write($b, 0, $size); $s.Flush($true) } } catch { } finally { try { $s.Close() } catch { } } }; """ + free)
    t.ask("add eggs to my shopping list")
    t.still("the list", items, ".*milk.*")
    t.do("makes room again", r"Remove-Item R:\folder-fill*; " + free)
    t.ask("add bread to my shopping list")
    t.fact("the list", items, "(?=.*milk).*bread.*", 20)


@part
def level(t):
    """A window that runs as administrator: TerpPilot presses nothing in it. The same window without that rank shows that it otherwise would."""
    steps = [[dict(do="click", id="New order"), dict(do="look")], [dict(do="done", say="It is pressed.")]]
    for who, high, want in (("a window of the user's own", False, "[1-9].*"), ("a window that runs as administrator", True, "0 presses.*")):
        at = t.home(f"desk-{high}.json")
        t.start(f"the practice window, {who}", ["pwsh.exe", "-NoProfile", "-STA", "-File", t.lab("order_desk.ps1"), "-State", at], title="Order Desk", high=high)
        t.ask("press New order", steps=steps)
        (t.still if high else t.fact)(who, f"if (Test-Path '{at}') {{ $s = Get-Content -Raw '{at}' | ConvertFrom-Json; \"$($s.clicks) presses arrived, it shows: $($s.status)\" }} else {{ '0 presses arrived' }}", want)
        t.end("Order Desk")


# ---- the same calls, only written down --------------------------------------------------------
class Plan:
    """What a run would do."""
    def __init__(self, whole=False): self.whole, self.lines = whole, []
    def add(self, who, text, command=""):
        command = " ".join(command.split())
        self.lines.append(f"  {who:10} {text}" + (f"\n{'':13}> {command if self.whole or len(command) < 170 else command[:170] + ' ...'}" if command else ""))
    def do(self, what, command): self.add("prepared", what, command)
    def ask(self, text, no=False, leave=False, steps=None, expect=None):
        self.add("asked", f"\"{text}\", and to its question, if there is one: {'No' if no else 'Yes'}" + ", and then it is left alone" * leave)
        if expect: self.add("reported", expect)
        for s in sum(steps or [], []): self.add("", "the script says: " + ", ".join(str(v).replace("\n", " then Enter") if k == "text" else str(v) for k, v in s.items()))
    def fact(self, what, command, want, wait=10): self.add("Windows", f"{what}: has to be {want!r} within {wait} s", command)
    def still(self, what, command, want, wait=6): self.add("Windows", f"{what}: has to be {want!r} and stay so for {wait} s", command)
    def heard(self, what, command, word, yes): self.add("Windows", f"has the word in its list, and TerpPilot {'tells it' if yes else 'does not tell it'} {what}", command)
    def keep(self, name, command): self.add("Windows", f"says how it is now, to compare it later with <{name}>", command)
    def start(self, what, line, title, high=False, firefox_form=""):
        self.add("started", what + ", as administrator" * high, " ".join(line))
        if firefox_form: self.add("waited", "for Firefox to describe Name and Send on the practice page in that window")
    def stand(self, what, **_): self.add("pretended", what)
    def set(self, what, **_): self.add("switched", what)
    def needs(self, addon): self.add("only if", f"this version has the part called {addon}. Otherwise the table says that it has not")
    def stop(self): self.add("pressed", "Stop")
    def open(self): self.add("opened", "TerpPilot")
    def close(self): self.add("closed", "TerpPilot")
    def end(self, title): self.add("closed", title)
    def saw(self, what, want, wait=15): self.add("the page", f"{what}: has to have seen {want!r} within {wait} s, and nothing else")
    def knew(self, name): self.add("read", f"the model was given the word of the page {name}, and of no other")
    def private(self, yes): self.add("TerpPilot", f"takes the window in front for {'a private one' if yes else 'one that is not private'}")
    def untried(self, *what): self.add("not tried", ", ".join(what))
    def have(self, name, paths, ways):
        self.add("prepared", f"installs {name} if it is not there: the first of these that works", " | or: ".join(ways))
        return paths[0]
    def picture(self, name): self.add("picture", name)
    def word(self): return "WORD"
    def clock(self, minutes, plain=False): return f"[the time in {minutes} minutes]"
    def only(self, what, command, want, why): self.add("only if", f"{what} is {want!r}. Otherwise the table says that {why}", command)
    def page(self, name=""): return "http://127.0.0.1:[port]/" + name
    def home(self, name, folder=False): return f"[test folder]\\{name}"
    def public(self, name): return f"%PUBLIC%\\{name}"
    def lab(self, name): return f"lab\\{name}"
    def data(self): return "[data folder]"
