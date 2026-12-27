#!/bin/zsh
# Builds build/TerpPilot.app.   ./build.sh [--dmg] [--install]
# SIGN_ID="Developer ID Application: ..." signs with your own certificate. Without it the app is signed for this Mac only.
set -euo pipefail
cd "${0:A:h}"
dmg=0; install=0
for a in "$@"; do case $a in --dmg) dmg=1;; --install) install=1;; *) echo "Unknown option: $a"; exit 2;; esac; done

# Two previews may share the same release number. Never identify a
# source archive by a different repository it happens to be inside.
revision=""
if [[ "$(git rev-parse --show-prefix 2>/dev/null || true)" == mac/ ]] &&
   git ls-files --error-unmatch -- Support/Info.plist Package.swift build.sh >/dev/null 2>&1 &&
   commit="$(git rev-parse --verify HEAD 2>/dev/null)" &&
   changes="$(git status --porcelain --untracked-files=normal -- Sources Support Package.swift Package.resolved build.sh 2>/dev/null)"; then
  revision="${commit[1,12]}"
  if [[ -n "$changes" ]]; then revision+="-modified"; fi
fi

swift build -c release --product TerpPilot
bin="$(swift build -c release --show-bin-path)/TerpPilot"
app=build/TerpPilot.app
mkdir -p build
if [[ ! -f build/TerpPilot.icns || Support/icon.swift -nt build/TerpPilot.icns ]]; then
  swift Support/icon.swift build/TerpPilot.iconset
  iconutil -c icns build/TerpPilot.iconset -o build/TerpPilot.icns
fi
rm -rf "$app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp "$bin" "$app/Contents/MacOS/TerpPilot"
cp Support/Info.plist "$app/Contents/Info.plist"
if [[ -n "$revision" ]]; then
  plutil -insert TerpPilotRevision -string "$revision" "$app/Contents/Info.plist"
  [[ "$(plutil -extract TerpPilotRevision raw "$app/Contents/Info.plist")" == "$revision" ]] || exit 1
fi
cp build/TerpPilot.icns "$app/Contents/Resources/TerpPilot.icns"
cp ../LICENSE ../NOTICE "$app/Contents/Resources/"
cp -R Support/fr.lproj "$app/Contents/Resources/"
strip -x "$app/Contents/MacOS/TerpPilot"

if [[ -n "${SIGN_ID:-}" ]]; then
  codesign --force --options runtime --timestamp --entitlements Support/TerpPilot.entitlements --sign "$SIGN_ID" "$app"
else
  codesign --force --options runtime --entitlements Support/TerpPilot.entitlements --sign - "$app"
fi
codesign --verify --strict "$app"

if (( dmg )); then
  stage="$(mktemp -d)"; trap 'rm -rf "$stage"' EXIT
  ditto "$app" "$stage/TerpPilot.app"; ln -s /Applications "$stage/Applications"
  hdiutil create -quiet -ov -volname TerpPilot -srcfolder "$stage" -format UDZO build/TerpPilot.dmg
  echo "Made build/TerpPilot.dmg"
fi
if (( install )); then
  to=/Applications/TerpPilot.app
  if [[ -e "$to" ]] && [[ "$(defaults read "$to/Contents/Info" CFBundleIdentifier 2>/dev/null)" != com.onlyterp.TerpPilot ]]; then echo "$to is another app. Nothing was installed."; exit 1; fi
  # The old one goes only when the new one is there and whole.
  new="/Applications/.TerpPilot.new.app"; old="/Applications/.TerpPilot.old.app"
  if [[ -e "$old" && ! -e "$to" ]]; then mv "$old" "$to"; fi          # the last time was cut off in the middle
  rm -rf "$new" "$old"; ditto "$app" "$new"; codesign --verify --strict "$new"
  if [[ -e "$to" ]]; then mv "$to" "$old"; fi
  mv "$new" "$to" || { [[ -e "$old" ]] && mv "$old" "$to"; exit 1; }
  rm -rf "$old"; echo "Installed $to"
fi
echo "Made $app"
