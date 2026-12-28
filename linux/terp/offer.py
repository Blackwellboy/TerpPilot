"""Something on the X11 clipboard in several kinds at once, which xclip and xsel can't do. It carries the mark that keeps it out of the clipboard's history, and lasts until somebody else takes the clipboard or close() is called."""
from __future__ import annotations

import select
import threading
from typing import Any

from .core import Trouble
from .desktops import x11 as desk

MOST = 200_000          # more goes over in pieces, and that is left to xclip


class Offer:
    def __init__(self, kinds: dict[str, bytes]):
        if any(len(v) > MOST for v in kinds.values()):
            raise Trouble("that is too long to be handed over in one piece")
        self._d = d = desk.connect()
        try:
            self._board, self._targets, self._atom = d.intern_atom("CLIPBOARD"), d.intern_atom("TARGETS"), d.intern_atom("ATOM")
            self._kinds = {d.intern_atom(k): v for k, v in kinds.items()}
            root = d.screen().root
            self._window = root.create_window(0, 0, 1, 1, 0, 0)
            self._window.set_selection_owner(self._board, 0)
            d.sync()
            if getattr(d.get_selection_owner(self._board), "id", None) != self._window.id:
                raise Trouble("the clipboard did not take it")
        except BaseException:
            d.close()
            raise
        self._end, self._gone = threading.Event(), threading.Event()
        threading.Thread(target=self._serve, daemon=True, name="clipboard").start()

    @property
    def there(self) -> bool:
        return not self._gone.is_set()

    def close(self) -> None:
        self._end.set()

    def _serve(self) -> None:
        from Xlib import X, error
        try:
            while not self._end.is_set():
                while self._d.pending_events():
                    e = self._d.next_event()
                    if e.type == X.SelectionClear:
                        return
                    if e.type == X.SelectionRequest:
                        self._hand(e)
                self._d.flush()
                select.select([self._d.fileno()], [], [], .1)
        except (error.ConnectionClosedError, OSError, ValueError):
            pass
        finally:
            self._gone.set()
            try:
                self._d.close()
            except Exception:       # noqa: BLE001  the server went away
                pass

    def _hand(self, e: Any) -> None:
        from Xlib.protocol import event
        at = e.property or e.target         # very old programs name no place
        if e.target == self._targets:
            e.requestor.change_property(at, self._atom, 32, [self._targets, *self._kinds])
        elif e.target in self._kinds:
            e.requestor.change_property(at, e.target, 8, self._kinds[e.target])
        else:
            at = 0
        e.requestor.send_event(event.SelectionNotify(time=e.time, requestor=e.requestor, selection=e.selection, target=e.target, property=at))
