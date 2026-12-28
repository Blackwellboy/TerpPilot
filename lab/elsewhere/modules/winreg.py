"""A registry with nothing in it. It is this program's own: another one that it starts has another."""
import threading
import windows

HKEY_CLASSES_ROOT, HKEY_CURRENT_USER, HKEY_LOCAL_MACHINE, HKEY_USERS, HKEY_PERFORMANCE_DATA, HKEY_CURRENT_CONFIG = (0x80000000 + n for n in range(6))
REG_NONE, REG_SZ, REG_EXPAND_SZ, REG_BINARY, REG_DWORD, REG_DWORD_BIG_ENDIAN, REG_LINK, REG_MULTI_SZ, REG_RESOURCE_LIST, REG_FULL_RESOURCE_DESCRIPTOR, REG_RESOURCE_REQUIREMENTS_LIST, REG_QWORD = range(12)
KEY_QUERY_VALUE, KEY_SET_VALUE, KEY_CREATE_SUB_KEY, KEY_ENUMERATE_SUB_KEYS, KEY_NOTIFY, KEY_CREATE_LINK, KEY_WOW64_64KEY, KEY_WOW64_32KEY = 1, 2, 4, 8, 16, 32, 0x100, 0x200
KEY_READ = KEY_EXECUTE = 0x20019; KEY_WRITE, KEY_ALL_ACCESS, error, LOCK, NAMES = 0x20006, 0xF003F, OSError, threading.RLock(), {0x80000000: "HKCR", 0x80000001: "HKCU", 0x80000002: "HKLM", 0x80000003: "HKU", 0x80000005: "HKCC"}


class Node:
    def __init__(self, name, shared=False): self.name, self.shared, self.keys, self.values = name, shared, {}, {}          # both by their names in small letters: Windows does not tell them apart


ROOTS = {n: Node(x, x != "HKCU") for n, x in NAMES.items()}          # shared: the whole PC's, and not only his


class HKEYType:
    def __init__(self, node, access): self.node, self.access = node, access
    def __enter__(self): return self
    def __exit__(self, *_): self.Close()
    def __bool__(self): return self.node is not None
    def Close(self): self.node = None
    def Detach(self): raise windows.needs("a handle of the registry")
    __int__ = Detach


def missing(): e = FileNotFoundError(2, "The system cannot find the file specified"); e.winerror = 2; return e


def refused(): e = PermissionError(13, "Access is denied"); e.winerror = 5; return e


def node(key, need=0):
    if isinstance(key, HKEYType):
        if key.node is None: e = OSError(22, "The handle is invalid"); e.winerror = 6; raise e
        if need and not key.access & need: raise refused()
        return key.node
    if key in ROOTS: return ROOTS[key]
    raise TypeError("The object is not a PyHKEY object")


def walk(key, sub, make=False):
    at = node(key)
    for x in filter(None, (sub or "").split("\\")):
        if x.lower() not in at.keys:
            if not make: windows.note("told", "winreg: a key that is not there"); raise missing()
            if at.shared: raise windows.needs("winreg: writing for the whole PC, which takes an administrator")
            at.keys[x.lower()] = Node(x)
        at = at.keys[x.lower()]
    return at


def OpenKey(key, sub_key, reserved=0, access=KEY_READ):
    with LOCK: return HKEYType(walk(key, sub_key), access)


def CreateKeyEx(key, sub_key, reserved=0, access=KEY_WRITE):
    with LOCK: return HKEYType(walk(key, sub_key, True), access)


def CreateKey(key, sub_key): return CreateKeyEx(key, sub_key, 0, KEY_ALL_ACCESS)


def CloseKey(key):
    if isinstance(key, HKEYType): key.Close()


def DeleteKey(key, sub_key):
    with LOCK:
        way, _, name = sub_key.strip("\\").rpartition("\\"); at = walk(key, way)
        if name.lower() not in at.keys: raise missing()
        if at.keys[name.lower()].keys: raise refused()          # one with others under it stays
        del at.keys[name.lower()]


def DeleteKeyEx(key, sub_key, access=KEY_WOW64_64KEY, reserved=0): DeleteKey(key, sub_key)


KINDS = {REG_SZ: str, REG_EXPAND_SZ: str, REG_DWORD: int, REG_QWORD: int, REG_BINARY: (bytes, bytearray), REG_MULTI_SZ: list}


def SetValueEx(key, value_name, reserved, type, value):
    with LOCK:
        if type not in KINDS: raise windows.needs(f"winreg: a value of kind {type}")
        if value is not None and not isinstance(value, KINDS[type]): raise ValueError("Could not convert the data to the specified type.") if type != REG_BINARY else TypeError("Objects of type '%s' can not be used as binary registry values" % value.__class__.__name__)
        if type in (REG_DWORD, REG_QWORD) and value is not None and not 0 <= value < 1 << (32 if type == REG_DWORD else 64): raise OverflowError("int too big to convert")
        empty = {REG_SZ: "", REG_EXPAND_SZ: "", REG_DWORD: 0, REG_QWORD: 0, REG_BINARY: None, REG_MULTI_SZ: []}
        node(key, KEY_SET_VALUE).values[(value_name or "").lower()] = value_name or "", (empty[type] if value is None else bytes(value) or None if type == REG_BINARY else value), type


def SetValue(key, sub_key, type, value):
    if type != REG_SZ: raise TypeError("type must be winreg.REG_SZ")
    with CreateKey(key, sub_key) as k: SetValueEx(k, "", 0, type, value)


def QueryValueEx(key, value_name):
    with LOCK:
        got = node(key, KEY_QUERY_VALUE).values.get((value_name or "").lower())
        if got is None: windows.note("told", "winreg: a value that is not there"); raise missing()
        return got[1:]


def QueryValue(key, sub_key):
    with OpenKey(key, sub_key) as k: return QueryValueEx(k, "")[0]


def DeleteValue(key, value):
    with LOCK:
        if node(key, KEY_SET_VALUE).values.pop((value or "").lower(), None) is None: raise missing()


def no_more(): e = OSError(22, "No more data is available"); e.winerror = 259; return e


def EnumKey(key, index):
    with LOCK:
        rows = sorted(node(key, KEY_ENUMERATE_SUB_KEYS).keys.items())
        if index >= len(rows): raise no_more()
        return rows[index][1].name


def EnumValue(key, index):
    with LOCK:
        rows = list(node(key, KEY_QUERY_VALUE).values.values())
        if index >= len(rows): raise no_more()
        return rows[index]


def QueryInfoKey(key):
    with LOCK: at = node(key, KEY_QUERY_VALUE); return len(at.keys), len(at.values), 0


ConnectRegistry, LoadKey, SaveKey, FlushKey, ExpandEnvironmentStrings, DisableReflectionKey = (windows.only("winreg." + x) for x in "ConnectRegistry LoadKey SaveKey FlushKey ExpandEnvironmentStrings DisableReflectionKey".split())
