"""The icon in the panel, where there is one: StatusNotifierItem through AyatanaAppIndicator. Without the library, or without a panel that shows such icons, it is just not there."""
from __future__ import annotations

from pathlib import Path

from . import look


class Tray:
    def __init__(self, host):
        self.item = None
        for name in ("AyatanaAppIndicator3", "AppIndicator3"):
            try:
                import gi
                gi.require_version(name, "0.1")
                lib = getattr(__import__("gi.repository", fromlist=[name]), name)
                break
            except (ImportError, ValueError, AttributeError):
                continue
        else:
            return
        G = look.Gtk
        at = Path(__file__).resolve().with_name("terppilot.svg")
        self.item = lib.Indicator.new("terppilot", str(at), lib.IndicatorCategory.APPLICATION_STATUS)
        self.item.set_title("TerpPilot")
        menu = G.Menu()
        for text, go in (("Talk", host.talk), ("Type instead", lambda: host.show("typing")), (None, None), ("Open TerpPilot", lambda: host.on_open()), ("Settings", lambda: host.open_settings("brain")), (None, None), ("Quit", host.leave)):
            i = G.MenuItem(label=text) if text else G.SeparatorMenuItem()
            if go:
                i.connect("activate", lambda _w, go=go: go())
            menu.append(i)
        menu.show_all()
        self.menu = menu
        self.item.set_menu(menu)
        self.item.set_status(lib.IndicatorStatus.ACTIVE)
