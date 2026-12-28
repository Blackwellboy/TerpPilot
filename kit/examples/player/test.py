"""The real helper with pretend players in it. The user's own players are neither read nor touched."""
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

PRETEND = r"""
function Wait-Op($op, $type) { $op }
$P = 'none'; $Repeat = [DayOfWeek]
function New-Player($id, $title, $playing, $can, $deaf) {
  $s = [PSCustomObject]@{ SourceAppUserModelId = $id; title = $title; on = $playing; pos = 100.0; since = [DateTimeOffset]::Now; sh = $false; rep = 0; can = $can; deaf = $deaf }
  $m = @{
    TryGetMediaPropertiesAsync = { [PSCustomObject]@{ Title = $this.title; Artist = 'Ada' } }
    GetPlaybackInfo = { [PSCustomObject]@{ PlaybackStatus = $(if ($this.on) { 4 } else { 5 }); PlaybackRate = $null; IsShuffleActive = $this.sh; AutoRepeatMode = $this.rep
                        Controls = [PSCustomObject]@{ IsPlaybackPositionEnabled = $this.can; IsShuffleEnabled = $this.can; IsRepeatEnabled = $this.can } } }
    GetTimelineProperties = { [PSCustomObject]@{ Position = [TimeSpan]::FromSeconds($this.pos); EndTime = [TimeSpan]::FromSeconds(200); LastUpdatedTime = $this.since } }
    TryPlayAsync = { if (-not $this.deaf) { $this.on = $true }; $true }
    TryPauseAsync = { if (-not $this.deaf) { $this.on = $false }; $true }
    TrySkipNextAsync = { $this.title += ' 2'; $true }
    TrySkipPreviousAsync = { $this.pos = 0; $this.since = [DateTimeOffset]::Now; $true }
    TryChangePlaybackPositionAsync = { param($x) $this.pos = $x / 1e7; $this.since = [DateTimeOffset]::Now; $true }
    TryChangeShuffleActiveAsync = { param($x) $this.sh = $x; $true }
    TryChangeAutoRepeatModeAsync = { param($x) $this.rep = [int]$x; $true }
  }
  foreach ($n in $m.Keys) { $s | Add-Member ScriptMethod $n $m[$n] }
  $s
}
$bad = New-Player 'foobar2000.exe' '' $false $false $true
$bad | Add-Member ScriptMethod TryGetMediaPropertiesAsync { throw 'nothing here' } -Force
$players = @((New-Player 'Chrome' 'A long video' $true $true $false), (New-Player 'SpotifyAB.SpotifyMusic_x!Spotify' 'Blue' $true $true $false), (New-Player 'vlc.exe' 'Grüße' $false $false $true), $bad)
function Get-Players { $players }
"""
a, host = load(__file__)
script = (Path(__file__).parent / "media.ps1").read_text("utf-8")
used = set(re.findall(r"\$s\.(\w+)\(", script))
a.real.script = str(host.data / "pretend.ps1")
Path(a.real.script).write_text(re.sub(r"(?s)# ---- windows.*?(?=# ---- the same)", lambda m: PRETEND, script), "utf-8-sig")
do = lambda **step: a.serve(dict(step, do="player"), None)
state = lambda n: a.real.ask(act="list")[n]


def fails(says, *what):
    try:
        a.serve(*what, None)
    except RuntimeError as e:
        assert says in str(e), e
    else:
        raise SystemExit(f"{what} should not have worked")


now = do(act="now")
assert "foobar2000: something without a name" in now, now
assert "Chrome: A long video by Ada, 1:4" in now and "Spotify: Blue" in now and "VLC: Grüße by Ada, 1:40 of 3:20, paused." in now, now
do(act="pause", app="spotify")
assert not state(1)["playing"] and state(0)["playing"], "the wrong one was paused"
do(act="play", app="Spotify")
assert re.fullmatch(r"Spotify is at 1:1\d\.", do(act="jump", by=-30, app="Spotify")), state(1)
assert do(act="jump", to=130) == "Chrome is at 2:10."
do(act="jump", by=-5000)
assert state(0)["now"] < 10
do(act="shuffle", on=True, app="Spotify")
do(act="repeat", to="one", app="Spotify")
assert state(1)["shuffle"] and state(1)["repeat"] == 1 and not state(0)["shuffle"]
do(act="shuffle", on=False, app="Spotify")
assert not state(1)["shuffle"]
do(act="next", app="Spotify")
assert state(1)["title"] == "Blue 2"
fails("did not do it", dict(act="play", app="VLC"))
fails("does not let anybody jump", dict(act="jump", by=10, app="VLC"))
fails("Tidal is not playing anything. There is Chrome, Spotify, VLC, foobar2000", dict(act="pause", app="Tidal"))
fails("cannot delete", dict(act="delete"))

assert a.quick("pause spotify", None) == dict(do="player", act="pause", app="spotify")
assert a.quick("go back 30 seconds in spotify", None) == dict(do="player", act="jump", by=-30, app="spotify") and a.quick("skip ahead two minutes on spotify", None)["by"] == 120
assert a.quick("turn off shuffle in spotify", None) == dict(do="player", act="shuffle", on=False, app="spotify")
assert not any(a.quick(x, None) for x in ("pause", "go back", "skip", "play spotify", "what is this", "skip this song", "go back 30 seconds", "skip ahead two minutes"))
a.close()

# what the pretend players cannot show: that Windows really has every call the helper makes
ask = host.data / "has.ps1"
ask.write_text("[Windows.Media.Control.GlobalSystemMediaTransportControlsSession, Windows.Media.Control, ContentType = WindowsRuntime].GetMethods().Name\n[Enum]::GetNames([Windows.Media.MediaPlaybackAutoRepeatMode, Windows.Media, ContentType = WindowsRuntime])", "utf-8")
has = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ask)], capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW).stdout.split()
assert len(used) == 10 and used <= set(has) and has[-3:] == ["None", "Track", "List"], used - set(has)
print("ok")
