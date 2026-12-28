# Windows' own "what is playing" controls, kept warm. One request per line in, one line of JSON out.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding $false
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$as = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Wait-Op($op, [type]$type) { $t = $as.MakeGenericMethod($type).Invoke($null, @($op)); if (-not $t.Wait(2500)) { throw 'no answer' }; $t.Result }
$M = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager, Windows.Media.Control, ContentType = WindowsRuntime]
$P = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties, Windows.Media.Control, ContentType = WindowsRuntime]
function Get-Manager { Wait-Op ($M::RequestAsync()) $M }
$manager = Get-Manager
# ---- which player, and what it does (from here on lab/player_test.py runs it with stand-ins)
$stopped = @()   # what the last "pause" stopped, each with its id and song: "play" goes on with that, whatever Windows thinks of first by then
$until = $null   # but not hours later: then Windows knows better what he heard last
$kept = @()      # those of them that are still there and still stand
function Test-On($s) { try { [int]$s.GetPlaybackInfo().PlaybackStatus -eq 4 } catch { $false } }
# One that was closed may be listed for a while and fails when it is asked. It must not cost him the others.
function Get-All { try { @($script:manager.GetSessions()) } catch { $script:manager = Get-Manager; @($script:manager.GetSessions()) } }
function Get-Alive($all) { @($all | Where-Object { try { $null -ne $_.GetPlaybackInfo() } catch { $false } }) }
# When he let one go on himself, that pause is over. One program can have several players: only as many of them count as were stopped.
function Get-Kept($all) {
  if ($stopped -and (Get-Date).ToUniversalTime() -gt $until) { $script:stopped = @() }
  $got = @()
  foreach ($id in @($stopped | ForEach-Object { $_.id } | Select-Object -Unique)) {
    $were = @($stopped | Where-Object { $_.id -eq $id }); $songs = @($were | ForEach-Object { "$($_.song)" })
    $its = @($all | Where-Object { $_.SourceAppUserModelId -eq $id })
    $still = @($its | Where-Object { -not (Test-On $_) })
    if ($still.Count -lt $were.Count -and $still.Count -lt $its.Count) { $script:stopped = @(); return }
    if ($still.Count -gt $were.Count) { $still = @($still | Where-Object { $song = Get-Song $_; $song -and $songs -contains $song } | Select-Object -First $were.Count) }
    $got += $still
  }
  $got
}
# The one he would mean first: what plays, and among those the one Windows itself thinks of; then what was stopped here; then the one Windows thinks of.
function Get-Order($all) {
  $top = try { $manager.GetCurrentSession().SourceAppUserModelId } catch { $null }
  $script:kept = @(Get-Kept $all)
  $rows = @($all | ForEach-Object { $id = $_.SourceAppUserModelId; @{ s = $_; rank = $(if (Test-On $_) { 0 } elseif ($kept -contains $_) { 2 } else { 4 }) + $(if ($top -and $id -eq $top) { 0 } else { 1 }) } })
  foreach ($n in 0..5) { foreach ($x in $rows) { if ($x.rank -eq $n) { $x.s } } }
}
function Get-Now($s) { if (-not $s) { return @{} }; $i = Wait-Op ($s.TryGetMediaPropertiesAsync()) $P; @{ title = $i.Title; by = $i.Artist; playing = (Test-On $s); song = "$($i.Title)|$($i.Artist)|$($i.AlbumTitle)|$($i.TrackNumber)" } }
function Get-Song($s) { try { (Get-Now $s).song } catch { $null } }
function Wait-For($ms, $test) { $clock = [Diagnostics.Stopwatch]::StartNew(); while (-not (& $test)) { if ($clock.ElapsedMilliseconds -gt $ms) { return $false }; Start-Sleep -Milliseconds 60 }; $true }
function Send-To($s, $act) {   # does it take the order? $null: it gave no answer, so it may have
  try { [bool](Wait-Op $(switch ($act) { 'play' { $s.TryPlayAsync() } 'pause' { $s.TryPauseAsync() } 'next' { $s.TrySkipNextAsync() } 'previous' { $s.TrySkipPreviousAsync() } }) ([bool])) } catch { if ("$($_.Exception.Message)" -like '*no answer*') { $null } else { $false } }
}
function Invoke-Act($act) {
  $all = @(Get-Order @(Get-Alive @(Get-All)))
  if (-not $all) { throw 'nothing is playing' }
  $on = @($all | Where-Object { Test-On $_ })
  if ($act -eq 'pause') {   # all that plays, else one goes on. One that only says it plays does not make a failure of it
    if (-not $on) { return @{ s = $all[0]; idle = $true } }
    foreach ($s in $on) { [void](Send-To $s $act) }
    [void](Wait-For 2500 { -not @($on | Where-Object { Test-On $_ }) })
    $done = @($on | Where-Object { -not (Test-On $_) })
    if (-not $done) { throw 'the player did not react to pause' }
    $script:stopped = @($done | ForEach-Object { $id = $_.SourceAppUserModelId; @{ id = $id; song = $(if (@($all | Where-Object { $_.SourceAppUserModelId -eq $id }).Count -gt 1) { Get-Song $_ } else { '' }) } })
    $script:until = (Get-Date).ToUniversalTime().AddHours(1)
    return @{ s = $done[0] }
  }
  if ($act -eq 'play') {
    $want = @($kept)
    if (-not $want -and $on) { return @{ s = $on[0]; idle = $true } }
    if (-not $want) { $want = @($all[0]) }
    foreach ($s in $want) { [void](Send-To $s $act) }
    [void](Wait-For 2500 { -not @($want | Where-Object { -not (Test-On $_) }) })
    $done = @($want | Where-Object { Test-On $_ })
    if (-not $done) { throw 'the player did not react to play' }
    $script:stopped = @()
    return @{ s = $done[0] }
  }
  $s = $all[0]; $was = Get-Song $s
  $took = Send-To $s $act
  # The next song may have to be loaded first. An order that was taken counts even when nobody can see it: a second one would skip two
  if (-not (Wait-For $(if ($took -and $act -eq 'next') { 4000 } else { 1500 }) { $new = Get-Song $s; $null -ne $new -and $new -ne $was }) -and -not ($took -and ($act -eq 'previous' -or $null -eq $was))) {
    if ($false -ne $took) { $script:sent = $true; throw "I pressed $act, and the song did not change" }
    throw "the player did not react to $act"
  }
  @{ s = $s }
}
while ($null -ne ($line = [Console]::In.ReadLine())) {
  $script:sent = $false
  try {
    if ($line -eq 'forget') { $script:stopped = @(); $r = @{} }   # something else plays by now, so "play" is not for what was stopped before it
    elseif ($line -eq 'now') { $all = @(Get-Order @(Get-Alive @(Get-All))); $r = Get-Now $all[0] }
    else {
      $did = Invoke-Act $line
      $r = try { Get-Now $did.s } catch { @{} }   # it has done it, also when it does not tell what it plays
      if ($did.idle) { $r.idle = $true }
    }
    $r.Remove('song'); $r.ok = $true
  } catch { $r = @{ ok = $false; why = "$($_.Exception.Message)" }; if ($sent) { $r.sent = $true } }
  [Console]::Out.WriteLine((ConvertTo-Json $r -Compress)); [Console]::Out.Flush()
}
