"""The last run of a routine as the panel shows it, on the page Routines: its steps, why it stopped, and only the buttons that can be used now.
    python lab/course_ui_test.py [folder for pictures]
The page is opened by itself in a browser that Playwright brought along: no app, no model, nothing of his. Without one only its text is read."""
from here import ROOT, SCRATCH
import json, os, re, shutil, subprocess, sys
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
PAGE = Path(ROOT) / "ui/panel.html"
good = bad = 0


def ok(name, right, note=""):
    global good, bad
    good, bad = good + bool(right), bad + (not right)
    print("PASS" if right else "FAIL", name, "" if right else f"| {note!r}"[:600], flush=True)


def run(states, at=0, how="failed", why="", going=False, can=(), name="stream mode", texts=None):
    texts = texts or ["open OBS", "start the recording", "open Twitch", "mute Discord", "put the chat on the left"]
    return dict(t="habit", do="course", name=name, at=at, how=how, why=why, going=going, can=list(can), steps=[dict(text=texts[i % len(texts)], state=s) for i, s in enumerate(states)])


LONG = "write to everybody who is on the list for Thursday that we begin half an hour later because the hall is still taken, and that they should bring their own mats, " * 4
BAD = '<img src=x onerror="window.hit=1"><b>bold</b>'
LIST = dict(t="habit", do="list", timers=[], watchers=[], schedules=[], routines=[dict(name="stream mode", steps=["open OBS", "start the recording"])])
CASES = dict(
    stopped=run(["done", "done", "failed", "", ""], 2, why="twitch did not load", can=["over", "skip", "resume", "again", "forget", "explode"]),
    going=run(["done", "failed", "", "", ""], 2, "", "old", True, ["pause"]),
    fine=run(["done"] * 5, 4, "finished", can=["over", "forget"]),
    some=run(["done", "failed", "skipped", "failed", "done"], 4, "finished", "Two did not work.", can=["again", "over"]),
    paused=run(["done", "skipped", "", "", ""], 2, "paused", can=["resume"]),
    sixty=run(["done"] * 5 + ["failed"] + ["done"] * 34 + ["failed"] + [""] * 19, 40, "late", "It took more than a minute", can=["resume", "skip", "again", "over", "forget"], name="everything " * 12),
    long=run(["done", "failed", ""], 1, why=LONG, can=["resume"], texts=["open Outlook", LONG, "x" * 700]),
    markup=run(["failed", ""], 0, why=BAD, can=["resume"], name=BAD, texts=[BAD, "constructor"]),
    odd=dict(t="habit", do="course", name="", at=99, going=False, steps=[dict(text="open OBS", state="constructor")]),
    none=dict(t="habit", do="course", steps=[]))

JS = r"""
const [page0, out, cases, list] = JSON.parse(require('fs').readFileSync(0, 'utf8')); let pw;
try { pw = require('playwright'); if (!require('fs').existsSync(pw.chromium.executablePath())) throw 0 } catch { console.log(JSON.stringify({ missing: true })); process.exit(0) }
(async () => {
  const b = await pw.chromium.launch(), got = {}, trouble = [];
  const p = await (await b.newContext({ viewport: { width: 1040, height: 720 }, reducedMotion: 'reduce' })).newPage(); p.on('pageerror', e => trouble.push(String(e)));
  await p.goto(page0 + '?preview=1#routines'); await p.evaluate(m => { window.out = []; ws = { readyState: 1, send: x => out.push(JSON.parse(x)) }; on(m) }, list);
  const look = () => p.evaluate(() => { const r = document.querySelector('.run'), m = document.querySelector('main'); return { there: !!r, title: r?.querySelector('h2').textContent, name: r?.querySelector('.item .t').textContent, say: r?.querySelector('.item .o').textContent, label: r?.ariaLabel,
    steps: [...r?.querySelectorAll('li') || []].map(e => [e.querySelector('.n').textContent, e.querySelector('.is').textContent, e.getAttribute('aria-current')]), text: [...r?.querySelectorAll('li .t') || []].map(e => e.textContent),
    buttons: [...r?.querySelectorAll('button') || []].map(e => e.textContent), high: r?.offsetHeight, sizes: [...new Set([...r?.querySelectorAll('li .t') || []].map(e => getComputedStyle(e).fontSize))], wide: m.scrollWidth <= m.clientWidth && [...r?.querySelectorAll('li,button,.item') || []].every(e => e.getBoundingClientRect().right <= m.getBoundingClientRect().right), hit: window.hit || !!r?.querySelector('img,b'), dot: r?.querySelector('.item .dot').ariaLabel, main: m.innerText } });
  const show = async (k, w = 1040) => { await p.setViewportSize({ width: w, height: 720 }); await p.evaluate(m => { open.delete('course'); on(m) }, cases[k]); await p.waitForTimeout(90) }, shot = n => p.screenshot({ path: out + '/' + n + '.png' });
  for (const k of Object.keys(cases)) { await show(k); got[k] = await look(); await shot(k); await show(k, 720); got[k + ' narrow'] = await look(); if (['sixty', 'long'].includes(k)) await shot(k + '-narrow') }
  // open and closed, by the keyboard alone
  const at = () => p.evaluate(() => document.activeElement.dataset?.k || document.activeElement.id), press = async k => { await p.keyboard.press(k); await p.waitForTimeout(90) };
  await show('sixty'); await p.locator('[data-k="course all"]').focus(); await press('Enter'); got.open = await look(); got.openAt = [await at(), await p.locator('[data-k="course all"]').getAttribute('aria-expanded')]; await shot('sixty-open');
  await p.evaluate(() => { document.querySelector('main').scrollTop = 500 }); await p.evaluate(m => on(m), { ...cases.sixty, going: true, can: ['pause'] }); await p.waitForTimeout(90); got.kept = await p.evaluate(() => [document.querySelector('main').scrollTop, document.querySelectorAll('.run li').length]); await shot('sixty-going');
  await p.evaluate(() => { document.querySelector('main').scrollTop = 0 }); await p.locator('[data-k="course all"]').focus(); await press('Space'); got.closed = await look();
  await show('stopped'); await p.locator('[data-k="course resume"]').focus(); await p.evaluate(() => { out.length = 0 }); await press('Tab'); got.tab = await at(); await press('Shift+Tab'); got.ring = await p.evaluate(() => getComputedStyle(document.activeElement).outlineStyle); await shot('focus');
  await press('Enter'); await press('Enter'); got.sent = await p.evaluate(() => out.splice(0)); await p.evaluate(m => on(m), cases.going); await p.waitForTimeout(90); got.after = await at();
  await press('Enter'); got.pause = await p.evaluate(() => out.splice(0)); await p.evaluate(m => { document.getElementById('told').textContent = ''; on(m) }, cases.stopped); got.told = await p.locator('#told').textContent();
  await p.waitForTimeout(90); await p.locator('[data-k="course forget"]').focus(); await p.evaluate(m => on(m), cases.none); await p.waitForTimeout(90); got.gone = await at();
  for (const act of ['resume', 'again', 'skip', 'over', 'forget']) { await show('stopped'); await p.locator('[data-k="course ' + act + '"]').click() } got.acts = await p.evaluate(() => out.splice(0));
  await show('stopped'); got.tree = await p.locator('.run').ariaSnapshot(); await p.evaluate(() => on({ t: 'veil', why: 'you share your screen' })); got.shy = await look();
  got.toldShy = await p.evaluate(([a, b]) => { on(a); document.getElementById('told').textContent = ''; on(b); return document.getElementById('told').textContent }, [cases.going, cases.stopped]);
  got.trouble = trouble; await b.close(); console.log(JSON.stringify(got));
})().catch(e => { console.error(e); process.exit(1) });
"""


def looks(got):
    s = got["stopped"]; ok("where it stopped, and why", s["title"] == "Last run" and s["name"] == "Stream mode" and s["say"] == "Stopped at step 3 of 5. Twitch did not load.", s)
    ok("each step has its number and its state in words", s["steps"] == [["1", "Done", None], ["2", "Done", None], ["3", "Failed", None], ["4", "To do", None], ["5", "To do", None]], s["steps"])
    ok("only the buttons that Python named, and none it does not know", s["buttons"] == ["Go on from step 3", "Redo only step 3", "Skip step 3", "Start over", "Forget it"], s["buttons"])
    g = got["going"]; ok("while it runs: the step it is at, one button, and no old reason", g["title"] == "Running now" and g["say"] == "At step 3 of 5." and g["steps"][2] == ["3", "Now", "step"] and g["buttons"] == ["Pause"] and g["dot"] == "Running" and g["sizes"] == ["13px"], g)
    f = got["fine"]; ok("all went well: one line, the steps on a click", f["say"] == "All 5 steps are done." and f["steps"] == [] and f["buttons"] == ["Start over", "Forget it", "Show the steps"], f)
    m = got["some"]; ok("finished with some that failed: how many, and those again", m["say"] == "2 of 5 failed, 1 skipped. Two did not work." and m["buttons"] == ["Redo only the 2 failed steps", "Start over"] and m["steps"][2][1] == "Skipped", m)
    p = got["paused"]; ok("paused is no failure", p["say"] == "Paused at step 3 of 5." and p["dot"] == "Paused" and p["buttons"] == ["Go on from step 3"], p)
    x = got["sixty"]; ok("sixty steps: closed it shows where it stopped, what is around it, and what failed", len(x["steps"]) == 7 and ["6", "Failed", None] in x["steps"] and ["41", "Failed", None] in x["steps"] and x["steps"] == sorted(x["steps"], key=lambda r: int(r[0])) and "Show all 60 steps" in x["buttons"] and x["high"] < 480, x)
    o = got["open"]; ok("open it shows all sixty, and the keyboard stays on the button", len(o["steps"]) == 60 and got["openAt"] == ["course all", "true"], got["openAt"]); ok("a step further while he reads: nothing jumps", got["kept"] == [500, 60], got["kept"]); ok("and Space closes it", len(got["closed"]["steps"]) == 7, got["closed"]["steps"])
    x = got["long"]; ok("very long steps are cut to two lines, with a button for the rest", x["high"] < 420 and "Show all of the text" in x["buttons"], (x["high"], x["buttons"]))
    ok("nothing sticks out, wide or narrow", all(v["wide"] for k, v in got.items() if k.split()[0] in CASES), [k for k, v in got.items() if k.split()[0] in CASES and not v["wide"]])
    x = got["markup"]; ok("what stands in a step is only text", not x["hit"] and x["text"] == [BAD, "constructor"], x); x = got["odd"]; ok("a list without a name, a state nobody knows, a step that is not there: still a page", x["name"] == "Your request" and x["say"] == "Stopped at step 1 of 1." and x["steps"] == [["1", "To do", None]] and x["buttons"] == [], x)
    ok("no run, no section, and the rest of the page stays", not got["none"]["there"] and "Your routines" in got["none"]["main"], got["none"]["main"][:200])
    ok("the keyboard goes from button to button, and it can be seen where it is", got["tab"] == "course again" and got["ring"] == "solid", (got["tab"], got["ring"])); ok("pressed twice, asked once", got["sent"] == [dict(t="habit", do="course", act="resume")], got["sent"])
    ok("its button is gone: the keyboard is on the one there now", got["after"] == "course pause" and got["pause"] == [dict(t="habit", do="course", act="pause")], (got["after"], got["pause"])); ok("and on the page when there is none", got["gone"] == "main", got["gone"])
    ok("each button says its own word", [m["act"] for m in got["acts"] if m.get("do") == "course"] == ["resume", "again", "skip", "over", "forget"], got["acts"])
    ok("a screen reader hears where it stopped", got["told"] == "Stream mode. Stopped at step 3 of 5. Twitch did not load.", got["told"]); ok("and finds the list, the buttons and their names", all(w in got["tree"] for w in ('region "Last run: Stream mode"', 'group "Stream mode"', 'list "Steps"', "listitem", 'button "Skip step 3"')), got["tree"])
    ok("while others see the screen it is hidden, and not said either", not got["shy"]["there"] and got["toldShy"] == "", (got["shy"]["main"][:100], got["toldShy"])); ok("no error in the page", not got["trouble"], got["trouble"])


def main():
    text = PAGE.read_text("utf-8"); ok("the page never makes HTML out of text", not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write", text)); node = shutil.which("node")
    out = Path(sys.argv[1] if len(sys.argv) > 1 else SCRATCH + "/course-ui"); out.mkdir(parents=True, exist_ok=True)
    r = node and subprocess.run([node, "-e", JS], input=json.dumps([PAGE.as_uri(), str(out), CASES, LIST]), capture_output=True, encoding="utf-8", errors="replace", timeout=180)
    if r and r.returncode: ok("the page ran", False, r.stderr[-600:])
    elif not r or (got := json.loads(r.stdout)).get("missing"): print("LOOK  no browser of Playwright here, so how the page looks was left out")
    else: looks(got)


if __name__ == "__main__":
    main(); print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(int(bad > 0))
