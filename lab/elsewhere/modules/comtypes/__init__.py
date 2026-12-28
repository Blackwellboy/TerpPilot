"""Enough of comtypes to say what an interface looks like. Whoever wants something from one needs Windows."""
import ctypes as c
import windows
from windows import COMError, HRESULT          # noqa: F401  taken from here

COINIT_MULTITHREADED, COINIT_APARTMENTTHREADED, CLSCTX_INPROC_SERVER, CLSCTX_LOCAL_SERVER, CLSCTX_ALL = 0, 2, 1, 4, 23


class GUID(c.Structure):
    _fields_ = [("Data1", c.c_uint32), ("Data2", c.c_uint16), ("Data3", c.c_uint16), ("Data4", c.c_uint8 * 8)]

    def __init__(self, name=None):
        import uuid
        if name is not None: c.memmove(c.byref(self), uuid.UUID(str(name)).bytes_le, 16)

    def __str__(self): import uuid; return "{" + str(uuid.UUID(bytes_le=bytes(self))).upper() + "}"
    def __repr__(self): return f'GUID("{self}")'
    def __eq__(self, other): return isinstance(other, GUID) and bytes(self) == bytes(other)
    def __hash__(self): return hash(bytes(self))


class IUnknown(c.c_void_p):
    _type_, _iid_, _methods_ = "P", GUID("{00000000-0000-0000-C000-000000000046}"), []

    def __getattr__(self, name):
        if name.startswith("_"): raise AttributeError(name)
        raise windows.needs(f"{type(self).__name__}.{name}")


class IDispatch(IUnknown): _iid_ = GUID("{00020400-0000-0000-C000-000000000046}")


class COMObject:
    _com_interfaces_ = []
    def QueryInterface(self, *a, **k): raise windows.needs(f"{type(self).__name__}, given to Windows")


def COMMETHOD(flags, back, name, *args): return flags, back, name, args


STDMETHOD = COMMETHOD
CoInitialize, CoInitializeEx, CoUninitialize = windows.fails(None), windows.fails(None), windows.fails(None)
CoCreateInstance, CoGetObject, CoCreateInstanceEx = windows.only("comtypes.CoCreateInstance"), windows.only("comtypes.CoGetObject"), windows.only("comtypes.CoCreateInstanceEx")


def cast(x, kind): raise windows.needs("comtypes.cast")
