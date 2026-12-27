#!/bin/bash
# Gets the newest release of TerpPilot for Mac, checks that it arrived as it was released, and puts it into Applications. In Terminal:
#
#   curl -fsSL https://raw.githubusercontent.com/OnlyTerp/TerpPilot/main/mac/get.sh | bash
#
# It never asks for a password, and it leaves the first word to macOS: the app is marked as a download, just as a browser would do it, so Gatekeeper looks at it.
# Run it again to update. Settings and history are kept in ~/Library/Application Support/TerpPilot and are not touched.
# Written for the bash 3.2 that comes with macOS. All of it is in functions, so a script that was cut off on its way does nothing.

repo=OnlyTerp/TerpPilot
apps=/Applications
id=com.onlyterp.TerpPilot
temp=""; disk=""; new=""

say() { printf '\n  %s\n' "$1"; }
stop() { printf '\n  %s\n\n' "$1" >&2; exit 1; }
clean() {
  if [[ -n "$disk" ]]; then hdiutil detach -quiet "$disk" 2>/dev/null || hdiutil detach -quiet -force "$disk" 2>/dev/null || return 0; fi         # still mounted: leave the folder alone
  if [[ -n "$new" ]]; then rm -rf "$new"; fi
  if [[ -n "$temp" ]]; then rm -rf "$temp"; fi
}
web() { curl -q --proto '=https' --proto-redir '=https' --tlsv1.2 -fsSL --retry 2 --connect-timeout 20 "$1" -o "$2"; }
offline="That did not get through. Check the internet connection, and that https://github.com opens in your browser. GitHub also turns people away for up to an hour after many requests. Then run this again."
plist() { defaults read "$1/Contents/Info" "$2" 2>/dev/null; }

# newer A B: is A a higher version than B? 0.10.0 is higher than 0.9.0
newer() {
  local a b i x y; IFS=. read -r -a a <<< "$1"; IFS=. read -r -a b <<< "$2"
  for i in 0 1 2 3; do
    x="${a[$i]:-0}"; y="${b[$i]:-0}"; [[ "$x$y" =~ ^[0-9]+$ ]] || return 1
    if (( 10#$x > 10#$y )); then return 0; elif (( 10#$x < 10#$y )); then return 1; fi
  done
  return 1
}

# Reads one page of GitHub's list. Prints how many releases are on it, then version, checksum and address of the newest one for the Mac.
pick='
ObjC.import("Foundation");
function run(argv) {
  const list = JSON.parse($.NSString.stringWithContentsOfFileEncodingError(argv[0], $.NSUTF8StringEncoding, null).js);
  if (!Array.isArray(list)) throw new Error("not a list");
  const parts = r => r.tag_name.slice(5).split(".").map(Number);
  const mac = list.filter(r => !r.draft && /^mac-v\d+(\.\d+){1,3}$/.test(r.tag_name));
  mac.sort((a, b) => { const x = parts(a), y = parts(b); for (let i = 0; i < 4; i++) { const d = (y[i] || 0) - (x[i] || 0); if (d) return d; } return 0; });
  if (!mac.length) return String(list.length);
  const r = mac[0], dmg = (r.assets || []).filter(a => /^[\w.-]+\.dmg$/.test(a.name) && a.state === "uploaded");
  const sum = dmg.length === 1 ? /^sha256:([0-9a-f]{64})$/.exec(dmg[0].digest || "") : null;
  const from = "https://github.com/" + argv[1] + "/releases/download/" + r.tag_name + "/";
  if (!sum || dmg[0].browser_download_url !== from + dmg[0].name) return [list.length, r.tag_name.slice(5), "bad", "-"].join(" ");
  return [list.length, r.tag_name.slice(5), sum[1], dmg[0].browser_download_url].join(" ");
}'

main() {
  set -uo pipefail
  [[ "$(uname -s)" == Darwin ]] || stop "This is for a Mac. For Windows, see https://github.com/$repo"
  local os; os="$(sw_vers -productVersion)"
  [[ "${os%%.*}" =~ ^[0-9]+$ ]] && (( ${os%%.*} >= 26 )) || stop "TerpPilot needs macOS 26 or later, and this Mac has ${os:-an unknown version}. See System Settings, General, Software Update."
  [[ "$(sysctl -n hw.optional.arm64 2>/dev/null)" == 1 ]] || stop "TerpPilot needs a Mac with Apple silicon (M1 or later). This one has an Intel processor."

  trap clean EXIT; trap 'exit 130' INT TERM HUP
  temp="$(mktemp -d)" || stop "There is no room for temporary files."

  local page found count="" version="" sum="" url=""
  for page in 1 2 3 4 5; do          # the Windows releases are in the same list
    web "https://api.github.com/repos/$repo/releases?per_page=100&page=$page" "$temp/list.json" || stop "$offline"
    found="$(osascript -l JavaScript -e "$pick" "$temp/list.json" "$repo")" || stop "GitHub's list of releases cannot be read. Nothing was installed. Please tell us: https://github.com/$repo/issues"
    read -r count version sum url <<< "$found"
    if [[ -n "$version" ]] || (( count < 100 )); then break; fi
  done
  [[ -n "$version" ]] || stop "There is no ready-made TerpPilot for Mac yet. You can build it yourself in a few minutes: https://github.com/$repo/tree/main/mac#install"
  [[ "$sum" =~ ^[0-9a-f]{64}$ ]] || stop "TerpPilot $version for Mac has no download with a checksum, so it was not taken. Please tell us: https://github.com/$repo/issues"

  local to="$apps/TerpPilot.app" old="$apps/.TerpPilot.old.app" had=""
  if [[ -e "$old" && ! -e "$to" ]]; then mv "$old" "$to"; fi          # the last time was cut off in the middle
  if [[ -e "$to" || -L "$to" ]]; then
    [[ "$(plist "$to" CFBundleIdentifier)" == "$id" ]] || stop "$to is another app. Nothing was installed."
    had="$(plist "$to" CFBundleShortVersionString)"
    if [[ "$had" == "$version" ]]; then say "TerpPilot $version is there already, and it is the newest. To get it afresh, move it to the Trash and run this again."; echo; return 0; fi
    if newer "$had" "$version"; then say "Your TerpPilot is $had, newer than the newest release, $version. It stays as it is."; echo; return 0; fi
  fi
  [[ -w "$apps" ]] || stop "You may not write into $apps. Run this as a user who manages this Mac. Nothing was installed."

  say "Getting TerpPilot $version"
  web "$url" "$temp/it.dmg" || stop "$offline"
  local is; is="$(shasum -a 256 "$temp/it.dmg")"
  [[ "${is%% *}" == "$sum" ]] || stop "What arrived is not what was released: its checksum is another one. Nothing was opened. Run this again, and if that does not help, please tell us: https://github.com/$repo/issues"

  mkdir "$temp/disk"; disk="$temp/disk"
  hdiutil attach -quiet -nobrowse -readonly -noautoopen -mountpoint "$disk" "$temp/it.dmg" < /dev/null || { disk=""; stop "The download could not be opened. Nothing was installed."; }
  local app="$disk/TerpPilot.app"
  [[ -d "$app" && ! -L "$app" && "$(plist "$app" CFBundleIdentifier)" == "$id" && "$(plist "$app" CFBundleShortVersionString)" == "$version" ]] || stop "TerpPilot $version is not in the download. Nothing was installed. Please tell us: https://github.com/$repo/issues"

  # The new one arrives next to its place, and the old one goes only when the new one is there and whole.
  new="$apps/.TerpPilot.new.app"
  rm -rf "$new" && ditto "$app" "$new" || stop "It could not be copied into $apps. Make room on the disk and run this again. Your old copy, if there was one, is as it was."
  codesign --verify --strict "$new" 2>/dev/null || stop "The signature of the app is broken, so it was not installed. Please tell us: https://github.com/$repo/issues"
  # What curl brings carries no mark, and Gatekeeper would not look at it. So it gets the mark of a download.
  xattr -w com.apple.quarantine "0081;$(printf %x "$(date +%s)");TerpPilot installer;$(uuidgen)" "$new" || stop "The app could not be marked as a download, so macOS would not check it. It was not installed."

  if pgrep -f "^$to/Contents/MacOS/TerpPilot" > /dev/null; then stop "TerpPilot is running. Quit it with its icon in the menu bar, then run this again. Your old copy is as it was."; fi
  if [[ -e "$to" ]]; then rm -rf "$old"; mv "$to" "$old" || stop "The old TerpPilot could not be moved. If macOS asked whether Terminal may manage apps, allow it and run this again."; fi
  if ! mv "$new" "$to"; then
    if [[ -e "$old" ]]; then mv "$old" "$to"; fi
    stop "It could not be moved to $to. Your old copy, if there was one, is as it was."
  fi
  new=""; rm -rf "$old"

  say "TerpPilot $version is in $apps.${had:+ Before, it was $had.}"
  if spctl --assess --type execute "$to" 2>/dev/null; then
    say "Open it from there. macOS asks once whether you want to open something from the internet."
  else
    cat <<TEXT

  Apple has not checked this release, so macOS will stop it the first time. If you trust where it comes from:
    1. Open TerpPilot in Applications. macOS says that it was not opened. Click Done.
    2. Open System Settings, Privacy & Security, and scroll down to Security.
    3. Next to TerpPilot, click Open Anyway, and confirm it.
  You do this once for each version. Do not switch Gatekeeper off for it. If you would rather not, build it yourself:
  https://github.com/$repo/tree/main/mac#build-it-yourself
TEXT
  fi
  # macOS has renamed the page for apps that press buttons twice. HandsPane.swift says the same in the app.
  local pane="Accessibility"
  from() { [[ "$(printf '%s\n%s\n' "$1" "$os" | sort -V | head -n 1)" == "$1" ]]; }
  if from 27.3; then pane="System & App Protection Override"; elif from 27; then pane="Device Control and Data Access"; fi
  if [[ -n "$had" ]]; then say "If it cannot press buttons any more, switch TerpPilot off and on again in System Settings, Privacy & Security, $pane."; fi
  say "Then press Control-Option-L and say: open Calculator"
  # macOS may run a marked app from a hidden copy until somebody has moved it in the Finder.
  say "If its permissions do not hold, quit it, drag it from Applications to the desktop and back, and open it again."; echo
}

main "$@"
