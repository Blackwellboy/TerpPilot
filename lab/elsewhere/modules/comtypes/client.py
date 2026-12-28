"""Asks another program, or Windows itself, for one of its objects."""
import windows
from windows import COMError, needs, note, number


class Words:
    """What to look for, or what to fetch at once: made and handed around, and never asked, as there is no window to look into."""
    def __init__(self, what): self.__dict__["_what"] = what
    def AddProperty(self, *a): pass
    AddPattern = AddProperty
    def Clone(self): x = Words(self._what); x.__dict__.update(self.__dict__); return x
    def __getattr__(self, name):
        if name.startswith("_"): raise AttributeError(name)
        raise needs(f"IUIAutomation: {self._what}.{name}")


class Automation:
    """Windows' accessibility on a PC with no window open. For a window that is not there it gives this mistake."""
    def __getattr__(self, name):
        if name.startswith("_"): raise AttributeError(name)
        if name in ("CreateCacheRequest", "CreatePropertyCondition", "CreatePropertyConditionEx", "CreateAndCondition", "CreateOrCondition", "CreateNotCondition", "CreateTrueCondition", "CreateFalseCondition"): return lambda *a: Words(name)
        if name in ("RawViewCondition", "ControlViewCondition", "ContentViewCondition"): return Words(name)
        raise needs(f"IUIAutomation.{name}")

    def ElementFromHandle(self, hwnd, *_):
        if not number(hwnd): raise needs("IUIAutomation.ElementFromHandle of the desktop")
        note("told", "IUIAutomation.ElementFromHandle"); raise COMError(-2147220991, "An event was unable to invoke any of the subscribers", (None, None, None, 0, None))
    ElementFromHandleBuildCache = ElementFromHandle


def CreateObject(progid, clsctx=None, machine=None, interface=None, dynamic=False, pServerInfo=None):
    if str(progid).lower() == "{e22ad333-b25f-460c-83d0-0581107395c9}": return Automation()
    raise needs(f"comtypes.client.CreateObject {progid}")


GetActiveObject, CoGetObject, GetEvents, PumpEvents = (windows.only("comtypes.client." + x) for x in "GetActiveObject CoGetObject GetEvents PumpEvents".split())


def GetModule(what):
    """Only the one for accessibility, whose names are in comtypes.gen here."""
    if str(what).lower() != "uiautomationcore.dll": raise windows.needs(f"comtypes.client.GetModule {what}")
    from comtypes.gen import UIAutomationClient; return UIAutomationClient
