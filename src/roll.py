"""Keeps a page scrolling by itself until he says stop. Many tiny turns of the wheel, sent to that window only, so his own mouse stays free."""
import contextlib
import threading
import time

import native
from native import u, w

PACE, STEP = 150, 1.6                   # points a second on the page, and how much "faster" is
SLOWEST, FASTEST, LONGEST = 40, 1600, 20 * 60


class Roll:
    def __init__(self, over=lambda why: None):
        self.over, self.on, self.starts, self.pace, self.way = over, False, 0, PACE, "down"
        self.window, self.other = None, None

    def start(self, page, way="down", how=None):
        """Begins, and makes sure the page moves. On the same window it can change just the speed."""
        import page as pages
        way = way or self.way                   # "keep scrolling" while it goes up already
        self.pace = self.pace if self.on else PACE
        if how:
            self.change(how)
        if self.on and way == self.way and self.window == page.at["window_id"]:
            mine = self.starts
            changed = self.other()             # the same window can be showing another tab by now
            if self.starts != mine or not self.on:
                raise RuntimeError("scrolling was stopped")
            if not changed:
                return
        self.stop()
        mine = self.starts                       # stop counts even while the first reading is still under way
        gone, other = page.leaving(), self.another(page.at["window_id"])          # for the tab he said it in, before anything is read again
        if not page.doc:
            page.steady()
        box = page.doc.CurrentBoundingRectangle if page.doc else None
        if not box or box.right <= box.left:
            raise RuntimeError("there is no page here to scroll")
        if not pages.turns_at(page.at["window_id"], *native.free(page.at["window_id"], (box.left, box.top, box.right, box.bottom))):
            raise RuntimeError(pages.COVERED)
        mark = lambda: [(r["id"], r["at"][1]) for r in page.steady().body[:80]]
        before, stood = mark(), pages.depth(page.doc)
        if gone() or other():
            raise RuntimeError(pages.ELSEWHERE)
        if self.starts != mine:
            raise RuntimeError("scrolling was stopped")
        self.way, self.window, self.other = way, page.at["window_id"], other
        self.on = True
        try:
            threading.Thread(target=self.run, args=(page, -1 if way == "down" else 1, mine, other, gone), daemon=True).start()
            begun = time.perf_counter()
            while self.on and self.starts == mine and (took := time.perf_counter() - begun) < 4:
                time.sleep(.05)
                if not self.on or self.starts != mine:
                    break
                pages.nudge(page.doc)
                at = pages.depth(page.doc)
                moved = mark() != before or None not in (at, stood) and abs(at - stood) > .01
                if moved and (gone() or other()):
                    raise RuntimeError(pages.ELSEWHERE)
                if not self.on or self.starts != mine:
                    break
                if moved:
                    return
                if took > 1.5 and (at is None or (at > 99.5 if way == "down" else at < .5)):        # it is not at its end: then a slow PC only says it later
                    break
            raise RuntimeError("it does not scroll any further that way" if self.on and self.starts == mine else "scrolling was stopped")
        except Exception:
            if self.starts == mine:             # a failed reading must not leave the wheel going, or stop a newer one
                self.stop()
            raise

    def change(self, how):
        self.pace = max(SLOWEST, min(FASTEST, self.pace * STEP if how == "faster" else self.pace / STEP))

    def stop(self):
        self.starts += 1
        was, self.on = self.on, False
        return was

    @staticmethod
    def another(hwnd):
        """Tells whether another tab is in front than at first. While the browser draws its tabs anew it names none, and that is no other tab."""
        import page as pages
        shown = lambda: next((t["id"] for t in pages.tabs(hwnd) if t["selected"]), None)
        first = [shown()]

        def other():
            now = shown()
            first[0] = first[0] or now
            return now is not None and now != first[0]
        return other

    def run(self, page, sign, mine, other, gone):
        import page as pages
        hwnd = page.at["window_id"]
        begun = time.perf_counter()
        last, owed, looked, ended = begun, 0.0, begun - 1, None   # verify the tab before the very first turn

        def place():
            b = page.doc.CurrentBoundingRectangle
            return native.free(hwnd, (b.left, b.top, b.right, b.bottom))
        try:
            spot = place()
        except (pages.comtypes.COMError, AttributeError):       # the page is gone already
            if self.starts == mine:
                self.on = False
            return

        def why_not(now):                       # he went to another tab, or the page is over: then this is done
            nonlocal ended
            if not u.IsWindow(w.HWND(hwnd)) or u.IsIconic(w.HWND(hwnd)) or other() or gone():
                return "the page is no longer showing"
            if now - begun > LONGEST:
                return "it has been going for twenty minutes"
            at = pages.depth(page.doc)
            if at is None or not (at > 99.5 if sign < 0 else at < .5):
                ended = None
            elif not ended or ended[0] != at:      # the last half percent of a long page can itself take minutes
                ended = at, now
            return "that is the end of the page" if ended and now - ended[1] > 6 else None         # some pages load more when the end comes near
        while self.on and self.starts == mine:
            time.sleep(.012)
            if self.starts != mine or not self.on:
                return
            now = time.perf_counter()
            passed, last = min(now - last, .05), now
            if now - looked > .5 or gone():
                looked, why = now, why_not(now)
                if why and self.starts == mine:
                    self.on = False
                    return self.over(why)
                with contextlib.suppress(pages.comtypes.COMError, AttributeError):              # a window can have come over it meanwhile, or this one was moved
                    spot = place()
            if (u.GetAsyncKeyState(0x11) | u.GetAsyncKeyState(0x10)) & 0x8000:
                continue                        # with ctrl the wheel zooms, with shift it goes sideways; he is pressing one of them
            owed += self.pace * 1.2 * passed            # 120 on the wheel are 100 points on the page
            if owed >= 2:
                if not gone() and pages.turns_at(hwnd, *spot) and self.on and self.starts == mine:          # he may have said stop during either look
                    u.PostMessageW(w.HWND(hwnd), 0x20A, (int(sign * int(owed)) & 0xFFFF) << 16, (spot[1] & 0xFFFF) << 16 | spot[0] & 0xFFFF)
                owed -= int(owed)
