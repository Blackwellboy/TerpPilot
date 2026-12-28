"""Exercise the real Windows controls and driver without a model or personal window.

    python lab/aside.py lab/horizon_schedule_test.py
"""
from here import ROOT, LAB
import os
import sys

if not os.environ.get("TERPPILOT_LAB"):
    os.environ["TERPPILOT_LAB"] = "schedule"
sys.path[:0] = [ROOT, LAB]
from desk import Desk
from hands import Hands
from horizon_script import Script
import horizon
import pilot


MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def exercise(hands, stop=None):
    desk = Desk("schedule", "horizon_schedule.ps1")
    try:
        hwnd = next(x["window_id"] for x in hands.call("list_windows")["data"]["windows"]
                    if x["pid"] == desk.pid and x["title"] == "Schedule Practice")
        window = pilot.Window(hands, desk.pid, hwnd)
        window.read()
        values = {m: f"10:{i:02}" for i, m in enumerate(MONTHS, 1)}
        scenes = set()

        def plan(prompt):
            scenes.add(horizon.scene(window))
            rows = {row["label"]: i for i, row in window.rows.items() if row["role"] == "Edit"}
            i = len(script.prompts) - 1
            if i < len(MONTHS):
                month = MONTHS[i]
                return [dict(do="set", id=rows[month], value=values[month]), dict(do="look")]
            return [dict(do="done", expect=[dict(id=rows[m], value=values[m]) for m in MONTHS])]

        script = Script(plan)
        agent = pilot.TerpPilot(hands, script, lambda *a, **k: False)
        if stop:
            agent.gone = lambda: len(getattr(agent, "steps", ())) >= stop
        result = agent.run("Set the twelve schedule fields to 10:01 through 10:12 in order.", window, pilot.LOCAL_TURNS)
        # Read from the practice app itself, independently of accessibility.
        actual = desk.state()
        expected = {m: v if not stop or i < stop else "09:00" for i, (m, v) in enumerate(values.items())}
        wanted = "stopped" if stop else "done"
        if (actual != expected or result["status"] != wanted or len(script.prompts) != (stop or 13)
                or len(scenes) != 1):
            raise AssertionError((actual, result["status"], result["say"], len(script.prompts), len(scenes)))
        print("PASS", wanted, "writes", stop or 12, "calls", len(script.prompts), "masked scenes", len(scenes), flush=True)
    finally:
        desk.close()


if __name__ == "__main__":
    hands = Hands("schedule")
    try:
        hands.call("set_agent_cursor_enabled", enabled=False)
        exercise(hands)
        exercise(hands, 8)
    finally:
        hands.close()
