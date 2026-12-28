"""What the practice windows share."""
import json
import os

COUNTRIES = ["Germany", "France", "Spain", "Italy", "Portugal"]
PRODUCTS = ["Desk lamp", "Wall clock", "Red chair", "Blue chair", "Bookshelf"]


def write(to, state):
    with open(to + ".new", "w") as f:
        json.dump(state, f, ensure_ascii=False)
    os.replace(to + ".new", to)
