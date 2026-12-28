"""A window to practise on, made with GTK 3: python practice_gtk3.py STATE.json. Everything that is done in it is written to that file."""
import sys

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk    # noqa: E402

from practice_words import COUNTRIES, PRODUCTS, write


class Practice:
    def __init__(self, to: str):
        self.to, self.log = to, []
        w = self.w = Gtk.Window(title="Practice order (GTK 3)")
        w.set_default_size(720, 640)
        w.connect("destroy", Gtk.main_quit)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        w.add(box)
        keys = Gtk.AccelGroup()
        w.add_accel_group(keys)
        bar = Gtk.MenuBar()
        box.pack_start(bar, False, False, 0)

        def menu(name, *items):
            top, m = Gtk.MenuItem.new_with_mnemonic(name), Gtk.Menu()
            m.set_accel_group(keys)
            top.set_submenu(m)
            for i in items:
                m.append(i)
            return top

        def item(name, key=None, kind=Gtk.MenuItem):
            i = kind.new_with_mnemonic(name)
            i.connect("activate", lambda x: self.did("menu " + x.get_label().replace("_", "")))
            if key:
                i.add_accelerator("activate", keys, ord(key), Gdk.ModifierType.CONTROL_MASK, Gtk.AccelFlags.VISIBLE)
            return i
        greyed = item("_Undo", "z")
        greyed.set_sensitive(False)
        self.ruler = item("Show _Ruler", None, Gtk.CheckMenuItem)
        bar.append(menu("_File", item("_Save", "s"), menu("_Export As", item("_PDF…"), item("_Plain Text…")), item("_Print…", "p")))
        bar.append(menu("_Edit", greyed, item("_Preferences")))
        bar.append(menu("_View", self.ruler))

        tabs = self.tabs = Gtk.Notebook()
        box.pack_start(tabs, True, True, 0)
        g = Gtk.Grid(row_spacing=6, column_spacing=10, border_width=12)
        tabs.append_page(g, Gtk.Label(label="Order"))
        self.name, self.mail, self.secret, self.notes = Gtk.Entry(hexpand=True), Gtk.Entry(placeholder_text="you@example.com"), Gtk.Entry(visibility=False), Gtk.TextView(accepts_tab=False)
        self.country, self.gift, self.amount = Gtk.ComboBoxText(), Gtk.CheckButton(label="Gift wrap"), Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1, 20, 1)
        self.size = Gtk.SpinButton.new_with_range(0, 100, 5)
        for c in COUNTRIES:
            self.country.append_text(c)
        self.country.set_active(0)
        self.secret.set_text("hunter2")
        area = Gtk.ScrolledWindow(min_content_height=70)
        area.add(self.notes)
        for n, (text, what) in enumerate((("_Name", self.name), ("", self.mail), ("Pass_word", self.secret), ("N_otes", area), ("_Country", self.country), ("_Amount", self.amount), ("Si_ze", self.size))):
            if text:
                l = Gtk.Label.new_with_mnemonic(text)
                l.set_mnemonic_widget(self.notes if what is area else what)
                g.attach(l, 0, n, 1, 1)
            g.attach(what, 1, n, 1, 1)
        g.attach(self.gift, 1, 7, 1, 1)
        ways = Gtk.Box(spacing=8)
        self.fast, self.slow = Gtk.RadioButton.new_with_label(None, "Express"), None
        self.slow = Gtk.RadioButton.new_with_label_from_widget(self.fast, "Standard")
        for r in (self.fast, self.slow):
            ways.add(r)
        g.attach(ways, 1, 8, 1, 1)
        self.list = Gtk.ListBox()
        for p in PRODUCTS:
            self.list.add(Gtk.Label(label=p, xalign=0))
        g.attach(self.list, 1, 9, 1, 1)
        row = Gtk.Box(spacing=8)
        for text, f in (("Place order", self.order), ("Delete all", self.ask), ("Refund", None)):
            b = Gtk.Button(label=text)
            if f:
                b.connect("clicked", f)
            b.set_sensitive(f is not None)
            row.add(b)
        icon = Gtk.Button.new_from_icon_name("view-refresh", Gtk.IconSize.BUTTON)
        icon.set_tooltip_text("Refresh prices")
        icon.connect("clicked", lambda _: self.did("refresh"))
        row.add(icon)
        g.attach(row, 1, 10, 1, 1)
        self.status = Gtk.Label(label="Nothing ordered yet")
        g.attach(self.status, 1, 11, 1, 1)

        rows = self.store = Gtk.ListStore(str, str)
        for i in range(1, 301):
            rows.append([f"Item {i}", f"{i * 3}.50"])
        self.table = Gtk.TreeView(model=rows)
        for i, t in enumerate(("Article", "Price")):
            self.table.append_column(Gtk.TreeViewColumn(t, Gtk.CellRendererText(), text=i))
        self.long = Gtk.ScrolledWindow()
        self.long.add(self.table)
        tabs.append_page(self.long, Gtk.Label(label="Stock"))

        for x in (self.name, self.mail, self.secret, self.country, self.notes.get_buffer()):
            x.connect("changed", self.save)
        self.gift.connect("toggled", self.save)
        self.fast.connect("toggled", self.save)
        self.ruler.connect("toggled", self.save)
        for x in (self.amount, self.size, self.long.get_vadjustment()):
            x.connect("value-changed", self.save)
        self.list.connect("row-selected", self.save)
        self.table.get_selection().connect("changed", self.save)
        tabs.connect("switch-page", lambda *_: GLib.idle_add(self.save))
        w.connect("focus-in-event", lambda *_: self.save() and False)
        w.show_all()
        self.name.grab_focus()
        self.save()

    def did(self, what):
        self.log.append(what)
        self.save()

    def order(self, _):
        self.status.set_text(f"Ordered for {self.name.get_text() or 'nobody'}")
        self.did("order")

    def ask(self, _):
        d = Gtk.MessageDialog(transient_for=self.w, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.OK_CANCEL, text="Delete all orders?", secondary_text="This can not be undone.", title="Please confirm")
        r = d.run()                             # as most programs do it: nothing goes on until there is an answer
        d.destroy()
        self.did("deleted" if r == Gtk.ResponseType.OK else "kept")

    def save(self, *_):
        b, s, row = self.notes.get_buffer(), self.table.get_selection().get_selected(), self.list.get_selected_row()
        write(self.to, dict(name=self.name.get_text(), mail=self.mail.get_text(), password=self.secret.get_text(), notes=b.get_text(b.get_start_iter(), b.get_end_iter(), True), country=self.country.get_active_text(),
                            gift=self.gift.get_active(), way="Express" if self.fast.get_active() else "Standard", amount=self.amount.get_value(), size=self.size.get_value(), product=PRODUCTS[row.get_index()] if row else None,
                            article=s[0][s[1]][0] if s[1] else None, tab=self.tabs.get_current_page(), ruler=self.ruler.get_active(), scroll=self.long.get_vadjustment().get_value(), log=self.log))
        return False


if __name__ == "__main__":
    GLib.set_prgname("practice-gtk3")
    Practice(sys.argv[1])
    Gtk.main()
