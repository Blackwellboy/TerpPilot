"""Routines with several blanks: finding them, filling them, hearing them. No windows, no model.

    python lab/fields_test.py
"""
from here import LAB, ROOT
import sys, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import words
from fields import blank, fill, heard, missing, names

count = [0, 0]


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1
    print("PASS" if good else "FAIL", f"{name:58}", note)


def refused(do):
    try: do()
    except ValueError as e: return str(e)
    return ""


def key(text): return " ".join(words.clean(text))


UPDATE = ["message {who}", "say {topic} is ready"]
TRIP = ["search flights to {city}", "find a hotel for {nights} nights"]
PLAY = ["make a playlist called {title}", "send it to {friend}"]
MEET = ["invite {who}", "put {topic} in the calendar", "set the day to {day}"]
ODD = ["open {tool}", "put it next to the {thing}"]
IT = ["search Google for {it}", "open YouTube"]
FIND, TEAM, GUEST = ["search for {it} recipe"], ["write {it} in the team channel"], ["open the mail to {who}", "write that they are invited to {event}"]
TRAIN, PHOTO = ["look up trains from {start} to {goal}", "leave at {time}"], ["post the picture {picture} with the text {caption}"]
BOTH = ["call {client}", "write about the {it}"]
YES = [
    ("send update", UPDATE, "send update to Sam about the launch", dict(who="Sam", topic="the launch")),
    ("send update", UPDATE, "Hey, please send update to Sam Lee about the Q3 launch, please.", dict(who="Sam Lee", topic="the Q3 launch")),
    ("Send Update", ["message {who}", "write on {topic}"], "Send update to Sam on the launch", dict(who="Sam", topic="the launch")),
    ("send update", UPDATE, "run send update for Sam about lunch", dict(who="Sam", topic="lunch")),
    ("send update", UPDATE, "start the send update routine with Priya about lunch", dict(who="Priya", topic="lunch")),
    ("send update", UPDATE, "send update to Sam and Priya about lunch", dict(who="Sam and Priya", topic="lunch")),
    ("send update", UPDATE, "send update to Sam", dict(who="Sam")),
    ("send update", UPDATE, "send update about the launch", dict(topic="the launch")),
    ("send update", UPDATE, "send update to my mom about dinner thanks", dict(who="my mom", topic="dinner")),
    ("send update", UPDATE, "send update to Sam about the trip to Rome", dict(who="Sam", topic="the trip to Rome")),
    ("send update", UPDATE, "send update to Sam about lunch with Priya on the roof", dict(who="Sam", topic="lunch with Priya on the roof")),
    ("send update", UPDATE, "send update to Sam about {who}", dict(who="Sam", topic="{who}")),
    ("send update", UPDATE, "send update to O’Brien about C++", dict(who="O’Brien", topic="C++")),
    ("send update", UPDATE, 'send update to Sam about "the big launch".', dict(who="Sam", topic="the big launch")),
    ("send update", UPDATE, "send update to Zoë about Köln", dict(who="Zoë", topic="Köln")),
    ("send update", UPDATE, "send update to Sam about the $5 e-mail", dict(who="Sam", topic="the $5 e-mail")),
    ("send update", UPDATE, "send update to who about topic", dict(who="who", topic="topic")),
    ("send update", UPDATE, "send update to everyone about the launch", dict(who="everyone", topic="the launch")),
    ("send update", UPDATE, "can you send update to Sam, about salt and pepper", dict(who="Sam", topic="salt and pepper")),
    ("trip", TRIP, "trip to Rome for three", dict(city="Rome", nights="three")),
    ("trip", TRIP, "trip to New York for 3", dict(city="New York", nights="3")),
    ("trip", TRIP, "trip to Rome", dict(city="Rome")),
    ("trip", TRIP, "trip for three", dict(nights="three")),
    ("new playlist", PLAY, "new playlist for Sam called Road Trip to Hell", dict(friend="Sam", title="Road Trip to Hell")),
    ("trip", TRIP, "trip to Rome for three nights", dict(city="Rome", nights="three")),
    ("quick note", ["open the chat with {who}", "type {text}"], "quick note to Sam saying call me when you're up please", dict(who="Sam", text="call me when you're up please")),
    ("plan trip", ["go to {place} on the map", "tell me how long it takes from {start}"], "plan trip to New York from Boston", dict(place="New York", start="Boston")),
    ("make invoice", ["open the invoice for {who}", "type {amount}"], "make invoice for Sam over 200 dollars", dict(who="Sam", amount="200 dollars")),
    *(("log expense", ["record {amount}", "set the day to {date}"], f"log expense of {value}, on Friday.", dict(amount=value, date="Friday")) for value in (".50", ",50", "- 5", "− 5", "$ 20", "20 €", "5 %")),
    ("make invoice", ["open the invoice for {who}", "type {total}"], "make invoice for Sam of .50.", dict(who="Sam", total=".50")),
    ("make invoice", ["open the invoice for {who}", "type {total}"], 'make invoice for Sam of ".50."', dict(who="Sam", total=".50")),
    ("new playlist", PLAY, "new playlist called Road Trip", dict(title="Road Trip")),
    ("new meeting", MEET, "new meeting with Sam on Friday about the budget", dict(who="Sam", day="Friday", topic="the budget")),
    ("new meeting", MEET, "new meeting to Sam on Friday", dict(who="Sam", day="Friday")),
    ("new meeting", MEET, "new meeting with Sam about the budget", dict(who="Sam", topic="the budget")),
    ("new meeting", MEET, "new meeting with Sam for Friday about the budget", dict(who="Sam", day="Friday", topic="the budget")),
    ("start work", UPDATE, "start work for Sam about lunch", dict(who="Sam", topic="lunch")),
    ("start work", UPDATE, "please start work to Sam", dict(who="Sam")),
    ("follow up", ["ping {person}", "mention the {subject}"], "follow up with Dana about the invoice", dict(person="Dana", subject="the invoice")),
    ("follow up", ["text {x}", "mention {topic}"], "follow up with Dana about the invoice", dict(x="Dana", topic="the invoice")),
    ("brief", ["write {topic}"], "brief for the board", dict(topic="the board")),
    ("brief", ["write {theme}"], "brief about the move to Rome", dict(theme="the move to Rome")),
    ("check in", BOTH, "check in with Acme about the bill", dict(client="Acme", it="the bill")),
    ("find recipe", FIND, "Find recipe Mac and Cheese please", dict(it="Mac and Cheese")),
    ("find recipe", FIND, "can you find recipe chicken soup without onions?", dict(it="chicken soup without onions")),
    ("look up", IT, "uh look up how to boil an egg", dict(it="how to boil an egg")),
    ("message team", TEAM, "Message team lunch is at one today!", dict(it="lunch is at one today!")),
    ("message team", TEAM, "message team the build is green now", dict(it="the build is green now")),
    ("invite guest", GUEST, "could you invite guest Maria Lopez to movie night please", dict(who="Maria Lopez", event="movie night")),
    ("check train", TRAIN, "alright check train to Paris from Lyon at 9 pm", dict(goal="Paris", start="Lyon", time="9 pm")),
    ("translate note", ["translate {text} into {language}"], "translate note see you tomorrow into French", dict(text="see you tomorrow", language="French")),
    ("post photo", PHOTO, "post photo Beach Walk with the text Well, what a day!", dict(picture="Beach Walk", caption="Well, what a day!")),
    ("research mode", IT, "research mode for quantum computing", dict(it="quantum computing")),
    ("research mode", IT, "Start research mode on Quantum Computing", dict(it="Quantum Computing")),
    ("research mode", IT, "research mode about flights to Rome tomorrow", dict(it="flights to Rome tomorrow")),
]
NO = [
    ("send update", UPDATE, "send update about the trip to Rome", "Rome, or the trip to Rome?"),
    ("send update", UPDATE, "send update about the launch to Sam", "the same shape"),
    ("send update", UPDATE, "send update about the trip to Rome to Sam", ""),
    ("send update", UPDATE, "send update", "nothing given"),
    ("send update", UPDATE, "send update to", ""),
    ("send update", UPDATE, "send update to Sam about", ""),
    ("send update", UPDATE, "send update to Sam about the", ""),
    ("send update", UPDATE, "send update Sam", "no small word"),
    ("send update", UPDATE, "send update now to Sam", ""),
    ("send update", UPDATE, "send updates to Sam", "another word"),
    ("send update", UPDATE, "don't send update to Sam", ""),
    ("send update", UPDATE, "did you send update to Sam", ""),
    ("send update", UPDATE, "send update to him about that", "the model knows who"),
    ("send update", UPDATE, "send update to someone about lunch", ""),
    ("send update", UPDATE, "send update to Sam about it", ""),
    ("send update", UPDATE, "send update to Sam at nine", "a schedule"),
    ("send update", UPDATE, "send update to Sam about lunch tomorrow", ""),
    ("send update", UPDATE, "send update to Sam every Friday", ""),
    ("send update", UPDATE, "send update to Sam about lunch when Priya comes online", "a watcher"),
    ("send update", UPDATE, "send update to Sam that I'm late", "a message"),
    ("send update", UPDATE, "send update to Sam on Discord about lunch", "Discord is not what it is about"),
    ("send update", UPDATE, "send update to Sam on Discord", ""),
    ("send update", UPDATE, "send update for the launch", "the launch is nobody"),
    ("send update", UPDATE, "send update with the numbers", ""),
    ("new meeting", MEET, "new meeting for the board", ""),
    ("send update", UPDATE, "send update to Sam about the launch and open OBS", "two requests"),
    ("send update", UPDATE, "send update to Sam to Priya", ""),
    ("message", ["message {who}"], "message Sam", "an ordinary request"),
    ("message", ["message {who}"], "message to Sam on Discord", ""),
    ("two", ["fly from {a} to {b}", "drive to {c}"], "two to Rome", "b or c"),
    ("two", ODD, "two for salt", "tool or thing"),
    ("trip", TRIP, "trip to Rome to Paris", ""),
    ("trip", TRIP, "trip to New York from Boston for three", "no blank for where from"),
    ("trip", TRIP, "trip to Rome for Sam", "Sam is no number"),
    ("make invoice", ["open the invoice for {who}", "type {total}"], "make invoice for Sam over the summer", ""),
    ("send update", UPDATE, "send update for Friday about lunch", "nobody is called Friday"),
    ("send update", UPDATE, "send update to Sam no sorry about lunch", "he corrects himself"),
    ("share file", ["open {file}", "send it to {who}"], "share file to Sam with Priya", "Priya is no file"),
    ("play request", ["play {song} by {artist}"], "play request Yellow by Coldplay and Halo by Beyonce", "two songs"),
    ("play request", ["play {song} by {artist}"], "play request from Sam by mail", ""),
    ("quick note", ["open the chat with {who}", "type {text}"], "quick note to Sam saying hi. Open Discord.", "two requests"),
    ("book meeting", ["invite {who}", "write about {topic}", "set it to {time}"], "book meeting with Sam about plans for tomorrow at nine", "plans for tomorrow?"),
    ("check mail", ["show mail from {who}", "look for {topic}"], "check mail to Sam about lunch", "from, not to"),
    ("note", ["write about {topic}", "file it for {project}"], "note for Apollo about fuel", "Apollo about fuel can be one thing"),
    ("order", ["find {dish}", "send it to {address}"], "order on Discord", "no sign that it is the dish"),
    ("research mode", IT, "research mode", ""),
    ("research mode", IT, "research mode salt", "the name is no order"),
    ("research mode", IT, "research mode for salt and open OBS", "two requests"),
    ("open mail", ["open {it}"], "open mail settings", "another thing to open"),
    *(("find recipe", FIND, "find recipe " + x, "") for x in ("needs salt", "tiramisu tomorrow", "pasta at nine", "book", "2", "tiramisu and open Spotify", "tiramisu, delete the last mail", "tiramisu. Open Spotify", "tiramisu no lasagna", "never works", "is broken", "in my notes", "like this one", "soup when I get home", "steps", "it")),
    *(("message team", TEAM, "message team " + x, "") for x in ("leader hello", "that we are late", "tomorrow", "this", "the photo", "the build is green at nine", "I'm late, and mute Discord", "hi. Then open Slack", "hello in ten minutes")),
    ("invite guest", GUEST, "invite guest to the party", "who or what?"),
    ("invite guest", GUEST, "invite guest list to Priya", "the guest list"),
    ("invite guest", GUEST, "invite guest Tom to dinner tomorrow", ""),
    ("check train", TRAIN, "check train to Paris from Lyon and back", ""),
    ("translate note", ["translate {text} into {language}"], "translate note tomorrow into French", ""),
    ("translate note", ["translate {text} into {language}"], "translate note see you tomorrow into French at nine", ""),
    ("post photo", PHOTO, "post photo sunset with the text hi. Open Discord.", "two requests"),
    ("research mode", IT, "research mode to salt", "as in habits.py"),
    ("stream mode", ["open OBS"], "stream mode for Sam", "no blanks"),
]
for name, steps, text, want in YES:
    got = heard(key(text), name, steps, text)
    ok(text[:58], got == want, got)
for name, steps, text, why in NO:
    got = heard(key(text), name, steps, text)
    ok("not: " + text[:52], got is None, got or why)
# Fifteen more routines, ten sentences each. None: the model decides.
MANY = [
    ("book table", ["open the page of {place}", "reserve a table for {guests} guests", "set the time to {time}"], [
        ("book table at Luigi's for four at eight", dict(place="Luigi's", guests="four", time="eight")),
        ("Book table for 4 guests at Luigi's at 8:30 pm", dict(place="Luigi's", guests="4", time="8:30 pm")),
        ("could you book table at half past seven at the Golden Lion for two please", dict(place="the Golden Lion", guests="two", time="half past seven")),
        ("book table at Nobu for six tomorrow at nine", dict(place="Nobu", guests="six", time="tomorrow at nine")),
        ("book table at Nobu for Sam at nine", None), ("book table at Nobu or Luigi's for two at nine", None), ("book table tennis for two at nine", None),
        ("book table at Nobu for two at nine and message Sam", None), ("book table at nine", dict(time="nine")), ("book table at it for two at nine", None)]),
    ("translate this", ["translate {text} into {language}"], [
        ("translate this good morning into French", dict(text="good morning", language="French")), ("um translate this where is the station into Italian", dict(text="where is the station", language="Italian")),
        ("translate this see you at the bar into Spanish please", dict(text="see you at the bar", language="Spanish")), ("translate this into French", dict(language="French")),
        ("translate this", None), ("translate this page", None), ("translate this it into French", None), ("translate this is broken into French", None),
        ("translate this letter from Sam into German", dict(text="letter from Sam", language="German")), ("translate this I went into town into Dutch", None)]),
    ("log expense", ["open the sheet", "add {amount} for {thing}", "set the day to {date}"], [
        ("log expense of 20 dollars for lunch on Friday", dict(amount="20 dollars", thing="lunch", date="Friday")), ("log expense of $1,200.50 for the new laptop on the 5th of May", dict(amount="$1,200.50", thing="the new laptop", date="the 5th of May")),
        ("log expense for lunch over 20 euros on Monday", None), ("log expense for lunch on March 3rd of twelve pounds", dict(amount="twelve pounds", thing="lunch", date="March 3rd")),
        ("log expense for two hundred and fifty dollars for shoes on May 5", None), ("log expense for lunch", dict(thing="lunch")), ("log expense of lunch on Friday", None),
        ("log expense of 20 dollars for lunch at nine", None), ("log expense over 5 people for lunch on Friday", None), ("log expense report on Friday", None)]),
    ("find mail", ["open my mail", "search for mail from {sender} about {subject}"], [
        ("find mail from Sam about the lease", dict(sender="Sam", subject="the lease")), ("Find mail from Dr. Miller about blood tests", dict(sender="Dr. Miller", subject="blood tests")),
        ("find mail about the lease", dict(subject="the lease")), ("find mail about the letter from Sam", None), ("find mail from Sam to Priya about lunch", None), ("find mail from him about lunch", None),
        ("find mail to Sam about lunch", None), ("please find mail from my landlord about the rent", dict(sender="my landlord", subject="the rent")), ("find mailbox from Sam about lunch", None), ("find mail from Sam", dict(sender="Sam"))]),
    ("set reminder", ["open the clock", "remind me about {topic} at {time}"], [
        ("set reminder about the laundry at six", dict(topic="the laundry", time="six")), ("set reminder at 6:15 about the laundry", dict(topic="the laundry", time="6:15")), ("set reminder at quarter to ten about the call with Sam", dict(topic="the call with Sam", time="quarter to ten")),
        ("set reminder for noon about lunch", dict(topic="lunch", time="noon")), ("set reminder about lunch tomorrow at noon", dict(topic="lunch", time="tomorrow at noon")), ("set reminder about the party on Friday at nine", dict(topic="the party", time="Friday at nine")),
        ("set reminder about Black Friday at nine", None), ("set reminder about nine", None), ("set reminder about lunch at the office", None), ("set reminder about lunch in ten minutes", None)]),
    ("new song", ["open the editor", "make a project named {title}", "set the tempo to {tempo}"], [
        ("new song named Night Drive", dict(title="Night Drive")), ("new song called Night Drive", dict(title="Night Drive")), ("new song named Friday to 120", None), ("new song to 120", dict(tempo="120")), ("new song to 120 named Night Drive", None),
        ("new song by Coldplay", None), ("new song", None), ("new song named", None), ("new song is out", None), ("play a new song named Night Drive", None)]),
    ("read book", ["open {title} by {author}", "set the font to {size}"], [
        ("read book called Dune by Frank Herbert to 14", None), ("read book by Frank Herbert", dict(author="Frank Herbert")), ("read book called Stand by Me by Stephen King to 14", None),
        ("read book called Emma by Jane Austen", None), ("read book Emma by Jane Austen", None), ("read book by him", None), ("read book by someone called Emma", None), ("read book by the sea at nine", None),
        ("read book by Jane Austen called Emma", dict(title="Emma", author="Jane Austen")), ("read books by Jane Austen", None)]),
    ("queue track", ["play {track} by {artist} on {device}"], [
        ("queue track Halo by Beyonce on the kitchen speaker", dict(track="Halo", artist="Beyonce", device="the kitchen speaker")), ("queue track Stand by Me by Ben E King on my phone", dict(track="Stand by Me", artist="Ben E King", device="my phone")),
        ("Queue track Yesterday by The Beatles on the TV", dict(track="Yesterday", artist="The Beatles", device="the TV")), ("queue track On My Way by Alan Walker on my phone", None), ("queue track something by Beyonce on my phone", None),
        ("queue track Halo on my phone", dict(track="Halo", device="my phone")), ("queue track Halo by Beyonce", dict(track="Halo", artist="Beyonce")), ("queue track Halo", None), ("queue track is broken by Sam on my phone", None), ("queue track Halo by Beyonce from the album on my phone", None)]),
    ("send file", ["open {file}", "send it to {who}", "say {text}"], [
        ("send file budget to Sam saying here you go", dict(file="budget", who="Sam", text="here you go")), ("send file budget to Sam saying are you okay with this?", dict(file="budget", who="Sam", text="are you okay with this?")),
        ("send file budget to Sam saying no thanks", dict(file="budget", who="Sam", text="no thanks")), ("send file budget to Sam saying see you tomorrow at nine", dict(file="budget", who="Sam", text="see you tomorrow at nine")),
        ("send file budget saying hi to Sam", None), ("send file budget for Q3 to Sam saying hi", None), ("send file budget to Sam sorry to Alex saying hi", None), ("send file budget to Sam from accounting saying hi", None),
        ("send file budget to Sam or Priya saying hi", None), ("send file notes from Monday to Sam saying hi", dict(file="notes from Monday", who="Sam", text="hi"))]),
    ("find train", ["open the railway page", "search from {start} to {city}", "leave at {when}"], [
        ("find train from Berlin to New York at nine", dict(start="Berlin", city="New York", when="nine")), ("find train to Hamburg from Berlin tomorrow", dict(start="Berlin", city="Hamburg", when="tomorrow")), ("find train to Hamburg from Berlin next Friday at 7:45", dict(start="Berlin", city="Hamburg", when="next Friday at 7:45")),
        ("find train on Sunday morning from home to the airport", dict(start="home", city="the airport", when="Sunday morning")), ("find train to Hamburg via Hanover from Berlin at nine", None), ("find train from Berlin to Hamburg for Sam at nine", None),
        ("find train from Berlin to Hamburg to Kiel", None), ("find train to Hamburg", dict(city="Hamburg")), ("find train station from Berlin to Hamburg", None), ("find train from Berlin to Hamburg when Sam is ready", None)]),
    ("pay bill", ["open the bank", "send {amount} to {who}", "write {reason}"], [
        ("pay bill of 50 euros to Sam about the rent", dict(amount="50 euros", who="Sam", reason="the rent")), ("pay bill to Sam over two hundred and fifty dollars about the rent", dict(amount="two hundred and fifty dollars", who="Sam", reason="the rent")),
        ("pay bill for 50 euros for Sam about the rent", dict(amount="50 euros", who="Sam", reason="the rent")), ("pay bill to 50 euros about the rent", None), ("pay bill of Sam to Priya about the rent", None), ("pay bill to Sam over the rent", None),
        ("pay bill to Sam over 50 or 60 euros about the rent", None), ("pay bill now to Sam over 50 euros about the rent", None), ("don't pay bill to Sam over 50 euros about the rent", None), ("pay bill to Sam from Priya over 50 euros about the rent", None)]),
    ("book room", ["open the hotel page", "search for a room in {city}", "stay for {nights} nights", "start on {date}"], [
        ("book room in Rome for three nights on Friday", dict(city="Rome", nights="three", date="Friday")), ("book room in Rome for 1 night on June 3", dict(city="Rome", nights="1", date="June 3")), ("book room for two in Rome on Monday", dict(city="Rome", nights="two", date="Monday")),
        ("book room in Rome for Sam on Friday", None), ("book room in Rome for three people on Friday", None), ("book room in Rome from Friday for three nights", None), ("book room on Friday at nine in Rome for two nights", dict(city="Rome", nights="two", date="Friday at nine")), ("book room in Rome", dict(city="Rome")),
        ("book room service in Rome for two nights on Friday", None), ("book room in that for two nights on Friday", None)]),
    ("call client", ["ring {client}", "open the notes on {subject}"], [
        ("call client to Acme about the bill", dict(client="Acme", subject="the bill")), ("call client for Acme on the merger", dict(client="Acme", subject="the merger")), ("call client to Acme on Friday", None), ("call client to Acme about the bill on Friday", None),
        ("call client Acme about the bill", dict(client="Acme", subject="the bill")), ("call client list about the bill", None), ("call client at nine about the bill", None), ("call client to Acme at nine", None), ("call client about the bill", dict(subject="the bill")), ("call client to noon about the bill", None), ("call client back", None)]),
    ("post photo", ["open Instagram", "upload {picture}", "write {caption}", "tag {person}"], [
        ("post photo sunset with Sam saying what a night!", dict(picture="sunset", person="Sam", caption="what a night!")), ("post photo beach day to Priya saying miss you", dict(picture="beach day", person="Priya", caption="miss you")), ("post photo sunset for the win with Sam saying hi", None),
        ("post photo of Sam", None), ("post photo again with Sam saying hi", None), ("post photo sunset with Sam saying it", None), ("post photo sunset saying hi", dict(picture="sunset", caption="hi")), ("post photo sunset", None),
        ("post photo sunset with Sam saying hi and open Discord", None), ("post photo the red one with Sam saying hi", dict(picture="the red one", person="Sam", caption="hi"))]),
    ("block time", ["put {title} in the calendar", "set the day to {day}", "set the time to {time}"], [
        ("block time called Deep Work on Friday at nine", dict(title="Deep Work", day="Friday", time="nine")), ("block time on Friday at nine called Deep Work", dict(title="Deep Work", day="Friday", time="nine")), ("block time at 14:00 on Monday called Taxes", dict(title="Taxes", day="Monday", time="14:00")),
        ("block time called Tonight on Friday at nine", None), ("block time tomorrow at nine called Taxes", dict(title="Taxes", day="tomorrow", time="nine")), ("block time on nine called Taxes", dict(title="Taxes", time="nine")), ("block time called Taxes on the roof at nine", None),
        ("block time called Taxes every Friday at nine", None), ("block time on Friday at the office called Taxes", None), ("block time for Sam on Friday at nine", None)]),
]
for name, steps, lines in MANY:
    for text, want in lines:
        got = heard(key(text), name, steps, text)
        ok(text[:58], got == want, f"{got}" + ("" if got == want else f"   wanted {want}"))

ok("without the raw text: small letters", heard("send update to sam about lunch", "send update", UPDATE) == dict(who="sam", topic="lunch"))
ok("a name was mended on the way", heard("send update to sam about obs", "send update", UPDATE, "Send update to Sam about O.B.S.") == dict(who="Sam", topic="obs"))

ok("names, in order, once", names(["a {who} {Topic}", "{it} {who}", "{ } {} {1} {It}"]) == ["who", "topic", "it"], names(["a {who} {Topic}", "{it} {who}", "{ } {} {1} {It}"]))
ok("hours of digits are quick to refuse", heard("send update to sam at " + "5 " * 50 + "about x", "send update", UPDATE + ["at {time}"]) is None)
ok("filled", fill(UPDATE, dict(who="Sam", topic="the launch")) == ["message Sam", "say the launch is ready"])
ok("a currency sign already in one step", fill(["record ${amount}", "copy {amount}"], "$ 20") == ["record $20", "copy $ 20"])
ok("the unit goes after the number once", fill(["record {fee} €", "take {amount}%"], dict(fee="20 €", amount="5 %")) == ["record 20 €", "take 5%"])
ok("in one go", fill(["{who} {topic}"], dict(who="{topic}", topic="{who} {topic} {")) == ["{topic} {who} {topic} {"])
ok("signs of a regular expression", fill(["say {topic}"], dict(topic=r"\1 \g<0> $1")) == [r"say \1 \g<0> $1"])
for what in ("salt", "the {it}", "the end", "a\\b", "C++"):
    ok(f"{{it}} as habits.py does it: {what}", fill(["search the {it} and {it}", "open {It}"], what) == [x.replace("{it}", what) for x in ["search the {it} and {it}", "open {It}"]])
ok("the the", fill(["open the {topic} now"], dict(topic="the plan")) == ["open the plan now"])
ok("the my", fill(["open the {topic}"], dict(topic="theatre")) == ["open the theatre"])
ok("one text for the only blank", fill(["message {who}"], "Sam") == ["message Sam"])
ok("other braces stay", fill(['type {"a": 1} {who}'], "Sam") == ['type {"a": 1} Sam'])
ok("an open blank is never done", refused(lambda: fill(UPDATE, dict(who="Sam"))) == "What is the topic?")
ok("but can be shown", fill(UPDATE, dict(who="Sam"), rest="...") == ["message Sam", "say ... is ready"])
ok("steps are not changed", UPDATE == ["message {who}", "say {topic} is ready"])

for steps, values, want in ((UPDATE, dict(who="Sam", topic="x"), ""), (UPDATE, {}, "Who is it for, and what is the topic?"), (UPDATE, dict(topic="x", who="  "), "Who is it for?"), (TRIP, dict(city="Rome"), "What should I put for nights?"),
                            (IT, "", "What is it for?"), (IT, "salt", ""), (["open OBS"], {}, ""), (MEET, None, "Who is it for, what is the topic, and what is the day?")):
    ok(f"asked: {want or 'nothing'}", missing(steps, values) == want, missing(steps, values))

DONE = ["message Sam", "say the launch is ready", "Send Sam's notes to Samuel about the Launch"]
ok("words become blanks", blank(DONE, dict(who="sam", topic="the launch")) == ["message {who}", "say {topic} is ready", "Send {who}'s notes to Samuel about {topic}"], blank(DONE, dict(who="sam", topic="the launch")))
ok("and get a name of their own", blank(["message Sam", "write about lunch", "open Paint"], ["Sam", "lunch", "Paint"]) == ["message {who}", "write about {topic}", "open {what}"])
ok("a second one of a kind", blank(["message {who}", "call Sam"], "Sam") == ["message {who}", "call {who2}"])
ok("the longer one first", blank(["message Sam Lee and Sam"], dict(a="Sam", b="Sam Lee")) == ["message {b} and {a}"])
ok("not inside a blank", blank(["say {topic} topic"], dict(who="topic")) == ["say {topic} {who}"])
ok("he says the, the step does not", blank(["open budget"], dict(file="the budget")) == ["open {file}"])
ok("not in the steps", "none of the steps" in refused(lambda: blank(DONE, "Priya")))
ok("no words", refused(lambda: blank(DONE, ["the"])) and refused(lambda: blank(DONE, "")))
ok("no name for a blank", "cannot be the name" in refused(lambda: blank(DONE, {"a{b": "Sam"})))
ok("there and back", fill(blank(DONE[:2], dict(who="Sam", topic="the launch")), dict(who="Sam", topic="the launch")) == DONE[:2])

at = time.perf_counter()
for text in ("send update to " + "sam to " * 1000, "send update about " + "the a to for " * 300, "send update " + "to a about b " * 4, "please " * 1000 + "send update", "send update to sam about " + "now please " * 500 + "x", "send update to sam about " + "in a b " * 15):
    heard(" ".join(text.split()), "send update", UPDATE + [f"open {{x{n}}}" for n in range(4)], text)
fill(["the " * 5000 + "{" * 5000], {}, rest="...")
took = time.perf_counter() - at
ok("long ones are quick", took < 1, f"{took * 1000:.0f} ms")
print(f"{count[0]}/{count[1]}")
sys.exit(count[0] != count[1])
