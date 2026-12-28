"""The windows on PCs with little room: a small or strongly enlarged screen, large text in Windows' settings, a monitor that is gone, a contrast theme.

    python lab/pc_shell_test.py         src/shell/main.js with a stand-in for Electron, in Node.js, and the sizes in the pages. No window
"""
from here import ROOT
import json, re, shutil, subprocess, sys, tempfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


# ---- the panel: main.js as it is, with windows that only know where they are ----
STAND = r"""
const Module = require('module'), load = Module._load, wait = ms => new Promise(r => setTimeout(r, ms)), [main, data] = process.argv.slice(-2)
const any = () => new Proxy(function () {}, { get: (_, k) => k === 'then' ? undefined : k === Symbol.toPrimitive ? () => 0 : any(), apply: () => any() })
let all = [], heard = {}, socket
const area = (id, x, y, width, height, bar = 40) => ({ id, scaleFactor: 1, bounds: { x, y, width, height }, workArea: { x, y, width, height: height - bar } })
const shared = (d, r) => Math.max(0, Math.min(d.bounds.x + d.bounds.width, r.x + r.width) - Math.max(d.bounds.x, r.x)) * Math.max(0, Math.min(d.bounds.y + d.bounds.height, r.y + r.height) - Math.max(d.bounds.y, r.y))
const off = (d, p) => Math.hypot(Math.max(d.bounds.x - p.x, 0, p.x - d.bounds.x - d.bounds.width + 1), Math.max(d.bounds.y - p.y, 0, p.y - d.bounds.y - d.bounds.height + 1))
const screen = { on: (e, f) => { heard[e] = f }, getAllDisplays: () => [...all], getPrimaryDisplay: () => all[0], dipToScreenRect: (_, r) => r, screenToDipRect: (_, r) => r, screenToDipPoint: p => p, getCursorScreenPoint: () => ({ x: -999, y: -999 }),
  getDisplayNearestPoint: p => [...all].sort((a, b) => off(a, p) - off(b, p))[0], getDisplayMatching: r => [...all].sort((a, b) => shared(b, r) - shared(a, r))[0] }
class BrowserWindow {
  static all = []; big = false; static getAllWindows() { return BrowserWindow.all } static fromWebContents() {}
  constructor(o) { this.o = o; this.min = [o.minWidth || 0, o.minHeight || 0]; this.webContents = any(); this.setBounds(o); BrowserWindow.all.push(this); return new Proxy(this, { get: (t, k) => k in t ? t[k] : any(), set: (t, k, v) => (t[k] = v, true) }) }
  setBounds(b) { this.b = { x: b.x, y: b.y, width: Math.max(b.width, this.min[0]), height: Math.max(b.height, this.min[1]) } }
  getBounds() { return { ...this.b } } setMinimumSize(w, h) { this.min = [w, h] } isDestroyed() { return false } isMaximized() { return !!this.big } isMinimized() { return false } isVisible() { return false }
  getNativeWindowHandle() { return Buffer.alloc(8) }
}
const app = { requestSingleInstanceLock: () => true, whenReady: () => Promise.resolve(), commandLine: any(), exit: n => process.exit(n) }
for (const k of ['setName', 'setAppUserModelId', 'setPath']) app[k] = () => {}
app.on = (e, f) => { heard[e] = f }
Module._load = (name, ...more) => name === 'electron' ? { app, BrowserWindow, screen, Menu: any(), Tray: any(), ipcMain: any(), nativeImage: any(), nativeTheme: {}, session: any(), systemPreferences: any() } : load(name, ...more)
globalThis.WebSocket = class { constructor() { socket = this; this.readyState = 1; this.sent = [] } send(m) { this.sent.push(JSON.parse(m)) } }
process.getCreationTime = () => Date.now(); process.argv.push('--port=1', '--data=' + data)
const panel = () => BrowserWindow.all.find(w => w.o.titleBarStyle), open = async () => { socket.onmessage({ data: JSON.stringify({ t: 'shell', do: 'open-panel' }) }); await wait(20) }
const monitors = async (...d) => { all = d; heard['display-metrics-changed'](); await wait(400) }
all = [area(1, 0, 0, 683, 384)]
require(main)
;(async () => {
  const out = {}; await wait(100)
  await open(); out.small = panel().getBounds()
  await monitors(area(1, 0, 0, 1920, 1080)); out.grown = panel().min
  panel().setBounds({ x: 300, y: 200, width: 1040, height: 720 }); await monitors(area(1, 0, 0, 1920, 1080), area(2, 1920, 0, 1920, 1080)); await open(); out.stays = panel().getBounds()
  panel().setBounds({ x: 1913, y: 0, width: 974, height: 1047 }); await open(); out.side = panel().getBounds()
  panel().setBounds({ x: 2400, y: 200, width: 1040, height: 720 }); await monitors(area(1, 0, 0, 1920, 1080)); await open(); out.gone = panel().getBounds()
  const two = [area(1, 0, 0, 1920, 1080), area(2, 0, 1080, 1920, 1080)]
  await monitors(...two); panel().setBounds({ x: 300, y: 900, width: 1040, height: 720 }); await monitors(...two); await open(); out.stacked = panel().getBounds()
  const row = [area(1, 0, 0, 1920, 1080), area(2, 1920, 0, 1920, 1080)]
  await monitors(...row); panel().setBounds({ x: 900, y: 100, width: 2200, height: 800 }); await monitors(...row); await open(); out.across = panel().getBounds()
  await monitors(area(1, 0, 0, 910, 512)); out.enlarged = panel().getBounds()
  panel().big = true; panel().b = { x: -8, y: -8, width: 926, height: 488 }; await monitors(area(1, 0, 0, 800, 450)); out.maximised = panel().getBounds()
  socket.onopen(); const part = (type, reason, exitCode) => heard['child-process-gone']?.(null, { type, reason, exitCode }); part('Utility', 'clean-exit', 0); part('GPU', 'crashed', 5); part('GPU', 'crashed', 5); out.told = socket.sent.filter(m => m.t === 'shell trouble').map(m => m.why)
  console.log(JSON.stringify(out)); process.exit(0)
})().catch(e => { console.error(e.stack); process.exit(1) })
"""


def panel():
    with tempfile.TemporaryDirectory() as tmp:
        (at := Path(tmp) / "stand.cjs").write_text(STAND, "utf-8")
        r = subprocess.run([shutil.which("node"), str(at), str(Path(ROOT, "shell/main.js")), tmp], input="key 1\n", capture_output=True, encoding="utf-8", errors="replace", timeout=60)
    try: d = json.loads(r.stdout.splitlines()[-1])
    except (IndexError, ValueError): return check("main.js runs with the stand-in", False, r.stdout + r.stderr)
    b = lambda x, y, width, height: dict(x=x, y=y, width=width, height=height)
    check("1366x768 with text at 200%: the panel is not larger than the screen, so its X can be clicked", d["small"] == b(0, 0, 683, 344), d["small"])
    check("with room again it has its smallest size back", d["grown"] == [720, 480], d["grown"])
    check("where it fits it stays where he put it", d["stays"] == b(300, 200, 1040, 720), d["stays"])
    check("and so does a window that fills half a screen, with its hidden edges", d["side"] == b(1913, 0, 974, 1047), d["side"])
    check("its monitor is unplugged while it is hidden: it opens on the one that is left", d["gone"] == b(880, 200, 1040, 720), d["gone"])
    check("two monitors above each other, and most of it on the lower one: its title is on the upper one, so it stays", d["stacked"] == b(300, 900, 1040, 720), d["stacked"])
    check("he pulled it wide across two monitors: it stays like that", d["across"] == b(900, 100, 2200, 800), d["across"])
    check("a larger scale while it is open: it shrinks into the screen", d["enlarged"] == b(0, 0, 910, 472), d["enlarged"])
    check("a maximised one is left to Windows", d["maximised"] == b(-8, -8, 926, 488), d["maximised"])
    check("the graphics driver ends a part of it: written down, once a minute, and nothing of a part that just went home", d["told"] == ["GPU went away: crashed, 5"], d["told"])


# ---- the bar and the pages ----
def pages():
    bar, page = (Path(ROOT, "ui", f).read_text("utf-8") for f in ("capsule.html", "panel.html"))

    def most(rule, room):
        """The largest height that a rule gives on a screen with so much room, from its min(), max() and calc()."""
        found = re.search(re.escape(rule) + r"\{[^}]*?max-height:([^;}]+)", bar)
        return eval(re.sub(r"(\d)px", r"\1", found[1].replace("var(--room,900px)", str(room)).replace("calc", "")), {"min": min, "max": max}) if found else 180
    for room in (323, 344, 485, 574, 728, 1040):
        # what stands around it: the card's own 130, the 8 between, the row of buttons 45, the edge of the answer 20, 31 above and below the bar
        high = most("#talk", room) + 130 + 8 + 45 + 20 + most("#card:not([hidden])~#wrap :is(#line.all,#told)", room) + 31
        check(f"{room} high: an agent's card and a long answer fit together, Stop stays on the screen", high <= room, high)
        high = most("#told", room) - 12 + 156 + 31
        check(f"{room} high: a long answer over a full text box fits, Send stays on the screen", high <= room, high)
    check("on a usual screen the card and the answer are as large as ever", (most("#talk", 1040), most("#told", 1040)) == (330, 200))
    theme = "\n".join(re.findall(r"@media \(forced-colors:active\)\{((?:[^{}]*\{[^{}]*\})*)\}", page))
    check("a contrast theme: a switch has an edge, a knob and another colour when it is on", all(x in theme for x in (".sw{forced-color-adjust:none;background:Canvas;border:", ".sw:after{background:CanvasText", ".sw[aria-checked=true]{background:Highlight}")), theme)
    check("and the open page, the chosen voice and the dots can be told apart", all(x in theme for x in ("button[aria-current=page]", ".voices .b[aria-pressed=true]", ".dot.needs_you,", ".dot.failed{", ".dot.working{")), theme)
    low = re.search(r"@media \(max-height:480px\)\{((?:[^{}]*\{[^{}]*\})*)\}", page)
    check("a low window: the list of pages scrolls, so Settings can be reached", low and "margin-top:44px" in low[1] and "nav{overflow:hidden auto}nav>*{flex:none}" in page, low and low[1])
    for name, text, some in ("bar", bar, ("#main", "#tools button", ".chip", "#dot", "#go", "#meta button")), ("panel", page, ("nav button", ".b", ".find", ".pick select", "#news .b")):
        finger = re.search(r"@media \(pointer:coarse\)\{((?:[^{}]*\{[^{}]*\})*)\}", text)
        high = {x.strip() for rule, does in re.findall(r"([^{}]+)\{([^{}]*)\}", finger[1] if finger else "") if re.search(r"(?<![\w-])height:40px", does) for x in rule.split(",")}
        check(f"a tablet without a mouse: what a finger presses in the {name} is 40 high", high >= set(some), set(some) - high)
    small = re.search(r"#talk\{max-height:min\(330px,calc\(var\(--room,900px\) - (\d+)px", bar.split("(pointer:coarse)")[-1])
    check("  and the card gives up the room that its larger buttons take", small and int(small[1]) >= 275 + 12 + 6 + 6, small and small[1])


if __name__ == "__main__":
    panel() if shutil.which("node") else print("LOOK  no Node.js here, so the panel was not moved about")
    pages()
    print(f"{good}/{good + bad}")
    sys.exit(bool(bad))
