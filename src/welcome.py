"""The interactive installer, before any optional packages are installed."""
import os
import queue
import threading

import parts


def profile(plan):
    brain = "chatgpt" if plan == "chatgpt" else "claude"
    steps, hard = parts.MODELS[brain]
    return brain, steps, hard, "local" if plan == "claude" else "chatgpt"


def needed(brain, voice):
    return ([brain] if brain in NAMES else []) + (["chatgpt"] if brain != "chatgpt" and voice == "chatgpt" else [])


def ready(names, found):
    # Missing programs go through the installer's normal consent and first-launch login.
    return all(found.get(name) in ("in", "missing") for name in names)


INK, DIM, LIME = "#f5f6ef", "#b2b5aa", "#b6ff3b"
BG, PANEL, OVER = "#0e100e", "#1b1e1a", "#282d25"
NAMES = {"claude": "Claude", "chatgpt": "ChatGPT"}
APIS = {"XAI": "Grok", "DEEPSEEK": "DeepSeek", "ANTHROPIC": "Claude", "OPENAI": "OpenAI",
        "GEMINI": "Gemini", "OPENROUTER": "OpenRouter", "MISTRAL": "Mistral", "GROQ": "Groq"}
VOICES = {"chatgpt": "ChatGPT live voice", "grok": "Grok replies (paid API)", "local": "Whisper + Windows voice", "none": "Typing only"}


def sources(name):
    return parts.as_meant(os.environ.get(name, "")), parts.looked_up(name)


def credential(name):
    """Use one value for discovery and its echo filter. Only the in-memory
    check survives the request. A stale process copy cannot replace a deletion."""
    def current():
        inherited, windows = sources(name)
        if windows and inherited and windows != inherited:
            return "", False   # the installer and the app would use different keys
        return windows or inherited, bool(windows)

    key, registered = current()
    return key, lambda: bool(key) and current() == (key, registered)


def override(brain):
    """The quick picker offers direct Claude access. Leave gateways to advanced setup."""
    if brain not in ("claude", "ANTHROPIC"):
        return ""
    for base in (os.environ.get("ANTHROPIC_BASE_URL", ""), parts.looked_up("ANTHROPIC_BASE_URL")):
        if base and base.rstrip("/") != "https://api.anthropic.com":
            return "Claude has a custom destination. Choose advanced setup to review it."
    alternate = ("CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY")
    if brain == "claude" and any(v.lower() not in ("", "0", "false", "no", "off") for name in alternate for v in sources(name)):
        return "Claude is configured for another provider. Choose advanced setup to review it."
    if parts.has("ANTHROPIC_AUTH_TOKEN") or brain == "claude" and any(parts.has(name) for name in (
            "ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_CUSTOM_HEADERS")):
        return "Claude has separate credentials or routing. Choose advanced setup to review them."
    return ""


def problem(brain, voice, checks):
    if why := override(brain):
        return why
    required = {brain + "_API_KEY"} if brain in APIS else set()
    if voice == "grok":
        required.add("XAI_API_KEY")
    for name in required:
        if name not in checks or not checks[name]():
            return f"Check {name} in Windows. If it changed, reopen setup and find models again."
    return ""


class Welcome:
    def __init__(self, root, found, accounts):
        import tkinter as tk
        self.tk, self.root, self.found, self.accounts = tk, root, found, accounts
        self.answer = None
        self.checks = {}
        self.busy = False
        self.signing = {}
        root.title("Set up TerpPilot")
        root.configure(bg=BG)
        root.resizable(False, False)
        self.scale = min(1.55, root.winfo_screenheight() / 700, root.winfo_screenwidth() / 795,
                         max(1, root.winfo_fpixels("1i") / 96))
        w, h = self.px(752), self.px(612)
        root.geometry(f"{w}x{h}+{(root.winfo_screenwidth()-w)//2}+{(root.winfo_screenheight()-h)//2}")
        root.bind("<Escape>", lambda _: root.destroy())
        self.plans()

    def px(self, n):
        return round(n * self.scale)

    def font(self, n, bold=False):
        return ("Segoe UI" + (" Semibold" if bold else ""), -self.px(n))

    def label(self, parent, text, size=15, color=INK, bold=False, **kw):
        return self.tk.Label(parent, text=text, bg=parent["bg"], fg=color, font=self.font(size, bold),
                             bd=0, padx=0, pady=0, anchor="w", justify="left", **kw)

    def button(self, parent, text, action, primary=False, flat=False):
        base, hover = (LIME, "#caff70") if primary else (BG if flat else PANEL, OVER)
        color = BG if primary else INK
        b = self.tk.Button(parent, text=text, command=action, bg=base, fg=color, activebackground=hover,
                           activeforeground=color, disabledforeground="#73776b", relief="flat", bd=0,
                           highlightthickness=1, highlightcolor=INK, highlightbackground=BG, cursor="hand2",
                           font=self.font(15, True), padx=self.px(20), pady=self.px(10))
        def shade(color):
            b.configure(bg=color)
            for child in b.winfo_children():
                child.configure(bg=color)
        b.bind("<Enter>", lambda _: shade(hover))
        b.bind("<Leave>", lambda _: shade(base))
        b.bind("<Return>", lambda _: b.invoke())
        return b

    def page(self, step, title, hint):
        self.page_number = step
        tk, px = self.tk, self.px
        for widget in self.root.winfo_children():
            widget.destroy()
        self.body = body = tk.Frame(self.root, bg=BG)
        body.pack(fill="both", expand=True, padx=px(52), pady=px(34))
        head = tk.Frame(body, bg=BG)
        head.pack(fill="x")
        mark = tk.Canvas(head, width=px(32), height=px(30), bg=BG, highlightthickness=0)
        mark.pack(side="left")
        for i, h in enumerate([4, 8, 13, 7, 3]):
            mark.create_line(px(2+5*i), px(15-h), px(2+5*i), px(15+h), fill=LIME, width=px(3), capstyle="round")
        self.label(head, "TerpPilot", 17, bold=True).pack(side="left")
        meter = tk.Canvas(head, width=px(94), height=px(24), bg=BG, highlightthickness=0)
        meter.pack(side="right")
        for n in range(3):
            meter.create_line(px(8+30*n), px(12), px(30+30*n), px(12),
                              fill=LIME if n < step else "#373c34", width=px(4), capstyle="round")
        self.label(head, f"Step {step} of 3", 13, DIM).pack(side="right", padx=px(6))
        self.label(body, title, 33, bold=True).pack(anchor="w", pady=(px(24), px(6)))
        self.label(body, hint, 16, DIM, wraplength=px(645)).pack(anchor="w")
        self.foot = tk.Frame(body, bg=BG)
        self.foot.pack(side="bottom", fill="x")
        self.rows = tk.Frame(body, bg=BG)
        self.rows.pack(fill="both", expand=True, pady=px(18))

    def plans(self):
        self.page(1, "What do you already use?", "Pick your subscriptions. You can fine-tune the models in the next step.")
        for plan, title, hint in [
            ("both", "ChatGPT + Claude", "Talk with ChatGPT. Sonnet handles tasks and Opus takes hard questions."),
            ("chatgpt", "ChatGPT", "Use one plan for live voice and reasoning."),
            ("claude", "Claude", "Use Claude for reasoning and keep speech on this PC.")]:
            b = self.button(self.rows, title, lambda p=plan: self.select(p))
            b.configure(anchor="nw", font=self.font(18, True), pady=self.px(12), height=2)
            b.pack(fill="x", pady=self.px(5))
            sub = self.label(b, hint, 14, DIM)
            sub.place(x=self.px(21), rely=.56)
            arrow = self.label(b, "›", 27, LIME)
            arrow.place(relx=.94, rely=.5, anchor="center")
            for child in (sub, arrow):
                child.bind("<ButtonRelease-1>", lambda _, button=b: button.invoke())
                child.configure(cursor="hand2")
        self.button(self.foot, "Local or advanced setup", self.manual, flat=True).pack(side="left")
        self.button(self.foot, "Use an API key", self.providers).pack(side="right")

    def providers(self, provider="XAI", note=""):
        self.page(2, "Connect an API key", "Billed separately. Your requests and window content go to the provider you choose.")
        provider_key = provider + "_API_KEY"
        selector = self.tk.Menubutton(self.rows, text=APIS[provider] + "    ▾", bg=PANEL, fg=LIME,
                                      font=self.font(18), padx=self.px(20), pady=self.px(14), takefocus=True)
        selector.pack(fill="x")
        items = self.tk.Menu(selector, tearoff=False, font=self.font(15))
        selector.configure(menu=items)
        for code, label in APIS.items():
            items.add_command(label=label, command=lambda c=code: self.providers(c))
        has = parts.has(provider_key)
        self.label(self.rows, f"Found {provider_key}" if has else
                   f"In Windows, choose New under User variables. Enter {provider_key} as the name and paste your key under Value. Click OK, then Find models.",
                   15, DIM, wraplength=self.px(600)).pack(anchor="w", pady=self.px(14))
        self.button(self.rows, "Open Windows variables", parts.variables).pack(anchor="w")
        self.label(self.rows, note, 14, LIME, wraplength=self.px(600)).pack(anchor="w", pady=self.px(12))
        self.button(self.foot, "Back", self.plans, flat=True).pack(side="left")
        self.button(self.foot, "Find models", lambda: self.discover(provider), True).pack(side="right")

    def discover(self, provider):
        if why := override(provider):
            return self.providers(provider, why)
        name = provider + "_API_KEY"
        token, current = credential(name)
        if not token:
            return self.providers(provider, "Check the variable in Windows. If you replaced it, restart setup in a new window.")
        self.page(2, "Finding models…", "Checking the provider’s model list. Your screen and microphone stay private.")
        answers = queue.Queue()
        def fetch():
            from configure import preset, tried, keyish
            try:
                if not current() or override(provider):
                    return answers.put(([], "address"))
                have, reason = tried(preset(provider), token=token)
                choices = [m for m in have or [] if isinstance(m, str) and m.isprintable()
                           and 0 < len(m) <= 150 and token not in m and not keyish(m)]
                answers.put((choices, reason))
            except Exception:
                answers.put(([], "address"))
        def poll():
            if answers.empty():
                return self.root.after(100, poll)
            choices, reason = answers.get()
            if not current():
                return self.providers(provider, "The key changed. Find models again.")
            if not choices or reason not in ("", "open", "unsure"):
                return self.providers(provider, "Check your key." if reason == "key" else
                                      "No models found. Check the connection or use advanced setup.")
            self.brain, self.steps, self.hard, self.voice = provider, choices[0], "", "local"
            self.checks = {name: current}
            self.offered = choices
            self.models()
        threading.Thread(target=fetch, daemon=True).start()
        poll()

    def manual(self):
        self.answer = "manual"
        self.root.destroy()

    def select(self, plan):
        self.brain, self.steps, self.hard, self.voice = profile(plan)
        self.checks = {}
        self.models()

    def models(self):
        self.page(2, "Make it yours", "Start with these defaults or choose a model for each job.")
        brain = self.brain
        fields = [("Voice", "voice", VOICES)]
        if brain in APIS:
            from tkinter import ttk
            self.label(self.rows, APIS[brain] + " reasoning model · check chat support and pricing", 15, DIM).pack(anchor="w")
            style = ttk.Style(self.root)
            style.theme_use("clam")
            style.configure("Model.TCombobox", padding=self.px(12), arrowcolor=LIME, background=PANEL, bordercolor=PANEL)
            style.map("Model.TCombobox", fieldbackground=[("readonly", PANEL)], foreground=[("readonly", LIME)],
                      selectbackground=[("readonly", PANEL)], selectforeground=[("readonly", LIME)])
            models = ttk.Combobox(self.rows, values=self.offered, state="readonly", font=self.font(16), style="Model.TCombobox")
            models.set(self.steps)
            models.pack(fill="x", pady=self.px(12))
            models.bind("<<ComboboxSelected>>", lambda _: setattr(self, "steps", models.get()))
        else:
            choices = {m: parts.called(m) for m in parts.MODELS[brain]}
            fields.extend([("Everyday tasks", "steps", choices), ("Hard questions", "hard", choices)])
        for title, field, options in fields:
            row = self.tk.Frame(self.rows, bg=PANEL)
            row.pack(fill="x", pady=self.px(3))
            self.label(row, title, 16, bold=True).pack(side="left", padx=self.px(20))
            menu = self.tk.Menubutton(row, text=options[getattr(self, field)] + "    ▾", bg=PANEL, fg=LIME,
                                      activebackground=OVER, activeforeground=LIME, font=self.font(16),
                                      cursor="hand2", takefocus=True, padx=self.px(20), pady=self.px(19))
            menu.pack(side="right")
            items = self.tk.Menu(menu, tearoff=False, font=self.font(15))
            menu.configure(menu=items)
            def pick(value, f=field, m=menu, names=options):
                setattr(self, f, value)
                m.configure(text=names[value] + "    ▾")
            for value, name in options.items():
                items.add_command(label=name, command=lambda v=value, change=pick: change(v))
        self.label(self.rows, "Live voice sends audio to OpenAI. Grok reads reply text for a fee. "
                   + (NAMES | APIS)[brain] + " can receive requests and window content.", 14, DIM,
                   wraplength=self.px(620)).pack(anchor="w", pady=self.px(16))
        self.button(self.foot, "Back", (lambda: self.providers(brain)) if brain in APIS else self.plans, flat=True).pack(side="left")
        self.button(self.foot, "Review accounts", self.review, True).pack(side="right")

    def review(self, note=""):
        names = needed(self.brain, self.voice)
        conflict = override(self.brain)
        if names:
            self.page(3, "Connect your accounts", "Sign in through each provider. TerpPilot never asks for your password.")
        else:
            self.page(3, "Review your setup", "API usage may incur charges. Your setup file stores variable names only.")
        if self.brain in APIS:
            for label, value in (("Reasoning", APIS[self.brain]), ("Model", self.steps), ("Voice", VOICES[self.voice])):
                row = self.tk.Frame(self.rows, bg=PANEL)
                row.pack(fill="x", pady=self.px(3))
                self.label(row, label, 15, bold=True).pack(side="left", padx=self.px(18), pady=self.px(9))
                self.label(row, value, 15, LIME, wraplength=self.px(450)).pack(side="right", padx=self.px(18))
        states = {"in": "Signed in", "missing": "Setup will offer installation. Sign in on first launch.",
                  "key": "API billing detected. Use a plan to avoid charges.", "out": "Sign in with your plan.",
                  "unfit": "This PC cannot run this provider. Choose another plan."}
        for name in names:
            row = self.tk.Frame(self.rows, bg=PANEL)
            row.pack(fill="x", pady=self.px(4))
            state = "override" if name == "claude" and conflict else self.found.get(name)
            info = self.tk.Frame(row, bg=PANEL)
            info.pack(side="left", padx=self.px(18), pady=self.px(13))
            self.label(info, NAMES[name], 17, bold=True).pack(anchor="w")
            self.label(info, states.get(state, "Check routing below." if state == "override" else "Couldn’t verify sign-in. Check again."), 14,
                       LIME if state == "in" else DIM).pack(anchor="w")
            if state not in ("in", "missing", "unfit", "override") and not self.busy and name not in self.signing:
                self.button(row, "Sign in", lambda n=name: self.check(n), True).pack(side="right", padx=self.px(12))
        if self.voice == "grok":
            if self.brain != "XAI":
                self.checks["XAI_API_KEY"] = credential("XAI_API_KEY")[1]
            have = self.checks["XAI_API_KEY"]()
            self.label(self.rows, "XAI_API_KEY found. Grok bills spoken replies separately." if have else
                       "In Windows, add XAI_API_KEY as a user variable with your Grok key, then check again.",
                       14, DIM, wraplength=self.px(600)).pack(anchor="w")
            if not have:
                self.button(self.rows, "Open Windows variables", parts.variables).pack(anchor="w")
        summary = "" if self.brain in APIS else " · ".join([VOICES[self.voice], parts.called(self.steps), parts.called(self.hard)])
        why = conflict or problem(self.brain, self.voice, self.checks)
        self.label(self.rows, why or note or summary,
                   14, DIM, wraplength=self.px(630)).pack(anchor="w", pady=self.px(14))
        if self.busy:
            return
        self.button(self.foot, "Back", self.models, flat=True).pack(side="left")
        if ready(names, self.found) and not why:
            self.button(self.foot, "Continue installation", self.finish, True).pack(side="right")
        else:
            self.button(self.foot, "Check again", self.check).pack(side="right")

    def check(self, name=None):
        if self.busy:
            return
        if name:
            try:
                proc = self.accounts.start(name)
                if not proc:
                    return self.review("Couldn’t open sign-in. Check the provider installation.")
            except OSError:
                return self.review("Couldn’t open sign-in. Check the provider installation.")
            self.signing[name] = proc
            def returned():
                if proc.poll() is None:
                    self.root.after(500, returned)
                else:
                    self.signing.pop(name, None)
                    if self.page_number == 3:
                        self.check()
            self.root.after(500, returned)
            return self.review("Finish sign-in in your browser. We'll check again when you return.")
        self.busy = True
        self.review("Checking your accounts…")
        answers = queue.Queue()
        def check():
            try:
                from configure import look
                answers.put(look(welcome=True))
            except Exception:
                answers.put({})
        def poll():
            if answers.empty():
                self.root.after(100, poll)
            else:
                self.busy = False
                self.found = answers.get()
                self.review()
        threading.Thread(target=check, daemon=True).start()
        poll()

    def finish(self):
        if not self.busy and ready(needed(self.brain, self.voice), self.found):
            if why := problem(self.brain, self.voice, self.checks):
                return self.review(why)
            self.answer = self.brain, self.steps, self.hard, self.voice, self.checks
            self.root.destroy()


def choose(found):
    try:
        import tkinter as tk
        import accounts
    except ImportError:
        return "manual"
    try:
        root = tk.Tk()
    except tk.TclError:
        return "manual"
    picker = Welcome(root, found, accounts)
    root.mainloop()
    return picker.answer
