"""The real Claude Code in a terminal that nobody sees, with made-up answers instead of a model: no sign-in, no window, nothing outside the folder it is given.

    with Claude(folder, [("Bash", dict(command="git status"))]) as c: c.type("go"); c.wait("Do you want")
"""
import ctypes as c, json, os, re, sys, threading, time
from ctypes import wintypes as w
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import accounts

k = c.WinDLL("kernel32", use_last_error=True)
k.CreatePseudoConsole.argtypes = [w.DWORD, w.HANDLE, w.HANDLE, w.DWORD, c.POINTER(c.c_void_p)]
k.ClosePseudoConsole.argtypes, k.CreatePipe.argtypes = [c.c_void_p], [c.POINTER(w.HANDLE), c.POINTER(w.HANDLE), c.c_void_p, w.DWORD]
k.UpdateProcThreadAttribute.argtypes = [c.c_void_p, w.DWORD, c.c_size_t, c.c_void_p, c.c_size_t, c.c_void_p, c.c_void_p]
k.ReadFile.argtypes = k.WriteFile.argtypes = [w.HANDLE, c.c_void_p, w.DWORD, c.POINTER(w.DWORD), c.c_void_p]


class Startup(c.Structure):
    _fields_ = [("cb", w.DWORD), ("r1", w.LPWSTR), ("desktop", w.LPWSTR), ("title", w.LPWSTR)] + [(n, w.DWORD) for n in ("x", "y", "cx", "cy", "tx", "ty", "fill", "flags")] + \
               [("show", w.WORD), ("n2", w.WORD), ("r2", c.c_void_p), ("i", w.HANDLE), ("o", w.HANDLE), ("e", w.HANDLE), ("more", c.c_void_p)]


class Made(c.Structure):
    _fields_ = [("process", w.HANDLE), ("thread", w.HANDLE), ("pid", w.DWORD), ("tid", w.DWORD)]


class Terminal:
    """A program in a pseudo console: what it prints, and a keyboard for it."""

    def __init__(self, line, cwd, env):
        a, b, x, y, self.con, self.raw = w.HANDLE(), w.HANDLE(), w.HANDLE(), w.HANDLE(), c.c_void_p(), b""
        k.CreatePipe(a, b, None, 0), k.CreatePipe(x, y, None, 0)
        assert not k.CreatePseudoConsole(40 << 16 | 140, a, y, 0, c.byref(self.con)), "no pseudo console"
        size = c.c_size_t(); k.InitializeProcThreadAttributeList(None, 1, 0, c.byref(size))
        more = c.create_string_buffer(size.value); k.InitializeProcThreadAttributeList(more, 1, 0, c.byref(size))
        k.UpdateProcThreadAttribute(more, 0, 0x20016, self.con, c.sizeof(c.c_void_p), None, None)
        s, p = Startup(), Made(); s.cb, s.more, s.flags = c.sizeof(s), c.addressof(more), 0x100
        block = c.create_unicode_buffer("\0".join(f"{m}={n}" for m, n in sorted(env.items(), key=lambda x: x[0].upper())) + "\0\0")
        assert k.CreateProcessW(None, c.create_unicode_buffer(line), None, None, False, 0x80400, block, str(cwd), c.byref(s), c.byref(p)), c.get_last_error()
        k.CloseHandle(a), k.CloseHandle(y), k.CloseHandle(p.thread)
        self.into, self.out, self.pid, self.process = b, x, p.pid, p.process
        threading.Thread(target=self.read, daemon=True).start()

    def read(self):
        buf, n = c.create_string_buffer(65536), w.DWORD()
        while k.ReadFile(self.out, buf, 65536, c.byref(n), None) and n.value: self.raw += buf.raw[:n.value]

    def type(self, text):
        data = text.encode(); k.WriteFile(self.into, data, len(data), c.byref(w.DWORD()), None)

    def text(self, since=0):
        """What was printed, without colours. Moves of the cursor count as a space, so words stay apart."""
        t = re.sub(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)", "", self.raw[since:].decode("utf-8", "replace"))
        return re.sub(r"[ \t]+", " ", re.sub(r"\x1b[=>()][0-9A-B]?", "", re.sub(r"\x1b\[[0-9;?<>=]*[ -/]*[@-~]", " ", t)))

    def wait(self, words, seconds=20, since=0):
        end = time.time() + seconds
        while time.time() < end:
            if words in self.text(since): return True
            time.sleep(.05)
        return False

    def close(self):
        import psutil
        try:
            for q in psutil.Process(self.pid).children(recursive=True) + [psutil.Process(self.pid)]: q.kill()
        except psutil.Error: pass
        k.ClosePseudoConsole(self.con)


class Claude(Terminal):
    """steps: the tools it wants to use, one after the other; then it says "All finished."."""

    def __init__(self, home, steps, cwd=None, settings=None, args="", env=()):
        self.steps, self.results, me = list(steps), [], self

        class Model(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_HEAD(self): self.send_response(200); self.end_headers()
            do_GET = do_HEAD
            def do_POST(self):
                d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                if "count_tokens" in self.path: out = json.dumps(dict(input_tokens=10)).encode(); kind = "application/json"
                else: out, kind = me.answer(d), "text/event-stream"
                self.send_response(200); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Model); self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        home = Path(home).resolve(); conf = home / ".claude"; cwd = Path(cwd or home / "billing"); [x.mkdir(parents=True, exist_ok=True) for x in (conf, cwd)]
        if settings is not None: (conf / "settings.json").write_text(json.dumps(settings, indent=2), "utf-8")
        place = str(cwd).replace("\\", "/")
        (conf / ".claude.json").write_text(json.dumps(dict(hasCompletedOnboarding=True, lastOnboardingVersion="99.0.0", theme="dark", projects={place: dict(hasTrustDialogAccepted=True, hasCompletedProjectOnboarding=True)})), "utf-8")
        e = {n: v for n, v in os.environ.items() if not n.startswith(("CLAUDE", "ANTHROPIC"))}
        e.update(CLAUDE_CONFIG_DIR=str(conf), USERPROFILE=str(home), HOME=str(home), APPDATA=str(home / "roaming"), LOCALAPPDATA=str(home / "local"), ANTHROPIC_BASE_URL=f"http://127.0.0.1:{self.server.server_port}",
                 ANTHROPIC_AUTH_TOKEN="made-up", CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", DISABLE_AUTOUPDATER="1", CLAUDE_CODE_DISABLE_TERMINAL_TITLE="1", **dict(env))
        super().__init__(f'"{accounts.program("claude")}" {args}', cwd, e)

    def answer(self, d):
        tools, said = d.get("tools"), str(d.get("messages"))
        for m in d.get("messages") or []:
            for b in m["content"] if isinstance(m.get("content"), list) else []:
                if b.get("type") == "tool_result":
                    # The cache marker can move between requests. Keep changed content and errors visible.
                    result = {k: v for k, v in b.items() if k != "cache_control"}
                    if result not in self.results:
                        self.results.append(result)
        if tools and len(self.results) < len(self.steps):
            name, given = self.steps[len(self.results)]
            block, end = dict(type="tool_use", id=f"toolu_{len(self.results):04}", name=name, input={}), "tool_use"
            delta = dict(type="input_json_delta", partial_json=json.dumps(given))
        else: block, delta, end = dict(type="text", text=""), dict(type="text_delta", text="All finished."), "end_turn"
        ev = [dict(type="message_start", message=dict(id="msg_1", type="message", role="assistant", model=d.get("model"), content=[], stop_reason=None, stop_sequence=None, usage=dict(input_tokens=5, output_tokens=1))),
              dict(type="content_block_start", index=0, content_block=block), dict(type="content_block_delta", index=0, delta=delta), dict(type="content_block_stop", index=0),
              dict(type="message_delta", delta=dict(stop_reason=end, stop_sequence=None), usage=dict(output_tokens=5)), dict(type="message_stop")]
        return "".join(f"event: {x['type']}\ndata: {json.dumps(x)}\n\n" for x in ev).encode()

    def __enter__(self): return self
    def __exit__(self, *_): self.close(); self.server.shutdown()
