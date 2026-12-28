#!/bin/bash
# Timers while TerpPilot is closed, for real: a systemd user session, a display and dunst of their own, in a mount namespace that ends with this script. Nothing of yours is touched.
# Needs root, systemd, Xvfb, dunst.   sudo linux/lab/timers.sh [python]
# It passes with: the program rings "one", is killed, and systemd rings "two" in its place. Then the session ends, as when the PC is turned off, with "three" still to come, and
# the next session rings it although nobody started TerpPilot. Each comes once.
set -e
trap 'kill $(jobs -p) 2>/dev/null' EXIT
here=$(cd "$(dirname "$0")/.." && pwd); py=${1:-python3}
if [ -z "$TERP_INSIDE" ]; then exec env TERP_INSIDE=1 timeout 90 unshare -m "$0" "$py"; fi
mount --make-rprivate /; mount -t tmpfs tmpfs /run; mount -t tmpfs tmpfs /mnt
mkdir -p /run/systemd/system /run/user/0 /mnt/home; chmod 700 /run/user/0
export XDG_RUNTIME_DIR=/run/user/0 HOME=/mnt/home TERPPILOT_HOME=/mnt/home DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/0/bus PYTHONPATH=$here DISPLAY=:113
/usr/lib/systemd/systemd --user >/mnt/systemd 2>&1 & a=$!
Xvfb :113 -screen 0 800x400x24 -nolisten tcp >/dev/null 2>&1 & b=$!
sleep 3
dunst -print >/mnt/shown 2>/dev/null & c=$!
sleep 1
"$py" - <<'P' || true
import os, time
from terp.core import Step
from terp.services import LinuxServices
s = LinuxServices()
print("systemd takes timers:", s.timers.later.works())
s.start(lambda r: print("the program rings:", r.words, flush=True))
s.serve(Step({"do": "timer", "seconds": 2, "for": "one"}))
s.serve(Step({"do": "timer", "seconds": 8, "for": "two"}))
s.serve(Step({"do": "timer", "seconds": 16, "for": "three"}))
time.sleep(5)
os._exit(9)
P
sleep 6
echo "restart"; kill $a; wait $a 2>/dev/null || true
sleep 6                                  # "three" is due while nothing runs
/usr/lib/systemd/systemd --user >>/mnt/systemd 2>&1 & a=$!
sleep 10                                 # D-Bus starts dunst when it is asked for
grep "body:" /mnt/shown
last=$(dunstctl count displayed); echo "shown after the restart: $last"
n=$(($(grep -c "body: 'Time for" /mnt/shown) + last))
kill $b $a 2>/dev/null || true
[ "$n" = 3 ] && echo "All good." || { echo "It should have rung three times, not $n times."; exit 1; }
