#!/usr/bin/env bash
# Takes TerpPilot off this PC. It asks about each thing, and nobody there to answer is a no. Your settings, notes and history stay unless you say otherwise.
#   ./remove.sh            asks
#   ./remove.sh --yes      the program, without questions. What is yours stays, and so do system packages
#   ./remove.sh --yes --mine    also what is yours: settings, notes, history, speech models. They cannot be brought back
set -uo pipefail
here=$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd -P) || exit 1
id=org.onlyterp.TerpPilot
data=${XDG_DATA_HOME:-$HOME/.local/share} config=${XDG_CONFIG_HOME:-$HOME/.config} cache=${XDG_CACHE_HOME:-$HOME/.cache}
mine=$data/terppilot venv=${TERPPILOT_VENV:-$data/terppilot/venv} notes=$data/terppilot/installed
yes=0 all=0
for x in "$@"; do case $x in
    --yes|-y) yes=1 ;;
    --mine) all=1 ;;
    --help|-h) sed -n '2,5s/^# \{0,1\}//p' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) echo "It does not know $x. ./remove.sh --help shows what it knows" >&2; exit 1 ;;
esac; done
if [[ -t 1 && -z ${NO_COLOR:-} ]]; then green=$'\e[32m' grey=$'\e[90m' plain=$'\e[0m'; else green='' grey='' plain=''; fi
say() { printf '\n  %s%s%s\n' "$green" "$*" "$plain"; }
note() { printf '    %s%s%s\n' "$grey" "$*" "$plain"; }
clear_yes() {                                   # only a clear yes
    local said=''
    if [[ -t 0 ]]; then read -rp "    $1 [y/N] " said || true; else read -r said || true; echo "    $1 [y/N] ${said:-nobody is here to answer, so no}"; fi
    [[ $said =~ ^[[:space:]]*[yY] ]]
}
ask() { ((yes)) || clear_yes "$1"; }
discard() {
    rm "$@" || { echo 'Removal did not finish. Check the error above and run ./remove.sh again.' >&2; exit 1; }
}
[[ -n ${HOME:-} && $data == /* && $config == /* && $cache == /* ]] || { echo 'There is no home folder for this user. Nothing was removed.' >&2; exit 1; }
[[ -z ${SUDO_USER:-} || $EUID -ne 0 ]] || { echo "Run it without sudo: it is in your own user's folders." >&2; exit 1; }

# A trailing slash or /. would make -L inspect the target instead of the link.
while [[ $venv != / && ( $venv == */ || $venv == */. ) ]]; do venv=${venv%/*}; venv=${venv:-/}; done
[[ $venv != / && ! -L $venv ]] || { echo 'The Python folder is a link or the filesystem root. Nothing was removed.' >&2; exit 1; }
# A shared Python can have both pyvenv.cfg and our import path. Neither proves we made it.
if [[ $venv != "$mine/venv" && -e $venv ]]; then
    owner=$venv/.terppilot-owned
    if [[ -L $venv || ! -f $owner || -L $owner ]] || ! grep -Fxq 'Created by TerpPilot' "$owner"; then
        echo "Cannot verify that TerpPilot made $venv. Nothing was removed. Unset TERPPILOT_VENV to remove the default setup." >&2
        exit 1
    fi
fi

forget() {                                      # off GNOME's list of extensions
    local on; on=$(timeout 5 gsettings get org.gnome.shell enabled-extensions 2>/dev/null) || return 0
    [[ $on == *"'$1'"* ]] || return 0
    on=$(sed "s/'$1'//; s/, *,/,/; s/\[ *, */[/; s/, *\]/]/; s/^\[ *\]\$/@as []/" <<<"$on")
    timeout 5 gsettings set org.gnome.shell enabled-extensions "$on" 2>/dev/null || true
}

# Anything of it that still runs, by its own Python
running() { local p x; for p in /proc/[0-9]*; do [[ -O $p && $p != "/proc/$$" ]] || continue; x=''; { IFS= read -r -d '' x <"$p/cmdline"; } 2>/dev/null; [[ $x != "$venv/bin/python" ]] || return 0; done; return 1; }
if running; then
    timeout 5 "$here/terppilot" quit >/dev/null 2>&1; sleep 1
    if running; then echo 'TerpPilot is running. Quit it with its icon next to the clock, then run this again.' >&2; exit 1; fi
fi

say 'Remove TerpPilot from this PC'
if ! ask "Delete the icon in the menu, the command terppilot, and TerpPilot's own Python in $venv?"; then note 'Nothing was removed.'; exit 0; fi
for f in "$data/applications/$id.desktop" "$config/autostart/$id.desktop"; do
    if [[ -f $f && ! -L $f ]] && grep -Fxq 'X-TerpPilot=yes' "$f"; then discard -f "$f"; fi
done
icon=$data/icons/hicolor/scalable/apps/$id.svg
if [[ -f $icon && ! -L $icon ]] && diff -q "$here/terp/ui/terppilot.svg" "$icon" >/dev/null; then discard -f "$icon"; fi
link=$HOME/.local/bin/terppilot
if [[ -L $link && $(readlink "$link") == "$here/terppilot" ]]; then discard -f "$link"; fi
if [[ -f $venv/pyvenv.cfg ]]; then discard -rf -- "$venv"; fi
discard -rf "$mine/installers"
# services/timers.py makes one sign-in service per folder. A similar name alone proves nothing.
units=$config/systemd/user
for f in "$units"/terppilot-bell-*.service; do
    unit=${f##*/}
    [[ -f $f && ! -L $f && $unit =~ ^terppilot-bell-[0-9a-f]{8}\.service$ ]] || continue
    grep -Fxq '# TerpPilot made this because a timer is set, and takes it away with the last one.' "$f" &&
        grep -Eq '^ExecStart=".+" -m terp\.services\.timers arm$' "$f" || continue
    bell=${unit%.service}
    while read -r timer _; do
        [[ $timer =~ ^${bell}-[0-9]+-[0-9a-f]{4}\.timer$ ]] || continue
        service=${timer%.timer}.service
        details=$(timeout 5 systemctl --user show "$service" -p Transient -p ExecStart 2>/dev/null) || continue
        if grep -Fxq 'Transient=yes' <<<"$details" && [[ $details == *' -m terp.services.timers ring ;'* ]]; then
            timeout 10 systemctl --user stop "$timer" >/dev/null 2>&1
        fi
    done < <(timeout 5 systemctl --user list-units --all --plain --no-legend --type=timer "$bell-*" 2>/dev/null)
    # Do not use systemctl disable: a same-named link could belong to another service.
    wants=$units/default.target.wants/$unit
    if [[ -L $wants && $(readlink "$wants") == "$f" ]]; then discard -f "$wants"; fi
    discard -f "$f"
done
! command -v update-desktop-database >/dev/null || update-desktop-database -q "$data/applications" 2>/dev/null || true
note 'done'

file=$config/environment.d/60-terppilot-accessibility.conf
if [[ -f $file && ! -L $file ]] &&
    printf '%s\n' '# From TerpPilot, so that apps let their controls be read. remove.sh takes it away.' GNOME_ACCESSIBILITY=1 QT_ACCESSIBILITY=1 QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 | diff -q - "$file" >/dev/null &&
    ask "Delete $file? It made Chrome, Firefox and Qt apps let their controls be read. A screen reader of yours does not need it"; then
    discard -f "$file"; note 'done. It counts from your next sign-in'
fi

kept=() lines=()
[[ ! -f $notes ]] || mapfile -t lines <"$notes"          # all at once: the questions below read what the user types
for line in ${lines[@]+"${lines[@]}"}; do
    [[ -n $line ]] || continue
    read -ra w <<<"$line"
    case ${w[0]} in
        extension)
            to=$data/gnome-shell/extensions/${w[1]}
            if [[ ${w[1]} =~ ^[A-Za-z0-9._-]+@?[A-Za-z0-9._-]*$ && -f $to/metadata.json ]] && ask "Delete the GNOME extension ${w[1]}?"; then
                timeout 10 gnome-extensions disable "${w[1]}" 2>/dev/null; forget "${w[1]}"; discard -rf "$to"; note 'done. GNOME forgets it at the next sign-in'
            elif [[ -e $to ]]; then kept+=("$line"); fi ;;
        gsettings)
            if ((yes)); then note 'Accessibility stays switched on, because a screen reader may need it. To switch it off: gsettings set org.gnome.desktop.interface toolkit-accessibility false'; kept+=("$line")
            elif clear_yes 'Switch accessibility off again, as it was before? Say no if anybody uses a screen reader here'; then timeout 5 gsettings set org.gnome.desktop.interface toolkit-accessibility false; note 'done'
            else kept+=("$line"); fi ;;
        uinput)
            file=/etc/udev/rules.d/60-terppilot-uinput.rules
            if [[ -e $file ]]; then
                note "The rule that lets your programs make a keyboard is still there. This takes it away: sudo rm $file /etc/modules-load.d/terppilot-uinput.conf && sudo udevadm control --reload"
                if ((!yes)) && command -v sudo >/dev/null && clear_yes "Do that now, with sudo?"; then sudo rm -f "$file" /etc/modules-load.d/terppilot-uinput.conf && sudo udevadm control --reload && note 'done. It counts after a restart'; fi
                [[ ! -e $file ]] || kept+=("$line")
            fi ;;
        packages)
            note "These system packages came with it, and other programs may use them by now, so they stay: ${w[*]:2}"; kept+=("$line") ;;
        *) kept+=("$line") ;;
    esac
done
if [[ -f $notes ]]; then if ((${#kept[@]})); then printf '%s\n' "${kept[@]}" >"$notes" || exit 1; else discard -f "$notes"; fi; fi

# What is yours
yours=(); for d in "$mine" "$config/terppilot" "$cache/terppilot"; do [[ ! -d $d || -L $d ]] || yours+=("$d"); done
if ((${#yours[@]})); then
    note "Your settings, notes, history and speech models are in: ${yours[*]}"
    if ((yes && all)) || { ((!yes)) && clear_yes 'Delete all of that too? It cannot be brought back'; }; then discard -rf -- "${yours[@]}"; note 'done'
    else note 'They stay.'; fi
fi
say 'TerpPilot is off this PC'
note "Its files are still in $here. Delete that folder if you do not need it any more."
note 'Claude Code, Codex and models of your own are programs by themselves, and stay.'
echo
