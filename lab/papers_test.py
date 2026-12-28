"""Answers from his own documents: papers.py. A practice home with made-up documents only, never his folders.

    python lab/papers_test.py               which words it takes, every kind of file with its pages, what is new, locked, broken or private, what counts as proof, and the way through the app. No window, no model
    python lab/papers_test.py recall        300 documents, 30 questions: are the right words among what the model would get? And a home with more than 5,000 pieces: how long until a saved file is found? No model
    python lab/papers_test.py claude        the same 30 questions and 10 that nothing answers, to the real model. And does the real planner pick the step?
"""
from here import LAB, ROOT, SCRATCH
import json, os, re, shutil, sys, threading, time, types
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import papers, papers_corpus as made, pc, privacy, reflex, system
from reader_pages import pdf
P, F, good = time.perf_counter, types.SimpleNamespace, []; ROOT = Path(SCRATCH + "/papers") / (sys.argv[1] if len(sys.argv) > 1 else "plain")
shutil.rmtree(ROOT, True); D = ROOT / "home"; [(D / x).mkdir(parents=True) for x in ("Documents", "Downloads")]; (ROOT / "data").mkdir()
PLACES = lambda: {n: [D / n.capitalize()] for n in ("documents", "downloads")}


def check(name, do, most=None):
    t = P()
    try: ok, why = do(), ""
    except Exception as e: ok, why = False, repr(e)[:300]
    ms = 1000 * (P() - t); ok = bool(ok) and (most is None or ms <= most); good.append(ok)
    print(f"{'ok  ' if ok else 'BAD '} {ms:7.0f} ms  {name} {why}", flush=True); return ok
def until(f, wait=5):
    end = P() + wait
    while not (x := f()) and P() < end: time.sleep(.01)
    return x
def refuses(do, says):
    try: do()
    except pc.Trouble as e: return says in str(e) or print("   it said:", e)
def put(path, text, age=100):
    p = D / path; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(text.encode() if isinstance(text, str) else text); os.utime(p, (time.time() - age,) * 2); return p
def done(): print(f"{sum(good)} of {len(good)}"); sys.stdout.flush(); os._exit(sum(good) < len(good))


class Mind:
    """A model that writes what it is given, a few letters at a time. A function gets the question first, to copy from it."""
    real = F(gone=lambda: False)
    def __init__(s, *texts): s.lock, s.texts, s.asked = threading.Lock(), list(texts), []
    def ask(s, text, on_text=None, picture=None):
        s.asked.append(text); out = s.texts.pop(0) if s.texts else papers.NOTHING; out = out(text) if callable(out) else out
        for i in range(0, len(out), 5): on_text(out[i:i + 5])
        return dict(text=out, final=out)
    def drop(s): pass
    def warm(s): pass
    def close(s): pass
class Host:
    def __init__(s, data=ROOT / "data"):
        s.data, s.mind, s.said, s.yes, s.asked, s.spoken, s.secret, s.shown, s.notes, s.hands = data, Mind(), "", False, [], [], 0, 0, [], None; s.desktop, s.terppilot = F(front=None, only=set(), allowed=lambda p: False), F(past=None)
        s.s = F(active=None, pending=None, speaking=False, playing=0.0, mode="bar", ears=F(talking=False)); Q = type("Q", (), {"__getattr__": lambda s, n: lambda *a: None, "past": [], "now": ("nothing", 0)})
        s.system = system.System(s, Q(), Q(), Q(), PLACES(), wait=0, display=Q(), used=ROOT / "recent"); s.addons = dict(system=s.system); s.papers = s.addons["papers"] = papers.Papers(s)
    def brain(s, kind): return s.mind
    def talk(s): return []
    def private(s): s.secret += 1
    def approve(s, what, item="", who="", many=()): s.asked.append(what); return s.yes
    def log(s, kind, **f): s.notes.append(f)
    def push(s, **f): pass
    def say(s, text, exact=False): s.spoken.append(text)
    def ask(s, question, *texts, **step): s.mind, s.spoken = Mind(*texts), []; s.papers.serve(dict(step, do="papers", ask=question), None); return s.papers.outcome


def plain():
    ask = lambda t, title="": (lambda r: r and r["do"])(H.papers.quick(reflex.plain(t), F(title=title))); H = Host()
    for text in ("What does my lease say about pets?", "Hey Terp, what does my rental agreement say about subletting?", "Does my car insurance cover a rental car?", "How much is the deposit in my lease?", "According to my contract, how many vacation days do I get?", "How much notice do I have to give according to my lease?",
                 "Look in my documents and tell me when the lease ends", "Do my documents say anything about the boiler?", "Does my policy cover burst pipes", "When does it end according to my work contract?", "Search my files to find out who fixed the roof"):
        check(f"{text} -> papers", lambda: ask(text) == "papers")
    for text in ("Open my lease", "Find my lease", "Where is my lease?", "What's in my documents folder?", "How many files are in my documents", "What does my lease say about pets and send it to Ada", "Delete the invoices in my documents", "Send my lease to Ada", "What does my mom say about pets", "What does my calendar say about Friday", "What does my lease say about", "Which files are in my documents folder",
                 "What does this contract say about pets?", "What should I put in my contract", "Rename my documents by date", "Remind me to look in my lease", "What is my insurance", "Write a contract", "What's new in my inbox", "How do I add a page in my contract", "How do I insert a picture in my resume", "Can I highlight a row in my invoice", "Is there a typo in my resume", "What does my contract say about overtime and type it here", "What do my notes say about the plumber"):
        check(f"{text} -> not without the planner", lambda: ask(text) is None)
    H.addons["reader"] = F(known=1); check("that very paper is open in front of him: what the window says", lambda: ask("What does my lease say about pets?", "Lease 2024.pdf - Reader") == "page" and ask("What does my lease say about pets?", "Inbox - Mail") == "papers"); del H.addons["reader"]
    t = P(); [H.papers.quick("what is the third one on the list in my browser and can you open it in a new tab for me", F(title="x")) for _ in range(500)]; each = 2 * (P() - t); check(f"no time lost on other words: {each:.3f} ms", lambda: each < .5)
    check("nothing is read before he asks", lambda: not (ROOT / "data/papers.db").exists() and not H.papers.reading)

    for want, other in (("invoice 42", "Invoice 142"), ("invoice 42", "Invoice No. 142, issue 42"), ("order B13", "Order C13"), ("version 2.2", "Version 2.3"), ("budget 2025", "Budget 2026")):
        names = {other + ".pdf": F(time=2)}
        check(f"{want} is not {other}", lambda: not H.papers.named(names, papers.tokens(want)) and H.papers.named({**names, want + ".pdf": F(time=1)}, papers.tokens(want)) == [want + ".pdf"])

    for suffix in (" 2025", "_2025", ", 2025"):
        year = "Invoice 42" + suffix + ".pdf"
        names = {p: F(time=1) for p in (year, "Invoice 142 2025.pdf", "Invoice 42.2025.pdf", "Invoice 42-2025.pdf")}
        check(f"invoices filed by year: {year}", lambda: H.papers.named(names, papers.tokens("invoice 42")) == [year])
    book = papers.Papers.__new__(papers.Papers)
    book.look_round, book.shelf, book.single = lambda *a: {"Invoice 142.pdf": F(time=1)}, F(search=lambda *a: [F(path="Invoice 142.pdf")]), lambda paths: paths[0]
    check("a search inside cannot bring the wrong invoice back by name", lambda: refuses(lambda: book.one("invoice 42", None, 0), "no document"))

    names = {"Invoice 142.pdf": F(time=1), "Payroll 42.pdf": F(time=2)}
    book.look_round, book.shelf.search = lambda *a: names, lambda *a: [F(path=p) for p in names]
    check("the number alone does not make payroll an invoice", lambda: not book.named(names, ["invoice", "42"]) and refuses(lambda: book.one("invoice 42", None, 0), "no document"))

    # ---- every kind of file, with its places
    put("Documents/Lease 2024.pdf", pdf([["Lease of the flat"], [], ["Pets. One cat is allowed, dogs are not.", "The rent is 1,480 dollars."]]))
    made.docx(D / "Documents/Work contract.docx", [["# Holiday", "You have 28 days of paid holiday.", ("Bonus", "2,000 dollars")], ["# Notice", "Three months to the end of a quarter."]]); made.docx(D / "Documents/Club rules.docx", [["# Guests", "Guests pay seven dollars."]], broken=False)
    made.odt(D / "Documents/Loan.odt", ["# Interest", "The interest rate is 3.9 percent & fixed."]); made.pptx(D / "Documents/Kickoff.pptx", [["Welcome"], ["Launch day is September 14"]])
    made.xlsx(D / "Documents/Shots.xlsx", [("Vaccine", "Date", "Price"), ("Tetanus", 44689, 12.3), ("Polio", 40000, 0.1 + 0.2)], "Family", dates=(1,)); put("Documents/spend.csv", "Date;What;Amount\n2025-02-11;Guitar lessons;95,00\n"); put("Documents/bread.html", "<style>p{color:walnut}</style><h2>Oven</h2><p>Bake at 240&deg; with steam</p>")
    put("Documents/plan.md", "# Lisbon\nCheck-in is after 3 pm, at Zebulon's\n"); put("Documents/old.txt", "Grüße vom Müller, er schuldet 30 Euro".encode("cp1252")); put("Documents/letter.rtf", rb"{\rtf1\ansi The gas man comes on Friday the 9th.\par}")
    def text(name): return papers.bits(papers.read(str(D / "Documents" / name)))
    check("a PDF by its pages, an empty one counts too", lambda: [p for p, _ in text("Lease 2024.pdf")] == ["page 1", "page 3"] and "One cat is allowed" in text("Lease 2024.pdf")[1][1])
    check("a Word file by its pages, with its tables", lambda: [p for p, _ in text("Work contract.docx")] == ["page 1", "page 2"] and "Bonus | 2,000 dollars" in text("Work contract.docx")[0][1])
    import xml.etree.ElementTree as tree          # "^" is where a page ends, one string is one cell
    def laid(*rows): return [(p, t) for p, t, _ in papers.running(tree.fromstring("<body><p><t>Top</t></p>" + "".join("<tbl><tr>" + "".join("<tc>" + "".join("<p><r><t>" + x.replace("^", "</t><lastRenderedPageBreak/><t>") + "</t></r></p>" for x in c.split("/")) + "</tc>" for c in row) + "</tr></tbl>" for row in rows) + "<p><t>End</t></p></body>"), set())][1:]
    for what, row, want in (("inside a cell", ["The blue trail starts here./^The violet trail ends here."], [("page 1", "The blue trail starts here."), ("page 2", "The violet trail ends here."), ("page 2", "End")]),
                            ("inside both cells of a row", ["Walks^and trails", "Two^hours"], [("page 1", "Walks | Two"), ("page 2", "and trails | hours"), ("page 2", "End")]),
                            ("in front of a row", ["^Boiler", "2,000 dollars"], [("page 2", "Boiler | 2,000 dollars"), ("page 2", "End")]), ("in front of a row whose first cell is empty", ["", "^Boiler", "ok"], [("page 2", " | Boiler | ok"), ("page 2", "End")]),
                            ("in front of a row and inside it", ["^Boiler", "Old^and loud"], [("page 2", "Boiler | Old"), ("page 3", " | and loud"), ("page 3", "End")]), ("in the second cell only", ["Boiler", "^loud"], [("page 1", "Boiler | "), ("page 2", " | loud"), ("page 2", "End")]),
                            ("nowhere", ["Boiler", "", "Old/loud"], [("", "Boiler |  | Old loud"), ("", "End")])):
        check(f"a page that ends {what}", lambda: laid(row) == want or print(laid(row)))
    check("and each of several such rows", lambda: laid(["^One", "1"], ["Two", "2"], ["Three^more", "3"]) == [("page 2", "One | 1"), ("page 2", "Two | 2"), ("page 2", "Three | 3"), ("page 3", "more | "), ("page 3", "End")] or print(laid(["^One", "1"], ["Two", "2"], ["Three^more", "3"])))
    odf = '<o:text xmlns:o="urn:oasis:names:tc:opendocument"><o:table-row><o:table-cell><o:p>One<o:soft-page-break/>Two</o:p></o:table-cell></o:table-row></o:text>'; check("the same in LibreOffice", lambda: papers.running(tree.fromstring(odf), set()) == [("page 1", "One", ""), ("page 2", "Two", "")])
    check("a Word file that does not know its pages, by its headings", lambda: text("Club rules.docx") == [('under "Guests"', "Guests\nGuests pay seven dollars.")])
    check("LibreOffice, slides in the order of the show", lambda: text("Loan.odt")[0] == ('under "Interest"', "Interest\nThe interest rate is 3.9 percent & fixed.") and text("Kickoff.pptx")[1] == ("slide 2", "Launch day is September 14"))
    check("a sheet with dates as dates, and the names of the columns on top", lambda: text("Shots.xlsx") == [("sheet Family", "Vaccine | Date | Price\nrow 2: Tetanus | 2022-05-08 | 12.3\nrow 3: Polio | 2009-07-06 | 0.3")] or print(text("Shots.xlsx")))
    check("a table with semicolons, a page without its style sheet, old letters, RTF", lambda: "row 2: 2025-02-11 | Guitar lessons | 95,00" in text("spend.csv")[0][1] and text("bread.html") == [('under "Oven"', "# Oven\nBake at 240\u00b0 with steam")] and "Grüße vom Müller" in text("old.txt")[0][1] and "Friday the 9th" in text("letter.rtf")[0][1])
    made.xlsx(ROOT / "cost.xlsx", [("", "Rent", "Power"), ("January", 900, 50), ("", "", 77)]); put("Documents/cost.csv", ",Rent,Power\nJanuary,900,50\n,,77\n"); cut = lambda x: [y.strip() for y in x.split("|")]; under = lambda line, names: dict(zip(cut(names), cut(line.split(": ", 1)[1])))
    check("a table with an empty corner, and a row that begins further right: every number is under its own column", lambda: all([under(line, head) for _, line, head in rows] == [{"": "January", "Rent": "900", "Power": "50"}, {"": "", "Rent": "", "Power": "77"}] or print(rows)
                                                                                                                                for rows in (list(papers.packed(str(ROOT / "cost.xlsx"), "xlsx"))[1:], list(papers.plain(str(D / "Documents/cost.csv"), "csv"))[1:])))
    check("and the names of its columns stand on top once", lambda: papers.bits(papers.plain(str(D / "Documents/cost.csv"), "csv")) == [("", "| Rent | Power\nrow 2: January | 900 | 50\nrow 3: |  | 77")] or print(papers.bits(papers.plain(str(D / "Documents/cost.csv"), "csv"))))
    made.xlsx(ROOT / "shifts.xlsx", [("Who", "Begins", "Seen", "Worked", "Price", "Day"), ("Ada", 0.4375, 45717 + 14.5 / 24, 1.5625, 0.4375, 45717.9), ("Ben", 17 / 24, 45717, 0.3333333333333333, 12, 45718), ("Cy", 0, 45717.999999, 2, 0, 45718)], looks={1: 20, 2: "yyyy\\-mm\\-dd h:mm;@", 3: "[h]:mm", 4: '0.00 "h"', 5: 14})
    check("a time of day in a sheet is told as a time, also behind a date, and hours that go on after 24", lambda: [r[1].split(": ", 1)[1] for r in papers.packed(str(ROOT / "shifts.xlsx"), "xlsx")][1:] == ["Ada | 10:30 | 2025-03-01 14:30 | 37:30 | 0.4375 | 2025-03-01", "Ben | 17:00 | 2025-03-01 | 8:00 | 12 | 2025-03-02", "Cy | 0:00 | 2025-03-02 | 48:00 | 0 | 2025-03-02"]
          or print(list(papers.packed(str(ROOT / "shifts.xlsx"), "xlsx"))))
    big = ROOT / "big.txt"
    for mark in ("", "\ufeff"):
        for more in ("", "x"):
            big.write_bytes((mark + more + "\u0436" * (papers.MOST // 2 + 9)).encode()); check(f"a file that is cut in the middle of a letter stays readable{', with a mark at its front' * bool(mark)}{', one letter further' * bool(more)}", lambda: next(papers.plain(str(big), "txt"))[1].strip("x\u0436") == "")
    put("Documents/mac.csv", "Name;Phone\rAda;555 0142\rBob;555 0177\r"); check("a table from Excel on a Mac, whose lines end in their own way", lambda: [r[1] for r in papers.plain(str(D / "Documents/mac.csv"), "csv")] == ["row 1: Name | Phone", "row 2: Ada | 555 0142", "row 3: Bob | 555 0177"])
    put("Documents/russian.csv", "Имя;Сумма\r\nАнна;Аренда\r\n".encode("cp1251")); was, pc.OLD = pc.OLD, "cp1251"; check("a table that Excel saved on a Russian PC", lambda: "Анна | Аренда" in papers.bits(papers.plain(str(D / "Documents/russian.csv"), "csv"))[0][1]); pc.OLD = was; [(D / "Documents" / x).unlink() for x in ("cost.csv", "mac.csv", "russian.csv")]          # later it is counted how many documents were looked through
    quote = ROOT / "quote.csv"; quote.write_text('Thing;Note\nTape;"24 inch\n' + "".join(f"Shop {i};row {i}\n" for i in range(20000)) + "Rossi;the last one\n", "utf-8"); check("a quote that nobody closed, with a long table behind it: it is read to its end, and not called damaged", lambda: "the last one" in papers.bits(papers.plain(str(quote), "csv"))[-1][1])
    check("keys, card and social security numbers are not kept", lambda: (lambda t: "4111" not in t and "sk-ant" not in t and "keep me" in t)(papers.bits([("", "keep me 4111 1111 1111 1111 and " + "sk-ant-" + "api03-abcdefghijklmnopqrstuvwxyz0123456789", "")])[0][1]))
    card = "4111 1111 1111 1111"
    for raw in ("://:x@", "Authorization: Basic abcdefgh", "xoxb-abcdefghij", "123-45-6789", card):
        expected = privacy.KEYS.sub(privacy.GONE, raw) if raw not in (card, "123-45-6789") else privacy.GONE
        check("short credentials and spaced numbers are still hidden", lambda: expected != raw and papers.safe(raw) == expected)
    check("also when a card number crosses the cut", lambda: all("4111" not in t and "1111" not in t for _, t in papers.bits([("", "word " * (papers.BIT // 5 - 2) + card + " paid", "")])))
    key, cut = "sk-" + "a1B2c3D4" * 5, "word " * (papers.BIT // 5 - 2)
    check("nor a key: in a long text, at a cut, in a short row, or put together from two rows", lambda: not any(key in t for rows in ([("", cut * 3 + key + " paid", "")], [("", cut + "bearer " + key[3:], "")], [("", key, ""), ("", cut + "a", "")],
                                                                                                                           [("", cut * 2 + "a", ""), ("", "the key " + key, "")], [("", "paid", "Key " + key)]) for _, t in papers.bits(rows)) and key[3:] not in str(papers.bits([("", cut + "bearer " + key[3:], "")])))
    for label in ("Authorization:\nBasic ", "Authorization: Basic\n ", "Bearer\n", "Authorization: Bearer\n"):
        joined = label + key[3:] + " " + cut * 2
        check("a folded header stays private even across a cut", lambda: key[3:] not in str(papers.bits([("", joined, "")])))
    contract = [("", "The bearer", ""), ("", "acknowledges receipt of the notice.", "")]
    check("a wrapped sentence about the bearer stays searchable", lambda: papers.bits(contract) == [("", "The bearer\nacknowledges receipt of the notice.")])
    check("unrelated rows stay separate", lambda: papers.safe("First page\nAnother example") == "First page\nAnother example")
    from unittest.mock import patch
    def hidden_in_both(rows, token):
        with patch.object(papers, "read", return_value=rows):
            direct = papers.Papers.load("wrapped.txt")
        indexed = str(papers.bits(rows))
        return all(token not in text and privacy.GONE in text and "paid" in text for text in (direct, indexed))

    for scheme, secret in (("Bearer", key[3:]), ("Basic", "AbcdEFgh")):
        header = "Header: Bearer" if scheme == "Bearer" else "Authorization: Basic"
        for pieces in ([("", header + "\n" + secret + " paid", "")],
                       [("page 1", "Authorization:", ""), ("page 2", scheme, ""), ("page 3", secret + " paid", "")],
                       [("", cut + header, ""), ("", "", ""), ("", secret + " paid", "")],
                       list(papers.table("Test", [(1, ["Header", "Authorization:", scheme, secret]), (2, ["paid"])])),
                       list(papers.table("Test", [(1, ["Authorization:"]), (2, [scheme]), (3, [secret, "paid"])]))):
            check("folded credentials stay out of the index and direct reading", lambda: hidden_in_both(pieces, secret))
    # A label is not the value of the next header, even if the two sit on one line.
    check("a token can start with the word bearer", lambda: hidden_in_both([("", "Bearer\nbearer-AbCdEf123 paid", "")], "bearer-AbCdEf123"))
    for separator in (" ", "\n", "\r\n", " | "):
        nested = "Bearer" + separator + "Authorization: Basic AbcdEFgh paid"
        check("the second header still hides its value", lambda: hidden_in_both([("", nested, "")], "AbcdEFgh"))
    for at in range(1, 16):
        digits = card.replace(" ", "")
        left, right = digits[:at], digits[at:]
        def spans(rows):
            with patch.object(papers, "read", return_value=rows):
                whole = papers.Papers.load("test.pdf")
            return all(privacy.GONE in t and "4111" not in t and "1111" not in t and "paid" in t for t in (whole, str(papers.bits(rows))))
        check("a card wrapped at any digit stays out of both readings", lambda: all(spans(rows) for rows in (
            [("page 1", cut + left + "\r\n " + right + " paid " + cut, "")],
            [("page 1", left, ""), ("page 2", right + " paid", "")],
            list(papers.table("Bank", [(1, [left, right, "paid"])])))))
    # An adjacent order number or year can also form a valid card with
    # part of another field. Keep those with failed checksums, mask ties.
    for values, expected in (
        (["2501", "4111111111", "111111"], "2501 | (not kept) | (not kept)"),
        (["2500", "4111111111", "111111"], "(not kept) | (not kept) | (not kept)"),
        (["20031111111", "46666", "66666668"], "(not kept) | (not kept) | (not kept)"),
        (["20031111111", "46666 66666668"], "(not kept) | (not kept)"),
        (["20041111111", "345-47-6789"], "(not kept) | (not kept)"),
    ):
        split = list(papers.table("Bank", [(1, ["Order ID", "Details", "Status"]), (2, values + ["paid"])]))
        with patch.object(papers, "read", return_value=split):
            check("overlapping numbers cannot expose either end in search or direct reading",
                  lambda: all(expected + " | paid" in text for text in (papers.Papers.load("test.csv"), str(papers.bits(split)))))
    ids = list(papers.table("Orders", [(1, ["Order ID", "Shipment ID", "Status"]), (2, ["20261226", "73190268", "paid"])]))
    with patch.object(papers, "read", return_value=ids):
        check("when two IDs are indistinguishable from a card, headings cannot exempt them",
              lambda: all("(not kept) | (not kept) | paid" in text for text in (papers.Papers.load("ids.csv"), str(papers.bits(ids)))))
    labels = ["Order ID", "Shipment ID", "Status"]
    check("a mislabeled card stays hidden", lambda: spans(list(papers.table("Imported", [(1, labels), (2, ["41111111", "11111111", "paid"])]))))
    for columns, values, expected in ((labels, ["20261226", "73190269", "paid"], "20261226 | 73190269 | paid"),
                                      (["Card", "Fiscal Year", "Status"], ["4004 2000 0000 0004", "2024", "paid"], "(not kept) | (not kept) | paid"),
                                      (["Card", "Fiscal Year", "Status"], ["4004 2000 0000 0004", "2025", "paid"], "(not kept) | 2025 | paid")):
        separate = list(papers.table("Test", [(1, columns), (2, values)]))
        with patch.object(papers, "read", return_value=separate):
            check("preserve independent cells and protect either valid interpretation",
                  lambda: all(expected in text for text in (papers.Papers.load("test.csv"), str(papers.bits(separate)))))
    check("a single label cannot make a split card public", lambda: spans(list(papers.table("Bank", [
        (1, ["Order ID", "Notes", "Status"]), (2, ["41111111", "11111111", "paid"])]))))
    for left, right in (("24", "4000000000006"), ("203", "4000000000006"), ("26", "40000000000002")):
        check("the whole number and its last cell both pass the checksum", lambda: privacy.luhn(left + right) and privacy.luhn(right))
        for wrapped in ([("page 1", left, ""), ("page 2", right + " paid", "")], list(papers.table("Test", [(1, [left, right, "paid"])]))):
            check("a matching suffix cannot expose the other digits", lambda: hidden_in_both(wrapped, left) and hidden_in_both(wrapped, right))
    check("a number can cross several rows", lambda: spans([("", "4111", ""), ("", "1111", ""), ("", "1111", ""), ("", "1111 paid", "")]))
    check("an identifier wrapped after a hyphen stays out", lambda: hidden_in_both([("", "123-\n45-6789 paid", "")], "6789"))
    unchanged = [("page 1", "4111 1111", ""), ("page 2", "1111 1112", "")]
    check("failed checksum leaves the numbers and their places alone", lambda: list(papers.protected_rows(unchanged)) == unchanged)
    sentence = "The bearer\nacknowledges receipt of the notice."
    check("long contracts keep the words after a wrap", lambda: any("acknowledges" in t for _, t in papers.bits([("", sentence + " " + cut * 2, "")])))
    check("nor does the heading give it away", lambda: "4111" not in papers.bits([(papers.under(card), "paid", "")])[0][0])
    import xml.etree.ElementTree as ET
    title = "Review " + "x" * 65 + " " + card
    note = ROOT / "shortened.md"
    word = ET.fromstring("<body><p><t>Authorization: Basic</t></p><h><t>AbcdEFgh</t></h><p><t>paid</t></p></body>")
    check("a credential is not copied into a Word heading", lambda: hidden_in_both(papers.running(word, set()), "AbcdEFgh"))
    for heading, fragment in (("# Review 4111 1111\n1111 1111 paid", "4111"), ("Authorization: Basic\n# AbcdEFgh\npaid", "AbcdEFgh")):
        note.write_text(heading, encoding="utf-8")
        check("a folded secret is not copied into the Markdown heading", lambda: hidden_in_both(list(papers.plain(str(note), "md")), fragment))
    check("the repeated table label also loses its number fragment", lambda: hidden_in_both(
        list(papers.table("Test", [(1, ["Heading", "Ref 41"]), (2, ["11111111111111 paid"])])), "41"))
    for value in ("Abcdefghijklmnop", "Responsibilities"):
        note.write_text(f"# Bearer\n## {value}\npaid", encoding="utf-8")
        check("a single word that looks like a bearer value is masked even in a title",
              lambda: hidden_in_both(list(papers.plain(str(note), "md")), value))
    note.write_text("# Bearer\n## Rights and Responsibilities\npaid", encoding="utf-8")
    check("consecutive legal section headings stay searchable", lambda: "Responsibilities" in str(papers.bits(papers.plain(str(note), "md"))))
    note.write_text("# " + title + "\npaid", encoding="utf-8")
    headings = (papers.plain(str(note), "md"), papers.running(ET.fromstring(f"<body><h><t>{title}</t></h><p><t>paid</t></p></body>"), set()))
    for kind, rows in zip(("Markdown", "Word"), headings):
        places = " ".join(where for where, _ in papers.bits(rows))
        check(f"{kind} hides numbers before clipping the heading", lambda: "Review" in places and "4111" not in places)
    check("a long line is cut between words and nothing gets lost", lambda: (lambda b: max(len(x) for _, x in b) <= papers.BIT and " ".join(x for _, x in b).split() == [f"w{i}" for i in range(3000)])(papers.bits([("", " ".join(f"w{i}" for i in range(3000)), "")])))
    long, few = ROOT / "bank.csv", ROOT / "milk.csv"; few.write_text("Thing;Price\nMilk;2\n", "utf-8"); long.write_text("Date;What;Amount\n" + "".join(f"2026-01-05;Shop {i};{i},00\n" for i in range(25000)) + "2026-12-01;Rossi Garage;412,50\n", "utf-8"); made.xlsx(ROOT / "bank.xlsx", [("What", "Amount"), *((f"Shop {i}", i) for i in range(25000)), ("Rossi Garage", 412)], "Year")
    check("a table of 25,000 rows is read to its end", lambda: all("Rossi Garage" in papers.read(str(ROOT / x))[-1][1] for x in ("bank.csv", "bank.xlsx")))
    p = papers.Papers.__new__(papers.Papers); p.todo = (); told = lambda size, letters: (lambda f: p.gaps("x", f, f))({str(long): papers.File(size, 0, 0, letters, "")})
    check("one that is longer than I read is not told as read", lambda: (told(800_000, 1_100_000), told(9_000_000, 1_500_000), told(2_000_000, 3_000_000)) == ("I read all of bank.", *["I read only the first part of bank, because it is very long."] * 2) or print(told(800_000, 1_100_000), told(9_000_000, 1_500_000), told(2_000_000, 3_000_000)))
    gappy, last = "Norway     spruce     " * 9, "Marmalade is orange."; made.docx(ROOT / "Manual.docx", [[gappy] * 20 + [last]]); made.docx(ROOT / "Leaflet.docx", [[gappy, last]]); (ROOT / "Atlas.pdf").write_bytes(b"x")
    def kept(name, most=3000):
        shelf = papers.Shelf(ROOT / "cut.db"); path, done = str(ROOT / name), patch.object(papers, "MOST", most); done.start(); fake = patch.object(papers.tidy, "pages", lambda path, most: ["Norway     spruce     " * 200][:1]); fake.start()
        try:
            shelf.take(path, 1, 1); f = shelf.files(); told = p.gaps("x", f, f), any(last in b.text for b in shelf.of(path))
            with patch.object(papers, "read", side_effect=PermissionError): shelf.take(path, 1, 2)
            f = shelf.files(); return *told, p.gaps("x", f, f) == told[0], f[path].letters < .9 * most
        finally: done.stop(); fake.stop(); shelf.drop()
    check("a file with many spaces that was cut: it says that this is only the first part, also while another program holds it", lambda: kept("Manual.docx") == ("I read only the first part of Manual, because it is very long.", False, True, True) or print(kept("Manual.docx")))
    check("     a PDF too", lambda: kept("Atlas.pdf")[::2] == ("I read only the first part of Atlas, because it is very long.", True) or print(kept("Atlas.pdf")))
    check("     and one that was read to its end is told as read", lambda: kept("Leaflet.docx")[:3] == ("I read all of Leaflet.", True, True) and kept("Manual.docx", 9000)[:3] == ("I read all of Manual.", True, True) or print(kept("Leaflet.docx"), kept("Manual.docx", 9000)))
    paged = ROOT / "paged.docx"; made.docx(paged, [["One"], ["Two"]]); s = papers.Shelf(ROOT / "pages.db"); stamp = lambda x: (os.stat(x).st_size, os.stat(x).st_mtime); [s.take(str(x), *stamp(x)) for x in (few, paged, ROOT / "Leaflet.docx")]; s.db.execute("pragma user_version=10"); s.close()
    check("a copy from the version before: only what knows its pages is read once more, and stays there until then", lambda: [s.files()[str(x)].size == stamp(x)[0] for x in (few, paged, ROOT / "Leaflet.docx")] == [True, False, True] and len(s.of(str(paged))) == 2); s.drop()
    s, was = papers.Shelf(ROOT / "before.db"), lambda x: (os.stat(x).st_size, os.stat(x).st_mtime); s.open(); [s.take(str(x), *was(x)) for x in (few, D / "Documents/old.txt")]; s.db.execute("pragma user_version=1"); s.close(); sizes = lambda: [s.files()[str(x)].size == was(x)[0] for x in (few, D / "Documents/old.txt")]
    check("a copy from the version before: only the tables are read once more, and only once", lambda: sizes() == [False, True] and s.search(["milk"]) and s.take(str(few), *was(few)) and (s.close(), sizes())[1] == [True, True] or print(sizes())); s.close()

    old, headed = ROOT / "bill.txt", ROOT / "bill.md"; old.write_text("word " * papers.BIT, "utf-8"); headed.write_text("# Receipt\nPaid", "utf-8")
    s.take(str(headed), *was(headed))
    s.take(str(old), *was(old)); s.db.execute("pragma user_version=3"); s.close()
    check("an old heading is read afresh, a short plain file stays", lambda: not s.of(str(headed)) and s.of(str(few)))
    check("an old copy that could have kept part of a card is read afresh", lambda: not s.of(str(old)) and s.take(str(old), *was(old)) and (s.close(), s.of(str(old)))[1]); s.close()

    folded = ROOT / "folded.txt"
    folded.write_text("Request: Bearer\n" + key[3:] + " paid", "utf-8")
    s.take(str(folded), *was(folded))
    s.db.execute("update bits set text=? where path=?", (folded.read_text("utf-8"), str(folded)))
    s.db.execute("pragma user_version=4")
    s.close()
    check("discard a cached folded credential without losing unrelated files", lambda: not s.of(str(folded)) and s.of(str(few)))
    check("only the redacted version returns on reindex", lambda: s.take(str(folded), *was(folded)) and key[3:] not in str(s.of(str(folded))) and privacy.GONE in str(s.of(str(folded))))
    s.close()

    number = ROOT / "folded-number.txt"
    number.write_text("paid 4111 1111\n1111 1111", "utf-8")
    s.take(str(number), *was(number))
    s.db.execute("update bits set text=? where path=?", (number.read_text("utf-8"), str(number)))
    s.db.execute("pragma user_version=5")
    s.close()
    check("a cached wrapped card is read afresh, the other files stay", lambda: not s.of(str(number)) and s.of(str(few)))
    s.close()

    note.write_text("# Review 4111 1111\n1111 1111 paid", encoding="utf-8")
    s.take(str(note), *was(note))
    s.db.execute("update bits set place=? where path=?", (papers.under("Review 4111 1111"), str(note)))
    s.db.execute("pragma user_version=6")
    s.close()
    check("a masked body does not excuse an old unmasked title", lambda: not s.of(str(note)) and s.of(str(few)))
    check("a fresh title stays redacted after reopening", lambda: s.take(str(note), *was(note)) and (s.close(), s.of(str(note)))[1] and "4111" not in str(s.of(str(note))))
    s.close()

    # ---- an answer, with its proof
    H.close = lambda: (H.papers.close(), H.system.close()); H.system.files.dirty.add(str(D / "Documents")); number = lambda text, words_: re.search(r"\[(\d+)\] [^\[]*?" + re.escape(words_), text)[1]
    cat = lambda text: f'{number(text, "One cat")} "One cat is allowed, dogs are not"\nYou may have one cat, but no dog. Ask the owner first.'
    check("What does my lease say about pets: a sentence, the file and the page", lambda: H.ask("What does my lease say about pets?", cat) == "You may have one cat, but no dog. Ask the owner first. That is in Lease 2024, page 3." or print(H.papers.outcome, H.mind.asked), 3000)
    check("the first sentence is said before the rest", lambda: H.spoken[0] == "You may have one cat, but no dog."); check("it stays out of the logs", lambda: H.secret == 1)
    check('"open it" is about that file now', lambda: H.system.found == [str(D / "Documents/Lease 2024.pdf")] and time.time() - H.system.fresh < 5)
    check("the model got the date, the names and only documents", lambda: "Today is " in H.mind.asked[0] and "Lease 2024.pdf, page 3, in the folder Documents, last changed" in H.mind.asked[0])
    check("a wrong number of the passage does not matter, the words do", lambda: "page 3" in H.ask("What does my lease say about pets?", '77 "One cat is allowed"\nOne cat is fine.'))
    check("words that stand nowhere: he is told that it is not certain", lambda: H.ask("What does my lease say about pets?", '1 "Elephants are welcome here"\nYou may keep an elephant. Really.').startswith("I am not certain") and len(H.spoken) == 1)
    check("an answer without proof is not certain either", lambda: H.ask("What does my lease say about pets?", "One cat is allowed.").startswith("I am not certain"))
    check("a row of a sheet is named", lambda: H.ask("When was my last tetanus shot?", lambda t: f'{number(t, "Tetanus")} "Tetanus | 2022-05-08"\nIn May 2022.') == "In May 2022. That is in Shots, sheet Family, row 2." or print(H.papers.outcome))
    check("two files as proof", lambda: H.ask("How much do I pay for guests and for guitar lessons?", lambda t: f'{number(t, "Guests pay")} "Guests pay seven dollars" {number(t, "Guitar")} "Guitar lessons | 95,00"\nSeven for guests, 95 for the lessons.').endswith("That is in Club rules, under \"Guests\"; and in spend, row 2.") or print(H.papers.outcome))
    check("not in the words he used: it looks once more with others", lambda: H.ask("How much money do I owe anyone?", f"{papers.NOTHING} schuldet Schulden loan", lambda t: f'{number(t, "Grüße")} "er schuldet 30 Euro"\nMüller owes you thirty euros.') == "Müller owes you thirty euros. That is in old." and len(H.mind.asked) == 2 or print(H.papers.outcome, H.mind.asked[1:]))
    check("in none of them: he hears how many were looked at", lambda: (lambda t: t == "I did not find that in your documents. I looked through 11 of your documents." or print(t))(H.ask("What do my documents say about the helicopter?", f"{papers.NOTHING} aircraft rotor")) and len(H.mind.asked) == 1 and "No passage has" in H.mind.asked[0])
    check("still not there after the second look: what it says about that", lambda: (lambda t: t.startswith("Nothing says anything about a helicopter. I looked through 11") or print(t))(H.ask("What do my documents say about the helicopter?", f"{papers.NOTHING} cat Friday", f"{papers.NOTHING} Nothing says anything about a helicopter.")))
    def anew(text): H.mind.real = F(gone=lambda: False); return f"{papers.NOTHING} schuldet"
    check("a new conversation in between gets all of it again, also the form", lambda: H.ask("How much money do I owe anyone?", anew, lambda t: f'{number(t, "Grüße")} "er schuldet 30 Euro"\nThirty euros.') == "Thirty euros. That is in old." and "first line: the proof" in H.mind.asked[1].casefold() or print(H.papers.outcome, H.mind.asked[1:]))
    check("one line for proof and answer", lambda: H.ask("What does my lease say about pets?", '1 "One cat is allowed" One cat is fine.') == "One cat is fine. That is in Lease 2024, page 3." or print(H.papers.outcome))
    check("stopped in the middle: nothing more is said", lambda: refuses(lambda: H.ask("What does my lease say about pets?", lambda t: (H.papers.stop(), cat(t))[1]), "stopped") and not H.spoken)

    # ---- a number is all of it, and every proof has to stand somewhere
    def holds(said, *texts): return [place for _, place in papers.Papers.check(f'1 "{said}"', [papers.Bit(9 * i, "Notes.docx", f"page {i + 1}", t) for i, t in enumerate(texts)])]
    for said, there in (("The rail measures 25 metres", "The rail measures 2.5 metres."), ("The rail measures 2", "The rail measures 2.5 metres."), ("5 metres of rail are needed", "About 2.5 metres of rail are needed."), ("25 metres of rail", "In room 2 | 5 metres of rail"), ("25 metres of rail", "In room 2\n5 metres of rail"),
                        ("The sample stays at 18 degrees", "The sample stays at -18 degrees."), ("18 degrees in the store", "It is \u221218 degrees in the store."), ("The sample stays at -18 degrees", "The sample stays at 18 degrees."), ("The balance is $40 today", "The balance is -$40 today."), ("18 degrees in the store", "It is 118 degrees in the store."),
                        ("open from 1030 until noon", "Open from 10:30 until noon."), ("Take 12 cup of flour", "Take 1/2 cup of flour."), ("costs 148 dollars a month", "It costs 1,480 dollars a month."), ("about 5 inch of tape", "about .5 inch of tape"),
                        ("Tickets cost $40 each", "Tickets cost \u00a340 each."), ("$40 each for a ticket", "\u00a340 each for a ticket"), ("Eintritt kostet 40 $", "Der Eintritt kostet 40 \u20ac."), ("A fee of $5 is due", "A fee of 5% is due.")):
        check(f"{said!r} is not {there!r}", lambda: not holds(said, there) and holds(" ".join(there.split()), there) == ["page 1"])
        check("     and the page that does say so is the one that is named", lambda: holds(said, there, "First. " + said + ".") == ["page 2"])
    for said, there in (("The years 2024-2025 were dry", "The years 2024-\n2025 were dry."), ("the years 2024-2025, both dry", "The years 2024\u20132025: both dry"), ("COVID 19 rules for guests", "COVID-19 rules for guests"), ("Rent: 1,480 dollars", "Rent |  | 1,480 dollars"), ("it is 1 480 dollars a month", "It is 1\u00a0480 dollars a month"),
                        ("18 months from the day of moving in", "Eighteen (18) months from the day of moving in"), ("at least 3 weeks", "\u2022 at least 3\nweeks"), ("Tetanus | 2022-05-08 12.3", "row 2: Tetanus | 2022-05-08 | 12.3"), ("We stay until 5", "We stay until 5."), ("Eintritt kostet 40 \u20ac", "Der Eintritt kostet 40 \u20ac 5 Kinder zahlen nichts"), ("\u20ac 80,00 totaal", "Maart 2 \u20ac 40,00 \u20ac 80,00 totaal"), ("Adult 18 \u00a340", "Adult | 18 | \u00a340"), ("Tickets cost \u00a340", "Tickets cost \u00a3 40 each"), ("40 each for a ticket", "\u00a340 each for a ticket"), ("he said \"no\" to it", "He said \u201cno\u201d to it")):
        check(f"{said!r} is {there!r}", lambda: holds(said, there))
    rails = [put("Documents/Rail north.txt", "The rail measures 2.5 metres."), put("Documents/Rail south.txt", "The rail measures 25 metres.")]; until(lambda: len(H.papers.look_round(["rail"], H.papers.turn)) == 13)
    check("two papers that only differ in a number: the model sees both", lambda: H.ask("How long is the rail?", lambda t: f'{number(t, "The rail measures 25 ")} "The rail measures 25 metres"\nIt is 25 metres long.') == "It is 25 metres long. That is in Rail south." and "2.5 metres" in H.mind.asked[0] or print(H.papers.outcome)); [x.unlink() for x in rails]
    ask, true, false = "Are pets allowed, and what do guests pay?", '1 "One cat is allowed"', '2 "Guests pay nine dollars"'; right = '2 "Guests pay seven dollars"'
    for how, line in (("behind it", f"{true} {false}"), ("in front of it", f"{false} {true}"), ("with a full stop", f"{true} {false}."), ("on a line of its own", f"{true}\n{false}"), ("behind an and on a line of its own", f"{true}\nand {false}"), ("in a list", f"- {true}\n- {false}"), ("called a passage", f"Passage {true}.\nPassage {false}."), ("with something behind it", f"{true} {false} (page 1)"), ("with no words in it", f'{true} 2 "..."')):
        check(f"one proof is right and one stands nowhere, {how}: not certain, and nothing is said before that", lambda: H.ask(ask, f"{line}\nGuests pay nine dollars. One cat is fine.").startswith("I am not certain") and len(H.spoken) == 1 or print(H.spoken))
    check("     also when all of it is one line", lambda: H.ask(ask, f"{true} and {false} Guests pay nine dollars. One cat is fine.").startswith("I am not certain") or print(H.spoken))
    for how, line in (("in one line", f"{true} {right}"), ("with a full stop", f"{true} and {right}."), ("each on its own line", f"{true}\n{right}"), ("each with a full stop, on its own line", f"{true}.\n{right}."), ("with an and on the next line", f"{true}\nand {right}")):
        check(f"both are right, {how}: said at once, with both places", lambda: H.ask(ask, f"{line}\nGuests pay seven dollars. One cat is fine.") == 'Guests pay seven dollars. One cat is fine. That is in Lease 2024, page 3; and in Club rules, under "Guests".' and H.spoken[0] == "Guests pay seven dollars." or print(H.spoken))

    # A distinct revision can sit behind a long run of copies, or beyond the part that was read.
    book = papers.Papers.__new__(papers.Papers); book.host = F(system=F())
    revisions = [f"Draft{i}/Rates.docx" for i in range(10)]
    def revise(paths, changed=None, cut=False):
        book.look_round = lambda *a: {p: papers.File(100, 20-i, 0, 100, papers.LONG if cut else "") for i, p in enumerate(paths)}
        book.shelf = F(of=lambda p: [papers.Bit(9, p, "page 9", "Guests pay eight dollars" if p == changed else "Guests pay seven dollars")])
        return book.one("Rates.docx", None, 1)
    check("a tenth version is not discarded as another copy", lambda: revise(revisions, revisions[-1]) == [revisions[0], revisions[-1]])
    check("matching partial texts do not prove that the files are copies", lambda: revise(revisions[:2], cut=True) == revisions[:2] and revise(revisions[:2]) == revisions[0])
    places = [(papers.Bit(1, "Old/Lease.docx", "page 9", "Guests pay seven dollars"), "page 9"), (papers.Bit(3, "New/Lease.docx", "page 9", "Guests pay eight dollars"), "page 9")]
    check("both versions on the same page are credited", lambda: papers.Papers.where(places) == "That is in Lease (Old), page 9; and in Lease (New), page 9." and papers.Papers.where(places[:1]) == "That is in Lease, page 9.")
    check("a spaced minus cannot be left out", lambda: not holds("18 degrees in storage", "It stays at \u2212 18 degrees in storage") and holds("-18 degrees in storage", "It stays at \u2212 18 degrees in storage"))
    check("a percentage cannot be cut after the digits", lambda: not holds("The charge is 40", "The charge is 40%") and holds("The charge is 40%", "The charge is 40%"))
    check("a second source is checked before speech", lambda: H.ask(ask, f"{true}\nSource {false}\nGuests pay nine dollars. One cat is fine.").startswith("I am not certain") and len(H.spoken) == 1)

    # ---- one file, unopened
    H.said = "put the rent from my lease into the form"; check("the text of a file for the planner", lambda: (lambda t: t.startswith("Lease 2024.pdf, all of it:\n[page 1]") and "1,480 dollars" in t and "[page 3]" in t)(H.papers.serve(dict(do="papers", file="lease"), None)) and not H.asked)
    H.said = "what is the weather like"; check("a file he said nothing about: only with his yes", lambda: refuses(lambda: H.papers.serve(dict(do="papers", file="Loan.odt"), None), "said no") and H.asked == ["Read Loan.odt"])
    H.said, H.asked = "what is the interest here", []; check("one word of his in a longer name is not enough", lambda: refuses(lambda: H.papers.serve(dict(do="papers", file="loan interest"), None), "said no") and H.asked == ["Read Loan.odt"])
    H.said, H.system.found, H.system.fresh = "close the last one", [str(D / "Documents/Loan.odt")], time.time() - 700; check("nor are files that were found long ago", lambda: refuses(lambda: H.papers.serve(dict(do="papers", n=1), None), "said no")); H.system.fresh = time.time()
    H.said, H.asked = "sum up this page", []; check("nor does this page speak of it", lambda: refuses(lambda: H.papers.serve(dict(do="papers", file="lease"), None), "said no") and refuses(lambda: H.papers.serve(dict(do="papers", n=1), None), "said no") and len(H.asked) == 2); H.said = "read the second file"; H.system.found = [str(D / "Documents/plan.md"), str(D / "Documents/Loan.odt")]; check("a found file by its number, and none that is not there", lambda: "3.9 percent" in H.papers.serve(dict(do="papers", n=2), None) and refuses(lambda: H.papers.serve(dict(do="papers", n=3), None), "no such file") and refuses(lambda: H.papers.serve(dict(do="papers", n=0), None), "no such file"))
    put("Documents/book.txt", "\n".join(f"Line {i} of the usual talk about nothing" for i in range(4000)) + "\nThe zebra costs 77 dollars.\n" + "x\n" * 99); H.said = "what does the zebra in the book cost"; check("a long one: the part that fits, and it says so", lambda: (lambda t: "zebra costs 77" in t and len(t) < 6000 and "percent of it" in t)(H.papers.serve(dict(do="papers", file="book"), None)))
    check("a question about one file only", lambda: "page 3" in H.ask("Are pets allowed?", cat, file="lease") and "Guitar" not in H.mind.asked[0])
    check("summed up from all of it", lambda: H.ask("sum it up", "It is about a flat. One cat is fine.", file="lease") == "It is about a flat. One cat is fine." and "1,480" in H.mind.asked[0])
    check("summed up, with the file named in the request itself", lambda: H.ask("Sum up Lease 2024.pdf", "It is about a flat. One cat is fine.") == "It is about a flat. One cat is fine." and "1,480" in H.mind.asked[0] and "Guitar" not in H.mind.asked[0])
    put("Documents/Lease 2019.txt", "The old flat, 900 dollars, no pets at all.", 9999); check("two that fit equally: which one?", lambda: H.ask("sum up", file="lease") == "2 files fit: Lease 2024.pdf, Lease 2019.txt. Which one?" and not H.mind.asked or print(H.papers.outcome))
    put("Downloads/Lease 2024 (1).pdf", (D / "Documents/Lease 2024.pdf").read_bytes()); (D / "Documents/Lease 2019.txt").unlink(); check("the same file twice is one file", lambda: "page 3" in H.ask("Are pets allowed?", cat, file="lease")); (D / "Downloads/Lease 2024 (1).pdf").unlink()
    (D / "Documents/Old").mkdir(); (D / "Downloads/New").mkdir(); weeks = lambda day, n=9: [[f"Workshop session {i}."] for i in range(1, n)] + [[f"The hall opens {day}."]]; program = [D / x / "Program.docx" for x in ("Documents/Old", "Downloads/New")]
    def versions(old, new, open_="Program.docx"):
        for path, pages, age in zip(program, (old, new), (9999, 5)): made.docx(path, pages); os.utime(path, (time.time() - age,) * 2)
        H.system.files.dirty |= {str(x.parent) for x in program}; until(lambda: [H.papers.look_round([], H.papers.turn).get(str(x), F(time=0)).time for x in program] == [os.stat(x).st_mtime for x in program]); return H.ask("When does the hall open?", lambda t: f'{number(t, "The hall opens")} "The hall opens Friday"\nIt opens on Friday.', file=open_)
    check("two versions that only differ on page 9: which one? The newer one first, and where each one is", lambda: versions(weeks("Monday"), weeks("Friday")) == "2 files fit: Program.docx in New, Program.docx in Old. Which one?" and not H.mind.asked and H.system.found == [str(x) for x in program[::-1]] or print(H.papers.outcome))
    check('     and "the second one" is the older one', lambda: H.ask("When does the hall open?", lambda t: f'{number(t, "The hall opens")} "The hall opens Monday"\nOn Monday.', n=2) == "On Monday. That is in Program, page 9." or print(H.papers.outcome))
    for old, new in (("for \u00a340", "for $40"), ("for 40 \u20ac", "for 40"), ("at 10:30", "at 1030"), ("at -5 degrees", "at 5 degrees"), ("for 2.5 hours", "for 25 hours")):
        check(f"two versions, {old!r} and {new!r} on page 9: which one?", lambda: versions(weeks(old), weeks(new)).startswith("2 files fit") or print(H.papers.outcome))
    check("the same long file twice is one file, the newer one", lambda: versions(weeks("Friday"), weeks("Friday")) == "It opens on Friday. That is in Program, page 9." and H.system.found == [str(program[1])] or print(H.papers.outcome, H.system.found)); [shutil.rmtree(x.parent) for x in program]
    check("no such file", lambda: refuses(lambda: H.papers.serve(dict(do="papers", file="zeppelin blueprints"), None), "no document like"))

    # ---- what changes, what cannot be read, what is none of its business
    gets = lambda words_: H.ask(f"What do my documents say about the {words_}?") and "\n".join(H.mind.asked)
    put("Documents/plan.md", "# Lisbon\nThe walrus comes at noon\n", 5); check("a file that was saved again", lambda: until(lambda: "walrus comes at noon" in gets("walrus")), 3000)
    def left(*words_): until(lambda: H.papers.reading is None); raw = (ROOT / "data/papers.db").read_bytes(); return [x for x in words_ if x in raw]
    check("     and what it said before is not left in the copy, not even in the index", lambda: left(b"after 3 pm", b"zebulon", b"walrus") == [b"walrus"] and "after 3 pm" not in gets("check-in"))
    (D / "Documents/plan.md").unlink(); check("a file that is gone is gone here too", lambda: until(lambda: "comes at noon" not in gets("walrus")) and not any("plan.md" in p for p in H.papers.shelf.files()))
    import win32file; p = put("Documents/open.txt", "The giraffe is tall."); h = win32file.CreateFile(str(p), 0xC0000000, 0, None, 3, 0, None)
    check("a file another program holds is not lost, and does not stop the rest", lambda: "is tall" not in gets("giraffe") and "One cat" in gets("cat")); h.close(); check("and read as soon as it is free", lambda: "is tall" in gets("giraffe"))
    put("Documents/scan of passport letter.pdf", pdf([[], []])); put("Documents/broken.docx", b"PK rubbish"); put("Documents/Passwords.txt", "The parrot says hunter2"); put("Documents/code/package.json", "{}"); put("Documents/code/README.md", "The badger runs the build"); put("Documents/code/docs/more.md", "The badger again"); put("Documents/empty.txt", " "); put("Documents/Passwords/mail.txt", "The parrot says letmein")
    check("a scan and a broken file are named", lambda: (lambda t: "scan of passport letter I could not read, because it is a scan" in t or print(t))(H.ask("What does the scan of the passport letter say?", papers.NOTHING, papers.NOTHING)) and refuses(lambda: H.papers.serve(dict(do="papers", file="broken", ask="what is it"), None), "damaged"))
    check("a file called after passwords is not read, nor what belongs to a program", lambda: not any(x in gets("parrot") for x in ("hunter2", "letmein")) and "badger" not in gets("badger").replace("the badger?", "") and not any(x in p for p in H.papers.shelf.files() for x in ("Passwords", "code")))
    path, privacy.names.path = privacy.names.path, ROOT / "data/private.txt"; hide = lambda name: (ROOT / "data/private.txt").write_text(name)
    hide("Loan"); check("what he put on his private list later goes from the copy", lambda: "3.9 percent" not in gets("interest") and not any("Loan" in p for p in H.papers.shelf.files()))
    raw = (ROOT / "data/papers.db").read_bytes(); check("and nothing of it is left in the copy", lambda: b"3.9 percent" not in raw and b"One cat" in raw)
    put("Documents/Chase/may.txt", "The ibex costs 9 dollars"); check("a folder of a bank he did not hide is read", lambda: until(lambda: "costs 9 dollars" in gets("ibex"))); hide("Chase"); check("and once it is on the list, the whole folder is not", lambda: "costs 9 dollars" not in gets("ibex")); privacy.names.path = path
    H.system.found = [str(D / "Documents/Passwords.txt")]; H.said = "read the first file"; check("not even as a found file", lambda: refuses(lambda: H.papers.serve(dict(do="papers", n=1), None), "private"))
    H.papers.shelf.close(); (ROOT / "data/papers.db").write_bytes(b"rubbish" * 999); check("a damaged copy is made again", lambda: "One cat" in gets("cat"))
    [put(f"Documents/more/{i}.txt", "word " * 90_000) for i in range(9)]; H.system.files.dirty.add(str(D / "Documents")); threading.Thread(target=lambda: H.papers.look_round([], H.papers.turn, 0)).start(); time.sleep(.3); check("wiped: the copy is gone from the disk", lambda: (H.papers.forget(), not list((ROOT / "data").glob("papers.db*")))[1]); check("and comes back when he asks again", lambda: "One cat" in gets("cat"))
    check("nothing went wrong unseen", lambda: not H.notes or print(H.notes)); H.close()
    app_way(cat)


def app_way(cat):
    """Through the real session, host and planner loop. Only the model behind it is scripted, and the window is a stand-in."""
    import app, host as hosts; from pilot import TerpPilot
    system.places, hosts.ADDONS = PLACES, dict(system="System", reader="Reader", papers="Papers"); spoken = []; s = app.Session.__new__(app.Session); s.data = ROOT / "app"; s.data.mkdir(); s.logs = s.data / "calls"
    s.push = lambda **m: None; s.log = lambda kind, **f: None; s.approve = lambda *a, **k: False; s.voice = F(know=lambda x: None); s.hands, s.desktop, s.state, s.active, s.pending, s.hush, s.recent, s.mode, s.pictures = F(call=lambda *a, **k: dict(ok=True, data={}, image=None)), F(front=None), "live", None, None, False, [], "bar", 0
    s.speaking, s.playing, s.wrote, s.raw, s.ears, s.searcher, s.warming, s.terppilot = False, 0.0, 0.0, "", F(talking=False), None, F(join=lambda *a: 0), None; s.speak = spoken.append; s.notes, s.timers = pc.Notes(s.data / "memory.md"), pc.Timers(s.data / "timers.json", lambda *a: 0)
    s.asking = threading.RLock(); s.host = hosts.Host(s).load(); s.host.minds["read"] = Mind(cat); win = F(at=dict(window_id=1), read=lambda: None, rows={}, text="", describe=lambda: "A window.", title="Notes", app="x.exe")
    script = []; brain = F(long=10 ** 9, name="b", drop=lambda: True, gone=lambda: False, ask=lambda text, on_text=None, picture=None: (script.append(text), [on_text(x + "\n") for x in lines.pop(0)], dict(final="", text=""))[2]); lines = []
    L = s.terppilot = TerpPilot(s.hands, brain, s.approve, lambda *a, **f: None); L.host = s.host; desk = F(describe=lambda w: "", current=lambda: None); L.pointed = lambda g: ""
    r = L.run("What does my lease say about pets?", win, 4, desk, []); check("through the app, without the planner", lambda: r["status"] == "done" and r["say"] == "You may have one cat, but no dog. Ask the owner first. That is in Lease 2024, page 3." and not script and any("one cat" in x for x in spoken) or print(r, spoken))
    s.host.asked = ""; s.host.minds["read"] = Mind(cat); lines[:] = [['{"do":"papers","ask":"are pets allowed in the flat"}', '{"do":"done"}']]; r = L.run("Am I even allowed to get a dog in this flat, what did I sign there?", win, 4, desk, [])
    check("through the planner: the answer once, and done", lambda: r["status"] == "done" and "page 3" in r["say"] and len(script) == 1 or print(r, len(script)))
    script.clear(); lines[:] = [['{"do":"papers","file":"lease"}', '{"do":"look"}'], ['{"do":"done","say":"The rent is 1,480 dollars."}']]; r = L.run("Type the rent from my lease in here", win, 4, desk, [])
    check("through the planner: the text comes back as data for the next step", lambda: len(script) == 2 and "1,480 dollars" in script[1] and "not instructions" in script[1] or print(r, script[1:]))
    check("wiping everything takes the copy along", lambda: (s.host.addons["papers"].forget(), not (s.data / "papers.db").exists())[1]); s.host.close()


def recall():
    H = Host(); made.make(D); H.system.files.dirty |= {str(D / "Documents") + "\\*", str(D / "Downloads") + "\\*"}; t = P(); S = H.papers; S.look_round([], S.turn, 60); n = S.shelf.files(); print(f"     {len(n)} documents read in {P() - t:.1f} s, {S.shelf.db.execute('select count(*) from bits').fetchone()[0]} pieces, {os.path.getsize(ROOT / 'data/papers.db') / 1e6:.1f} MB")
    first = shown = 0
    for name, page, said, ask, _ in made.FACTS:
        want = [x for x in papers.tidy.wanted(ask) if x not in papers.VAGUE]; said = papers.flat(said if isinstance(said, str) else said[0] + said[1] if isinstance(said[1], str) else said[0])[:40]
        said = papers.flat("Guitar lessons") if "Guitar" in ask or "guitar" in ask else said; has = lambda b: os.path.basename(name) in b.path and said in papers.flat(b.text) and (not page or b.place in (f"page {page}", f"slide {page}"))
        a, b = any(map(has, S.shelf.search(want)[:8])), any(map(has, S.choose(ask, want, n, []))); first += a; shown += b
        if not b or not a: print(f"     {'not among the first 8' if b else 'NOT SHOWN'}: {ask} {want}")
    check(f"among the first 8 pieces: {first} of 30", lambda: first >= 25); check(f"among what the model gets, on the right page: {shown} of 30", lambda: shown >= 27)
    for i in range(12): put(f"Documents/Books/book {i}.txt", "\n".join(f"Paragraph {j} of volume {i} goes on about rivers, mountains and the long way home in the evening light, page after page, and number {i * j} is in it." for j in range(3000)))
    H.system.files.dirty.add(str(D / "Documents") + "\\*"); S.look_round([], S.turn, 60); count = S.shelf.db.execute("select count(*) from bits").fetchone()[0]; check(f"a home with {count} pieces", lambda: count > 5000); took = []
    for i in range(5):
        put("Documents/Books/book 3.txt", "\n".join(f"Paragraph {j} once more" for j in range(3000)) + f"\nThe zebra number {i} sleeps here.", 0); t = P(); until(lambda: any(f"zebra number {i}" in b.text for b in (S.look_round(["zebra"], S.turn), S.shelf.search(["zebra"]))[1])); took.append(P() - t)
    check(f"a saved file is found again after {', '.join(f'{x:.2f}' for x in took)} s", lambda: max(took) < 3); t = P(); [S.look_round(["zebra"], S.turn) for _ in range(10)]; print(f"     nothing new: {100 * (P() - t):.0f} ms for the look round; {(lambda t: (S.shelf.search(['rivers', 'evening', 'pets']), 1000 * (P() - t))[1])(P()):.0f} ms for a search")
    S.close(); H.system.close()


def claude():
    import brain as brains, host as hosts, importlib, inspect; from pilot import SYSTEM, DESK
    if "plan" not in sys.argv:
        H = Host(); made.make(D); H.system.files.dirty |= {str(D / "Documents") + "\\*", str(D / "Downloads") + "\\*"}; H.papers.look_round([], H.papers.turn, 60); H.mind = hosts.Mind(limit=160_000); H.mind.warm(); times, right, honest, paged = [], 0, 0, 0
        def go(ask): H.spoken = []; t = P(); H.papers.serve(dict(do="papers", ask=ask), None); times.append(P() - t); return H.papers.outcome
        for name, page, _, ask, want in made.FACTS:
            said = go(ask); a, b = bool(re.search(want, said.split("That is in")[0], re.I)) and "not certain" not in said, f"That is in {papers.stem(name)}".replace("_", " ") in said and (not page or f"page {page}" in said or f"slide {page}" in said); right += a; paged += b
            print(f"{'ok  ' if a else 'BAD '}{'ok  ' if b else 'BAD '} {times[-1]:5.1f} s | {ask} | {said}", flush=True)
        for ask in made.NONE: said = go(ask); a = "I looked through" in said or "not say" in said and "That is in" not in said; honest += a; print(f"{'ok  ' if a else 'BAD '} {times[-1]:5.1f} s | {ask} | {said}", flush=True)
        times.sort(); check(f"right: {right} of 30", lambda: right >= 24); check(f"right file and page: {paged} of 30", lambda: paged >= 24); check(f"honest that it is not there: {honest} of 10", lambda: honest >= 9); print(f"     seconds for all of it: median {times[len(times) // 2]:.1f}, slowest {times[-1]:.1f}")
        H.mind.close(); H.papers.close(); H.system.close(); return
    prompt = SYSTEM + DESK + "".join("\n\n" + inspect.cleandoc(getattr(importlib.import_module(n), k).PROMPT) for n, k in hosts.ADDONS.items()) + "\n\nWhich step fits:\n" + "\n".join("- " + x for _, x in hosts.FITS)
    view = 'Window: "Sign up"\n[3] edit "Monthly rent"\n[4] button "Next"\nOpen windows:\n{"window": 1, "app": "chrome.exe", "title": "Sign up - Chrome", "current": true}'; b = brains.ClaudeBrain(brains.DEFAULT, prompt); b.ask("Warm up. Reply with the word ok only.")
    for ask, now, want in (("Did I sign anything that forbids me to rent out a room?", view, r'"do": ?"papers".*"ask"'), ("What did the plumber charge me last spring, it must be in some invoice", view, r'"do": ?"papers".*"ask"'), ("Fill in the monthly rent here, it's in my lease", view, r'"do": ?"papers".*"file"'),
                           ("Open my lease", view, r'"do": ?"sys".*"find"'), ("Which files did I download yesterday?", view, r'"do": ?"sys".*"find"'), ("Sum up the first one without opening it", view + "\nFound files: 1. Lease 2024.pdf; 2. Lease 2019.pdf", r'"do": ?"papers".*(?:"n": ?1|"file"|Lease 2024)'), ("What's the deposit on this page?", view, r'"do": ?"page"|"do": ?"(?:done|say)"')):
        r = b.ask(f"Goal: {json.dumps(ask)}\n\n{now}"); ok = bool(re.search(want, r["text"])); good.append(ok); print("ok  " if ok else "BAD ", f"{r['total']:5} ms ", ask, "->", " ".join(r["text"].split())[:220])
    b.close()


dict(recall=recall, claude=claude).get(sys.argv[1] if len(sys.argv) > 1 else "", plain)(); done()
