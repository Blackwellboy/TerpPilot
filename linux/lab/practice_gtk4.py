"""A window to practise on, made with GTK 4: python practice_gtk4.py STATE.json. Everything that is done in it is written to that file."""
import sys

import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gtk    # noqa: E402

from practice_words import COUNTRIES, PRODUCTS, write


class Practice(Gtk.Application):
    def __init__(self, to: str):
        super().__init__(application_id="ai.terp.PracticeGtk4", flags=Gio.ApplicationFlags.NON_UNIQUE)
        self.to, self.log = to, []

    def action(self, name, keys=None, state=None, on=True):
        a = Gio.SimpleAction.new_stateful(name, None, GLib.Variant("b", state)) if state is not None else Gio.SimpleAction.new(name, None)

        def go(a, _):
            if state is not None:
                a.set_state(GLib.Variant("b", not a.get_state().unpack()))
            self.did("menu " + name)
        a.connect("activate", go)
        a.set_enabled(on)
        self.w.add_action(a)
        if keys:
            self.set_accels_for_action("win." + name, [keys])
        return a

    def do_activate(self):
        w = self.w = Gtk.ApplicationWindow(application=self, title="Practice order (GTK 4)", default_width=720, default_height=680)
        self.action("save", "<Control>s"), self.action("pdf"), self.action("text"), self.action("prefs"), self.action("undo", "<Control>z", on=False)
        self.ruler = self.action("ruler", state=False)
        m, more, view = Gio.Menu(), Gio.Menu(), Gio.Menu()
        m.append("_Save", "win.save")
        more.append("_PDF…", "win.pdf")
        more.append("_Plain Text…", "win.text")
        m.append_submenu("_Export As", more)
        view.append("Show _Ruler", "win.ruler")
        view.append("_Undo", "win.undo")
        view.append("_Preferences", "win.prefs")
        m.append_section(None, view)
        head = Gtk.HeaderBar()
        head.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=m, tooltip_text="Main Menu", primary=True))
        w.set_titlebar(head)
        tabs = self.tabs = Gtk.Notebook()
        w.set_child(tabs)
        g = Gtk.Grid(row_spacing=6, column_spacing=10, margin_top=12, margin_start=12, margin_end=12)
        tabs.append_page(g, Gtk.Label(label="Order"))
        self.name, self.mail, self.secret, self.notes = Gtk.Entry(hexpand=True), Gtk.Entry(placeholder_text="you@example.com"), Gtk.PasswordEntry(), Gtk.TextView()
        self.pin = Gtk.Entry(visibility=False, text="4711")
        self.country, self.gift, self.amount = Gtk.DropDown.new_from_strings(COUNTRIES), Gtk.CheckButton(label="Gift wrap"), Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1, 20, 1)
        self.size, self.loud = Gtk.SpinButton.new_with_range(0, 100, 5), Gtk.Switch(halign=Gtk.Align.START)
        self.secret.set_text("hunter2")
        area = Gtk.ScrolledWindow(min_content_height=70, child=self.notes)
        for n, (text, what) in enumerate((("_Name", self.name), ("", self.mail), ("Pass_word", self.secret), ("P_IN", self.pin), ("N_otes", area), ("_Country", self.country), ("_Amount", self.amount), ("Si_ze", self.size), ("Notifications", self.loud))):
            if text:
                g.attach(Gtk.Label(label=text, use_underline=True, mnemonic_widget=self.notes if what is area else what), 0, n, 1, 1)
            g.attach(what, 1, n, 1, 1)
        g.attach(self.gift, 1, 9, 1, 1)
        ways = Gtk.Box(spacing=8)
        self.fast = Gtk.CheckButton(label="Express", active=True)
        self.slow = Gtk.CheckButton(label="Standard", group=self.fast)
        ways.append(self.fast), ways.append(self.slow)
        g.attach(ways, 1, 10, 1, 1)
        self.list = Gtk.ListBox()
        for p in PRODUCTS:
            self.list.append(Gtk.Label(label=p, xalign=0))
        g.attach(self.list, 1, 11, 1, 1)
        row = Gtk.Box(spacing=8)
        for text, f in (("Place order", self.order), ("Delete all", self.ask), ("Refund", None)):
            b = Gtk.Button(label=text, sensitive=f is not None)
            if f:
                b.connect("clicked", f)
            row.append(b)
        icon = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text="Refresh prices")
        icon.connect("clicked", lambda _: self.did("refresh"))
        row.append(icon)
        g.attach(row, 1, 12, 1, 1)
        self.status = Gtk.Label(label="Nothing ordered yet")
        g.attach(self.status, 1, 13, 1, 1)

        def made(_, i):
            i.set_child(Gtk.Label(xalign=0))
        make = Gtk.SignalListItemFactory()
        make.connect("setup", made)
        make.connect("bind", lambda _, i: i.get_child().set_text(i.get_item().get_string()))
        self.pick = Gtk.SingleSelection(model=Gtk.StringList.new([f"Item {i}" for i in range(1, 301)]), autoselect=False, can_unselect=True)
        self.pick.set_selected(Gtk.INVALID_LIST_POSITION)
        self.long = Gtk.ScrolledWindow(child=Gtk.ListView(model=self.pick, factory=make))
        tabs.append_page(self.long, Gtk.Label(label="Stock"))

        for x in (self.name, self.mail, self.secret, self.notes.get_buffer()):
            x.connect("changed", self.save)
        for x, p in ((self.gift, "active"), (self.fast, "active"), (self.loud, "active"), (self.country, "selected"), (self.pick, "selected"), (w, "is-active"), (tabs, "page")):
            x.connect("notify::" + p, self.save)
        for x in (self.amount, self.size, self.long.get_vadjustment()):
            x.connect("value-changed", self.save)
        self.list.connect("row-selected", self.save)
        w.present()
        self.name.grab_focus()
        self.save()

    def did(self, what):
        self.log.append(what)
        self.save()

    def order(self, _):
        self.status.set_text(f"Ordered for {self.name.get_text() or 'nobody'}")
        self.did("order")

    def ask(self, _):
        d = Gtk.AlertDialog(message="Delete all orders?", detail="This can not be undone.", buttons=["Cancel", "Delete"], cancel_button=0, default_button=1)
        d.choose(self.w, None, lambda d, r: self.did("deleted" if d.choose_finish(r) == 1 else "kept"))

    def save(self, *_):
        b, row, i = self.notes.get_buffer(), self.list.get_selected_row(), self.pick.get_selected_item()
        write(self.to, dict(name=self.name.get_text(), mail=self.mail.get_text(), password=self.secret.get_text(), notes=b.get_text(b.get_start_iter(), b.get_end_iter(), True), country=COUNTRIES[self.country.get_selected()],
                            gift=self.gift.get_active(), way="Express" if self.fast.get_active() else "Standard", amount=self.amount.get_value(), size=self.size.get_value(), product=PRODUCTS[row.get_index()] if row else None,
                            article=i.get_string() if i else None, loud=self.loud.get_active(), tab=self.tabs.get_current_page(), ruler=self.ruler.get_state().unpack(), scroll=self.long.get_vadjustment().get_value(), log=self.log))


if __name__ == "__main__":
    Practice(sys.argv[1]).run([])
