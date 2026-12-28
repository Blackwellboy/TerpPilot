"""F102. Hold a call open at a deterministic barrier, then test Stop and reconnect.

Only the call and dispatch methods are loaded. No audio, app, network or real job.
Run this file directly. Each case must complete before the connection times out.
"""
import asyncio, ast, time, collections, queue, re, functools
from types import SimpleNamespace as NS
from pathlib import Path
import sys, json, tempfile, threading
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'src'))
import words, tongue

def noop(*a, **kw):
    pass

def off(*a, **kw):
    return False

class Voice:
    pass

class End(Exception):
    pass

def point(*a, **kw):
    return None

def stop_at(goal):
    raise End(goal)

def identity(x):
    return x

def observe(d):
    return dict(data=d, type='bytes') if isinstance(d, bytes) else dict(data=json.dumps(d), type='json')

# Avoid loading the desktop, transcription and network stacks.
tree = ast.parse((root / 'src/app.py').read_bytes())
methods = {'Session': 'start open forget ring_up finish end shut dropped no_head sound stop drop_speech unasked clicked hurried answer written errand carry_out'.split(), 'Server': 'live asks'.split(), 'LiveTask': ['__init__']}
tree.body = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name in (*methods, 'Errand') or (isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', None) in ('CALLS', 'BRIEF', 'LATE', 'BACK'))]
for c in tree.body:
    if isinstance(c, ast.ClassDef) and c.name in methods:
        c.body = [x for x in c.body if getattr(x, 'name', None) in methods[c.name]]
        assert len(c.body) == len(methods[c.name]), (c.name, [x.name for x in c.body])

WSMsgType = NS(BINARY='bytes', TEXT='json')
native = NS(locked=off)
parts = NS(shown=lambda: dict(voice=dict(use='fake'), brain=dict(use='local')))
access = NS(told=lambda: dict(t='access'), manual=off)
silent = NS(on=False)
VOICES = ['synthetic']
plainly = str
accounts = NS(whose=point)
helps = lambda x: {}
spare_voice = NS(start=lambda s, go: go(), tell=noop, over=noop)
spare = NS(between=noop, hand=lambda s: NS(acquire=noop))
sent = NS(BOOK=NS(begin=stop_at))
meter = NS(book=NS(begin=noop, live=noop, stop=noop, save=noop))
door = NS(ask=point)
dictate = NS(Dictation=lambda s: NS(on=False, drop=noop), Withheld=noop)
held = glide = NS(let_go=noop)
extras = NS(those=lambda *a: [])
outside = NS(Job=type('Outside', (), {}))
begun = NS(Part=type('Part', (), {}))
horizon = NS(Watch=type('Watch', (), {}))

class Head:
    pass
privacy = NS(CALENDAR=re.compile('(?!)'))
real_threads = threading
cases = []

def check(n, x, info=None):
    print('PASS' if x else 'FAIL', n, info if info is not None else '')
    cases.append(bool(x))

class Drain(queue.Queue):
    """Run the real queue consumer up to its first work dispatch, then answer locally."""

    def get(self, *args, **kw):
        return super().get(block=False)

    def put(self, item):
        super().put(item)
        self.drain()

    def drain(self):
        try:
            s.carry_out()
        except queue.Empty:
            pass
        except End as end:
            dispatched.append(str(end))
            back = s.job[3]
            if isinstance(back, Errand):
                back.put(dict(status='done', say=''))

class Delayed:
    """Hold bar submissions until the fixture has delivered the requested cancellation."""

    def __init__(self, target, args=(), kwargs=None, daemon=False, **kw):
        self.task = lambda: target(*args, **kwargs or {})

    def start(self):
        workers.append(self.task)
threading = NS(Thread=Delayed, Lock=real_threads.Lock, RLock=real_threads.RLock, Event=real_threads.Event)

# Keep the extracted classes together so their method lookups see the same fakes.
app = dict(asyncio=asyncio, collections=collections, functools=functools, json=json,
           queue=queue, re=re, threading=threading, time=time, tongue=tongue, words=words,
           Voice=Voice, Head=Head, WSMsgType=WSMsgType, VOICES=VOICES, native=native,
           parts=parts, access=access, silent=silent, plainly=plainly, accounts=accounts,
           helps=helps, spare_voice=spare_voice, spare=spare, sent=sent, meter=meter,
           door=door, dictate=dictate, held=held, glide=glide, extras=extras, outside=outside,
           begun=begun, horizon=horizon, privacy=privacy)
exec(compile(tree, 'src/app.py', 'exec'), app)
Errand, Session, Server = app['Errand'], app['Session'], app['Server']

class Channel:

    def __init__(self):
        self.queue = asyncio.Queue()
        self.output = []

    async def send_json(self, d):
        self.output.append(d)
        if d['t'] == 'answer':
            resolved.set()

    async def prepare(self, r):
        pass

    def __aiter__(self):
        return self

    async def __anext__(self):
        item = await self.queue.get()
        if item is None:
            raise StopAsyncIteration
        data, done = item
        done.set_result(True)
        return NS(**observe(data))

    async def tell(self, x):
        done = asyncio.get_running_loop().create_future()
        self.queue.put_nowait((x, done))
        await asyncio.wait_for(done, 2)
        await asyncio.sleep(0)

async def case(kind):
    global s, workers, dispatched, resolved
    workers, dispatched = ([], [])
    ws = Channel()
    app['web'] = NS(WebSocketResponse=lambda **kw: ws)
    s = Session()
    loop = asyncio.get_running_loop()
    entered, resolved = (asyncio.Event(), asyncio.Event())
    release = real_threads.Event()
    packets, events, answers = ([], [], [])

    def voice_start(*args):
        loop.call_soon_threadsafe(entered.set)
        if not release.wait(6):
            raise TimeoutError('fixture barrier')
        if kind == 'offline':
            raise ValueError('synthetic outage')
        return 'connected'

    def push(**d):
        events.append(d)
        if d['t'] == 'failed':
            loop.call_soon_threadsafe(resolved.set)
    s.door = real_threads.Lock()
    s.lane = s.showing = real_threads.RLock()
    s.state = 'live' if kind in ('reconnect', 'offline', 'reconnect-stop') else 'idle'
    s.epoch = 4
    s.goes_on = False
    s.drafting = False
    s.wake = s.tick = s.begun = s.head = s.chess_report = s.active = s.pending = s.standing = s.file = None
    s.session = None
    s.soon = -100
    s.opened = s.counted = time.monotonic() - 80
    s.call = 1
    s.ringing = False
    s.speech_cut = 0
    s.logs = Path(tmp) / kind
    s.host = NS(stop=noop)
    s.terppilot = NS(serving=None, brain=None, roll=NS(stop=noop), halted=False, been=['saved'])
    s.dictation = NS(drop=noop, on=False)
    s.voice = NS(start=voice_start, hush=noop, hang_up=noop)
    s.whose = NS(forget=noop)
    s.desktop = NS(eager=False)
    s.ears = NS(feed=lambda b: packets.append(b) if b else None, model=True)
    s.speakers = NS(clean=identity)
    s.line = NS(shown=False)
    s.alone = True
    s.jobs = Drain()
    s.before = s.back_again = s.rings = s.rests = s.log = s.full = s.takes = s.called_off = noop
    s.part = s.his_part = s.waiting = s.followed = s.moded = s.beside = s.rung = s.ends = s.in_line = off
    s.push = push
    s.forget()

    def ask(token):
        s.pending = dict(card=dict(of=token), shown=time.perf_counter() - 10, done=real_threads.Event(), quick=False, reads=1, guest_hold=answers.append)
        return s.pending
    if s.state == 'live':
        old = (s.epoch, 'before drop', [], None)
        s.dropped('fake', s.call, False)
        check(kind + ' preserves outstanding job', s.goes_on and s.state == 'idle')
    srv = Server()
    srv.socket = srv.failed_start = None
    srv.port, srv.session, srv.shelled, srv.learned = (1, s, True, 0)
    srv.known = lambda r: True
    srv.offer = NS(state=False)
    srv.push = push
    srv.saw = noop
    task = asyncio.create_task(srv.live(NS(headers={'Origin': 'http://127.0.0.1:1'}, query={})))
    try:
        await ws.tell(dict(t='offer', of=7, sdp='invented'))
        await asyncio.wait_for(entered.wait(), 2)
        if kind in ('yes', 'no'):
            p = ask('card')
            await ws.tell(dict(t='answer', of='stale', yes=True))
            check(kind + ' ignores stale', not answers)
            await ws.tell(dict(t='answer', of='card', yes=kind == 'yes'))
            await ws.tell(dict(t='answer', of='card', yes=kind != 'yes'))
            check(kind + ' once while blocked', answers == [kind == 'yes'] and p['done'].is_set() and (not resolved.is_set()), answers)
            s.pending = None
        if kind in ('entry', 'replace', 'delayed', 'yes', 'no', 'enqueuing', 'preparing'):
            await ws.tell(dict(t='type', text='  Birch  '))
            original = s.written
            if kind == 'entry':

                def at_entry(*a, **kw):
                    s.stop()
                    return original(*a, **kw)
                s.written = at_entry
            if kind == 'replace':
                srv.session = NS(epoch=s.epoch)
            if kind == 'delayed':
                await ws.tell(dict(t='stop'))
            if kind == 'enqueuing':

                def interrupt(**d):
                    push(**d)
                    if d['t'] == 'job':
                        s.stop()
                s.push = interrupt
            if kind == 'preparing':

                def interrupt(text):
                    s.stop()
                    return False
                s.beside = interrupt
            while workers:
                workers.pop(0)()
            check(kind + ' typed dispatch', dispatched == (['Birch'] if kind in ('yes', 'no') else []) and (not resolved.is_set()), dispatched[:])
            if kind in ('enqueuing', 'entry', 'replace', 'delayed', 'preparing'):
                s.push = push
                s.beside = off
                s.written = original
                srv.session = s
                await ws.tell(dict(t='type', text='Cedar'))
                while workers:
                    workers.pop(0)()
                check(kind + ' next request once', dispatched.count('Cedar') == 1, dispatched[:])
        await ws.tell(b'early')
        if kind in ('mic-stop', 'reconnect-stop'):
            p = ask('second')
            await ws.tell(dict(t='stop'))
            await ws.tell(dict(t='answer', of='second', yes=True))
            check(kind + ' Stop rejects pending answer once', answers == [False] and p['done'].is_set(), answers)
            s.pending = None
        if kind in ('reconnect', 'reconnect-stop', 'offline'):
            s.jobs.put(old)
            check(kind + ' pre-drop request during reconnect', dispatched == ([] if kind == 'reconnect-stop' else ['before drop']), dispatched[:])
        await ws.tell(b'late')
        check(kind + ' no mic before accept', not packets)
        release.set()
        await asyncio.wait_for(resolved.wait(), 2)
        await ws.tell(b'live')
        expected = [] if kind == 'offline' else [b'late', b'live'] if kind in ('mic-stop', 'reconnect-stop') else [b'early', b'late', b'live']
        check(kind + ' admitted mic', packets == expected, packets)
        check(kind + ' one connection outcome', sum((m['t'] == 'answer' and m['of'] == 7 for m in ws.output)) + sum((d['t'] == 'failed' and d['of'] == 7 for d in events)) == 1)
        if kind == 'offline':
            check('failed reconnect still retains job scope', s.goes_on)
    finally:
        release.set()
        ws.queue.put_nowait(None)
        await asyncio.wait_for(task, 3)
        s.shut()

async def main():
    for kind in ('yes', 'no', 'entry', 'replace', 'delayed', 'preparing', 'enqueuing', 'mic-stop', 'reconnect', 'reconnect-stop', 'offline'):
        await case(kind)

class OfflineLoop(asyncio.BaseEventLoop):
    """Use a threading event for executor notifications. No network or socket pair."""

    def __init__(self):
        super().__init__()
        self.pulse = real_threads.Event()
        self._selector = self

    def select(self, timeout):
        self.pulse.wait(timeout)
        self.pulse.clear()
        return []

    def _write_to_self(self):
        self.pulse.set()

    def _process_events(self, events):
        assert not events
if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        loop = OfflineLoop()
        try:
            loop.run_until_complete(main())
        finally:
            loop.run_until_complete(loop.shutdown_default_executor())
            loop.close()
        print(sum(cases), 'of', len(cases))
        if not all(cases):
            raise AssertionError('Call startup checks failed')
