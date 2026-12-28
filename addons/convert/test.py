"""Known values, written here a second time from their legal definitions, then what is said, and then the sentences that belong to somebody else."""
import random
import sys
import time
from fractions import Fraction as F
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

a, host = load(__file__)
m, units = a.module, sys.modules[a.module.__name__ + ".units"]
figures = sys.modules[a.module.__name__ + ".figures"]
U = units.UNITS


def exactly(n, key, to):
    return U[to].of(U[key].base(F(n)))


# ---- the numbers. Each one is exact by definition, so it has to be equal and not only near
for n, key, to, right in (
        (1, "in", "cm", "2.54"), (1, "mi", "m", "1609.344"), (1, "nmi", "m", "1852"), (1, "yd", "m", "0.9144"),                 # yard and pound agreement, 1959
        (1, "lb", "g", "453.59237"), (1, "oz", "g", "28.349523125"), (1, "st", "kg", "6.35029318"), (1, "ozt", "g", "31.1034768"),
        (1, "uston", "kg", "907.18474"), (1, "ukton", "kg", "1016.0469088"),
        (1, "usgal", "l", "3.785411784"), (1, "ukgal", "l", "4.54609"), (1, "uspt", "ml", "473.176473"), (1, "ukpt", "ml", "568.26125"),
        (1, "uscup", "ml", "236.5882365"), (1, "usfl", "ml", "29.5735295625"), (1, "ukfl", "ml", "28.4130625"), (1, "ustbsp", "ml", "14.78676478125"), (1, "ustsp", "ml", "4.92892159375"),
        (1, "usgal", "in3", "231"), (1, "m3", "l", "1000"), (1, "bbl", "l", "158.987294928"),
        (32, "F", "C", "0"), (212, "F", "C", "100"), (-40, "F", "C", "-40"), (0, "C", "K", "273.15"), (0, "K", "F", "-459.67"), (37, "C", "F", "98.6"),
        (1, "mph", "mps", "0.44704"), (1, "mph", "kmh", "1.609344"), (1, "kn", "kmh", "1.852"), (1, "fps", "mps", "0.3048"),
        (1, "acre", "m2", "4046.8564224"), (1, "ft2", "m2", "0.09290304"), (1, "ha", "m2", "10000"), (640, "acre", "mi2", "1"),
        (1, "gb", "mb", "1000"), (1, "gib", "mib", "1024"), (1, "tib", "B", "1099511627776"), (8, "mbits", "mbs", "1"),
        (1, "atm", "Pa", "101325"), (1, "bar", "hPa", "1000"), (1, "kWh", "MJ", "3.6"), (1, "kcal", "J", "4184"), (1, "btu", "J", "1055.05585262"), (1, "ps", "W", "735.49875"),
        (1, "week", "h", "168"), (1, "day", "s", "86400")):
    assert exactly(n, key, to) == F(right), f"{n} {key} is {float(exactly(n, key, to))} {to}, and should be {right}"
# These have no end as a decimal, so to ten figures: NIST SP 811
for n, key, to, right in ((1, "psi", "Pa", 6894.757293), (1, "hp", "W", 745.6998716), (1, "usmpg", "l100", 235.2145833), (1, "ukmpg", "l100", 282.4809363), (1, "km", "mi", 0.6213711922)):
    assert abs(float(exactly(n, key, to)) / right - 1) < 1e-9, (key, to, float(exactly(n, key, to)))

dice = random.Random(4)
for key, one in U.items():                      # there and back again is where it began, for every pair there is
    for to, other in U.items():
        if one.dim == other.dim:
            n = F(dice.randint(1, 10**6), dice.randint(1, 999))
            assert other.of(one.base(n)) == exactly(n, key, to) and exactly(exactly(n, key, to), to, key) == n, (key, to)
said = {k for meanings in units.WORDS.values() for each in meanings for k in each.values()}
assert said == set(U), f"nobody can say {set(U) - said}"
for word, meanings in units.WORDS.items():
    kinds = [U[k].dim for each in meanings for k in each.values()]
    assert len(meanings) == len({U[next(iter(each.values()))].dim for each in meanings}) or word in ("degrees", "degree"), f"{word} means two things of one kind"
    assert m.words(word) == word.split(), f"{word} is changed before it is looked up: {m.words(word)}"


# ---- the sentences
def ask(text):
    step = a.quick(text, None)
    return a.serve(step, None) if step else None


def says(text, right):
    assert (got := ask(text)) == right, f"{text!r} gave {got!r}, not {right!r}"


for text, right in {
        "How many ounces is 250 grams?": "250 grams is 8.82 ounces.",
        "convert 72 fahrenheit to celsius": "72 degrees Fahrenheit is 22.2 degrees Celsius.",
        "what is 5 foot 11 in centimetres": "5 feet 11 inches is 180.3 centimeters.",
        "350 F in Celsius": "350 degrees Fahrenheit is 176.7 degrees Celsius.",
        "350°F to °C": "350 degrees Fahrenheit is 176.7 degrees Celsius.",
        "What's -40 F in C?": "minus 40 degrees Fahrenheit is minus 40 degrees Celsius.",
        "what is 72 degrees in celsius": "72 degrees Fahrenheit is 22.2 degrees Celsius.",
        "Hey Terp, can you tell me what two and a half miles is in kilometers": None,        # another order of words: the planner has it
        "Hey Terp, what's two and a half miles in kilometers please?": "2.5 miles is 4.02 kilometers.",
        "a mile and a half in km": "1.5 miles is 2.41 kilometers.",
        "three fifty fahrenheit in celsius": "350 degrees Fahrenheit is 176.7 degrees Celsius.",
        "what's 5'11\" in cm": "5 feet 11 inches is 180.3 centimeters.",
        "5 ft 11 in in cm": "5 feet 11 inches is 180.3 centimeters.",
        "180 cm in feet": "180 centimeters is 5.91 feet, or 5 feet 10.9 inches.",
        "182.8 cm in feet and inches": "182.8 centimeters is 6 feet.",                       # and never 5 feet 12 inches
        "12 stone 6 in kg": "12 stone 6 pounds is 78.9 kilograms.",
        "how far is a 5k in miles": "5 kilometers is 3.11 miles.",
        "5,000 metres in miles": "5,000 meters is 3.11 miles.",
        "100 km/h in miles": "100 kilometers per hour is 62.1 miles per hour.",
        "how many seconds in a day": "1 day is 86,400 seconds.",
        "1000 minutes in hours": "1,000 minutes is 16.7 hours, or 16 hours 40 minutes.",
        "how many days in 2 years": "2 years is 730 days. A year is counted as 365 days.",
        "how many days in a year": "1 year is 365 days. A leap year has one more.",
        "how many days are in a month": "1 month is 30.4 days. That is for months of average length.",
        "how much is 70 kilos in stone": "70 kilograms is 11 stone 0.3 pounds.",
        "what's 0 kelvin in celsius": "0 kelvin is minus 273.15 degrees Celsius.",
        "what's 98 point 6 Fahrenheit in Celsius": "98.6 degrees Fahrenheit is 37 degrees Celsius.",
        "what's point 5 miles in feet": "0.5 mile is 2,640 feet.",
        "what's one oh one fahrenheit in celsius": "101 degrees Fahrenheit is 38.3 degrees Celsius.",
        "what's one point oh five kilos in pounds": "1.05 kilograms is 2.31 pounds.",
        "what's 60 m p h in k p h": "60 miles per hour is 96.6 kilometers per hour.",
        "what's 1/7 of a mile in feet": "1 over 7 mile is 754.3 feet.",
        "how many months in 3 years": "3 years is 36 months.",
        "35 psi in bar": "35 pounds per square inch is 2.41 bar.",
        "200 calories in kilojoules": "200 food calories is 836.8 kilojoules.",
        "20 m² in square feet": "20 square meters is 215.3 square feet.",
        "a light year in km": "1 light year is 9.46 trillion kilometers.",
        # more than one meaning, and it says which
        "8 oz in grams": "8 ounces by weight is 226.8 grams.",
        "how many ounces is 250 ml": "250 milliliters is 8.45 US fluid ounces or 8.8 imperial fluid ounces.",
        "how many ounces in a pint": "1 US pint is 16 US fluid ounces. 1 imperial pint is 20 imperial fluid ounces.",
        "how many pints in a gallon": "1 gallon is 8 pints, US and imperial alike.",
        "how many litres in a gallon": "1 US gallon is 3.79 liters. 1 imperial gallon is 4.55.",
        "What's 6 U.S. gallons in litres?": "6 US gallons is 22.7 liters.",
        "how many ml in a cup": "1 US cup is 236.6 milliliters. 1 imperial cup is 284.1. 1 metric cup is 250.",
        "a third of a cup in ml": "1/3 US cup is 78.9 milliliters. 1/3 imperial cup is 94.7. 1/3 metric cup is 83.3.",
        "how many tablespoons in an imperial cup": "1 imperial cup is 18.9 metric tablespoons.",
        "5000 kg in tons": "5,000 kilograms is 5.51 US tons, 4.92 UK tons or 5 metric tons.",
        "30 mpg in l/100km": "30 miles per US gallon is 7.84 liters per 100 kilometers. 30 miles per imperial gallon is 9.42.",
        "30 mpg uk in l/100km": "30 miles per imperial gallon is 9.42 liters per 100 kilometers.",
        "8 liters per 100 kilometers in mpg": "8 liters per 100 kilometers is 29.4 miles per US gallon or 35.3 miles per imperial gallon.",
        "how many mb in a gb": "1 gigabyte is 1,000 megabytes, or 1,024 the way Windows counts.",
        "500 MB in MiB": "500 megabytes is 476.8 mebibytes.",
        "100 Mbps in MB/s": "100 megabits per second is 12.5 megabytes per second.",
        # what cannot be, in one sentence
        "how many miles is 5 kilos": "That cannot be converted: kilograms say how heavy something is, miles how long something is.",
        "convert 200 grams to cups": "That depends on what is measured: grams say how heavy something is, cups how much space something takes.",
        "-500 f in c": "Nothing is that cold: absolute zero is minus 459.67 degrees Fahrenheit.",
        "0 mpg in l/100km": "A car that uses nothing, or less than that, has no other number for it."}.items():
    says(text, right)
    if right and right.startswith("That "):
        assert right.count(".") == 1

# ---- not its own, or not certain: nothing at all
for text in ("how many hours is 200 miles", "how many calories in 100 grams", "how many grams in a cup of flour", "how many ounces in a cup of flour", "how many ml in a cup of coffee", "how many pounds in a ton of feathers", "5 miles north in km", "how many miles is it to Boston", "how many minutes until five", "how many days in march",
             "five pounds in dollars", "£20 in euros", "convert this to a pdf", "convert 5 files to jpg", "move it 5 cm to the left", "put 5 miles in km into the cell", "type 5 miles in km", "set a timer for ten minutes",
             "skip 10 seconds", "go back 30 seconds in the video", "5 miles in", "how many ounces is 250", "inches to cm", "5 miles in a car", "ten to one", "two in one", "a second to go", "in a minute",
             "5-10 miles in km", "5, 6 miles in km", "2,5 miles in km", "1/0 miles in km", "1e9 miles in km", "5 miles 3 miles in km", "2 point 5 4 cm in inches", "one oh ten feet in cm", "1.2 point 3 miles in km", "minus minus 5 f in c", "1.2.3 miles in km", "3 inches 5 feet in cm",
             "1 Gb in megabytes", "20 degrees to kelvin", "convert 100 degrees to degrees", "remind me in 5 minutes to call mom", "zoom in to 5 feet", "9" * 40 + " miles in km", "٥ miles in km", "", "in", "how many", "to to to"):
    assert ask(text) is None, f"it took {text!r}: {ask(text)}"
for text in ("how many cm is 5 foot", "how many feet is a mile", "180 cm in feet"):
    assert a.quick(text, None).get("more"), f"{text!r} may go on, and nobody waits for it"
assert not a.quick("72 f in celsius", None).get("more")

# ---- numbers as they are said
for text, right in {"seven": 7, "twenty five": 25, "one hundred and twelve": 112, "twelve hundred": 1200, "two thousand five hundred": 2500, "a hundred": 100, "one million two hundred thousand and six": 1200006, "2.5 million": 2500000,
                    "three point one four": F("3.14"), "one oh one": 101, "two point oh five": F("2.05"), "point five": F(1, 2), "half a": F(1, 2), "half an": F(1, 2), "a quarter of a": F(1, 4), "two thirds of a": F(2, 3), "1 1/2": F(3, 2), "one and a half": F(3, 2),
                    "two and three quarters": F(11, 4), "minus four": -4, "zero": 0, "one eighty": 180, "a 9": 9, ".5": F(1, 2)}.items():
    assert figures.number(text.split()) == right, f"{text}: {figures.number(text.split())}"
for text in ("", "and", "five six", "twenty twelve", "hundred", "ten hundred hundred", "two thousand three thousand", "five thousand million", "half half", "one and", "one and one", "point", "point ten", "minus", "3/0", "1 3/2", "5 and 5", "a a", "2 a", "nineteen five"):
    assert figures.number(text.split()) is None, f"{text!r} is no number, and came out as {figures.number(text.split())}"
for n, right in (("0.125", "0.125"), ("9.996", "10"), ("99.96", "100"), ("999.96", "1,000"), ("1234.5", "1,235"), ("0.00423", "0.00423"), ("0", "0"), ("2.5", "2.5"), ("86400", "86,400"), ("999999.9", "1,000,000"),
                 ("1234567.8", "1.23 million"), ("999999999.5", "1 billion"), ("0.000001", "1 times 10 to the minus 6"), ("1e20", "1 times 10 to the 20"), ("-3.456", "minus 3.46")):
    assert figures.told(F(n)) == right, f"{n} is told as {figures.told(F(n))}"

# ---- what the planner may hand in
do = lambda what, to: a.serve(dict(do="convert", what=what, to=to), None)
assert do("5 ft 11 in", "cm") == "5 feet 11 inches is 180.3 centimeters."
assert do("2 1/2 US cups", "ml") == "2.5 US cups is 591.5 milliliters."
assert do("90 minutes", "hours and minutes") == "90 minutes is 1 hour 30 minutes."
assert do("gallon", "litres").startswith("1 US gallon is 3.79 liters")
assert do("38 mpg", "l/100km") == "38 miles per US gallon is 6.19 liters per 100 kilometers. 38 miles per imperial gallon is 7.43."


def fails(part, **step):
    try:
        got = a.serve(dict(step, do="convert"), None)
    except RuntimeError as e:
        assert part in str(e) and "mistake in it" not in str(e), e
    else:
        raise SystemExit(f"{step} should not have worked, and gave {got!r}")


fails("an amount with its unit")
fails("an amount with its unit", what=None, to="cm")
fails("not money", what="50 dollars", to="euros")
fails("not money", what="£5", to="pounds")
fails("\"5 smoots\" as an amount", what="5 smoots", to="m")
fails("\"parsnips\" as a unit", what="5 m", to="parsnips")
fails("Fahrenheit or Celsius", what="20 degrees", to="K")
fails("less than nothing", what="-5 kg", to="lb")
fails("too long", what="5 m " * 1000, to="cm")
fails("as an amount", what=["5 m", {}], to="cm")
fails("as an amount", what="nan m", to="cm")
fails("as an amount", what="1e999999999 m", to="cm")
fails("as one amount", what="5 F 3 F", to="C")


def clock(text):
    start = time.perf_counter()
    a.real.quick(text, None)
    return time.perf_counter() - start


for text in ("5 " * 80, "how many " * 17, "in " * 50, "a " * 70 + "in", "how many miles is " + "a hundred " * 14, "1 mile in " + "feet and " * 16, "5" + "'" * 150, "how many feet in 2 miles " * 6, "x" * 10**6 + " in"):
    took = min(clock(text) for _ in range(5))
    assert took < .004, f"{text[:30]!r} took {1000 * took:.1f} ms"
assert not host.asked and not host.aloud and not host.shown and not host.steps, "arithmetic needs nothing from anybody"
print("ok")
