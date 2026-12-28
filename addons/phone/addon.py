"""Sends a note or a link to the user's own phone through ntfy (https://docs.ntfy.sh/publish/#publish-as-json). It only sends, and never looks into the topic."""
import json
import re

from .guard import secret

LONG = 1000                     # letters. ntfy takes 4096 bytes and turns more into a file, and the card has to show all of it
ROOM = 8000                     # bytes of all that is sent: ntfy reads 8192, and a letter from elsewhere takes up to 12
LINK = re.compile(r"(?i)https?://(?:\[[0-9a-f:.]+\]|[^\s/?#:@\\\"<>]+)(?::\d{1,5})?(?:[/?#][^\s\\\"<>]*)?")
# "Text myself buy milk". Not when it points at something, says when, or may be meant for an app: the planner reads those
SELF = re.compile(r"(?i)(?:please )?text myself[:,]? (?!(?:this|that|these|those|it|the|my|a|an|what|when|where|how|if|in|at|on|to|about|via|with|every|later|tomorrow|tonight|again|something|everything)\b)([^\n]+)")
ELSE = re.compile(r"(?i)\b(?:and|then|also|on|via|using|through|from|whatsapp|telegram|signal|e-?mail|sms|please)\b")


class Addon:
    DO, WHOLE = {"phone"}, True         # WHOLE: "2.5 kg" and an address keep their marks
    PROMPT = """
    You can send a note or a link to the user's own phone, only when they ask for it:
    {"do":"phone","text":"buy milk"}                          a note, in their words
    {"do":"phone","link":"https://example.com/page"}          "send this address to my phone": the whole address of the page as you see it. Never guess one; if you cannot see it, ask
    Both together is fine. TerpPilot asks the user and shows all of it. The user is told by itself: end with done and no expect.
    It is not for other people, for a later time, or for files and pictures, and it cannot read what is on the phone. Never put a password, a code or a card number in it.
    """

    def __init__(self, host):
        self.host = host

    def where(self):
        """(address, topic), or what the user still has to do."""
        o = self.host.options
        topic = o["topic"].strip()
        if not topic:
            raise RuntimeError("Your phone is not set up yet. Set topic under [options.phone] in data/setup.toml to the name of your ntfy topic. The add-on's addon.toml says how to make one")
        if re.match(r"tk_\w{20}", topic):               # not repeated: it is a key
            raise RuntimeError("What is set as topic looks like an access token. That belongs in the Windows variable NTFY_TOKEN, and topic is the name of your topic")
        if not re.fullmatch(r"[-_A-Za-z0-9]{1,64}", topic):
            raise RuntimeError("The name of an ntfy topic has only letters, digits, - and _ in it, 64 at most. Correct topic under [options.phone] in data/setup.toml")
        if not o["only_me"]:
            raise RuntimeError("In an open ntfy topic, whoever knows its name reads everything. Let only your own account read it, then set only_me = true under [options.phone] in data/setup.toml")
        return ("own:/" if o["server"] == "own" else "https://ntfy.sh/"), topic

    def note(self, step):
        """What is to be sent, looked at: (text, link)."""
        text, link = step.get("text") or "", step.get("link") or ""
        if not isinstance(text, str) or not isinstance(link, str):
            raise RuntimeError("I can only send a text or a link")
        text, link = text.strip(), link.strip()
        if not text and not link:
            raise RuntimeError("Say what I should send to your phone")
        if link and not LINK.fullmatch(link) and "@" not in link:
            raise RuntimeError("I need the whole address of the page, beginning with https://")
        text = "\n".join(filter(None, [text, link if link not in text else ""]))
        if why := secret(text):
            raise RuntimeError(why)
        if link and not LINK.fullmatch(link):
            raise RuntimeError("I need the whole address of the page, beginning with https://")
        if len(text) > LONG:
            raise RuntimeError(f"That is {len(text)} letters, and {LONG} are the most I send to your phone. Nothing was sent")
        return text, link

    def serve(self, step, window):
        text, link = self.note(step)
        at, topic = self.where()
        send = dict(topic=topic, message=text, **(dict(click=link) if link else {}))       # click: what a tap on it opens
        if len(json.dumps(send)) > ROOM:
            raise RuntimeError("That is too long for ntfy. Nothing was sent")
        try:
            got = self.host.fetch(at, send=send)         # asks the user, with all of it on the card
        except RuntimeError as e:
            status = getattr(e, "status", 0)
            if status in (401, 403):
                raise RuntimeError(f"ntfy did not let me in ({status}), so nothing was sent. Look whether your access token is right and may write to your topic")
            if status == 429:
                raise RuntimeError("ntfy says that was too much for now (429), so nothing was sent. Try again later")
            if 400 <= status < 500:
                raise RuntimeError(f"ntfy did not accept it ({status}), so nothing was sent")
            if status >= 500:
                raise RuntimeError(f"ntfy has a problem of its own ({status}), so I do not know whether it was sent. Look at your phone before you send it again")
            raise                                       # a no, no connection, no key: said by TerpPilot
        try:
            back = got.json()
        except RuntimeError:
            back = None
        # ntfy gives back the message with its number. Anything else is no proof, whatever the status says
        if not (isinstance(back, dict) and back.get("event") == "message" and back.get("topic") == topic and back.get("message") == text
                and isinstance(back.get("id"), str) and re.fullmatch(r"[-_A-Za-z0-9]{1,64}", back["id"])):
            raise RuntimeError("The answer was not what ntfy says when it took a message, so I do not know whether it was sent. Look at your phone before you send it again")
        return "Sent. ntfy has taken it. I did not check whether it arrived on your phone."

    def quick(self, text, window):
        m = SELF.fullmatch(text.strip())
        if not m or ELSE.search(m[1]):
            return None
        said = re.sub(r"(?<=\w)[.!]$", "", m[1].strip())
        return dict(do="phone", text=said, more=True) if re.search(r"\w", said) else None     # more: a note has no clear end

    def told(self, step):               # without the text, and it does not say "sent": it may have been a no
        return "A link for your phone" if step.get("link") else "A note for your phone"
