"""Ages, blood pressure and times with a dot, and what was found wrong in whole dictations: each beside the same words in another meaning.

    python lab/shapes_test.py            the rules, no window, no model
"""
from here import LAB, ROOT
import sys
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import dictate, signs
bad, n = [], 0
written = lambda text: signs.bare(dictate.written(text))


def check(name, got, want=True):
    global n
    n += 1; ok = got == want
    if not ok: bad.append(name); print("FAIL ", name, "\n        got ", repr(got), "\n        want", repr(want), flush=True)


SAID = {
    "Patient is a fifty four year old man.": "Patient is a 54-year-old man.",
    "She is a 54 year old.": "She is a 54-year-old.",
    "My five year old loves it.": "My five-year-old loves it.",
    "Two 5 year olds came.": "Two 5-year-olds came.",
    "My twenty-five-year-old car still runs.": "My 25-year-old car still runs.",
    "A bright 12 year old boy asked.": "A bright 12-year-old boy asked.",
    "Blood pressure is one forty over ninety.": "Blood pressure is 140/90.",
    "Her blood pressure went from 150 over 95 to 140 over 90 today.": "Her blood pressure went from 150/95 to 140/90 today.",
    "BP one oh five over seventy.": "BP 105/70.",
    "The plan for, for tomorrow is simple.": "The plan for tomorrow is simple.",
    "The trip to, to Rome was long.": "The trip to Rome was long.",
    "Well ellipsis I do not know.": "Well… I do not know.",
    "I was thinking, ellipsis, maybe not.": "I was thinking… maybe not.",
    "Run git commit double dash amend.": "Run git commit --amend.",
    "Run npm install double dash save-dev.": "Run npm install --save-dev.",
    "Ask code x to fix it.": "Ask Codex to fix it.",
    "Open codex.": "Open Codex.",
    "all caps, urgent, please read this": "URGENT, please read this",
    "All caps urgent and please reply.": "URGENT and please reply.",
    "We meet at 6.15 in the morning.": "We meet at 6:15 in the morning.",
    "The train leaves at 7.45 from platform 3.": "The train leaves at 7:45 from platform 3.",
    "We won, dash, and nobody saw it.": "We won – and nobody saw it.",
    "A 3.30 am, no, 4.15 am start.": "A 4:15 am start.",
    "She has a three month old baby.": "She has a three-month-old baby.",
    "A ten day old beard.": "A ten-day-old beard.",
    "His blood pressure, 120 over 80, was fine.": "His blood pressure, 120/80, was fine.",
    "Patient has blood pressure of 140 over 90 and a cough.": "Patient has blood pressure of 140/90 and a cough.",
    "The 3.30 p.m. train.": "The 3:30 p.m. train.",
    "We get up at 5.30.": "We get up at 5:30.",
    "We need, new line, dash, milk, dash, eggs, dash, bread": "We need\n- Milk\n- Eggs\n- Bread",
}
# The same words in another meaning. All of it stays.
STAYS = """
He is 54 years old.
In a year old barn.
Blood pressure fell by 14 over 90 days.
Blood pressure averaged 140 over 90 days.
We drove 140 over 90 miles.
Who is it for, for Anna?
We did the work for, for free.
What are you waiting for, for him to call?
The key to, to me, is time.
Worst-case linear-time ellipsis matching is hard.
Mix double dash cocktails for the party.
the code x returns zero
All caps, scarves and gloves are on sale.
All caps, hats, scarves, and gloves are on sale.
The share was at 6.15 in the morning.
Coffee costs 3.30.
It grew at 3.30 percent.
Somebody said that long ago we did all of the work for, for free.
Blood pressure 90 over 140.
Version 3.30 is out.
We got up at 5.30.
The rate is leaving at 3.30 percent.
Codex and the code X.
The help of, of course, was great.
The road to, to put it mildly, is bad.
The idea for, for what it's worth, was mine.
The dollar was left at 1.25 today.
Order double dash cocktails for us.
All caps, big and small, were sold.
""".strip().split("\n")


def main():
    for said, want in SAID.items():
        check(said, written(said), want); check("twice: " + said, written(written(said)), want)
    for said in STAYS:
        check("stays: " + said, written(said), said)
    print(f"{n - len(bad)} of {n}" + ("" if not bad else "   FAILED")); sys.exit(bool(bad))


if __name__ == "__main__": main()
