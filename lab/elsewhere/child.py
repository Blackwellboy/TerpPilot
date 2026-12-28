"""Runs a script in a Python that was told not to look around: see alone() in windows.py."""
import runpy, sys
sys.path.append(__file__.rpartition("/")[0]); import windows          # noqa: E402, F401
sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name="__main__")
