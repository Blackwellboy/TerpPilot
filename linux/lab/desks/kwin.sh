#!/usr/bin/env bash
# Runs a command in a KDE Plasma window manager of its own: KWin on a screen that exists only in memory, with its own D-Bus, settings and
# files. Nothing of the real desktop is touched, and everything that was started is gone afterwards.
#
#   linux/lab/desks/kwin.sh [-w 1280] [-h 800] [-s scale] [-n screens] [-t seconds] [-k] command [arguments...]
#
#   -k   keep the restrictions of a real session: a program needs its desktop file for pictures and for real keys. Without it anything may.
# The command finds WAYLAND_DISPLAY, DISPLAY (Xwayland), DBUS_SESSION_BUS_ADDRESS and TERPPILOT_HOME set. The exit code is the command's own.
set -u

if [ "${1:-}" = --inside ]; then            # second half: runs in the new D-Bus session, with KWIN_BIN and the rest from below
    shift
    env -u KDE_FULL_SESSION -u KDE_SESSION_VERSION "$KWIN_BIN" --virtual --width "$W" --height "$H" --scale "$SCALE" --output-count "$SCREENS" --xwayland --no-lockscreen \
        --socket "$SOCK" --exit-with-session "$XDG_RUNTIME_DIR/hold" >"$LOG" 2>&1 &
    KWIN=$!                                 # without the rest of Plasma, KWin 6 falls over when it is told that this is a whole KDE session
    for _ in $(seq 150); do
        [ -s "$XDG_RUNTIME_DIR/env" ] && break
        kill -0 $KWIN 2>/dev/null || break
        sleep .1
    done
    if ! [ -s "$XDG_RUNTIME_DIR/env" ]; then echo "KWin did not start:" >&2; tail -20 "$LOG" >&2; exit 97; fi
    . "$XDG_RUNTIME_DIR/env"
    export WAYLAND_DISPLAY DISPLAY XAUTHORITY XDG_SESSION_TYPE=wayland KWIN_PID=$KWIN
    dbus-update-activation-environment WAYLAND_DISPLAY DISPLAY XAUTHORITY XDG_SESSION_TYPE XDG_CURRENT_DESKTOP 2>/dev/null
    timeout --kill-after=5 "$LIMIT" "$@"
    code=$?
    kill $KWIN 2>/dev/null
    wait $KWIN 2>/dev/null
    exit $code
fi

W=1280 H=800 SCALE=1 SCREENS=1 LIMIT=110 STRICT=
while getopts "w:h:s:n:t:k" o; do
    case $o in w) W=$OPTARG ;; h) H=$OPTARG ;; s) SCALE=$OPTARG ;; n) SCREENS=$OPTARG ;; t) LIMIT=$OPTARG ;; k) STRICT=1 ;; *) exit 2 ;; esac
done
shift $((OPTIND - 1))
[ $# -gt 0 ] || { sed -n '2,9p' "$0"; exit 2; }
KWIN_BIN=$(command -v kwin_wayland) || { echo "kwin_wayland is missing: apt-get install kwin-wayland" >&2; exit 98; }

AT=$(mktemp -d /tmp/terp-kwin.XXXXXX)
chmod 700 "$AT"
clean() {
    trap - EXIT INT TERM
    # whoever still carries this run's folder in its environment was started by it
    for sig in TERM KILL; do
        left=$(grep -lzsF "XDG_RUNTIME_DIR=$AT/run" /proc/[0-9]*/environ 2>/dev/null | cut -d/ -f3 | grep -vx "$$")
        [ -n "$left" ] || break
        kill -$sig $left 2>/dev/null
        sleep .3
    done
    rm -rf "$AT"
}
trap clean EXIT
trap 'exit 130' INT TERM

mkdir -m 700 "$AT/run" "$AT/home"
[ -d /tmp/.X11-unix ] || mkdir -m 1777 /tmp/.X11-unix 2>/dev/null         # Xwayland wants it, and a container may lack it
# in a container the program may not have the rights its file asks for, and does not start at all. A copy asks for none
"$KWIN_BIN" --version >/dev/null 2>&1 || { cp "$KWIN_BIN" "$AT/kwin_wayland" && KWIN_BIN=$AT/kwin_wayland; }

ls /etc/xdg/menus/*applications.menu >/dev/null 2>&1 || {                 # without Plasma there is none, and KWin then finds no desktop files
    mkdir -p "$AT/home/.config/menus"
    echo '<!DOCTYPE Menu PUBLIC "-//freedesktop//DTD Menu 1.0//EN" "http://www.freedesktop.org/standards/menu-spec/menu-1.0.dtd"><Menu><Name>Applications</Name><DefaultAppDirs/><DefaultDirectoryDirs/><Include><All/></Include></Menu>' >"$AT/home/.config/menus/applications.menu"
}
cat >"$AT/run/hold" <<'IN'
#!/bin/sh
# KWin starts this inside, so it knows the names of the displays
printf 'WAYLAND_DISPLAY=%s\nDISPLAY=%s\nXAUTHORITY=%s\n' "$WAYLAND_DISPLAY" "$DISPLAY" "$XAUTHORITY" >"$XDG_RUNTIME_DIR/env.new"
mv "$XDG_RUNTIME_DIR/env.new" "$XDG_RUNTIME_DIR/env"
exec sleep 100000
IN
chmod 700 "$AT/run/hold"

export W H SCALE SCREENS LIMIT KWIN_BIN SOCK=terp-kwin LOG="$AT/kwin.log"
[ -n "${KWIN_LOG:-}" ] && LOG=$KWIN_LOG
[ -n "$STRICT" ] || export KWIN_SCREENSHOT_NO_PERMISSION_CHECKS=1 KWIN_WAYLAND_NO_PERMISSION_CHECKS=1
export XDG_RUNTIME_DIR="$AT/run" HOME="$AT/home" TERPPILOT_HOME="$AT/home/terp" XDG_CURRENT_DESKTOP=KDE XDG_SESSION_DESKTOP=KDE KDE_FULL_SESSION=true KDE_SESSION_VERSION=$(case "$("$KWIN_BIN" --version 2>/dev/null)" in *" 5."*) echo 5 ;; *) echo 6 ;; esac)
export LIBGL_ALWAYS_SOFTWARE=1 XWAYLAND_NO_GLAMOR=1 QT_FORCE_STDERR_LOGGING=1 QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 NO_AT_BRIDGE=0 LANG=C.UTF-8 LC_ALL=C.UTF-8
unset WAYLAND_DISPLAY DISPLAY XDG_CONFIG_HOME XDG_DATA_HOME XDG_CACHE_HOME XDG_STATE_HOME DBUS_SESSION_BUS_ADDRESS AT_SPI_BUS_ADDRESS SWAYSOCK HYPRLAND_INSTANCE_SIGNATURE
[ -n "${XDG_DATA_DIRS:-}" ] || export XDG_DATA_DIRS=/usr/local/share:/usr/share
setsid --wait dbus-run-session -- "$BASH" "$(readlink -f "$0")" --inside "$@"
exit $?
