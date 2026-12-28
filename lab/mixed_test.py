"""Dictation: numbers, signs, lists, slips and corrections in one breath. Each of them has a test of its own; here is what happens where they meet.

    python lab/mixed_test.py        the rules, no window, no model
"""
from here import LAB, ROOT
import os, sys, time
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import dictate
from dictate import written
bad, n = [], 0


def check(name, got, want=True):
    global n
    n += 1; ok = got == want
    if not ok: bad.append(name); print("FAIL ", name, "\n        got ", repr(got), "\n        want", repr(want), flush=True)


MIXED = {          # as the listener writes it down -> as it should stand in the box
    # people at work and at home, as they say it
    "Move Mr. Hall to bed four, no, bed five.": "Move Mr. Hall to bed five.",
    "She's in room nine, no, room ten, no, room eleven.": "She's in room 11.",
    "Table six, no, table nine, wants the bill.": "Table nine wants the bill.",
    "Gate twelve, no, gate fourteen, is boarding.": "Gate 14 is boarding.",
    "She's on fifty milligrams, sorry, fifteen milligrams.": "She's on 15 milligrams.",
    "He is ten, no, eleven years old.": "He is eleven years old.",
    "We'll meet at ten, no, eleven, no, twelve.": "We'll meet at twelve.",
    "I had one kill, no, two kills. Sad.": "I had two kills. Sad.",
    "Delivery at fourteen Hill Street, no, forty Hill Street, ring the bell.": "Delivery at 40 Hill Street, ring the bell.",
    "My boss, I mean my old boss, called.": "My old boss called.",
    "Nurse, uh, can I get some water?": "Nurse, can I get some water?",
    "I read page two and page three.": "I read page 2 and page 3.",
    "W-w-what I m-mean is, it's, it's fine.": "What I mean is, it's fine.",
    "I, I just, I just wanted to ask if, if you're free.": "I just wanted to ask if you're free.",
    "Dear Sam comma. Thank you.": "Dear Sam, Thank you.",
    "materials colon new line sand comma cement comma and gravel": "Materials:\nsand, cement, and gravel",
    "patch notes colon bullet point shotgun damage down ten percent bullet point new map": "Patch notes:\n- Shotgun damage down 10%\n- New map",
    "The code is four two one, no, four two two.": "The code is 422.",
    "Miss Lane, I mean Mrs. Lane, is out.": "Mrs. Lane is out.",
    "Uncle Bob, I mean Uncle Jim, is here.": "Uncle Jim is here.",
    "The dose, i.e. two, no, three pills.": "The dose, i.e. three pills.",
    "I work here from two thousand nineteen.": "I work here from 2019.",
    "From two thousand to three thousand people came.": "From 2,000 to 3,000 people came.",
    "P-p-pass the s-salt and the t-test to S-Sam.": "Pass the salt and the t-test to Sam.",
    "Trust is a big question mark question mark": "Trust is a big question mark?",
    # numbers and signs
    "The discount is fifty percent sign off.": "The discount is 50% off.",
    "It costs dollar sign fifty, no, dollar sign sixty.": "It costs $60.",
    "It costs dollar sign fifty, no, sixty.": "It costs $60.",
    "It is twenty degree sign C.": "It is 20\u00b0C.",
    "The rate is 50 percent sign. We need more.": "The rate is 50%. We need more.",
    "Open paren fifty dollars, no, sixty dollars close paren.": "($60).",
    # corrections
    "She lives at twenty five Oak Street, no, twenty six Oak Street.": "She lives at 26 Oak Street.",
    "We need five chairs in the hall, no, six chairs.": "We need six chairs in the hall.",
    "We need five chairs in the hall, no, six chairs in the garden.": "We need six chairs in the garden.",
    "It costs $40, sorry, 45 per month.": "It costs $45 per month.",
    "Up 5%, no, 6 this year.": "Up 6% this year.",
    "At 3 PM, no, 4.": "At 4 PM.",
    "Call me at 3 p.m., no, 4 p.m. Then we go.": "Call me at 4 p.m. Then we go.",
    "On May 3 5 pm, no, 6 pm. Fifteen of them left.": "On May 3 6 pm. Fifteen of them left.",
    "She said quote we pay fifty dollars, no, sixty dollars unquote.": "She said \"we pay $60\".",
    "Let us meet at three pm, no, four. Twenty five dollars is fine.": "Let us meet at 4 PM. $25 is fine.",
    "Let us meet at three thirty pm, no, four fifteen pm. Three thirty pm works for me.": "Let us meet at 4:15 PM. 3:30 PM works for me.",
    # lists with numbers, corrections, addresses and quotes in them
    "Bullet list. Pay fifty dollars, no, sixty dollars. Next item, call Sam on Monday, sorry, Tuesday. End list. See you then.": "- Pay $60\n- Call Sam on Tuesday\n\nSee you then.",
    "Bullet point call Sam at three thirty pm, no, four pm. Bullet point quote yes unquote.": "- Call Sam at 4 PM\n- \"yes\".",
    "Bullet point sam dot lee at example dot com. Bullet point example dot com slash docs.": "- sam.lee@example.com\n- example.com/docs.",
    "Bullet point twenty five eggs, no, thirty eggs. Next bullet point sixteen pears.": "- 30 eggs\n- 16 pears.",
    "Bullet point ten to fifteen people. Bullet point three point five percent.": "- 10 to 15 people\n- 3.5%.",
    "Bullet point twenty five percent sign off. Next bullet, hash tag winning.": "- 25% off\n- #winning.",
    "Number one, Tuesday, no, Thursday works. Number two, call Tom.": "1. Thursday works\n2. Call Tom.",
    "Two things: first, pay fifty dollars, no, sixty dollars, second, call Sam.": "Two things:\n1. Pay $60\n2. Call Sam.",
    "Bullet point tea. Next item, and we, we went for a walk.": "- Tea\n- And we went for a walk.",
    # scratch that, in a list
    "Number one, call Sam, scratch that, call Jane. Number two, pay the bill.": "1. Call Jane\n2. Pay the bill.",
    "Bullet point milk. Bullet point eggs. Scratch that. Bread. Next item, tea.": "- Milk\n- Bread\n- Tea.",
    "Bullet point milk. Bullet point eggs. Scratch that. Bullet point bread.": "- Milk\n- Bread.",
    "bullet point milk bullet point eggs. scratch that. tea.": "- Milk\n- Tea.",
    "number one buy milk number two buy eggs. scratch that. buy tea.": "1. Buy milk\n2. Buy tea.",
    "Bullet point milk. Bullet point eggs. Scratch that. End list. See you.": "- Milk\n\nSee you.",
    "Bullet point milk. Scratch that. End list. See you.": "See you.",
    "Bullet point milk. Next item, eggs. Scratch that. Scratch that. Scratch that.": "",
    # headings with numbers
    "Heading level two chapter three. The start.": "## Chapter 3\nThe start.",
    "Heading two. Budget for two thousand twenty six. New line. We have two million dollars.": "## Budget for 2026\nWe have $2 million.",
    "All caps very important, all caps off, meet at three thirty pm.": "VERY IMPORTANT, meet at 3:30 PM."}
MEANT = (          # none of these is a command or a correction
    "The budget is $5,000, actually $4,000 of it is spent.", "Come at five, no, ten minutes early.", "Tomorrow is a seven start. No, actually, make that six thirty. Bring boots.", "Two for one, no, three for two.", "Move bed four, no, bed five needs it.",
    "First of all, no, second of all, how dare you.", "Sell half at one twenty, keep the rest.", "Euro dollar at one oh eight.", "May the fourth be with you.", "Question one is worth five and question two is worth ten.", "On page one and page two people see it.", "One two, one two, is this on?",
    "Put comma after however.", "Comma or no comma?", "The man I gave it to to keep safe.", "Tell me what it's for for example.", "Obs at ten were fine.", "If you just, you just ask.", "Half a tablet, no, a whole tablet.", "Whether it's Friday or, no, Saturday.", "Take a t-test on D-Day with a C-clamp.",
    "I saw five cats, well, six cats came.", "Monday morning is bad, actually Tuesday morning is good.", "At 3 PM, no, 4 people came.", "I paid $40, no, 45 people paid.", "Bullet point three to five are wrong.",
    "I have one bullet point and twenty slides.", "The dollar sign is missing.", "Send it to John Smith at nine, no, Jane Smith at ten.")
for said, want in MIXED.items():
    got = written(said)
    check(said, got, want)
    check("and again: " + said, written(got), got)
for said in MEANT:
    check("as it was said: " + said, written(said), said)
check("somebody is the best, that is no item", written("Number one is the best. Scratch that. He is good."), "He is good.")


def pauses(*parts, old=""):
    d = dictate.Dictation(Fake()); d.old = old
    for part in parts:
        d.old = d.all(part)
    return d.old


LONG = "This is a plain sentence that says nothing at all, and it goes on for a while. " * 12
check("a pause after each sentence: the item is still one after scratch that", pauses("Bullet point milk.", "Bullet point eggs.", "Scratch that.", "Bread.", "Next item, tea."), "- Milk\n- Bread\n- Tea.")
check("scratch that, twice", pauses("Bullet point milk.", "Next item, eggs.", "Scratch that.", "Scratch that.", "Next item, bread."), "- Milk\n- Bread.")
check("a sign in the next item leaves the list a list", pauses("Bullet point 25 eggs.", "Next bullet, hash tag winning."), "- 25 eggs\n- #winning.")
check("a list goes on behind a long text", pauses("Numbered list. Buy milk.", LONG.strip(), "Next item, pay fifty dollars, no, sixty dollars."), "1. Buy milk. " + LONG.strip() + "\n2. Pay $60.")
check("what lies far back is not touched", pauses("Pay fifty dollars, no, sixty dollars.", old=LONG.strip()), LONG + "Pay $60.")
for said in ("dot ", "no, ", "twenty five ", "five dollars, no, six ", "quote ", "number one, ", "slash "):
    start = time.perf_counter(); written(said * (2500 // len(said))); took = time.perf_counter() - start
    check(f"2500 letters of {said.strip()!r} take no two seconds", took < 2)
print(f"{n - len(bad)} of {n}", "  FAILED" if bad else ""); sys.stdout.flush(); os._exit(bool(bad))
