"""Numbers, dates, money and addresses: what the ears wrote in words, and how a person would have typed it. No window, no model.

    python lab/figures_test.py
"""
from here import LAB, ROOT
import os, sys, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import dictate, figures, styles, tongue
from dictate import written
bad, n = [], 0


def check(name, got, want=True):
    global n
    n += 1; ok = got == want
    if not ok: bad.append(name); print("FAIL ", name, "\n        got ", repr(got), "\n        want", repr(want), flush=True)


FIGURES = {
    # times
    "We meet at three thirty pm.": "We meet at 3:30 PM.", "Three thirty pm works for me.": "3:30 PM works for me.", "Come at three p.m. on Monday.": "Come at 3 PM on Monday.", "We close at nine p.m.": "We close at 9 PM.",
    "The train leaves at six oh five am.": "The train leaves at 6:05 AM.", "I will be there at nine thirty.": "I will be there at 9:30.", "Call me at ten fifteen and bring the file.": "Call me at 10:15 and bring the file.",
    "The shop is open from nine am to five pm.": "The shop is open from 9 AM to 5 PM.", "It runs from nine to eleven pm.": "It runs from 9 to 11 PM.", "I work nine thirty to ten pm.": "I work 9:30 to 10 PM.", "Let us say eight forty five tomorrow.": "Let us say 8:45 tomorrow.",
    "It is open until ten thirty on Friday.": "It is open until 10:30 on Friday.", "He came at twelve oh one a m today.": "He came at 12:01 AM today.", "The call is from two fifteen to three thirty.": "The call is from 2:15 to 3:30.",
    # money
    "It costs twenty five dollars and fifty cents.": "It costs $25.50.", "They paid two million euros.": "They paid €2 million.", "He owes me five dollars.": "He owes me $5.", "The rent is twelve hundred dollars.": "The rent is $1,200.",
    "It was five dollars fifty.": "It was $5.50.", "I paid a hundred dollars for it.": "I paid $100 for it.", "It is between five and ten dollars.": "It is between $5 and $10.", "We raised two and a half million dollars.": "We raised $2.5 million.",
    "He won six four, six three.": "He won six four, six three.", "Rooms one oh one, two oh four are free.": "Rooms 101, two oh four are free.", "I counted five hundred dollar bills.": "I counted 500 dollar bills.", "I have ten dollar bills.": "I have $10 bills.",
    "We expect three to four billion euros.": "We expect €3 billion to €4 billion.", "It is between five and ten million dollars.": "It is between $5 million and $10 million.", "It costs three hundred thousand to two million dollars.": "It costs $300,000 to $2 million.", "It costs five hundred to two million dollars.": "It costs 500 to 2 million dollars.",
    "It costs three hundred to four hundred thousand dollars.": "It costs three hundred to four hundred thousand dollars.", "The estimate runs from three hundred through four hundred thousand dollars.": "The estimate runs from three hundred through four hundred thousand dollars.", "Multiply three hundred by four hundred thousand.": "Multiply 300 by 400,000.", "It covers nineteen ninety through nineteen ninety five.": "It covers 1990 through 1995.", "It covers nineteen ninety to nineteen ninety five.": "It covers 1990 to 1995.", "From twenty point five to thirty point five.": "From 20.5 to 30.5.", "It ran from nineteen ninety to two thousand.": "It ran from 1990 to 2000.", "My eyesight improved from twenty forty to twenty twenty.": "My eyesight improved from twenty forty to twenty twenty.", "Our plan runs from twenty twenty four to twenty thirty.": "Our plan runs from 2024 to 2030.", "Write to support at a dash b dash c dot test.": "Write to support@a-b-c.test.", "Open https colon slash slash example dot com slash a dash b dash c.": "Open https://example.com/a-b-c.", "Pick up the car at three thirty.": "Pick up the car at 3:30.", "Remind me to check my blood pressure at nine thirty.": "Remind me to check my blood pressure at 9:30.", "We are going at three thirty.": "We are going at 3:30.", "My birth year is nineteen ninety nine.": "My birth year is 1999.", "Write to tips at C-N-N dot test.": "Write to tips@cnn.test.", "Go to W-W-W.example.com slash news.": "Go to www.example.com/news.", "The price review meeting is at three thirty.": "The price review meeting is at 3:30.", "Our busiest year was nineteen ninety nine.": "Our busiest year was 1999.", "Let us meet at three fifty.": "Let us meet at 3:50.", "The train leaves at nine fifteen.": "The train leaves at 9:15.", "She was born in nineteen ninety nine.": "She was born in 1999.", "Write to anna nineteen ninety at example dot com.": "Write to anna1990@example.com.", "Write to J-O-H-N at example dot com.": "Write to john@example.com.", "It lasts twenty-five minutes.": "It lasts 25 minutes.", "We finish on the twenty first.": "We finish on the 21st.", "Read pages ten through twenty.": "Read pages 10 through 20.", "It costs nine hundred to one thousand dollars.": "It costs $900 to $1,000.", "It costs five hundred to six thousand dollars.": "It costs $500 to $6,000.",
    "She gave me a five dollar bill.": "She gave me a $5 bill.", "The ticket is five pounds fifty.": "The ticket is £5.50.", "A stamp is seventy three cents.": "A stamp is 73 cents.", "It costs twenty bucks.": "It costs 20 bucks.", "The house costs three hundred and fifty thousand dollars.": "The house costs $350,000.",
    "Twenty five dollars is fine.": "$25 is fine.", "That is ten to fifteen dollars.": "That is $10 to $15.", "It is five dollars and five cents.": "It is $5.05.", "We need one point five million dollars.": "We need $1.5 million.",
    # percent, units
    "It grew by twenty five percent.": "It grew by 25%.", "I am a hundred percent sure.": "I am 100% sure.", "It fell five to ten percent.": "It fell 5 to 10%.", "It is three point five percent.": "It is 3.5%.",
    "I ran five kilometers.": "I ran 5 kilometers.", "It is seventy two degrees.": "It is 72 degrees.", "It is minus five degrees outside.": "It is -5 degrees outside.", "The box weighs two point five kilograms.": "The box weighs 2.5 kilograms.",
    "The desk is five foot ten.": "The desk is 5 foot 10.", "He is six feet two inches tall.": "He is 6 feet 2 inches tall.", "It holds sixteen gigabytes.": "It holds 16 gigabytes.", "We drove sixty miles per hour.": "We drove 60 miles per hour.",
    "Buy five pounds of apples.": "Buy 5 pounds of apples.", "The room is ten to twelve meters long.": "The room is 10 to 12 meters long.", "It was a ten mile run.": "It was a 10 mile run.", "Walk two and a half miles.": "Walk 2.5 miles.",
    # larger numbers, decimals, ranges, fractions
    "There were twelve hundred people.": "There were 1,200 people.", "We sold one hundred and five thousand of them.": "We sold 105,000 of them.", "It took twenty years.": "It took 20 years.", "I invited twenty-five people.": "I invited 25 people.",
    "The city has two million people.": "The city has 2 million people.", "We have a hundred and twenty chairs.": "We have 120 chairs.", "The answer is three point one four.": "The answer is 3.14.", "It scored three point five.": "It scored 3.5.",
    "It costs fifty to one hundred dollars.": "It costs $50 to $100.", "It costs five hundred to one thousand dollars.": "It costs $500 to $1,000.",
    "We need ten to fifteen chairs.": "We need 10 to 15 chairs.", "It takes between five and twenty minutes.": "It takes between 5 and 20 minutes.", "I counted ten, fifteen, twenty.": "I counted 10, 15, 20.", "The screen is sixteen by nine.": "The screen is 16 by 9.",
    "The total is one million two hundred thousand.": "The total is 1,200,000.", "Add three quarters of a cup of milk.": "Add 3/4 cup of milk.", "Use one and three quarter inches.": "Use 1 3/4 inches.", "Take two thirds cup of rice.": "Take 2/3 cup of rice.", "About one and a half million came.": "About 1.5 million came.",
    "My twenty-five-year-old car still runs.": "My 25-year-old car still runs.", "We need twenty four seven support.": "We need 24/7 support.",
    # dates, years, ordinals
    "We meet on december twenty fifth twenty twenty six.": "We meet on December 25, 2026.", "It is due the fifth of may.": "It is due the 5th of May.", "Come on June fifth.": "Come on June 5.", "He was born on the third of march nineteen eighty.": "He was born on the 3rd of March 1980.",
    "It was back in nineteen ninety nine.": "It was back in 1999.", "The twenty twenty six budget is done.": "The 2026 budget is done.", "We started in two thousand nineteen.": "We started in 2019.", "It is on May first.": "It is on May 1.", "The fair is from June third to seventh.": "The fair is from June 3 to 7.",
    "This is the twenty first century.": "This is the 21st century.", "It is her fiftieth birthday.": "It is her 50th birthday.", "I like music from the nineteen eighties.": "I like music from the 1980s.", "See you on the twenty second.": "See you on the 22nd.", "By September twelve we are done.": "By September 12 we are done.",
    "It was signed on July fourth, seventeen seventy six.": "It was signed on July 4, 1776.", "The war ended in eighteen sixty five.": "The war ended in 1865.", "Write five slash twelve slash twenty twenty six.": "Write 5/12/2026.", "On December 25 twenty twenty six we rest.": "On December 25, 2026 we rest.",
    # read out figure by figure
    "My number is five five five one two three four.": "My number is 555-1234.", "Call five five five, double five oh, one two three four.": "Call 555-550-1234.", "Dial plus four four two oh seven nine four six oh nine five eight.": "Dial +442079460958.", "The code is four seven one one.": "The code is 4711.",
    "Call one eight hundred five five five one two three four.": "Call 1-800-555-1234.", "In an emergency call nine one one.": "In an emergency call 911.", "I got a four oh four error.": "I got a 404 error.", "My pin is seven oh seven.": "My pin is 707.",
    # versions, pages, rooms
    "Take version two point one point three.": "Take version 2.1.3.", "It runs on python three dot eleven.": "It runs on python 3.11.", "The router is at one nine two dot one six eight dot one dot one.": "The router is at 192.168.1.1.", "Install version two.": "Install version 2.",
    "Read page twelve.": "Read page 12.", "See chapter three.": "See chapter 3.", "She is in room two oh five.": "She is in room 205.", "Read pages five to nine.": "Read pages 5 to 9.", "Take flight two twenty five.": "Take flight 225.",
    # addresses
    "Write to sam dot lee at example dot com.": "Write to sam.lee@example.com.", "Go to example dot com slash docs.": "Go to example.com/docs.", "My email is sam at example dot com.": "My email is sam@example.com.", "Mail sam underscore lee at my dash shop dot test.": "Mail sam_lee@my-shop.test.",
    "Send it to sam dot lee twenty at example dot com.": "Send it to sam.lee20@example.com.", "Open www dot example dot com.": "Open www.example.com.", "It is at https colon slash slash example dot com slash about dash us.": "It is at https://example.com/about-us.", "Write to sam at docs dot example dot co dot uk.": "Write to sam@docs.example.co.uk.",
    "Sam dot Lee at Example dot com": "sam.lee@example.com", "Save it as report underscore final dot pdf.": "Save it as report_final.pdf.", "Sam plus news at example dot com is mine.": "sam+news@example.com is mine.", "My address is sam one two at example dot com.": "My address is sam12@example.com.", "It is sam at sign example dot test.": "It is sam@example.test.",
}
STAYS = """He handed me fifty five-dollar bills.
We have twenty five-year plans.
We took twenty first graders along.
His glucose is at one fifty.
Set the oven at three fifty.
Start the oven at three fifty.
She weighs around one fifty.
The price this year is nineteen ninety nine.
The blood sugar reading is at one twenty this morning.
My blood pressure this morning was at one twenty.
My heart rate during class was at one twenty.
The bid came in at three fifty.
The car was going at one twenty.
The shirt was nineteen ninety nine.
It'll be two, three hundred dollars.
It'll be two, three hundred people.
Two friends came with me.
One of them was late.
Five of us went home.
Twenty five people came.
Twenty percent of us voted.
Ten to fifteen people came.
Wait a second.
Give me one more second.
It is second hand.
It may rain, and it may second the plan.
You may one day see it.
May I come in?
March on the capital, march first and rest then.
In June five people left.
In May two of us moved.
The odds are ten to one.
They came two by two.
It is a nine to five job.
I bought it at seven eleven.
We remember nine eleven.
Oh well, that is life.
Oh, one more thing.
At this point five people were out.
There is a dot on the map.
Put a dot in the middle.
Meet me at example.
The dot com bubble was wild.
It was a dot com company.
Half past six is fine.
Let us meet at half past six.
It is ten to five.
It is quarter past three.
It is twenty past four.
Come at twenty to five.
Come at three o'clock.
It is number one.
You are my number one priority.
One day we will see.
No one knows.
It is one of a kind.
I told you a hundred times.
A thousand thanks.
I feel like a million dollars.
It is one in a million.
Those are my two cents.
She has two degrees from Boston.
I stand on my own two feet.
He is six feet under.
It is a couple of miles away.
We walked two or three miles.
There are three to four hundred cars.
It costs five or six thousand dollars.
We saw two or three hundred people.
It is from ten to five.
I read Nineteen Eighty Four.
We saw Twenty One Pilots.
I like Fifty Cent.
Let us play twenty questions.
He took forty winks.
Hindsight is twenty twenty.
He has twenty twenty vision.
It costs nineteen ninety nine.
I paid three fifty for it.
At nine fifty people stood outside.
Two thirds of the people agreed.
Half a cup is enough.
The first of us left.
I came in second.
On the third try it worked.
A fifth of the house is mine.
The room two people share is small.
On page two people see a cat.
One two three, testing.
One two three four five.
I count five four three two one.
She was in her twenties.
There were hundreds of thousands of them.
I have two and you have five.
Three of the five are here.
It takes five minutes.
We have two weeks and three days.
The two of them are one.
One, two or three of you can come.
He finished first and she came third.
Look out, there is a slash in the tire.
Use a dash of salt.
I need to underscore that.
He made a dash for the door.
The three point line is new.
He is second to none.
It is a two way street.
This is a five star hotel.
High five!
Twelve hours a day, seven days a week.
The big four are here.
Look at the one on the left.
Every second counts.
The Seven Eleven is closed.
It is a first class seat.
Back to square one.
On cloud nine.
Six of one, half a dozen of the other.
It is zero sum.
I may be the one.
The one thing I want is one.
At one point five people left.
In March, nine of us flew.
We may third the motion.
We met at ten and left at two.
It happened in one second flat.
Well, one can hope.
Two heads are better than one.
We talked one on one.
It is fifty fifty.
A couple hundred and fifty more.
It is 5 percent at 3:30 p.m. on June 5th.
I have 25 dollars, 3.5 km and 1,200 people.
Write to sam@example.com or see example.com/docs and https://www.example.com/a_b?c=1.
Version 2.1.3 came on 5/12/2026 at 9:30 PM.
It costs $25.50, not €2 million.
Call 555-1234 or 1-800-555-1234.
He is 6'2\" and weighs 80 kg.
Use the net and dot it with paint.""".splitlines()
LOOKS = {        # an address on the web, and nobody's mailbox
    "Look at example dot com.": "Look at example.com.", "Meet me at example dot com.": "Meet me at example.com.", "It is available at example dot com.": "It is available at example.com.", "We met Sam at example dot com.": "We met Sam at example.com.", "Sign up at example dot com slash join.": "Sign up at example.com/join.",
    "We march five miles a day, or so they say.": "We march 5 miles a day, or so they say.",
    "Is it example dot com at example dot org?": "Is it example.com at example.org?",
    # a number of theirs beside one that stays
    "When I was twenty, two things changed.": "When I was 20, two things changed.", "Fifteen of them left, and twenty of us stayed.": "Fifteen of them left, and 20 of us stayed.", "I watched a twenty second video.": "I watched a 20 second video.", "I need twenty and one of them is here.": "I need 20 and one of them is here.",
}
CORRECTED = {
    "Three, no, four chairs.": "Four chairs.", "We need three, no, four chairs.": "We need four chairs.", "My number is 555-1234, no, 555-1235.": "My number is 555-1234, no, 555-1235.", "At nine thirty, no, ten.": "At nine thirty, no, ten.",
    "We need twenty five, no, thirty chairs.": "We need 30 chairs.", "We need twenty five chairs, no, make that thirty five chairs.": "We need 35 chairs.", "It costs twenty dollars, no, thirty dollars.": "It costs $30.", "It costs five hundred dollars, sorry, six hundred.": "It costs $600.",
    "It costs twenty dollars, no, thirty per month.": "It costs $30 per month.", "It grew twenty percent, no, thirty.": "It grew 30%.", "Let us meet at three pm, no, four.": "Let us meet at 4 PM.", "Let us meet at three thirty pm, no, four fifteen pm.": "Let us meet at 4:15 PM.", "Come at three thirty pm, I mean four pm, please.": "Come at 4 PM please.",
    "Come on June fifth, I mean June sixth, please.": "Come on June 6 please.", "Come on December twenty fifth, no, twenty sixth.": "Come on December 26.", "On June fifth, no, July sixth.": "On July 6.", "Call five five five one two three four, no, five five five one two three five.": "Call 555-1234, no, 555-1235.",
    "Take version two point one point three, no, two point one point four.": "Take version 2.1.3, no, 2.1.4.", "It is open from nine to five pm, no, nine to six pm.": "It is open from 9 to 5 PM, no, 9 to 6 PM.", "On Tuesday, no, make that Thursday at three pm.": "On Thursday at 3 PM.",
    "It weighs five kilograms, no, six kilograms.": "It weighs 6 kilograms.", "I want two, I mean three.": "I want three.", "It costs forty dollars. Scratch that. It is free.": "It is free.", "It costs twenty dollars, well, twenty people came.": "It costs $20, well, 20 people came.",
    "It costs twenty dollars, no, thirty dollars, I mean forty dollars.": "It costs $40.", "Come on December twenty fifth, no, twenty sixth, no, make that twenty seventh.": "Come on December 27th.",
    "That is, um, twenty, uh, five dollars.": "That is $25.",
}
GROWS = ["It costs twenty five dollars and fifty cents", "We meet on december twenty fifth twenty twenty six at three thirty pm", "We sold one hundred and five thousand of them", "My number is five five five one two three four", "Write to sam dot lee at example dot com",
         "It takes ten to fifteen minutes and version two point one point three is ready", "It was in nineteen ninety nine on the twenty first of june"]


def main():
    for heard, want in {**FIGURES, **LOOKS, **CORRECTED, **{x: x for x in STAYS}}.items():
        check(heard, written(heard), want); check("the same when read again: " + want, written(want), want)
    check("two in five at least are words that must stay", len(STAYS) >= .4 * (len(FIGURES) + len(LOOKS) + len(CORRECTED) + len(STAYS)))
    # a sentence that grows word by word: what stands well before its end is never touched again
    for text in GROWS:
        ws, had, worst = text.split(), "", 0
        for i in range(1, len(ws) + 1):
            now = written(" ".join(ws[:i])); same = len(os.path.commonprefix([had, now])); worst = max(worst, len(had) - same); had = now
            check(f"half a sentence reads the same again: {now}", written(now), now)
        check(f"it grows without a jump: {text}", worst <= 24, True)
        print(f"      at most {worst} letters taken back: {had}")
    # what is settled, and what comes after it
    for a, b, want in (("We meet at three thirty pm.", "No, make that four pm.", "We meet at 4 PM."), ("It costs twenty dollars.", "No, make that thirty dollars.", "It costs $30."), ("We meet on June fifth.", "It takes twenty minutes.", "We meet on June 5. It takes 20 minutes.")):
        check(f"{a} | {b}", written(written(a) + " " + b), want)
    own = dictate.word_list("Twenty One Pilots\nroom twenty five = Room Twenty-Five"); check("words of theirs stay as they wrote them", written("i saw twenty one pilots in room twenty five with twenty people.", own, lambda w: True), "i saw Twenty One Pilots in Room Twenty-Five with 20 people.")
    texts, styles.kept.texts = styles.kept.texts, {"route sixty six": "x"}; check("the name of a saved text is still found", written("I insert route sixty six and take route sixty seven."), "I insert route sixty six and take route 67."); styles.kept.texts = texts
    code, tongue.code = tongue.code, "de"; check("another language is left alone", written("twenty five dollars at three thirty pm"), "twenty five dollars at three thirty pm"); tongue.code = code
    check("values", [figures.value(x) for x in ("twelve hundred", "one hundred and five thousand", "two million three hundred thousand and six", "one thousand two thousand", "twenty fifteen", "zero")], [1200, 105000, 2300006, None, None, 0])
    long = " ".join([*FIGURES, *STAYS])[:1200]; took = min((lambda t: (written(long), time.perf_counter() - t)[1])(time.perf_counter()) for _ in range(9)); print(f"      {1000 * took:.1f} ms for {len(long)} letters full of numbers"); check("quick enough to run while they speak", took < .1)
    print(f"{n - len(bad)} of {n}" + ("" if not bad else "   FAILED")); sys.stdout.flush(); os._exit(bool(bad))


if __name__ == "__main__": main()
