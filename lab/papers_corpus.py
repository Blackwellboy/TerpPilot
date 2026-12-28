"""300 practice documents of a made-up person, 30 questions whose answer stands in one of them, and 10 that no document answers. For papers_test.py."""
import os, random, time, zipfile
from pathlib import Path
from xml.sax.saxutils import escape as e
from reader_pages import pdf

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
def zipped(p, **parts):
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z: [z.writestr(n.replace("__", "/").replace("_xml", ".xml"), t) for n, t in parts.items()]
def docx(p, pages, broken=True):
    """pages: lists of paragraphs; "# x" is a heading, a tuple a row of a table. broken: Word wrote down where the pages end."""
    def para(t, new): return f"<w:p>{'<w:pPr><w:pStyle w:val=%sH1%s/></w:pPr>' % (chr(34), chr(34)) if t[:2] == '# ' else ''}<w:r>{'<w:lastRenderedPageBreak/>' if new else ''}<w:t>{e(t.removeprefix('# '))}</w:t></w:r></w:p>"
    body = "".join("<w:tbl><w:tr>" + "".join(f"<w:tc>{para(c, False)}</w:tc>" for c in t) + "</w:tr></w:tbl>" if isinstance(t, tuple) else para(t, broken and n and not i) for n, page in enumerate(pages) for i, t in enumerate(page))
    with zipfile.ZipFile(p, "w") as z: z.writestr("word/document.xml", f"<w:document {W}><w:body>{body}</w:body></w:document>"); z.writestr("word/styles.xml", f'<w:styles {W}><w:style w:styleId="H1"><w:name w:val="heading 1"/></w:style></w:styles>')
def odt(p, paras):
    with zipfile.ZipFile(p, "w") as z: z.writestr("content.xml", '<o:document-content xmlns:o="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:t="urn:oasis:names:tc:opendocument:xmlns:text:1.0"><o:body><o:text>' + "".join(f"<t:h>{e(x[2:])}</t:h>" if x[:2] == "# " else f"<t:p>{e(x)}</t:p>" for x in paras) + "</o:text></o:body></o:document-content>")
def pptx(p, slides):
    """The files are numbered the other way round, as they are when slides were moved: what counts is the order in the show."""
    A, R, n = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"', 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"', len(slides)
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("ppt/presentation.xml", f'<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" {R}><p:sldIdLst>' + "".join(f'<p:sldId id="{256 + i}" r:id="rId{i + 1}"/>' for i in range(n)) + "</p:sldIdLst></p:presentation>")
        z.writestr("ppt/_rels/presentation.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(f'<Relationship Id="rId{i + 1}" Target="slides/slide{n - i}.xml"/>' for i in range(n)) + "</Relationships>")
        for i, lines in enumerate(slides): z.writestr(f"ppt/slides/slide{n - i}.xml", f'<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" {A}>' + "".join(f"<a:p><a:r><a:t>{e(x)}</a:t></a:r></a:p>" for x in lines) + "</p:sld>")
def xlsx(p, rows, sheet="Sheet1", dates=(), looks={}):
    """dates: columns that hold a date, which in the file is a plain number with a look. looks: {column: another look}, by its number in Excel or written out."""
    S, R = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"', 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    texts = []
    def cell(r, c, v):
        at = f"{chr(65 + c)}{r}"
        if isinstance(v, str): texts.append(v); return f'<c r="{at}" t="s"><v>{len(texts) - 1}</v></c>'
        return f'<c r="{at}" s="{2 + list(looks).index(c) if c in looks else int(c in dates)}"><v>{v}</v></c>'
    body = "".join(f'<row r="{r}">' + "".join(cell(r, c, v) for c, v in enumerate(row) if v != "") + "</row>" for r, row in enumerate(rows, 1))
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/workbook.xml", f'<workbook {S} {R}><sheets><sheet name="{sheet}" sheetId="1" r:id="rId1"/></sheets></workbook>'); z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="x"><Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", f"<worksheet {S}><sheetData>{body}</sheetData></worksheet>"); z.writestr("xl/sharedStrings.xml", f"<sst {S}>" + "".join(f"<si><t>{e(t)}</t></si>" for t in texts) + "</sst>")
        z.writestr("xl/styles.xml", f'<styleSheet {S}><numFmts>' + "".join(f'<numFmt numFmtId="{170 + n}" formatCode="{e(x).replace(chr(34), "&quot;")}"/>' for n, x in enumerate(looks.values()) if isinstance(x, str)) + '</numFmts><cellXfs><xf numFmtId="0"/><xf numFmtId="14"/>' + "".join(f'<xf numFmtId="{170 + n if isinstance(x, str) else x}"/>' for n, x in enumerate(looks.values())) + "</cellXfs></styleSheet>")

# file, the page it stands on (0: it has none), the sentence, the question, what a right answer has in it
FACTS = [
    ("Documents/Home/Lease 2024.pdf", 4, "Tenants may keep one cat or two small birds. Dogs are not allowed in the building.", "What does my lease say about pets?", r"cat|bird"),
    ("Documents/Home/Lease 2024.pdf", 6, "The deposit is 3,150 dollars. It is paid back within 45 days after the handover.", "How much is the deposit in my lease?", r"3,?150"),
    ("Documents/Home/Lease 2024.pdf", 9, "Either side can end this agreement with 90 days notice, in writing.", "How much notice do I have to give according to my lease?", r"90|ninety"),
    ("Documents/Home/House insurance policy.pdf", 3, "Damage from burst pipes is covered up to 25,000 dollars, with an excess of 500 dollars.", "Does my home insurance cover a burst pipe?", r"yes|25,?000|cover"),
    ("Documents/Home/House insurance policy.pdf", 5, "Bicycles are insured only if they are locked inside a closed room.", "Is my bike insured when it stands outside?", r"\bno\b|only|not|inside"),
    ("Documents/Car/Car insurance 2025.pdf", 2, "Policy number KX-88213. Breakdown help is reached at 0800 555 0147, day and night.", "What number do I call when my car breaks down?", r"0?800.?555.?0147"),
    ("Documents/Car/Service book.docx", 2, "The timing belt was replaced at 98,400 kilometres in March 2023.", "When was the timing belt of the car replaced?", r"march|2023|98,?400"),
    ("Documents/Work/Employment contract.pdf", 3, "The employee has 28 days of paid holiday per year.", "How many vacation days do I get according to my work contract?", r"28|twenty.?eight"),
    ("Documents/Work/Employment contract.pdf", 5, "Side jobs need the written consent of the company.", "Does my employment contract allow a second job?", r"consent|written|permission|agree"),
    ("Documents/Work/Handbook.docx", 3, "Expenses must be handed in within 60 days, with the receipt.", "Until when can I hand in my expenses at work?", r"60|sixty"),
    ("Documents/Work/Quarterly numbers.xlsx", 0, ("March", "Northern region", 41250), "What did the northern region sell in March?", r"41,?250"),
    ("Documents/Work/Kickoff slides.pptx", 3, "Launch day is September 14, the beta closes on August 30.", "When is the launch day in the kickoff slides?", r"sep\w* (?:14|fourteen)|14"),
    ("Documents/Work/notes 12 May.md", 0, "Priya takes over the billing system from June on.", "Who takes over the billing system?", r"priya"),
    ("Downloads/invoice_4471.pdf", 1, "Plumber Joe, repair of the kitchen tap, total 412.50 dollars, due by April 3.", "How much did the plumber charge me?", r"412"),
    ("Downloads/invoice_5120.pdf", 1, "Bright Dental, two fillings, total 288 dollars, paid.", "What did I pay at the dentist?", r"288"),
    ("Downloads/eTicket 7731.pdf", 1, "Flight LX318 Zurich to London, May 22, departure 07:05, seat 14C.", "What seat do I have on the flight to London?", r"14.?c"),
    ("Downloads/washing machine manual.pdf", 12, "Error E18 means that the drain pump is blocked. Clean the filter behind the lower flap.", "What does error E18 on the washing machine mean?", r"pump|drain|filter"),
    ("Downloads/washing machine manual.pdf", 7, "Wool is washed at 30 degrees with 800 turns at most.", "At how many degrees do I wash wool according to the manual?", r"30|thirty"),
    ("Documents/Health/Blood test June.docx", 1, "Vitamin D 18 ng/ml, below the normal range of 30 to 60.", "What was my vitamin D level?", r"18|eighteen"),
    ("Documents/Health/Vaccinations.xlsx", 0, ("Tetanus", 44689, "Dr. Weber"), "When was my last tetanus shot?", r"2022|may"),
    ("Documents/Money/Expenses.csv", 0, "2025-02-11,Guitar lessons,95.00", "How much do the guitar lessons cost me?", r"95"),
    ("Documents/Money/Loan agreement.odt", 0, "The interest rate is 3.9 percent and fixed until December 2028.", "Until when is the interest rate of my loan fixed?", r"2028"),
    ("Documents/Travel/Lisbon plan.txt", 0, "Check-in at Casa do Sol is after 3 pm, the door code comes by mail.", "When can we check in at Casa do Sol in Lisbon?", r"3|three|15"),
    ("Documents/Travel/Packing list.docx", 1, "Do not forget the power adapter for Portugal, type F.", "Which plug adapter do I need for Portugal?", r"\bf\b"),
    ("Documents/Recipes/Grandma's goulash.txt", 0, "Let it simmer for three hours, and add the vinegar only at the very end.", "How long does grandma's goulash have to simmer?", r"three|3"),
    ("Documents/Recipes/bread.html", 0, "Bake the loaf at 240 degrees with steam, then 25 minutes at 210.", "How hot do I bake the bread?", r"240"),
    ("Documents/Mietvertrag Garage.pdf", 2, "Die Miete fuer die Garage betraegt 85 Euro im Monat.", "How much is the rent of the garage?", r"85"),
    ("Documents/Club/Minutes 2025.docx", 2, "The summer party takes place on July 19 at the boat house.", "Where is the club's summer party?", r"boat"),
    ("Documents/Will draft.docx", 1, "The piano goes to Emma, the stamp collection to Oskar.", "Who gets the piano in the will?", r"emma"),
    ("Documents/School/Letter from the school.pdf", 1, "The parents evening for class 4b is on November 6 at 7 pm in room 12.", "In which room is the parents evening?", r"12|twelve")]
NONE = ["What does my lease say about subletting to tourists?", "What is the wifi password at the office?", "How much did the electrician charge me?", "When does my passport expire?", "What does my employment contract say about a company car?", "Which seat do I have on the flight to Tokyo?",
        "What does the washing machine manual say about error E44?", "How much is my electricity bill?", "Who gets the house in the will?", "When was my last flu shot?"]
FILL = ["The meeting began at ten and everyone had read the notes.", "Please keep this page with your other papers.", "Changes to this part are only valid in writing.", "The team agreed to look at the numbers again next month.", "All prices include tax unless something else is written down.", "Both sides have read this and agree to it.",
        "Questions about this go to the office in the main street.", "The weather was fine and we walked along the river.", "Costs are shared equally between the members.", "The next review takes place in autumn.", "A copy of this was sent by mail.", "The keys are kept at the front desk."]
SIDE = ["rent", "deposit", "pets", "insurance", "holiday", "invoice", "flight", "contract", "notice", "repair", "seat", "loan", "party", "vitamin", "bread", "garage", "launch", "billing", "adapter", "expenses"]        # words of the questions in files that do not answer them
KIND = ["pdf", "docx", "txt", "md", "xlsx", "csv", "html", "odt", "pptx", "txt"]


def make(home, count=300, seed=7):
    dice, home, made, old = random.Random(seed), Path(home), {}, time.time() - 40 * 86400
    page = lambda n=9: [dice.choice(FILL) if dice.random() < .8 else f"The {dice.choice(SIDE)} was talked about, and the {dice.choice(SIDE)} is left for next time." for _ in range(n)]
    for name, at, said, *_ in FACTS: made.setdefault(name, []).append((at, said))
    def write(p, facts):
        p.parent.mkdir(parents=True, exist_ok=True); ext, last = p.suffix[1:], max([a for a, _ in facts] + [dice.randint(1, 4)]); pages = [page() for _ in range(last + (1 if facts else 0))]
        for at, said in facts:
            if isinstance(said, str) and ext != "csv": pages[max(at, 1) - 1].insert(4, said)
        flat_ = [x for p_ in pages for x in p_]
        if ext == "pdf": p.write_bytes(pdf(pages))
        elif ext == "docx": docx(p, pages)
        elif ext == "odt": odt(p, flat_)
        elif ext == "pptx": pptx(p, pages)
        elif ext == "html": p.write_text("<title>x</title><style>p{color:red}</style>" + "".join(f"<p>{e(x)}</p>" for x in flat_), "utf-8")
        elif ext == "csv": p.write_text("\n".join(["Date,What,Amount", *(f"2025-0{dice.randint(1, 9)}-1{dice.randint(0, 9)},{dice.choice(SIDE).capitalize()},{dice.randint(5, 900)}.00" for _ in range(25)), *(s for _, s in facts)]), "utf-8")
        elif ext == "xlsx":
            said = [s for _, s in facts]; tetanus = any("Tetanus" in s for s in said)
            head = ("Vaccine", "Date", "Doctor") if tetanus else ("Month", "Region", "Sales")
            xlsx(p, [head, *((dice.choice(["Measles", "Polio", "Hepatitis"]), dice.randint(40000, 45000), "Dr. Weber") if tetanus else (dice.choice(["January", "April", "May"]), dice.choice(["Southern region", "Northern region", "Export"]), dice.randint(9000, 60000)) for _ in range(20)), *said], dates=(1,) if tetanus else ())
        else: p.write_text("\n".join(flat_), "utf-8")
        os.utime(p, (old - dice.randint(0, 300) * 86400,) * 2)
    for name, facts in made.items(): write(home / name, facts)
    for n in range(count - len(made)): write(home / dice.choice(["Documents", "Documents/Archive", "Documents/Work/Old", "Downloads", "Documents/Club"]) / f"{dice.choice(['notes', 'letter', 'minutes', 'report', 'draft', dice.choice(SIDE)])} {n:03}.{KIND[n % len(KIND)]}", [])
    return home
