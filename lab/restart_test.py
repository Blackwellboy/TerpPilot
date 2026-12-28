"""Slips of the tongue while dictating: false starts, words said twice, fillers, changes of mind, and names that are spelled out. No window, no model.

    python lab/restart_test.py

SLIPS are mended; MEANT is said on purpose and stays letter for letter. Each one is also read again, and read word by word as it grows: no word may vanish and come back.
"""
from here import LAB, ROOT
import re, sys, time
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import dictate, words
from dictate import written
bad, n = [], 0


def check(name, got, want=True):
    global n
    n += 1; ok = got == want
    if not ok: bad.append(name); print("FAIL ", name, "\n        got ", repr(got), "\n        want", repr(want), flush=True)


SLIPS = {
    # said again from the start
    "I want to, I want to go.": "I want to go.", "I want to I want to go home.": "I want to go home.", "So I want to, I want to say thanks.": "So I want to say thanks.", "We should we should call them.": "We should call them.",
    "Send me the, uh, the report.": "Send me the report.", "Send me the, the report.": "Send me the report.", "I think that, I think we need more time.": "I think we need more time.", "If you, if you could send it today.": "If you could send it today.",
    "I'll look at the, at the numbers.": "I'll look at the numbers.", "It was one of the, one of the best days.": "It was one of the best days.", "I need the... I need the keys.": "I need the keys.", "I found the. I found the keys.": "I found the keys.",
    "It's a, it's a small house.": "It's a small house.", "I put it in the in the box.": "I put it in the box.", "We need to, um, we need to talk.": "We need to talk.", "When I, when I get home, I'll call you.": "When I get home, I'll call you.",
    "I think we, I think we should wait.": "I think we should wait.", "I was, I was thinking about dinner.": "I was thinking about dinner.", "I don't I don't know the answer.": "I don't know the answer.", "Go to, to the shop.": "Go to the shop.",
    "He said that if you if you're late, call.": "He said that if you're late, call.", "And I guess we have to, we have to leave.": "And I guess we have to leave.", "I want to, I want to, I want to go.": "I want to go.", "They they left early.": "They left early.",
    "Because because it rained, we stayed.": "Because it rained, we stayed.", "This is for my, for my brother.": "This is for my brother.",
    # stutters and words that were cut off
    "I went, b-b-but it was closed.": "I went, but it was closed.", "T-t-that is fine.": "That is fine.", "I-I think so.": "I think so.", "W-we can go.": "We can go.", "It is c-c-cold here.": "It is cold here.",
    "Send the repo- the report.": "Send the report.", "Send the repo- report.": "Send the report.", "I like the restau- the restaurant.": "I like the restaurant.", "We talked about the r- the river.": "We talked about the river.",
    # fillers, where the grammar proves them
    "It's, you know, hard.": "It's hard.", "It was, like, huge.": "It was huge.", "There were, like, ten people.": "There were ten people.", "We need a, you know, bigger car.": "We need a bigger car.", "But, you know, we tried.": "But we tried.",
    "And, like, we just left.": "And we just left.", "But, I mean, it works.": "But it works.", "So, you know, we went home.": "So we went home.", "We went home, you know, we were tired.": "We went home, we were tired.", "That's, like, a big problem.": "That's a big problem.",
    "I was tired, you know, and hungry.": "I was tired, and hungry.", "It's, like, you know, hard.": "It's hard.", "It was very, you know, quiet.": "It was very quiet.", "The, er, printer is broken.": "The printer is broken.", "Er, I think so.": "I think so.", "Um... maybe we should go.": "Maybe we should go.", "So, um... we left.": "So we left.",
    "Because, you know, it rained.": "Because it rained.", "That was the plan, so yeah.": "That was the plan.", "That was the plan. So, yeah.": "That was the plan.", "It was the, you know, the old car.": "It was the old car.", "He's, like, really tired.": "He's really tired.",
    # taken back
    "I love it. I hate it. Strike the last sentence. Let's go.": "I love it. Let's go.", "I love it, strike that, I hate it.": "I hate it.", "We won. We lost. Never mind that last part. We drew.": "We won. We drew.", "We won. We lost. No, scratch that last sentence. We drew.": "We won. We drew.",
    "The plan is late. The plan is dead, let me rephrase, the plan is on hold.": "The plan is late. The plan is on hold.", "We can meet at noon. Sorry, let me start over. We can meet at one if you like.": "We can meet at one if you like.",
    "Hello. The car is red. Let me rephrase that. The car is dark red.": "Hello. The car is dark red.", "I saw Dr. Smith, scratch that, I saw Anna.": "I saw Anna.",
    # more ways to put one word right
    "Let's meet Tuesday, or rather Wednesday.": "Let's meet Wednesday.", "Let's meet on Tuesday, sorry, I meant Thursday.": "Let's meet on Thursday.", "The meeting is at five, correction, six.": "The meeting is at six.", "The meeting is at five. Correction, six.": "The meeting is at six.",
    "Call me at five, wait no, six.": "Call me at six.", "The game is Tuesday. No wait, Thursday.": "The game is Thursday.", "Ask Tom. Wait, no, Jerry.": "Ask Jerry.", "Let's meet Tuesday, actually make it Wednesday.": "Let's meet Wednesday.",
    "Let's meet Tuesday actually make it Wednesday.": "Let's meet Wednesday.", "Let's meet on Tuesday, not Tuesday, Thursday.": "Let's meet on Thursday.", "Let's meet on Tuesday. No, not Tuesday, Thursday.": "Let's meet on Thursday.", "Ask Tom about it. Not Tom, Jerry.": "Ask Jerry about it.",
    "Take five chairs, not five, six.": "Take six chairs.", "It is in March, sorry, not March, April.": "It is in April.", "Order 40 lamps, sorry, 45 lamps.": "Order 45 lamps.",
    # a whole phrase
    "Send it to the marketing team, no, to the sales team.": "Send it to the sales team.", "Send it to the marketing team, no, to the sales team, by noon.": "Send it to the sales team by noon.", "He lives in north London, I mean south London.": "He lives in south London.",
    "I'll take the red one, no, blue.": "I'll take the blue one.", "Turn left, no, right at the lights.": "Turn right at the lights.", "It's in the kitchen, sorry, in the hall.": "It's in the hall.", "I'll bring the red car, no, the blue car.": "I'll bring the blue car.",
    "I'll ask my brother, wait, no, my sister.": "I'll ask my sister.", "I'll send it tomorrow morning, no, I'll send it tomorrow evening.": "I'll send it tomorrow evening.", "I want to go, no, to stay.": "I want to stay.",
    "Send it to the marketing team. No wait, to the sales team.": "Send it to the sales team.", "It's on the second, no, third floor.": "It's on the third floor.", "Come in the morning, no, in the afternoon, please.": "Come in the afternoon please.", "It is by the door, correction, by the window.": "It is by the window.",
    "Can you send it to the team, no, to the boss?": "Can you send it to the boss?", "We drove north, I mean south.": "We drove south.", "The house has a green, sorry, blue door.": "The house has a blue door.", "Put it on the table \u2014 no, on the chair.": "Put it on the chair.",
    # spelled
    "Ask Kathrin, that's K-A-T-H-R-Y-N.": "Ask Kathryn.", "Ask Catherine, that's K-A-T-H-R-Y-N, to come.": "Ask Kathryn to come.", "My cousin Shivon, spelled S-I-O-B-H-A-N, is here.": "My cousin Siobhan is here.", "Her name is Neve, spelled N-I-A-M-H.": "Her name is Niamh.",
    "Ask Jon, that's J O H N.": "Ask John.", "Write to Meyer, M-E-Y-E-R, that's M-E-I-E-R.": "Write to Meyer, M-E-Y-E-R, that's M-E-I-E-R.", "I like the colour, spelled C-O-L-O-R.": "I like the color.", "Send it to Eric with a K.": "Send it to Erik.", "I completed the form for Ann with an E.": "I completed the form for Anne.", "Get Erik with a C.": "Get Eric.", "Can you get Ann with an E?": "Can you get Anne?", "Ask Catherine with a K, please.": "Ask Katherine, please.",
    "This is Sara with an H.": "This is Sarah.", "Ask Sarah without an H.": "Ask Sara.", "Ask Karl with a C.": "Ask Carl.", "Call Ann with an E.": "Call Anne.", "Tell Mark, with a C, that we won.": "Tell Marc, that we won.",
}
MEANT = """It was very, very good.|No, no, no.|No, no, no, that is wrong.|Bye bye.|He had had enough.|I know that that is true.|Had I, had we known, it would be different.|It's a long, long way.|Knock knock.|Knock, knock.
I mean it.|You know what?|You know what, let's go.|I like it.|Do it like this.|Never mind the rain.|Wait, what?|Sorry, I can't come.|Sorry, I meant to call you.|We will, we will rock you.|We will we will rock you.
Row, row, row your boat.|Bye, bye.|Come on, come on.|Thank you, thank you.|I know, I know.|My, my, what a day.|So do I, I think.|What is it made of, of course?|The one I gave it to, to be honest, was old.|Take plan A, a good one.|What am I, I wonder.
If you want to, you want to win.|When I want to, I want to do it well.|What we have we have together.|If you know, you know.|When we eat, we eat well.|If you have to you have to go.|Everything I need to I need to buy.|The more the merrier.|He is a so-so cook.|Tom and I, I think, will go.
Uh-huh.|Uh-oh, it broke.|I told you you could go.|He moved in in May.|She is over there, there by the door.|Is that a big if, if I may ask?|Oh my, oh my.|You and you and you.|What it is is a mess.|Yes, we can, we can do it.|It's over, it's over.|To be, or not to be.
We offer pre- and post-war flats.|A two- or three-day trip.|Use a T-test.|Send an e-mail.|She has an X-ray.|A long-term plan.|It is a win-win.|Take I-95 north.|The co-op is closed.|He is an A-and-B man.|A well-worn coat.|Do a re-run.
As you know, we moved.|You know, I like it.|I mean, we have time.|No worries if not, I mean, we have time.|The bar we went to, you know, the old one.|The trip we talked about, you know, the long one, is off.|She was, like, no way.|And he's, like, what?|I was like, no way.
What do you like, like, really?|There are things I like, like music.|It is sort of done.|It's basically a loan.|It is, basically, a loan.|So yeah, let's go.|Do you agree? So yeah.|You know, he said, it rains.|That's how it is, you know, the city is loud.|I think so, you know, the plan is good.|He took her to the ER, the one in town.
Do you know, by the way, where she is?|The team, like the rest of us, is tired.|I can, you know, the car is here.|Birds like you know, and birds like me.|He is, I mean, was a friend.|I'd rather not, you know, the rain.
Please strike the last sentence of the contract.|Delete the last sentence. Then send it.|Forget that, I was wrong.|Can you buy milk? Actually, forget that, I have some.|Let's start over.|Go back, I forgot my keys.|Never mind, I found it.|Never mind the last part of the film.|Let me rephrase that.|You were late. Let me rephrase that. Nobody came.
Before you answer, let me rephrase.|We will win. Let me say that again. We will win.|I take that back.|The strike that day was long.|Let me start over there.|I'll ignore the last part.|Do not go back.|He asked me to strike that from the list.|There was a strike, the last one was in May.
Let's meet Monday, not Tuesday.|It's not Tuesday but Thursday.|Not Tuesday, Thursday.|I work Monday, not Tuesday, Thursday or Friday.|Is it Tom? Not Tom, Jerry.|This text needs correction, Tuesday at the latest.|Correction: the shop is open.|Is it Monday? No wait, it is Tuesday.|Call Tom. No wait, Anna is here.
I would rather go Tuesday, or rather not go.|We need five, not four, six is too many.|The team on Monday actually made it.|You can actually make it Friday.|I met Tom, not Anna, Jerry was there too.
I didn't send it to the marketing team, no, to the sales team.|Did you send it to the team? No, to the boss.|I asked the team, no, the boss knows.|I'll miss the party, sorry, the car broke.|We got there in time, no, in fact we were early.|I'm sorry, the shop is closed.|There is no one, no one at all.|Is there tea, no, there is coffee.
He left, sorry, right after lunch.|It was big, no, huge.|It took minutes, no, hours.|I love London, I mean south London.|I want tea, I mean green tea.|You must go, no, you must not go.|We went to the beach. No, to the hills.|The light is red, no, green means go.|I like the city, I mean, I like the people.
He said no, to the surprise of us all.|To Tom, no less.|I said no, in the end.|There were no cars, no buses, no trains.|In the end, no, at the end of the day, we lost.|It's a yes, no, maybe thing.|Oh no, the car is gone.|I'm at home, sorry, at the moment I can't talk.|She said yes, no, she said nothing.
How do you spell Kathryn? That's K-A-T-H-R-Y-N.|My name is spelled S-I-O-B-H-A-N.|Is Kathryn spelled K-A-T-H-R-Y-N?|Anne with an E.|I passed German with an E.|She got Latin with an E.|He failed Greek with a C.|I finished Kinesiology with a C.|I completed Kinesiology with a C.|He came with a K9 dog.|She drew a box with a K on it.|Tom with a B in math is happy.|Vitamin C with a D.|I work for the F-B-I.|The answer is A, that's A, B, C.|Ask Erik with a K.|It starts with a K.
He said "I want to, I want to go" and left.|She wrote "It's, you know, hard" on the wall.|He said "send it to Tom, no, to Anna" twice.|The band played "I want to, I want to be free".|I turned the light on, on and off.|I came to see you, you know that.|We were there, there and back.|No, I mean it.|It is what it is, it is late.
I, for one, like it.|If only, if only.|It was, it was not, it was again.|What you see, you see.|She sells, she buys.|I should, you should, we all should.|The red, the blue and the green one.|On Monday, on Tuesday and on Friday.|To the left, to the right.|From the north, from the south.|Is it red or blue?|My first, second and third car.|Yes or no, right or left.
Sorry, the first one was mine.|I mean the blue one.|It was Anna, sorry to say.|First of all, no, thanks.|You said Tuesday, I said no, Wednesday is better.|The old car, the new car, no difference.|In April, not May, we moved.|At two, not three, please.
It is a hut, or rather a hovel.|For Anna, or rather for me, it is new.|Oh yes, said I, I must go.|Whose turn is it, mine or yours?"""
MEANT = [x for line in MEANT.splitlines() for x in line.split("|")]


BACK = re.compile(r"(?:strike|scratch) (?:that|the)|let me (?:rephrase|start)|never mind that", re.I)


def steady(heard):
    """As it grows, word by word, the way the live words come: the part that already is as it will be at the end never gets shorter. Taking a sentence back may do that once."""
    end, was, bits, back = words.clean(written(heard)), 0, heard.split(), bool(BACK.search(heard))
    for k in range(2, len(bits) + 1):
        now, i = words.clean(written(dictate.agreed(" ".join(bits[:k]), " ".join(bits[:k])))), 0
        while i < min(len(now), len(end)) and now[i] == end[i]: i += 1
        if i < was and not back: return " ".join(bits[:k]), " ".join(now)
        back = back and i >= was; was = i
    return True


def said(*parts, literal=""):
    """One pause after the other, each part settled before the next one comes."""
    d = Fake(old=literal, literal_end=len(literal), own=(), ordinary=lambda w: False, dashed=False, waits="")
    for p in parts: d.old = dictate.Dictation.all(d, p)
    return d.old


for heard, want in SLIPS.items():
    check(heard, written(heard), want); check("the same when read again: " + want, written(want), want)
for x in MEANT: check("stays: " + x, written(x), x)
for x in [*SLIPS, *MEANT]: check("steady: " + x, steady(x))
for x in [*SLIPS, *MEANT]:                   # the same behind another sentence, and with more to come
    a, b = "It rains here. " + x, x + " It rains here."
    if x[-1] in ".!?": check("behind a sentence: " + x, written(a), "It rains here. " + SLIPS.get(x, x)); check("before a sentence: " + x, written(b), SLIPS.get(x, x) + " It rains here.")

BEFORE = "Dear Anna, thanks for the photos. "
check("a quoted command stays literal while a later false start is fixed", said("I want to, I want to go.", literal="Scratch that."), "Scratch that. I want to go.")
for parts, want in {
    ("Send it to the marketing team.", "No wait, to the sales team."): "Send it to the sales team.",
    ("Let's meet on Tuesday.", "Not Tuesday, Thursday."): "Let's meet on Thursday.",
    ("We won.", "We lost.", "Strike the last sentence.", "We drew."): "We won. We drew.",
    ("Send me the.", "Send me the report."): "Send me the report.",
    ("The car is red.", "Let me rephrase that.", "The car is dark red."): "The car is dark red.",
    ("The meeting is at five.", "Correction, six."): "The meeting is at six.",
    ("Ask Kathrin,", "that's K-A-T-H-R-Y-N."): "Ask Kathryn.",
    ("Is it raining?", "No, no, no."): "Is it raining? No, no, no.",
    ("We went to the beach.", "No, to the hills."): "We went to the beach. No, to the hills.",
    ("I want to.", "I want to go."): "I want to. I want to go.",
}.items():
    check("over a pause: " + " | ".join(parts), said(*parts), want); check("behind older words: " + " | ".join(parts), said(BEFORE.strip(), *parts), BEFORE + want)
long = " ".join(f"This is the sentence with the number {k} in it." for k in range(100, 130))
check("what lies far back is not read again", said(long, "I want to, I want to go."), long + " I want to go.")
took = 9e9
for _ in range(20): start = time.perf_counter(); written(long[-420:] + " I want to, I want to go."); took = min(took, 1000 * (time.perf_counter() - start))          # the best of them: other tests run beside this one
check(f"quick enough while somebody speaks: {took:.1f} ms", took < 30)
print(f"{n - len(bad)} of {n}   ({len(SLIPS)} slips, {len(MEANT)} meant)" + ("   FAILED" if bad else ""))
sys.exit(bool(bad))
