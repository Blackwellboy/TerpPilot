"""Signs that are said by name while dictating, and the same words when they are meant as words.

    python lab/signs_test.py            the rules, no window, no model
"""
from here import LAB, ROOT
import sys, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import dictate, signs
bad, n = [], 0
written = lambda text: signs.bare(dictate.written(text))


def check(name, got, want=True):
    global n
    n += 1; ok = got == want
    if not ok: bad.append(name); print("FAIL ", name, "\n        got ", repr(got), "\n        want", repr(want), flush=True)


SIGNS = {          # as the listener writes it down -> as it should stand in the box
    # dashes and dots
    "We won, em dash, finally.": "We won\u2014finally.",
    "We won. Em dash. The other team left.": "We won\u2014the other team left.",
    "Read pages 10 en dash 20.": "Read pages 10\u201320.",
    "Monday en dash Friday": "Monday \u2013 Friday",
    "We won, dash, and nobody saw it.": "We won \u2013 and nobody saw it.",
    "We won dash sign nobody saw it.": "We won \u2013 nobody saw it.",
    "Call 555 dash 1234.": "Call 555-1234.",
    "Use COVID dash 19 as the title.": "Use COVID-19 as the title.",
    "It is a well hyphen known problem.": "It is a well-known problem.",
    "A state hyphen of hyphen the hyphen art lab.": "A state-of-the-art lab.",
    "I was thinking, dot, dot, dot, maybe not.": "I was thinking\u2026 maybe not.",
    "I was thinking dot dot dot": "I was thinking\u2026",
    "Well, ellipsis, I don't know.": "Well\u2026 I don't know.",
    "Run git commit double dash amend.": "Run git commit --amend.",
    # brackets
    "The plan, open parenthesis, see page 4, close parenthesis, is good.": "The plan (see page 4) is good.",
    "See the notes. Open parenthesis. They are old. Close parenthesis. Thanks.": "See the notes. (They are old.) Thanks.",
    "Go to tilde slash documents.": "Go to ~/documents.",
    "The plan open bracket draft close bracket is good.": "The plan [draft] is good.",
    "Open bracket draft close bracket. The plan.": "[draft]. The plan.",
    "Open square bracket x close square bracket": "[x]",
    "Set open curly brace x comma y close curly brace.": "Set {x, y}.",
    "Set open brace a close brace.": "Set {a}.",
    "Call main open parenthesis close parenthesis now.": "Call main() now.",
    "It has open bracket open parenthesis one close parenthesis close bracket inside.": "It has [(one)] inside.",
    "The left bracket": "The left bracket",
    "Write to us, left bracket, not today, right bracket, please.": "Write to us [not today] please.",
    "A tag open angle bracket b close angle bracket here.": "A tag <b> here.",
    "The plan, open parenthesis, the old": "The plan (the old",
    # slashes
    "He played with Axl and Slash or Duff.": "He played with Axl and Slash or Duff.", "He likes em dash heavy prose.": "He likes em dash heavy prose.",
    "Bring milk and slash or eggs.": "Bring milk and/or eggs.",
    "Bring milk and forward slash or eggs.": "Bring milk and/or eggs.",
    "We are open 24 slash 7.": "We are open 24/7.",
    "It is due 5 slash 12 slash 2026.": "It is due 5/12/2026.",
    "Each person brings his slash her own cup.": "Each person brings his/her own cup.",
    "We ran an A slash B test.": "We ran an A/B test.",
    "Look in C colon backslash users backslash public.": "Look in C:\\users\\public.",
    "The client forward slash server model.": "The client/server model.",
    "Type forward slash help.": "Type /help.",
    "Go to https colon slash slash example.com.": "Go to https://example.com.",
    # at, hash, and
    "Write to jane at sign example.com.": "Write to jane@example.com.",
    "Write to jane dot doe at sign example dot com.": "Write to jane.doe@example.com.",
    "Me at sign home.": "Me @ home.",
    "Thanks at sign jane for the help.": "Thanks @jane for the help.",
    "At sign jane can you look?": "@jane can you look?",
    "See you at sign 3 pm.": "See you @ 3 pm.",
    "It is out hashtag release.": "It is out #release.",
    "It is out, hashtag, release, hashtag happy.": "It is out #release #happy.",
    "Hashtag blessed": "#blessed",
    "It fixes number sign 45.": "It fixes #45.",
    "It fixes hash sign 45.": "It fixes #45.",
    "Smith ampersand Sons": "Smith & Sons",
    "Smith, ampersand, Sons": "Smith & Sons",
    "The R ampersand D team.": "The R&D team.",
    "The R & sign D team.": "The R&D team.",
    # percent, degree, marks behind a word
    "We saved 50 percent sign last year.": "We saved 50% last year.", "We save 5 percent sign every month.": "We save 5% every month.", "We saved 50 percent sign on the order.": "We saved 50% on the order.", "It grew 50 percent sign this year.": "It grew 50% this year.",
    "It grew 50% sign, and we are glad.": "It grew 50%, and we are glad.",
    "Between 50 percent sign and 60 percent sign.": "Between 50% and 60%.",
    "It is 20 degree sign outside.": "It is 20\u00b0 outside.",
    "It is 20 degree sign C.": "It is 20\u00b0C.",
    "Copyright sign 2026 Acme.": "\u00a9 2026 Acme.",
    "We sell Acme trademark sign lamps.": "We sell Acme\u2122 lamps.",
    "We sell Acme registered trademark symbol lamps.": "We sell Acme\u00ae lamps.",
    # star, underscore, sums
    "Prices from 10 euros asterisk": "Prices from 10 euros*",
    "Asterisk terms apply.": "*terms apply.",
    "This is asterisk very important asterisk to me.": "This is *very important* to me.",
    "The field is user underscore name.": "The field is user_name.",
    "The field is order underscore id.": "The field is order_id.",
    "Call get underscore user underscore profile first.": "Call get_user_profile first.",
    "Call double underscore init double underscore first.": "Call __init__ first.",
    "The file is report underscore sign notes.": "The file is report_notes.",
    "It is 5 plus sign 3.": "It is 5 + 3.",
    "Call plus sign 49 30 1234.": "Call +49 30 1234.",
    "It is minus sign 5 outside.": "It is -5 outside.",
    "He wrote it in C plus plus.": "He wrote it in C++.",
    "5 plus 3 equals 8.": "5 + 3 = 8.",
    "Set x equals sign 5.": "Set x = 5.",
    "If x greater than sign 5 then stop.": "If x > 5 then stop.",
    "If x less than or equal to sign 5 then stop.": "If x <= 5 then stop.",
    "If x not equal sign y then stop.": "If x != y then stop.",
    # money
    "It costs dollar sign 50.": "It costs $50.",
    "It costs dollar sign $50.": "It costs $50.",
    "It costs euro sign 20 a month.": "It costs \u20ac20 a month.",
    "It costs pound sign 20.": "It costs \u00a320.",
    "It costs 20 euro sign.": "It costs 20\u20ac.",
    "A total of dollar sign 50 is due.": "A total of $50 is due.",
    # apostrophe
    "The dog apostrophe s bone.": "The dog's bone.",
    "We don apostrophe t know.": "We don't know.",
    "The workers apostrophe rights.": "The workers' rights.",
    # emoji
    "Great job, thumbs up emoji.": "Great job \U0001f44d",
    "Great job. Thumbs up emoji. See you.": "Great job. \U0001f44d See you.",
    "See you soon smiley face emoji": "See you soon \U0001f642",
    "Fix the bug heart emoji": "Fix the bug \u2764",
    "Fire emoji fire emoji": "\U0001f525 \U0001f525",
    "Thank you folded hands emoji for the ride.": "Thank you \U0001f64f for the ride.",
    # letters, titles, names for code
    "Vitamin capital D helps.": "Vitamin D helps.",
    "Vitamin capital letter c helps.": "Vitamin C helps.",
    "I am reading, title case, the lord of the rings.": "I am reading, The Lord of the Rings.",
    "Title case a tale of two cities": "A Tale of Two Cities",
    "Then call, camel case get user name.": "Then call, getUserName.", "Camel case get user name.": "getUserName.",
    "Then call, camel case get user name and wait.": "Then call, getUserName and wait.",
    "Then call snake case get user name end case twice.": "Then call get_user_name twice.",
    "The branch, kebab case, fix login page, is ready.": "The branch, fix-login-page, is ready.",
    "Add pascal case user profile here.": "Add pascal case user profile here.",
    "Pascal case user profile.": "UserProfile.",
    "Read constant case max retry count end case.": "Read MAX_RETRY_COUNT.",
    "Say no space on hello world no space off now.": "Say helloworld now.",
    # the word itself
    "Put literal comma here.": "Put comma here.",
    "Say literal new line to them.": "Say new line to them.",
    "The words full stop end a telegram.": "The words full stop end a telegram.",
    "The phrase question mark is long.": "The phrase question mark is long.",
    "I typed literal at sign there.": "I typed at sign there.",
    "Then say literal thumbs up emoji to it.": "Then say thumbs up emoji to it.",
    "He had a literal question mark on his shirt.": "He had a literal question mark on his shirt.",
}
WORDS = """Add a dash of salt to the soup.|He tried to dash off before noon.|I had to dash, sorry.|Run, dash, jump and rest.|They run, dash, and jump.|She won the 100 metre dash.|He ran the 40 dash 3 times.|Our dog, Dash, is old.|We dash to the bus every day.
Morse is dot dot dot dash dash dash dot dot dot.|An ellipsis is three dots.|Use an em dash there.|The hyphen is missing.|He forgot the hyphen in it.|Is it hyphen separated?|A dash sign would help.|Connect the dots.
The brackets for the shelf came today.|The left bracket holds the shelf and the right bracket is loose.|Buy an open bracket for the rack.|You forgot the close bracket.|Please close brackets you open.|Use open brackets and close brackets there.|Our tax bracket went up.|He wears braces.|Brace for the storm.
They slash the price every week.|Slash the price by half.|We will slash costs in 2026.|The companies slash jobs.|He got a slash on his arm.|Hack, slash, burn.|A forward slash is not a backslash.|Use a backslash or forward slash there.|You need forward slash or backslash.
Turn left at the sign.|We met at sign language class.|He looked at sign 4 again.|Get a free cup at sign up.|She waved at sign makers.|The at sign is on the 2 key.|A neon at sign hung there.|Look at symbols first.
The hashtag was trending.|Our hashtag is too long.|Which hashtag do we use?|Do we need a hashtag for it?|An ampersand looks old.|The percent sign goes behind the number.|About 50% signed it.|Fifty percent agreed.|She has a degree in law.|It is 20 degrees outside.|The phone number sign up is broken.
Underscore the need for rest.|These reports underscore the risk.|The numbers underscore problems we have.|I want to underscore that we care.|The results underscore how hard it is.|An asterisk means more below.|See the asterisk.|He was the star of the show.|What is your star sign?|She is a star.
Less than ten people came.|He can do no less than sign the contract.|We have more than enough, greater than ever.|Plus I like it.|That is a plus sign for us.|It is a big plus.|We have 5 plus 3 more coming.|Two plus two is four.|All men are equal.|It equals the old one.|The minus side is the cost.
The pound rose today.|The euro fell and the dollar rose.|He saw dollar signs in his eyes.|A dollar sign hung over the door.|He wore a dollar sign necklace.|I lost 10 pounds.|The pound sign is on the left.|Sign here please.|It costs 50 dollars.
We own the copyright.|The trademark is ours.|The trademark sign is small.|It needs a copyright sign on it.|Keep an eye on the tab.|Press the tab key.|Open a new tab.|Put it on my tab.|The bullet train is fast.|Bite the bullet.|He dodged a bullet.
An apostrophe is missing.|It needs an apostrophe s there.|Add apostrophe s to it.|The apostrophe marks a gap.|I love this emoji.|Send me a thumbs up emoji.|Which heart emoji do you like?|A red heart emoji came back.|He gave me a thumbs up.|She has a smiley face on her bag.|Emoji are fun.|The fire emoji is overused.|This is a cool emoji.|I like emoji.|We added wave emoji support.|We need more hashtag research.|He found the closing brace himself.|It ends with a line of backslash characters.|The use of backslash to escape is old.
Paris is the capital of France.|We raise capital I think.|It is Art with a capital A.|We need venture capital by May.|Capital gains are taxed.|Put the cap on the bottle.|They cap prices in May.|A salary cap helps nobody.|Her case is open.|In any case get user names first.
The title case is made of glass.|We use title case for headings.|We filed the quiet title case against Smith.|We carry it in a snake case with holes.|He won a title case against the bank.|Only 30 percent sign up on the first day.|About 5 percent sign in at night.|40 percent sign the petition.|Only 30 percent sign the day before the deadline.|The report shows 30 percent sign the petition.|The survey found 30 percent sign their names.|He ran the 100 m dash.|She won the 60 m dash yesterday.|Snake case is easier to read.|Is it camel case or snake case?|The camel case names look odd.|We prefer snake case names here.|Snake case everywhere please.|Camel case makes long names hard.
There is no space on my disk.|There is no space between them.|No space left.|A period of time went by.|In that period we grew.|The word comma is short.|The word hashtag is new.|It was literally a new line for us.|He is a literal star.|The words were kind.|In a word, no.|The colon is part of the body.""".replace("\n", "|").split("|")


def rules():
    for heard, want in SIGNS.items():
        got = dictate.written(heard); check(heard, signs.bare(got), want); check("the same when read again: " + want, dictate.written(got), got)
    for text in WORDS: check(text, written(text), text)
    for text in WORDS: check("in the middle of other talk: " + text, written(f"So that is it. {text} Then we went home."), f"So that is it. {text} Then we went home.")
    check("half of the pairs are everyday words", len(SIGNS) + len(WORDS) >= 150 and len(WORDS) >= len(SIGNS))
    flat = " ".join(WORDS); check("all of them in one go stay as they are", written(flat), flat)
    check("a word kept as a word is still one after the next sentence", signs.bare(dictate.written(dictate.written("Put literal comma here.") + " And literal full stop there.")), "Put comma here. And full stop there.")
    check("a bracket that is closed in the next sentence", dictate.written(dictate.written("The plan open parenthesis the old one") + " Close parenthesis is good."), "The plan (the old one) is good.")
    check("every emoji is one letter, so one backspace takes it back", [name for name, x in signs.EMOJI.items() if len(x) != 1], [])
    check("every emoji can be said", [name for name, x in signs.EMOJI.items() if dictate.written(f"Well done, {name} emoji.") != f"Well done {x}"], [])
    long = " ".join(list(SIGNS) + WORDS)[:900]; took = min((lambda t: (signs.put(long), time.perf_counter() - t)[1])(time.perf_counter()) for _ in range(20)); plain = "We went to the shop and bought milk for the week. " * 18
    t = time.perf_counter(); [signs.put(plain) for _ in range(200)]; print(f"      900 letters full of signs {1000 * took:.1f} ms, without any {5 * (time.perf_counter() - t):.2f} ms"); check("fast enough to run while they speak", took < .05)


def growing():
    """The text grows word by word while they speak. A sign that stands there stays."""
    for heard, last in (("We grew 50 percent sign this year and we are glad.", "%"), ("The plan open parenthesis the old one close parenthesis is good.", "("), ("Great job thumbs up emoji and see you soon.", "\U0001f44d"), ("The dog apostrophe s bone is here.", "'s"), ("Smith ampersand Sons is open.", "&"), ("Then call get underscore user underscore profile and wait.", "_")):
        there = [last in written(" ".join(heard.split()[:i])) for i in range(1, len(heard.split()) + 1)]; check("it does not flicker: " + heard, there == sorted(there) and there[-1])


def box():
    """What goes into the box carries no mark of ours, and a formula that was said is looked at like any other."""
    from types import SimpleNamespace as Fake
    b = dictate.Box.__new__(dictate.Box); b.sort, b.fresh, b.reads, b.had, b.many, b.style, b.own, b.page, b.brain, b.window, b.row = "", True, True, {}, True, "plain", [], False, None, Fake(at=dict(window_id=1)), None
    asked, real = [], dictate.styles.outward; dictate.styles.outward = lambda me, text, *a: asked.append(text) or "WEBSERVICE" in text
    try:
        b.before = lambda n: "I grew"; check("the mark stays out of the box", b.fit(dictate.written("Put literal comma here")), " Put comma here")
        b.fresh = True; check("a sign that belongs to the word before the cursor gets no blank", b.fit("% more"), "% more")
        b.fresh, b.before = True, lambda n: ""; got = None
        try: b.fit(dictate.written('x equals sign WEBSERVICE open parenthesis a close parenthesis'))
        except dictate.NoBox as e: got = "formula" in str(e)
        check("a formula that reaches out is not typed", (got, len(asked)), (True, 1))
    finally: dictate.styles.outward = real


if __name__ == "__main__":
    rules(); growing(); box()
    print(f"{len(SIGNS)} pairs with signs, {len(WORDS)} where the words are only words"); print(f"{n - len(bad)} of {n}" + ("" if not bad else "   FAILED")); sys.exit(bool(bad))
