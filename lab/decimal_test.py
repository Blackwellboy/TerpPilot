"""Arithmetic in fictional letters, with no app, account or model."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from letters import TODAY, mail
from slips import Letter, checks


def notes(text):
    draft = mail(text)
    found = checks(Letter(text, draft["to"], draft["cc"], draft["subject"], False), TODAY)
    assert all(text[s.at:s.end] == s.quote for s in found)
    return [s.note for s in found]


if __name__ == "__main__":
    cases = {
        "1.25 x 1.25 = 1.5625": None,
        "1.25 x 1.25 = 1.5626": "= 1.5625",
        "1,234.5678 x 2 = 2,469.1356": None,
        "1,234.5678 x 2 = 2,469.1357": "= 2,469.1356",
        "1.234,5678 x 2 = 2.469,1357": "= 2.469,1356",
        "1234.567 x 2 = 2469.134": None,
        "999999999999999 x 999999999999999 = 1": "= 999999999999998000000000000001",
        "1,25 × 1,25 = 1,5624": "= 1,5625",
        "12.5% of 12.5 is 1.5625": None,
        "12,5% of 12,5 is 1,5675": "= 1,5625",
        "0.0001 x 2 = 0.0003": "= 0.0002",
        "0.00125 x 0.00125 = 0.0000015625": None,
        "0.00125 x 0.00125 = 0.0000015626": "= 0.0000015625",
        "1.25 x 1.25 = 1.56": None,
        "1.25 x 1.25 = 1.57": "= 1.56",
        "3,5 × 2 = 7": None,
        "3,5 × 2 = 70": "= 7",
        "5 x 1,200 = 600": "= 6000",
        "5 x 1,200 = 6,000": None,
        "Lamp 10\nDesk 80\nBed 1,500\nTotal 159": "= 1590",
        "Lamp 10\nDesk 160\nBed 1,500\nTotal 167": "= 1670",
        "Lamp $10.00\nDesk $160.00\nBed $1,500\nTotal $167.00": "= $1670.00",
        "Lamp 10,00 €\nDesk 160,00 €\nBed 1.500 €\nTotal 167,00 €": "= 1670,00 €",
        "Lamp 10,00 €\nDesk 160,00 €\nBed 1.500 €\nTotal 1.670,00 €": None,
        "Lamp 10\nDesk 160\nBed 1,500\nTotal 172,50": "= 171,50",
        "Lamp 10\nDesk 160\nBed 1.500\nTotal 171.50": None,
        "Lamp $10.00\nDesk $80.00\nBed $1,500\nTotal $93.00": "= $1590.00",
        "Lamp 10,50\nDesk 80,25\nBed 1.500,75\nTotal 1.591,00": "= 1.591,50",
        "Lamp 10.50\nDesk 80.25\nBed 1,500.75\nTotal 1,591": None,
    }
    fails = []
    for text, expected in cases.items():
        got = notes(text)
        if got != ([] if expected is None else [expected]):
            fails.append((text, got, expected))
    print(len(cases) - len(fails), "of", len(cases))
    for row in fails:
        print("FAIL", row)
    sys.exit(bool(fails))
