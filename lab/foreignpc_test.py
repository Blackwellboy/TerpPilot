"""PCs in another language: what Windows, Chrome, YouTube, OBS and sheets write there is understood like the English. No window, no model.
The words of Chrome and OBS are from their own translations.

    python lab/foreignpc_test.py
"""
import sys
from pathlib import Path
from types import SimpleNamespace as NS
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]; sys.stdout.reconfigure(encoding="utf-8")
import across, count, deck, desktop, knobs, meetings, native, page, pilot, reflex
good = bad = 0


def check(name, ok, why=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok); print("ok   " if ok else "FAIL ", name, "" if ok else why, flush=True)


# ---- programs of Windows
native.titles, started = lambda: [], []
APPS = {"Rechner": r"shell:AppsFolder\Microsoft.WindowsCalculator_8wekyb3d8bbwe!App", "Editor": r"shell:AppsFolder\Microsoft.WindowsNotepad_8wekyb3d8bbwe!App", "Notepad++": r"C:\Program Files\Notepad++\notepad++.exe",
        "Einstellungen": r"shell:AppsFolder\windows.immersivecontrolpanel_cw5n1h2txyewy!microsoft.windows.immersivecontrolpanel", "Paint": r"shell:AppsFolder\Microsoft.Paint_8wekyb3d8bbwe!App"}


def german(*open_):
    """A desktop with German programs, and with these windows open."""
    d = desktop.Desktop(NS(call=lambda *a, **k: dict(ok=True, text="", data=dict(apps=[dict(name=n, launch_path=p) for n, p in APPS.items()]))))
    d.shown = [dict(window_id=i + 1, app_name=a, title=t) for i, (a, t) in enumerate(open_)]
    d.windows, d.front_of = lambda age=2: d.shown, lambda x: x["title"]
    def launch(path):
        started.append(path); name = next(n for n, p in APPS.items() if p == path); d.shown = d.shown + [dict(window_id=99, app_name="ApplicationFrameHost.exe", title=name)]
    native.launch = launch; started.clear(); return d


def opened(d, name):
    try: return d.open(name)
    except pilot.Stop as e: return str(e)


for said, want in (("calculator", "Rechner"), ("Notepad", "Editor"), ("Settings", "Einstellungen"), ("Paint", "Paint"), ("Rechner", "Rechner"), ("Notepad++", "Notepad++")):
    d = german(); got = opened(d, said); check(f"{said} opens {want} on a German PC", got == want and started == [APPS[want]], (got, started))
d = german(("ApplicationFrameHost.exe", "Rechner")); got = opened(d, "calculator"); check("one that is open comes to the front, and no second one starts", got == "Rechner" and not started, (got, started))
check("and it is known to be there", german().has("calculator") and not german().has("snipping tool"))
check("what is not there is still not there", "no installed app" in opened(german(), "snipping tool"))

# ---- the frame of a window
w = pilot.Window.__new__(pilot.Window); w.rows = {1: dict(role="TitleBar", label=""), 2: dict(role="ComboBox", label="Farbe")}
was = pilot.CAPTION; pilot.CAPTION = pilot.captions(0x407, lambda n: "")[0]
for name in "Minimize Minimieren Schließen Réduire Fermer Cerrar Fechar Chiudi Ripristina".split(): check(f"{name} in the title bar is Windows' own", w.spare(dict(role="Button", label=name, parent_index=1)))
pilot.CAPTION = was
check("the arrow of a drop-down is told nobody", all(w.spare(dict(role="Button", label=x, parent_index=2)) for x in ("Open", "Öffnen", "Ouvrir", "Abrir", "Apri")))
check("what a program puts there itself is told", not w.spare(dict(role="Button", label="Suchen", parent_index=1)) and not w.spare(dict(role="Button", label="Schließen", parent_index=None)))

# ---- Chrome
N = "\u00a0"
for sound in ("X - YouTube - Audio playing", f"X - YouTube{N}– Audiowiedergabe", f"X - YouTube{N}–{N}Lecture audio", "X - YouTube: reproducción de audio", "X - YouTube - Reprodução de áudio", "X - YouTube – áudio em reprodução", "X - YouTube - Riproduzione audio in corso"):
    check(f"this tab makes a sound: {sound}", page.sounds(sound) and page.tab_name(sound) == "X - YouTube", page.tab_name(sound))
for quiet in (f"X{N}– stummgeschaltet", f"X{N}–{N}Son coupé", "X: audio silenciado", "X - Áudio desativado", "X - Audio disattivato", f"X{N}– Hohe Arbeitsspeichernutzung{N}– 512 MB", "X - Utilisation de la mémoire - 90 MB", f"X{N}– Mikrofon zeichnet auf",
              f"X{N}– Kamera und Mikrofon zeichnen auf", "X: grabación de la cámara y el micrófono", "X: gravação de câmera e microfone", f"X{N}– Teil der Gruppe Arbeit", "X: parte del grupo Casa", "X – Parte do grupo Casa", "X: parte de un grupo sin nombre",
              f"X{N}: autorisation demandée, appuyez sur F6 pour répondre", "X - Memory usage - 90 MB", f"X{N}– stummgeschaltet{N}– Teil der Gruppe Arbeit"):
    check(f"this one makes none, and is called X: {quiet}", not page.sounds(quiet) and page.tab_name(quiet) == "X", page.tab_name(quiet))
for name in ("Lecture audio", "Audiowiedergabe unter Linux – Wiki", "Kochen: Grundlagen", "Teil der Gruppe", "Rezepte - parte 2"): check(f"a page keeps its own name: {name}", page.tab_name(name) == name and not page.sounds(name))
for off, on in (("Mute (m)", "Unmute (m)"), ("Stummschalten (m)", "Stummschaltung aufheben (m)"), ("Désactiver le son (m)", "Réactiver le son (m)"), ("Silenciar (m)", "Dejar de silenciar (m)"), ("Desativar som (m)", "Reativar o som (m)"), ("Disattiva audio (m)", "Riattiva audio (m)")):
    check(f"{off} and {on} are told apart", page.QUIET.match(off) and not page.LOUD.match(off) and page.LOUD.match(on) and not page.QUIET.match(on))
P = deck.Deck.__new__(deck.Deck); P.frame, P.button = None, None; page.client = lambda: NS(RawViewWalker=None)
for play, pause in (("Play", "Pause"), ("Wiedergeben", "Pausieren"), ("Abspielen", "Anhalten"), ("Lecture", "Mettre en pause"), ("Reproducir", "Pausar"), ("Reproduzir", "Pausar"), ("Riproduci", "Metti in pausa")):
    check(f"{pause} is on the button while it plays, {play} while it does not", deck.PLAIN.fullmatch(play) and deck.PLAIN.fullmatch(pause) and P.runs(pause) and not P.runs(play))

# ---- the search box of a page
box = lambda label, **more: dict(role="Edit", label=label, web=True, enabled=True, **more)
for name in ("Search", "Search Amazon", "Suche", "Suchen", "Wikipedia durchsuchen – Suchbegriff", "Rechercher", "Buscar en Amazon.es", "Búsqueda", "Pesquisar", "Cerca", "Ricerca"): check(f"{name} is the search box", reflex.box_of([box("E-Mail"), box(name)]))
for name in ("Message #search-team", "Nachricht an #suche", "Mensaje para #buscar", "E-Mail", "Restaurantes cerca de ti", "Search or send a message", "Rechercher ou envoyer un message", "Buscar o enviar un mensaje", "Suchen oder Nachricht schreiben"): check(f"{name} is none", not reflex.box_of([box(name)]))

for name in ("Search", "Suchen", "Rechercher", "Buscar", "Pesquisar", "Cerca"): check(f"{name} on YouTube is typed into, and nothing is chosen from what it suggests", not knobs.page_put(None, dict(role="ComboBox", label=name, hint=""), "cats"))

# ---- OBS
class Button:
    def __init__(self, name): self.CurrentName = name
    def GetCurrentPropertyValue(self, _): return 0
def obs(live="", rec=""):
    find = lambda tree, cond: Button(live if cond.endswith("streamButton") else rec)
    page.client = lambda: NS(ElementFromHandle=lambda h: NS(FindFirst=lambda t, cond: find(t, cond)), CreatePropertyCondition=lambda k, v: v); return meetings.Meetings.obs([1])
for start, stop in (("Start Streaming", "Stop Streaming"), ("Stream starten", "Stream beenden"), ("Commencer le streaming", "Arrêter le streaming"), ("Iniciar Transmisión", "Detener Transmisión"), ("Iniciar transmissão", "Interromper transmissão"), ("Iniciar transmissão", "Parar transmissão"), ("Avvia la trasmissione", "Termina la diretta")):
    check(f"{stop} in OBS: he is live", obs(stop, "") == "live" and obs(start, "") is None, obs(stop, ""))
check("and recording, also in Italian", obs("Avvia la trasmissione", "Termina la registrazione") == "recording")

# ---- numbers
for a, b, same in (("12.5", "12,5", True), ("125", "12,5", False), ("1200", "1.200,00 €", True), ("1200", "1,200.00", True), ("1234567", "1.234.567", True), ("1200", "1,200", True), ("0012", "12", False), ("-3.5", "-3,5", True), ("3", "2,99", False)):
    check(f"{a} and {b} are {'the same' if same else 'not the same'}", across.alike(a, b) == same)
check("two more than 12,5 are 14,5 and not 127", count.amount("12,5") == 12.5 and count.amount("1.234,50 €") == 1234.5 and count.amount("1,200") == 1200 and count.amount("4") == 4 and count.amount("5%") is None and count.amount("Tee") is None, count.amount("12,5"))
C = next(x for x in vars(count).values() if isinstance(x, type) and hasattr(x, "form") and hasattr(x, "put")); form = lambda *was: C.form(NS(marks=count.marks_of(was), rows=NS(all=[NS(was=x) for x in was])), 14.5)
check("and are written the way that sheet writes them", form("12,5", "3") == "14,5" and form("12.5", "1,200") == "14.5", (form("12,5", "3"), form("12.5", "1,200")))


def spinner(box, value, becomes=lambda given: given):
    """Sets the number box of a normal program. Gives what it was told, and what was complained about."""
    now, given = [box], []
    def call(_, value, **k): given.append(value); now[0] = becomes(value); return dict(ok=True)
    knobs.java, knobs.own, knobs.text_of, knobs.send = lambda h: None, lambda w, r, k: 7 if k == "edit" else None, lambda h: now[0], lambda *a: 0
    knobs.uia, knobs.u = lambda: (NS(ElementFromHandle=lambda h: NS(CurrentControlType=knobs.SPINNER)), None), NS(GetParent=lambda h: 1)
    try: knobs.put(NS(at=dict(window_id=1), snapshot="s", rows={}, hands=NS(call=call)), dict(role="Edit", element_index=1, label="Menge"), value)
    except ValueError as e: return given[0], str(e)
    return given[0], ""


check("a German number box that says 2,5 is given 3,5", spinner("2,5", "3.5") == ("3,5", ""), spinner("2,5", "3.5"))
check("an English one is given 3.5", spinner("2.5", "3.5") == ("3.5", ""))
check("1500 that is shown as 1.500 has arrived", spinner("2", "1500", lambda _: "1.500") == ("1500", ""), spinner("2", "1500", lambda _: "1.500"))
check("15 for 1.5 has not, and neither has another sign", spinner("2", "1.5", lambda _: "15")[1] and spinner("2", "1500", lambda _: "-1.500")[1])

# ---- tables
W = NS(sought="", cut=(0, 0), rows={1: dict(role="Header", label="Zeile 1"), 2: dict(role="DataItem", label="Name Zeile 1"), 3: dict(role="Header", label="Name")})
check("the numbers beside a German table are nothing to anybody", knobs.crowd(W)[0] == {1}, knobs.crowd(W))
print(f"\n{good} right, {bad} wrong"); sys.exit(bool(bad))
