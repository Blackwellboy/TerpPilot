#!/usr/bin/env bash
# Makes terppilot_VERSION_all.deb from this folder. No network, no root: packaging/build_deb.sh [folder to put it in]
# The package holds only the program. Speech, a brain and the settings belong to each user, and come with "terppilot setup", which asks first.
set -euo pipefail
umask 022
here=$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd -P)
top=$(dirname "$here")
out=$(mkdir -p "${1:-.}" && cd "${1:-.}" && pwd -P)
version=$(tr -d '[:space:]' <"$here/VERSION")
[[ $version =~ ^[0-9][A-Za-z0-9.+~]*$ ]] || { echo "VERSION holds no version: $version" >&2; exit 1; }
for x in dpkg-deb gzip; do command -v "$x" >/dev/null || { echo "$x is missing" >&2; exit 1; }; done
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-$(git -C "$top" log -1 --format=%ct 2>/dev/null || stat -c %Y "$here/VERSION")}
at=$(mktemp -d); trap 'rm -rf "$at"' EXIT
root=$at/root
bash "$here/packaging/stage.sh" "$root"

# What it needs, from packages.txt: "must" for every desktop and X11 is a dependency, the rest is recommended
list() { awk -F'|' -v want="$1" '!/^#/ && NF > 5 { gsub(/ /, "", $1); gsub(/ /, "", $2); must = $2 == "must" && $1 != "speech"; if (must == (want == "must")) print $5 }' "$here/packages.txt" | tr ' ' '\n' | sed '/^$/d; /^-$/d' | sort -u; }
join() { paste -sd, - | sed 's/,/, /g'; }
must=$(list must) nice=$(list nice | grep -vxF -e "$must")
doc=$root/usr/share/doc/terppilot
mkdir -p "$root/DEBIAN" "$doc"
{
    printf 'Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/\nUpstream-Name: TerpPilot\nSource: https://github.com/OnlyTerp/TerpPilot\n\nFiles: *\nCopyright: 2026 OnlyTerp\nLicense: Apache-2.0\n'
    printf ' On Debian systems the text of the Apache License, Version 2.0 is in\n /usr/share/common-licenses/Apache-2.0.\n'
} >"$doc/copyright"
printf 'terppilot (%s) unstable; urgency=medium\n\n  * See https://github.com/OnlyTerp/TerpPilot/blob/main/CHANGELOG.md\n\n -- OnlyTerp <noreply@github.com>  %s\n' "$version" "$(LC_ALL=C date -u -R -d "@$SOURCE_DATE_EPOCH")" | gzip -9n >"$doc/changelog.gz"
cat >"$root/DEBIAN/control" <<C
Package: terppilot
Version: $version
Section: utils
Priority: optional
Architecture: all
Maintainer: OnlyTerp <noreply@github.com>
Installed-Size: $(du -sk --apparent-size "$root/usr" | cut -f1)
Depends: python3 (>= 3.10), $(join <<<"$must")
Recommends: $(join <<<"$nice")
Homepage: https://github.com/OnlyTerp/TerpPilot
Description: voice assistant that works in your own apps
 Talk or type, and TerpPilot opens apps, presses buttons, fills in forms and
 moves windows for you, on X11 and on Wayland. It reads the controls of a window
 through accessibility and asks before anything that cannot be undone.
 .
 Run "terppilot setup" once as yourself, without sudo: it gets speech and
 connects a model for longer requests, and asks before each download.
C
(cd "$root" && find usr -type f -print0 | sort -z | xargs -0 md5sum >DEBIAN/md5sums)
find "$root" -exec touch -hd "@$SOURCE_DATE_EPOCH" {} +
file=$out/terppilot_${version}_all.deb
dpkg-deb --root-owner-group -Zxz --build "$root" "$file" >/dev/null
echo "$file"
