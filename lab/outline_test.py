"""Lists, check boxes and headings said aloud: what becomes a line of its own, and all the talk about lists that does not.

    python lab/outline_test.py                  the rules, no window, no model
    python lab/outline_test.py show "TEXT"      what one text becomes
"""
from here import LAB, ROOT
import sys, time
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import dictate, outline, styles
from dictate import written
import dictate_test
bad, n = [], 0


def check(name, got, want=True):
    global n
    n += 1; ok = got == want
    if not ok: bad.append(name); print("FAIL ", name, "\n        got ", repr(got), "\n        want", repr(want), flush=True)


box = lambda text, **k: outline.laid(written(text), **k)[1]
LISTS = {        # as the listener writes it down -> as it stands in a usual box
    # numbers
    "Number one, buy milk. Number two, call the bank.": "1. Buy milk\n2. Call the bank",
    "number one buy milk number two call the bank": "1. Buy milk\n2. Call the bank",
    "Number 1, buy milk, number 2, call the bank, number 3, sleep.": "1. Buy milk\n2. Call the bank\n3. Sleep",
    "#1, buy milk, #2, call the bank.": "1. Buy milk\n2. Call the bank",
    "Number one milk, number two eggs, and number three bread.": "1. Milk\n2. Eggs\n3. Bread",
    "I need two things. Number one, milk. Number two, eggs.": "I need two things:\n1. Milk\n2. Eggs",
    "Please do this: number one, wash the car; number two, feed the cat.": "Please do this:\n1. Wash the car\n2. Feed the cat",
    "Two things: number one, milk, number two, eggs. Let me know what you think.": "Two things:\n1. Milk\n2. Eggs\n\nLet me know what you think.",
    "Two people to call: number one, Dr. Smith. Number two, Mrs. Jones.": "Two people to call:\n1. Dr. Smith\n2. Mrs. Jones",
    "Numbered list. Buy milk. Next item, call the bank. Next item, sleep. End list.": "1. Buy milk\n2. Call the bank\n3. Sleep\n\n",
    "Numbered list, buy milk, next item, call the bank, end list, and then we talk.": "1. Buy milk\n2. Call the bank\n\nAnd then we talk.",
    "Numbered list buy milk next item call the bank end list": "1. Buy milk\n2. Call the bank\n\n",
    "Start numbered list. Milk. Next number, eggs.": "1. Milk\n2. Eggs",
    "Numbered list. Number one, milk. Number two, eggs.": "1. Milk\n2. Eggs",
    "Numbered list. First item, milk. Next item, eggs.": "1. Milk\n2. Eggs",
    "Groceries, numbered list, milk, next item, eggs.": "Groceries:\n1. Milk\n2. Eggs",
    "Number one, the roof is leaking, number two, paint.": "1. The roof is leaking.\n2. Paint",
    "Number one, paint. Number two, the roof is leaking.": "1. Paint\n2. The roof is leaking.",
    "Number one, who is coming? Number two, what do we eat?": "1. Who is coming?\n2. What do we eat?",
    "Number one, call Tom. He is back. Number two, sleep.": "1. Call Tom. He is back.\n2. Sleep",
    # bullets
    "Bullet list. Milk. Next bullet, eggs. End list. Call me.": "- Milk\n- Eggs\n\nCall me.",
    "Bulleted list, milk, next item, eggs, next point, bread, end of list.": "- Milk\n- Eggs\n- Bread\n\n",
    "To do: bullet point milk, bullet point eggs.": "To do:\n- Milk\n- Eggs",
    "Please buy bullet point milk bullet point eggs": "Please buy:\n- Milk\n- Eggs",
    "Bullet point, milk, and bullet point, eggs.": "- Milk\n- Eggs",
    "I went shopping. Bullet point milk. Bullet point eggs.": "I went shopping.\n- Milk\n- Eggs",
    "What do we need? Bullet point milk, next bullet point eggs.": "What do we need?\n- Milk\n- Eggs",
    "Dear Anna, bullet point milk, bullet point eggs.": "Dear Anna,\n- Milk\n- Eggs",
    "Bring these things. Bullet point tent. Bullet point lamp.": "Bring these things:\n- Tent\n- Lamp",
    "To do. New line. Bullet point milk. New line. Bullet point eggs.": "To do:\n- Milk\n- Eggs",
    "Bullet list. Bullet point milk. Bullet point eggs.": "- Milk\n- Eggs",
    "Bullet point milk, new paragraph, that is all.": "- Milk\n\nThat is all.",
    "Bullet point iPhone, bullet point example.com, bullet point USB stick.": "- iPhone\n- example.com\n- USB stick",
    "Bullet point I think we should wait. Bullet point rent.": "- I think we should wait.\n- Rent",
    "Bullet point milk, eggs, and bread, bullet point wine.": "- Milk, eggs, and bread\n- Wine",
    # below a point
    "Bullet point fruit, sub bullet apples, sub bullet pears, next bullet bread.": "- Fruit\n  - Apples\n  - Pears\n- Bread",
    "Number one, fruit, sub-bullet, apples, number two, bread, end list.": "1. Fruit\n   - Apples\n2. Bread\n\n",
    "Bullet list, sub bullet, fruit, sub bullet, apples.": "- Fruit\n  - Apples",
    "Bullet list, milk, next item, end list, call me.": "- Milk\n\nCall me.",
    "Bullet point fruit. Indent. Apples. Next bullet, bread.": "- Fruit\n  - Apples\n- Bread",
    "Numbered list. Fruit. Sub point apples. Next item, bread.": "1. Fruit\n   - Apples\n2. Bread",
    # check boxes, where nothing can be ticked
    "To-do item, buy milk. To-do item, call the bank.": "- Buy milk\n- Call the bank",
    "Check box, buy milk, next to-do item 2 and a half hours of training.": "- Buy milk\n- 2 and a half hours of training",
    "Check box, buy milk, check box, call the bank.": "- Buy milk\n- Call the bank",
    # one, two, three, announced
    "I have three things: first, the roof, second, the door, third, the bill.": "I have three things:\n1. The roof\n2. The door\n3. The bill",
    "There are two steps, first, open the lid, second, press the button.": "There are two steps:\n1. Open the lid\n2. Press the button",
    "Three reasons: first, it is cheap. Second, it is close. And third, I like it.": "Three reasons:\n1. It is cheap.\n2. It is close.\n3. I like it.",
    "The following steps: firstly, stop, secondly, look, thirdly, listen.": "The following steps:\n1. Stop\n2. Look\n3. Listen",
    "Two things: first call Tom, second call Anna. Thanks for your help.": "Two things:\n1. Call Tom\n2. Call Anna\n\nThanks for your help.",
    # headings, where Markdown is not read
    "Heading, shopping list. Buy milk today.": "Shopping list\nBuy milk today.",
    "Heading two, shopping. Bullet point milk.": "Shopping\n- Milk",
    "Heading two shopping list.": "Shopping list\n",
    "Heading shopping list, new line, milk.": "Shopping list\nmilk.",
    "Heading groceries, bullet point milk, bullet point eggs.": "Groceries\n- Milk\n- Eggs",
    "That was it. Heading: what is next? We build it.": "That was it.\nWhat is next?\nWe build it.",
}
# The same words in their usual meaning: not a letter changes.
TALK = """He is number one.|She is number one and he is number two.|Number one is better than number two.|Number one beats number two.|Number one wants to fight number two again tomorrow.|My number one priority is the roof, and number two is the door.|Our bus is number one, not number two.|Take bus number two.|We're #1 in sales and #2 in support.
Issue #1 and issue #2 are closed.|Player number one beat player number two.|Press number one, then press number two.|Number one, because it is cheap.|Her number one fan came.|Call me at the number two doors down.|There are a number of problems.|Number two, please.|Which one? Number one or number two?|We came in at number two.
The first thing I saw was the second car.|Second, I think you're wrong.|First, let me thank you. Second, I think we should wait.|First come, first served.|At first I was afraid, then I was fine.|First we eat, then we talk.|We live on the first floor, and they live on the second.|I have two cars: the first is red, the second is blue.|Give me a second, I think I have it.
I was third in the race, second last year.|Three things: first time, second floor, third street.|There are three things I like about the first one.|On the 1st of May, the 2nd of June, and the 3rd of July.|There were two reasons. The first was money. The second was time.
The bullet point is weak.|I wrote a nice bullet point about it.|The second bullet point needs work.|Every bullet point counts.|That was my last bullet point.|Each bullet point has a full stop.|He dodged a bullet, and the next bullet missed him.|Bite the bullet and call them.|The next bullet hit the wall.|We have bullet points for everything.|Add it to your bullet point.
A bullet list would help here.|I made a numbered list of all the names.|The list of names is long.|Is it a numbered list?|The numbered list is wrong.|Bullet list support is missing.|Numbered lists are easier to read.|It has a table, numbered list, chart and heading.|Shopping list. Milk is on it.|To-do list for today.|My to-do list is long.|Make a list of the guests.
We are at the end of the list.|That is the end of the list, I think.|To end the list, he took the pen.|I want to end list season early.|End of story.|The list ends here.|She is next on the list.|He read the list to the end.
The next item on the agenda is lunch.|What is the next item?|My next point is simple.|Next item on the agenda, lunch.|Let's go to the next item.|Next point is worse.|The next number is seven.|Skip to next item.|Is there another item?|An item one could sell.|Next, item prices went up.
Check the box, please.|Check the box if you agree.|The check box is grey.|Check box three if you agree.|Check box 1, check box 4, and sign the last page.|Check box 2.|To-do item 2 and item 3 are done.|To-do item 3 and 4 are done.|Tick the check box and go on.|There is a to-do item for that.|This to-do item is old.|I left a to do item open.|What a to-do about nothing.|A checkbox is a small square.
Indent the text.|Please indent the second line.|The indent is too wide.|Indent it twice.|We indent with tabs.|There is a dent in it.|A sub point is missing.|The sub item was cheap.
Heading home.|Heading home now, see you soon.|I'm heading to the office.|We are heading for trouble.|The heading is too long.|Heading out. Call me.|Heading north on the highway.|Heading 2 miles north, then left.|Heading 200 miles west.|Heading back tomorrow.|What a nice heading.|Put a heading above it.|Heading downtown, call me later.|Under this heading, write your name.
I need a new item for the shop.|The new bullet train is fast.|Items one and two are missing.|Add one more list item.|Fruit, like apples. The sub was good.|The point is, we are late.|There are two options, and I like the first one.|It is 1.5 miles.|We won 3 to 2. 1 of them was mine.|Number 100 is far away. Number 200 is further.|Bullet point three is wrong.|Remove bullet point two and add a line.|To-do item lists are long.|In football, number one, the goalkeeper, wears green. Number two, the defender, wears red.|Room number one is free and room number two is taken.|There are two issues: the first one is small, the second one is big.|He said number one, two, and three are fine.|End list price was 40 dollars.|A well - maybe not - known man.""".replace("\n", "|").split("|")


def rules():
    check("enough of both", len(LISTS) + len(TALK) >= 120 and len(TALK) >= 60)
    for said, want in LISTS.items():
        check(said, box(said), want); once = written(said); check("the same when read again: " + said, written(once), once)
    for said in TALK: check("only talk: " + said, written(said), said)
    for said in TALK:                       # in the middle of a list, too
        if "\n" not in said and not said.startswith(("Next item", "Numbered", "Bullet")): check("talk inside an item: " + said, written(f"- Milk\n- Yes. {said}\n- Eggs"), f"- Milk\n- Yes. {said}\n- Eggs")
    for said in [*dictate_test.WRITTEN, " ".join(dictate_test.PROSE.split())]:
        if "bullet" not in said: check("not for here: " + said[:50], outline.made(said), said)


def moods():
    """Each kind of place has its own way."""
    said = "Heading, shopping. Bullet point fruit, sub bullet apples. Numbered list. Milk. Next item, eggs."
    check("Markdown", box(said, sort="marks"), "# Shopping\n- Fruit\n  - Apples\n\n1. Milk\n2. Eggs")
    check("where the program makes lists itself: marks that do not begin one", box(said, sort="forms"), "Shopping\n\u2022 Fruit\n  \u2022 Apples\n\n1) Milk\n2) Eggs")
    check("  and the space behind a number does not either", outline.quiet("Buy:\n1) Milk\n2) Eggs (3) x"), "Buy:\n1)\u00a0Milk\n2)\u00a0Eggs (3) x"); check("  which is no letter more", len(outline.quiet("1) a")), 4)
    todo = "Check box, buy milk, check box, call Tom."; check("check boxes", [box(todo, sort=x) for x in ("marks", "forms", "")], ["- [ ] Buy milk\n- [ ] Call Tom", "\u2022 Buy milk\n\u2022 Call Tom", "- Buy milk\n- Call Tom"])
    check("heading levels", [box(f"Heading {x}, plans.", sort="marks") for x in ("one", "two", "level three", "2")], ["# Plans\n", "## Plans\n", "### Plans\n", "## Plans\n"])
    for said, want in {"Buy bullet point milk, bullet point eggs, bullet point bread.": "Buy: Milk, Eggs, Bread", "Number one, milk, number two, eggs.": "1) Milk, 2) Eggs", "Bullet point milk, eggs, and bread, bullet point wine.": "Milk, eggs, and bread; Wine",
                       "Heading, plans. We build it.": "Plans: We build it.", "Bullet list, milk, next item, eggs, end list. Call me.": "Milk, Eggs. Call me.", "Two things: number one, who? Number two, what?": "Two things: 1) Who? 2) What?"}.items():
        check("in one line: " + said, box(said, many=False), want)
    at = lambda app="", url="", title="": outline.place(*styles.kept.place(Fake(app=app, url=url, title=title)))
    check("programs", [at(x) for x in ("WINWORD.EXE", "olk.exe", "Slack.exe", "ms-teams.exe", "Notion.exe", "Obsidian.exe", "Discord.exe", "Code.exe", "notepad.exe", "")], ["forms"] * 5 + ["marks"] * 3 + ["", ""])
    check("sites", [at("chrome.exe", "https://" + x) for x in ("docs.google.com/document/d/x", "mail.google.com/mail", "app.slack.com/x", "github.com/a/b/issues", "www.notion.so/x", "news.example/", "github.com.evil.example/")], ["forms", "forms", "forms", "marks", "forms", "", ""])
    check("behind words on the same line it begins a line of its own", outline.laid("- Milk", " ", "I need"), ("\n", "- Milk")); check("  not on an empty line", outline.laid("- Milk", "", ""), ("", "- Milk"))
    check("  and where the editor has put the mark already, there are not two", [outline.laid(x, "", y) for x, y in (("- Milk\n- Eggs", "- "), ("1. Milk", "3. "), ("- [ ] Milk", "- [ ] "))], [("", "Milk\n- Eggs"), ("", "Milk"), ("", "Milk")])
    check("  and the smaller points stand under the number that is there", [outline.laid(x, "", y)[1] for x, y in (("1. Fruit\n\t- Apples\n2. Bread\n\t- Rye", "1. "), ("1. Fruit\n\t- Apples\n2. Bread\n\t- Rye", "9. "), ("- Fruit\n\t- Apples", "10. "), ("- Fruit\n\t- Apples", "- "))],
          ["Fruit\n   - Apples\n2. Bread\n   - Rye", "Fruit\n   - Apples\n10. Bread\n    - Rye", "Fruit\n    - Apples", "Fruit\n  - Apples"])
    fruit = "1. Fruit\n\t- Apples\n2. Bread\n\t- Rye"
    check("the existing Markdown list is inside another one", outline.laid(fruit, before="  9. ", sort="marks")[1], "Fruit\n     - Apples\n  10. Bread\n      - Rye")
    check("the first indent includes the editor's tab", outline.laid(fruit, before="1.\t", sort="marks")[1], "Fruit\n    - Apples\n2. Bread\n   - Rye")
    check("behind 999 the next number takes another place", outline.laid(fruit, before="999. ", sort="marks")[1], "Fruit\n     - Apples\n1000. Bread\n      - Rye")
    check("a new list after a blank line gets its own margin", outline.laid("- Fruit\n\t- Apples\n\n- Bread", before="  - ", sort="marks")[1], "Fruit\n    - Apples\n\n- Bread")
    check("a mail with a list in it", styles.shape(outline.laid(written("Hi Tom, please bring: bullet point paint, bullet point brushes. End list. Best regards, Anna."), sort="forms")[1], "mail"), "Hi Tom,\n\nPlease bring:\n\u2022 Paint\n\u2022 Brushes\n\nBest regards,\nAnna")
    check("a chat with a list in it", styles.shape(box("Bring bullet point paint, bullet point brushes."), "chat"), "Bring:\n- Paint\n- Brushes")
    check("an empty item is still there when it is read again", [written(x) for x in ("-", "-\n\nCall me.", "\n- Milk")], ["-", "-\n\nCall me.", "\n- Milk"])
    check("plain text goes in as it is", outline.laid("I need milk.", " ", "Well"), (" ", "I need milk."))
    check("a number behind words is a number, behind an item the next item", [outline.laid(x, " ", y) for x, y in (("12. That's all.", "We are in room"), ("2. Call Sam", "1. Buy milk"))], [(" ", "12. That's all."), ("\n", "2. Call Sam")])


def growing():
    """It is read again with every word. What has become a list stays one, and a text that is read twice does not change."""
    long = [x for x in LISTS if len(x) > 40] + ["Hi Tom, here is what we need. Numbered list. Paint. Next item, two brushes. Sub bullet a small one. Sub bullet a big one. Next item, a ladder. End list. Can you bring it on Friday? Heading two, money. We have three things to pay: first, the rent, second, the water, third, the phone. That is all."]
    for said in long:
        parts, was, back, odd = said.split(), 0, 0, []
        for i in range(1, len(parts) + 1):
            if i < len(parts) and set(dictate.words.clean(parts[i - 1])) & dictate.WAITS: continue          # a live reading does not show these yet
            now = written(" ".join(parts[:i])); marks = sum(bool((m := outline.ITEM.fullmatch(x)) and m[2]) for x in now.split("\n"))
            back += marks < was; was = marks
            if written(now) != now: odd.append(now)
        check("grows and never falls back: " + said[:60], (back, odd), (0, []))
    for said in long:                       # sentence by sentence, each settled before the next one comes
        import re
        old = ""
        for part in re.split(r"(?<=[.!?]) ", said): old = written(old + (" " if old and not old.endswith("\n") else "") + part); same = written(old); check("settled: " + part[:40], same, old)
        check("sentence by sentence it ends the same: " + said[:60], outline.laid(old)[1], box(said))
    text = " ".join(long); took = 9e9
    for _ in range(20): start = time.perf_counter(); written(text[:1200]); took = min(took, 1000 * (time.perf_counter() - start))          # the best of them: other tests run beside this one
    check(f"fast: {took:.1f} ms for 1200 letters", took < 60)


def go():
    """In a pretend box, through the whole of the dictation."""
    was = dictate.Box.untouched, dictate.Box.before; dictate.Box.untouched = lambda b: True
    try:
        s, d, p = dictate_test.pad()
        for t in ("Numbered list.", "Buy milk.", "Next item, call the bank."): d.add(t)
        check("settled in between", p.text, "1. Buy milk\n2. Call the bank"); d.add("Scratch that."); check("scratch that takes the item, and its number", p.text, "1. Buy milk\n"); d.add("Next item, sleep."); check("  and the next one gets that number", p.text, "1. Buy milk\n2. Sleep")
        d.add("It is late."); check("a second sentence stays in its item, and the full stop comes back", p.text, "1. Buy milk\n2. Sleep. It is late."); d.add("End of list."); d.add("See you."); check("what follows leaves the list", p.text, "1. Buy milk\n2. Sleep. It is late.\n\nSee you.")
        s, d, p = dictate_test.pad(); d.add("Number one, meet on Monday."); check("one number alone is no list", p.text, "Number one, meet on Monday."); d.add("Number two, eat."); check("  two are", p.text, "1. Meet on Monday\n2. Eat"); d.add("Number three, sleep."); check("  and it goes on", p.text, "1. Meet on Monday\n2. Eat\n3. Sleep")
        s, d, p = dictate_test.pad(); d.add("Bullet point meet on Monday."); d.add("No, make that Tuesday."); check("a correction in an item", p.text, "- Meet on Tuesday")
        check("an item that begins with no is no correction", written("- Buy 5 eggs\n- No, 6 packs"), "- Buy 5 eggs\n- No, 6 packs")
        s, d, p = dictate_test.pad(); p.app = "WINWORD.EXE"; d.add("Number one, milk. Number two, eggs."); check("typed into a program that makes lists itself", p.text, "1)\u00a0Milk\n2)\u00a0Eggs")
        s, d, p = dictate_test.pad(); p.lines = lambda box: False; d.add("Buy bullet point milk, bullet point eggs."); check("a box of one line", p.text, "Buy: Milk, Eggs")
        s, d, p = dictate_test.pad(); p.text = "I need"; dictate.Box.before = lambda b, k: b.window.text[-k:] if k else ""; d.add("Bullet point milk, bullet point eggs."); check("behind words that stand there", p.text, "I need\n- Milk\n- Eggs"); dictate.Box.before = was[1]
        s, d, p = dictate_test.pad(); p.row = None; d.add("Heading, plans. Bullet point fruit, sub bullet apples."); d.add("Done."); check("nowhere to type: what is copied is laid out as well", [m["text"] for m in s.pushed if m["t"] == "clip"], ["Plans\n- Fruit\n  - Apples"])
    finally: dictate.Box.untouched, dictate.Box.before = was
    check("half a command is not shown", [dictate.agreed(x, x + " and") for x in ("Milk, next item", "Milk. Number", "Milk. Numbered list")], ["Milk", "Milk", "Milk"])


if __name__ == "__main__":
    if sys.argv[1:2] == ["show"]: print(box(sys.argv[2])); sys.exit()
    rules(); moods(); growing(); go()
    print(f"{n - len(bad)} of {n}" + ("   FAILED" if bad else "")); sys.exit(bool(bad))
