"""Regular expressions that are made when they are first needed. The rules for writing have hundreds, and making them all took a tenth of a second whenever the program started.

    from lazy import re         in place of "import re", in a file with many or long ones. All else in it stays as it is
    warm()                      makes all that are still to be made: a dictation does that in the background while the first words are said
"""
import re as real
from types import SimpleNamespace

todo = []


class Pattern:
    """Stands in for a compiled one. After its first use the ways it was used are its own, so it costs nothing more."""
    def __init__(self, text, flags=0):
        self.text, self.rules, self.made = text, flags, None
        todo.append(self)

    def make(self):
        self.made = self.made or real.compile(self.text, self.rules)
        return self.made

    def __getattr__(self, name):                # only for what is not there yet
        if name.startswith("__") or name in ("text", "rules", "made"):
            raise AttributeError(name)
        value = getattr(self.make(), name)
        setattr(self, name, value)
        return value


def warm():
    while todo:
        try:
            todo.pop(0).make()
        except IndexError:                      # another thread took the last one
            return


re = SimpleNamespace(**{k: v for k, v in vars(real).items() if not k.startswith("__")})
re.compile = Pattern
