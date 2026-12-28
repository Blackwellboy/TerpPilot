#!/bin/bash
# What sway.sh and labwc.sh share: a headless desktop with its own home, D-Bus and runtime folder.
set -u
desk=$1; shift
[ $# -gt 0 ] || { echo "usage: $desk.sh COMMAND..." >&2; exit 2; }
at=$(mktemp -d "/tmp/terp-$desk.XXXXXX"); chmod 700 "$at"
mkdir -m 700 "$at/run" "$at/home" "$at/config"
export XDG_RUNTIME_DIR=$at/run HOME=$at/home XDG_CONFIG_HOME=$at/config XDG_CURRENT_DESKTOP=$desk XDG_SESSION_TYPE=wayland
export WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_LIBINPUT_NO_DEVICES=1 WLR_HEADLESS_OUTPUTS=${OUTPUTS:-1} LIBGL_ALWAYS_SOFTWARE=1 NO_AT_BRIDGE=${NO_AT_BRIDGE:-0}
export TERP_LAB=$at
unset DISPLAY WAYLAND_DISPLAY SWAYSOCK I3SOCK DBUS_SESSION_BUS_ADDRESS
pid=
finish() {
    trap - EXIT INT TERM HUP
    if [ -n "$pid" ]; then
        kill -TERM -- "-$pid" 2>/dev/null
        for _ in $(seq 20); do kill -0 -- "-$pid" 2>/dev/null || break; sleep .1; done
        kill -KILL -- "-$pid" 2>/dev/null
    fi
    # what left the group, such as wl-copy or a D-Bus service, still has our folder in its environment
    for p in $(grep -lzsF "TERP_LAB=$at" /proc/[0-9]*/environ 2>/dev/null | cut -d/ -f3); do [ "$p" = $$ ] || [ "$p" = "$BASHPID" ] || kill -KILL "$p" 2>/dev/null; done
    rm -rf "$at"
}
trap finish EXIT; trap 'exit 130' INT TERM HUP

printf '#!/bin/bash\nenv > "$TERP_LAB/env.new"; mv "$TERP_LAB/env.new" "$TERP_LAB/env"\n' > "$at/ready"; chmod +x "$at/ready"
if [ "$desk" = sway ]; then
    { echo "exec $at/ready"; echo "output * bg #336699 solid_color"; echo "xwayland ${XWAYLAND:-disable}"; [ -n "${CONFIG:-}" ] && cat "$CONFIG"; } > "$at/sway.conf"
    start=(sway --config "$at/sway.conf")
else
    mkdir -p "$at/config/labwc"
    start=(labwc -s "$at/ready")
fi
setsid dbus-run-session -- "${start[@]}" > "$at/log" 2>&1 < /dev/null &
pid=$!
for _ in $(seq 100); do [ -s "$at/env" ] && break; kill -0 $pid 2>/dev/null || break; sleep .1; done
[ -s "$at/env" ] || { echo "$desk did not start:" >&2; tail -20 "$at/log" >&2; exit 3; }
for v in WAYLAND_DISPLAY SWAYSOCK DISPLAY DBUS_SESSION_BUS_ADDRESS LABWC_PID; do
    if l=$(grep -m1 "^$v=" "$at/env"); then export "$v=${l#*=}"; fi
done
"$@"
code=$?
[ -n "${LOG:-}" ] && cat "$at/log" > "$LOG"
exit $code
