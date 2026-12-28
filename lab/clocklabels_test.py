"""Windows reminder dates and noon qualifiers, using only the parser and a fixed clock."""
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import reflex, when


def examples():
    for label in ("2/29", "29/2", "03/04/27", "2/29 in the evening"):
        yield f"remind me to water plants {label} at 6 pm", None
        yield f"remind me at 6 pm to water plants {label}", None
        yield f"at 6 pm remind me to water plants {label}", None
    for task in ("read chapter 3/4", "install version 2.2", "call 555-02-29", "pay 2/3 of the rent", "buy tickets for 2/29"):
        yield f"remind me at 5 pm to {task}", ("2026-12-25", "17:00", "to " + reflex.plain(task))
    for label in ("on Weds", "on Weds evening", "on the 2nd Tue of March", "on the last Tue of March",
                  "on Australia Day", "on Christmas Day 2027", "in March 2027"):
        yield f"remind me to call Ana {label} at 06:30 PM", None
        yield f"at 06:30 PM remind me to call Ana {label}", None
    for phrase in ("at 12 noon tonight", "tonight at 12 noon", "tomorrow evening at 12 noon", "at half past midnight pm"):
        yield "wake me " + phrase, None
    yield "remind me to call Ana on Sunday quarter past noon", ("2026-12-27", "12:15", "to call ana")
    yield "remind me to call Ana on February 29 half past noon", ("2028-02-29", "12:30", "to call ana")
    yield "remind me to call Ana on February 29 at 06:30 PM", ("2028-02-29", "18:30", "to call ana")
    yield "remind me to call Ana on Feb 29 at 6 pm", None
    yield "wake me at 12 midnight tonight", ("2026-12-26", "00:00", None)
    yield "remind me at 6 pm to buy tickets for New Year's Day 2027", ("2026-12-25", "18:00", "to buy tickets for new year's day 2027")
    yield "remind me to buy the second sun cream at 5", ("2026-12-25", "17:00", "to buy the second sun cream")
    yield "remind me to look at the 2027 budget at 5", ("2026-12-25", "17:00", "to look at the 2027 budget")


def check():
    now = dt.datetime(2026, 12, 25, 9).timestamp()
    errors = []
    for count, (phrase, want) in enumerate(examples(), 1):
        step = when.asked(reflex.plain(phrase), now)
        got = step and (step.get("on"), step.get("at"), step.get("for"))
        if got != want:
            errors.append((phrase, want, got))
    print(f"{count-len(errors)} of {count} clock labels")
    assert not errors, errors


def repeated_hour():
    first = dt.datetime(2027, 11, 7, 1, 30)
    second = first.replace(fold=1)
    if second.timestamp() <= first.timestamp():
        print("Local clock has no repeated hour at the fixture date")
        return
    for fold in (0, 1):
        now = first.replace(minute=40, fold=fold).timestamp()
        for day, later in (("", 1), (" on Sunday", 7), (" on Monday", 1), (" every Sunday", 7)):
            step = when.asked(reflex.plain(f"remind me{day} at 01:30 am to call"), now)
            want = first + dt.timedelta(days=later) if fold or day == " on Monday" else second
            assert when.row(step, now)["at"] == want.timestamp(), (step, now, want)
    print("8 of 8 repeated-hour checks")


if __name__ == "__main__":
    check()
    repeated_hour()
