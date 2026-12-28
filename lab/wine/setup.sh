#!/bin/bash
# Runs most of TerpPilot's lab tests on this Linux container, with real Windows Python 3.11 under wine. About 2 minutes to set up.
# bash lab/wine/setup.sh ; then: wintest $PWD "digits_test.py" "chords_test.py words"
# Not there: UI Automation (names only), Chrome, Electron, OCR, audio, PowerShell. GitHub's Windows machines stay the real check.
set -e; ME=$(cd "$(dirname "$0")"; pwd); REPO=${1:-$(cd "$(dirname "$0")/../.."; pwd)}
dpkg --add-architecture i386; apt-get update -qq; apt-get install -y -qq wine64 wine unzip >/dev/null 2>&1
mkdir -p /opt/winpy /opt/wheels; cd /opt/winpy; curl -sSfL -o p.zip https://api.nuget.org/v3-flatcontainer/python/3.11.9/python.3.11.9.nupkg; unzip -q -o p.zip 'tools/*'
D="python3 -m pip download -q --only-binary=:all: --platform win_amd64 --python-version 3.11 --implementation cp"
(cd "$REPO"; $D -d /opt/wheels colorama -r lab/requirements.txt); rm -f /opt/wheels/{numpy,opencv,scikit_image}*
$D --no-deps -d /opt/wheels numpy==1.26.4 opencv-python-headless==4.10.0.84 scikit-image==0.24.0      # wine 9 lacks something newer numpy needs
S=/opt/winpy/tools/Lib/site-packages; mkdir -p $S; for w in /opt/wheels/*.whl; do unzip -q -o "$w" -d $S; done
cd $S; for d in *.data; do for s in purelib platlib; do [ -d "$d/$s" ] && cp -r "$d/$s/." .; done; done
cp "$ME/sitecustomize.py" .; mkdir -p comtypes/gen; touch comtypes/gen/__init__.py; cp "$ME/UIAutomationClient.py" comtypes/gen/
python3 - <<'P'
p='comtypes/client/_generate.py'; s=open(p).read()
s=s.replace("    if isinstance(tlib, str):\n        tlib_string = tlib\n","    if isinstance(tlib, str):\n        if tlib.lower() == 'uiautomationcore.dll':\n            from comtypes.gen import UIAutomationClient\n            return UIAutomationClient\n        tlib_string = tlib\n",1); open(p,'w').write(s)
P
install -m755 "$ME/winpy" "$ME/wintest" /usr/local/bin/
env -i HOME=/root PATH="$PATH" WINEDEBUG=-all WINEARCH=win64 WINEPREFIX=/opt/wineprefix timeout 60 /usr/lib/wine/wine64 wineboot -i >/dev/null 2>&1 || true
winpy -c "import sys;print(sys.version, sys.getwindowsversion())"
