#!/usr/bin/env bash
# Sets TerpPilot up for the person who runs it. Running it again repairs or changes a setup, and goes on where a cut-off one stopped.
#
#   ./install.sh                                              asks what you want
#   ./install.sh --brain none --voice none                    short commands only, by typing
#   ./install.sh --brain claude --yes                         your Claude plan, no questions
#   ./install.sh --brain chatgpt --voice none                 use Codex, keep typing
#   ./install.sh --brain local --yes                          nothing leaves this PC. Finds Ollama, LM Studio, llama.cpp or vLLM by itself
#   ./install.sh --brain local --address http://127.0.0.1:8080/v1 --model MODEL --yes
#   ./install.sh --brain api --address https://openrouter.ai/api/v1 --key OPENROUTER_API_KEY --model vendor/model --yes
#
#   --brain WHAT    claude, chatgpt, api, local or none (short commands only). On a rerun the default is to keep your choice.
#   --voice WHAT    local (speech becomes text on this PC) or none (typing)
#   --model NAME    choose --brain explicitly when specifying a model, address, key or maker
#   --key NAME      the NAME of the environment variable that holds your key, never the key itself
#   --maker WHAT    openai or anthropic: whose way of talking the address understands
#   --yes           no questions: also installs the missing system packages, for which sudo may want your password
#                   First setup defaults to Claude Code, then Codex, then none. A saved choice of none keeps planning off.
#   --keep          leaves your settings as they are
#   --autostart     starts TerpPilot when you sign in
#   --uinput        lets your user make a keyboard and a mouse of its own. Only for desktops where nothing else works. It says what that means and asks
#   --dry-run       says what it would do, and changes nothing
#   --list          only prints the names of all system packages that it may ask for on this distribution
#   --no-system     leaves the system packages to you
set -uo pipefail
umask 077

here=$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd -P) || exit 1
sys=${TERPPILOT_SYSROOT:-}                      # for the tests: another place to look for /etc/os-release and the like
id=org.onlyterp.TerpPilot
data=${XDG_DATA_HOME:-$HOME/.local/share}
config=${XDG_CONFIG_HOME:-$HOME/.config}
mine=$data/terppilot
venv=${TERPPILOT_VENV:-$mine/venv}
notes=$mine/installed                           # what was changed outside of our own folders, so that remove.sh can take it back
brain='' voice='' model='' address='' key='' maker='' yes=0 keep=0 auto=0 uinput=0 dry=0 list=0 system=1

if [[ -t 1 && -z ${NO_COLOR:-} ]]; then green=$'\e[32m' grey=$'\e[90m' amber=$'\e[33m' plain=$'\e[0m'; else green='' grey='' amber='' plain=''; fi
say() { printf '\n  %s%s%s\n' "$green" "$*" "$plain"; }
note() { printf '    %s%s%s\n' "$grey" "$*" "$plain"; }
warn() { printf '    %s%s%s\n' "$amber" "$*" "$plain"; }
stop() { printf '\n  %s%s%s\n\n' "$amber" "$*" "$plain" >&2; exit 1; }
ask() {                                         # nobody there is a no
    local said
    if ((yes)); then return 0; fi
    if ((dry)); then note "It would ask: $1"; return 0; fi
    if [[ -t 0 ]]; then read -rp "    $1 [Y/n] " said || return 1
    elif read -r said; then echo "    $1 [Y/n] $said"
    else echo "    $1 [Y/n] nobody is here to answer, so no"; return 1; fi
    [[ ! $said =~ ^[[:space:]]*[nN] ]]
}
careful() {                                     # for what --yes does not cover by itself: only a clear yes
    local said=''
    if ((dry)); then note "It would ask: $1"; return 1; fi
    if [[ -t 0 ]]; then read -rp "    $1 [y/N] " said; else read -r said || true; echo "    $1 [y/N] ${said:-nobody is here to answer, so no}"; fi
    [[ $said =~ ^[[:space:]]*[yY] ]]
}
choose() {                                      # choose DEFAULT WORD... with "WORD|what it means". The answer is in $answer
    local default=$1 i=0 said x; shift
    for x in "$@"; do i=$((i + 1)); printf '    %s  %-8s %s\n' "$i" "${x%%|*}" "${x#*|}"; done
    if ((yes || dry)); then answer=$default; note "Taken: $default"; return; fi
    while :; do
        if [[ -t 0 ]]; then read -rp "    Which one? [$default] " said || stop 'Nobody is here to answer. Say it beforehand, for example: ./install.sh --brain local --yes'
        else read -r said || stop 'Nobody is here to answer. Say it beforehand, for example: ./install.sh --brain local --yes'; echo "    Which one? [$default] $said"; fi
        said=${said//[[:space:]]/}; if [[ -z $said ]]; then answer=$default; return; fi
        i=0; for x in "$@"; do i=$((i + 1)); if [[ $said == "$i" || ${said,,} == "${x%%|*}" ]]; then answer=${x%%|*}; return; fi; done
        note "Say a number from 1 to $#"
    done
}
do_it() { if ((dry)); then note "It would run: $*"; else "$@"; fi; }
have() { command -v "$1" >/dev/null 2>&1; }
remember() { ((dry)) || mkdir -p "$mine"; ((dry)) || grep -qxF -- "$1" "$notes" 2>/dev/null || printf '%s\n' "$1" >>"$notes"; }
why() {                                         # what usually stands behind a failed download
    case $1 in
        *'No space left'*|*ENOSPC*) echo 'The disk is full. Make room and run this again.' ;;
        *ProxyError*|*'Tunnel connection failed'*) echo 'The proxy of your network said no. Set HTTPS_PROXY to its address and run this again.' ;;
        *CERTIFICATE_VERIFY*|*SSLError*) echo 'Something on the way opens the encrypted connection, often a company network. Try another network, or ask whoever manages this PC.' ;;
        *'HASHES'*|*'hashes'*) echo 'What arrived is not what was published. Run this again, and if it stays like this, please tell us: https://github.com/OnlyTerp/TerpPilot/issues' ;;
        *NewConnectionError*|*'Name or service not known'*|*'timed out'*|*'Temporary failure'*|*ConnectionReset*) echo 'The download did not get through. Check the internet connection and run this again: what is here already stays.' ;;
        *'No matching distribution'*|*'from versions: none'*) echo "pip found no compatible speech package for $("$py" -V) on $(uname -m). Check the Python version and Linux libraries in linux/README.md." ;;
        *) echo 'The lines above say why. Run this again once that is solved: what is here already stays.' ;;
    esac
}

need() { [[ $# -ge 2 && -n $2 ]] || stop "$1 needs a word after it. ./install.sh --help shows them all"; }
brain_option=''
while (($#)); do
    case ${1%%=*} in --model|--address|--key|--maker) brain_option=${1%%=*} ;; esac
    case $1 in
        --brain|--voice|--model|--address|--key|--maker) need "$@"; printf -v "${1#--}" '%s' "$2"; shift ;;
        --brain=*|--voice=*|--model=*|--address=*|--key=*|--maker=*) x=${1%%=*}; printf -v "${x#--}" '%s' "${1#*=}" ;;
        --yes|-y) yes=1 ;;
        --keep) keep=1 ;;
        --autostart) auto=1 ;;
        --uinput) uinput=1 ;;
        --dry-run) dry=1 ;;
        --list) list=1 ;;
        --no-system) system=0 ;;
        --help|-h) sed -n '2,/^set /{/^set /d;s/^# \{0,1\}//;p}' "${BASH_SOURCE[0]}"; exit 0 ;;
        *) stop "It does not know $1. ./install.sh --help shows what it knows" ;;
    esac
    shift
done
in_list() { local x=$1 y; shift; for y in "$@"; do [[ $x == "$y" ]] && return 0; done; return 1; }
in_list "$brain" '' claude chatgpt api local none || stop "--brain is claude, chatgpt, api, local or none, not $brain"
in_list "$voice" '' local none || stop "--voice is local or none, not $voice. ChatGPT's live voice is only in the Windows version so far"
in_list "$maker" '' openai anthropic || stop '--maker is openai or anthropic'
[[ -z $key || $key =~ ^[A-Za-z_][A-Za-z0-9_]*$ && ! $key =~ ^(sk|pk|gsk|hf)_?[A-Za-z0-9_]{16,}$ ]] || stop '--key wants the name of an environment variable, such as OPENROUTER_API_KEY. Never put the key itself there'
[[ -z $brain_option || -n $brain ]] || stop "$brain_option needs an explicit --brain choice. Use --brain local for Ollama, --brain api for a service with a key, or --brain chatgpt or claude for a plan."

# ---- which Linux ----
[[ $(uname -s) == Linux ]] || stop 'This is TerpPilot for Linux. For a Mac see mac/README.md, for Windows README.md.'
field() { sed -n "s/^$1=//p" "$sys/etc/os-release" 2>/dev/null | head -n1 | tr -d '"'"'"; }
name=$(field PRETTY_NAME) like=" $(field ID) $(field ID_LIKE) "
manager='' kind=usual
case $like in
    *' nixos '*) manager=nix ;;
    *' debian '*|*' ubuntu '*) manager=apt ;;
    *' fedora '*|*' rhel '*|*' centos '*) manager=dnf ;;
    *' arch '*|*' archlinux '*) manager=pacman ;;
    *suse*) manager=zypper ;;
    *' alpine '*|*' postmarketos '*) manager=apk ;;
    *) for x in apt-get dnf pacman zypper apk; do if have "$x"; then manager=${x%-get}; break; fi; done ;;
esac
if [[ -e $sys/run/ostree-booted ]]; then kind=ostree
elif have transactional-update && [[ $manager == zypper ]]; then kind=transactional
elif [[ $like == *' steamos '* ]] || have steamos-readonly; then kind=steamos; fi

case $manager in apt) column=5 ;; dnf) column=6 ;; pacman) column=7 ;; zypper) column=8 ;; apk) column=9 ;; *) column=0 ;; esac
trim() { local s=$1; s=${s#"${s%%[![:space:]]*}"}; printf '%s' "${s%"${s##*[![:space:]]}"}"; }
rows=(); while IFS= read -r x; do [[ $x == '#'* || -z $x ]] || rows+=("$x"); done <"$here/packages.txt"
names() { ((column)) || return 0; local x; local -a part; IFS='|' read -ra part <<<"$1"; x=$(trim "${part[column - 1]:-}"); [[ $x == - ]] || printf '%s' "$x"; }
if ((list)); then
    ((column)) || stop "There is no list for ${name:-this Linux}."
    for x in "${rows[@]}"; do names "$x"; echo; done | tr ' ' '\n' | sed '/^$/d' | sort -u
    exit 0
fi

printf '\n  %sTerpPilot %s%s  Talk to your PC. It does the rest.\n' "$green" "$(cat "$here/VERSION")" "$plain"
((dry)) && note 'Only a dry run: nothing is changed.'
[[ -z ${SUDO_USER:-} || $EUID -ne 0 ]] || stop "Run it without sudo. It belongs into your own user's folders, and it asks before it needs more."
[[ $EUID -ne 0 ]] || warn 'This is the root user. TerpPilot belongs to the user who sits in front of the desktop: everything it opens would have all rights.'
[[ -n $HOME && -d $HOME ]] || stop 'There is no home folder for this user.'
# Some ZIP extractors drop Unix modes. Linking a non-executable launcher would leave a broken command.
if ((!dry)) && [[ ! -f $here/terppilot || ! -x $here/terppilot ]]; then
    stop 'Cannot run the terppilot launcher. If you used a ZIP, extract it with unzip on Linux in a folder that allows programs to run, then run ./install.sh again.'
fi
# A trailing slash or /. would make -L inspect the target instead of the link.
while [[ $venv != / && ( $venv == */ || $venv == */. ) ]]; do venv=${venv%/*}; venv=${venv:-/}; done
[[ $venv != / && ! -L $venv ]] || stop 'The Python folder is a link or the filesystem root. Choose a separate folder with TERPPILOT_VENV.'
note "${name:-An unknown Linux}, ${XDG_CURRENT_DESKTOP:-no desktop in sight}, ${XDG_SESSION_TYPE:-no session type}"

# ---- which desktop ----
desk=${XDG_CURRENT_DESKTOP:-} desk=${desk,,} wants=' all '
if [[ -n ${WAYLAND_DISPLAY:-} || ${XDG_SESSION_TYPE:-} == wayland ]]; then
    wants+='wayland '
    case $desk in *gnome*) wants+='gnome ' ;; *kde*) wants+='kde ' ;; *) wants+='wlroots ' ;; esac
elif [[ -n ${DISPLAY:-} ]]; then wants+='x11 '
else
    warn 'No desktop is running here. TerpPilot has to run in your own graphical session: not over SSH, not in a container.'
    note 'Setting it up works all the same, for X11 and for Wayland.'
    wants+='x11 wayland '
fi

if [[ $manager == nix ]]; then
    say 'NixOS'
    note 'Packages come from your configuration there, and a script should not go around it. shell.nix next to this file has all of them. From this folder:'
    echo; echo "      nix-shell $(printf %q "$here/shell.nix") --run $(printf %q "$(printf %q "$here/terppilot")")"; echo
    note 'For the controls in your windows, put this into configuration.nix: services.gnome.at-spi2-core.enable = true;'
    note 'This way is written down from the NixOS documentation and was not tried yet. Tell us how it went: https://github.com/OnlyTerp/TerpPilot/issues'
    exit 0
fi

# ---- a Python that can see the distribution's packages ----
py=''
find_python() {                                 # the distribution's own: another one, from pyenv or conda, does not see its packages. $1: what it must be able to import
    local p seen=' '
    for p in "$sys"/usr/bin/python3 "$sys"/usr/bin/python3.1[0-9]; do
        [[ -x $p ]] || continue
        p=$(readlink -f "$p"); [[ $seen == *" $p "* ]] && continue; seen+="$p "
        if timeout 20 "$p" -I -c "import sys; assert sys.version_info >= (3, 10); $1" 2>/dev/null; then py=$p; return 0; fi
    done
    return 1
}
find_python 'import gi' || find_python pass || true
there() {                                       # is what a row brings here already?
    local x kind=${1%%:*} what=${1#*:}
    if [[ $1 == py:cairo ]]; then
        # Importing Pycairo alone doesn't let GTK pass a drawing context to Python.
        [[ -n $py ]] && timeout 20 "$py" -I -c "import cairo, gi; gi.require_foreign('cairo', 'Context')" 2>/dev/null
        return
    fi
    case $kind in
        cmd) for x in ${what//,/ }; do have "$x" && return 0; done; return 1 ;;
        py) [[ -n $py ]] && timeout 20 "$py" -I -c "import ${what//,/, }" 2>/dev/null ;;
        gi) [[ -n $py ]] && timeout 20 "$py" -I -c "import gi; gi.require_version('${what%-*}', '${what##*-}')" 2>/dev/null ;;
    esac
}

# ---- what to run on. First, so that all questions come before the long wait ----
have_cli() {
    # Same places as terp/brains/program.py:find, before Python is necessarily available.
    local found dir
    found=$(type -P "$1")
    [[ -f $found && -x $found ]] && return 0
    for dir in "$HOME"/{.local/bin,.claude/local,.npm-global/bin,.bun/bin,.volta/bin,.local/share/pnpm,bin} \
               "$sys"/{usr/local/bin,usr/bin,bin,snap/bin,home/linuxbrew/.linuxbrew/bin} "$HOME"/.nvm/versions/node/v*/bin; do
        [[ -f $dir/$1 && -x $dir/$1 ]] && return 0
    done
    return 1
}
settings() { "$venv/bin/python" -I -m terp.doctor "$@"; }
if ((!keep)); then
    if [[ -z $brain ]]; then
        say 'What should do the thinking?'
        note 'Short commands need nothing. For whole jobs, the text of the window in front goes to what you choose.'
        saved=$config/terppilot/settings.json
        [[ -z ${TERPPILOT_HOME:-} ]] || saved=$TERPPILOT_HOME/config/settings.json
        if [[ -e $saved || -L $saved ]]; then
            default=unchanged                    # a saved server, for example, is not one of the menu words
        else
            default=none; have_cli codex && default=chatgpt; have_cli claude && default=claude
        fi
        if [[ $default == unchanged && -n $voice ]]; then
            note 'Leaving the brain setting unchanged. Use --brain none for short commands only.'
        else
            choose "$default" 'claude|your Claude plan, through Claude Code' 'chatgpt|your ChatGPT plan, through Codex' 'local|a model on this PC or in your network: Ollama, LM Studio, llama.cpp, vLLM' \
                'api|a service with a key, paid per use' 'none|nothing: only short commands, such as "open Firefox" and "click Save"'
            [[ $answer == unchanged ]] || brain=$answer
        fi
    fi
    if [[ $brain == none ]]; then
        note 'Short commands only. Installing a CLI later leaves planning off. To enable it, choose a model in Settings under Brain.'
        note 'To keep typing, run ./install.sh --brain claude --voice none or ./install.sh --brain chatgpt --voice none.'
    fi
    if [[ -z $voice ]]; then
        say 'How do you want to talk to it?'
        choose local 'local|your voice becomes text on this PC. It needs speech models, 180 to 590 MB' 'none|by typing'
        voice=$answer
    fi
    if [[ $brain == api ]]; then
        if [[ -t 0 ]] && ((!yes && !dry)); then
            [[ -n $address ]] || read -rp '    Address, such as https://openrouter.ai/api/v1: ' address
            [[ -n $model ]] || read -rp "    The model's name: " model
            [[ -n $key ]] || read -rp '    The NAME of the environment variable with your key, such as OPENROUTER_API_KEY: ' key
        fi
        [[ -n $address && -n $model && -n $key ]] || stop '--brain api needs --address, --model and --key NAME_OF_THE_VARIABLE'
        [[ $key =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || stop 'That is not the name of a variable. Never put the key itself there'
    fi
fi
[[ $voice == none ]] || wants+='speech '

# ---- system packages: what is missing, what for, and only after a yes ----
admin=()                                        # how to become root
if [[ $EUID -ne 0 ]]; then if have sudo; then admin=(sudo); elif have doas; then admin=(doas); fi; fi
known() {                                       # does this distribution have a package of that name? One wrong name would stop all of them
    case $manager in
        apt) [[ $(apt-cache policy "$1" 2>/dev/null) =~ Candidate:\ [^\(] ]] ;;
        dnf) [[ -n $(dnf -q repoquery --qf '%{name}\n' "$1" 2>/dev/null) || -n $(dnf -q repoquery --whatprovides "$1" 2>/dev/null) ]] ;;
        pacman) pacman -Si "$1" >/dev/null 2>&1 ;;
        zypper) zypper -n --no-refresh search --match-exact --provides "$1" >/dev/null 2>&1 ;;
        apk) [[ -n $(apk search -x "$1" 2>/dev/null) ]] ;;
    esac
}
missing=() lost=()
if ((system)); then
    if [[ $manager == apt && -z $(apt-cache policy python3-gi 2>/dev/null) ]]; then
        say 'The list of packages has never been fetched on this PC'
        if [[ $EUID -eq 0 || ${#admin[@]} -gt 0 ]] && ask "Fetch it with: ${admin[*]} apt-get update"; then do_it "${admin[@]}" apt-get update -qq || warn 'That did not work'; fi
    fi
    shown=()
    for row in "${rows[@]}"; do
        IFS='|' read -ra part <<<"$row"
        when=$(trim "${part[0]}") must=$(trim "${part[1]}") probe=$(trim "${part[2]}") what=$(trim "${part[3]}")
        if [[ $wants != *" $when "* ]] || there "$probe"; then continue; fi
        take=''
        for p in $(names "$row"); do if known "$p"; then take+=" $p"; in_list "$p" ${missing[@]+"${missing[@]}"} || missing+=("$p"); else lost+=("$p ($what)"); fi; done
        if [[ -n $take ]]; then shown+=("$(printf '%-52s %s%s' "${take# }" "$what" "$([[ $must == nice ]] && echo ' (optional)')")")
        elif [[ $must == must && -n $manager ]]; then lost+=("something for $what"); fi
    done
    if ((${#missing[@]})); then
        case $kind-$manager in
            ostree-*) how=(rpm-ostree install --idempotent --allow-inactive) admin=() ;;
            transactional-*) how=(transactional-update --non-interactive pkg install --no-recommends) ;;
            *-apt) how=(env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends) ;;
            *-dnf) how=(dnf install -y) ;;
            *-pacman) how=(pacman -S --needed --noconfirm) ;;
            *-zypper) how=(zypper --non-interactive install --no-recommends) ;;
            *-apk) how=(apk add) ;;
        esac
        command=(${admin[@]+"${admin[@]}"} "${how[@]}" "${missing[@]}")
        say "These system packages are missing, all from $name itself"
        for x in "${shown[@]}"; do note "$x"; done
        echo; echo "      ${command[*]}"; echo
        go=1
        if [[ $kind == steamos ]]; then
            warn 'SteamOS keeps its system read-only, and an update throws extra packages away. This does not unlock it for you.'
            note 'What works better there: a distrobox cannot reach your other windows, so use another distribution, or unlock it yourself and run this again after each update.'
            go=0
        elif [[ $EUID -ne 0 && ${#admin[@]} -eq 0 && $kind != ostree ]]; then
            warn 'There is neither sudo nor doas here. Run the line above as root, then ./install.sh again.'; go=0
        elif [[ ${admin[0]:-} == sudo && ! -t 0 ]] && ((!dry)) && ! sudo -n true 2>/dev/null; then
            warn 'sudo wants a password, and nobody is here to type it. Run the line above yourself, then ./install.sh again.'; go=0
        fi
        if ((go)); then
            [[ $kind != ostree ]] || note 'This is an immutable system: they are layered on top of it, and they are there after a restart.'
            [[ $kind != transactional ]] || note 'This is an immutable system: they go into a new snapshot, and they are there after a restart.'
            if ask "Install them$([[ -z ${admin[*]:-} ]] || echo " with ${admin[0]}? That is the only thing it is used for now")${admin[0]:+.}"; then
                if do_it "${command[@]}"; then
                    if [[ $kind == ostree || $kind == transactional ]]; then
                        remember "packages $manager ${missing[*]}"
                        ((dry)) || { say 'Restart this PC, then run ./install.sh again. It goes on from here.'; exit 0; }
                    fi
                    remember "packages $manager ${missing[*]}"
                else
                    [[ $manager != pacman ]] || note 'Arch wants the whole system up to date first: sudo pacman -Syu'
                    stop 'The system packages could not be installed. The lines above say why. Nothing else was changed.'
                fi
            else note 'Left out.'; fi
        fi
    fi
    ((${#lost[@]} == 0)) || for x in "${lost[@]}"; do note "$name does not have $x"; done
    if [[ -z $manager ]]; then
        say "It does not know the package manager of ${name:-this Linux}"
        note 'Install what gives you these, then run this again:'
        for row in "${rows[@]}"; do
            IFS='|' read -ra part <<<"$row"
            [[ $wants == *" $(trim "${part[0]}") "* ]] && ! there "$(trim "${part[2]}")" && note "$(trim "${part[2]}")  for $(trim "${part[3]}")"
        done
    fi
fi

# ---- a Python of its own ----
if ! find_python 'import gi; gi.require_version("Atspi", "2.0"); import venv, ensurepip'; then
    if ((dry)); then note 'After the packages above it would go on with:'; py=${py:-python3}
    else stop "There is no Python 3.10 or newer here that can reach the desktop's controls. Install the packages above that are not marked optional, then run this again."; fi
fi
# The old checkout is recorded in our Python before --clear or the .pth rewrite below.
# A dangling link, even one called TerpPilot/linux/terppilot, is not proof by itself.
link=$HOME/.local/bin/terppilot
previous_launcher() {
    local target dir record found=0
    [[ -L $link && ! -e $link && -f $venv/pyvenv.cfg && ! -L $venv/pyvenv.cfg ]] || return 1
    target=$(readlink "$link") || return 1
    dir=${target%/terppilot}
    [[ $target == /*/terppilot && ! -e $dir && ! -L $dir && $dir != *$'\n'* ]] || return 1
    for record in "$venv"/lib{,64}/python*/site-packages/terppilot.pth; do
        [[ -e $record || -L $record ]] || continue
        [[ -f $record && ! -L $record ]] && printf '%s\n' "$dir" | diff -q - "$record" >/dev/null || return 1
        found=1
    done
    ((found)) && printf '%s' "$target"
}
previous=$(previous_launcher) || previous=''
half=$venv/unfinished
flags=(--system-site-packages)
kde=0; if [[ $desk == *kde* ]]; then kde=1; flags+=(--copies); fi        # KDE gives pictures of windows to a program by its file. A copy keeps that to TerpPilot, and away from every other Python program
usable() { have "$py" && [[ ! -e $half ]] && timeout 30 "$venv/bin/python" -I -c "import sys, pip, gi; assert sys._base_executable and sys.version_info[:2] == tuple(map(int, '$("$py" -c 'import sys; print("%d,%d" % sys.version_info[:2])')'.split(',')))" 2>/dev/null \
    && { ((!kde)) || [[ ! -L $venv/bin/python && $("$venv/bin/python" -I -c 'import sys; print(sys.version)') == "$("$py" -I -c 'import sys; print(sys.version)')" ]]; }; }       # a copy does not get the system's updates, so it is made anew after one
if ! usable; then
    say "A Python of its own, in $venv"
    if ((!dry)); then
        [[ ! -e $venv || -e $venv/pyvenv.cfg ]] || stop "$venv is there and is no Python environment. Nothing was changed. Move it away, or choose another place with TERPPILOT_VENV."
        mkdir -p "$(dirname "$venv")" "$mine" || stop 'Could not prepare the Python folder.'
        # A custom Python may be shared. Only clear it if we made it ourselves.
        if [[ $venv != "$mine/venv" ]]; then
            owner=$venv/.terppilot-owned
            if [[ -e $venv || -L $venv ]]; then
                [[ ! -L $venv && -f $owner && ! -L $owner ]] && grep -Fxq 'Created by TerpPilot' "$owner" ||
                    stop "Cannot verify that TerpPilot made $venv. To keep its files, choose a new folder with TERPPILOT_VENV."
            else
                mkdir "$venv" || stop "Cannot create $venv."
            fi
        fi
        [[ ! -L $venv ]] || stop 'The Python folder changed into a link. Nothing was cleared.'
        "$py" -I -m venv --clear "${flags[@]}" "$venv" || stop 'That did not work. The lines above say why.'
        if [[ $venv != "$mine/venv" ]]; then
            (set -C; echo 'Created by TerpPilot' >"$owner") || stop "Could not record ownership of $venv."
        fi
    else note "It would run: $py -I -m venv ${flags[*]} $venv"; fi
fi
if ((!dry)); then
    mkdir -p "$mine" && chmod 700 "$mine"; : >"$half"
    "$venv/bin/python" -I - "$here" <<'PY' || stop 'That did not work. The lines above say why.'
import sys, sysconfig, pathlib
pathlib.Path(sysconfig.get_path("purelib"), "terppilot.pth").write_text(sys.argv[1] + "\n", "utf-8")
PY
fi
need_file=$here/requirements.txt
speech_ready=0
if [[ $voice != none ]] && grep -q '^[a-zA-Z]' "$need_file"; then
    say 'Python packages for speech, from pypi.org, checked against the list in this folder'
    if ((dry)); then note "It would run: $venv/bin/python -I -m pip install --only-binary :all: --require-hashes -r $need_file"
    else
        if log=$(PIP_DISABLE_PIP_VERSION_CHECK=1 "$venv/bin/python" -I -m pip install --progress-bar off --only-binary :all: --require-hashes -r "$need_file" 2>&1); then
            speech_ready=1
            note 'done'
        else
            grep -i error <<<"$log" | tail -n 6 | while IFS= read -r x; do note "$x"; done
            warn "$(why "$log")"; note 'Skipping the speech model downloads. You can type instead. Run ./install.sh --keep to retry later.'
        fi
    fi
fi
((dry)) || rm -f "$half"

# ---- the brain's own program ----
official() {                                    # somebody else's own installer: saved where you can read it, then run from there
    local file=$mine/installers/$1.sh
    mkdir -p "${file%/*}"
    if ! curl -fsSL --proto '=https' --max-time 120 -o "$file" "$2"; then warn 'The download did not get through.'; return 1; fi
    note "$2 is saved as $file and runs from there"
    if [[ $(head -n1 "$file") == *bash* ]]; then bash "$file"; else sh "$file"; fi
    hash -r; PATH=$PATH:$HOME/.local/bin
}
plan() {                                        # program, name, its installer, the maker's page
    have_cli "$1" && return
    say "$2: your plan is reached through it"
    if ((dry)); then note "It would offer the maker's own installer, $3"; return; fi
    if ! have curl; then note "It is not here. The maker's page says how to get it: $4"; return; fi
    if ask "Run its official installer, $3?"; then official "$1" "$3" || note "The maker's page shows other ways: $4"
    else note "Left out. Longer requests do not work without it: $4"; fi
}
case $brain in
    claude) plan claude 'Claude Code' https://claude.ai/install.sh https://code.claude.com/docs/en/setup ;;
    chatgpt) plan codex 'Codex' https://chatgpt.com/codex/install.sh https://developers.openai.com/codex/cli ;;
esac

# ---- the settings ----
if ((!keep)); then
    say 'Settings'
    more=(--set "brain=$brain" "voice=$voice" "model=$model" "address=$address" "key=$key" "maker=$maker")
    if ((dry)); then note "It would save: brain ${brain:-unchanged}, voice $voice${model:+, model $model}${address:+, supplied address}${key:+, key from the environment}"
    else settings "${more[@]}" || stop 'Your settings were not changed. Do what stands above, then run this again: it goes on from here.'; fi
fi
if ((speech_ready)); then
    get=$(settings --speech list) || get=''
    if [[ -n $get ]]; then
        say 'Speech models, from the releases of sherpa-onnx on GitHub'
        while IFS= read -r x; do note "$x"; done <<<"$get"
        if ask 'Download them? Without them you type'; then settings --speech get || note 'Not all are here yet. ./install.sh --keep tries again. Typing works meanwhile.'
        else note 'Left out. ./install.sh --keep asks again.'; fi
    fi
fi

# ---- reading the controls in windows ----
say 'Accessibility: how TerpPilot reads and presses the controls in your windows'
env_file=$config/environment.d/60-terppilot-accessibility.conf
if have gsettings && [[ $(timeout 5 gsettings get org.gnome.desktop.interface toolkit-accessibility 2>/dev/null) == false ]]; then
    if ask 'Switch it on? It is the switch that screen readers use, and nothing on the screen changes'; then
        do_it timeout 5 gsettings set org.gnome.desktop.interface toolkit-accessibility true && remember 'gsettings org.gnome.desktop.interface toolkit-accessibility false'
    fi
else note 'It is on, or this desktop has no switch for it. TerpPilot asks for it by itself when it runs.'; fi
if [[ ! -e $env_file && ! -L $env_file ]]; then
    note 'Chrome, Firefox, Electron and Qt apps look at a few variables when they start:'
    note 'GNOME_ACCESSIBILITY=1  QT_ACCESSIBILITY=1  QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1'
    note 'With them their controls can be read at once. They cost those apps a little speed.'
    if ask "Put them into $env_file? They count from your next sign-in"; then
        if ((dry)); then note 'It would write that file'
        else
            mkdir -p "${env_file%/*}"
            if (set -C; printf '%s\n' '# From TerpPilot, so that apps let their controls be read. remove.sh takes it away.' GNOME_ACCESSIBILITY=1 QT_ACCESSIBILITY=1 QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 >"$env_file"); then
                chmod 644 "$env_file"; note 'done'
            else warn "Could not create $env_file"; fi
        fi
    fi
fi

# ---- GNOME lets nobody else see or move windows, so a small extension does it ----
uuid=terppilot@onlyterp.github.io
if [[ $desk == *gnome* && $wants == *wayland* ]]; then
    gnome=$(timeout 10 gnome-shell --version 2>/dev/null | grep -oE '[0-9]+' | head -n1)
    ext=$here/gnome-extension/$uuid to=$data/gnome-shell/extensions/$uuid
    [[ ${gnome:-45} -ge 45 ]] || ext=$here/gnome-extension/old/$uuid         # before 45 extensions were written in another way
    if [[ ${gnome:-45} -lt 42 ]]; then
        say 'GNOME here is too old for the extension'
        note "It is GNOME $gnome, and the extension needs 42 or later. On Wayland TerpPilot then sees only what accessibility tells, and cannot move windows."
        note 'With "GNOME on Xorg" all of it works: choose it with the little wheel on the sign-in page.'
    elif ! diff -rq "$ext" "$to" >/dev/null 2>&1; then
        say 'A small extension for GNOME'
        note 'On Wayland, GNOME tells no program which windows there are. This extension tells TerpPilot, moves windows, and presses keys for it. Its code is in gnome-extension/.'
        if ask 'Install and switch on the extension? It works from your next sign-in'; then
            if ((dry)); then note "It would copy it to $to"
            elif settings --extension on; then remember "extension $uuid"; note 'done. Sign out and in again once, and it is there'
            else note "Switch it on after the next sign-in: gnome-extensions enable $uuid"; fi
        else note 'Left out. Then TerpPilot sees windows only as far as accessibility tells, and cannot move them.'; fi
    fi
fi

# ---- a keyboard and mouse of its own, only on request ----
if ((uinput)); then
    say 'A keyboard and mouse made by TerpPilot itself (uinput)'
    note 'Almost nobody needs this: X11, GNOME, KDE, Sway and Hyprland have ways of their own.'
    warn 'With this rule every program that you run may type and click in every window, also at a password prompt. That is as X11 has always been, but Wayland was made to prevent it.'
    rule=$here/packaging/60-terppilot-uinput.rules
    file=/etc/udev/rules.d/60-terppilot-uinput.rules
    note "The rule, for $file: $(grep -v '^#' "$rule")"
    if [[ $EUID -ne 0 && ${#admin[@]} -eq 0 ]]; then note 'There is neither sudo nor doas here, so write it as root yourself.'
    elif careful "Write it${admin[0]:+ with ${admin[0]}}, and load the kernel's uinput module?"; then
        if "${admin[@]}" install -m 644 "$rule" "$file" && echo uinput | "${admin[@]}" tee /etc/modules-load.d/terppilot-uinput.conf >/dev/null; then
            remember "uinput $file"
            "${admin[@]}" modprobe uinput; "${admin[@]}" udevadm control --reload && "${admin[@]}" udevadm trigger --name-match=uinput
            note 'done'
        else warn 'That did not work.'; fi
    else note 'Left out.'; fi
fi

# ---- the icon in the menu ----
quote() { local s=$1; s=${s//\\/\\\\}; s=${s//\"/\\\"}; s=${s//\`/\\\`}; s=${s//\$/\\\$}; s=${s//\\/\\\\}; s=${s//%/%%}; printf '"%s"' "$s"; }        # as the desktop entry specification wants it: once for the quotes, once for the file
entry() {                                       # the two lines for KDE let it take pictures of windows and use real keys: KWin looks up the program that asks by its file
    printf '%s\n' '[Desktop Entry]' 'Type=Application' 'Name=TerpPilot' 'GenericName=Voice assistant' 'Comment=Talk to your PC. It does the rest.' \
        "Exec=$(quote "$venv/bin/python") -I -m terp" "Icon=$id" 'Terminal=false' 'Categories=Utility;Accessibility;' 'Keywords=voice;assistant;speech;dictation;' 'StartupNotify=false' \
        StartupWMClass=terppilot 'X-KDE-DBUS-Restricted-Interfaces=org.kde.KWin.ScreenShot2' 'X-KDE-Wayland-Interfaces=org_kde_kwin_fake_input' 'X-TerpPilot=yes'
}
ours() { [[ -f $1 && ! -L $1 ]] && grep -Fxq 'X-TerpPilot=yes' "$1"; }
place() {                                       # never over one that is somebody else's
    if [[ -L $1 || -e $1 ]] && ! ours "$1"; then warn "$1 is there and is not ours, so it stays as it is."; return; fi
    mkdir -p "${1%/*}" && entry >"$1" && chmod 644 "$1"
}
say 'The icon in the menu, and the command terppilot'
if ((dry)); then note "It would write $data/applications/$id.desktop and link $HOME/.local/bin/terppilot"
else
    place "$data/applications/$id.desktop"
    to=$data/icons/hicolor/scalable/apps
    if [[ ! -L $to/$id.svg && ! -e $to/$id.svg ]]; then
        mkdir -p "$to" && (set -C; cat "$here/terp/ui/terppilot.svg" >"$to/$id.svg") && chmod 644 "$to/$id.svg"
    fi
    ! have update-desktop-database || update-desktop-database -q "$data/applications" 2>/dev/null || true
    [[ ! -e $data/icons/hicolor/icon-theme.cache ]] || ! have gtk-update-icon-cache || gtk-update-icon-cache -qtf "$data/icons/hicolor" 2>/dev/null || true
    for x in kbuildsycoca6 kbuildsycoca5; do if have "$x"; then timeout 30 "$x" >/dev/null 2>&1 || true; break; fi; done
    if [[ -n $previous && -L $link && ! -e $link && ! -e ${previous%/*} && ! -L ${previous%/*} ]] &&
        printf '%s\n' "$previous" | diff -q - <(readlink "$link") >/dev/null; then
        ln -sfnT "$here/terppilot" "$link" || warn "Could not repair $link. Start it with $here/terppilot"
    elif [[ -L $link || -e $link ]]; then
        [[ -L $link && $(readlink "$link") == "$here/terppilot" ]] || warn "$link is there and is not ours. Start it with $here/terppilot"
    else mkdir -p "${link%/*}" && ln -sT "$here/terppilot" "$link"; fi
    [[ ":$PATH:" == *":$HOME/.local/bin:"* ]] || note 'The command terppilot works in a new terminal, once ~/.local/bin is on your path.'
    note 'done'
fi
login=$config/autostart/$id.desktop
if ((auto)) || { ((!yes && !keep && !dry)) && [[ ! -e $login && ! -L $login ]] && careful 'Start TerpPilot by itself when you sign in?'; }; then
    if ((dry)); then note "It would write $login"
    elif ! ours "$data/applications/$id.desktop" || { [[ -e $login || -L $login ]] && ! ours "$login"; }; then warn "Left $login alone. The menu or login entry is not ours."
    else settings --login on; fi
fi
if ((dry)); then echo; exit 0; fi

# ---- does it work? ----
say 'Health check'
settings; ok=$?                                 # 0 all there, 2 only a sign-in is missing
echo
case $ok in
    0) printf '  %sReady. Start it from the menu or run terppilot. You can type your first request in the window.%s\n' "$green" "$plain" ;;
    2) printf '  %sReady, except for signing in. Start it from the menu and click Sign in.%s\n' "$green" "$plain" ;;
    *) printf '  %sAlmost. Do what stands behind FIX above. This can be repeated as often as you like.%s\n  Stuck? This makes a short report without private things: terppilot doctor --report\n' "$amber" "$plain" ;;
esac
echo
((ok == 0 || ok == 2)) || exit 1
exit 0
