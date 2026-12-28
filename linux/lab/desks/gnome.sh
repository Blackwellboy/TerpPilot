#!/bin/bash
# Runs a command in a GNOME Shell of its own that nobody sees, with TerpPilot's extension on: lab/desks/gnome.sh python3 lab/gnome_live.py
# OUTPUTS=2 gives several screens, SIZE=1600x1000 their size, EXTENSION=off leaves the extension out, X11=on adds Xwayland, LOG=file keeps what the shell says.
# It needs no login manager: a second message bus stands in for the one of the system. Everything it starts is gone at the end.
set -u
here=$(cd "$(dirname "$0")/../.." && pwd)
uuid=terppilot@onlyterp.github.io
if [[ ${1:-} != --inside ]]; then
    [[ $# -gt 0 ]] || { echo "usage: $0 command..." >&2; exit 2; }
    home=$(mktemp -d /tmp/terp-gnome.XXXXXX) || exit 1
    export HOUSE=$home
    unset DISPLAY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS TERPPILOT_HOME
    # All of it before the bus starts: what the bus starts, such as the store of the settings, gets the bus's surroundings, not ours.
    mkdir "$home"/{run,home,data,config,cache} && chmod 700 "$home/run"
    export XDG_RUNTIME_DIR=$home/run HOME=$home/home XDG_DATA_HOME=$home/data XDG_CONFIG_HOME=$home/config XDG_CACHE_HOME=$home/cache
    export XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=GNOME LIBGL_ALWAYS_SOFTWARE=1 GTK_A11Y=atspi DBUS_SYSTEM_BUS_ADDRESS=unix:path=$home/run/system
    export http_proxy=http://127.0.0.1:9 https_proxy=http://127.0.0.1:9 no_proxy=localhost        # the shell asks the network for this and that
    setsid dbus-run-session -- "$0" --inside "$@" 2> >(grep -v '^dbus-daemon\|^$\|fd limit' >&2) &
    group=$!
    # Some of what starts there goes its own way, such as speech-dispatcher. It is known by its surroundings.
    left() { grep -lzx "HOUSE=$home" /proc/[0-9]*/environ 2>/dev/null | cut -d/ -f3 | grep -vx "$$\|$BASHPID"; }
    clean() { kill -TERM -- "-$group" 2>/dev/null; for _ in 1 2 3 4 5 6 7 8 9 10; do kill -0 -- "-$group" 2>/dev/null || break; sleep .1; done; kill -KILL -- "-$group" 2>/dev/null; kill -KILL $(left) 2>/dev/null; rm -rf "$home"; }
    trap 'clean; exit 143' INT TERM
    wait "$group"; code=$?
    clean
    exit "$code"
fi
shift
dbus-daemon --session --nofork --address="$DBUS_SYSTEM_BUS_ADDRESS" 2>/dev/null &
log=${LOG:-$HOUSE/shell.log}
version=$(gnome-shell --version | grep -o '[0-9]*' | head -1)
folder=$here/gnome-extension/$uuid
(( version < 45 )) && folder=$here/gnome-extension/old/$uuid
if [[ ${EXTENSION:-on} != off ]]; then
    mkdir -p "$XDG_DATA_HOME/gnome-shell/extensions" && cp -r "$folder" "$XDG_DATA_HOME/gnome-shell/extensions/"
    gsettings set org.gnome.shell enabled-extensions "['$uuid']"
fi
gsettings set org.gnome.shell welcome-dialog-last-shown-version 999 2>/dev/null
gsettings set org.gnome.desktop.interface toolkit-accessibility true
gsettings set org.gnome.desktop.interface enable-animations "${ANIMATIONS:-false}"
x=(); [[ ${X11:-off} == on ]] || x=(--no-x11)
screens=(); for ((i = 0; i < ${OUTPUTS:-1}; i++)); do screens+=(--virtual-monitor "${SIZE:-1600x1000}"); done
gnome-shell --headless "${screens[@]}" --wayland-display=terp-gnome "${x[@]}" >"$log" 2>&1 &
shell=$!
for ((i = 0; i < 200; i++)); do
    kill -0 $shell 2>/dev/null || { echo "gnome-shell did not start:" >&2; tail -20 "$log" >&2; exit 1; }
    [[ -S $XDG_RUNTIME_DIR/terp-gnome && ( ${EXTENSION:-on} == off || -s $XDG_RUNTIME_DIR/terppilot-shell-token ) ]] && grep -q 'GNOME Shell started' "$log" && break
    sleep .1
done
export WAYLAND_DISPLAY=terp-gnome
if [[ ${X11:-off} == on ]]; then
    export DISPLAY=$(sed -n 's/.*Using public X11 display \(:[0-9]*\).*/\1/p' "$log" | head -1)
    export XAUTHORITY=$(ls "$XDG_RUNTIME_DIR"/.mutter-Xwaylandauth.* | head -1)
fi
# It begins in the overview. The first window ends that, and so does this.
gdbus call --session -d org.gnome.Shell -o /org/gnome/Shell -m org.freedesktop.DBus.Properties.Set org.gnome.Shell OverviewActive '<false>' >/dev/null 2>&1
"$@"; code=$?
grep -E 'JS ERROR|TypeError|ReferenceError|Extension .*(error|had)' -A8 "$log" | grep -v 'screencast\|ibus' >&2
exit "$code"
