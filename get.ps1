<#
Gets TerpPilot, or the newest version of it, and sets it up. In PowerShell:

  irm https://raw.githubusercontent.com/OnlyTerp/TerpPilot/main/get.ps1 | iex

It goes to a folder called TerpPilot in your user folder ($env:TERPPILOT_HOME chooses another one) and then asks what you want to run on
($env:TERPPILOT_INSTALL = '-Brain local -Voice local -Yes' answers that beforehand, for scripts and agents). Run inside an existing copy, which is what
update.cmd does, it brings that copy up to date. Your settings, sign-ins and history in data/ and your own add-ons in addons/ are left alone.
#>
& {
    param($Here)
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'
    $repo = 'https://github.com/OnlyTerp/TerpPilot'
    function Say($text) { Write-Host ''; Write-Host "  $text" -ForegroundColor Green }
    function Stop-Here($text) { Write-Host ''; Write-Host "  $text" -ForegroundColor Yellow; Write-Host '' }

    $new = -not ($Here -and (Test-Path (Join-Path $Here 'src\app.py')))
    $to = if (-not $new) { $Here } elseif ($env:TERPPILOT_HOME) { $env:TERPPILOT_HOME } else { Join-Path $HOME 'TerpPilot' }
    if ($new -and (Test-Path (Join-Path $to 'src\app.py'))) { $new = $false }
    if ($new -and (Test-Path $to) -and (Get-ChildItem $to -Force | Select-Object -First 1)) { return Stop-Here "$to is there already and is something else. Set `$env:TERPPILOT_HOME to another folder and run this again." }
    $running = Get-Process python, pythonw -ErrorAction SilentlyContinue | Where-Object { $_.Path -like (Join-Path $to '.venv\*') }
    if ($running) { return Stop-Here 'TerpPilot is running. Close it first, then run this again.' }

    $git = Get-Command git -ErrorAction SilentlyContinue
    if (-not $new -and (Test-Path (Join-Path $to '.git'))) {
        if (-not $git) { return Stop-Here 'This copy was made with git, and git is not on this PC any more: https://git-scm.com/download/win' }
        Say "Bringing $to up to date"
        $ErrorActionPreference = 'Continue'
        git -C $to pull --ff-only
        if ($LASTEXITCODE -ne 0) { return Stop-Here 'Git could not update it. If you changed the code yourself, commit or stash that first. The lines above say what is in the way.' }
    }
    elseif ($new -and $git) {
        Say "Getting TerpPilot into $to"
        $ErrorActionPreference = 'Continue'
        git clone --depth 1 "$repo.git" $to
        if ($LASTEXITCODE -ne 0) { return Stop-Here 'That did not work. The lines above say why.' }
    }
    elseif (-not $new -and (Test-Path (Join-Path $to 'CHANGES-FROM-UPSTREAM.md'))) {
        return Stop-Here "This is a changed version of TerpPilot, and updating would put the original over it. Nothing was changed. CHANGES-FROM-UPSTREAM.md in $to says where this version comes from."
    }
    else {
        Say "Getting TerpPilot into $to"
        $temp = Join-Path ([IO.Path]::GetTempPath()) ('terppilot-' + [Guid]::NewGuid().ToString('N'))
        $null = New-Item -ItemType Directory $temp
        try {
            [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
            Invoke-WebRequest -UseBasicParsing "$repo/archive/refs/heads/main.zip" -OutFile (Join-Path $temp 'it.zip')
            Expand-Archive (Join-Path $temp 'it.zip') $temp
            $null = New-Item -ItemType Directory -Force $to
            Copy-Item (Join-Path $temp 'TerpPilot-main\*') $to -Recurse -Force
        }
        finally { Remove-Item $temp -Recurse -Force -ErrorAction SilentlyContinue }
    }
    $ErrorActionPreference = 'Continue'
    $kept = -not $new -and (Test-Path (Join-Path $to 'data\setup.toml'))
    $choice = if ($kept) { '-Keep', '-Yes' } elseif ($env:TERPPILOT_INSTALL) { -split $env:TERPPILOT_INSTALL } else { , '-Shortcut' }
    & (Join-Path $to 'install.cmd') @choice
    if ($new) { Write-Host "  It is in $to. Start it from the desktop, or with start.cmd in that folder." -ForegroundColor Green; Write-Host '' }
} $PSScriptRoot
