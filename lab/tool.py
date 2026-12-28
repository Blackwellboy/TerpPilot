"""A tool made with Tk: Windows is told that there are panes in it, and nothing more. Writes what was pressed to the file it is given."""
import ctypes, json, os, sys
import tkinter as tk
ctypes.windll.shcore.SetProcessDpiAwareness(2)
S = dict(volume=0, mode="Quiet", name="", saved="", cleared=0)
def save():                             # changed as a whole: a test reads it all the time, and would find it empty for a moment
    with open(sys.argv[1] + ".new", "w", encoding="utf-8") as f: f.write(json.dumps(S))
    os.replace(sys.argv[1] + ".new", sys.argv[1])
def do(**new): S.update(new); show["text"] = f"Volume {S['volume']}, mode {S['mode']}, saved as {S['saved'] or 'nothing'}"; save()
top = tk.Tk(); top.title("Mixer Tool"); top.geometry("760x420+200+200"); top.configure(bg="#2b2d31")
show = tk.Label(top, font=("Segoe UI", 14), bg="#2b2d31", fg="white"); show.pack(pady=20)
row = tk.Frame(top, bg="#2b2d31"); row.pack(pady=8)
for text, new in {"Louder": lambda: do(volume=S["volume"] + 1), "Quiet": lambda: do(mode="Quiet"), "Loud": lambda: do(mode="Loud"), "Clear all": lambda: do(cleared=S["cleared"] + 1)}.items():
    tk.Button(row, text=text, command=new, font=("Segoe UI", 12), padx=14, pady=6).pack(side="left", padx=8)
tk.Label(top, text="Name", font=("Segoe UI", 12), bg="#2b2d31", fg="white").pack(pady=(20, 2))
name = tk.Entry(top, font=("Segoe UI", 13), width=34); name.pack(ipady=6)
tk.Button(top, text="Save", command=lambda: do(saved=name.get()), font=("Segoe UI", 12), padx=20, pady=6).pack(pady=18)
do(); top.mainloop()
