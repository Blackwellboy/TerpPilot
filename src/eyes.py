"""Eyes for windows without readable controls: Windows' own text recognition."""
import asyncio
import math

import tongue


class Eyes:
    """Reads the words in a picture, and points at things that have none."""

    def __init__(self, reader, pointer=None):
        self.reader, self.pointer = reader, pointer

    def words(self, picture):
        return self.reader.words(picture)

    def find(self, target, image):
        """Where the target is in this picture (rows of blue, green, red), or None."""
        if not self.pointer:
            return None
        from PIL import Image
        return self.pointer.point(Image.fromarray(image[:, :, ::-1]), f"Click {target}.")


def upright(lines, angle, x0, y0):
    """At some sizes Windows takes a straight page for one that is tilted a degree or two, and gives the places of the words as if it had turned it straight: 26 pixels beside them. So they are turned back.
    x0, y0: the middle of the picture."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    turn = lambda x, y, w, h: (x0 + c * (x + w / 2 - x0) - s * (y + h / 2 - y0) - w / 2, y0 + s * (x + w / 2 - x0) + c * (y + h / 2 - y0) - h / 2, w, h)
    return [[(t, *turn(*at)) for t, *at in line] for line in lines]


class Reader:
    """Windows' own offline text recognition. Gives lines of words, each as (text, x, y, w, h) in image pixels."""

    def __init__(self):
        code = tongue.code
        self.pool = code, [self.engine(code)]

    @staticmethod
    def engine(code):
        from winrt.windows.media.ocr import OcrEngine
        it = OcrEngine.try_create_from_user_profile_languages()
        # The app chooses a language, not a region or script. Keep Windows'
        # preferred variant (for example zh-Hant) when it already matches.
        def matches(language):
            return language.language_tag.partition("-")[0].lower() == code

        if not it or not matches(it.recognizer_language):
            for language in OcrEngine.available_recognizer_languages:
                if matches(language):
                    try:
                        chosen = OcrEngine.try_create_from_language(language)
                    except (OSError, RuntimeError):
                        continue
                    if chosen:
                        return chosen
        if not it:
            raise RuntimeError("Windows text recognition is not installed")
        return it

    def words(self, picture):
        code = tongue.code
        previous, idle = self.pool
        if previous != code:
            # A read in flight returns its engine to its own list. It cannot
            # put it in the new language's pool when it finishes.
            idle = []
            self.pool = code, idle
        try:
            engine = idle.pop()
        except IndexError:                      # one reads one picture at a time
            engine = self.engine(code)
        try:
            return asyncio.run(self._words(picture, engine))
        finally:
            idle.append(engine)

    async def _words(self, picture, engine):
        from winrt.windows.graphics.imaging import BitmapDecoder
        from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream
        stream = InMemoryRandomAccessStream()
        writer = DataWriter(stream)
        writer.write_bytes(picture)
        await writer.store_async()
        writer.detach_stream()
        stream.seek(0)
        bitmap = await (await BitmapDecoder.create_async(stream)).get_software_bitmap_async()
        read = await engine.recognize_async(bitmap)
        found = [[(word.text, *(getattr(word.bounding_rect, v) for v in ("x", "y", "width", "height"))) for word in line.words] for line in read.lines]
        if read.text_angle:
            found = upright(found, read.text_angle, bitmap.pixel_width / 2, bitmap.pixel_height / 2)
        bitmap.close()
        stream.close()
        return found
