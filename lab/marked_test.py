"""Marked text and what is said over it: an order about it, or the words that are to stand there instead (order() in src/rewrite.py). Short ones above all.

    python lab/marked_test.py           no window, no model
"""
from here import LAB, ROOT
import sys
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import plainly, rewrite
bad, n = [], 0


def check(name, got, want=True):
    global n
    n += 1; ok = got == want
    if not ok: bad.append(name); print("FAIL ", name, "\n        got ", repr(got), "\n        want", repr(want), flush=True)


MAIL = "Hi Sam, thanks for the call. I looked at the offer again and I think the price is too high. Can we talk on Thursday at 3 pm? Best, Alex"
CHAT = "Sounds good to me, see you there tonight then"
NOTE = "The new schedule starts in March. Everybody gets two weeks to get used to it, and after that we look at it again."
PARTY = "Party at my place on Saturday \U0001f389 bring a friend and something to drink \U0001f37b"
LIST = "- milk\n- eggs\n- two loaves of bread\n- the cake for Saturday"
# marked, said
WORDS = [
    ("Wednesday at three", "Thursday at four"), ("Thanks", "Best regards"), ("one ticket for the show, please", "Two tickets"), ("Sounds good", "Make it two"), ("I will have the soup", "Make it two"), ("Longer hours", "Shorter hours"), (NOTE, "Shorter hours"),
    ("In German", "In English"), ("Kind regards", "Warm regards"), ("Kind regards", "Sincerely"), ("next week", "Tomorrow"), (MAIL, "Thursday works for me"), (MAIL, "Sounds great, see you then"), (MAIL, "No thanks"), (CHAT, "Can't make it tonight"), (CHAT, "Make it eight"), (CHAT, "Make it quick"),
    (CHAT, "Keep it"), (CHAT, "Cut it out"), (CHAT, "Drop it"), (CHAT, "Never mind"), (CHAT, "Change of plans"), (CHAT, "Change of plans, we meet at eight"), (CHAT, "Say hi to your mom"), (CHAT, "Say no more"), (CHAT, "Say it again"), (CHAT, "Read it out loud"), (CHAT, "Better late than never"),
    (CHAT, "Better not"), (CHAT, "Short answer: no"), (CHAT, "Long story short, I am out"), (CHAT, "Simple as that"), (CHAT, "Clear as day"), (CHAT, "Bold move"), (CHAT, "Formal dress only"), (CHAT, "Casual Friday"), (CHAT, "Less is more"), (CHAT, "More or less"), (CHAT, "More than enough"), (CHAT, "More to come"),
    (CHAT, "Remove your shoes at the door"), (CHAT, "Delete my number"), (CHAT, "Drop the kids at school"), (CHAT, "Cut the grass"), (CHAT, "Fix the roof"), (CHAT, "Fix the car first"), (CHAT, "Add milk"), (CHAT, "Add me on Discord"), (CHAT, "Add two eggs and stir"), (CHAT, "Check the oven"), (CHAT, "Check the list"),
    (CHAT, "Turn it off"), (CHAT, "Turn it down"), (CHAT, "Turn left at the light"), (CHAT, "Bring it down here"), (CHAT, "Put it in the fridge"), (CHAT, "Put it on the list"), (CHAT, "Write to me"), (CHAT, "Write it down"), (CHAT, "Start with the kitchen"), (CHAT, "End of story"),
    (NOTE, "No changes"), (NOTE, "No more meetings"), (NOTE, "No names, please"), (NOTE, "No numbers yet"), (NOTE, "Final version"), (NOTE, "Second draft"), (NOTE, "The short version is that we lost"), (NOTE, "Shorter lines at the bank"), (NOTE, "Simpler rules for everyone"), (NOTE, "Better pay for nurses"),
    (NOTE, "Stronger together"), (NOTE, "Cleaner air in the city"), (NOTE, "English lessons on Monday"), (NOTE, "French toast"), (NOTE, "Italian restaurant near the station"), (NOTE, "In French class we read a poem"), (NOTE, "In other words, we failed"), (NOTE, "In the past"), (NOTE, "As a list of names"),
    (NOTE, "Bullet train to Osaka"), (NOTE, "Table for two"), (NOTE, "A table for two at eight"), (NOTE, "Title to be decided"), (NOTE, "Present company excluded"), (NOTE, "Question everything"), (NOTE, "Two lines are down"), (NOTE, "Three words: I love you"), (NOTE, "One sentence was wrong"),
    ("happy", "Sad"), ("happy", "Happier"), ("short", "Shorter"), ("formal", "Informal"), ("the red one", "The blue one"), ("5 pm", "Half past six"), ("March 3rd", "March 4th"), ("Monday", "Tuesday"), ("Dear Sir", "Hi Tom"), ("Yes", "Yes, please"), ("Berlin", "New York"), ("more", "Less"), ("bullets", "Numbers"),
    (MAIL, "Friday"), (MAIL, "Friday at noon"), (MAIL, "Call me"), (MAIL, "Please advise"), (MAIL, "Please send me the latest version"), (MAIL, "Please fix this by Monday"), (MAIL, "Can you check the numbers again?"), (MAIL, "Can you make it on Friday?"), (MAIL, "Could you translate for us tomorrow?"),
    (MAIL, "I want to make it clear that we disagree"), (MAIL, "Let's make it a rule"), (MAIL, "Let's keep it simple"), (MAIL, "Let's cut the meeting short"), (MAIL, "We should make it shorter next time"), (MAIL, "Make sure you bring the keys"), (MAIL, "The tone was off"),
    # the second round, written after the first was mended
    (NOTE, "Make it Monday"), (CHAT, "Make it noon"), (NOTE, "Too cold"), (NOTE, "Too short notice"), (CHAT, "Too late"), (MAIL, "Too expensive"), (MAIL, "Too long ago"), ("Thursday", "Friday instead of Thursday"), (MAIL, "Tea instead of coffee"), (MAIL, "Let's meet Friday instead of Thursday"), (NOTE, "Fix the price"),
    (CHAT, "Fix the time machine"), (MAIL, "Fix the date with the dentist"), (CHAT, "Add butter to the list"), ("lowercase", "Uppercase"), ("small letters", "All caps"), ("numbered list", "Bullet points"), (NOTE, "In the future"), (NOTE, "The present"), (NOTE, "To the future"), (CHAT, "Keep it down"), (CHAT, "Keep it short"),
    (CHAT, "Break it up"), (CHAT, "Move it"), (CHAT, "Number please"), (CHAT, "Check this out"), (CHAT, "Sum it up for me tomorrow"), (CHAT, "Swap shifts with me"), (CHAT, "Switch it on"), (CHAT, "Take it easy"), (CHAT, "Take it out of the oven"), (CHAT, "Use the back door"), (CHAT, "Use a fork"), (CHAT, "Open with care"),
    (CHAT, "Close the door"), (CHAT, "Sign here"), (CHAT, "Sign it tomorrow"), (CHAT, "Give me a minute"), (CHAT, "Give it a try"), (CHAT, "Give it to Tom"), (CHAT, "Polish the shoes"), (CHAT, "Trim the hedge"), (CHAT, "Bold of you to say"), (CHAT, "Quote of the day"), (CHAT, "Highlight of my week"), (CHAT, "Correct"),
    (CHAT, "Correct me if I am wrong"), (CHAT, "Translate the menu"), (CHAT, "Clear"), (CHAT, "Format the drive"), (CHAT, "Continue without me"), (CHAT, "Finish the milk"), (CHAT, "Explain yourself"), (CHAT, "Expand the team"), (CHAT, "Merge onto the highway"), (CHAT, "Split the bill"), (CHAT, "Join the call"),
    # the third round
    (CHAT, "Make it work"), (CHAT, "Make it ten minutes"), (CHAT, "Make it three beers"), (CHAT, "Make it a large"), (CHAT, "Make this weekend count"), (CHAT, "Make them wait"), (CHAT, "Put them in order of size"), (CHAT, "Put it in writing"), (CHAT, "Turn that frown upside down"), (CHAT, "Change the locks"), (CHAT, "Switch seats with Tom"), (CHAT, "Replace the batteries in the remote"),
    (CHAT, "Take the first left"), (CHAT, "Take out the trash"), (CHAT, "Shorten the pants"), (CHAT, "Fix my name on the door"), (CHAT, "Check the date"), (CHAT, "Check the time"), (CHAT, "Add a comma and people get mad"), (CHAT, "Add more sugar"), (CHAT, "Sign the last page"), (CHAT, "Start over"), (CHAT, "Less sugar"), (CHAT, "Without a doubt"), (CHAT, "In short, no"), (CHAT, "In plain sight"), (CHAT, "As a friend"), (CHAT, "As a pirate ship"), (CHAT, "Like a boss"), (CHAT, "To the point"),
    (LIST, "Butter"), (LIST, "Sort the socks"), (LIST, "Number one priority"), (LIST, "Remove the old lamp from the hall"), (LIST, "Clean up the kitchen"), (LIST, "Highlight of the day"), (LIST, "Underline of the budget"),
]
ORDERS = [
    (MAIL, "Shorter"), (MAIL, "Make it shorter"), (MAIL, "Too long"), (MAIL, "Too formal"), (MAIL, "In English"), (MAIL, "In German, please"), (MAIL, "German"), (MAIL, "More polite"), (MAIL, "Friendlier"), (MAIL, "Nicer"), (MAIL, "Delete this"), (MAIL, "Fix the date"), (MAIL, "Fix the greeting"), (MAIL, "Fix the time"),
    (MAIL, "Fix typos"), (MAIL, "Fix it"), (MAIL, "Fix this"), (MAIL, "Improve this"), (MAIL, "Clean this up"), (MAIL, "Rewrite"), (MAIL, "Summarize"), (MAIL, "Translate this"), (MAIL, "Bullet points"), (MAIL, "As a list"), (MAIL, "One sentence"), (MAIL, "Half the length"),
    (MAIL, "Make it Friday instead"), (MAIL, "Make it Friday"), (MAIL, "Make that 4 pm"), (MAIL, "Change the day to Friday"), (MAIL, "Change Thursday to Friday"), (MAIL, "Change the name to Tom"), (MAIL, "Friday instead of Thursday"), (MAIL, "Replace Sam with Tom"), (MAIL, "Remove the last sentence"), (MAIL, "Drop the greeting"),
    (MAIL, "Without the greeting"), (MAIL, "Add a greeting"), (MAIL, "Say thanks at the end"), (MAIL, "Sign it as Tom"), (MAIL, "Less wordy"), (MAIL, "Not so harsh"), (MAIL, "Make me sound smarter"), (MAIL, "Use simpler words"), (MAIL, "Correct the spelling"), (MAIL, "Check the grammar"),
    (PARTY, "No emojis"), (PARTY, "Remove the emojis"), (PARTY, "More emojis"), (CHAT, "Capitalize this"), (CHAT, "All caps"), (CHAT, "Make it a question"), (CHAT, "Make it bold"), (CHAT, "Put that in quotes"), (CHAT, "Say it nicer"),
    (MAIL, "Make it Friday at two"), (MAIL, "Make it half past four"), (MAIL, "Make it 4"), (MAIL, "Fix the time please"), (MAIL, "Too wordy"), (MAIL, "Way too long"), (MAIL, "4 pm instead of 3 pm"), (MAIL, "Past tense"), (MAIL, "In the past tense"), (CHAT, "Make it tomorrow"), ("Meeting at nine", "Make it ten"),
    ("report final", "All caps"), ("annual report", "Uppercase"), (MAIL, "Shorten"), (MAIL, "Tighten it"), (MAIL, "Proofread"), (MAIL, "Make it sound like me"), (MAIL, "Two sentences max"), (MAIL, "Split it into two paragraphs"), (MAIL, "Swap the first two sentences"), (MAIL, "Thursday should be Friday"),
    (MAIL, "Change 3 to 4"), (MAIL, "Take out the last line"), (MAIL, "Remove the part about the price"), (MAIL, "British spelling"), (MAIL, "Expand on this"), (MAIL, "Paraphrase"), (MAIL, "Softer"), (MAIL, "Warmer but shorter"), (MAIL, "Bold the date"), (MAIL, "Capitalize offer"), (MAIL, "Translate it back"),
    (MAIL, "Can this be shorter"), (MAIL, "Could this be nicer"), (MAIL, "Is there a shorter way to say this"), (MAIL, "How can I say this better"), (MAIL, "Word it better"), (MAIL, "Better wording"), (MAIL, "Different words"), (MAIL, "Take my name out"), (MAIL, "Delete the last two sentences"), (MAIL, "Drop everything after Thursday"), (MAIL, "Too many commas"), (MAIL, "Give me a title for this"),
    (MAIL, "Change it to Friday"), (MAIL, "Change the time to 4"), (MAIL, "Use steep instead of high"), (MAIL, "Add my name at the end"), (MAIL, "Make it sound native"), (MAIL, "Make this a tweet"), (MAIL, "Make this one paragraph"), (MAIL, "Remove my name"), (MAIL, "French please"), (MAIL, "Can I have that in French"), (MAIL, "Any mistakes"),
    (LIST, "Sort this"), (LIST, "Sort it alphabetically"), (LIST, "Number these"), (LIST, "Make it a numbered list"), (LIST, "Remove the bullets"), (LIST, "Turn this into a sentence"), (LIST, "Take out the eggs"), (LIST, "Remove the milk"), (LIST, "Add butter to the list"), (LIST, "Remove the second line"),
    ("one ticket for the show, please", "Make it two"), ("the big red car", "Uppercase"), ("hello world", "Title case"), ("Guten Morgen", "Translate this"), ("Guten Morgen", "Translate to English"), ("their going home", "Fix the spelling"),
]

E = "\U0001f600"
PLAIN = [  # order, marked, new. All of these need no model
    ("Title case", "o'brien and mcdonald at the well-known caf\xe9", "O'Brien and McDonald at the Well-Known Caf\xe9"), ("Title case", "state-of-the-art tools", "State-of-the-Art Tools"), ("Title case", "rock 'n' roll", "Rock 'n' Roll"), ("Title case", "the 3rd day", "The 3rd Day"),
    ("Title case", "go to example.com/some-page now", "Go to example.com/some-page Now"), ("Title case", "read file.txt", "Read file.txt"), ("Title case", "the usa and u.s. law", "The USA and U.S. Law"), ("Title case", "snake_case name", "snake_case Name"), ("Title case", "e\u0301clair", "E\u0301clair"),
    ("Title case", "\u043f\u0440\u0438\u0432\u0435\u0442 \u043c\u0438\u0440", "\u041f\u0440\u0438\u0432\u0435\u0442 \u041c\u0438\u0440"), ("All caps", "see example.com/Ab", "SEE example.com/Ab"), ("Sentence case", "the U.S. is big. am i. ok", "The U.S. is big. Am I. Ok"),
    ("Sort this alphabetically", "item 10\nitem 2\nitem 1", "item 1\nitem 2\nitem 10"), ("Sort this alphabetically", "- [ ] milk\n- [x] eggs\n- [ ] ash", "- [ ] ash\n- [x] eggs\n- [ ] milk"), ("Sort this alphabetically", "b\r\na", "a\r\nb"), ("Sort this alphabetically", "b\na\n", "a\nb\n"),
    ("Sort this alphabetically", "\u0141\xf3d\u017a\nlemon\nzoo", "lemon\n\u0141\xf3d\u017a\nzoo"), ("Number the lines", "1. a\n2. b", "1. a\n2. b"), ("Number the lines", "2) a\n5) b", "1. a\n2. b"), ("Number the lines", "1. a\nb", "1. 1. a\n2. b"), ("Make it a numbered list", "- [ ] a\n- [x] b", "1. [ ] a\n2. [x] b"),
    ("Reverse the lines", "a\nb\n", "b\na\n"), ("Reverse the lines", "1. a\n2. b", "1. b\n2. a"), ("Join the lines", "well-\nknown", "well-known"), ("Join the lines", "a -\nb", "a - b"), ("Remove the emojis", f"hi{E}there", "hi there"), ("Remove the emojis", f"a\n{E}\nb", "a\nb"), ("Remove the emojis", E, ""),
]


def orders():
    for want, pairs in ((False, WORDS), (True, ORDERS)):
        got = [(m, s) for m, s in pairs if rewrite.order(s, m) == want]
        for m, s in pairs: check(f"{'an order' if want else 'only words'}: {s!r} over {m[:30]!r}", rewrite.order(s, m), want)
        print(f"{'orders' if want else 'words'}: {len(got)} of {len(pairs)}")


def main():
    orders()
    for said, old, new in PLAIN:
        check(f"{said}: {old!r}", plainly.changed(said, old), new)
        if new and not said.startswith("Reverse") and "1. 1." not in new: check(f"twice is the same: {said}: {old!r}", plainly.changed(said, new), new)
    print(f"{n - len(bad)} of {n}" + ("" if not bad else "   FAILED")); sys.exit(bool(bad))


if __name__ == "__main__": main()
