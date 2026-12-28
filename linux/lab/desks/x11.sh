#!/usr/bin/env bash
# Starts an X11 desktop of its own that nobody sees, runs a command in it, and takes everything down again.
#   linux/lab/desks/x11.sh [openbox|xfwm4|kwin|marco|muffin|none] -- command...
# SIZE=1600x1000 is the screen, LONG=300 how many seconds the command may take. Ends with what the command ended with.
set -u
wm=openbox
if [[ $# -gt 0 && $1 != -- ]]; then wm=$1; shift; fi
[[ ${1:-} == -- ]] && shift
[[ $# -gt 0 ]] || { sed -n '2,4s/^# *//p' "$0"; exit 2; }
case $wm in
  openbox) run=(openbox --sm-disable) ;;
  xfwm4) run=(xfwm4 --compositor=off) ;;
  kwin|kwin_x11) run=(kwin_x11) ;;
  marco) run=(marco --no-composite) ;;
  muffin) run=(muffin) ;;
  none) run=() ;;
  *) echo "unknown window manager: $wm" >&2; exit 2 ;;
esac
for p in Xvfb dbus-run-session ${run[0]:-}; do command -v "$p" >/dev/null || { echo "$p is not installed" >&2; exit 3; }; done

at=$(mktemp -d "${TMPDIR:-/tmp}/terp-x11.XXXXXX"); chmod 700 "$at"; mkdir -m 700 "$at/run" "$at/home"
server=""
clean() {
  trap '' INT TERM HUP
  # Everything that was started in here carries this folder in its environment, also what D-Bus started by itself.
  local sig p
  for sig in TERM KILL; do
    local some=0
    for p in /proc/[0-9]*; do
      [[ ${p#/proc/} != "$$" && ${p#/proc/} != "$server" ]] && tr '\0' '\n' 2>/dev/null <"$p/environ" | grep -qxF "XDG_RUNTIME_DIR=$at/run" && kill -$sig "${p#/proc/}" 2>/dev/null && some=1
    done
    [[ $some == 1 && $sig == TERM ]] && sleep .3
  done
  [[ -n $server ]] && kill "$server" 2>/dev/null && wait "$server" 2>/dev/null
  rm -rf "$at"
}
trap clean EXIT
trap 'exit 130' INT
trap 'exit 143' TERM HUP

mkfifo "$at/number"
Xvfb -displayfd 3 -screen 0 "${SIZE:-1600x1000}x24" -nolisten tcp -noreset 3>"$at/number" >"$at/xvfb.log" 2>&1 &
server=$!
read -r -t 15 number <"$at/number" || { cat "$at/xvfb.log" >&2; echo "Xvfb did not start" >&2; exit 3; }

cat >"$at/inside" <<'I'
if [[ $WM_RUN != "" ]]; then
  $WM_RUN >"$HOLD/wm.log" 2>&1 &
  for _ in $(seq 150); do
    xprop -root _NET_SUPPORTING_WM_CHECK 2>/dev/null | grep -q 'window id' && break
    kill -0 $! 2>/dev/null || { cat "$HOLD/wm.log" >&4; exit 3; }
    sleep .1
  done
  sleep .3
fi
"$@" 2>&4 4>&-
I
env -u WAYLAND_DISPLAY -u XAUTHORITY -u SESSION_MANAGER DISPLAY=":$number" XDG_SESSION_TYPE=x11 XDG_RUNTIME_DIR="$at/run" XDG_CONFIG_HOME="$at/home/config" XDG_CACHE_HOME="$at/home/cache" XDG_DATA_HOME="$at/home/data" \
  HOLD="$at" WM_RUN="${run[*]}" KWIN_COMPOSE=N QT_QPA_PLATFORM=xcb GDK_BACKEND=x11 LIBGL_ALWAYS_SOFTWARE=1 \
  timeout --foreground -k 5 "${LONG:-300}" dbus-run-session -- bash "$at/inside" "$@" 4>&2 2>"$at/bus.log" &
wait $!
