"""What waits in line, on the bar in its real window: shown while something runs or a question is open, and a click on Skip.

    python lab/aside.py lab/latecare_bar_test.py"""
import os, shutil, subprocess, sys, threading, time
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import app, app_test, bar_test, stage, type_test
LAB = os.environ.get("TERPPILOT_LAB", "latecare"); OUT = Path(os.environ.get("TERPPILOT_OUT") or Path(__file__).resolve().parents[1] / "lab/out") / "latecare-bar"; failed = []
check = lambda name, ok, more="": (print(("ok    " if ok else "FAIL  ") + name + (f"   {more}" if not ok else ""), flush=True), ok or failed.append(name))
until = lambda test, wait=4: next((True for _ in range(int(wait / .05)) if test() or time.sleep(.05)), False)


def main():
    shutil.rmtree(OUT, ignore_errors=True); (OUT / "data/calls").mkdir(parents=True); ran = []
    server = app.Server(port=47900 + sum(map(ord, LAB)) % 90, logs=OUT / "data/calls"); server.run(); s = type_test.session(server, ran); s.jobs = app.outside.Jobs()          # nobody works on these
    p = stage.shell(server.port, server.key, OUT / "data/shell.json", "--show-in-captures=1", "--test"); js = lambda code: bar_test.ask(server, window="capsule", js=code)
    push = lambda **m: (server.push(**m), time.sleep(.15)); shot = lambda name: (app_test.picture(server.windows["capsule"], "x"), shutil.move(app_test.OUT / "x.png", OUT / f"{name}.png"))
    chips = lambda: js("[...document.querySelectorAll('#queue .chip')].map(b=>b.textContent)")
    def look(): s.line.show(); s.line.show(); time.sleep(.2)
    try:
        until(lambda: getattr(server, "windows", None) and server.socket, 15); server.session = s; push(t="ready"); look(); check("nothing waits: nothing there", chips() == [], chips())
        push(t="working", text="Collect the prices of forty lamps"); s.active = "Collect the prices of forty lamps"; back = []
        for x in ("send the report to Sam", "open Twitch", "post the picture <b>now</b> " + "and a very long rest " * 9): threading.Thread(target=lambda x=x: back.append(s.errand(x, 60, waits=True)), daemon=True).start(); time.sleep(.05)
        look(); check("three wait: the next two, and how many more", (c := chips()) and len(c) == 2 and c[0] == "Next: send the report to SamSkip" and c[1] == "Then (2 more): open TwitchSkip", c); check("the bar still says what is being done", "forty lamps" in js("$('line').innerText").replace("\n", " "), js("$('line').textContent")); shot("working"); time.sleep(.5)
        js("document.querySelector('#queue .chip').click();1"); time.sleep(.5); check("a click on Skip: that very one is out, and whoever waits for it hears that", until(lambda: back) and back[0]["status"] == "stopped" and [t for t, _ in s.line.rows()][0] == "open Twitch", (back, s.line.rows()))
        look(); js("document.querySelector('#queue .chip').click();1"); time.sleep(.3); check("a second click right as they moved up does nothing", len(s.line.rows()) == 2, s.line.rows())
        push(t="hold", what="Delete the file", item="a.txt", who=""); check("a question is open: what waits stands there too", len(chips()) == 2 and js("!$('ask').hidden") is True, chips()); shot("question"); push(t="held", yes=False)
        b = js("(()=>{const q=document.querySelectorAll('#queue .chip');return [...q].map(e=>{const r=e.getBoundingClientRect();return [r.left>=0,r.right<=innerWidth,r.top>=0,r.width<=331]}).flat().every(Boolean)})()"); check("a long one stays inside the window", b is True, b)
        js("{const old=ws;old.onclose=null;lined([]);connect();setTimeout(()=>old.close(),400)}1"); check("a page that connects anew shows them as well", until(lambda: len(chips()) == 2, 6), chips())
        with s.jobs.mutex: s.jobs.queue.clear()
        look(); check("the line is empty: gone", chips() == [], chips()); trouble = [m for _, m in list(server.seen.queue) if m.get("t") in ("shell trouble", "shell crash")]; check("no trouble in the window", not trouble, trouble[:2])
    finally: subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
    print(f"{len(failed)} failed: {failed}" if failed else "all good", flush=True); os._exit(bool(failed))


if __name__ == "__main__": main()
