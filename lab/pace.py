"""Limits in milliseconds on a PC that is full. There anything has to wait 100 or 300 ms for its turn now and then, however quick the program is, and a test that takes the slowest of twenty meets that nearly every time.

So the limit stays as it is, and what was over it is done again at once: bad luck passes, a program that is slow is slow again. And bad luck is rare: when more than a third of them needed that, it is no luck.
What only computes needs none of this: time.thread_time() counts the time a thread really had, and stays the same on a full PC.
"""


def within(limit, case, times=20, tries=4):
    """Does it `times` times. case: does it once and gives how long that took, in the same unit as the limit. Gives (whether they all kept the limit, how long each took at its best)."""
    out, again = [], 0
    for _ in range(times):
        took = [case()]
        while took[-1] >= limit and len(took) < tries: took.append(case())
        again += len(took) > 1; out.append(min(took))
    return max(out) < limit and again <= max(1, times / 3), out
