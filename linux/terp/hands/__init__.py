"""Real keys and the real mouse. pick() finds the right kind for a desktop; nothing is asked and nothing is opened before a key or a click is needed."""
from __future__ import annotations

import importlib

from ..core import Hands, Trouble

X11, WLR, GNOME, KWIN, PORTAL, UINPUT = ("terp.hands.x11", "X11Hands"), ("terp.hands.wlr", "WlrHands"), ("terp.desktops.gnome", "GnomeHands"), ("terp.hands.kwin", "FakeInputHands"), ("terp.hands.portal", "PortalHands"), ("terp.hands.uinput", "UinputHands")
ORDER = {"x11": (X11, UINPUT), "gnome": (GNOME, PORTAL, UINPUT), "kwin": (KWIN, PORTAL, UINPUT), "sway": (WLR, PORTAL, UINPUT), "plain": (WLR, PORTAL, UINPUT)}
ORDER.update({n: ORDER["sway"] for n in ("hyprland", "labwc", "wlr", "wayfire", "river", "niri", "cosmic")})


class Nobody:
    """Where nothing can press a key. Everything raises a sentence that says what helps."""
    name = "nobody"

    def __init__(self, why: str = ""):
        self.why = why or "this desktop has no way for me to use real keys and the mouse. Buttons and text boxes in most apps still work. A desktop portal would help, or ./install.sh --uinput"

    @staticmethod
    def here() -> bool:
        return True

    def _no(self, *_, **__):
        raise Trouble(self.why)

    key = type = hold = move = click = drag = wheel = _no

    def close(self) -> None:
        pass


def pick(desktop: str) -> Hands:
    """`desktop`: the name of the Compositor. The first kind that is here, or Nobody. A part that is missing or broken is passed over."""
    for module, name in ORDER.get(desktop, ORDER["plain"]):
        try:
            kind = getattr(importlib.import_module(module if __name__ == "terp.hands" else module.replace("terp", __name__.rsplit(".", 1)[0], 1)), name)
            if kind.here():
                hands = kind()
                if name in ("PortalHands", "UinputHands") and desktop not in ("gnome", "x11"):
                    hands.scaled()          # GNOME's windows are measured as it measures the mouse. Elsewhere they come in real pixels
                return hands
        except Exception:                   # a library that is not installed, a desktop that does not answer
            continue
    return Nobody()
