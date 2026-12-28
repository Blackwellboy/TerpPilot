"""Talks to Home Assistant: its documented REST API, developers.home-assistant.io/docs/api/rest, and nothing else.

home.json in the add-on's own data folder says where it is, and which environment variable holds the token:
    {"address": "http://homeassistant.local:8123", "key": "HOME_ASSISTANT_TOKEN"}
"""
import json
import os
import re
import urllib.error
import urllib.request
from urllib.parse import quote, urlsplit

EMPTY = dict(address="", key="HOME_ASSISTANT_TOKEN")
WHERE = "home.json in data/addons-data/home"
# Without https the token goes over the line as it is, so that is only for the user's own network. A bare number is an address in disguise, and can be anywhere.
NEAR = re.compile(r"localhost|127\.\d+\.\d+\.\d+|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(?:1[6-9]|2\d|3[01])\.\d+\.\d+|169\.254\.\d+\.\d+|::1|f[cd][0-9a-f]{2}:.*|fe80:.*|(?!\d+$|0x)[\w-]+|[\w.-]+\.(?:local|lan|home|internal|home\.arpa)", re.I)
# The rooms are not among the states, but a template can list them. Only an administrator's token may do that.
ROOMS = "{% set ns = namespace(all=[]) %}{% for a in areas() %}{% set ns.all = ns.all + [[area_name(a), area_entities(a)]] %}{% endfor %}{{ ns.all | to_json }}"


class Refused(RuntimeError):
    """Home Assistant answered, and the answer was no."""


class Slow(RuntimeError):
    """It has the order, but did not say in time what came of it."""


class Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None                             # the token goes to the address he wrote down and nowhere else


class House:
    def __init__(self, folder):
        self.file, self.wait = folder / "home.json", 10
        self.net = urllib.request.build_opener(urllib.request.ProxyHandler({}), Stay)

    def where(self):
        """The address and the token, or what is missing."""
        try:
            m = json.loads(self.file.read_text("utf-8-sig"))
            address, key = str(m["address"]).strip().rstrip("/"), str(m["key"]).strip()
        except FileNotFoundError:
            self.file.write_text(json.dumps(EMPTY, indent=1), "utf-8")
            address, key = "", ""
        except (OSError, ValueError, KeyError, TypeError):
            raise RuntimeError(f"{WHERE} cannot be read. It needs an address and a key") from None
        if not address:
            raise RuntimeError(f"I do not know your Home Assistant yet. Write its address into {WHERE}")
        try:
            at = urlsplit(address)
            good = at.scheme in ("http", "https") and at.hostname and not (at.username or at.password or at.query or at.fragment) and (at.port or 1)
        except ValueError:
            good = False
        if not good:
            raise RuntimeError(f"the address in {WHERE} has to look like http://homeassistant.local:8123")
        if at.scheme == "http" and not NEAR.fullmatch(at.hostname):
            raise RuntimeError(f"the address in {WHERE} is outside your own network, so it has to start with https")
        if not re.fullmatch(r"[A-Za-z_]\w{0,63}", key):         # not repeated: it may be the token itself
            raise RuntimeError(f"key in {WHERE} has to be the name of an environment variable, never the token itself")
        token = os.environ.get(key, "").strip()
        if not token:
            raise RuntimeError(f"the environment variable {key} with your Home Assistant token is not set. Set it, then start TerpPilot again")
        if not re.fullmatch(r"[\x21-\x7e]+", token):
            raise RuntimeError(f"what is in the environment variable {key} is no token")
        return address, token

    def call(self, path, data=None):
        address, token = self.where()
        ask = urllib.request.Request(address + path, None if data is None else json.dumps(data).encode(), {"Content-Type": "application/json"})
        ask.add_unredirected_header("Authorization", "Bearer " + token)
        try:
            with self.net.open(ask, timeout=self.wait) as r:
                return r.read(30_000_000).decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            code = e.code
            e.close()
        except TimeoutError:
            raise Slow("Home Assistant did not answer in time") from None
        except urllib.error.URLError:           # before anything got there
            raise RuntimeError("Home Assistant cannot be reached. Is it on, and is the address right?") from None
        except Exception:                       # half an answer, or something that is no web server
            raise Slow("Home Assistant's answer broke off") from None
        if code in (401, 403):
            raise Refused("Home Assistant does not take the token, or it may not do that")
        if 300 <= code < 400:
            raise Refused("that address sends me somewhere else, and I do not take your token there. Write down the address it ends at")
        if code >= 500:                         # a device that did not answer, or a proxy that did not wait: the rest may be done
            raise Slow(f"Home Assistant ran into error {code}")
        raise Refused(f"Home Assistant refused that, with error {code}")

    def read(self, path, kind):
        try:
            got = json.loads(self.call(path))
        except ValueError:
            got = None
        if not isinstance(got, kind):
            raise RuntimeError("what answers at that address is not Home Assistant")
        return got

    def states(self):
        return [s for s in self.read("/api/states", list) if isinstance(s, dict) and re.fullmatch(r"[a-z0-9_]+\.[a-z0-9_]+", str(s.get("entity_id"))) and isinstance(s.get("attributes"), dict)]

    def state(self, id):
        return self.read("/api/states/" + quote(id), dict)

    def rooms(self):
        """{what: the room it is in}. Without the right to ask for it nothing, and then only the names count."""
        try:
            return {id: str(room) for room, ids in json.loads(self.call("/api/template", dict(template=ROOMS))) for id in ids}
        except (Refused, Slow, ValueError, TypeError):
            return {}

    def do(self, service, ids, **more):
        domain, _, name = service.partition(".")
        self.call(f"/api/services/{domain}/{name}", dict(more, entity_id=ids))
