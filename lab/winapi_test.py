"""What the hands-free parts say to Windows itself: that no handle is cut to 32 bits, that the structures are as big as Windows wants them, and that the numbers of UI Automation are Microsoft's.

    python lab/winapi_test.py        nothing is seen, pressed or moved: one window for messages alone, and a menu that never opens
"""
from here import LAB, ROOT
import ctypes as c, os, sys
from ctypes import wintypes as w
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import retouch, digits, dwell, formfill, glide, keys, menuing, native, headings, page, pointer, scrolls, windowing          # all of them, because they share native.u and the last to set a type wins
bad = []


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else more, flush=True)
    bad.append(what) if not ok else None


# ---- types -----------------------------------------------------------------
wide = lambda t: t is not None and c.sizeof(t) == c.sizeof(c.c_void_p)
HANDLES = "GetAncestor GetParent GetWindow GetMenu GetSubMenu WindowFromPoint GetForegroundWindow".split()          # they give one back
TAKES = "GetAncestor GetParent GetWindow GetMenu GetSubMenu PostMessageW SendMessageTimeoutW IsWindow IsWindowVisible IsWindowEnabled GetWindowThreadProcessId GetWindowRect GetDpiForWindow GetWindowLongW GetWindowTextW".split()       # they take one first
mouse = glide.Mouse()
for who, u, names in (("shared", native.u, HANDLES), ("dwell", dwell.u, ("WindowFromPoint", "GetAncestor", "GetForegroundWindow")), ("glide", mouse.u, ("WindowFromPoint", "GetAncestor", "GetWindow")), ("windowing", windowing.own, ("FindWindowW", "GetParent")), ("system", windowing.system.u, ("GetForegroundWindow",))):
    for n in names: check(f"{who}: {n} gives a whole handle", wide(getattr(u, n).restype), getattr(u, n).restype)
for n in TAKES: check(f"shared: {n} takes a whole handle", wide((getattr(native.u, n).argtypes or [None])[0]), getattr(native.u, n).argtypes)
check("a message carries whole numbers", all(wide(x) for x in native.u.PostMessageW.argtypes[2:]))
big = c.sizeof(c.c_void_p) == 8
check("INPUT and GUITHREADINFO are as big as Windows wants them", (c.sizeof(dwell.Event), c.sizeof(dwell.Threads)) == ((40, 72) if big else (28, 48)), (c.sizeof(dwell.Event), c.sizeof(dwell.Threads)))

# ---- asked for real, of a window and a menu of our own that nobody sees ------
u, h = c.WinDLL("user32", use_last_error=True), native.u.CreateWindowExW(0, "Static", "unseen", 0, 0, 0, 50, 50, w.HWND(-3), None, None, None)          # -3: a window for messages alone
u.CreatePopupMenu.restype, u.AppendMenuW.argtypes, u.DestroyMenu.argtypes, u.DestroyWindow.argtypes = w.HMENU, [w.HMENU, w.UINT, c.c_size_t, w.LPCWSTR], [w.HMENU], [w.HWND]
menu = u.CreatePopupMenu()
try:
    i, thread = dwell.Threads(size=c.sizeof(dwell.Threads)), dwell.u.GetWindowThreadProcessId(h, None)
    check("Windows takes GUITHREADINFO", bool(h and thread and dwell.u.GetGUIThreadInfo(thread, c.byref(i))), c.get_last_error()); check("and nothing is being carried", dwell.Hand().carries(h) is False)
    name = c.create_unicode_buffer(300); u.AppendMenuW(menu, 0, 7, "&Save as\tCtrl+S"); check("an entry of a menu is read", mouse.u.GetMenuStringW(menu, 0, name, 300, 0x400) == 15 and name.value == "&Save as\tCtrl+S", name.value)
    check("no menu entry far outside the screen", mouse.u.MenuItemFromPoint(None, menu, w.POINT(-30000, -30000)) == -1)
finally: u.DestroyMenu(menu); u.DestroyWindow(h)

# ---- Microsoft's numbers: learn.microsoft.com, "Property / Pattern / Text Attribute Identifiers" -----------------------------
WANT = {"UIA_FontWeightAttributeId": (40007, retouch.WEIGHT["b"]), "UIA_IsItalicAttributeId": (40014, retouch.WEIGHT["i"]), "UIA_UnderlineStyleAttributeId": (40030, retouch.WEIGHT["u"]),
        "UIA_AriaRolePropertyId": (30101, headings.ROLE), "UIA_AriaPropertiesPropertyId": (30102, headings.MARKS), "UIA_LevelPropertyId": (30154, headings.LEVEL), "UIA_LandmarkTypePropertyId": (30157, headings.LAND), "UIA_LocalizedLandmarkTypePropertyId": (30158, headings.LANDED), "UIA_HeadingLevelPropertyId": (30173, headings.HEADING),
        "UIA_IsRequiredForFormPropertyId": (30025, formfill.REQUIRED), "UIA_FullDescriptionPropertyId": (30159, formfill.ERRORS), "UIA_PositionInSetPropertyId": (30152, formfill.POSITION), "UIA_HelpTextPropertyId": (30013, formfill.HELP),
        "UIA_RuntimeIdPropertyId": (30000, page.RUNTIME), "UIA_ScrollVerticallyScrollablePropertyId": (30058, page.SCROLLS), "UIA_IsTextEditPatternAvailablePropertyId": (30149, page.CANTYPE), "UIA_IsTextPatternAvailablePropertyId": (30040, 30040),
        "UIA_ScrollPatternId": (10004, 10004), "UIA_GridPatternId": (10006, 10006), "UIA_SelectionItemPatternId": (10010, 10010), "UIA_TablePatternId": (10012, 10012), "UIA_TextPatternId": (10014, 10014), "UIA_ScrollItemPatternId": (10017, 10017)}
for n, (right, ours) in WANT.items(): check(f"{n} is {right}", ours == right, ours)
told = {n: getattr(page.U, n) for n in WANT if hasattr(page.U, n)}          # this PC's own list. wine has none, and an old Windows not all of them
check("and this Windows says the same", all(WANT[n][0] == x for n, x in told.items()), told)
print(f"      {len(told)} of {len(WANT)} numbers compared with this PC's own list")

print("all good" if not bad else f"{len(bad)} failed: {bad}"); sys.stdout.flush(); os._exit(bool(bad))
