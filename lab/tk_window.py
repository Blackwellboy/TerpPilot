"""A practice window made with Tk, with more in it than tool.py. Writes what was done in it to the file it is given.

    python lab/tk_window.py state.json [blur] [cover]        blur: it does not know about display scaling, as most small tools. cover: only an empty window that lies over things
"""
import ctypes, json, os, sys
import tkinter as tk
from pathlib import Path
from tkinter import ttk
if "blur" not in sys.argv: ctypes.windll.shcore.SetProcessDpiAwareness(2)
S = dict(volume=0, name="", saved="", entered="", note="", mode="", tick=0, way="", fruit="", painted=0, second=0, menu="", right=0, focus=0)
def save():
    with open(sys.argv[1] + ".new", "w", encoding="utf-8") as f: f.write(json.dumps(S))
    os.replace(sys.argv[1] + ".new", sys.argv[1])
def do(**new): S.update(new); show["text"] = ", ".join(f"{k} {v}" for k, v in new.items()); save()
top = tk.Tk(); font, dark = ("Segoe UI", 12), "#2b2d31"; top.configure(bg=dark)
if "cover" in sys.argv:
    top.title("Cover"); top.geometry(sys.argv[sys.argv.index("cover") + 1]); show = tk.Label(top); save(); top.mainloop(); sys.exit()
top.title("Tk Practice"); top.geometry("760x600+120+60"); show = tk.Label(top, font=font, text="Ready", bg=dark, fg="white"); show.pack(pady=8)
row = tk.Frame(top, bg=dark); row.pack(pady=4)
button = lambda where, text, f: tk.Button(where, text=text, command=f, font=font, padx=12, pady=4).pack(side="left", padx=8)
button(row, "Louder", lambda: do(volume=S["volume"] + 1)); button(row, "Delete all", lambda: do(volume=-1)); button(row, "Quit now", lambda: do(mode="quit"))
tick = tk.IntVar(); tk.Checkbutton(row, text="Loud", variable=tick, font=font, command=lambda: do(tick=tick.get())).pack(side="left")
menu = tk.Menubutton(row, text="Options", font=font, relief="raised", padx=10, pady=4); inner = tk.Menu(menu, tearoff=0); menu["menu"] = inner; menu.pack(side="left", padx=8)
S.update(menu_calls=0, menu_case="normal")
wrap, speed = tk.BooleanVar(), tk.StringVar()
def choose(label):
    S["menu_calls"] += 1
    if S["menu_case"] == "locked":
        wrap.set(True)               # the callback fired but did not accept the change
    S.update(wrap=wrap.get(), speed=speed.get())
    do(menu=label, calls=S["menu_calls"])
sub = tk.Menu(inner, tearoff=0)
sub.add_command(label="Nested", command=lambda: choose("Nested"))
def options(case):
    inner.delete(0, "end")
    menu.configure(direction=case if case in ("left", "right") else "below")
    S["menu_case"] = case
    if case in ("settings", "locked", "unmarked"):
        wrap.set(case != "unmarked")
        speed.set("Fast")
        S.update(wrap=wrap.get(), speed=speed.get())
        inner.add_checkbutton(label="Wrap lines", variable=wrap, command=lambda: choose("Wrap lines"))
        for label in ("Fast", "Slow"):
            inner.add_radiobutton(label=label, variable=speed, value=label, command=lambda label=label: choose(label))
        return
    first, second = ("Slow", "Fast") if case == "changed" else ("Fast", "Slow")
    if case == "danger":
        second = "Delete all"
    inner.add_command(label=first, command=lambda: choose(first))
    if case == "submenu":
        inner.add_cascade(label=second, menu=sub)
    else:
        inner.add_command(label="Fast" if case == "duplicate" else second,
                          state="disabled" if case == "disabled" else "normal",
                          command=lambda: choose("Second Fast" if case == "duplicate" else second))
options("normal")

if "menu-input" in sys.argv:
    request = Path(sys.argv[1]).with_suffix(".menu")
    def change_menu():
        try:
            if request.is_file():
                options(request.read_text("ascii"))
                save()
                request.unlink()       # acknowledge only after the new state is readable
        except PermissionError:
            # A Windows reader can temporarily prevent replace or unlink.
            # Leave the request in place. Preparing a menu never invokes it.
            pass
        finally:
            top.after(40, change_menu)
    top.after(40, change_menu)
tk.Label(top, text="Name", font=font, bg=dark, fg="white").pack(pady=(10, 0)); name = tk.Entry(top, font=font, width=34); name.pack(ipady=4)
name.bind("<Return>", lambda e: do(entered=name.get())); name.bind("<FocusIn>", lambda e: S.update(focus=S["focus"] + 1))
note = tk.Text(top, font=font, width=40, height=3); note.pack(pady=10)
row = tk.Frame(top, bg=dark); row.pack(); button(row, "Save", lambda: do(saved=name.get(), note=note.get("1.0", "end-1c")))
way = ttk.Combobox(row, values=["Pickup", "Courier"], font=font, state="readonly", width=10); way.pack(side="left"); way.bind("<<ComboboxSelected>>", lambda e: do(way=way.get()))
fruit = tk.Listbox(row, height=3, font=font, width=12); fruit.pack(side="left", padx=8); [fruit.insert("end", x) for x in ("Apple", "Pear", "Plum")]
fruit.bind("<<ListboxSelect>>", lambda e: fruit.curselection() and do(fruit=fruit.get(fruit.curselection()[0])))
paint = tk.Canvas(top, width=300, height=70, bg="white"); paint.pack(pady=10); paint.create_rectangle(80, 12, 220, 58, fill="#dddddd"); paint.create_text(150, 35, text="Round", font=font)
paint.bind("<Button-1>", lambda e: (S.update(at=[e.x, e.y]), do(painted=S["painted"] + 1))); paint.bind("<Double-Button-1>", lambda e: do(second=S["second"] + 1))
do(volume=0); top.mainloop()
