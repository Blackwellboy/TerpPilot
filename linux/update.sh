#!/usr/bin/env bash
# Brings this copy of TerpPilot up to date. Your settings, sign-ins, notes and history stay. Works in a copy made with git; nothing you changed in the code is thrown away.
set -uo pipefail
here=$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd -P) || exit 1
top=$(git -C "$here" rev-parse --show-toplevel 2>/dev/null || true)
stop() { printf '\n  %s\n\n' "$*" >&2; exit 1; }
main() {                                        # in a function, so that bash has read all of it before git writes this file anew
    [[ ${1:-} != --help && ${1:-} != -h ]] || { sed -n '2s/^# //p' "${BASH_SOURCE[0]}"; exit 0; }
    [[ $# -eq 0 ]] || stop 'It takes no words. It brings this copy up to date, and that is all.'
    [[ -z ${SUDO_USER:-} || $EUID -ne 0 ]] || stop "Run it without sudo: it is in your own user's folders."
    [[ -n $top && -f $top/linux/install.sh ]] || stop 'This copy was not made with git, so it cannot update itself. Get a new one: git clone https://github.com/OnlyTerp/TerpPilot'
    local was now
    was=$(git -C "$top" rev-parse HEAD)
    [[ -z $(git -C "$top" status --porcelain --untracked-files=no) ]] || stop "You changed files in $top. Keep or undo your changes first (git stash puts them aside), then run this again. Nothing was changed."
    git -C "$top" symbolic-ref -q HEAD >/dev/null || stop 'This copy stands on one fixed version, not on a branch. git switch main brings it back to the newest one.'
    printf '\n  Looking for a newer version\n'
    GIT_TERMINAL_PROMPT=0 git -C "$top" pull --ff-only --quiet || stop 'That did not work. The lines above say why. Nothing was changed.'
    now=$(git -C "$top" rev-parse HEAD)
    if [[ $was == "$now" ]]; then printf '    This is the newest version already: %s\n\n' "$(cat "$here/VERSION")"; exit 0; fi
    printf '    Now it is %s. What is new:\n' "$(cat "$here/VERSION")"
    git -C "$top" log --no-merges --format='      %s' "$was..$now" -- linux | head -n 20
    "$here/install.sh" --keep || exit 1
    printf '  Quit TerpPilot and start it again, if it is running.\n\n'
    exit 0
}
main "$@"
