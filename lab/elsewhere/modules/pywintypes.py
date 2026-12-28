"""The two mistakes that pywin32 raises, so they can be caught."""
import uuid
import windows


class error(Exception):
    def __init__(self, winerror=0, funcname="", strerror=""): super().__init__(winerror, funcname, strerror); self.winerror, self.funcname, self.strerror = winerror, funcname, strerror


class com_error(Exception):
    def __init__(self, hresult=0, strerror="", excepinfo=None, argerror=None): super().__init__(hresult, strerror, excepinfo, argerror); self.hresult, self.strerror, self.excepinfo, self.argerror = hresult, strerror, excepinfo, argerror


class IID(str):
    """The name of a kind of thing, written as Windows writes it."""
    def __new__(cls, name): return super().__new__(cls, "{" + str(uuid.UUID(str(name))).upper() + "}")
    def __repr__(self): return f"IID('{self}')"


Time = windows.only("pywintypes.Time")
