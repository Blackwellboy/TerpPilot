"""What cost him something without a word: a line of his log, a saved text cut short, a wrong number in a form, a wrong column, a plan that never ran. No window, no sound, no model.

    python lab/harms_test.py
"""
import http.server
import json
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import across, agenda, brain, bulk, copies, count, dictate, gamefeed, habits, knobs, lists, media, privacy, programs, reflex, renew, styles, wake, weather
import numpy as np
OUT, failed, HOST = Path(tempfile.mkdtemp(prefix="harms-")), [], Fake(log=lambda *a, **k: None)


def check(name, ok, saw=""):
    print(f"{'ok   ' if ok else 'FAIL '} {name}" + ("" if ok else f"   {saw!r}"), flush=True)
    ok or failed.append(name)


def saw(f, *a):
    try: return f(*a)
    except Exception as e: return repr(e)


# ---- what is kept stays whole
log, fresh = OUT / "agents.jsonl", [json.dumps(dict(at=time.time(), text=t), ensure_ascii=False) for t in ("one\u2028two", "three\u0085four")]
log.write_text("\n".join(['{"at": 5, "text": "old"}', *fresh]) + "\n", "utf-8"); gone = privacy.cut(log, lambda x: privacy.when(x) > 100)
check("a new line of the log with an odd line end in it is not taken for an old one", gone == 1 and log.read_text("utf-8").split("\n")[:2] == fresh, (gone, log.read_text("utf-8")))

his = OUT / "dictation.toml"; long = "x" * 6000
his.write_text("[texts]\n" + f'"the terms" = "{long}"\n' + "".join(f'"text number {n}" = "{n}"\n' for n in range(styles.MOST + 5)), "utf-8")
kept = styles.Kept(his); kept.write(texts=dict(kept.look().texts, greeting="hello")); there = styles.Kept(his).look().texts
check("saving one text leaves a long one, and the two hundredth, as he wrote them in the file", there.get("the terms") == long and len(there) == styles.MOST + 7, (len(there), len(there.get("the terms", ""))))
his.write_text('[texts]\ngreeting = "hello"\n', "utf-8"); kept = styles.Kept(his).look(); was, styles.kept = styles.kept, kept
s = styles.Styles.__new__(styles.Styles); s.change = lambda revision, said, **new: kept.write(**new, revision=revision); his.write_text(his.read_text("utf-8") + '"by hand" = "written while he was asked"\n', "utf-8")
s.save("goodbye", "so long"); there = styles.Kept(his).look().texts; styles.kept = was
check("what he wrote in the file himself meanwhile stays", {"by hand", "goodbye"} <= there.keys(), sorted(there)[:4])

(OUT / "plan.json").unlink(missing_ok=True); copies.write(OUT / "plan.json", dict(what="film \ud83d")); check("a name with half an emoji in it stops no backup", json.loads((OUT / "plan.json").read_text("utf-8")) == dict(what="film \ud83d"))
for odd in ("null", "[]", "{}", '{"made": 3, "renames": []}'):
    (OUT / "media.json").write_text(odd, "utf-8"); m = saw(lambda: media.Media(Fake(data=OUT, log=HOST.log))); why = saw(lambda: (m.kept["made"].append("a.mp4"), m.keep()))
    check(f"a media.json that holds {odd} costs no video", json.loads((OUT / "media.json").read_text("utf-8")) == dict(made=["a.mp4"], renames=[]), why)

# ---- the right number, in the right place
for said, want in (("1.234,5", 1234.5), ("1.234.567", 1234567), ("1,234", 1234), ("1,234.5", 1234.5), ("3,5", 3.5), ("-3,5", -3.5), ("0,125", .125), ("1 234", 1234), ("12.5", 12.5), ("1.234", 1.234), ("5 of 10", 5), ("50 %", 50)):
    check(f"a slider set to {said}", saw(knobs.number, said) == (want, "%" in said), saw(knobs.number, said))
check("1.2.3 is no number, and it says so", "is not a number" in saw(knobs.number, "1.2.3"))
for said, want in (("two million", 2_000_000), ("one million two hundred thousand and five", 1_200_005), ("two thousand five hundred", 2500), ("two dozen", 24)):
    check(f"counted: {said}", count.number(said.split(), 0) == (want, len(said.split())), count.number(said.split(), 0))
t = across.Table.__new__(across.Table); t.heads, t.name = ["Package", "Unit price", "E-mail", "Names"], "the table"; type(t).lettered.fget
check("a column Age that is not there is not Package", "no one column" in saw(t.column, "Age"), saw(t.column, "Age"))
check("  and a part of the name still finds its column", [saw(t.column, x) for x in ("price", "mail", "name", "the unit price")] == [1, 2, 3, 1], [saw(t.column, x) for x in ("price", "mail", "name", "the unit price")])
check("a 0 in a cell is a 0 and not nothing", across.flat(0) == "0" and across.flat(None) == "" and not across.alike("", 0))
for said, want in (("Dr. Pepper, milk and eggs", ["Dr. Pepper", "milk", "eggs"]), ("Milk. Eggs. Bread.", ["Milk", "eggs", "bread"]), ("St. Louis ribs. Milk.", ["St. Louis ribs", "milk"])):
    check(f"on the list: {said}", lists.pieces(said, lists.SHOPPING) == want, lists.pieces(said, lists.SHOPPING))
check("1,000 g are a thousand, and 1,5 kg one and a half", [lists.amount(x)[0] for x in ("1,000 g of flour", "1,5 kg of flour")] == [1000, 1.5], [lists.amount(x)[0] for x in ("1,000 g of flour", "1,5 kg of flour")])

# ---- what he said, and not the opposite or something else
for said in ("No dark mode.", "no dark mode please", "No screenshot.", "no wifi", "no captions"):
    check(f"{said!r} switches nothing on", reflex.plain(said).startswith("i do not want any"), reflex.plain(said))
check("  and with a comma it is another wish", reflex.plain("No, dark mode.") == "dark mode", reflex.plain("No, dark mode."))
p = programs.Programs.__new__(programs.Programs); p.open = p.last = None; p.asked = p.going = lambda: []
for said, name in (("install Spotify tomorrow", None), ("uninstall Zoom in ten minutes", None), ("install Spotify at 5 pm", None), ("install Spotify", "Spotify")):
    got = saw(p.quick, said, None); check(f"{said}: {'now' if name else 'not now, and no program is called that'}", (got or {}).get("name") == name if not isinstance(got, str) else False, got)
for said, want in (("what I look for for example", "what I look for for example"), ("it is for for Anna", "it is for Anna")):
    check(f"dictated: {said}", dictate.TWICE.sub(lambda m: m[1] or m[2] or m[3], said) == want)

W = weather.Weather.__new__(weather.Weather); W.want = W.last = None
for said in ("weather in Denver, sorry, not Denver, Boulder", "weather in Lisbon, I mean Porto", "weather in Lisbon, no wait, Porto", "weather in Lisbon, make that Porto"):
    check(f"two towns are not looked up as one: {said}", W.meant(reflex.plain(said)) is None, W.meant(reflex.plain(said)))
check("  and one is, whatever it is called", [W.meant(f"weather in {x}").get("place") for x in ("nome", "notting hill", "waitsfield")] == ["nome", "notting hill", "waitsfield"])
dota = dict(map=dict(game_state="DOTA_GAMERULES_STATE_GAME_IN_PROGRESS", clock_time=60), player=dict(gold=5, team_name="radiant"), hero=dict(health=500, max_health=600, level=3)); s = dict(gamefeed.dota(dota, {}), at=time.monotonic())
check("a game that does not say whether he lives does not call him dead", s["alive"] is None and "dead" not in str(saw(gamefeed.answer, "dota", s, ["health"])) and saw(gamefeed.answer, "dota", s, ["respawn"]) is None, (s, saw(gamefeed.answer, "dota", s, ["health"])))
check("  and one that says so does", "dead" in gamefeed.answer("dota", dict(gamefeed.dota(dict(dota, hero=dict(dota["hero"], alive=False)), {}), at=time.monotonic()), ["health"]))

# ---- half an answer of a model is none
class Half(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"])); self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Connection", "close"); self.end_headers(); Half.n += 1
        for text, end in [("click 5\n", None)] + [("done \"Saved.\"", "stop")] * (Half.n == 2):
            self.wfile.write(b"data: " + json.dumps(dict(id="c", object="chat.completion.chunk", created=1, model="x", choices=[dict(index=0, delta=dict(content=text), finish_reason=end)])).encode() + b"\n\n")
        self.close_connection = True
    def log_message(self, *a): pass
Half.n = 0; server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Half); threading.Thread(target=server.serve_forever, daemon=True).start()
b = brain.OpenBrain("x", "rules", f"http://127.0.0.1:{server.server_port}/v1"); said = [saw(lambda: b.ask("go")["text"]) for _ in range(3)]; server.shutdown()
check("a server that never says how it ends is believed, one that always did and now breaks off is not", said[0] == "click 5\n" and "Saved" in said[1] and "connection closed" in said[2] and len(b.talk) == 5, (said, len(b.talk)))

# ---- plans
made = []; h = habits.Habits.__new__(habits.Habits); h.path, h.state, h.unread, h.host = OUT / "habits.json", dict(routines={}, watchers=[], schedules=[], missed=[], late=[], next=1), False, HOST
good = dict(id=1, request="open my calendar", at="09:00", days=[0], next=time.time() + 9e4); h.path.write_text(json.dumps(dict(schedules=[dict(id=2, request="x"), good, 7])), "utf-8"); h.load()
check("one broken row does not stop the other plans, and the file as it was is still there", h.state["schedules"] == [good] and '"x"' in (OUT / "habits.unreadable.json").read_text("utf-8"), h.state["schedules"])


class Enough(Exception): pass
def his_yes(*a): raise Enough
for days, want in (("mon,thu", [0, 3]), ("Monday and Thursday", [0, 3]), (["mon", "thu"], [0, 3]), ("weekdays", [0, 1, 2, 3, 4]), ("tue", [1])):
    h.his, h.when = his_yes, lambda x: made.append(x) or ""
    try: h.schedule(dict(request="open my calendar", at="09:00", days=days), None)
    except Enough: pass
    check(f"planned for {days}", made[-1]["days"] == want, made[-1])

# ---- the first words of a call are his, and not the end of what he said before it
w = wake.Wake.__new__(wake.Wake); w.s, w.told, w.mode = Fake(state="idle"), "hey pilot", ""; w.fresh(); w.at = 100.0; w.waits = lambda frame: got.append(len(w.kept)); got = []
w.kept = [np.zeros(wake.FRAME, np.float32)] * 5; w.take((100.1, bytes(2 * wake.FRAME))); w.take((130.0, bytes(2 * wake.FRAME)))
check("half a breath from before a call is not joined to what comes after it", got == [5, 0], got)

# ---- what drips ends
class Drip(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); n = 40 if self.path == "/slow" else 3; self.send_header("Content-Length", str(n + (self.path == "/short"))); self.end_headers()
        try:
            for _ in range(n): self.wfile.write(b"x"); self.wfile.flush(); time.sleep(.1 if n > 3 else 0)
        except OSError: pass
    def log_message(self, *a): pass
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Drip); threading.Thread(target=server.serve_forever, daemon=True).start(); at = f"http://127.0.0.1:{server.server_port}"
was, renew.LONG = renew.LONG, .5; t = time.time(); why = saw(renew.get, at + "/slow"); took = time.time() - t; renew.LONG = was
check("a download that only drips ends at its time", "slower" in str(why) and took < 2, (why, took))
check("  one that is whole is taken, and one that breaks off is not", renew.get(at + "/whole") == b"xxx" and "broke off" in str(saw(renew.get, at + "/short")), saw(renew.get, at + "/short"))
f = agenda.Feed.__new__(agenda.Feed); f.lock, f.tried, f.secret, f.tag, f.cal, f.wrong = threading.Lock(), 0, at + "/slow", "", None, ""
clock = agenda.time; agenda.time = Fake(time=lambda n=[0.0]: n.__setitem__(0, n[0] + 8) or n[0]); t = time.time(); f.read(); took = time.time() - t; agenda.time = clock
check("so does a calendar", f.wrong and took < 2, (f.wrong, took)); server.shutdown()

(OUT / "orders.csv").write_bytes(b"name,town\rAda,Oslo\rKim,Rome\r"); b = bulk.Bulk.__new__(bulk.Bulk); b.host = Fake(private=lambda: None)
check("a table whose lines end in the old way is read", saw(b.table, str(OUT / "orders.csv")) == [["name", "town"], ["Ada", "Oslo"], ["Kim", "Rome"]], saw(b.table, str(OUT / "orders.csv")))
print("all good" if not failed else f"{len(failed)} wrong: {'; '.join(failed)}"); sys.exit(bool(failed))
