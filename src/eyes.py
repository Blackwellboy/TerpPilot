"""Eyes for what a window does not say by itself: Windows' own text recognition, and a model that points at things in the picture."""
import asyncio
import base64
import io
import json
import re


class Eyes:
    """One window picture, read as lines of text, plus the pointer for things that have no text."""

    def __init__(self, reader=None, pointer=None):
        self.reader, self.pointer = reader, pointer

    def take(self, png, stretch):
        """The picture as it will be looked at. Gives it back as a file, too."""
        from PIL import Image
        self.image = Image.open(io.BytesIO(png)).convert("RGB")
        self.scale = 1.0
        if stretch > 1.01:          # an app that ignores display scaling is captured small, in the top left corner
            w, h = (round(v / stretch) for v in self.image.size)
            rest = self.image.crop((w + 4, 0, self.image.width, self.image.height))
            if rest.width and all(a == b for a, b in rest.getextrema()):
                self.image, self.scale = self.image.crop((0, 0, w, h)), stretch
                out = io.BytesIO()
                self.image.save(out, "PNG", compress_level=1)
                png = out.getvalue()
        return png

    def look(self, png, stretch):
        png = self.take(png, stretch)
        self.reader = self.reader or Reader()
        return self.reader.lines(png)

    def find(self, target):
        """Where the target is in the last picture, in window pixels, or None."""
        at = self.pointer.point(self.image, target) if self.pointer else None
        return at and (at[0] * self.scale, at[1] * self.scale)

    def harmless(self, at):
        """Is what is there known to do no harm when it is clicked? Not knowing is a no."""
        return bool(self.pointer) and self.pointer.harmless(self.image, (at[0] / self.scale, at[1] / self.scale))

    @staticmethod
    def changed(before, after, box=None):
        """Is anything different after a click? before: two pictures from before it, so that what moves by itself is known. box: only there."""
        from PIL import Image, ImageChops, ImageFilter
        old, last, new = (p if hasattr(p, "convert") else Image.open(io.BytesIO(p)).convert("RGB") for p in (*before, after))
        if last.size != new.size:
            return True
        differs = lambda a, b: ImageChops.difference(a, b).convert("L").point(lambda v: 255 * (v > 24))
        now = differs(last, new)
        if old.size == last.size and (moving := differs(old, last)).getbbox():
            now = ImageChops.subtract(now, moving.filter(ImageFilter.MaxFilter(15)))
        if box:
            now = now.crop(tuple(round(v) for v in box))
        return now.histogram()[255] > 45        # a blinking cursor is less than that

    def fits(self, at, goal):
        return self.pointer.fits(self.image, (at[0] / self.scale, at[1] / self.scale), goal)

    def proves(self, png, at, goal):
        """Does the picture after a click show that what he asked for has happened?"""
        from PIL import Image
        return self.pointer.proves(Image.open(io.BytesIO(png)).convert("RGB"), at, goal)

    def called(self, at):
        return self.pointer.called(self.image, (at[0] / self.scale, at[1] / self.scale))

    def same(self, png, at, size=22):
        """Does a newer picture still show the same thing at that spot?"""
        from PIL import Image, ImageChops, ImageStat
        x, y = at
        box = tuple(round(v) for v in (x - size, y - size, x + size, y + size))
        old = self.image if self.scale == 1 else self.image.resize([round(v * self.scale) for v in self.image.size])
        new = Image.open(io.BytesIO(png)).convert("RGB")
        return max(ImageStat.Stat(ImageChops.difference(old.crop(box), new.crop(box))).mean) < 6


class Pointer:
    """Finds what has no name: a model looks at the picture and says where it is. A model that points is never sure of itself, and says
    a spot for things that are not there. So it is asked about that spot afterwards. Every question is a conversation of its own, and
    the planner's conversation never sees any of them."""

    def __init__(self, model, address, key=None, extra=None, client=None):
        import openai
        self.model, self.lib = model, openai
        self.client = client or openai.OpenAI(base_url=address, api_key=key or "none", max_retries=1, timeout=openai.Timeout(30, connect=5))
        self.more = dict(temperature=0, reasoning_effort="none", extra_body={k: v for k, v in (extra or {}).items() if k != "temperature"})

    def ask(self, image, text, room=60):
        out = io.BytesIO()
        image.save(out, "PNG", compress_level=1)
        picture = "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()
        said = dict(model=self.model, max_tokens=room, messages=[dict(role="user", content=[dict(type="image_url", image_url=dict(url=picture)), dict(type="text", text=text)])])
        try:
            r = self.client.chat.completions.create(**said, **self.more)
        except self.lib.APIStatusError as e:
            if e.status_code not in (400, 422) or "reasoning_effort" not in self.more:
                raise
            del self.more["reasoning_effort"]       # not every server knows that word
            r = self.client.chat.completions.create(**said, **self.more)
        return r.choices[0].message.content or ""

    def spot(self, image, target):
        """One look. Where it says the target is, in pixels of this picture, or None. Words instead of a spot count as no answer, and it is asked once more."""
        for more in ("", " Answer with the JSON only, nothing else."):
            m = re.search(r'"point_2d"\s*:\s*\[\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*\]', self.ask(
                image, "Locate the UI element in the screenshot that matches the description, and output its click point in JSON as\n"
                       '{"point_2d": [x, y]}, with coordinates in 0-1000 relative to the image.' + more + "\nDescription: " + target))
            if m and max(float(m[1]), float(m[2])) <= 1000:
                return float(m[1]) * image.width / 1000, float(m[2]) * image.height / 1000
        return None

    def part(self, image, at, room):
        """The piece of the picture around a spot, moved so that it stays inside: (left, top, piece)."""
        w, h = (min(a, b) for a, b in zip(room, image.size))
        x, y = (round(min(max(0, a - n / 2), whole - n)) for a, n, whole in zip(at, (w, h), image.size))
        return x, y, image.crop((x, y, x + w, y + h))

    def ringed(self, image, at):
        from PIL import ImageDraw
        copy, (x, y) = image.copy(), at
        ImageDraw.Draw(copy).ellipse((x - 18, y - 18, x + 18, y + 18), outline=(255, 0, 0), width=3)
        return copy

    def right(self, image, at, target):
        """Asked apart from the pointing: is it really that? No single way of asking can be trusted, so two of three have to say so.
        The ring is drawn on a copy."""
        says = lambda picture, text, yes: self.ask(picture, text, 8).strip().casefold().startswith(yes)
        first = says(self.ringed(image, at), f"Somebody wants to click this: {target}.\nA: the red circle is on it.\nB: it is somewhere else in the picture.\n"
                                             "C: it is not in the picture at all.\nAnswer with one letter.", "a")
        second = says(image, f"Wanted: {target}.\nA: the picture shows it.\nB: the picture shows only something similar, or nothing like it.\nAnswer with one letter.", "a")
        if first == second:
            return first
        _, _, piece = self.part(image, at, (900, 500))
        return says(piece.resize((piece.width * 2, piece.height * 2), 3), f"Can you see {target} in this picture? Answer Yes or No.", "yes")

    def harmless(self, image, at):
        said = self.ask(self.ringed(image, at), "The red circle marks a button in an app. What would one click on it do?\n"
                        "A: something harmless or easy to take back, such as opening, showing, choosing, playing or marking.\n"
                        "B: it could send, post, delete, remove, buy, pay, submit, sign out, switch off or install something.\nC: hard to tell.\nAnswer with one letter.", 8)
        return said.strip()[:2].upper().rstrip(".:) ") == "A"

    def fits(self, image, at, goal):
        """The planner describes what it is looking for before it has seen it: asked for the settings, it said "the small round button", and that was the switch."""
        said = self.ask(self.ringed(image, at), f"Somebody asked for this: {json.dumps(goal, ensure_ascii=False)}. The red circle marks one thing in the window.\n"
                        "A: clicking it is what was asked for, or a step on the way there.\nB: something else in this window is meant, or clicking it does something that was not asked for.\nAnswer with one letter.", 8)
        return said.strip()[:2].upper().rstrip(".:) ") == "A"

    def proves(self, image, at, goal):
        said = self.ask(self.ringed(image, at), f"Somebody asked for this: {json.dumps(goal, ensure_ascii=False)}. The thing in the red circle was just clicked, and this is how the window looks now.\n"
                        "A: the picture shows that what was asked for has happened.\nB: something else happened.\nC: the picture does not show whether it happened.\nAnswer with one letter.", 8)
        return said.strip()[:2].upper().rstrip(".:) ") == "A"

    def called(self, image, at):
        """What is there, in a few words, for the question he is asked."""
        return " ".join(self.ask(self.ringed(image, at), "What is the thing in the red circle? Answer in at most six words, without a sentence.", 24).split()).strip(" .\"'")[:60]

    def point(self, image, target):
        """Where to click, or None when it is not there."""
        at = self.spot(image, target)
        return at if at and self.right(image, at, target) else None


class Reader:
    """Windows' own offline text recognition. Returns lines as (text, x, y, w, h) in image pixels."""

    def __init__(self):
        from winrt.windows.media.ocr import OcrEngine
        self.engine = OcrEngine.try_create_from_user_profile_languages()
        if not self.engine:
            raise RuntimeError("Windows text recognition is not installed")

    def lines(self, png):
        return asyncio.run(self._lines(png))

    async def _lines(self, png):
        from winrt.windows.graphics.imaging import BitmapDecoder
        from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream
        stream = InMemoryRandomAccessStream()
        writer = DataWriter(stream)
        writer.write_bytes(png)
        await writer.store_async()
        writer.detach_stream()
        stream.seek(0)
        bitmap = await (await BitmapDecoder.create_async(stream)).get_software_bitmap_async()
        found = []
        for line in (await self.engine.recognize_async(bitmap)).lines:
            r = [word.bounding_rect for word in line.words]
            x, y = min(a.x for a in r), min(a.y for a in r)
            found.append((line.text, x, y, max(a.x + a.width for a in r) - x, max(a.y + a.height for a in r) - y))
        bitmap.close()
        stream.close()
        return found
