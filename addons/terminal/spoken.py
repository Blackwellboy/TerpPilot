"""Turns a command as it is said into the line as it is typed: "git checkout dash b feature slash login" is git checkout -b feature/login.

What cannot be written for certain raises Unheard. Nothing is ever added that was not said, except the quotes around a commit message.
"""
import re


class Unheard(ValueError):
    """Why it cannot be written down, in plain words."""


table = lambda text: {name: part.strip() for line in text.strip().splitlines() for name, _, part in [line.strip().partition(": ")]}
sets = lambda text: {k: set(v.split()) for k, v in table(text).items()}

# What comes behind the program and belongs to it, so that "dash" and "slash" after it begin a new word.
SUBS = sets("""
    git: add am apply archive bisect blame branch checkout cherry-pick clean clone commit config describe diff fetch gc grep init log ls-files merge mv notes pull push rebase reflog remote reset restore rev-parse revert rm shortlog show stash status submodule switch tag worktree lfs
    npm: install i run test start ci init publish update uninstall audit outdated exec link list ls login logout version view pack cache config create root prune dedupe fund why x
    pnpm: install i run test start add remove update dlx exec publish init dev build store why list
    yarn: install run test start add remove upgrade dlx init publish dev build why
    bun: install i run test add remove update init build dev x create
    pip: install uninstall list show freeze check download wheel cache config
    pip3: install uninstall list show freeze check download wheel cache config
    uv: add remove run sync lock init pip venv tool python build publish tree
    poetry: add remove run install update init build publish shell show lock
    pipenv: install run shell lock update
    conda: activate deactivate create install env list remove update init info
    docker: compose build run exec ps images logs pull push rm rmi start stop restart system volume network image container inspect tag login cp kill builder buildx stats
    docker-compose: up down build logs ps exec run start stop restart pull config
    kubectl: get describe apply delete logs exec create edit scale rollout config port-forward top drain cordon patch expose explain
    helm: install uninstall upgrade list repo template status rollback lint
    terraform: init plan apply destroy validate fmt show state output import workspace
    cargo: build run test check add new init fmt clippy publish update clean doc install bench
    go: build run test mod get install fmt vet generate
    dotnet: build run test new add restore publish clean watch tool ef
    brew: install uninstall upgrade update list search info services
    winget: install uninstall upgrade search list show
    choco: install uninstall upgrade list search
    scoop: install uninstall update list search
    apt: install remove update upgrade search list
    gh: pr issue repo auth run workflow release gist browse api
    aws: s3 ec2 sts lambda configure iam ecs logs
    systemctl: status start stop restart enable disable
    wsl: --list
""")
DEEPER = {("docker", "compose"): SUBS["docker-compose"], ("git", "stash"): set("pop list drop apply push show clear".split()), ("git", "remote"): set("add remove -v show rename".split()), ("docker", "system"): {"prune", "df"}, ("docker", "volume"): {"prune", "ls", "rm", "create"},
          ("gh", "pr"): set("create list view checkout merge status diff".split()), ("gh", "issue"): set("create list view close".split()), ("uv", "pip"): SUBS["pip"], ("go", "mod"): {"tidy", "init", "download"}, ("aws", "s3"): set("ls cp sync rm mb".split()), ("cargo", "install"): set(), ("kubectl", "rollout"): set("status restart undo history".split())}
SURE = {*SUBS} - {"go", "yarn", "bun", "poetry", "helm", "brew", "scoop", "winget", "choco", "wsl"} | set("ls cd pwd cls mkdir rmdir grep python python3 pytest ipconfig npx pipx uvx ssh scp curl wget chmod chown sudo rm ruff mypy eslint tsc nvm nvidia-smi whoami psql ollama nvim ssh-keygen rsync".split())
ALONE = set("ls pwd cls pytest ipconfig whoami nvidia-smi cargo dir".split())                  # said alone they are a command as well
MAYBE = {*SUBS} | set("node make cmake code cat echo touch find tree sort head tail type move copy del rd cp mv ln kill man set export source time dir clear history less more tar unzip jq sed awk java javac ruby perl php deno vite next nuxt flask uvicorn jupyter black "
                      "prettier jest vitest playwright pre-commit htop top df du ps wc diff file which where hostname env printenv tasklist taskkill netstat ping tracert nslookup shutdown attrib icacls takeown reg sc net xcopy robocopy findstr start explorer notepad vim nano vi bash sh zsh "
                      "powershell pwsh cmd wsl get-childitem get-content select-string remove-item set-location copy-item move-item new-item get-process stop-process test-path iwr irm iex gci invoke-webrequest invoke-restmethod mysql sqlite3 redis-cli mongosh gcloud az vercel netlify heroku twine claude codex just task gradle mvn dd format diskpart mkfs".split())
PROGRAMS = SURE | MAYBE

# How programs are misheard or spelled out. The longest that fits is taken.
HEARD = table("""
    get hub: gh
    git hub: gh
    n p m: npm
    in pm: npm
    n pm: npm
    np m: npm
    n p x: npx
    np x: npx
    p npm: pnpm
    p n p m: pnpm
    pip three: pip3
    pip 3: pip3
    python three: python3
    python 3: python3
    pie thon: python
    pie test: pytest
    pi test: pytest
    py test: pytest
    p y test: pytest
    docker dash compose: docker-compose
    docker hyphen compose: docker-compose
    cube control: kubectl
    cube ctl: kubectl
    cube cuddle: kubectl
    kube control: kubectl
    kube ctl: kubectl
    kube cuddle: kubectl
    cube c t l: kubectl
    kube c t l: kubectl
    terra form: terraform
    c d: cd
    see dee: cd
    c l s: cls
    l s: ls
    ell ess: ls
    r m: rm
    m v: mv
    c p: cp
    p s: ps
    p w d: pwd
    s s h: ssh
    s c p: scp
    g h: gh
    u v: uv
    j q: jq
    make dir: mkdir
    make directory: mkdir
    mk dir: mkdir
    m k dir: mkdir
    remove dir: rmdir
    rm dir: rmdir
    r m dir: rmdir
    ch mod: chmod
    c h mod: chmod
    change mod: chmod
    ch own: chown
    pseudo: sudo
    sue do: sudo
    pre dash commit: pre-commit
    ip config: ipconfig
    task list: tasklist
    task kill: taskkill
    find str: findstr
    get dash child item: get-childitem
    get child item: get-childitem
    get dash content: get-content
    get dash process: get-process
    stop dash process: stop-process
    remove dash item: remove-item
    copy dash item: copy-item
    move dash item: move-item
    new dash item: new-item
    set dash location: set-location
    test dash path: test-path
    select dash string: select-string
    ssh dash keygen: ssh-keygen
    nvidia dash smi: nvidia-smi
    nvidia smi: nvidia-smi
    g plus plus: g++
""")
HEARD_SUB = {"git": table("""
    check out: checkout
    check-out: checkout
    cherry pick: cherry-pick
    cherry dash pick: cherry-pick
    re base: rebase
    ref log: reflog
    work tree: worktree
    sub module: submodule
    comet: commit
    comit: commit
    commits: commit
    ad: add
    at: add
    stach: stash
    rev parse: rev-parse
    ls files: ls-files
""") , "docker": {"composed": "compose", "compose": "compose"}, "npm": {"in stall": "install", "installed": "install"}, "pip": {"in stall": "install", "installed": "install"}, "kubectl": {"port forward": "port-forward", "port dash forward": "port-forward"}}
LONG = table("""
    one line: oneline
    dry run: dry-run
    force with lease: force-with-lease
    save dev: save-dev
    save exact: save-exact
    no edit: no-edit
    no verify: no-verify
    no cache: no-cache
    no ff: no-ff
    no deps: no-deps
    set upstream to: set-upstream-to
    set upstream: set-upstream
    force recreate: force-recreate
    remove orphans: remove-orphans
    name only: name-only
    all namespaces: all-namespaces
    auto approve: auto-approve
    allow empty: allow-empty
    legacy peer deps: legacy-peer-deps
    log level: log-level
    env file: env-file
    git hub: github
    ff only: ff-only
    auto stash: autostash
    no commit: no-commit
""")
SHORT_LONG = {"auto approve": "auto-approve", "exec bypass": "ep bypass", "no profile": "NoProfile"}        # one dash and several words: terraform and PowerShell
LETTER = {**{c: c for c in "abcdefghijklmnopqrstuvwxyz"}, **dict(be="b", bee="b", see="c", sea="c", dee="d", ef="f", eff="f", gee="g", eye="i", jay="j", kay="k", el="l", ell="l", em="m", en="n", oh="o", pea="p", pee="p", queue="q", cue="q", are="r", ess="s", tea="t", tee="t", you="u", vee="v", ex="x", why="y", zee="z", zed="z")}
CLUSTER = set("la al lah lha ltr lt rf fr rfv it ti itd dit av avz aux ef xzf xvf xvzf czf cvf zxvf tulpn am fd fdx xdf fx nr rn ni ri sl ssl fssl vv vvv lc".split())
ENDS = {"pie": "py", "pi": "py", "p y": "py", "jason": "json", "jay son": "json", "j s": "js", "t s": "ts", "j s x": "jsx", "t s x": "tsx", "yamel": "yaml", "yammel": "yaml", "y m l": "yml", "yam l": "yaml", "text": "txt", "t x t": "txt", "tee x t": "txt", "m d": "md", "s h": "sh", "p s one": "ps1", "ps one": "ps1", "ps 1": "ps1", "e x e": "exe",
        "c s v": "csv", "c s s": "css", "h t m l": "html", "s q l": "sql", "r s": "rs", "c p p": "cpp", "e n v": "env", "get ignore": "gitignore", "git ignore": "gitignore", "docker ignore": "dockerignore", "tommel": "toml", "tom l": "toml", "go": "go", "i o": "io", "see sv": "csv"}
SMALL = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
DIGIT = {"oh", "o"}

# The names of signs. The longest that fits is taken.
SIGNS = table("""
    double dash: --
    dash: -
    minus: -
    hyphen: -
    hyphens: -
    double dot: ..
    dot: .
    period: .
    forward slash: /
    backward slash: \\
    back slash: \\
    backslash: \\
    slash: /
    colon: :
    equals sign: =
    equal sign: =
    equals: =
    underscore: _
    under score: _
    asterisk: *
    star: *
    tilde: ~
    tilda: ~
    caret: ^
    at sign: @
    dollar sign: $
    dollar: $
    percent sign: %
    percent: %
    hash sign: #
    hashtag: #
    question mark: ?
    exclamation mark: !
    exclamation point: !
    comma: ,
    plus sign: +
    plus: +
    open paren: (
    open parenthesis: (
    close paren: )
    close parenthesis: )
    open bracket: [
    open square bracket: [
    close bracket: ]
    close square bracket: ]
    open brace: {
    open curly: {
    open curly brace: {
    close brace: }
    close curly: }
    close curly brace: }
    pipe: |
    pipe symbol: |
    vertical bar: |
    double pipe: ||
    or or: ||
    and and: &&
    double ampersand: &&
    ampersand ampersand: &&
    ampersand: &
    semicolon: ;
    semi colon: ;
    double greater than: >>
    greater than greater than: >>
    greater than sign: >
    greater than: >
    less than sign: <
    less than: <
    open quote: "
    open quotes: "
    double quote: "
    begin quote: "
    start quote: "
    quote: "
    quotes: "
    single quote: '
    space bar: SPACE
    space: SPACE
    no space: NOSPACE
    new line: NEWLINE
    newline: NEWLINE
""")
NEXT = {"|", "||", "&&", ";", "&"}               # after these a new command begins
APART = NEXT | {">", ">>", "<"}
SPOKEN = re.compile(r"(?i)\b(?:dash|minus|hyphen|dot|slash|backslash|colon|equals|underscore|asterisk|star|tilde|pipe|ampersand|semicolon|quote|unquote)\b")
SWITCHES = set("dir del erase rd rmdir copy xcopy move taskkill tasklist ipconfig shutdown findstr robocopy attrib icacls takeown reg net sc format cmd start netstat".split())
SAFE = re.compile(r"[\w\s.,:;'()/#+=@*&<>\[\]?-]*")            # in a text in quotes nothing else, or the terminal does something with it


class Sign(str):
    """A sign that was said by its name."""


def signs(words):
    """The words, with the names of signs taken together. Capital letters are kept only where he asked for them."""
    out, i = [], 0
    while i < len(words):
        low = [w.casefold() for w in words[i:i + 3]]
        n = next((n for n in (3, 2, 1) if len(low) >= n and " ".join(low[:n]) in SIGNS), 0)
        if n:
            out.append((Sign(SIGNS[" ".join(low[:n])]), " ".join(words[i:i + n])))
        elif low[0] in ("capital", "uppercase", "cap") and len(low) > 1:
            n, out = 2, out + [(LETTER[low[1]].upper() if low[1] in LETTER else words[i + 1][:1].upper() + words[i + 1][1:], " ".join(words[i:i + 2]))]
        elif low[0] in ("dunder",) and len(low) > 1:
            n, out = 2, out + [(f"__{low[1]}__", low[1])]
        else:
            n, w = 1, words[i]
            out.append((w if re.search(r"[a-z][A-Z]|[^\w]|\d", w) or w in ("README", "HEAD", "LICENSE") else w.casefold(), w))
        i += n
    return out


def number(words):
    """The number at the beginning of these words as it is typed, and how many words it takes. "eighty eighty" is 8080, "eight thousand" is 8000."""
    out, i, big = "", 0, None
    while i < len(words):
        w = words[i]
        if w in TENS:
            n, i = TENS[w], i + 1
            if i < len(words) and 0 < SMALL.get(words[i], 0) < 10:
                n, i = n + SMALL[words[i]], i + 1
        elif w in SMALL:
            n, i = SMALL[w], i + 1
        elif w in DIGIT and out:
            n, i = 0, i + 1
        elif w == "and" and big is not None and i + 1 < len(words) and (words[i + 1] in TENS or words[i + 1] in SMALL):
            i += 1
            continue
        else:
            break
        while i < len(words) and words[i] in ("hundred", "thousand"):
            n, i = n * (100 if words[i] == "hundred" else 1000), i + 1
            if n >= 1000 or words[i - 1] == "hundred":
                big = n if big is None else big + n
                n = None
                break
        if n is not None:
            if big is not None:
                big += n
            else:
                out += str(n)
    return (out + (str(big) if big is not None else ""), i) if i else ("", 0)


class Writer:
    def __init__(self, said):
        self.words, self.stick, self.apart, self.i, self.open = [], False, False, 0, {}
        self.said = signs(said)

    # ---- where it stands ----------------------------------------------------------
    def here(self):
        """The words of the command that is being written, without what came before a pipe."""
        at = max((n + 1 for n, w in enumerate(self.words) if w in NEXT), default=0)
        now = self.words[at:]
        return now[1:] if now[:1] in (["sudo"], ["time"]) else now

    def loose(self):
        """Is the last word one of his own, so that "slash" and "dot" go on with it? Not the program, what it should do, or a switch."""
        now = self.here()
        if len(now) == 1 and not self.apart and re.match(r"(?:\.{0,2}|~)[/\\]\w|\.\w", now[0]):
            return True                                 # ./deploy.sh is his own word, although it stands first
        if len(now) < 2 or self.apart or now[-1].startswith("-") and "=" not in now[-1] or now[-1] in APART:
            return False
        if len(now) == 2 and now[1] in SUBS.get(now[0], ()) or len(now) == 3 and now[2] in DEEPER.get((now[0], now[1]), ()):
            return False
        return True

    def put(self, x, left=False, right=False):
        if (left or self.stick) and not self.apart and self.words and self.words[-1] not in APART:
            self.words[-1] += x
        else:
            self.words.append(x)
        self.stick, self.apart = right, False

    def see(self, n=0):
        return self.said[self.i + n][0] if self.i + n < len(self.said) else None

    def piece(self, x):
        """Does the word go on with this one?"""
        return x is not None and not (isinstance(x, Sign) and (x in APART or x in ("-", "--", "SPACE", "NEWLINE", '"', "'")))

    def longest(self, names, most=4):
        """The longest run of plain words from here that stands in this list: what it means, and how many words it is."""
        for n in range(min(most, len(self.said) - self.i), 0, -1):
            part = self.said[self.i:self.i + n]
            key = " ".join(raw.casefold() for _, raw in part)
            if key in names:
                return names[key], n
        return None, 0

    # ---- writing --------------------------------------------------------------------
    def write(self):
        while self.i < len(self.said):
            x = self.see()
            if isinstance(x, Sign):
                self.i += 1
                self.sign(str(x))
            else:
                self.word(x)
        if any(self.open.values()):
            raise Unheard("a quote or a sign was opened and not closed")
        out = ""
        for n, w in enumerate(self.words):
            out += w if not n or w == ";" else " " + w
        return out

    def word(self, x):
        now = self.here()
        if not now and not self.stick:
            if self.see() in ("get", "git") and (n := self.after_git()):
                self.i += n
                return self.put("git")
            name, n = self.longest(HEARD, 6)
            if self.words and self.words[-1] == "|" and x in ("grab", "grip", "crap", "rep"):
                name, n = "grep", 1
            self.i += n or 1
            name = name or (x.casefold() if x.casefold() in PROGRAMS or x[1:].islower() else x)
            return self.put(name)
        if len(now) == 1 and not self.stick and now[0] in HEARD_SUB:
            name, n = self.longest(HEARD_SUB[now[0]])
            if n and not (name == "add" and now[0] != "git"):
                self.i += n
                return self.put(name)
        if len(now) == 1 and x.casefold() in SUBS.get(now[0], ()):
            x = x.casefold()
        if now[:1] == ["git"] and x.casefold() == "head":
            x = "HEAD"
        if x.casefold() == "at" and (now[:1] and now[0] in ("npm", "npx", "pnpm", "yarn", "bun", "bunx", "pip", "go", "docker", "winget", "brew", "ssh", "scp", "cargo")) and self.i + 1 < len(self.said):
            self.i += 1
            return self.put("@", self.loose(), True)
        low = [w.casefold() if not isinstance(w, Sign) else "\0" for w, _ in self.said[self.i:self.i + 14]]
        n, used = number(low)
        name = self.stick and self.words[-1][-1] in "/-_" and used < len(low) and low[used] != "\0"      # feature/two factor
        if used and not name and (self.stick or used > 1 or used == len(low) or low[used] == "\0" or self.words[-1].startswith("-")):
            self.i += used
            return self.put(n, self.words[-1] == "v")
        self.i += 1
        self.put(x)

    def after_git(self):
        """"Get" is git when it goes on like that. Gives 1, or 0."""
        self.i += 1
        known = self.longest(HEARD_SUB["git"])[1] or (self.see() or "").casefold() in SUBS["git"] or self.said[self.i - 1][0] == "git" and self.longest({"hub": 1})[1] == 0
        self.i -= 1
        return int(bool(known) and self.longest({"git hub": 1, "get hub": 1})[1] == 0)

    def sign(self, x):
        nxt = self.see()
        if x in APART:
            if x == "&" and nxt == "&":
                x, self.i = "&&", self.i + 1
            elif x in ("|", ">") and nxt == x:
                x, self.i = x * 2, self.i + 1
            if not self.words or self.words[-1] in NEXT:
                raise Unheard("a command is missing beside a sign")
            self.stick = self.apart = False
            self.words.append(x)
        elif x == "NEWLINE":
            raise Unheard("I only write one line at a time")
        elif x == "SPACE":
            self.stick, self.apart = False, True
        elif x == "NOSPACE":
            self.stick = bool(self.words)
        elif x in "-" or x == "--":
            self.dash(len(x))
        elif x in (".", ".."):
            self.dot(len(x))
        elif x in "\"'":
            self.quote(x)
        elif x == "/":
            now = self.here()
            switch = now and now[0] in SWITCHES and nxt is not None and not isinstance(nxt, Sign) and not isinstance(self.see(1), Sign) and (len(nxt) == 1 or nxt in LETTER or nxt in ("all", "im", "pid", "add", "delete", "grant", "query", "flushdns", "release", "renew", "mir")) and not self.stick
            if switch and len(nxt) > 1 and nxt in LETTER and now[0] not in ("icacls",):
                self.said[self.i] = (LETTER[nxt], nxt)
            self.put("/", not switch and (self.loose() or bool(now) and now[-1] in ("~", "..", ".")), self.piece(nxt))
        elif x == "\\":
            self.put("\\", self.loose() or self.words[-1:] in ([".."], ["."], ["~"]), self.piece(nxt))
        elif x in ":=@^+":
            self.put(x, self.loose() or x in ":=" and len(self.here()) > 0 and not (self.here()[-1] in SUBS or len(self.here()) == 1) or x in ":=" and self.words[-1:] != [] and self.words[-1].startswith("--"), self.piece(nxt))
        elif x in "_*~#({[$":
            self.put(x, x in "_({[" and self.loose() or x == "~" and self.loose() or x == "*" and bool(self.words) and self.words[-1][-1] in "*/.\\-_", self.piece(nxt))
        elif x == "%":
            self.open[x] = not self.open.get(x)
            self.put(x, not self.open[x], self.open[x])
        elif x in "?!)}],":
            self.put(x, True, x == "," and self.piece(nxt))
        else:
            raise Unheard("there is a sign in it that I cannot write")

    def dash(self, n):
        glued = self.stick
        while isinstance(self.see(), Sign) and self.see() in ("-", "--"):
            n, self.i = n + len(self.see()), self.i + 1
        nxt = self.see()
        if n >= 4 and not glued:                                # "npm run dev dash dash dash dash port"
            self.put("--")
            n -= 2
        if n == 3:
            self.put("--")
            n = 1
        if nxt is None or isinstance(nxt, Sign) and nxt not in ("_", "$", ".", "\"", "'"):
            return self.put("-" * n, glued)
        if n == 2:
            name, used = self.longest(LONG)
            if not used and not glued and self.here()[:1] == ["git"] and isinstance(self.see(1), Sign) and self.see(1) in (".", "/") and not isinstance(nxt, Sign):
                return self.put("--")                         # git checkout dash dash readme dot md: a file, and no switch
            self.put("--", False, True)
            if used:
                self.i += used
                self.put(name)
            return
        now = self.here()
        if glued or now and now[-1].startswith("--") and len(now[-1]) > 2 and nxt not in LETTER and not number([nxt])[1] and not nxt.isdigit():
            return self.put("-", True, True)                      # --no-verify
        name, used = self.longest(SHORT_LONG)
        if used:
            self.i += used
            return self.put("-" + name)
        if nxt not in LETTER and not nxt[:1].isupper() and nxt not in CLUSTER and not isinstance(nxt, Sign) and self.loose() and not number([nxt])[1] and not nxt.isdigit():
            return self.put("-", True, True)                      # fix-login
        self.put("-", False, True)
        if nxt in LETTER:
            letter = LETTER[nxt]
            self.i += 1
            self.put(letter)
            while isinstance(self.see(), str) and not isinstance(self.see(), Sign) and re.fullmatch(r"[a-zA-Z]", self.see()) and letter not in "mceo" and (self.see() != "a" or now[:1] in (["ls"], ["ps"])):
                letter = self.see()                               # dash r f is -rf
                self.words[-1] += letter
                self.i += 1
            self.message()
        elif nxt in CLUSTER:
            self.i += 1
            self.put(nxt)
            self.message()

    def message(self):
        """What follows -m is the message for a commit, and it needs quotes that nobody says."""
        now = self.here()
        if now[:1] != ["git"] or len(now) < 3 or now[1] not in ("commit", "tag", "stash", "merge", "notes") or not re.fullmatch(r"-\w*m", now[-1]) or self.see() is None or self.see() in ('"', "'") or str(self.see())[:1] in "\"'":
            return
        rest = []
        while self.i < len(self.said) and not (isinstance(self.see(), Sign) and (self.see() in ("--", "&&", "|", "||", ";") or self.see() == "-" and self.see(1) == "-")):
            rest.append(self.said[self.i])
            self.i += 1
        self.stick = False
        self.words.append(self.text(rest, '"'))

    @staticmethod
    def text(said, mark):
        """What stands in quotes stays as it was said, only a colon and a comma become signs."""
        out = " ".join(({":": "\1:", ",": "\1,"}.get(x, raw) if isinstance(x, Sign) else raw) for x, raw in said).replace(" \1", "").replace("\1", "")
        if not out.strip():
            raise Unheard("there is nothing in the quotes")
        if not SAFE.fullmatch(out) or mark == "'" and "'" in out:
            raise Unheard("there is a sign in the text that a terminal would act on")
        return mark + out.strip() + mark

    def quote(self, mark):
        rest = []
        while True:
            if self.i >= len(self.said):
                raise Unheard("a quote was opened and not closed")
            x, raw = self.said[self.i]
            low = raw.casefold()
            after = self.said[self.i + 1][1].casefold() if self.i + 1 < len(self.said) else ""
            if low == "unquote" or low in ("quote", "quotes", "double quote", "single quote") and rest:
                self.i += 1
                break
            if low in ("end", "close", "closed", "closing") and re.fullmatch(r"(?:double |single )?quotes?", after):
                self.i += 2
                break
            rest.append((x, raw))
            self.i += 1
        self.put(self.text(rest, mark))

    def dot(self, n):
        glued = self.stick and not self.apart
        while isinstance(self.see(), Sign) and self.see() in (".", ".."):
            if n == 2 and self.see(1) == "/" and not glued:        # "copy dot dot dot slash": .. and then ./
                break
            n, self.i = n + len(self.see()), self.i + 1
        nxt = self.see()
        if n > 1:
            git = self.here()[:1] == ["git"] and self.loose() and nxt is not None and not isinstance(nxt, Sign)
            return self.put("." * n, git, git or nxt in ("/", "\\"))
        if nxt is None or isinstance(nxt, Sign) and nxt not in ("/", "\\", "*", "_", "$"):
            return self.put(".")
        if nxt in ("/", "\\"):
            return self.put(".", False, True)
        name, used = self.longest(ENDS)
        alone = nxt in ("venv", "vscode", "github", "npmrc", "bashrc", "zshrc") or name in ("gitignore", "dockerignore")      # nobody has a file of any other name that ends like that
        left = glued or self.loose() and not alone
        self.put(".", left, True)
        if used and (left or name in ("env", "gitignore", "dockerignore")):
            self.i += used
            self.put(name)


def tidy(said):
    said = str(said).replace("\u201c", '"').replace("\u201d", '"').replace("\u2019", "'").replace("\u2018", "'").replace("\u2026", " ... ").replace("\u00a0", " ")
    said = re.sub(r"\s*\u2014\s*(?=\w)", " --", said)                 # some ears write a long dash for "dash dash"
    said = re.sub(r"(?<=\s)[\u2010-\u2013\u2212](?=\w)", "-", said).replace("\u2013", "-")
    said = re.sub(r"(?<=\w)[,;](?=\s)", "", said)
    said = re.sub(r"(?<=[\w)\"'\]])(?:\.|[!?,;]+)$", "", " ".join(said.split()))
    return re.sub(r"(?i)^cd(?=\.\.)", "cd ", said)


def write(said):
    """The line. "npm run dev" stays as it is, and so does what he typed with all its signs."""
    said = tidy(said)
    if not said:
        raise Unheard("no command was said")
    if len(said) > 1000:
        raise Unheard("that is too long for one line")
    if not SPOKEN.search(said) and re.search(r"(?:^|\s)-|[/\\|<>&=$\"'*~]", said):
        first, _, rest = said.partition(" ")
        first = "git" if first.casefold() == "get" and rest.split(" ")[0].casefold() in SUBS["git"] else first.casefold() if first.casefold() in PROGRAMS else first
        return f"{first} {rest}".strip()
    words = re.findall(r"[^\s\"]*\"[^\"]*\"\S*|\S+", said)
    return Writer(words).write()


ENGLISH = set("failed fails is isn't was were am the my your his because why what what's how when who this that it its error again please should does did do doesn't didn't not can can't could would about anything something someone me you we they i and or but so than keeps broken slow works working".split())


def certain(line, spoken, lead, alone=False):
    """Is this line surely meant as a command? lead: he said "run" or "type" before it. alone: he said "the command"."""
    words = re.sub(r"\"[^\"]*\"|'[^']*'", "\"\"", line).split()
    first = words[0] if words else ""
    if first not in PROGRAMS or {w.casefold() for w in words[1:]} & ENGLISH:
        return False
    if alone:
        return True
    rest = [w for w in words[1:] if first != "sudo" or w not in PROGRAMS]
    shaped = any(re.search(r"^-|[./\\|~*:=<>@_+\"$]", w) for w in rest) or first == "sudo" and len(words) > 1 and words[1] in PROGRAMS
    if first in SUBS and first != "wsl":
        if len(words) == 1:
            return lead and first in SURE
        known = words[1] in SUBS[first] or words[1].startswith("-")
        return known and (first in SURE and (len(words) < 5 or shaped) or lead or shaped)
    if first in SURE:
        return first in ALONE and len(words) == 1 or shaped or first in ("cd", "mkdir", "rmdir", "npx", "sudo", "pytest") and 1 < len(words) < 4 and (lead or first != "sudo")
    return lead and (shaped or first in ("make", "node") and len(words) == 2)
