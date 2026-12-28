"""What a program that listens is, told by its file name and by how it was started.

How it was started can hold passwords and keys. It is looked at here and nowhere else, and only one of the names below ever comes out.
"""
import re

# sort: site (what a person opens), web (answers for one, an API for instance), code (some dev server), data (a database), model (a local AI), box (another computer inside this one)
SCRIPTS = [(name, sort, re.compile(rule, re.M)) for name, sort, rule in (
    ("Next.js", "site", r"/next/dist/|(?:^|/)next(?:\.js)?$"), ("Nuxt", "site", r"/(?:nuxt|nuxi|@nuxt/cli)/|(?:^|/)nux[ti]$"), ("Astro", "site", r"/astro/(?:dist|bin|astro\.js)|(?:^|/)astro$"),
    ("Storybook", "site", r"/(?:storybook|@storybook/[\w-]+)/(?:bin|dist)/|(?:^|/)storybook$"), ("Angular", "site", r"/@angular/cli/|(?:^|/)ng(?:\.js)?$"),
    ("React", "site", r"/react-scripts/"), ("Gatsby", "site", r"/gatsby(?:-cli)?/|(?:^|/)gatsby$"), ("Remix", "site", r"/@remix-run/|(?:^|/)remix$"), ("Expo", "site", r"/expo/bin/|/@expo/cli/|(?:^|/)expo$"),
    ("Webpack", "site", r"/webpack(?:-dev-server|-cli)?/bin/|(?:^|/)webpack(?:-dev-server)?(?:\.js)?$"), ("Parcel", "site", r"/parcel/lib/|(?:^|/)parcel$"),
    ("Vite", "site", r"/vite/(?:bin|dist)/|(?:^|/)vite(?:\.m?js)?$"),
    ("a file server", "site", r"/(?:http-server|live-server|serve)/(?:bin|build|live-server\.js)|(?:^|/)(?:http-server|live-server)$|^http\.server$"),
    ("Django", "web", r"(?:^|/)manage\.py$|^django$"), ("Streamlit", "site", r"(?:^|/)streamlit(?:\.exe)?$"), ("Jupyter", "site", r"(?:^|/)jupyter(?:[-_](?:lab|notebook|server))?(?:\.exe)?$|^(?:jupyterlab|notebook)$|(?:^|/)jupyter-(?:lab|notebook)-script\.py$"),
    ("MkDocs", "site", r"(?:^|/)mkdocs(?:\.exe)?$"), ("Flask", "web", r"(?:^|/)flask(?:\.exe)?$|/flask/__main__\.py$"), ("FastAPI", "web", r"(?:^|/)fastapi(?:\.exe)?$"),
    ("Uvicorn", "web", r"(?:^|/)uvicorn(?:\.exe)?$|/uvicorn/__main__\.py$"), ("Hypercorn", "web", r"(?:^|/)hypercorn(?:\.exe)?$"), ("Waitress", "web", r"(?:^|/)waitress(?:-serve)?(?:\.exe)?$"),
    ("Rails", "web", r"(?:^|/)rails$|(?:^|/)puma$"), ("Jekyll", "site", r"(?:^|/)jekyll$"), ("Laravel", "web", r"(?:^|/)artisan$|/laravel/framework/"),
    ("Spring", "web", r"spring-boot|org\.springframework"), ("Tomcat", "web", r"org\.apache\.catalina"), ("Elasticsearch", "data", r"org\.elasticsearch"), ("Kafka", "data", r"^kafka\.kafka$"))]
OF = dict(node="Next.js Nuxt Astro Storybook Angular React Gatsby Remix Expo Webpack Parcel Vite".split() + ["a file server"], python="Django Streamlit Jupyter MkDocs Flask FastAPI Uvicorn Hypercorn Waitress".split() + ["a file server"],
          ruby=["Rails", "Jekyll"], php=["Laravel"], java=["Spring", "Tomcat", "Elasticsearch", "Kafka"])     # a Python script in a folder called "vite" is no Vite
LANGUAGES = dict(node="Node.js", python="Python", ruby="Ruby", php="PHP", java="Java")
SAME = dict(nodejs="node", bun="node", deno="node", pythonw="python", python3="python", py="python", javaw="java", puma="ruby", rubyw="ruby")
PROGRAMS = {**dict.fromkeys(["postgres"], ("PostgreSQL", "data")), **dict.fromkeys(["mysqld"], ("MySQL", "data")), **dict.fromkeys(["mariadbd"], ("MariaDB", "data")), **dict.fromkeys(["redis-server", "memurai", "valkey-server"], ("Redis", "data")),
            **dict.fromkeys(["mongod", "mongos"], ("MongoDB", "data")), "sqlservr": ("SQL Server", "data"), "erl": ("RabbitMQ or another Erlang program", "data"), "influxd": ("InfluxDB", "data"),
            **dict.fromkeys(["ollama", "ollama app", "ollama_llama_server"], ("Ollama", "model")), **dict.fromkeys(["lm studio", "lms", "llmster"], ("LM Studio", "model")), "llama-server": ("a llama.cpp model", "model"),
            **dict.fromkeys(["com.docker.backend", "com.docker.proxy", "docker", "dockerd", "docker-proxy", "vpnkit", "com.docker.vpnkit"], ("Docker", "box")), **dict.fromkeys(["wslrelay", "wslhost", "wsl"], ("Linux on this PC (WSL)", "box")),
            "dotnet": (".NET", "web"), "iisexpress": ("IIS Express", "web"), "nginx": ("nginx", "web"), "httpd": ("Apache", "web"), "caddy": ("Caddy", "web"), "hugo": ("Hugo", "site"), "esbuild": ("esbuild", "code"), "workerd": ("Wrangler", "web")}
SPAWNED = re.compile(r"multiprocessing[./](?:spawn|forkserver)")          # how Python starts a helper: what it is stands at the program that started it


def bare(name):
    return re.sub(r"\.exe$", "", str(name).casefold())


def language(name):
    low = re.sub(r"^(python|php|ruby|java)w?[\d.]*$", r"\1", bare(name))
    low = SAME.get(low, low)
    return low if low in LANGUAGES else ""


def kind(name, exe, started):
    """(what it is, its sort), or ("", "") for a program that is no dev server. started: its command line, as a list."""
    low, exe, lang = bare(name), str(exe or "").casefold().replace("\\", "/"), language(name)
    if low in PROGRAMS:
        return PROGRAMS[low]
    if not lang:
        if re.search(r"/go-build\d*/|/__debug_bin", exe):
            return "a Go program", "code"
        if re.search(r"/target/(?:[\w-]+/)?(?:debug|release)/[^/]+$", exe):
            return "a Rust program", "code"
        return (".NET", "web") if re.search(r"/bin/(?:debug|release)/(?:[^/]+/)*[^/]+$", exe) else ("", "")
    inside = re.search(r"/(?:program files(?: \(x86\))?|programdata|windowsapps)/([^/]+)/", exe)
    if inside and not re.search(r"node|python|ruby|php|java|jdk|jre|adoptium|zulu|corretto|microsoft|deno|bun|conda", inside[1]):
        return "", ""                           # Adobe, NVIDIA and others bring a Node.js or Python of their own. That is no server of his
    lines = "\n".join(str(x).casefold().replace("\\", "/") for x in list(started or [])[1:12])
    for title, sort, rule in SCRIPTS:
        if title in OF[lang] and rule.search(lines):
            return title, sort
    return LANGUAGES[lang], "code"
