"""Looks up a book at openlibrary.org. An add-on that asks a site: change it into yours."""
import re

ASK = "https://openlibrary.org/search.json"


def clean(text, most=80):
    """Words from outside, made fit to stand in a sentence of ours: one line, not long."""
    text = " ".join("".join(c if c.isprintable() else " " for c in str(text)).split())
    return text if len(text) <= most else text[:most].rsplit(" ", 1)[0] + "..."


class Addon:
    DO, WHOLE = {"site"}, True                  # WHOLE: quick gets the words as they were said, and a title keeps its capitals
    PROMPT = """
    You can look up who wrote a book and when it first came out:
    {"do":"site","title":"Dune"}      what was found is told to the user by itself. Only the title goes out: write nothing else into it.
    """

    def __init__(self, host):
        self.host = host

    def serve(self, step, window):
        title = step.get("title")
        if not isinstance(title, str) or not title.strip() or len(title) > 120:
            raise RuntimeError("I did not get the title of the book")
        # What the user said goes into query and never into the address. When the site does not answer, fetch raises an error in words for the user.
        found = self.host.fetch(ASK, query=dict(title=title.strip(), limit=1, fields="title,author_name,first_publish_year")).json()
        try:
            book = found["docs"][0] if found["docs"] else None
            if book is None:
                return f"Open Library knows no book called {clean(title)}."
            name, by, year = clean(book["title"]), [clean(x, 40) for x in book.get("author_name") or []][:3], book.get("first_publish_year")
        except (KeyError, TypeError, IndexError, AttributeError):       # an answer in a shape that nobody expected
            raise RuntimeError("Open Library gave an answer that I cannot read")
        # Say what was found and where, not only the answer: it can be another book than the user meant
        return f"Open Library has {name}" + (f" by {' and '.join(by)}" if by else ", without an author") + (f", first out in {year}." if type(year) is int else ".")

    def quick(self, text, window):
        m = re.fullmatch(r"(?i)look up the book (\S.{0,80}?)[.?!]?", text)
        return dict(do="site", title=m[1], more=True) if m else None        # more: the title may still go on

    def way_back(self, step):
        """It only looks something up, so "undo that" is about what was done before it. One that changes something: see kit/kinds/keeps."""
        return {}

    def told(self, step):
        return "Looked up a book"
