"""What time it is in other places. Windows knows it, through its own icu.dll: Python alone does not, on Windows.

Places whose clocks were changed by a new law lately are left out (Cairo, Mexico City, Vancouver): a PC without the newest updates has them wrong.
"""
import ctypes as c
import threading
import time
from datetime import datetime, timedelta

PLACES = {name: zone for zone, names in {
    "Asia/Tokyo": "tokyo|japan|osaka|kyoto", "Asia/Seoul": "seoul|south korea|korea", "Asia/Shanghai": "shanghai|beijing|china|shenzhen", "Asia/Hong_Kong": "hong kong",
    "Asia/Taipei": "taipei|taiwan", "Asia/Singapore": "singapore", "Asia/Manila": "manila|the philippines", "Asia/Bangkok": "bangkok|thailand", "Asia/Jakarta": "jakarta",
    "Asia/Kolkata": "india|mumbai|delhi|new delhi|bangalore|kolkata", "Asia/Dubai": "dubai|abu dhabi", "Europe/Istanbul": "istanbul|turkey", "Europe/London": "london|england|the uk|edinburgh|manchester",
    "Europe/Dublin": "dublin|ireland", "Europe/Lisbon": "lisbon", "Europe/Paris": "paris|france", "Europe/Berlin": "berlin|germany|munich|hamburg|frankfurt", "Europe/Madrid": "madrid|barcelona",
    "Europe/Rome": "rome|italy|milan", "Europe/Amsterdam": "amsterdam|the netherlands", "Europe/Brussels": "brussels|belgium", "Europe/Vienna": "vienna|austria", "Europe/Zurich": "zurich|switzerland|geneva",
    "Europe/Stockholm": "stockholm|sweden", "Europe/Oslo": "oslo|norway", "Europe/Copenhagen": "copenhagen|denmark", "Europe/Helsinki": "helsinki|finland", "Europe/Warsaw": "warsaw|poland",
    "Europe/Prague": "prague", "Europe/Athens": "athens|greece", "America/New_York": "new york|new york city|nyc|boston|miami|atlanta|washington dc|philadelphia|eastern",
    "America/Chicago": "chicago|dallas|houston|austin|central", "America/Denver": "denver|colorado|mountain", "America/Phoenix": "phoenix|arizona",
    "America/Los_Angeles": "los angeles|la|san francisco|seattle|california|las vegas|pacific", "Pacific/Honolulu": "hawaii|honolulu", "America/Toronto": "toronto|montreal",
    "America/Sao_Paulo": "sao paulo|rio|rio de janeiro", "America/Argentina/Buenos_Aires": "buenos aires|argentina", "Australia/Sydney": "sydney|melbourne", "Australia/Brisbane": "brisbane",
    "Australia/Perth": "perth", "Pacific/Auckland": "auckland|new zealand|wellington", "Africa/Johannesburg": "johannesburg|cape town|south africa", "Africa/Lagos": "lagos|nigeria",
    "Africa/Nairobi": "nairobi|kenya", "UTC": "utc|gmt"}.items() for name in names.split("|")}
ZONES = {"eastern", "central", "mountain", "pacific", "utc", "gmt"}       # said as "eastern time", never "in eastern"
SHORT = dict(nyc="New York", la="Los Angeles", utc="UTC", gmt="GMT", rio="Rio")
DAY, EPOCH = 86400, datetime(1970, 1, 1)
lock, dll = threading.Lock(), None


def called(place):
    name = SHORT.get(place) or " ".join(w if w in ("the", "de") else "UK" if w == "uk" else "DC" if w == "dc" else w.capitalize() for w in place.split())
    return name + " time" if place in ZONES - {"utc", "gmt"} else name


def ahead(zone, at):
    """How many seconds the clocks there are ahead of UTC at that moment."""
    global dll
    if zone == "UTC":
        return 0
    try:
        with lock:
            dll = dll or c.WinDLL("icu.dll")
            dll.ucal_open.restype, dll.ucal_close.argtypes, dll.ucal_close.restype = c.c_void_p, [c.c_void_p], None
            dll.ucal_setMillis.argtypes, dll.ucal_get.argtypes = [c.c_void_p, c.c_double, c.c_void_p], [c.c_void_p, c.c_int, c.c_void_p]
            wrong, real, out, name = c.c_int(0), c.c_byte(0), c.create_string_buffer(256), c.create_string_buffer((zone + "\0").encode("utf-16-le"))
            dll.ucal_getCanonicalTimeZoneID(name, -1, out, 128, c.byref(real), c.byref(wrong))
            if wrong.value > 0 or not real.value:           # it would go on with London's winter time, and say nothing
                raise OSError(zone)
            wrong.value = 0
            its = dll.ucal_open(name, -1, b"en", 0, c.byref(wrong))
            if wrong.value > 0 or not its:
                raise OSError(zone)
            try:
                dll.ucal_setMillis(its, 1000.0 * at, c.byref(wrong))
                off = dll.ucal_get(its, 15, c.byref(wrong)) + dll.ucal_get(its, 16, c.byref(wrong))         # the zone, and its summer time
            finally:
                dll.ucal_close(its)
            if wrong.value > 0:
                raise OSError(zone)
            return off // 1000
    except (OSError, AttributeError):
        raise RuntimeError("Windows does not tell me what time it is there")


def here(zone, at):
    return time.localtime(at).tm_gmtoff


def now():
    return time.time()


def wall(off, zone, at):
    return EPOCH + timedelta(seconds=int(at) + off(zone, at))


def said(t, full=False):
    return f"{t.hour}:{t.minute:02}" if full else t.strftime("%I:%M %p").lstrip("0").replace(":00", "")


def current(place):
    at = now()
    there, mine = wall(ahead, PLACES[place], at), wall(here, "", at)
    return f"It is {there.strftime('%I:%M %p').lstrip('0')} in {called(place)}" + (f", on {there:%A}" if there.date() != mine.date() else "") + "."


def turned(place, hour, minute, full, home):
    """That time of today there, on the clock here. home: the other way round."""
    zone, (a, b) = PLACES[place], (here, ahead) if home else (ahead, here)
    t = wall(a, zone, now()).replace(hour=hour, minute=minute, second=0)
    flat = (t - EPOCH) // timedelta(seconds=1)
    at = flat - a(zone, flat - a(zone, flat))
    if wall(a, zone, at) != t:
        raise RuntimeError("that time does not exist there today, because the clocks change")
    out = wall(b, zone, at)
    day = {0: "", 1: " the next day", -1: " the day before"}[(out.date() - t.date()).days]
    there = called(place) if place in ZONES else "in " + called(place)
    return f"{said(t, full)} {'here' if home else there} is {said(out, full)} {there if home else 'here'}{day}."
