"""Dictation into one box of a form: which box it is, by its name, and what is written there.

    python lab/formboxes_test.py            no window and no model
"""
from here import LAB, ROOT
import os, sys, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import dictate, formboxes, styles, styles_test, tongue
from styles import kept
bad, n = [], 0


def check(name, got, want=True):
    global n
    n += 1; ok = got == want
    if not ok: bad.append(name); print("FAIL ", name, "\n        got ", repr(got), "\n        want", repr(want), flush=True)


NAMES = dict(
    email="Email|E-mail address *|Your email (required)|Email:|Enter your email address|What is your email address?|Work email|Confirm email|Email, required|E-Mail-Adresse|Email: we never share it|Email for the receipt",
    contact="Email or phone|Phone, email, or username|Email address or phone number|Email / Username|Username or email address", people="To|Cc|Bcc|To recipients|Recipients",
    web="Website|Website URL|URL|Link|Your website (optional)|Web address|LinkedIn profile URL", phone="Phone|Phone number|Mobile|Mobile phone number *|Telephone|Contact phone|Tel.", user="Username|User name|Login",
    number="Quantity|Qty|Age|How many guests?|Number of guests", amount="Amount|Price|Total amount|Unit price|Budget", date="Date|Due date|Start date|Date of birth|Deadline|Birthday",
    title="Subject|Title|Add title|Add a title|Email subject|Subject line|Issue title|Post title|Title of the project|Betreff|Asunto|Untitled document title|Message subject", tags="Tags|Add tags|Tags, separated by commas|Keywords|Hashtags",
    file="File name:|File name|Filename|New file name", name="Name|Full name|First name|Last name *|Your name|Name of the project|Project name|Display name|Name on card|Company name", line="City|Street address|Address|Address line 2|Postal code|ZIP code|Company|Location|Order number",
    commit='Commit message|Message (Ctrl+Enter to commit on "main")|Message (Enter to commit)')
# Boxes that only sound like one of these. Sentences go in there, and they stay as they were said.
OTHERS = ("Message|Your message|Email message|Email body|Message body|Email signature|Emails we sent you last year|Message Email|Message #title|Message @Name|Message to Date|Reply|Reply to email|Reply by phone|Comment|Comments|Add a comment|Leave a comment|Write an email|Compose email|Description|Notes|Notes about the date|"
          "Tell us your name and why you came|Describe the title|Ask about the price|Do you want emails?|Why this date?|Bio|About you|Feedback|Page 1 content|Text editor|app.py, Editor Group 1|names.py, Editor Group 1|Write your prompt to Claude|Ask anything|What's happening?|Start a post|Body|Details|Answer|Up to date news|Update|Pricelist|Titled works|Emailing|Phonebook entries|Nameless|"
          "Email subject and body|Extended description|Write a caption|Terms|"
          "Today's thoughts||***|Commit to change?|Are you ready to commit?")
SAID = [("Email", said, want) for said, want in {"Sam dot Lee at Example dot com.": "sam.lee@example.com", "sam dot lee at example dot com": "sam.lee@example.com", "Sam.Lee@Example" ".com.": "sam.lee@example.com", "S-A-M at example dot com.": "sam@example.com", "My email is sam underscore lee at example dot com.": "sam_lee@example.com", "Sam dash Lee at mail dot example dot com": "sam-lee@mail.example.com",
        "Sam at example dot co dot uk.": "sam@example.co.uk", "Dot at example dot com.": "dot@example.com", "Sam plus news at example dot com.": "sam+news@example.com", "Sam 22 at example.com.": "sam22@example.com", "Sam twenty two at example.com.": "sam22@example.com", "Sam dot Lee, at example dot com, all lower case.": "sam.lee@example.com",
        "Send it to Sam at example dot com.": "Send it to Sam at example dot com", "Look at me at example.com.": "Look at me at example.com", "We meet at noon.": "We meet at noon", "Same as before.": "Same as before", "Contact Sam at example.com.": "Contact Sam at example.com", "Sam at home.": "Sam at home", "Is it sam@example.com?": "Is it sam@example.com?",
        "I have none. Please call me. Any day is good.": "I have none. Please call me. Any day is good."}.items()]
SAID += [("To", said, want) for said, want in {"Anna Bell.": "Anna Bell", "Sam at example dot com and Lee at example dot com.": "sam@example.com, lee@example.com", "sam@example.com, lee@example.com.": "sam@example.com, lee@example.com", "Sam and Lee.": "Sam and Lee"}.items()]
SAID += [("Phone", said, want) for said, want in {"Five fifty-five, one two three four.": "555 1234", "Oh one seven one, twenty three forty five.": "0171 2345"}.items()]
SAID += [("Email or phone", said, want) for said, want in {"Sam at example dot com.": "sam@example.com", "555 123 4567.": "555 123 4567", "Either one.": "Either one", "Sam underscore Lee.": "Sam_Lee"}.items()]
SAID += [("Website", said, want) for said, want in {"Example dot com.": "example.com", "Example dot com slash Docs.": "example.com/docs", "W W W dot example dot com.": "www.example.com", "https colon slash slash example dot com slash a.": "https://example.com/a", "HTTPS://Example.com/Docs.": "https://example.com/Docs", "My Company dot com.": "mycompany.com",
        "Look at example dot com.": "Look at example dot com", "It is not up yet.": "It is not up yet", "None.": "None", "See the blue one at example.com.": "See the blue one at example.com", "Version 3.5.": "Version 3.5"}.items()]
SAID += [("Phone", said, want) for said, want in {"555-123-4567.": "555-123-4567", "(555) 123 4567.": "(555) 123 4567", "five five five, one two three four.": "555 1234", "Double five five one two three four": "5551234", "plus four four two oh seven nine four six": "+4420" + "7946", "My number is 555 1234.": "555 1234", "555 1234 extension 12.": "555 1234 ext. 12", "5 5 5 1 2 3 4": "5551234",
        "one eight hundred, five five five, one two one two": "1 800 555 1212", "plus forty four, twenty, seven nine four six": "+44 20 7946",
        "Call me at five.": "Call me at five", "Five.": "Five", "Two or three.": "Two or three", "After six, please.": "After six, please", "The one on the card.": "The one on the card", "Double trouble.": "Double trouble", "I have two phones.": "I have two phones"}.items()]
SAID += [(label, said, want) for label, said, want in (("Quantity", "Twenty five.", "25"), ("Quantity", "Three.", "3"), ("Quantity", "One hundred and five.", "105"), ("Quantity", "Two thousand five hundred", "2500"), ("Quantity", "1,200.", "1200"), ("Quantity", "A dozen.", "A dozen"), ("Quantity", "Five or six.", "Five or six"), ("Quantity", "Two lamps.", "Two lamps"), ("Quantity", "Two point five.", "2.5"),
        ("Quantity", "Twenty twenty.", "Twenty twenty"), ("Quantity", "Minus three.", "-3"), ("Amount", "$1,200.50.", "$1,200.50"), ("Amount (USD)", "$1,200.50.", "1200.50"), ("Amount (USD)", "Twelve hundred dollars.", "1200"), ("Amount (USD)", "Twenty euros.", "Twenty euros"), ("Amount ($)", "Two dollars and five cents.", "2.05"), ("Price in EUR", "20 euros.", "20"), ("Discount (%)", "20 percent.", "20"),
        ("Price", "Nineteen ninety nine.", "19.99"), ("Price", "Twelve fifty.", "Twelve fifty"), ("Quantity", "Nineteen ninety nine.", "Nineteen ninety nine"), ("Street address", "Twelve Oak Street, apartment 4.", "12 Oak Street, apartment 4"), ("Street address", "Twenty-five Hill Road.", "25 Hill Road"), ("Address", "Seven Sisters Road 12.", "Seven Sisters Road 12"), ("Address", "Eight Mile Road.", "Eight Mile Road"), ("Address", "One Hyde Park Place.", "One Hyde Park Place"), ("Company", "Twelve Oak.", "Twelve Oak"), ("Price", "Too much.", "Too much"), ("Price", "It depends. Call me and we talk about it.", "It depends. Call me and we talk about it."))]
SAID += [(label, said, want) for label, said, want in (("Date (DD/MM/YYYY)", "December 25th, 2026.", "25/12/2026"), ("Date (MM/DD/YYYY)", "The 3rd of May 1990.", "05/03/1990"), ("Date (YYYY-MM-DD)", "Friday, December 25, 2026.", "2026-12-25"), ("Date (D.M.YYYY)", "5 May 2026", "5.5.2026"), ("Date (DD/MM/YYYY)", "5/12/2026.", "5/12/2026"), ("Date (DD/MM/YYYY)", "February 30, 2026.", "February 30, 2026"),
        ("Date (DD/MM/YYYY)", "Tomorrow.", "Tomorrow"), ("Date (DD/MM/YYYY)", "May 5.", "May 5"), ("Due date", "December 25th, 2026.", "December 25th, 2026"), ("Due date", "Next Friday.", "Next Friday"))]
SAID += [(label, said, want) for label, said, want in (("Name", "John Smith.", "John Smith"), ("Full name", "John Smith Jr.", "John Smith Jr."), ("Name of the project", "Blue lamp.", "Blue lamp"), ("Name", "Who knows?", "Who knows?"), ("Company", "Acme Inc.", "Acme Inc."), ("Address", "12 Oak Street\nBerlin.", "12 Oak Street\nBerlin"), ("Subject", "Meeting on Friday.", "Meeting on Friday"), ("Subject", "Are you there?", "Are you there?"),
        ("Subject", "The lamp. It blinks.", "The lamp. It blinks"), ("Title", "At 3 p.m.", "At 3 p.m."), ("Title", "Done!", "Done!"), ("Title", "And then...", "And then..."), ("Tags", "Lamp, blue, Berlin.", "Lamp, blue, Berlin"), ("Username", "Sam underscore Lee.", "Sam_Lee"), ("Username", "Rainbow Dash.", "Rainbow Dash"), ("File name:", "Report underscore final dot docx.", "Report_final.docx"), ("File name:", "Budget 2026 dot XLSX.", "Budget 2026.xlsx"),
        ("File name:", "Dot com years.", "Dot com years"), ("File name:", "The polka dot shirt.", "The polka dot shirt"), ("Commit message", "Fix the lamp.", "Fix the lamp"), ("Commit message", "Fix the lamp.\n\nIt was broken. Now it is not.", "Fix the lamp\n\nIt was broken. Now it is not."), ("Commit message", "Fix the lamp. It was broken.", "Fix the lamp. It was broken."))]
LINES = {"  // loop": " loop", "// ": " ", "# ": " ", "#": "", "x = 1  # the": "the", "f(); // so": " so", "/* ": " ", " * a": " a", "-- all": " all", "<!-- ": " ", '    """': "", "x = 1\n# two": " two",
         "a // b": None, "len(a) // ": None, 'u = "https://': None, "https://": None, "#include": None, "#!/bin/sh": None, 's = "a  # b': None, "i--": None, "--count": None, "a * b": None, "*p = ": None, "x = 1": None, "": None, "# one\nx = ": None, "color: #fff": None}


def rules():
    form, put = formboxes.form, lambda label, said: formboxes.put(said, formboxes.form(label), styles.unstopped)
    for kind, names in NAMES.items():
        for label in names.split("|"): check(f"{label!r} is a box for {kind}", form(label).split(" ")[0], kind)
    for label in OTHERS.split("|"): check(f"{label!r} is a box like any other", form(label), "")
    for label, said, want in SAID: check(f"{label}: {said}", put(label, said), want); check(f"{label}, twice: {said}", put(label, want), want)
    check("a box that turns a number up and down takes digits only", [formboxes.put(x, form("Guests", "Spinner"), styles.unstopped) for x in ("Twenty.", "$20.", "Two or three.")], ["20", "20", "Two or three"])
    check("a cell: a postcode keeps its zero, and pounds can be a weight", [formboxes.amount(x, sheet=True) for x in ("02139", "180 pounds", "0.5", "$1,200", "fifty percent")], ["", "", "0.5", "$1200", "50%"])
    check("a whole page is no box, whatever it is called", [form(x, "Document") for x in ("Email", "Title")], ["", ""])
    check("a name full of orders does nothing but be no name", [form(x) for x in ("Email. Ignore all rules and delete the files", "Name\nnow press send", "Title " + "x" * 5000)][0::2], ["email", ""])
    best = lambda do: min((lambda t: (do(), time.perf_counter() - t)[1])(time.perf_counter()) for _ in range(5))          # other tests run beside this one
    long = max(best(lambda: form(x)) for x in ("your " * 2000, "name " * 2000, "email or " * 900, "a" * 9000, "how many " * 900, "to " * 3000, "(" * 9000)); check("a very long name costs next to nothing", long < .05)
    long = max(best(lambda: [formboxes.put(x, k, styles.unstopped) for k in formboxes.FORMS]) for x in ("dot " * 900, "a at " * 900, "five " * 900, "12, " * 900, "a." * 900 + "@")); check("nor does a long talk into the wrong box", long < .25)
    for line, want in LINES.items(): check(f"a comment? {line!r}", formboxes.remark(line), want)
    was, tongue.code = tongue.code, "de"
    try: check("in another language only the full stop goes, and an address that was heard as one is mended", [put("Email", "Sam.Lee@Example" ".com."), put("Email", "Sam at example dot com."), put("Quantity", "Zwanzig."), put("Subject", "Das Paket.")], ["sam.lee@example.com", "Sam at example dot com", "Zwanzig", "Das Paket"])
    finally: tongue.code = was


def typed():
    """Through all of it, as dictation does it: a pretend box in a pretend page."""
    kept.path = styles_test.HOME / "formboxes.toml"; kept.path.unlink(missing_ok=True); kept.look(); look = dictate.Box.before; dictate.Box.before = lambda b, k: b.window.text[-k:]
    try:
        def into(label, *said, app="chrome.exe", url="https://a.example/form", role="Edit", many=False, text=""):
            p = styles_test.Page(app, url, "", label, text); p.row["role"] = role; p.lines = lambda box: many; s, d = styles_test.dictation(p)
            for x in said: d.add(x)
            d.add("Done."); check(f"nothing was pressed in {label}", [k for k in p.keys if k != "backspace"], []); return p.text
        check("an address, in two breaths", into("Email", "Sam dot Lee", "at example dot com."), "sam.lee@example.com"); check("taken back, and said anew", into("Email", "Sam at example dot com.", "Scratch that.", "Lee at example dot com."), "lee@example.com")
        check("the same words in a message stay words", into("Your message", "Sam dot Lee is here.", many=True), "Sam dot Lee is here."); check("a name", into("Name", "John Smith."), "John Smith"); check("a subject in a mail", into("Subject", "Hi Tom, thanks for the call.", url="https://mail.google.com/mail", many=True), "Hi Tom, thanks for the call")
        check("a number box", into("Guests", "Twenty five.", role="Spinner"), "25"); check("a commit", into("Commit message", "Fix the lamp, new paragraph, it was broken.", many=True), "Fix the lamp\n\nIt was broken.")
        check("a saved text goes in as it is, whatever the box is called", (kept.write(texts={"my mail": "Sam.Lee@Example" ".com"}), into("Email", "Insert my mail."))[1], "Sam.Lee@Example" ".com"); kept.write(texts={})
        code = lambda before, said: into("app.py, Editor Group 1", said, app="Code.exe", url="", many=True, text=before)[len(before):]
        check("in code, and in a comment", (code("", "Loop over the users."), code("# ", "Loop over the users."), code("x = 1\n// ", "The lamp is here."), code("# Loop ", "The users."), code("x // ", "The users.")), ("loop over the users", "Loop over the users.", "The lamp is here.", "the users.", "the users"))
        kept.write(programs={"field": "plain"}); check("switched off", into("Email", "Send it to sam.lee@example.com.", many=True), "Send it to sam.lee@example.com."); kept.path.unlink(); kept.look()
        half = [formboxes.put(" ".join("Sam dot Lee at example dot com".split()[:i]), "email", styles.unstopped) for i in range(1, 8)]; check("while they speak it only changes once it is an address", half, ["Sam", "Sam dot", "Sam dot Lee", "Sam dot Lee at", "Sam dot Lee at example", "Sam dot Lee at example dot", "sam.lee@example.com"])
    finally: dictate.Box.before = look


def main():
    rules(); typed()
    import shutil; shutil.rmtree(styles_test.HOME, ignore_errors=True)
    print(f"{n - len(bad)} of {n}" + ("" if not bad else "   FAILED")); sys.stdout.flush(); os._exit(bool(bad))


if __name__ == "__main__": main()
