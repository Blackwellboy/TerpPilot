#!/bin/bash
# Tries mac/get.sh with stand-ins for the system's tools, in a folder of its own: bash mac/Tests/get-test.sh
# Nothing comes from the network and /Applications is not touched. On a Mac the real osascript reads the list, elsewhere node stands in for it.
set -u
here="$(cd "$(dirname "$0")/.." && pwd)"
box="$(mktemp -d)"; trap 'rm -rf "$box"' EXIT
bad=0; n=0
mkdir "$box/bin" "$box/tmp"
sed "s#^apps=/Applications\$#apps='$box/Apps'#" "$here/get.sh" > "$box/get.sh"
grep -q "^apps='$box/Apps'\$" "$box/get.sh" || { echo "get.sh has no line apps=/Applications"; exit 1; }

tool() { { echo '#!/bin/bash'; cat; } > "$box/bin/$1"; chmod +x "$box/bin/$1"; }
export BOX="$box"
tool uname <<'T'
echo "${KERNEL:-Darwin}"
T
tool sw_vers <<'T'
echo "${OS-26.1}"
T
tool sysctl <<'T'
echo "${ARM-1}"
T
tool curl <<'T'
echo "curl $*" >> "$BOX/log"
while (( $# )); do case $1 in -o) to=$2; shift;; https://*) url=$1;; http:*) exit 1;; esac; shift; done
case $url in
  https://api.github.com/*) p="${url##*page=}"; [[ -f "$BOX/page$p" ]] || exit 22; cp "$BOX/page$p" "$to";;
  *) [[ -f "$BOX/dmg" ]] || exit 22; cp "$BOX/dmg" "$to";;
esac
T
tool hdiutil <<'T'
echo "hdiutil $*" >> "$BOX/log"
[[ $1 == attach ]] || { for a; do d=$a; done; rm -rf "${d:?}"/*; exit 0; }
[[ -z "${NOMOUNT:-}" ]] || exit 1
while (( $# )); do [[ $1 == -mountpoint ]] && at=$2; shift; done
cp -R "$BOX/inside/." "$at"
T
tool defaults <<'T'
sed -n "s/^$3=//p" "$2" 2>/dev/null | grep .
T
tool ditto <<'T'
[[ -z "${FULL:-}" ]] || { mkdir "$2"; exit 1; }
cp -R "$1" "$2"
T
tool codesign <<'T'
exit "${UNSIGNED:-0}"
T
tool spctl <<'T'
exit "${BLOCKED:-3}"
T
tool xattr <<'T'
echo "xattr $*" >> "$BOX/log"; exit "${NOMARK:-0}"
T
tool uuidgen <<'T'
echo 00000000-0000-0000-0000-000000000000
T
tool pgrep <<'T'
[[ -n "${RUNS:-}" ]]
T
tool mv <<'T'
[[ -z "${NOMOVE:-}" || "$1" != *.new.app ]] || exit 1
/bin/mv "$@"
T
if [[ "$(/usr/bin/uname -s 2>/dev/null || /bin/uname -s)" != Darwin ]]; then
  tool osascript <<'T'
exec node -e 'global.ObjC={import(){}};global.$={NSUTF8StringEncoding:4,NSString:{stringWithContentsOfFileEncodingError:p=>({js:require("fs").readFileSync(p,"utf8")})}};
const [code,...rest]=process.argv.slice(1);console.log((0,eval)(code+";run")(rest))' "$4" "${@:5}"
T
fi

made() { mkdir -p "$1/Contents/MacOS"; printf 'CFBundleIdentifier=%s\nCFBundleShortVersionString=%s\n' "${3:-com.onlyterp.TerpPilot}" "$2" > "$1/Contents/Info"; }
asset() { printf '{"name":"%s","state":"uploaded","label":null,"digest":%s,"browser_download_url":"%s"}' "$1" "$2" "$3"; }
release() { printf '{"tag_name":"%s","draft":%s,"prerelease":true,"body":null,"assets":[%s]}' "$1" "${3:-false}" "$2"; }
from=https://github.com/OnlyTerp/TerpPilot/releases/download
fresh() {
  rm -rf "$box/Apps" "$box/inside" "$box"/page* "$box/log" "$box/dmg"; mkdir "$box/Apps" "$box/inside"; : > "$box/log"
  made "$box/inside/TerpPilot.app" 0.10.0; echo "the download" > "$box/dmg"
  sum="$(shasum -a 256 "$box/dmg")"; sum="${sum%% *}"
  good="$(release mac-v0.10.0 "$(asset TerpPilot.dmg "\"sha256:$sum\"" "$from/mac-v0.10.0/TerpPilot.dmg")")"
  windows="$(release v0.4.17 "$(asset TerpPilot-0.4.17.zip '"sha256:00"' "$from/v0.4.17/TerpPilot-0.4.17.zip")")"
  before="$(release mac-v0.9.0 "$(asset TerpPilot.dmg '"sha256:00"' "$from/mac-v0.9.0/TerpPilot.dmg")")"
  echo "[$windows,$before,$good]" > "$box/page1"
}
# try NAME CODE TEXT VERSION [SETTING=...]: what it exits with, says, and leaves in Applications
try() {
  local name="$1" code="$2" text="$3" version="$4" out got now; shift 4; n=$((n + 1))
  out="$(env PATH="$box/bin:$PATH" TMPDIR="$box/tmp" "$@" bash < "$box/get.sh" 2>&1)"; got=$?
  now="$(sed -n 's/^CFBundleShortVersionString=//p' "$box/Apps/TerpPilot.app/Contents/Info" 2>/dev/null)"
  if [[ $got == "$code" && "$out" == *"$text"* && "$now" == "$version" && -z "$(ls -A "$box/tmp")" && -z "$(ls -d "$box/Apps"/.Terp* 2>/dev/null)" ]]; then echo "ok   $name"
  else bad=$((bad + 1)); echo "BAD  $name: exit $got, version '$now', left: $(ls -A "$box/tmp" "$box/Apps" | tr '\n' ' ')"; echo "$out"; fi
}
log() { n=$((n + 1)); if grep -q -- "$2" "$box/log"; then found=yes; else found=no; fi; if [[ $found == "$3" ]]; then echo "ok   $1"; else bad=$((bad + 1)); echo "BAD  $1"; cat "$box/log"; fi; }

fresh; try "a new one, and 0.10 is above 0.9" 0 "Open Anyway" 0.10.0
log "it is marked as a download" 'xattr -w com.apple.quarantine 0081;' yes
log "no mark is ever taken away" 'xattr -[dc]' no
log "only https, also after a redirect" "--proto =https --proto-redir =https" yes
log "the disk is let go" "hdiutil detach" yes
try "the same again does nothing" 0 "is there already" 0.10.0
fresh; try "one that Apple has checked" 0 "asks once" 0.10.0 BLOCKED=0
fresh; made "$box/Apps/TerpPilot.app" 0.9.9; try "an update" 0 "Before, it was 0.9.9" 0.10.0
fresh; made "$box/Apps/TerpPilot.app" 0.11.0; try "a newer one stays" 0 "stays as it is" 0.11.0
fresh; made "$box/Apps/TerpPilot.app" 5 com.other.app; try "another app of that name stays" 1 "is another app" 5
fresh; made "$box/Apps/TerpPilot.app" 0.9.9; try "not while it runs" 1 "is running" 0.9.9 RUNS=1
fresh; made "$box/Apps/TerpPilot.app" 0.9.9; try "the old one comes back" 1 "could not be moved" 0.9.9 NOMOVE=1
fresh; made "$box/Apps/TerpPilot.app" 0.9.9; try "a full disk" 1 "Make room" 0.9.9 FULL=1
fresh; made "$box/Apps/.TerpPilot.old.app" 0.9.9; try "after one that was cut off" 0 "Before, it was 0.9.9" 0.10.0
fresh; echo "[$windows]" > "$box/page1"; try "no Mac release yet" 1 "no ready-made TerpPilot for Mac yet" ""
log "then nothing is downloaded" "releases/download" no
fresh; echo "[]" > "$box/page1"; try "no release at all" 1 "no ready-made TerpPilot for Mac yet" ""
fresh; echo "[$(release mac-v0.10.0 "" true),$(release mac-v1.0-beta ""),$(release xmac-v9.0 "")]" > "$box/page1"; try "drafts and odd tags do not count" 1 "no ready-made" ""
fresh; many="$windows"; for i in 1 2 3 4 5 6 7 8 9 10 11; do many="$many,$windows,$windows,$windows,$windows,$windows,$windows,$windows,$windows,$windows"; done; echo "[$many]" > "$box/page1"; echo "[$good]" > "$box/page2"; try "on the second page" 0 "0.10.0 is in" 0.10.0
fresh; echo "something else" > "$box/dmg"; try "a wrong checksum" 1 "checksum is another one" ""
log "then it is not opened" "hdiutil attach" no
fresh; echo "[$(release mac-v0.10.0 "$(asset TerpPilot.dmg null "$from/mac-v0.10.0/TerpPilot.dmg")")]" > "$box/page1"; try "no checksum" 1 "no download with a checksum" ""
fresh; echo "[$(release mac-v0.10.0 "$(asset TerpPilot.dmg "\"sha256:$sum\"" "https://example.com/TerpPilot.dmg")")]" > "$box/page1"; try "an address elsewhere" 1 "no download with a checksum" ""
fresh; echo "<html>" > "$box/page1"; try "not a list" 1 "cannot be read" ""
fresh; rm "$box/page1"; try "no network" 1 "did not get through" ""
fresh; rm "$box/dmg"; try "no network for the download" 1 "did not get through" ""
fresh; try "a download that does not open" 1 "could not be opened" "" NOMOUNT=1
fresh; made "$box/inside/TerpPilot.app" 0.8.0; try "another version inside" 1 "is not in the download" ""
fresh; try "a broken signature" 1 "signature" "" UNSIGNED=1
fresh; try "no mark, no app" 1 "marked as a download" "" NOMARK=1
fresh; try "an old macOS" 1 "needs macOS 26" "" OS=15.6
fresh; try "macOS 27" 0 "is in" 0.10.0 OS=27.0
for v in 26.5:Accessibility 27.0:Access 27.2.1:Access 27.3:Override 27.10:Override 28.0:Override; do
  fresh; made "$box/Apps/TerpPilot.app" 0.9.9; try "the page of permissions in macOS ${v%%:*}" 0 "${v##*:}." 0.10.0 OS="${v%%:*}"
done
fresh; try "an unknown macOS" 1 "needs macOS 26" "" OS=
fresh; try "an Intel Mac" 1 "Apple silicon" "" ARM=
fresh; try "not a Mac" 1 "for a Mac" "" KERNEL=Linux
fresh; sed '$d' "$box/get.sh" > "$box/cut.sh"; mv "$box/get.sh" "$box/whole.sh"; mv "$box/cut.sh" "$box/get.sh"; try "a script that was cut off" 0 "" ""

if (( bad )); then echo "$bad of $n wrong"; exit 1; fi
echo "all $n right"
