"""An order with the reason behind it is done at once, and one that the words behind it change is not: python lab/reasons_test.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import reflex

DONE = {"Could you crank this up a bit, I love this song.": "volume up", "Turn it down a little, I can't hear myself think.": "turn it down a little", "Pause that video, my call's starting.": "pause that video", "Skip this song, it's awful.": "skip this song",
        "Quieter please, the baby's asleep.": "quieter", "Scroll down a bit, I can't see the rest.": "scroll down", "Volume to 30, it's way too loud.": "volume to 30", "Bring the volume down a bit.": "volume down"}
LEFT = ["Turn it down, it's fine.", "Mute it, my phone I mean.", "Pause it, I'm kidding.", "Turn it down, I told him.", "Turn it up, it's the lamp.", "Pause it, not yet.", "Mute it, when my phone's ringing.", "Turn it down, actually no, I love this song and leave it.",
        "Close this tab, it's boring.", "Delete that, it's awful.", "Send it, I can't think.", "Turn it down, my phone's too loud.", "Don't turn it down, I love this song.", "Write turn it down, I love this song."]


def main():
    bad = [f"{t!r}: {reflex.plain(t)!r}" for t, want in DONE.items() if reflex.plain(t) != want]
    bad += [f"{t!r} lost its end: {reflex.plain(t)!r}" for t in LEFT if reflex.reasoned(t)]
    print(*bad or ["good"], sep="\n"); return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
