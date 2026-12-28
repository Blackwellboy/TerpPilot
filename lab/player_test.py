"""What is playing is asked before every request that needs thought. When Windows does not answer, that must not cost him anything.
    python lab/player_test.py"""
import json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parents[1] / "src")]
import pc
failed, real, starts = [], pc.subprocess.Popen, []


def check(name, ok, more=""): print(("ok    " if ok else "FAIL  ") + name + (f"   {more}" if more != "" else ""), flush=True); ok or failed.append(name)


def helper(code):
    """A stand-in for the helper: this little program in its place."""
    f = Path(tempfile.mkdtemp(prefix="player-")) / "p.py"; f.write_text("import sys, time, json\nsay = lambda **r: print(json.dumps(r), flush=True)\n" + code, "utf-8"); starts.clear()
    pc.subprocess.Popen = lambda cmd, **k: (starts.append(1), real([sys.executable, str(f)], **k))[1]; return pc.Player()


def timed(f):
    t = time.perf_counter()
    try: r = f()
    except pc.Trouble as e: r = str(e)
    return r, time.perf_counter() - t


# Players as Windows would list them. id: whose; on: 4 plays, 5 stands; does: what an order does to it
PLAYERS = r"""
$ErrorActionPreference = 'Stop'; $P = 'about'; $script:log = @(); $script:list = @(); $script:top = ''; $script:broken = 0; $script:then = @(); $script:turn = 0; $script:hours = 0
function Get-Date { [DateTime]::Now.AddHours($script:hours) }
function Wait-Op($op, $type) { if ('hangs' -eq $op) { throw 'no answer' }; $op }
function New-Player($id, $on, $title, $does = 'works', $about = 'tells') {
  $x = [pscustomobject]@{ SourceAppUserModelId = $id; on = $on; title = $title; does = $does; about = $about; later = $null }
  $x | Add-Member ScriptMethod GetPlaybackInfo { if ($this.does -eq 'gone') { throw 'The RPC server is unavailable' }; [pscustomobject]@{ PlaybackStatus = $this.on } }
  $x | Add-Member ScriptMethod TryGetMediaPropertiesAsync { if ($this.about -eq 'hangs') { return 'hangs' }; if ($this.later -and [DateTime]::Now -gt $this.later) { $this.title = "$($this.title)+"; $this.later = $null }; [pscustomobject]@{ Title = $this.title; Artist = 'Mara'; AlbumTitle = ''; TrackNumber = 0 } }
  $x | Add-Member ScriptMethod Order { param($act, $on) $script:log += "$($this.SourceAppUserModelId) $act"; if ($this.does -eq 'refuses') { return $false }; if ($this.does -eq 'silent') { return 'hangs' }; if ($this.does -ne 'deaf') { if ($on) { $this.on = $on } else { $this.later = [DateTime]::Now.AddMilliseconds($(if ($this.does -eq 'slow') { 2600 } else { 100 })) } }; $true }
  $x | Add-Member ScriptMethod TryPlayAsync { $this.Order('play', 4) }; $x | Add-Member ScriptMethod TryPauseAsync { $this.Order('pause', 5) }
  $x | Add-Member ScriptMethod TrySkipNextAsync { $this.Order('next', 0) }; $x | Add-Member ScriptMethod TrySkipPreviousAsync { $this.Order('previous', 0) }
  $script:list += $x; $x
}
$manager = [pscustomobject]@{}
$manager | Add-Member ScriptMethod GetSessions { $do = @($script:then)[$script:turn++]; if ($do) { . $do }; if ($script:broken) { $script:broken--; throw 'The RPC server is unavailable' }; $script:list }
$manager | Add-Member ScriptMethod GetCurrentSession { $script:list | Where-Object { $_.SourceAppUserModelId -eq $script:top } }
function Get-Manager { $manager }
"""


def windows():
    """The helper itself, with players of this test in the place of those on this PC."""
    exe = next((x for x in map(shutil.which, ("powershell", "pwsh")) if x and subprocess.run([x, "-NoProfile", "-Command", "6*7"], capture_output=True, text=True).stdout.strip() == "42"), None)
    if not exe: return print("no PowerShell here: the helper itself was not tried")
    whole = (Path(__file__).resolve().parents[1] / "src/player.ps1").read_text("utf-8"); code = whole[whole.index("# ---- which player"):]

    def run(players, *acts):
        """What it says to these orders, and which orders reached which player."""
        f = Path(tempfile.mkdtemp(prefix="player-")) / "p.ps1"; f.write_text(PLAYERS + players + "\n" + code + "\n[Console]::Out.WriteLine((ConvertTo-Json @{ log = @($log) } -Compress))\n", "utf-8")
        r = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(f)], input="\n".join(acts) + "\n", capture_output=True, encoding="utf-8", timeout=60, creationflags=0x08000000 if os.name == "nt" else 0)
        shutil.rmtree(f.parent, ignore_errors=True); out = [json.loads(x) for x in r.stdout.splitlines() if x.startswith("{")]
        return (out[:-1], out[-1]["log"]) if out else ([], r.stderr[-600:])
    is_ = lambda name, got, log, ok: check(name, got[1] == log and len(got[0]) and ok(got[0]), got)
    song, video = "$a = New-Player song 4 River; ", "$b = New-Player video 5 Cats; "
    is_("the song is stopped, Windows then thinks of a video that stands: play goes on with the song", run(video + song + "$top = 'video'", "pause", "play"), ["song pause", "song play"], lambda r: all(x["ok"] for x in r) and r[1]["title"] == "River" and r[1]["playing"])
    is_("two play at once: both stop, and both go on", run(song + "$b = New-Player video 4 Cats", "pause", "play"), ["song pause", "video pause", "song play", "video play"], lambda r: all(x["ok"] for x in r))
    is_("one that only says it plays: the other one stopped, so it worked", run(song + "$b = New-Player stale 4 Old deaf", "pause"), ["song pause", "stale pause"], lambda r: r[0]["ok"])
    is_("said twice: the second pause does nothing and says so, and play still goes on with the song", run(video + song + "$top = 'video'", "pause", "pause", "play"), ["song pause", "song play"], lambda r: "idle" not in r[0] and r[1]["ok"] and r[1]["idle"] and r[2]["title"] == "River")
    # $then: what happens before the first order, the second and so on
    is_("hours later play is for what Windows thinks of, not for what a pause of this morning stopped", run(video + song + "$top = 'video'; $then = {}, { $script:hours = 5 }", "pause", "play"), ["song pause", "video play"], lambda r: r[1]["title"] == "Cats")
    is_("and never for two at once", run(song + "$b = New-Player video 4 Cats; $top = 'video'; $then = {}, { $script:hours = 5 }", "pause", "play"), ["video pause", "song pause", "video play"], lambda r: r[1]["ok"])
    new = "; $top = 'video'"
    is_("a new video was seen to play after the song was stopped, and is stopped with its own button: play is for the video", run(video + song + new, "pause", "forget", "play"), ["song pause", "video play"], lambda r: r[1]["ok"] and r[2]["title"] == "Cats")
    is_("half an hour later it still is the song", run(video + song + "$top = 'video'; $then = {}, { $script:hours = .5 }", "pause", "play"), ["song pause", "song play"], lambda r: r[1]["title"] == "River")
    is_("he let the song go on himself and stopped it again: that pause is over, play is for the video he saw last", run(video + song + "$top = 'video'; $then = {}, { $a.on = 4 }, { $a.on = 5 }", "pause", "now", "play"), ["song pause", "video play"], lambda r: r[2]["title"] == "Cats")
    is_("two were stopped and he let one go on himself: play does not start the other one on top", run(song + "$b = New-Player video 4 Cats; $then = {}, { $a.on = 4 }", "pause", "play"), ["song pause", "video pause"], lambda r: r[1]["ok"] and r[1]["idle"])
    is_("two players of one program, and only one of them played: only that one goes on", run("$b = New-Player browser 5 Cats; $a = New-Player browser 4 River", "pause", "play"), ["browser pause", "browser play"], lambda r: r[1]["title"] == "River" and r[1]["playing"])
    is_("play while it plays: nothing is sent", run(song, "play"), [], lambda r: r[0]["ok"] and r[0]["idle"])
    is_("two play: next is for the one that Windows thinks of", run(video.replace("5", "4") + song + "$top = 'song'", "next"), ["song next"], lambda r: r[0]["ok"] and r[0]["title"] == "River+")
    is_("one that was closed is still listed: the others work", run("$x = New-Player closed 4 Old gone; " + song, "now", "pause"), ["song pause"], lambda r: r[0]["title"] == "River" and r[1]["ok"])
    is_("Windows' list broke down: it is asked for anew", run(song + "$broken = 1", "pause"), ["song pause"], lambda r: r[0]["ok"])
    is_("a player that does not tell what it plays can be stopped", run("$a = New-Player song 4 River works hangs", "pause"), ["song pause"], lambda r: r[0]["ok"])
    is_("the next song takes a while to load: it is waited for", run("$a = New-Player song 4 River slow", "next"), ["song next"], lambda r: r[0]["ok"] and r[0]["title"] == "River+")
    is_("next was taken and nothing changed: it says that it was sent", run("$a = New-Player song 4 River deaf", "next"), ["song next"], lambda r: not r[0]["ok"] and r[0].get("sent"))
    is_("a player that refuses: said, for next and for the one before, and not counted as sent", run("$a = New-Player song 4 River refuses", "next", "previous"), ["song next", "song previous"], lambda r: not any(x["ok"] or "sent" in x for x in r))
    is_("a player that gives no answer to next may have done it: that counts as sent, and is not called done", run("$a = New-Player song 4 River silent", "next", "previous"), ["song next", "song previous"], lambda r: all(not x["ok"] and x.get("sent") for x in r))
    is_("nothing there at all", run("", "pause", "now"), [], lambda r: not r[0]["ok"] and r[0]["why"] == "nothing is playing" and r[1]["ok"])


def main():
    P = helper("time.sleep(1.2)\nsys.exit(1)")                          # as on 2026-12-23: Windows gives no answer, and the helper ends
    r, t = timed(P.glance); check("Windows does not answer: a request waits less than half a second", r == {} and t < .55, f"{t:.2f} s")
    time.sleep(1.5); r, t = timed(P.glance); check("and the next one not at all", r == {} and t < .02 and len(starts) == 1, (f"{t:.3f} s", len(starts)))
    r, t = timed(lambda: P.ask("pause")); check("he says pause: told as soon as the helper has ended, not after 13 seconds", "did not answer" in r and t < 2.5, f"{t:.2f} s"); P.REST = 0
    n = len(starts); P.glance(0); time.sleep(.1); check("after a while it is tried again", len(starts) == n + 1); time.sleep(1.5); P.close()
    P = helper("for x in sys.stdin: say(ok=False, why='no answer')"); P.ask and timed(lambda: P.ask("now")); check("a helper that lives but gets no answer counts as well", P.quiet()); P.close()
    P = helper("time.sleep(.8)\nfor x in sys.stdin: say(ok=True, title='Slow river', by='Mara', playing=True)")
    r, t = timed(P.glance); check("it still wakes up: not waited for", r == {} and t < .55, f"{t:.2f} s"); time.sleep(.8)
    r, t = timed(P.glance); check("awake it tells at once what is playing", r.get("title") == "Slow river" and t < .2, (r, f"{t:.3f} s"))
    r, t = timed(lambda: P.ask("now")); check("and whoever asks directly gets it, too", isinstance(r, dict) and r["playing"], r); check("one helper for all of it", len(starts) == 1, len(starts)); P.close()
    P = helper("for x in sys.stdin: time.sleep(.7); say(ok=True, title='Slow river', by='Mara', playing=True)")
    timed(lambda: P.ask("now")); r, t = timed(P.glance); check("a PC that always takes too long: nothing yet", r == {} and t < .55, (r, f"{t:.2f} s")); time.sleep(.6)
    r, t = timed(P.glance); check("the next request gets what the last one did not wait for", r.get("title") == "Slow river" and t < .55, (r, f"{t:.2f} s")); time.sleep(.6)
    P.GOOD = 0; r, t = timed(P.glance); check("but nothing old", r == {}, r); time.sleep(.5); P.close()
    P = helper("for x in sys.stdin: say(ok=False, why='nothing is playing')"); timed(lambda: P.ask("pause")); check("that nothing plays is an answer", not P.quiet()); P.close()
    pc.subprocess.Popen = real; windows(); print("all good" if not failed else f"{len(failed)} failed: {failed}"); sys.exit(bool(failed))


if __name__ == "__main__": main()
