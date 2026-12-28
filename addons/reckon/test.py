"""What it answers, what it leaves alone, and how long it takes. Windows' clock is a pretend one here, with Python's own rules for three places."""
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

a, host = load(__file__)
clock = a.module.clock
real = clock.ahead
clock.ahead = lambda zone, at: {"Asia/Tokyo": 9, "America/New_York": -4 if 1773039600 <= at < 1793512800 else -5, "UTC": 0, "Asia/Kolkata": 5.5}[zone] * 3600
clock.here = lambda zone, at: 3600              # Berlin in winter
clock.now = lambda: datetime(2026, 12, 25, 12, 5, tzinfo=timezone.utc).timestamp()

SAYS = {
    "What's 18 percent of 240?": "18 percent of 240 is 43.2.", "what is eighteen percent of two hundred and forty": "18 percent of 240 is 43.2.", "18% of 1,250.50": "18 percent of 1,250.5 is 225.09.",
    "20 percent off 80 dollars": "20 percent off 80 dollars is 64 dollars.", "What's 15% of $42.50?": "15 percent of 42.50 dollars is about 6.38 dollars.", "what's a 20 percent tip on $64": "A 20 percent tip on 64 dollars is 12.80 dollars, 76.80 dollars together.",
    "240 plus 18 percent": "240 plus 18 percent is 283.2.", "30 is what percent of 120": "30 is 25 percent of 120.", "What percent of 90 is 30?": "30 is about 33.33 percent of 90.", "what's half of 90": "Half of 90 is 45.",
    "What's 47 times 12?": "47 times 12 is 564.", "forty-seven times twelve": "47 times 12 is 564.", "0.1 + 0.2": "0.1 plus 0.2 is 0.3.", "what's 5 x 7": "5 times 7 is 35.", "what's 10 minus 3 minus 2": "10 minus 3 minus 2 is 5.",
    "what's 3 minus 10": "3 minus 10 is minus 7.", "10 divided by 4": "10 divided by 4 is 2.5.", "What is 10 divided by 3?": "10 divided by 3 is about 3.3333.", "what's 5 divided by 0": "Nothing can be divided by zero.",
    "two point five million times two": "2,500,000 times 2 is 5,000,000.", "one thousand two hundred plus three and a half": "1,200 plus 3.5 is 1,203.5.", "what's 5 minus minus 3": "5 minus minus 3 is 8.", "50 dollars minus 10 percent": "50 dollars minus 10 percent is 45 dollars.", "10 pounds in kilos": "10 pounds is about 4.54 kilograms.", "a stone in pounds": "1 stone is 14 pounds.", "1 divided by 3000": "1 divided by 3,000 is about 0.000333.",
    "2 percent of 12.23 dollars": "2 percent of 12.23 dollars is about 0.24 dollars.", "minus 2 cubed": "minus 2 cubed is minus 8.",
    "12 squared": "12 squared is 144.", "what's the square root of 144": "The square root of 144 is 12.",
    "square root of 2": "The square root of 2 is about 1.4142.", "2 to the power of 10": "2 to the power of 10 is 1,024.", "what's minus five plus three": "minus 5 plus 3 is minus 2.",
    "72 Fahrenheit in Celsius.": "72 degrees Fahrenheit is about 22.2 degrees Celsius.", "What's 72°F in °C?": "72 degrees Fahrenheit is about 22.2 degrees Celsius.", "minus forty celsius in fahrenheit": "minus 40 degrees Celsius is minus 40 degrees Fahrenheit.",
    "convert 5 miles to km": "5 miles is about 8.05 kilometers.", "How many ounces are in a pound?": "1 pound is 16 ounces.", "how many feet in a mile": "1 mile is 5,280 feet.", "5 foot 10 in centimeters": "5 foot 10 is 177.8 centimeters.", "what's 5'10\" in cm": "5 foot 10 is 177.8 centimeters.",
    "180 cm in feet": "180 centimeters is about 5.91 feet, or 5 feet 11.", "two gallons in litres": "2 US gallons is about 7.57 liters.", "60 mph in km/h": "60 miles per hour is about 96.56 kilometers per hour.", "100 kph in mph": "100 kilometers per hour is about 62.14 miles per hour.",
    "how many seconds are in a day": "1 day is 86,400 seconds.", "20 knots in mph": "20 knots is about 23.02 miles per hour.",
    "3 PM in Tokyo, my time": "3 PM in Tokyo is 7 AM here.", "Three pm Tokyo, my time.": "3 PM in Tokyo is 7 AM here.", "What's 3 p.m. in Tokyo my time?": "3 PM in Tokyo is 7 AM here.", "what's 3 am in Tokyo my time": "3 AM in Tokyo is 7 PM here the day before.",
    "8 pm my time in Tokyo": "8 PM here is 4 AM in Tokyo the next day.", "15:00 in Tokyo my time": "15:00 in Tokyo is 7:00 here.", "if it's 3:30 pm in New York, what time is it here": "3:30 PM in New York is 9:30 PM here.", "what's 9 am eastern time": "9 AM Eastern time is 3 PM here.",
    "What time is it in Tokyo?": "It is 9:05 PM in Tokyo.", "what time is it in India right now": "It is 5:35 PM in India."}
ALONE = ["£100 in kilos", "how many kilos are in £100", "what's minus 3 squared", "minus 2 to the power of 4", "what's 18 percent", "18 percent of", "50 percent", "set the volume to 50 percent", "what's 18 percent of the total", "2 plus 3 times 4", "100 divided by 5 times 2", "5 x 7", "10 - 4", "24/7", "what's 9/11", "one plus 12", "what's 1,50 plus 2",
         "5 miles in kilograms", "72 fahrenheit in fahrenheit", "-300 celsius in fahrenheit", "80 euros in dollars", "what time is it", "what time is my call in Tokyo", "3 pm in Tokyo", "3:30 in Tokyo my time", "25:00 in tokyo my time", "13 pm in tokyo my time",
         "what time is it in Springfield", "what time is it in Cairo", "3 pm Tokyo time in London", "set a timer for 5 minutes", "play it 3 times", "click 14", "next", "stop", "yes", "seven", "open tab 3", "half of it", "write 5 plus 3", "what's 5 plus", "9 to the power of 99",
         "remind me at 3 pm in Tokyo", "scroll down 5 times", "jump to 2:30", "what's 240 plus 18 percent of 50", "what's new in Tokyo", "volume to thirty five", "", "?", "120 percent off 50", "5 foot 14 in cm", "+1 555 0100", "what's 5 times 3 and open YouTube"]
bad = []
for said, want in SAYS.items():
    step = a.quick(said, None)
    got = step and a.serve(step, None)
    if got != want:
        bad.append(f"{said!r}: {got!r}, not {want!r}")
bad += [f"took {said!r}: {a.serve(a.quick(said, None), None)}" for said in ALONE if a.quick(said, None)]
assert not bad, "\n" + "\n".join(bad)
assert a.quick("what's 18 percent of 2", None)["more"] and "more" not in a.quick("72 fahrenheit in celsius", None), "it has to wait whether the number goes on"
assert all(a.quick(x, None).get("more") for x in ("how many centimeters in 5 foot", "how many minutes in 2 hours", "what's 9 am eastern time")), "\"10\", \"and 5 minutes\" or \"in Tokyo\" may still come"

# New York is an hour nearer in the summer
clock.now, clock.here = lambda: datetime(2026, 7, 1, 12, tzinfo=timezone.utc).timestamp(), lambda zone, at: 7200
assert a.serve(dict(do="reckon", ask="9 am in new york my time"), None) == "9 AM in New York is 3 PM here."
clock.now, clock.here = lambda: datetime(2026, 3, 8, 12, tzinfo=timezone.utc).timestamp(), lambda zone, at: 0
clock.ahead = lambda zone, at: -14400 if at >= 1772953200 else -18000        # March 8, 7:00 UTC
try:
    raise SystemExit("an hour that is skipped was told: " + a.serve(dict(do="reckon", ask="2:30 am in new york my time"), None))
except RuntimeError as e:
    assert "does not exist" in str(e)
assert a.serve(dict(do="reckon", ask="3 am in new york my time"), None) == "3 AM in New York is 7 AM here."


def silent(*_):
    raise OSError("no icu.dll")


clock.ahead, clock.dll, clock.c.WinDLL, was = real, None, silent, getattr(clock.c, "WinDLL", None)
for ask, why in ("what time is it in tokyo", "Windows does not tell me"), ("the weather", "for certain"), ("80 euros in dollars", "for certain"):
    try:
        raise SystemExit(f"{ask}: {a.serve(dict(do='reckon', ask=ask), None)}")
    except RuntimeError as e:
        assert why in str(e), e
clock.c.WinDLL = was

slow = 0
for said in [*SAYS, *ALONE, "one hundred and " * 7, "5 plus " * 17, "9" * 119, "a " * 60, "1,111" * 24]:
    took = []
    for _ in range(5):
        t = time.perf_counter()
        a.quick(said, None)
        took.append(1000 * (time.perf_counter() - t))
    slow = max(slow, min(took))
assert slow < 2, f"{slow:.2f} ms"
assert not host.asked and not host.aloud and not list(host.data.iterdir()), "it asks nothing, says nothing by itself and keeps nothing"
print(f"ok, {slow:.2f} ms at most")
