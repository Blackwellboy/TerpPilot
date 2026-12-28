"""The instant timer shortcut must keep the whole date and time or defer."""
from datetime import datetime

import pytest

from terp import reflex, when


FRIDAY = datetime(2026, 12, 25, 15)


@pytest.mark.parametrize("request_text", [
    "set a Monday alarm for 7",
    "set a Sunday alarm for ten to noon",
    "set a Wed alarm for 7",
    "remind me at 9 to call Ana on New Year's Eve",
    "remind me at 9 to call Ana on my birthday",
    "remind me at 9 to call Ana on Feb 3rd instead",
    "remind me at 9 to call Ana, actually at 10",
    "remind me at seven to call Ana actually tomorrow at 9",
    "remind me at 9 to call Ana, no wait 10",
    "wake me at 12 noon tonight",
    "wake me at 12 noon this morning",
    "wake me tonight at ten to noon",
    "wake me at half past midnight pm",
    "remind me to call Ana on Tue five past noon",
    "remind me to call Ana at 12:30 noon",
])
def test_no_guess_when_a_date_or_correction_would_be_lost(request_text):
    assert reflex.match(request_text, context={"now": FRIDAY}) is None


@pytest.mark.parametrize("request_text,date,time,label", [
    ("remind me to call Ana on Sunday quarter past noon", "2026-12-27", "12:15", "to call Ana"),
    ("remind me to call Ana ten to noon", "2026-12-26", "11:50", "to call Ana"),
    ("remind me to call Ana twenty past midnight", "2026-12-26", "00:20", "to call Ana"),
    ("set an alarm for 07:00 pm", "2026-12-25", "19:00", None),
    ("set an alarm for 07:00", "2026-12-26", "07:00", None),
    ("set a work alarm for 7 am", "2026-12-26", "07:00", "work"),
    ("wake me at 12 midnight tonight", "2026-12-26", "00:00", None),
    ("remind me at 9 to pay rent by Friday", "2026-12-25", "21:00", "to pay rent by Friday"),
    ("remind me to buy a ticket for Friday at 5", "2026-12-25", "17:00", "to buy a ticket for Friday"),
    ("remind me at seven no eight to call Ana", "2026-12-25", "20:00", "to call ana"),
])
def test_keeps_day_and_time_together(request_text, date, time, label):
    step, = reflex.match(request_text, context={"now": FRIDAY})
    assert (step["do"], step["on"], step["at"], step.get("for")) == ("timer", date, time, label)


def test_alarm_lookup_must_apply_explicit_pm_before_matching_a_leading_zero():
    # The timer service treats a sure hour as final, without applying AM/PM.
    assert when.of_time(when.TIME.fullmatch("07 00 pm")) == (7, 0, "pm", False)
    assert when.of_time(when.TIME.fullmatch("07 00")) == (7, 0, "", True)
