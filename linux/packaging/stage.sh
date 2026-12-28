#!/usr/bin/env bash
# Lays the program out below a folder, as a package has it: packaging/stage.sh DESTINATION. Used by build_deb.sh, PKGBUILD and terppilot.spec.
set -euo pipefail
umask 022
[[ $# -eq 1 && $1 == /* ]] || { echo 'packaging/stage.sh DESTINATION, with a full path' >&2; exit 2; }
here=$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd -P)
to=$1/usr/share/terppilot id=org.onlyterp.TerpPilot
mkdir -p "$to/packaging" "$1/usr/bin" "$1/usr/share/applications" "$1/usr/share/icons/hicolor/scalable/apps" "$1/usr/share/man/man1"
for x in terp gnome-extension terppilot install.sh remove.sh packages.txt requirements.txt NOTICE VERSION; do cp -R "$here/$x" "$to/"; done
cp "$here/packaging/60-terppilot-uinput.rules" "$to/packaging/"
find "$to" -name __pycache__ -prune -exec rm -rf {} +
find "$to" -type d -exec chmod 755 {} + ; find "$to" -type f -exec chmod 644 {} +
chmod 755 "$to/terppilot" "$to/install.sh" "$to/remove.sh"
ln -s ../share/terppilot/terppilot "$1/usr/bin/terppilot"
cp "$here/terp/ui/terppilot.svg" "$1/usr/share/icons/hicolor/scalable/apps/$id.svg"
cat >"$1/usr/share/applications/$id.desktop" <<D
[Desktop Entry]
Type=Application
Name=TerpPilot
GenericName=Voice assistant
Comment=Talk to your PC. It does the rest.
Exec=/usr/bin/terppilot
Icon=$id
Terminal=false
Categories=Utility;Accessibility;
Keywords=voice;assistant;speech;dictation;
StartupNotify=false
StartupWMClass=terppilot
X-TerpPilot=yes
D
gzip -9n >"$1/usr/share/man/man1/terppilot.1.gz" <<'M'
.TH TERPPILOT 1
.SH NAME
terppilot \- voice assistant that works in your own apps
.SH SYNOPSIS
.B terppilot
[\fICOMMAND\fR]
.SH DESCRIPTION
Without a command it starts TerpPilot, or opens the window of a running one.
.B terppilot \-\-help
lists the commands.
.TP
.B terppilot setup
gets speech and connects a model, for the user who runs it. It asks before each download, and takes the options of install.sh.
.TP
.B terppilot doctor
says what is missing.
.SH SEE ALSO
https://github.com/OnlyTerp/TerpPilot
M
chmod 644 "$1/usr/share/applications/$id.desktop" "$1/usr/share/icons/hicolor/scalable/apps/$id.svg" "$1/usr/share/man/man1/terppilot.1.gz"
