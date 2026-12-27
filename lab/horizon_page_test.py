"""A whole local job in Chrome. Only the planner is scripted. The page
records each press, including mistakes. No external site or account.

    python lab/aside.py lab/horizon_page_test.py
"""
from here import ROOT, LAB, SCRATCH
import http.server
import json
import os
import sys
import threading
import time

if not os.environ.get("TERPPILOT_LAB"):
    sys.exit("Run in lab/aside.py")

sys.path[:0] = [ROOT, LAB]
from hands import Hands
from horizon_script import GAME, PLAY, Script
import lab_chrome as chrome
import horizon, page, pilot


# A turn-taking exercise. The fourth press starts an asynchronous reply.
# The planner gets the same controls and status any user would see.
HTML = """<!doctype html><title>Chess practice</title>
<style>body,button{font:18px system-ui}button{padding:12px;margin:5px}</style>
<h1>Chess practice</h1><p id="state"></p><main></main>
<script>
const line = %s, state = document.querySelector('#state');
let hits, correct, busy;
function show(){
    state.textContent = busy ? 'Opponent is thinking' :
        correct === line.length ? 'White won by checkmate' : 'Next square ' + line[correct];
}
function begin(){ hits = []; correct = 0; busy = false; show(); }
for (const square of [...new Set(line)].sort()) {
    const b = document.createElement('button');
    b.textContent = 'Square ' + square;
    document.querySelector('main').appendChild(b);
    b.onclick = () => {
        hits.push(square);
        if (busy || square !== line[correct]) return;
        if (++correct === 4) {
            busy = true;
            setTimeout(() => {busy = false; show()}, 2400);
        }
        show();
    };
}
begin();
</script>""" % json.dumps(PLAY)


CUES = """<!doctype html><title>Subtitle editor</title>
<style>body,button,input{font:18px system-ui;padding:12px}</style>
<h1>Subtitle editor</h1>
<button>Next cue</button> <input aria-label="Cue start" value="00:00:00">
<script>
const hits = [], field = document.querySelector("input");
document.querySelector("button").onclick = () => {
    field.value = "00:00:" + String(hits.length + 1).padStart(2, "0");
    hits.push(field.value);
};
</script>"""


class Practice(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write((CUES if self.path == "/cues" else HTML).encode())


def exercise(hands, window, tab, stop):
    tab.js("begin()")
    end = time.monotonic() + 5
    while "Next square " + PLAY[0] not in window.read().text:
        if time.monotonic() >= end:
            raise AssertionError(("board did not reset", window.text[:200]))
        time.sleep(.05)

    goal = GAME if stop else "Play a game of chess for me until I say stop"
    premature = []
    def plan(prompt):
        if goal not in prompt:
            raise AssertionError("The goal was lost")
        if "White won by checkmate" in window.text:
            return [dict(do="done", expect=[dict(shows="White won by checkmate")])]
        if "Opponent is thinking" in window.text:
            return "look wait\n"
        square = window.text.split("Next square ", 1)[1][:2]
        if not stop and square == PLAY[6] and not premature:
            # Three moves are visible, but the game is not finished.
            premature.append(square)
            return [dict(do="done", expect=[dict(shows="Next square " + square)])]
        number = next(i for i, row in window.rows.items() if row.get("label") == "Square " + square)
        return [dict(do="click", id=number), dict(do="look")]

    agent = pilot.TerpPilot(hands, Script(plan), lambda *a, **k: False)
    if stop:
        agent.gone = lambda: len(getattr(agent, "steps", ())) >= stop
    result = agent.run(goal, window, pilot.LOCAL_TURNS)
    if not stop and not premature:
        raise AssertionError("Expected a premature finish after move three")
    actual = tab.js("hits.slice()")
    wanted = "stopped" if stop else "done"
    if actual != PLAY[:stop] or result["status"] != wanted or result["calls"] <= 8:
        raise AssertionError((wanted, actual, result["status"], result["calls"], result.get("say")))
    print("PASS", wanted, actual, result["calls"], flush=True)


def table(hands, window, tab):
    """The reply is already on the page by the next observation. No
    changing turn, move number heading or selected-square hint to rely on."""
    play = "e2 e4 f1 c4 d1 h5 h5 f7".split()
    tab.js("""(() => {
        const squares = SQUARES;
        const moves = ["e4", "e5", "Bc4", "Nc6", "Qh5", "Nf6", "Qxf7#"];
        const pane = document.querySelector("main");
        pane.replaceChildren();
        state.textContent = "Your turn";
        hits = []; correct = 0;
        for (const square of new Set(squares)) {
            const b = document.createElement("button");
            b.textContent = "Square " + square;
            b.onclick = () => {
                hits.push(square);
                if (square !== squares[correct] || ++correct % 2) return;
                const n = correct / 2;
                // Keep the live move numbers under the turn indicator. Inline
                // numbers after all the buttons land in an unrelated column.
                const line = document.createElement("div");
                pane.append(line);
                const number = document.createElement("span");
                number.textContent = n + ".";
                line.append(number);
                for (const san of moves.slice(correct - 2, correct)) {
                    const m = document.createElement("button");
                    m.textContent = san;
                    line.append(m);
                }
                if (correct === squares.length) state.textContent = "White won by checkmate";
            };
            pane.append(b);
        }
    })()""".replace("SQUARES", json.dumps(play)))
    until = time.monotonic() + 5
    while "Your turn" not in window.read().text:
        if time.monotonic() > until:
            raise AssertionError("missing table")
        time.sleep(.05)

    attempts = []
    def plan(prompt):
        if "White won by checkmate" in window.text:
            return [dict(do="done", expect=[dict(shows="White won by checkmate")])]
        if len(attempts) == 6:
            attempts.append("done")
            return [dict(do="done", expect=[dict(shows="Your turn")])]
        square = play[len(attempts) - attempts.count("done")]
        attempts.append(square)
        number = next(i for i, row in window.rows.items() if row.get("label") == "Square " + square)
        return [dict(do="click", id=number), dict(do="look")]

    agent = pilot.TerpPilot(hands, Script(plan), lambda *a, **k: False)
    result = agent.run(GAME, window, pilot.LOCAL_TURNS)
    actual = tab.js("hits.slice()")
    if result["status"] != "done" or actual != play or attempts.count("done") != 1 or result["calls"] <= 8:
        raise AssertionError(("separate moves", actual, result["status"], result["calls"]))
    print("PASS separate moves", actual, result["calls"], flush=True)


def redirect(hands, window, tab):
    """Same document and controls, but the address changes before input."""
    def plan(prompt):
        number = next(i for i, row in window.rows.items() if row.get("label") == "Square " + PLAY[0])
        return [dict(do="click", id=number), dict(do="look")]

    changed = False
    def switch():
        nonlocal changed
        changed = True
        tab.js('history.replaceState({}, "", "/second")')
        end = time.monotonic() + 5
        while True:
            bar = page.field(window.at["window_id"])
            if bar and "/second" in (bar.GetCurrentPropertyValue(page.VALUE) or ""):
                return
            if time.monotonic() >= end:
                raise AssertionError("Chrome did not show the new address")
            time.sleep(.05)

    tab.js("begin()")
    end = time.monotonic() + 5
    while "Next square " + PLAY[0] not in window.read().text:
        if time.monotonic() >= end:
            raise AssertionError("The test board did not reset")
        time.sleep(.05)
    agent = pilot.TerpPilot(hands, Script(plan), lambda *a, **k: False)
    window.stir = switch
    result = agent.run(GAME, window, pilot.LOCAL_TURNS)
    actual = tab.js("hits.slice()")
    if not changed or actual or result["status"] != "stopped":
        raise AssertionError(("route change", changed, actual, result["status"]))
    print("PASS no input after route change", flush=True)


def cues(hands, window, tab, stop=None):
    """Only the input's timecode changes. The page records the real clicks."""
    values = [f"00:00:{n:02}" for n in range(13)]
    def controls():
        return {(r["role"], r["label"]): r for r in window.rows.values() if r.get("enabled")}
    button, field = ("Button", "Next cue"), ("Edit", "Cue start")
    end = time.monotonic() + 6
    while True:
        window.read()
        rows = controls()
        if button in rows and rows.get(field, {}).get("value") == values[0]:
            break
        if time.monotonic() >= end:
            raise AssertionError(("missing cue controls or stale value", list(rows), rows.get(field, {}).get("value")))
        time.sleep(.05)

    scenes, observed = set(), []
    def plan(prompt):
        rows = controls()
        scenes.add(horizon.scene(window))
        observed.append(rows[field]["value"])
        if observed != values[:len(observed)]:
            raise AssertionError(("unexpected cue readback", observed))
        if observed[-1] == values[-1]:
            return [dict(do="done", expect=[dict(id=rows[field]["id"], value=values[-1])])]
        return [dict(do="click", id=rows[button]["id"]), dict(do="look")]

    agent = pilot.TerpPilot(hands, Script(plan), lambda *a, **k: False)
    if stop:
        agent.gone = lambda: len(getattr(agent, "steps", ())) >= stop
    result = agent.run("Advance through the cues using Next cue until Cue start reads 00:00:12.", window, pilot.LOCAL_TURNS)
    actual = tab.js("[hits.slice(), field.value]")
    wanted, n = ("stopped", stop) if stop else ("done", 12)
    if (actual != [values[1:n + 1], values[n]] or observed != values[:stop] or len(scenes) != 1
            or result["status"] != wanted or result["calls"] != len(observed)):
        raise AssertionError(("cue navigation", actual, observed, len(scenes), result["status"], result["calls"], result["say"]))
    print("PASS cues", wanted, n, "presses", len(observed), "calls, one masked scene", flush=True)


def main():
    hands = Hands("horizon")
    try:
        hands.call("set_agent_cursor_enabled", enabled=False)
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Practice) as web:
            threading.Thread(target=web.serve_forever, daemon=True).start()
            try:
                url = f"http://127.0.0.1:{web.server_port}/"
                browser, hwnd = chrome.start(hands, url)
                if not hwnd:
                    raise AssertionError("The test Chrome window was not found")
                time.sleep(2)
                window = page.Page(hands, browser.pid, hwnd)
                window.app = "chrome.exe"
                tab = chrome.Tab(next(p for p in chrome.pages() if p["url"] == url)["webSocketDebuggerUrl"])
                try:
                    exercise(hands, window, tab, None)
                    exercise(hands, window, tab, 10)
                    table(hands, window, tab)
                    redirect(hands, window, tab)
                    # The route-change exercise installed its own stir callback.
                    window = page.Page(hands, browser.pid, hwnd)
                    window.app = "chrome.exe"
                    for stop in (None, 10):
                        tab.call("Page.navigate", url=url + "cues")
                        cues(hands, window, tab, stop)
                finally:
                    tab.close()
            finally:
                web.shutdown()
    finally:
        chrome.stop()
        hands.close()


if __name__ == "__main__":
    main()
