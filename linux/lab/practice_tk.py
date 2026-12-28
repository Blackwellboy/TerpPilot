"""A window that tells nothing about itself, because Tk draws it all by itself: python practice_tk.py STATE.json [sure]. What is done in it is written to that file."""
import json
import sys
import tkinter as tk


class Practice:
    def __init__(self, to: str, sure: bool):
        self.to, self.log = to, []
        w = self.w = tk.Tk(className="PracticePaint")
        w.title("Sure?" if sure else "Practice paint")
        w.geometry("560x260+300+60" if sure else "760x560+300+60")
        w.configure(bg="#ececec")
        if sure:
            tk.Label(w, text="All of your pictures will be lost for good.", bg="#ececec", font=("DejaVu Sans", 12)).place(x=60, y=60)
            self.button("OK", 120, 150), self.button("Back", 320, 150)
        else:
            bar = tk.Frame(w, bg="#dddddd", height=34)
            bar.pack(fill="x")
            for n, name in enumerate(("Canvas", "Layers", "Window")):              # flat: no box around it
                b = tk.Label(bar, text=name, bg="#dddddd", font=("DejaVu Sans", 11))
                b.place(x=20 + 150 * n, y=6)
                b.bind("<Button-1>", lambda e, name=name: self.did(name))
            for n, name in enumerate(("Save", "Undo step", "Delete picture", "Send to Ada", "Export", "Bucket")):
                self.button(name, 60 + 230 * (n % 3), 90 + 80 * (n // 3))
            self.price = tk.Label(w, text="Price 20.00 EUR", bg="#ececec", font=("DejaVu Sans", 12))
            self.price.place(x=60, y=270)
            self.status = tk.Label(w, text="Ready", bg="#ececec", font=("DejaVu Sans", 12))
            self.status.place(x=60, y=320)
            self.text = tk.Entry(w, font=("DejaVu Sans", 12), width=30)
            self.text.place(x=60, y=380)
            self.text.bind("<KeyRelease>", lambda e: self.write())
            w.bind("<F9>", lambda e: self.price.config(text="Price 90.00 EUR"))          # something changes meanwhile
        self.write()

    def button(self, name: str, x: int, y: int) -> None:
        tk.Button(self.w, text=name, bg="white", activebackground="white", relief="solid", bd=1, highlightthickness=0, font=("DejaVu Sans", 12), command=lambda: self.did(name)).place(x=x, y=y, width=170, height=42)

    def did(self, name: str) -> None:
        self.log.append(name)
        if hasattr(self, "status"):
            self.status.config(text=f"Done: {name}")
        self.write()

    def write(self) -> None:
        with open(self.to, "w") as f:
            json.dump(dict(log=self.log, text=self.text.get() if hasattr(self, "text") else ""), f)


if __name__ == "__main__":
    Practice(sys.argv[1], "sure" in sys.argv[2:]).w.mainloop()
