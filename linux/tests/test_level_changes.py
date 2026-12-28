"""Relative level changes and corrections, without a desktop or a device."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from terp import reflex  # noqa: E402


@pytest.mark.parametrize("text,last,expected", [
    ("volume up zero", "", None),
    ("brightness down 0%", "", None),
    ("volume up ten no zero", "", None),
    ("turn my monitor volume up five", "", None),
    ("volume up to zero", "", dict(act="volume", to=0)),
    ("brightness down to 0%", "", dict(act="brightness", to=0)),
    ("volume up 10, actually change it to 20", "", dict(act="volume", to=20)),
    ("brightness up by ten, no, turn it to 20", "", dict(act="brightness", to=20)),
    ("brightness down 10, no, turn it up to 50", "", dict(act="brightness", to=50)),
    ("brightness up 5, actually turn it to 20 please", "", dict(act="brightness", to=20)),
    ("volume down ten, no, make that five", "", dict(act="quieter", by=5)),
    ("turn it to 20", "brightness up 5", dict(act="brightness", to=20)),
    ("no, turn it to 45", "turn the screen brightness down by 5", dict(act="brightness", to=45)),
    ("no, change that to 0%", "volume up 10", dict(act="volume", to=0)),
    ("turn it down to 20", "brightness up 5", dict(act="brightness", to=20)),
    ("please turn it to 20", "brightness up 5", dict(act="brightness", to=20)),
    ("no, turn it to 20 percent please", "brightness up 5", dict(act="brightness", to=20)),
    ("turn it to 35?", "brightness up 5", None),
    ("no, 20", "brightness up 5", None),
    ("no, 100", "volume up 10", None),
    ("no, 0", "brightness down 10", None),
    ("no, 20", "brightness up to 5", dict(act="brightness", to=20)),
    ("no, turn the volume to 30", "brightness up 5", dict(act="volume", to=30)),
    ("turn it to 20", "", dict(act="volume", to=20)),
])
def test_level_changes(text, last, expected):
    got = reflex.match(text, context={"last": last})
    assert got == ([dict(do="pc", **expected)] if expected else None)
