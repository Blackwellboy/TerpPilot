"""TerpPilot for Linux."""
from pathlib import Path

__version__ = (Path(__file__).resolve().parent.parent / "VERSION").read_text("utf-8").strip()        # the packages read the same file
