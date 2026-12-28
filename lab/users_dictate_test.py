"""What simulated users said, and what became of it: dictated words, the numbers on the screen, half and whole sentences, and words that come out twice. Needs no window and no model.

    .venv\\Scripts\\python lab\\users_dictate_test.py
"""
import sys
import time
from pathlib import Path
from types import SimpleNamespace as Fake

sys.path[:0] = [str(Path(__file__).resolve().parent.parent / "src")]
sys.stdout.reconfigure(encoding="utf-8")
import dictate
import digits
import reflex
import words

# what was heard, and what is to be in the box
WRITTEN = {
    # a listener puts a full stop behind every phrase
    "Dear Sam comma.": "Dear Sam,", "Hello comma.": "Hello,", "I want milk comma eggs comma.": "I want milk, eggs,", "Milk comma eggs comma and bread.": "Milk, eggs, and bread.", "Dear Sam comma. Thank you.": "Dear Sam, Thank you.",
    "He wrote the word comma.": "He wrote the word comma.", "It has an Oxford comma.": "It has an Oxford comma.", "There is a trailing comma.": "There is a trailing comma.", "How are you question mark.": "How are you?",
    # the name of a mark that is no mark
    "It's a big question mark for us.": "It's a big question mark for us.", "There's a huge question mark over it.": "There's a huge question mark over it.", "He came to an abrupt full stop.": "He came to an abrupt full stop.",
    "That is a question mark over the plan.": "That is a question mark over the plan.", "Is that a good idea question mark": "Is that a good idea?", "Is the house big question mark": "Is the house big?",
    # not every "uh" is one
    "Uh-huh.": "Uh-huh.", "Uh-oh, I dropped it.": "Uh-oh, I dropped it.", "Um-hmm.": "Um-hmm.", "um hello": "Hello", "Um, so I was, uh, thinking": "So I was thinking",
    # twice, and meant
    "The people I live with, with no exception, are kind.": "The people I live with, with no exception, are kind.", "Is it for, for example, Sam?": "Is it for, for example, Sam?", "I take vitamin A a day.": "I take vitamin A a day.",
    "Bring the A, a B and a C.": "Bring the A, a B and a C.", "He had had enough.": "He had had enough.", "I think that that is fine.": "I think that that is fine.", "It was very very good.": "It was very very good.",
    "He said, he said it.": "He said, he said it.", "What it is is a mess.": "What it is is a mess.", "I told you you could.": "I told you you could.",
    # twice, and not meant
    "I, I, I want to, to go.": "I want to go.", "the the parcel": "the parcel", "it is for for Sam": "it is for Sam", "Set an alarm for for.": "Set an alarm for.", "B-b-because he he said no": "Because he said no", "The c-c-cat sat.": "The cat sat.", "I'm I'm fine": "I'm fine", "W-w-we go": "We go", "I-I-I think so": "I think so", "I saw a-a-a dog.": "I saw a dog.", "Two A-A-A batteries.": "Two A-A-A batteries.",
    "My name is L-L-O-Y-D.": "My name is L-L-O-Y-D.", "It is A-A-R-O-N Smith.": "It is A-A-R-O-N Smith.",
    "Take the t-test and wear a t-shirt.": "Take the t-test and wear a t-shirt.", "She got an x-ray on D-Day.": "She got an x-ray on D-Day.", "Do the cha-cha-cha": "Do the cha-cha-cha",
    # spelled out is no stutter, and neither is what belongs to two halves
    "B-B-C news.": "B-B-C news.", "The BBC, A-A-A batteries.": "The BBC, A-A-A batteries.", "Go to w-w-w dot example dot com.": "Go to www.example.com.", "Go to w dash w dash w dot example dot com.": "Go to w-w-w.example.com.", "A-a-ron.": "A-a-ron.", "I-I-I can't.": "I can't.", "Wh-wh-what?": "What?", "Th-th-the dog.": "The dog.",
    "The one I was thinking of, of course, is blue.": "The one I was thinking of, of course, is blue.", "You and I, I think, should talk.": "You and I, I think, should talk.", "Between you and I, I don't trust him.": "Between you and I, I don't trust him.", "I saw The The live.": "I saw The The live.",
    "There is no 4, no 5, and no 6.": "There is no 4, no 5, and no 6.", "Uh oh.": "Uh oh.", "I was like uh huh.": "I was like uh huh.", "Of, of course I can.": "Of course I can.", "UH-60 helicopters.": "UH-60 helicopters.",
    "We went to to Paris.": "We went to Paris.", "Are you coming? Question mark.": "Are you coming?", "What a day! Exclamation point.": "What a day!", "I said never mind, and he left.": "I said never mind, and he left.", "Never mind the noise, the flat is lovely.": "Never mind the noise, the flat is lovely.",
    # a part of it is no correction
    "The budget is $5,000, actually $4,000 of it is spent.": "The budget is $5,000, actually $4,000 of it is spent.", "The invoice is $9,200, actually $3,000 of that is tax.": "The invoice is $9,200, actually $3,000 of that is tax.",
    "We booked $900, no $300 of it cleared.": "We booked $900, no $300 of it cleared.", "The total is $4,500, no, $5,400.": "The total is $5,400.", "The price is $400, sorry, $450 with tax.": "The price is $450 with tax.", "I want five, no, six of them.": "I want six of them.",
    # corrected twice
    "We'll meet at ten, no, eleven, no, twelve.": "We'll meet at twelve.", "Meet me Monday, no, Tuesday, no, Wednesday.": "Meet me Wednesday.", "Ship it Tuesday, no, Thursday, sorry, Friday.": "Ship it Friday.",
    "We ordered ten, wait, twelve, no, fifteen chairs.": "We ordered 15 chairs.", "The meeting is at three, no, four.": "The meeting is at four."}
# said on its own while he dictates
ENDS = ["Stop.", "stop stop", "Stop, stop, stop.", "done done", "s-stop", "I'm done.", "okay I'm done now", "end dictation please", "quit dictation", "I'm finished", "stop dictating"]
TYPED = ["I'm done with it.", "I'm finished with that.", "The bus will stop", "stop by the shop", "I'm done with him", "I'm finished with the report", "Stop the car", "well done", "No no no"]
# with numbers on the screen: which one, and what is written there
NUMBERS = {"type the answer is in 4": None, "type the keys are in ten": None, "type my name in 3": (3, "my name"), "type I'll be back in five": None, "type I'll be back in 5": None, "type see you in ten": None, "type I was born in ninety": None, "pick one for me": None, "just pick one": None, "choose one for me please": None,
           "open one": (1, None), "press one": (1, None), "select two": (2, None), "pick number one": (1, None), "pick two": (2, None), "type hello into 7": (7, "hello"), "write hi there in box seven": (7, "hi there"), "type I'll be back in box 5": (5, "I'll be back"),
           "write see you at 5 into 12": (12, "see you at 5"), "type hello in 7": (7, "hello")}
SEEN = {"turn the numbers off": "hide", "take the numbers away": "hide", "switch off the numbers": "hide", "turn off the numbers": "hide", "numbers off": "hide", "turn the grid off": "hide", "turn the grid on": "grid", "grid": "grid", "turn the numbers on": "show", "show numbers": "show",
        "show me the numbers": None, "turn the lights off": None}
# all of it, so nobody has to wait for more
WHOLE = ["I want that", "I need it", "Can you hear me", "Are you there?", "Let's go", "How about no", "What about this one", "I like it", "No, I don't", "I think so", "I did", "what was that movie called", "what is that song called", "what's that app called", "Run git status in this window and tell me what it says.", "tell me what it says", "read me what it says", "do what it says", "what's chat saying", "tell me what he's saying", "what are people saying", "what is this song called", "What's this song called?",
         "what does my day look like", "What does my day look like?", "what does tomorrow look like", "What does he look like", "What's it like", "Tell me what the photo looks like", "Tell me what this error says.", "Tell me what this font is called.",
         "Tell me what this button is for.", "How do you spell because?", "how do you spell their", "How do you spell like?", "how do you spell dinosaur"]
HALF = ["Can you", "Can you?", "Could you please", "I want you", "I want you to", "No, I", "No I", "How about", "What about", "Hey, can you just", "I need you", "Let's", "Okay, so can you", "Maybe we could", "I", "If you could",
        "what was that file that he called", "the song is called", "write a note saying", "tell Bob that", "make a file called", "make a note that says", "create a folder called", "search for", "I would like", "Can you search for some", "Something like", "Write to Sam that says", "how do you spell the", "what if he says", "what do I do when it says",
        "tell me what it says...", "what is in the file called", "what is the best app for", "What to do with a file called", "remind me what to do if it looks like", "what is the word for"]
# what came out twice, and the same said once
ONCE = {"open y-youtube": "open youtube", "s-s-scroll down": "scroll down", "n-n-next tab": "next tab", "p-p-pause": "pause", "volume to to thirty": "volume to thirty", "open the the calculator": "open the calculator", "set a set a timer for five minutes": "set a timer for five minutes",
        "start a start a timer for ten minutes": "start a timer for ten minutes", "set a a timer for ten minutes": "set a timer for ten minutes", "open open youtube": "open youtube",
        "search for t-test": "search for t test", "open t-shirt": "open t shirt", "open x-ray": "open x ray", "search for the the": "search for the the", "play the the": "play the the", "write to to him": "write to to him", "go to to do": "go to to do", "switch to to-do": "switch to to do", "search for b-b-gun": "search for b b gun",
        "set a pasta timer for five minutes": "set a pasta timer for five minutes", "open d-day": "open d day"}


def ended(text):
    # Use the real command parser. Merely checking whether a phrase is literal
    # must not count as having acted on it.
    d, finished = dictate.Dictation(Fake(pending=None)), []
    d.finish = lambda: finished.append(True)
    d.command(text)
    return bool(finished)


def number(text):
    d = digits.Digits(None)
    d.shown, d.gone, d.more = None, time.time(), lambda n: {}
    got = d.quick(text, None)
    return got and (got["n"], got.get("value"))


bad = [(t, "is written as", dictate.written(t), "and not as", w) for t, w in WRITTEN.items() if dictate.written(t) != w]
bad += [(t, "should end dictation") for t in ENDS if not ended(t)] + [(t, "should be typed") for t in TYPED if ended(t)]
bad += [(t, "gives", number(t), "and not", w) for t, w in NUMBERS.items() if number(t) != w]
bad += [(t, "is taken as", got, "and not as", w) for t, w in SEEN.items() for got in [(digits.Digits(None).quick(t, None) or {}).get("act")] if got != w]
bad += [(t, "is whole") for t in WHOLE if words.trails(t) or words.breaks_off(t)] + [(t, "is not finished") for t in HALF if not words.trails(t)]
bad += [(t, "is taken as", reflex.plain(t), "and not as", w) for t, w in ONCE.items() if reflex.plain(t) != w]
for b in bad:
    print("WRONG", *b)
n = sum(map(len, (WRITTEN, ENDS, TYPED, NUMBERS, SEEN, WHOLE, HALF, ONCE)))
print(f"{n - len(bad)}/{n}"); sys.exit(bool(bad))
