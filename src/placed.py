"""What kind of place the marked text stands in, said to the model in sentences of our own. No word from the page, the title or the box is ever in them.
"Make this better" is another request in a chat than in a mail."""
from lazy import re

import styles

SAYS = dict(chat="The text stands in a chat. It stays short and direct, as people write there, and gets no greeting and no closing.",
            mail="The text stands in an e-mail and has to read like one. A greeting or a closing that is not there is not added.",
            document="The text stands in a document. It is written in full sentences, in the same style as before.",
            code="The text stands in a code editor. Code, names in code and marks of formatting stay exactly as they are; only sentences change, unless the request is about the code.",
            search="The text stands in a search box. It is a few words to search for, without a full stop.")
ONE = "The box takes one line only, so there is no line break in the new text."
MARKED = "The text is written in Markdown and stays Markdown."
UNMARKED = "The text is not Markdown: there are no ** or # marks in the new text."
WRITERS = {"winword", "wordpad", "write", "soffice", "swriter", "onenote", "obsidian", "scrivener"}
SITES = ("docs.google.com", "notion.so", "word.cloud.microsoft", "word-edit.officeapps.live.com")
MARKDOWN = re.compile(r"(?m)\*\*\S[^\n]*?\*\*|^#{1,6} \S|\[[^\]\n]+\]\([^)\s]+\)|^```|^> \S|(?<![\w`])`[^`\n]+`(?![\w`])|^\s*[-*] \[[ x]\] ")
ROWS = re.compile(r"\b(?:lists?|bullets?|bullet points?|table|poem|haiku|paragraphs|lines|line breaks?|steps)\b")          # these want lines; where the box has none, the new text is copied


def kind(window, style="plain"):
    """One of SAYS, or nothing when nobody knows. style: how dictation writes in this box. They may have set a chat to "as I say it", and it is still a chat."""
    if style in ("search", "code", "mail"):
        return style
    if style in ("chat", "casual"):
        return "chat"
    app, site, known, _ = styles.kept.place(window)
    if known and known[0] in ("chat", "mail"):
        return known[0]
    return "document" if app in WRITERS or any(site == x or site.endswith("." + x) for x in SITES) else ""


def says(mark, text, said):
    """For the request: what kind of place, one line or several, Markdown or not. said: the order, in small letters."""
    box, window, out = getattr(mark, "box", None), getattr(mark, "window", None), []
    try:
        out.append(SAYS.get(kind(window, getattr(box, "style", "plain")), "") if window else "")
    except Exception:                           # a window that is gone. The order is carried out as if nobody knew
        pass
    if box and not ROWS.search(said) and "\n" not in text and not getattr(window, "fox", False) and not (box.many and (box.page or box.hwnd)):
        out.append(ONE)
    if re.search(r"\b(?:markdown|bold|italics?|headings?)\b", said):
        pass
    elif MARKDOWN.search(text):
        out.append(MARKED)
    else:
        out.append(UNMARKED)
    return " ".join(filter(None, out))


def unmarked(new, old, said):
    """Without the ** that a model puts in though nobody uses them there. In a chat or a mail they would stand there as stars."""
    if "**" in old or re.search(r"\b(?:markdown|bold|headings?)\b", said):
        return new
    return re.sub(r"\*\*(?=\S)([^*\n]+?)(?<=\S)\*\*", r"\1", new)
