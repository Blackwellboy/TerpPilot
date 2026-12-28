"""Nothing is really sent: host.web plays ntfy."""
import sys
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

SET = dict(topic="my-topic", only_me=True)
AT = "POST https://ntfy.sh/"


def new(**options):
    a, host = load(__file__, **(SET | options))
    host.shown_cards = []
    ask = host.approve
    host.approve = lambda what, item="", who="": host.shown_cards.append((what, item)) or ask(what, item, who)
    host.yes = True
    return a, host


def took(text, topic="my-topic", **more):
    return dict(id="xE73Iyuabi", time=1673542291, event="message", topic=topic, message=text) | more


def go(a, **step):
    return a.serve(dict(do="phone", **step), None)


def fails(part, a, **step):
    try:
        said = go(a, **step)
    except RuntimeError as e:
        assert part in str(e), f"{step}: {e}"
        assert "mistake in it" not in str(e), e
        return str(e)
    raise SystemExit(f"{step} should have failed with {part!r}, and said: {said}")


# ---- it works, and says no more than it knows
a, host = new()
host.web[AT] = took("buy milk")
said = go(a, text=" buy milk ")
assert said == "Sent. ntfy has taken it. I did not check whether it arrived on your phone.", said
assert host.fetched == [dict(how="POST", url="https://ntfy.sh/", send=dict(topic="my-topic", message="buy milk"))], host.fetched
assert len(host.shown_cards) == 1 and host.shown_cards[0][0] == "Send this to ntfy.sh" and '"buy milk"' in host.shown_cards[0][1], host.shown_cards
url = "https://example.com/a?b=1&c=caf%C3%A9#d"
host.web[AT] = took(url)
assert go(a, link=url).startswith("Sent.") and host.fetched[-1]["send"] == dict(topic="my-topic", message=url, click=url)
host.web[AT] = took(f"read this\n{url}")
assert go(a, text="read this", link=url).startswith("Sent.") and url in host.shown_cards[-1][1]
long = "Grüße 🥛 " * 125
host.web[AT] = took(long.strip())
assert go(a, text=long).startswith("Sent.") and long.strip() in host.shown_cards[-1][1], "the card has to show all of it"
assert not host.logged and not host.aloud and not host.shown and not host.known, "nothing of it goes anywhere else"

# ---- a no
host.yes, n = False, len(host.fetched)
fails("Nothing was sent", a, text="buy milk")
assert len(host.fetched) == n, "it was sent after a no"
assert len(host.shown_cards) == 5, "it asked again after a no"
host.yes = True

# ---- ntfy says no, or nothing that proves it
for status, part in {429: "too much for now (429), so nothing was sent", 401: "did not let me in", 403: "did not let me in", 400: "did not accept it (400)", 413: "did not accept it (413)", 500: "do not know whether it was sent", 503: "do not know whether"}.items():
    host.web[AT] = status
    fails(part, a, text="buy milk")
host.web[AT] = RuntimeError("ntfy.sh did not answer in time. It is not known whether it took what was sent")
fails("not known whether", a, text="buy milk")
good = took("buy milk")
for odd in [{}, [], [good], "", "ok", "<html>Sign in to the hotel wifi</html>", "null", "7", '{"id": "x', {k: v for k, v in good.items() if k != "id"}, good | dict(id=""), good | dict(id=7), good | dict(id=None), good | dict(id="a b"),
            good | dict(event="open"), good | dict(topic="other"), good | dict(message="buy"), good | dict(message="You received a file: attachment.txt", attachment={}), dict(success=True), dict(code=42901, http=429, error="limit reached")]:
    host.web[AT] = odd
    fails("do not know whether it was sent", a, text="buy milk")

# ---- what is never sent, and not even asked about
host.web.clear()
n = len(host.shown_cards)
CODE, CARD, WORD, LINK = "one-time code", "card number", "password or a key", "link has a password or a key"
for text, why in {
    "482913": CODE, "482 913": CODE, "G-482913": CODE, "Your code is 482913": CODE, "482913 is your verification code": CODE, "the pin is 4821": CODE, "the code is four eight two nine one three": CODE, "otp: 482913": CODE,
    "４８２９１３": CODE, "482\u200d913": CODE, "4111 1111 1111 1111": CARD, "my card is 4111-1111-1111-1111 until 12/30": CARD, "4111111111111111": CARD, "378282246310005": CARD,
    "the wifi password is hunter2": WORD, "the wifi password's swordfish": WORD, "the wifi password\u2019s swordfish": WORD, "das Passwort ist Sommer": WORD, "le mot de passe est soleil": WORD, "password: swordfish": WORD, "Password for the wifi at home is swordfish": WORD, "log in with password hunter2": WORD, "Kennwort: Sommer": WORD, "Tr0ub4dor&3": WORD, "wifi Tr0ub4dor&3 upstairs": WORD,
    "ghp_" + "a1" * 12: WORD, "tk_" + "a1" * 14: WORD, "https://me:pw@example.com/": LINK, "look https://example.com/reset?token=abc": LINK, "https://example.com/j/1?pwd=abc": LINK}.items():
    said = fails(why, a, text=text)
    assert text not in said and "\n" not in said and said.count(".") == 0, said
for url in ("https://me:pw@example.com/", "https://example.com/reset?x=1&token=abc"):
    fails(LINK, a, link=url)
fails(CODE, a, text="482913", link="https://example.com/")
for url in ("example.com", "javascript:alert(1)", "file:///C:/x", "https://", "https://exa mple.com/", "https://example.com/a b", "https://example.com/\nhttps://evil.example/", "this page"):
    fails("beginning with https://", a, link=url)
fails("1001 letters", a, text="a" * 1001)
fails("too long for ntfy", a, text="🥛" * 900)
for odd in ({}, dict(text=""), dict(text="  \n "), dict(text=None)):
    fails("Say what", a, **odd)
for odd in (dict(text=5), dict(text=["buy milk"]), dict(link={"a": 1})):
    fails("only send a text", a, **odd)
assert len(host.shown_cards) == n and not host.web, "it asked about something it never sends"

# ---- and what only sounds like it goes through
for text in ("Change my wifi password", "the password is in the drawer", "the password's in the drawer", "buy 2.5 kg flour, 12 eggs", "error code 404 on the printer", "zip code 10115", "call 030 1234567", "gate B12, boarding 9:40", "write to Sam.Lee12@example.com",
             "order 4111111111111112 came", "code review on Monday", "pay rent 1250 by the 3rd", "https://example.com/item/4111111111111111"):
    host.web[AT] = took(text)
    assert go(a, text=text).startswith("Sent."), text

host.web[AT] = took("buy \u202eklim")
assert go(a, text="buy \u202eklim").startswith("Sent.") and "\\u202e" in host.shown_cards[-1][1] and "\u202e" not in host.shown_cards[-1][1], "a letter that turns the text round has to be seen on the card"

# ---- not set up: said before anything is asked
for options, part in ((dict(topic=""), "not set up yet"), (dict(topic="my topic"), "only letters, digits"), (dict(topic="x" * 65), "only letters, digits"), (dict(topic="a/b"), "only letters, digits"),
                      (dict(topic="tk_" + "a1" * 14), "looks like an access token"), (dict(only_me=False), "whoever knows its name")):
    b, other = new(**options)
    said = fails(part, b, text="buy milk")
    assert not other.shown_cards and not other.fetched and "a1a1" not in said
a2, own = new(server="own")
own.web["POST own:/"] = took("buy milk")
assert go(a2, text="buy milk").startswith("Sent.") and own.fetched[0]["url"] == "own:/"

# ---- quick
assert a.quick("text myself buy milk", None) == dict(do="phone", text="buy milk", more=True)
assert a.quick("Text myself, call mum", None)["text"] == "call mum"
assert a.quick("Text myself buy 2.5 kg flour.", None)["text"] == "buy 2.5 kg flour"
for text in ("text sam buy milk", "text myself", "text myself this address", "text myself the shopping list", "text myself at nine to call Sam", "text myself buy milk and open YouTube", "text myself buy milk on whatsapp", "send this address to my phone",
             "send it to my phone", "open phone link", "call my phone", "find my phone", "write text myself", "the text myself wrote it", "text myself ...", "read my phone's notifications", "don't text myself buy milk", "text myself tomorrow"):
    assert a.quick(text, None) is None, f"it took: {text}"
assert "milk" not in a.told(dict(do="phone", text="buy milk")) and "ent" not in a.told(dict(do="phone", text="x"))
print("ok")
