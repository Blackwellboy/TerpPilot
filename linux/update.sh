#!/usr/bin/env bash
# Brings this copy of TerpPilot up to date. Your settings, sign-ins, notes and history stay. Works in a copy made with git; nothing you changed in the code is thrown away.
set -uo pipefail
here=$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd -P) || exit 1
top=$(git -C "$here" rev-parse --show-toplevel 2>/dev/null || true)
stop() { printf '\n  %s\n\n' "$*" >&2; exit 1; }
# Older updaters only left a marker in the venv shared between checkouts.
# Never start a rebuild from that file alone.
unfinished_here() {
    local dir=${TERPPILOT_VENV:-${XDG_DATA_HOME:-$HOME/.local/share}/terppilot/venv} record found=0
    [[ -f $dir/unfinished && ! -L $dir/unfinished && -f $dir/pyvenv.cfg && ! -L $dir/pyvenv.cfg ]] || return 1
    [[ $here != *$'\n'* && -L $HOME/.local/bin/terppilot ]] || return 1
    printf '%s\n' "$here/terppilot" | diff -q - <(readlink "$HOME/.local/bin/terppilot") >/dev/null || return 1
    for record in "$dir"/lib{,64}/python*/site-packages/terppilot.pth; do
        [[ -e $record || -L $record ]] || continue
        [[ -f $record && ! -L $record ]] && printf '%s\n' "$here" | diff -q - "$record" >/dev/null || return 1
        found=1
    done
    ((found))
}
main() {                                        # in a function, so that bash has read all of it before git writes this file anew
    [[ ${1:-} != --help && ${1:-} != -h ]] || { sed -n '2s/^# //p' "${BASH_SOURCE[0]}"; exit 0; }
    [[ $# -eq 0 ]] || stop 'It takes no words. It brings this copy up to date, and that is all.'
    [[ -z ${SUDO_USER:-} || $EUID -ne 0 ]] || stop "Run it without sudo: it is in your own user's folders."
    [[ -n $top && -f $top/linux/install.sh ]] || stop 'This copy was not made with git, so it cannot update itself. Get a new one: git clone https://github.com/OnlyTerp/TerpPilot'
    local was now pending
    pending=$(git -C "$top" rev-parse --absolute-git-dir)/terppilot-setup-pending || stop 'Cannot find the Git folder for this checkout.'
    was=$(git -C "$top" rev-parse HEAD)
    [[ -z $(git -C "$top" status --porcelain --untracked-files=no) ]] || stop "You changed files in $top. Keep or undo your changes first (git stash puts them aside), then run this again. Nothing was changed."
    git -C "$top" symbolic-ref -q HEAD >/dev/null || stop 'This copy stands on one fixed version, not on a branch. git switch main brings it back to the newest one.'
    printf '\n  Looking for a newer version\n'
    GIT_TERMINAL_PROMPT=0 git -C "$top" pull --ff-only --quiet || stop 'That did not work. The lines above say why. Nothing was changed.'
    now=$(git -C "$top" rev-parse HEAD)
    if [[ $was == "$now" && ! -d $pending ]] && unfinished_here; then
        mkdir "$pending" || stop 'Could not mark setup pending. Run ./install.sh --keep.'
    fi
    # Git may already be current when setup failed or was interrupted after a pull.
    if [[ $was != "$now" ]]; then
        [[ -d $pending ]] || mkdir "$pending" || stop 'Updated the files but could not mark setup pending. Run ./install.sh --keep.'
        printf '    Now it is %s. What is new:\n' "$(cat "$here/VERSION")"
        git -C "$top" log --no-merges --format='      %s' "$was..$now" -- linux | head -n 20
    elif [[ -d $pending ]]; then
        printf '    Retrying unfinished setup.\n'
    else
        printf '    This is the newest version already: %s\n\n' "$(cat "$here/VERSION")"
        exit 0
    fi
    "$here/install.sh" --keep || stop 'Setup did not finish. Run ./update.sh again to retry.'
    rmdir "$pending" || stop 'Setup finished, but its pending marker could not be removed.'
    printf '  Quit TerpPilot and start it again, if it is running.\n\n'
    exit 0
}
main "$@"
