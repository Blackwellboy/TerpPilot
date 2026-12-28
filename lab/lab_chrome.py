"""A separate Chrome with its own empty profile, behind everything else. If it takes the keyboard while opening, that is handed straight back.
Its debugging port exists only so the tests can check the page's true state; TerpPilot never uses it."""
from here import LAB, ROOT, SCRATCH
from pathlib import Path
import ctypes,os,subprocess,sys,time,json,urllib.request,urllib.parse,threading,zlib; sys.path.insert(0,ROOT)
from ctypes import wintypes as w
import aside, native
u=ctypes.windll.user32; u.GetForegroundWindow.restype=w.HWND
CH=r'C:\Program Files\Google\Chrome\Application\chrome.exe'; LAB=os.environ.get('TERPPILOT_LAB',''); HOME=Path(SCRATCH + "/web"+LAB); HOME.mkdir(parents=True,exist_ok=True); PROFILE=str(HOME/'profile'); PORT=20000+zlib.crc32(str(HOME).lower().encode())%25000      # from the whole path: a sum of the letters gave two lanes the same one, and each then read the other's pages
def port():
    """A free one: another copy of the same test may run at the same moment."""
    import socket
    with socket.socket() as s: s.bind(('127.0.0.1',0)); return s.getsockname()[1]
def start(hands,*urls):
    aside.unseen()
    si=subprocess.STARTUPINFO(); si.dwFlags=1; si.wShowWindow=4; before=u.GetForegroundWindow(); q=w.DWORD(); native.u.GetWindowThreadProcessId(before,ctypes.byref(q)); lost=0
    p=subprocess.Popen([CH,'--user-data-dir='+PROFILE,f'--remote-debugging-port={PORT}','--no-first-run','--no-default-browser-check','--disable-sync','--mute-audio','--disable-features=CalculateNativeWinOcclusion,OptimizationHints,OptimizationGuideModelDownloading','--disable-component-update','--disable-default-apps','--disable-background-networking','--metrics-recording-only','--disk-cache-size=5000000','--window-position=60,60','--window-size=1400,1000','--hide-crash-restore-bubble',*urls],startupinfo=si,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    end=time.time()+15; h=None; settled=None
    while time.time()<end and (not settled or time.time()<settled):
        f=u.GetForegroundWindow(); r=w.DWORD(); native.u.GetWindowThreadProcessId(f or 0,ctypes.byref(r))
        if r.value==p.pid: 
            a=time.time(); u.SetWindowPos(w.HWND(f),w.HWND(1),0,0,0,0,0x13); hands.call('bring_to_front',pid=q.value,window_id=before); lost+=time.time()-a
        if not h:
            def visit(x,_):
                global H
                z=w.DWORD(); native.u.GetWindowThreadProcessId(x,ctypes.byref(z))
                if z.value==p.pid and native.kind(x)=='Chrome_WidgetWin_1' and u.IsWindowVisible(w.HWND(x)): found.append(x)
                return True
            found=[]; u.EnumWindows(native.PROC(visit),0)
            if found: h=found[0]; u.SetWindowPos(w.HWND(h),w.HWND(1),0,0,0,0,0x13); settled=time.time()+3
        time.sleep(.004)
    print('lab chrome',p.pid,h,f'keyboard away about {1000*lost:.0f} ms, back: {u.GetForegroundWindow()==before}')
    json.dump(dict(pid=p.pid,hwnd=h),open(HOME/'lab.json','w')); end=time.time()+15
    while time.time()<end:                  # on a busy PC the window is there before the port it is asked through
        try: api('/json/version'); break
        except OSError: time.sleep(.2)
    return p,h
def api(path,method='GET'): return json.loads(urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{PORT}{path}',method=method),timeout=10).read() or b'null')
def pages(): return [t for t in api('/json') if t['type']=='page']
class Tab:
    """Read the truth from a page, over its debugging socket."""
    def __init__(s,ws):
        import aiohttp,asyncio; s.loop=asyncio.new_event_loop(); s.n=0
        async def go(): s.c=aiohttp.ClientSession(); s.w=await s.c.ws_connect(ws,max_msg_size=0)
        s.loop.run_until_complete(go())
    def call(s,method,**p):
        s.n+=1; n=s.n
        async def go():
            await s.w.send_json(dict(id=n,method=method,params=p))
            while True:
                m=await s.w.receive_json()
                if m.get('id')==n: return m
        return s.loop.run_until_complete(go())
    def js(s,x): return s.call('Runtime.evaluate',expression=x,returnByValue=True,awaitPromise=True)['result']['result'].get('value')
    def close(s):
        async def go(): await s.w.close(); await s.c.close()
        s.loop.run_until_complete(go())

def mine():
    """The test Chrome from an earlier run, if it is still that one. A process number alone proves nothing: Windows reuses them."""
    import psutil
    try:
        L=json.load(open(HOME/'lab.json')); p=psutil.Process(L['pid'])
        if PROFILE.lower() in ' '.join(p.cmdline()).lower() and u.IsWindow(w.HWND(L['hwnd'])): return L['pid'],L['hwnd']
    except Exception: pass
def surely(wait=5):
    """mine(), but on a busy PC one look can fail although it is there. Says so when it is really gone."""
    end=time.time()+wait
    while not (m:=mine()):
        if time.time()>end: raise RuntimeError('the test browser is not open (any more)')
        time.sleep(.1)
    return m
def stop():
    import psutil
    m=mine()
    if m:
        p=psutil.Process(m[0]); all_=p.children(recursive=True)+[p]; [c.kill() for c in all_ if c.is_running()]; psutil.wait_procs(all_,10)        # one that starts while this one is still on its way out shows no window
def reuse(hands,url):
    """The test Chrome with one tab on this address. Opens it only if it is not there, so the keyboard is left alone most of the time."""
    m=mine()
    if not m: p,h=start(hands,url); return p.pid,h
    old=pages(); tab(url)
    for t in old: urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/close/{t['id']}",timeout=5).read()
    time.sleep(2); return m
def owner():
    """The window that should have the keyboard: the topmost one that is not the test Chrome."""
    m=mine(); f=u.GetForegroundWindow()
    if f and (not m or f!=m[1]): return f
    u.GetWindow.restype=w.HWND; x=f
    while x:
        x=u.GetWindow(w.HWND(x),2)
        if x and x!=m[1] and u.IsWindowVisible(w.HWND(x)) and not u.IsIconic(w.HWND(x)) and u.GetWindowTextLengthW(w.HWND(x)) and native.kind(x) not in('Shell_TrayWnd','Progman'): return x
def give_back(before):
    m=mine()
    if not m: return                  # closed meanwhile: then it does not have the keyboard either
    k=ctypes.windll.kernel32.GetCurrentThreadId(); t=u.GetWindowThreadProcessId(w.HWND(m[1]),None); u.AttachThreadInput(k,t,True)
    u.SetWindowPos(w.HWND(m[1]),w.HWND(1),0,0,0,0,0x13); u.SetForegroundWindow(w.HWND(before)); u.AttachThreadInput(k,t,False)
class Guard:
    """While tests run: if the test Chrome gets the keyboard, it goes straight back to the window that had it. Counts how long and why."""
    def __init__(s):
        s.m=surely(); s.ms=0.; s.why=[]; s.now=''; s.on=True; s.before=owner()
        if u.GetForegroundWindow()==s.m[1]: give_back(s.before)
        s.t=threading.Thread(target=s.go,daemon=True); s.t.start()
    def go(s):
        while s.on:
            f=u.GetForegroundWindow()
            if f==s.m[1]:
                a=time.perf_counter()
                if not u.IsWindow(w.HWND(s.before)) or not u.IsWindowVisible(w.HWND(s.before)): s.before=owner()
                give_back(s.before)
                while u.GetForegroundWindow()==s.m[1]:
                    if time.perf_counter()-a>.5: stop(); s.why.append('COULD NOT GIVE IT BACK, test browser closed'); s.on=False; break
                    time.sleep(.004); give_back(s.before)
                s.ms+=1000*(time.perf_counter()-a); s.why.append(s.now)
            elif f: s.before=f
            time.sleep(.003)
    def stop(s): s.on=False; s.t.join(1); return f"keyboard pulled over {len(s.why)} times, {s.ms:.0f} ms in all, by {sorted(set(s.why))}; mine again: {u.GetForegroundWindow()!=s.m[1]}"
def quiet(m,do,wait=2):
    """Do something that may pull the test Chrome to the front, and give the keyboard straight back if it does."""
    before=u.GetForegroundWindow(); stop=[False]; back=[0]
    me=ctypes.windll.kernel32.GetCurrentThreadId()
    def guard():
        end=time.time()+wait
        while time.time()<end:
            if u.GetForegroundWindow()==m[1] and before and before!=m[1]:
                a=time.time(); t=u.GetWindowThreadProcessId(w.HWND(m[1]),None); u.AttachThreadInput(ctypes.windll.kernel32.GetCurrentThreadId(),t,True)
                u.SetWindowPos(w.HWND(m[1]),w.HWND(1),0,0,0,0,0x13); u.SetForegroundWindow(w.HWND(before)); u.AttachThreadInput(ctypes.windll.kernel32.GetCurrentThreadId(),t,False); back[0]+=1
            time.sleep(.003)
    g=threading.Thread(target=guard,daemon=True); g.start(); r=do(); return r,g
def tab(url,background=True):
    """A new tab through the debugging port. Asked for in the background, so the window itself stays where it is."""
    m=mine(); v=api('/json/version'); t=Tab(v['webSocketDebuggerUrl'])
    try: r,g=quiet(m,lambda: t.call('Target.createTarget',url=url,background=background))
    finally: t.close()
    return r['result']['targetId']
def more(hands,pid,url):
    """Another tab. If Chrome comes to the front for it, the keyboard goes straight back."""
    before=u.GetForegroundWindow(); q=w.DWORD(); native.u.GetWindowThreadProcessId(before,ctypes.byref(q))
    subprocess.Popen([CH,'--user-data-dir='+PROFILE,url],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    def guard():
        end=time.time()+3
        while time.time()<end:
            f=u.GetForegroundWindow(); r=w.DWORD(); native.u.GetWindowThreadProcessId(f or 0,ctypes.byref(r))
            if r.value==pid: u.SetWindowPos(w.HWND(f),w.HWND(1),0,0,0,0,0x13); hands.call('bring_to_front',pid=q.value,window_id=before)
            time.sleep(.005)
    threading.Thread(target=guard,daemon=True).start()

def window(url): subprocess.Popen([CH,'--user-data-dir='+PROFILE,'--new-window',url],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

if os.environ.get('TERPPILOT_BROWSER')=='firefox':          # the same tests in Firefox
    import lab_firefox
    globals().update({x:getattr(lab_firefox,x) for x in ('CH','PROFILE','Tab','api','pages','start','tab','window')})
