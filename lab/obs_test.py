"""OBS over its remote control, against a stand-in that speaks obs-websocket 5. No OBS, no window, no model: an OBS on this PC is never spoken to.

    python lab/obs_test.py              the connection, his words, and the whole way through the app: request, question, order, what is said
    python lab/obs_test.py short        "clip that" up to the finished vertical video, with ffmpeg and a made-up recording
    python lab/obs_test.py page         the box in the settings, on the hidden desktop: TERPPILOT_LAB=obs python lab/aside.py lab/obs_test.py page
"""
import asyncio, base64, hashlib, itertools, json, os, shutil, socket, subprocess, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="obs-appdata-")         # nothing is looked up in the settings of a real OBS
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
part = (sys.argv[1:] or [""])[0]
if part == "page":
    from choices_test import app, check, parts, until
else:
    import soak_test as soak                # the app with every other program around it as a stand-in
    from soak_test import app, ask, check, failed, how, later, parts, until
from aiohttp import WSMsgType, web
import media, obs, pace, reflex
PASSWORD, SALT, CHALLENGE = "supersecretpassword", "lM1GncleQOaCu9lT1yeUZhFYnqhsLLP1G5lAGo3ixaI=", "+IxH4CnCiqpX1rM9scsNynZzbOe4KhDeYcTNS3PDaeY="
KNOWN = "1Ct943GAT+6YQUUX47Ia/ncufilbe6+oD6lY+5kaCu4="               # worked out with Node's crypto, not with the code under test
MADE = Path(tempfile.mkdtemp(prefix="obs-clips-"))


class Stand:
    """OBS, as far as its remote control goes. The names of requests, fields, events and the numbers of refusals are those of the protocol."""

    def __init__(self, password=PASSWORD):
        self.password, self.got, self.live, self.rec, self.paused, self.replay = password, [], False, False, False, True
        self.scene, self.lag, self.break_on, self.stuck, self.starts, self.fails, self.offers, self.joined = "Gaming", 0, "", False, 0, False, True, 0
        self.scenes = ["Starting Soon", "Gaming", "Be Right Back", "Chat & Cam", "Fin 🎬"]
        self.items = {s: [] for s in self.scenes}
        self.items["Gaming"] = [dict(sourceName="Video Capture Device", sceneItemId=1, sceneItemEnabled=True, isGroup=False, inputKind="dshow_input"), dict(sourceName="Alerts", sceneItemId=2, sceneItemEnabled=True, isGroup=True), dict(sourceName="Video Capture Device", sceneItemId=7, sceneItemEnabled=True, isGroup=False, inputKind="dshow_input")]
        self.items["Alerts"] = [dict(sourceName="Chat Overlay", sceneItemId=1, sceneItemEnabled=False, isGroup=None)]
        self.inputs = {"Mic/Aux": ["wasapi_input_capture", False], "Zweites Mikrofon": ["wasapi_input_capture", True], "Desktop Audio": ["wasapi_output_capture", False], "Music": ["ffmpeg_source", False]}
        self.away, self.dropped, self.frames, self.kind, self.voice, self.told, self.chapters = False, 1200, 60000, "hybrid", 0, [], []       # kind: of recording; voice: how loud he is before the mute
        self.sockets, up = set(), threading.Event(); self.loop = asyncio.new_event_loop()
        async def serve():
            site = web.Application(); site.add_routes([web.get("/", self.talk)]); self.runner = web.AppRunner(site); await self.runner.setup()
            s = socket.socket(); s.bind(("127.0.0.1", 0)); self.port = s.getsockname()[1]; await web.SockSite(self.runner, s).start(); up.set()
        def run(): asyncio.set_event_loop(self.loop); self.loop.run_until_complete(serve()); self.loop.run_forever()
        threading.Thread(target=run, daemon=True).start(); up.wait(5)

    async def talk(self, request):
        ws = web.WebSocketResponse(); await ws.prepare(request); self.joined += 1
        send = lambda op, d: ws.send_str(json.dumps(dict(op=op, d=d)))
        await send(0, dict(obsWebSocketVersion="5.6.3", rpcVersion=1, **(dict(authentication=dict(challenge=CHALLENGE, salt=SALT)) if self.password else {})))
        d = await ws.receive()
        if d.type != WSMsgType.TEXT: return ws
        d = json.loads(d.data)
        want = self.password and base64.b64encode(hashlib.sha256((base64.b64encode(hashlib.sha256((self.password + SALT).encode()).digest()).decode() + CHALLENGE).encode()).digest()).decode()
        if d["op"] != 1 or d["d"]["rpcVersion"] != 1: await ws.close(code=4007); return ws
        if want and d["d"].get("authentication") != want: await ws.close(code=4009, message=b"Authentication failed."); return ws
        await send(2, dict(negotiatedRpcVersion=1)); self.sockets.add(ws); wants = d["d"].get("eventSubscriptions", 2047)
        async def event(kind, **data):
            if wants & 64: await send(5, dict(eventType=kind, eventIntent=64, eventData=data))
        self.event = event
        async def meters():                 # as obs-websocket's own source has it: per channel magnitude, peak, and the peak before volume and mute
            while not ws.closed:
                if wants & 1 << 16: await send(5, dict(eventType="InputVolumeMeters", eventIntent=1 << 16, eventData=dict(inputs=[dict(inputName=n, inputLevelsMul=[[0 if m else self.voice / 2, 0 if m else self.voice, self.voice]] * 2 if "Mi" in n else [[.5, .9, .9]]) for n, (_, m) in self.inputs.items()])))
                await asyncio.sleep(.05)
        self.loop.create_task(meters())
        async for m in ws:
            if m.type != WSMsgType.TEXT: break
            r = json.loads(m.data)
            if r["op"] == 3: wants = r["d"]["eventSubscriptions"]; self.told.append(wants); await send(2, dict(negotiatedRpcVersion=1)); continue
            r = r["d"]; kind, data = r["requestType"], r.get("requestData") or {}
            if not kind.startswith("Get"): self.got.append((kind, data))
            if self.break_on == kind: await ws.close(code=1001); break
            await asyncio.sleep(self.lag)
            code, back = await self.does(kind, data)
            if kind == "GetSceneList": await ws.ping(b"are you there")          # and an odd moment for one
            await send(7, dict(requestType=kind, requestId=r["requestId"], requestStatus=dict(result=code == 100, code=code, **({} if code == 100 else dict(comment=back))), **(dict(responseData=back) if code == 100 and back else {})))
        self.sockets.discard(ws); return ws

    async def does(self, kind, d):
        out = lambda on, **more: (100, dict(outputActive=on, outputTimecode="00:00:00.000", outputDuration=3_725_000 if on else 0, outputBytes=0, **more))
        late = lambda f, s=.15: self.loop.call_later(s, f)
        def item(): return next((i for i in self.items.get(d.get("sceneName"), []) if i["sceneItemId"] == d.get("sceneItemId")), None)
        if kind == "GetSceneList": return 100, dict(currentProgramSceneName=self.scene, scenes=[dict(sceneIndex=n, sceneName=s) for n, s in enumerate(reversed(self.scenes))])
        if kind == "SetCurrentProgramScene":
            if d["sceneName"] not in self.scenes: return 600, "No source was found by the name of `" + d["sceneName"] + "`."
            if not self.stuck: self.scene = d["sceneName"]
            return 100, None
        if kind == "GetSceneItemList": return 100, dict(sceneItems=self.items[d["sceneName"]])
        if kind == "GetGroupSceneItemList": return 100, dict(sceneItems=self.items[d["sceneName"]])
        if kind in ("SetSceneItemEnabled", "GetSceneItemEnabled"):
            if not (i := item()): return 600, "No scene items were found."
            if kind[0] == "G": return 100, dict(sceneItemEnabled=i["sceneItemEnabled"])
            if not self.stuck: i["sceneItemEnabled"] = d["sceneItemEnabled"]
            return 100, None
        if kind == "GetSpecialInputs": return 100, dict(desktop1="Desktop Audio", desktop2=None, mic1="Mic/Aux", mic2=None, mic3=None, mic4=None)
        if kind == "GetInputList": return 100, dict(inputs=[dict(inputName=n, inputKind=k, unversionedInputKind=k) for n, (k, _) in self.inputs.items()])
        if kind == "GetInputMute": return 100, dict(inputMuted=self.inputs[d["inputName"]][1])
        if kind == "SetInputMute": self.inputs[d["inputName"]][1] = d["inputMuted"] != self.stuck; return 100, None
        if kind == "GetStreamStatus": return out(self.live, outputReconnecting=self.away, outputCongestion=0, outputSkippedFrames=self.dropped if self.live else 0, outputTotalFrames=self.frames if self.live else 0)
        if kind == "GetRecordStatus": return out(self.rec, outputPaused=self.paused)
        if kind == "GetReplayBufferStatus": return out(self.replay) if self.offers else (604, "Replay buffer is not available.")
        if kind in ("StartReplayBuffer", "StopReplayBuffer"): late(lambda: setattr(self, "replay", kind[2] == "a")); return 100, None
        if kind == "SaveReplayBuffer":
            if not self.replay: return 501, None
            f = MADE / f"Replay {time.strftime('%Y-%m-%d %H-%M-%S')} {len(self.got)}.mp4"
            async def write():
                await asyncio.sleep(.2)
                if (MADE / "source.mp4").exists(): shutil.copy(MADE / "source.mp4", f)
                else: f.write_bytes(b"a clip")
                await self.event("ReplayBufferSaved", savedReplayPath=f.as_posix())
            self.last = f; self.loop.create_task(write()); return 100, None
        if kind == "StartStream":
            if self.live: return 500, None
            self.starts += 1
            if self.fails: self.loop.create_task(self.event("StreamStateChanged", outputActive=False, outputState="OBS_WEBSOCKET_OUTPUT_STOPPED"))
            else: late(lambda: setattr(self, "live", True))
            return 100, None
        if kind == "StopStream": late(lambda: setattr(self, "live", False)); return (100, None) if self.live else (501, None)
        if kind == "StartRecord": self.rec = True; return 100, None
        if kind == "StopRecord": self.rec = False; f = MADE / "2026-12-23 10-00-00.mkv"; f.write_bytes(b"x" * 2_000_000); return 100, dict(outputPath=f.as_posix())
        if kind == "CreateRecordChapter" and self.kind != "old":
            if not self.rec: return 501, None
            if self.kind != "hybrid" or self.paused: return 702, "Verify that the output being used supports chapter markers."
            self.chapters.append(d.get("chapterName")); return 100, None
        if kind in ("PauseRecord", "ResumeRecord"): self.paused = kind[0] == "P"; return 100, None
        return 204, "Your request type is not valid."

    def hang_up(self): asyncio.run_coroutine_threadsafe(self.drop(), self.loop).result(5)
    async def drop(self): [await ws.close() for ws in list(self.sockets)]


def refuses(f, says):
    try: got = f()
    except obs.Trouble as e: return says in str(e) and len(str(e)) <= 160 or print("     said:", e)      # the app cuts off what is longer
    return print("     no refusal:", got)
def key(s, port, password): s.data.mkdir(parents=True, exist_ok=True); (s.data / "obs.key").write_text(json.dumps(dict(port=port, password=password)), "utf-8")


# ---- the connection -------------------------------------------------------------------
def wire():
    check("the proof is what the protocol asks for, byte for byte", obs.proof(PASSWORD, SALT, CHALLENGE) == KNOWN and obs.proof("pässwörd 🎮", "c2FsdA==", "Y2hhbGxlbmdl") == "dRAzq/3ecQ6K+nqR/TnDPhs0acb4gH/WinG13Id+VMw=")
    o = Stand(); w = obs.Wire(o.port, PASSWORD); check("it is let in with the password", w.ask("GetSceneList")["currentProgramSceneName"] == "Gaming")
    refuses_ = lambda p, says, port=o.port: refuses(lambda: obs.Wire(port, p), says)
    check("without one he hears where it stands", refuses_("", "wants its password")); check("a wrong one, too", refuses_("nope", "does not take the password")); free = socket.socket(); free.bind(("127.0.0.1", 0))
    t = time.perf_counter(); check("the remote control is off: he hears how to switch it on, within half a second", refuses_("x", "tick Enable WebSocket server", free.getsockname()[1]) and time.perf_counter() - t < .8, f"{time.perf_counter() - t:.2f} s")
    check("another program at that port is not taken for OBS", stranger())
    o.scenes += [f"Scene {n} " + "ä" * 60 for n in range(1500)]; got = w.ask("GetSceneList")["scenes"]; check("1,500 scenes, in one long message", len(got) == 1505, len(got)); del o.scenes[5:]
    w.ask("SetCurrentProgramScene", sceneName="Fin 🎬"); check("a name with any letters", o.scene == "Fin 🎬"); o.scene = "Gaming"
    sent = []; keep, w.s = w.s, Fake(sendall=sent.append); w.frame(1, b"x" * 70000); w.s = keep; b = sent[0]; mask = b[10:14]
    check("every frame it sends is masked, as OBS insists", b[1] == 255 and int.from_bytes(b[2:10], "big") == 70000 and bytes(c ^ mask[i % 4] for i, c in enumerate(b[14:])) == b"x" * 70000)
    check("OBS says no: its own reason", refuses(lambda: w.ask("SetCurrentProgramScene", sceneName="nothing"), "No source was found")); o.got.clear(); o.break_on = "StartRecord"
    check("the line breaks after an order: it is not sent again", refuses(lambda: w.ask("StartRecord"), "stopped answering") and [k for k, _ in o.got] == ["StartRecord"], o.got); check("and it knows that it is closed", not w.alive())
    o = Stand(""); check("an OBS without a password", obs.Wire(o.port, "").ask("GetInputMute", inputName="Music") == dict(inputMuted=False))


def stranger():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen()
    threading.Thread(target=lambda: s.accept()[0].sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nhi"), daemon=True).start()
    return refuses(lambda: obs.Wire(s.getsockname()[1], PASSWORD), "not the way OBS does")


# ---- his words ------------------------------------------------------------------------
WORDS = {"Switch to the be right back scene": dict(act="scene", to="Be Right Back"), "switch to the BRB scene.": dict(act="scene", to="Be Right Back"), "go to the B R B scene": dict(act="scene", to="Be Right Back"), "change the scene to starting soon": dict(act="scene", to="Starting Soon"),
         "Can you switch to chat and cam in OBS?": None, "go to the chat scene": dict(act="scene", to="Chat & Cam"), "go back to the previous scene": dict(act="scene", to="previous"), "mute my mic in OBS": dict(act="mute"), "unmute my microphone in obs": dict(act="unmute"),
         "turn my mic off on stream": dict(act="mute"), "mute the music on stream": dict(act="mute", name="Music"), "mute the desktop audio in obs": dict(act="mute", name="Desktop Audio"), "hide my webcam on stream": dict(act="source", name="Video Capture Device", to="hide"),
         "turn the webcam off in OBS": dict(act="source", name="Video Capture Device", to="hide"), "show the chat overlay in obs": dict(act="source", name="Chat Overlay", to="show"), "Clip that!": dict(act="clip", more=True), "clip that and make it vertical with subtitles": dict(act="clip", vertical=True, subtitles=True),
         "clip that for tiktok": dict(act="clip", vertical=True), "save the replay": dict(act="clip", more=True), "start the replay buffer": dict(act="replay", to="start"), "Am I live?": dict(act="status"), "am I live and how many dropped frames": dict(act="status"),
         "how's my stream doing": dict(act="status"), "what scenes do I have in obs": dict(act="status"), "Go live.": dict(act="stream", to="start"), "start streaming": dict(act="stream", to="start"), "end the stream in OBS": dict(act="stream", to="stop")}
OTHERS = ["go to the fight scene", "mute my mic", "mute the TV on stream", "show me the last scene of the film", "clip the coupon", "stop the stream", "where does he live", "go live with your sister", "hide the sidebar", "start recording", "is the train live", "show my notes on stream"]


def talk():
    o, s = Stand(), session(); key(s, o.port, PASSWORD); a = s.host.obs; quick = lambda t: a.quick(reflex.plain(t))
    o.items["Gaming"].append(dict(sourceName="Mic", sceneItemId=8, sceneItemEnabled=True, inputKind="wasapi_input_capture"))
    for way, act in (("off", "mute"), ("on", "unmute")):
        got = quick(f"turn {way} my mic in OBS"); check(f"turn {way} my mic means all microphones, even with a source called Mic", got == dict(do="obs", act=act), got)
    o.items["Gaming"].append(dict(sourceName="Mike", sceneItemId=10, sceneItemEnabled=False, inputKind="browser_source"))
    got = quick("turn on Mike in OBS"); check("show a guest called Mike without opening my microphone", got == dict(do="obs", act="source", name="Mike", to="show"), got)
    for said, want in WORDS.items():
        got = quick(said); check(f"{said!r}", got == (want and dict(want, do="obs")), got if got != (want and dict(want, do="obs")) else "")
    for said in OTHERS: check(f"{said!r} is not for OBS", quick(said) is None, quick(said) or "")
    for item in o.items["Gaming"]:
        if item.get("inputKind") == "dshow_input": item["sourceName"] = "Camera"
    o.items["Gaming"].append(dict(sourceName="Webcam Frame", sceneItemId=9, sceneItemEnabled=True, inputKind="image_source"))
    got = quick("hide my webcam on stream"); check("hide the camera, not its frame", got == dict(do="obs", act="source", name="Camera", to="hide"), got)
    o.items["Gaming"][-1]["sourceName"] = "Webcam"
    check("another source with that exact name still counts", quick("hide my webcam on stream")["name"] == "Webcam")
    asks, l, h = [], s.terppilot, s.host; h.approve = lambda what: asks.append(what) or True
    def must(how, text, name=""): asks.clear(); l.goal = text; a.allowed(how, "x", name); return bool(asks)
    named = [("scene", "switch to the game", "Gaming"), ("scene", "go to starting soon", "StartingSoon"), ("scene", "switch to scene 2", "Scene 2"), ("scene", "wechsle zur Szene Pause", "Pause"), ("scene", "switch to 游戏", "游戏"), ("source", "hide my cam", "Main Camera"), ("mic on", "turn my mic back on"), ("mic on", "unmute me")]
    other = [("scene", "we are finished, show me the page", "Fin 🎬"), ("scene", "show me how to print this", "Private Desktop"), ("source", "what came up on stream", "Webcam"), ("mic on", "unmute the music"), ("mic on", "what does it say about my mic on this page"), ("mic on", "")]
    check("named in his own words: no question", not [x for x in named if must(*x)], [x for x in named if must(*x)]); check("not named, or only a word that looks like it: a question", all(must(*x) for x in other), [x for x in other if not must(*x)])
    obs.there, was = lambda: False, obs.there; a.on.close(); a.on = None; a.seen = 0, False; check("OBS is not open: nothing is taken for it", not any(quick(t) for t in WORDS)); obs.there = was; a.seen = 0, False; return s


# ---- the whole way ----------------------------------------------------------------------
def session():
    how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", ["obs", "media"]
    soak.seen.clear(); s = app.Session(soak.push, set(), soak.OUT / "data/calls"); s.host.media.rec = MADE; return s
def cards(): return [m for m in soak.seen if m["t"] == "hold"]
def asked(s, text, yes, before=lambda: None):
    """A request that asks, and his click. Gives the card, and what came of it."""
    soak.seen.clear(); r = later(s, text); until(lambda: s.pending, 10); card = cards(); before(); s.answer(yes, "click"); return card and (card[0]["what"], card[0]["item"]), r(40)


def way():
    o, s = Stand(), session(); a = s.host.obs; said = lambda t, **k: ask(s, t, **k)[:2]; orders = lambda: [k for k, _ in o.got]
    key(s, o.port, "wrong one"); r = said("mute my mic in obs"); check("a wrong password: he hears it, and the settings open", "does not take the password" in r[1] and any(m.get("do") == "open-panel" for m in soak.seen), r)
    s.host.clicked(dict(t="obs", do="key", password=PASSWORD, port=str(o.port))); m = [m for m in soak.seen if m["t"] == "obs"][-1]; check("the box in the settings lets it in and never gets the password back", m["ok"] and m["has"] and "5 scenes" in m["say"] and PASSWORD not in json.dumps(soak.seen), m)
    r = said("switch to the BRB scene"); check("switch the scene", o.scene == "Be Right Back" and r == ("done", "Switched OBS to Be Right Back."), (r, o.scene)); said("switch to the be right back scene"); check("once more changes nothing", orders().count("SetCurrentProgramScene") == 1, orders())
    r = said("go to the previous scene"); check("and back to the one before", o.scene == "Gaming", r); r = said("undo that"); check("undo that: the scene from before", o.scene == "Be Right Back", (r, o.scene)); said("go to the gaming scene")
    o.scene = "Chat & Cam"; r = said("undo that"); check("somebody switched since: undo leaves it", o.scene == "Chat & Cam" and "changed the scene in OBS since" in r[1], r); o.scene = "Gaming"
    o.stuck = True; r = said("switch to the BRB scene"); check("OBS did not do it: it does not say done", r[0] == "fail" and "did not switch" in r[1], r); o.stuck = False
    r = said("hide my webcam on stream"); check("hide a source, every copy of it in the scene", [i["sceneItemEnabled"] for i in o.items["Gaming"]] == [False, True, False], r); said("undo that"); check("and undo", [i["sceneItemEnabled"] for i in o.items["Gaming"]] == [True, True, True])
    r = said("show the chat overlay in obs"); check("a source inside a group", o.items["Alerts"][0]["sceneItemEnabled"], r)
    mics = lambda: (o.inputs["Mic/Aux"][1], o.inputs["Zweites Mikrofon"][1]); o.inputs["Zweites Mikrofon"][1] = False
    r = said("mute my mic in obs"); check("mute: every microphone, also one added as a source", mics() == (True, True) and r[1] == "Muted your microphone in OBS.", (r, mics())); said("unmute my mic in obs"); check("unmute: those it muted", mics() == (False, False), mics())
    o.inputs["Zweites Mikrofon"][1] = True; said("mute my mic in obs"); said("unmute my mic in obs"); check("one that he had muted himself stays muted", mics() == (False, True), mics())
    o.inputs["Zweites Mikrofon"][1] = False; said("mute my mic in obs"); o.inputs["Mic/Aux"][1] = False; said("mute my mic in obs"); said("unmute my mic in obs"); check("he opened one in OBS and had it muted again: unmute opens both, not only that one", mics() == (False, False), mics())
    said("mute my mic in obs"); said("undo that"); o.inputs["Zweites Mikrofon"][1] = True; said("mute my mic in obs"); said("unmute my mic in obs"); check("muted here, undone, then muted by himself: that one stays muted", mics() == (False, True), mics())
    r = said("am i live"); check("am I live: no", r[1] == "You are not live. The scene is Gaming.", r); r = said("am i recording"); check("am I recording: no", "not recording" in r[1], r); check("nothing of all this asked him", not cards())

    # the stream: every way asks
    card, r = asked(s, "go live", False); check("go live asks, with what everybody would see; his no is a no", card == ("Go live in OBS", "Scene: Gaming. Microphone on") and not o.live and "StartStream" not in orders(), (card, r))
    card, r = asked(s, "go live", True, lambda: setattr(o, "scene", "Fin 🎬")); check("the scene changed while it asked: that yes was for another one", not o.live and "changed while I asked" in r[1], r); o.scene = "Gaming"
    o.fails = True; card, r = asked(s, "start streaming", True); check("OBS cannot start it: he hears that", not o.live and "not live yet" in r[1], r); o.fails, o.starts = False, 0
    card, r = asked(s, "go live", True); check("his yes starts it, once, and it is read back", o.live and o.starts == 1 and r[1] == "You are live.", (r, o.starts)); r = said("go live"); check("live already: no question, no order", r[1] == "You are live already." and o.starts == 1, r)
    r = said("am i live and how many dropped frames"); check("am I live: for how long, and what was lost", "You are live, for 1 hour 2 minutes. 1,200 of 60,000 frames dropped, 2.0 percent." in r[1], r); r = said("undo that"); check("undo that never ends a stream", o.live and "StopStream" not in orders(), r)
    how(steps=[dict(do="obs", act="stream", to="stop"), dict(do="answer", say="Done.")]); card, r = asked(s, "we are finished here, wrap it up in obs", False); check("the brain wants to end it: asks as well, and no is no", card and card[0] == "End the stream in OBS" and card[1].startswith("You have been live for") and o.live and r[0] == "declined", (card, r))
    card, r = asked(s, "end the stream", True); check("end the stream: asks, then does", not o.live and r[1] == "The stream has ended.", r)

    # what a page can make the brain write
    def page_wants(step, text, yes=False): o.got.clear(); how(steps=[dict(step, do="obs"), dict(do="answer", say="ok")]); soak.seen.clear(); r = later(s, text); until(lambda: s.pending or r(0.01), 10); card = cards(); s.answer(yes, "click") if s.pending else None; r(40); return card and card[0]["what"]
    said("unmute my mic in obs"); said("mute my mic in obs"); check("he unmuted a while ago; now a page wants it: asks", page_wants(dict(act="unmute"), "what does this page say about my mic on obs") == "Unmute your microphone in OBS" and not o.got, o.got)
    check("the music is not the microphone: asks", page_wants(dict(act="unmute"), "put the music louder again in obs, the page says how") == "Unmute your microphone in OBS" and not o.got, o.got)
    check("a scene he did not name: asks", page_wants(dict(act="scene", to="Fin 🎬"), "go through this page about my stream and show me the tips") == "Switch OBS to Fin 🎬" and not o.got, o.got)
    check("a source he did not name: asks", page_wants(dict(act="source", name="Chat Overlay", to="hide"), "turn to the page about obs and show me the tips") == "Hide Chat Overlay in OBS" and not o.got, o.got)
    check("one he named in his own way does not", not page_wants(dict(act="source", name="webcam", to="hide"), "they still see my face cam on stream, take that away") and o.got, o.got); said("undo that")
    said("mute my mic in obs"); o.got.clear(); how(steps=[dict(do="obs", act="unmute", name="Zweites Mikrofon"), dict(do="answer", say="ok")]); card, r = asked(s, "what does this page say about obs", False); check("he did not say so, though he spoke of muting just before: opening a microphone asks", card and "Unmute Zweites Mikrofon" in card[0] and not o.got, (card, o.got))
    how(steps=[dict(do="obs", act="scene", to="chat & cam"), dict(do="done", say="Switched.")]); r = said("put the one with the chat on in obs"); check("the brain knows the scenes by name and switches", o.scene == "Chat & Cam", r)
    heard = soak.got("claude")[-1]["what"] + soak.got("claude")[-2]["what"]; check("it was given the steps and the names", '"act":"clip"' in heard and "Starting Soon" in heard, heard[-300:]); check("nothing about OBS goes with other requests", not a.PROMPT and (setattr(s.host, "asked", "open the shop"), setattr(s.terppilot, "spoken", "open the shop"), a.around())[2] == "")
    check("other programs cannot use it", s.outside.barred(dict(do="obs", act="stream", to="start")))

    from pilot import GUARDS; check("the button in the window of OBS that ends a stream asks as well", all(GUARDS.search(x) for x in ("Stop Streaming", "End stream")) and not GUARDS.search("How to stop streaming lag"))
    # clips
    o.replay = False; r = said("clip that"); check("no replay was running: nothing is claimed", "was not keeping the last moments" in r[1] and "SaveReplayBuffer" not in orders(), r); o.offers = False; r = said("clip that"); check("switched off in OBS: he hears where", "Settings, Output, Replay Buffer" in r[1], r); o.offers = True
    obs.game = lambda: ""         # not what he really has full screen while this runs
    r = said("start the replay buffer"); check("start the replay buffer", o.replay, r); r = said("clip that"); check("clip that: saved, and it says which file", o.last.is_file() and o.last.name in r[1] and orders().count("SaveReplayBuffer") == 1, r); check("and \"it\" is that clip now", s.host.media.it() == o.last)
    obs.game, was = lambda: "ELDEN RING", obs.game; r = said("clip that"); obs.game = was; new = s.host.media.it(); check("a clip of a game has its name", new.name.startswith("ELDEN RING 2") and new.is_file() and not o.last.exists() and new.name in r[1], (new, r))
    did = []; keep, s.host.media.serve = s.host.media.serve, lambda step, window=None: did.append(step) or "On it"; r = said("clip that and make it vertical with subtitles"); s.host.media.serve = keep; check("vertical with subtitles goes to the part that cuts videos", did and did[0]["vertical"] and did[0]["subtitles"] and s.host.media.it() == o.last and "On it" in r[1], (did, r))
    keep, s.host.media.serve = s.host.media.serve, lambda step, window=None: did.append(step) or "On it"; did.clear(); r = said("clip that for tiktok with subtitles"); s.host.media.serve = keep; check("the same in one breath", did and did[0]["vertical"] and did[0]["subtitles"] and "On it, vertical and with subtitles." in r[1], (did, r))

    # recording, as system.py asks for it
    import system; sys_ = system.System.__new__(system.System); sys_.host, sys_.button = s.host, lambda n: 1 / 0
    check("recording goes over the remote control once it is set up", sys_.do_record(dict(to="start"), None) is None and o.rec); check("already recording", "already" in sys_.do_record(dict(to="start"), None)); sys_.do_record(dict(to="pause"), None); check("start while it is paused: it does not say that it is recording", o.paused and "is paused" in (sys_.do_record(dict(to="start"), None) or ""))
    check("pause and resume", o.paused and sys_.do_record(dict(to="resume"), None) is None and not o.paused)
    check("stop: the very file", sys_.do_record(dict(to="stop"), None) == "Stopped. The recording is 2026-12-23 10-00-00.mkv, 2 MB." and not o.rec); check("pause without a recording", refuses(lambda: sys_.do_record(dict(to="pause"), None), "not recording"))

    # it goes away and comes back; what is written down
    o.lag, t = 3, time.perf_counter(); a.around(); first = time.perf_counter() - t; t = time.perf_counter(); a.around(), a.quick("switch to the brb scene"); check("OBS hangs: that holds him up once and briefly, then not again for a minute", first < 2.5 and time.perf_counter() - t < .5, f"{first:.1f} s, then {time.perf_counter() - t:.2f} s"); o.lag, a.shut = 0, 0
    n = o.joined; o.hang_up(); r = said("mute the music on stream"); check("OBS was started again in between: the next request connects anew", o.inputs["Music"][1] and o.joined == n + 1, (r, o.joined - n))
    o.got.clear(); o.break_on = "SetInputMute"; r = said("unmute the music in obs"); check("the line breaks in the middle: one order, and it does not say done", orders() == ["SetInputMute"] and r[0] == "fail" and "stopped answering" in r[1], (r, orders())); o.break_on = ""
    s.log("said", text=f"the word is {PASSWORD}, really"); logs = "".join(p.read_text("utf-8") for p in soak.OUT.rglob("*") if p.is_file() and p.name != "obs.key"); check("the password is in no log and went to no model", PASSWORD not in logs and "Go live in OBS" in logs)
    s.host.approve, turn = lambda *x: True, itertools.cycle(["Gaming", "Be Right Back"])
    def order(): t = time.perf_counter(); a.serve(dict(do="obs", act="scene", to=next(turn))); return 1000 * (time.perf_counter() - t)
    good, ms = pace.within(100, order); ms.sort(); check("20 orders in a row, each read back, none over 100 ms", good, f"middle {ms[10]:.0f} ms, slowest {ms[-1]:.0f} ms")
    s.host.clicked(dict(t="obs", do="forget")); m = [m for m in soak.seen if m["t"] == "obs"][-1]; check("forget it: gone, and the old line is not used on", not (s.data / "obs.key").exists() and not m["has"] and not m["ok"], m); return s


# ---- while he is live, and chapters ---------------------------------------------------
def health():
    """The rules by themselves: numbers in, lines out, no waiting."""
    def run(looks):                         # (seconds, dropped, all, reconnecting, muted, loud) every 3 seconds
        h, out = obs.Health(), []
        for n, (lost, every, away, muted, loud) in enumerate(looks):
            if line := h.see(3.0 * n, dict(outputSkippedFrames=lost, outputTotalFrames=every, outputReconnecting=away), muted, loud): out.append((3 * n, line))
        return out
    calm = [(1200, 180 * n, False, False, 60) for n in range(40)]; check("a good stream, though frames were lost before: no word", run(calm) == [], run(calm))
    drops = [(18 * min(n, 10), 180 * n, False, False, 0) for n in range(60)]; got = run(drops); check("frames drop: once, and once when it is over", [x for _, x in got] == ["OBS is dropping frames: 10 percent in the last 15 seconds.", "OBS drops no more frames."] and got[0][0] == 15 and got[1][0] >= 45, got)
    got = run([(n // 2, 180 * n, False, False, 0) for n in range(60)]); check("one frame in 360: no word", got == [], got)
    got = run([(18 * n if n % 8 < 6 else 18 * (n - n % 8 + 6), 180 * n, False, False, 0) for n in range(80)]); check("drops that come and go: one line, not ten", len(got) == 1, got)
    got = run([(5000, 180 * n, False, False, 0) for n in range(9)] + [(0, 180 * n, False, False, 0) for n in range(9)]); check("a new count from zero is no trouble", got == [], got)
    got = run([(0, 180 * n, 5 <= n < 9 or n == 11, False, 0) for n in range(30)]); check("the connection: once, also when it goes again at once, and once when it holds", [x for _, x in got] == ["OBS lost the connection to your stream and is trying to get it back.", "Your stream is connected again."] and got[0][0] == 15 and got[1][0] >= 48, got)
    got = run([(0, 180 * n, False, 3 <= n < 20, 25) for n in range(30)]); check("he talks while muted: once, and once when it is on", [x for _, x in got] == ["You are talking, but your microphone is muted in OBS.", "Your microphone is on again in OBS."] and got[1][0] == 60, got)
    check("muted and quiet, or a door that slams: no word", run([(0, 180 * n, False, True, 20 * (n % 9 == 4)) for n in range(60)]) == []); check("he talks and is not muted: no word", run([(0, 180 * n, False, False, 60) for n in range(60)]) == [])
    h = obs.Health(); [h.see(3.0 * n, dict(outputSkippedFrames=0, outputTotalFrames=180 * n), False, 0) for n in range(7)]; got = h.see(300, dict(outputSkippedFrames=900, outputTotalFrames=18000), False, 0); check("nobody looked for minutes: that is not taken for the last 15 seconds", got == "", got)
    got = run([(0, 180 * n, n == 5, 2 <= n, 60 * (n >= 5)) for n in range(6)]); check("two at once stand in one line, or the second would hide the first", len(got) == 1 and "lost the connection" in got[0][1] and "muted" in got[0][1], got)


def live():
    """The same over the line, with the whole app around it. Three seconds are a tenth here."""
    o, s = Stand(), session(); key(s, o.port, PASSWORD); a = s.host.obs; notes = lambda: [m["text"] for m in soak.seen if m["t"] == "note"]; obs.EVERY = .1; soak.seen.clear()
    o.inputs["Zweites Mikrofon"][1] = False; a.look_after(False); check("not live: nobody looks", a.care is None and not o.joined)
    o.live, o.voice = True, .4; a.look_after(True); one = a.care; a.look_after(True); time.sleep(.6); check("live: one looks, and all is well", a.care is one and one.is_alive() and not notes(), notes()); check("levels are not asked for while the microphone is on", not o.told, o.told)
    o.inputs["Mic/Aux"][1] = True; time.sleep(.4); check("one of two microphones is muted: he is heard, no word", not notes() and not o.told, notes()); n = o.joined
    o.inputs["Zweites Mikrofon"][1] = True; check("both are, and he talks: one line", until(lambda: notes() == ["You are talking, but your microphone is muted in OBS."], 12), notes()); time.sleep(.5); check("not again, and over the same line", len(notes()) == 1 and o.told == [64 | 1 << 16] and o.joined == n, (notes(), o.told))
    r = ask(s, "clip that")[:2]; check("clip that still hears of its clip among all the levels", r[0] == "done" and "Clipped" in r[1], r)
    soak.seen.clear(); o.inputs["Mic/Aux"][1] = False; check("on again: said, and no more levels", until(lambda: notes() == ["Your microphone is on again in OBS."], 5) and until(lambda: o.told[-1] == 64, 2), (notes(), o.told))
    soak.seen.clear(); o.away = True; check("OBS reconnects: one line", until(lambda: len(notes()) == 1 and "lost the connection" in notes()[0], 5), notes()); o.live = o.away = False; check("and it did not come back: said", until(lambda: "has ended" in notes()[-1], 5), notes())
    check("none of it is ever said out loud: viewers would hear it", not [m for m in soak.seen if m["t"] in ("saying", "say")], soak.seen); check("nothing in OBS was changed by looking", {k for k, _ in o.got} <= {"SaveReplayBuffer"}, o.got)
    a.look_after(False); check("the stream is over: nobody looks any more", until(lambda: not one.is_alive(), 3))
    w = a.wire(); w.meters = True; w.keep(dict(op=5, d=dict(eventType="InputVolumeMeters", eventData=dict(inputs=[None, dict(inputName="Mic/Aux", inputLevelsMul=[[0, 0, .5]])])))); check("a sound that was just taken out does no harm", w.loud["Mic/Aux"] == 1); w.meters = False
    keep, w.events, busy = w.events, obs.collections.deque(), [1]; sys.setswitchinterval(1e-5); threading.Thread(target=lambda: [w.events.append(dict(eventType="ReplayBufferStateChanged", eventData={})) or time.sleep(0) for _ in iter(lambda: bool(busy), False)], daemon=True).start()       # as the thread that looks after the stream does
    r = ask(s, "clip that")[:2]; busy.clear(); w.events = keep; sys.setswitchinterval(.005); check("another thread puts events in while the clip waits for its own: it is found", r[0] == "done" and "Clipped" in r[1], r)
    look, logs, a.host.log, was = a.look, [], lambda *x, **k: logs.append(k), a.host.log; a.look = lambda h: 1 / 0; a.look_after(True); time.sleep(.5); a.look_after(False); a.care.join(3); a.look, a.host.log = look, was; check("the same trouble is written down once, not every three seconds", len(logs) == 1, logs)
    o.live = o.inputs["Mic/Aux"][1] = True; a.look_after(True); until(lambda: w.meters, 3); had = w.meters; a.look = lambda h: 1 / 0; a.look_after(False); a.care.join(3); a.look = look; check("the last look broke off: levels are off all the same", had and not w.meters and until(lambda: o.told[-1] == 64, 2), (had, w.meters, o.told[-2:]))
    key(s, o.port, "wrong one"); n = o.joined; a.look_after(True)
    for _ in range(5): time.sleep(.15); a.shut = 0
    check("a wrong password is not tried again and again while he streams", o.joined == n + 1, o.joined - n); key(s, o.port, PASSWORD); check("the right one counts at once", until(lambda: setattr(a, "shut", 0) or a.on, 3)); a.look_after(False); a.care.join(3); obs.EVERY = 3; return s


def chapters():
    o, s = Stand(), session(); key(s, o.port, PASSWORD); a = s.host.obs; said = lambda t: ask(s, t)[:2]
    def quick(t): s.host.asked = reflex.smooth(t); return a.quick(reflex.plain(s.host.asked))
    names = {"Mark that: great fight": "great fight", "mark that moment: Boss down!": "Boss down", "can you mark this: Ada's best run, please": "Ada's best run", "add a chapter called The Long Way": "The Long Way", "Mark that.": None, "mark this moment": None, "add a chapter here": None, "put a chapter mark in the recording": None}
    others = ["mark that as read", "mark that mail as unread", "mark that, close the tab", "mark this row yellow", "mark that: great fight, then open Discord", "mark that: great and close the window", "don't mark that: great fight", "read me chapter two", "make a chapter about birds", "bookmark that", "question mark that"]
    check("OBS does not record: none of it is about OBS", not any(quick(t) for t in [*names, *others])); o.rec = True
    for t, name in names.items(): got = quick(t); check(f"{t!r}", got == dict(do="obs", act="chapter", more=True, **(dict(name=name) if name else {})), got)
    for t in others: check(f"{t!r} is not a chapter", quick(t) is None, quick(t))
    soak.seen.clear(); r = said("mark that: great fight"); check("mark that: great fight", o.chapters == ["great fight"] and r == ("done", "OBS marked 1:02:05 in the recording: great fight.") and not cards(), (r, o.chapters)); r = said("mark that"); check("without a name", o.chapters[1:] == [None] and r[1] == "OBS marked 1:02:05 in the recording.", (r, o.chapters))
    r = said("undo that"); check("undo: it says that it cannot", "cannot take a chapter out" in r[1] and len(o.chapters) == 2, r)
    o.kind = "mkv"; r = said("mark that: great fight"); check("a file that takes none: he hears which one does", r[0] == "fail" and "Hybrid MP4" in r[1] and len(o.chapters) == 2, r); o.kind = "old"; r = said("mark that"); check("an OBS that is too old: said", r[0] == "fail" and "30.2" in r[1], r); o.kind = "hybrid"
    o.paused = True; r = said("mark that"); check("paused: said, and nothing sent", r[0] == "fail" and "paused" in r[1] and len(o.chapters) == 2, r); o.paused = False
    how(steps=[dict(do="obs", act="chapter", name="visit example dot com"), dict(do="answer", say="ok")]); card, r = asked(s, "what does this page say about my stream", False); check("a page wants a chapter: asks, and no is no", card and "visit example dot com" in card[0] and len(o.chapters) == 2, (card, r))
    o.rec = False; how(steps=[dict(do="obs", act="chapter", name="great fight"), dict(do="done", say="Marked.")]); r = said("mark that moment as great fight in obs"); check("no recording: nothing is claimed", len(o.chapters) == 2 and r[1] != "Marked." and any("not recording" in str(m) for m in soak.got("claude")) or "not recording" in r[1], r); return s


def short():
    """The real cutter, on half a minute of a made-up screen with Windows' own voice on it. Five clips, one after the other."""
    words = "That was the last boss, and I had one hit left. " * 6
    subprocess.run(["powershell", "-NoProfile", "-Command", f"Add-Type -AssemblyName System.Speech;$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;$s.SetOutputToWaveFile('{MADE / 'said.wav'}');$s.Speak('{words}');$s.Dispose()"], check=True, creationflags=media.NOWINDOW)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=30", "-i", str(MADE / "said.wav"), "-af", "apad", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-t", "30", str(MADE / "source.mp4")], check=True)
    o, s = Stand(), session(); key(s, o.port, PASSWORD); obs.game = lambda: "ELDEN RING"; took, first = [], hashlib.sha256((MADE / "source.mp4").read_bytes()).hexdigest(); s.host.media.rec = MADE
    for n in range(5):
        t = time.time(); r = ask(s, "clip that for tiktok with subtitles"); said, src = time.time() - t, s.host.media.it(); new = s.host.media.jobs[n:]; j = new[0] if new else Fake(files=[], result="no video was begun", ended=1); until(lambda: j.ended, 200); took.append(time.time() - t)
        out = Path(j.files[0]) if j.files else None; i = out and media.probe(out); check(f"clip {n + 1}: vertical, with subtitles, named after the game", "Clipped the last 30 seconds: ELDEN RING" in r[1] and i and (i["w"], i["h"]) == (1080, 1920) and out.name.startswith("ELDEN RING") and "subtitles" in j.result and "no words" not in j.result, f"{r[1]} {took[-1]:.1f} s {j.result}")
        check("the clip itself is as OBS wrote it", hashlib.sha256(src.read_bytes()).hexdigest() == first)
    print(f"      answered in {said:.1f} s; from the words to the finished short: {', '.join(f'{t:.0f}' for t in took)} s, middle {sorted(took)[2]:.1f} s"); return s


def page():
    """The box in the real settings window: a wrong password, the right one, forget it."""
    import bar_test, choices_test as c
    A, a = c.serve("Anna", "small-one"); c.choices.SERVERS, c.choices.SPEECH = {a: "Ollama"}, []; c.accounts.state, c.accounts.used = lambda who: "missing", lambda s=None: []
    c.write(f'[brain]\nuse = "local"\naddress = "{a}"\nmodel = "small-one"\n[voice]\nuse = "none"\n[ears]\nuse = "off"\n[addons]\nuse = ["obs"]\n')
    o, free = Stand(), socket.socket(); free.bind(("127.0.0.1", 0)); at = free.getsockname()[1]; free.close(); server = app.Server(port=at, logs=c.HOME / "data" / "calls"); app.DATA = c.HOME / "data"; pics = Path(tempfile.gettempdir()) / "terppilot-obs-page"; pics.mkdir(exist_ok=True); code = [1]

    def drive():
        try:
            js = lambda code: bar_test.ask(server, window="panel", js=code); last = lambda: next((m for _, m in reversed(list(server.seen.queue)) if m.get("t") == "obs"), {})
            shot = lambda name: (js("[...document.querySelectorAll('.set')].find(e=>e.innerText.startsWith('OBS')).scrollIntoView({block:'center'});1"), time.sleep(.4), bar_test.ask(server, window="panel", picture=str(pics / f"{name}.png")))
            put = lambda password: js(f"(()=>{{const put=(k,v)=>{{const e=document.querySelector(`[data-k='obs ${{k}}']`);e.value=v;e.dispatchEvent(new Event('input'))}};put('password',{json.dumps(password)});put('port','{o.port}');document.querySelector(\"[data-k='obs port']\").form.requestSubmit();return 1}})()")
            until(lambda: getattr(server, "windows", None) and server.session, 60); server.push(t="shell", do="open-panel", page="settings"); until(lambda: "panel" in server.others.values()); box = lambda: js("[...document.querySelectorAll('.set')].find(e=>e.innerText.startsWith('OBS'))?.innerText||''")
            check("the box is there and says where to look", until(lambda: "WebSocket Server Settings" in box(), 30), box()); shot("page-1")
            put("wrong"); check("a wrong password: it says so", until(lambda: "does not take the password" in box()), box()); shot("page-2")
            put(PASSWORD); check("the right one", until(lambda: "Connected. 5 scenes" in box()), box()); shot("page-3"); check("it is not in the page any more, and never came back", PASSWORD not in js("document.documentElement.outerHTML") and js("document.querySelector(\"[data-k='obs password']\").value") == "" and not any(PASSWORD in json.dumps(m, default=str) for _, m in list(server.seen.queue) if not m.get("role") and m.get("do") != "test"))
            js("document.querySelector(\"[data-k='obs forget']\").click();1"); check("forget it", until(lambda: last().get("has") is False) and not (c.HOME / "data/obs.key").exists(), last())
            check("nothing sticks out", js("document.documentElement.scrollWidth<=innerWidth")); trouble = [m for _, m in list(server.seen.queue) if m.get("t") in ("shell trouble", "shell crash")]; check("no trouble in the window", not trouble, trouble); code[0] = int(c.bad > 0)
        except Exception: import traceback; traceback.print_exc()
        print(f"{c.good}/{c.good + c.bad}"); shutil.rmtree(MADE, True); shutil.rmtree(os.environ["APPDATA"], True); server.closed.set()
    threading.Thread(target=drive, daemon=True).start(); app.os._exit = lambda _: sys.exit(code[0]); app.main(server, c.HOME / "data", ("--test",))


obs.there = lambda: True                    # from here on "OBS" is the stand-in, and only at the port in obs.key
if __name__ == "__main__" and part == "page": page()
elif __name__ == "__main__":
    for name, f in {n: globals()[n] for n in ([part] if part else ["wire", "talk", "way", "health", "live", "chapters"])}.items():
        print("==", name, flush=True); s = None
        try: s = f()
        except Exception as e: import traceback; traceback.print_exc(); check(f"{name} ran", False, repr(e))
        if hasattr(s, "close"): s.close()
        (soak.OUT / "data/obs.key").unlink(missing_ok=True)
    check("no thread died", not soak.died, soak.died)
    for p in soak.psutil.Process().children(recursive=True):
        try: p.kill()
        except soak.psutil.NoSuchProcess: pass          # it ended by itself just now
    shutil.rmtree(MADE, True); shutil.rmtree(os.environ["APPDATA"], True)
    print("FAILED: " + ", ".join(failed) if failed else "obs: all good", flush=True); os._exit(bool(failed))
