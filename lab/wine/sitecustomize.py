import ctypes
_old = ctypes.CDLL.__getattr__
class _None:          # a function this wine lacks: does nothing and says 0
    argtypes = restype = errcheck = None
    def __init__(self, n): self.__name__ = n
    def __call__(self, *a): return 0
def _get(self, name):
    try: return _old(self, name)
    except AttributeError:
        if name.startswith("__") or not str(self._name).lower().replace(".dll", "").endswith(("user32", "dwmapi", "kernel32", "userenv", "shell32")): raise
        f = _None(name); setattr(self, name, f); return f
ctypes.CDLL.__getattr__ = _get
