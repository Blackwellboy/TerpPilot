"""How src/glyphs.npz was made: from which icon sets, what each of their icons is called, how it learnt, and how it is measured. Nobody needs this to run TerpPilot.

    python lab/glyphs_build.py FOLDER fetch       the icon sets, from npm
    python lab/glyphs_build.py FOLDER draw        every icon once, 64 pixels large, by @resvg/resvg-js
    python lab/glyphs_build.py FOLDER learn 0     one net, 20 rounds of a minute or two; then learn 1 for the other
    python lab/glyphs_build.py FOLDER write       src/glyphs.npz
    python lab/glyphs_build.py FOLDER measure     on the sets it never saw, as Chromium draws them, cut out by sight.things()

Needs npm, Playwright's Chromium, and "pip install jax" for learning only. BUILD is what it learns from, DEV what the thresholds were chosen on. TEST and FRESH were looked at
only to measure. (One rule, glyphs.alone(), came after TEST had been measured once. It was checked on DEV, and FRESH was added to measure it anew.)
Names are given by what an icon looks like in most programs: "strict" has to get that name, "loose" may get it or none, and any name for the rest is wrong.
"""
import base64, collections, glob, hashlib, io, json, os, re, subprocess, sys, time      # noqa
from pathlib import Path
import cv2, numpy as np
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]
import glyphs
WORK = sys.argv[1] if len(sys.argv) > 1 else "."; SETS = WORK + "/sets"
PACKAGES = ("lucide-static@1.96.0 @tabler/icons@3.62.0 bootstrap-icons@1.13.2 @material-design-icons/svg@0.14.15 @phosphor-icons/core@2.1.1 @fluentui/svg-icons@1.1.348 @mdi/svg@7.4.47 @carbon/icons@11.94.0 iconoir@7.12.2 "
            "ionicons@8.1.1 boxicons@2.1.4 eva-icons@1.1.3 @primer/octicons@19.44.0 heroicons@2.2.0 remixicon@4.9.1 @ant-design/icons-svg@4.6.0 @vscode/codicons@0.0.46-24 @fortawesome/fontawesome-free@7.3.1 "
            "teenyicons@0.4.1 grommet-icons@4.14.0 majesticons@2.1.3 @gravity-ui/icons@2.25.0 @siemens/ix-icons@4.0.1").split()


# ---- the sets, and what their icons are called ---------------------------------------
BUILD = "lucide tabler bootstrap material phosphor fluent mdi carbon iconoir".split()
DEV = "ionicons boxicons eva octicons".split()
TEST = "heroicons remix antd codicons fontawesome".split()
FRESH = "teeny grommet majest gravity siemens".split()
def g(p): return sorted(glob.glob(SETS + "/" + p))
def icons():
    out = []
    def add(s, files, f, style=lambda p: ""):
        for p in files:
            b = os.path.basename(p)[:-4]
            n = f(b)
            if n: out.append((s, n.lower().replace("_", "-"), style(p), p))
    par = lambda p: os.path.basename(os.path.dirname(p))
    add("lucide", g("lucide-static/package/icons/*.svg"), lambda b: b)
    add("tabler", g("tabler_icons/package/icons/*/*.svg"), lambda b: b, par)
    add("bootstrap", g("bootstrap-icons/package/icons/*.svg"), lambda b: re.sub("-fill$", "", b))
    add("material", g("material-design-icons_svg/package/*/*.svg"), lambda b: b, par)
    add("phosphor", g("phosphor-icons_core/package/assets/*/*.svg"), lambda b: re.sub("-(thin|light|bold|fill|duotone)$", "", b), par)
    def fl(b):
        m = re.fullmatch(r"(.*)_(\d+)_(regular|filled)", b)
        return m and m[2] in ("16", "20", "24") and m[1]
    add("fluent", g("fluentui_svg-icons/package/icons/*.svg"), fl, lambda p: "_".join(p[:-4].split("_")[-2:]))
    add("mdi", g("mdi_svg/package/svg/*.svg"), lambda b: re.sub("-outline$", "", b))
    add("carbon", g("carbon_icons/package/svg/32/*.svg"), lambda b: re.sub("--filled$", "", b))
    add("iconoir", g("iconoir/package/icons/*/*.svg"), lambda b: re.sub("-solid$", "", b), par)
    add("ionicons", g("ionicons/package/dist/svg/*.svg"), lambda b: re.sub("-(outline|sharp)$", "", b))
    add("boxicons", g("boxicons/package/svg/*/*.svg"), lambda b: re.sub("^bxl?s?-", "", b) , par)
    add("eva", g("eva-icons/package/*/svg/*.svg"), lambda b: re.sub("-outline$", "", b))
    add("octicons", g("primer_octicons/package/build/svg/*.svg"), lambda b: re.sub(r"(-fill)?-(12|16|24|48|96)$", "", b), lambda p: p[:-4].split("-")[-1])
    add("heroicons", g("heroicons/package/*/*/*.svg"), lambda b: b, lambda p: "/".join(p.split("/")[-3:-1]))
    add("remix", g("remixicon/package/icons/*/*.svg"), lambda b: re.sub("-(line|fill)$", "", b), par)
    add("antd", g("ant-design_icons-svg/package/inline-svg/*/*.svg"), lambda b: b, par)
    add("codicons", g("vscode_codicons/package/src/icons/*.svg"), lambda b: b)
    add("fontawesome", g("fortawesome_fontawesome-free/package/svgs/*/*.svg"), lambda b: b, par)
    add("teeny", g("teenyicons/package/*/*.svg"), lambda b: b, par)
    add("grommet", g("grommet-icons/package/img/*.svg"), lambda b: b)
    add("majest", g("majesticons/package/*/*.svg"), lambda b: re.sub("-line$", "", b), par)
    add("gravity", g("gravity-ui_icons/package/svgs/*.svg"), lambda b: re.sub("-fill$", "", b))
    add("siemens", g("siemens_ix-icons/package/svg/*.svg"), lambda b: re.sub("-filled$", "", b))
    return out


# strict
STRICT_NAMES = {
"close": "x close dismiss close--large close-large close-thick x-lg xmark times multiply cancel-x close-compact",
"menu": "menu bars bars-3 three-bars hamburger-menu list-ph",
"settings": "settings gear cog gear-six gear-fine settings-gear cog-6-tooth cog-8-tooth gear-wide-connected gear-wide setting settings-3 settings-5 gear-compact",
"search": "search magnify magnifying-glass search-alt search-2 search-large search-compact",
"plus": "plus add plus-lg plus-thick add--large add-large plus-small add-small add-compact",
"minus": "minus dash remove subtract dash-lg minus-thick subtract--large minus-small",
"back": "arrow-left chevron-left arrow-back chevron-back nav-arrow-left angle-left navigate-before arrow-back-ios arrow-back-ios-new keyboard-arrow-left arrow-left-long arrow-long-left arrow-small-left arrow-left-s arrow-narrow-left arrow--left arrow-left-thin arrow-left-short left arrow-ios-back arrow-left-tail arrow-left-thick long-arrow-left chevron--left arrow-left-bold chevron-left-compact",
"forward": "arrow-right chevron-right arrow-forward chevron-forward nav-arrow-right angle-right navigate-next arrow-forward-ios keyboard-arrow-right arrow-right-long arrow-long-right arrow-small-right arrow-right-s arrow-narrow-right arrow--right arrow-right-thin arrow-right-short right arrow-ios-forward arrow-right-tail arrow-right-thick long-arrow-right chevron--right arrow-right-bold chevron-right-compact",
"up": "arrow-up chevron-up arrow-upward nav-arrow-up angle-up expand-less keyboard-arrow-up arrow-up-long arrow-long-up arrow-small-up arrow-up-s arrow-narrow-up arrow--up arrow-up-thin arrow-up-short up arrow-ios-upward arrow-up-tail arrow-up-thick long-arrow-up chevron--up arrow-up-bold chevron-up-compact",
"down": "arrow-down chevron-down arrow-downward nav-arrow-down angle-down expand-more keyboard-arrow-down arrow-down-long arrow-long-down arrow-small-down arrow-down-s arrow-narrow-down arrow--down arrow-down-thin arrow-down-short down arrow-ios-downward arrow-down-tail arrow-down-thick long-arrow-down chevron--down arrow-down-bold chevron-down-compact",
"home": "home house home-2 home-alt home-simple home-simple-door house-simple house-line house-door home-variant home-3 home-4 home-5 home-6 home-7 home-8 home-9 home-smile home-smile-2 home-alt-slim home-alt-2 home-modern-x home-lg home-lg-alt house-chimney home-empty",
"bin": "trash trash-2 trash2 trash3 delete trash-can trash-simple bin trash-bin trash-alt delete-outline delete-bin delete-bin-2 delete-bin-3 delete-bin-4 delete-bin-5 delete-bin-6 delete-bin-7",
"edit": "pencil edit edit-2 edit-3 pen create pencil-simple edit-pencil edit-alt square-pen pen-line pencil-line pencil-simple-line note-pencil pencil-square edit-box pen-to-square pen-alt pen-clip pencil-alt lead-pencil edit-compact pen-box pen-square design-pencil",
"save": "save floppy-disk floppy device-floppy content-save floppy2 floppy-variant floppy-disk-back save-2 save-3",
"download": "download download-simple arrow-download download-2 file-download",
"upload": "upload upload-simple arrow-upload upload-2 file-upload arrow-up-tray",
"print": "print printer local-printshop",
"play": "play play-arrow player-play play--filled--alt play-large play-mini",
"pause": "pause player-pause debug-pause pause-large pause-mini",
"stop": "stop player-stop debug-stop stop--filled--alt stop-large stop-mini",
"next": "skip-forward skip-next skip-end player-skip-forward next skip--forward play-skip-forward step-forward forward-step skip--forward--solid skip-forward-mini",
"previous": "skip-back skip-previous skip-start skip-prev player-skip-back previous skip--back play-skip-back step-backward backward-step skip--back--solid skip-back-mini",
"volume": "volume-2 volume-up volume volume-high speaker-high speaker-2 sound-high volume-full speaker-wave volume--up--filled speaker-simple-high volume-medium unmute sound volume--up volume-down volume-low volume-1 speaker-low speaker-simple-low sound-low volume--down speaker-1 sound-min",
"muted": "volume-x volume-mute speaker-x speaker-slash speaker-simple-x speaker-simple-slash sound-off volume-off volume--mute speaker-mute speaker-off mute speaker-x-mark volume-xmark volume-times volume-3 muted",
"microphone": "mic microphone keyboard-voice mic-none mic-filled audio",
"camera": "camera photo-camera camera-alt camera2 video videocam video-camera camera-video device-camera-video camera-2 camera-3 video-on",
"star": "star star-outline star-border star-rate star-empty star-full grade star-s star-purple500 star-border-purple500",
"heart": "heart favorite favorite-border heart-straight heart-filled heart-3",
"bell": "bell notifications notification notifications-none bell-simple alert-fl notification-2 notification-3 notification-4",
"user": "user person user-round user-2 person-outline account user-circle-x person-2 user-alt user-3 user-large user-6",
"mail": "mail email envelope envelope-simple mail-outline",
"attach": "paperclip attach attach-file paper-clip attachment attach-2 paperclip-horizontal attachment-2 attach-compact",
"link": "link link-2 link-variant link-simple link-45deg insert-link link-horizontal link-simple-horizontal chain link-m link-alt links",
"copy": "copy content-copy copy-simple document-duplicate file-copy copy-alt file-copy-2 copy-2",
"refresh": "refresh refresh-cw refresh-ccw sync arrow-sync arrows-clockwise arrow-repeat reload arrows-counter-clockwise refresh-double cached autorenew arrow-clockwise rotate-cw arrow-path arrows-rotate arrow-rotate-right rotate-right-fa refresh-compact sync-compact sync-alt-fa refresh-double renew restart--no arrow-rotate-forward arrow-right-rotate",
"undo": "undo undo-2 arrow-undo undo-variant arrow-back-up undo-alt undo-action arrow-u-up-left arrow-uturn-left arrow-go-back",
"redo": "redo redo-2 arrow-redo redo-variant arrow-forward-up redo-alt redo-action arrow-u-up-right arrow-uturn-right arrow-go-forward",
"more": "ellipsis more-horizontal ellipsis-vertical more-vertical dots dots-vertical three-dots three-dots-vertical more-horiz more-vert dots-three dots-three-vertical dots-horizontal overflow-menu--horizontal overflow-menu--vertical ellipsis-horizontal ellipsis-h ellipsis-v dots-horizontal-rounded dots-vertical-rounded dots-three-outline dots-three-outline-vertical more more-2 kebab-horizontal",
"filter": "filter funnel filter-alt filter-list list-filter funnel-simple filter-variant filter-2 filter-3 filter-filled",
"calendar": "calendar calendar-days calendar-month calendar-today calendar-blank calendar-dots calendar-week calendar2 calendar3 calendar4 calendar-event calendar-date calendar-alt calendar-day calendar-number calendar-range calendar-clear calendar-2 calendar2-week calendar2-date calendar2-day calendar2-month calendar3-week calendar4-week calendar-date-range calendar2-event calendar4-event calendar-empty",
"lock": "lock lock-closed locked lock-simple lock-keyhole lock-key lock-2 lock-alt lock-laminated",
"eye": "eye visibility view eye-2",
"folder": "folder folder2 folder-simple file-directory folder-closed folder-open folder2-open folder--open file-directory-open folder-3 folder-2 folder-6 folder-5",
"send": "send send-horizontal paper-plane paper-plane-tilt paper-plane-right send-variant send--alt send-diagonal paper-airplane send-plane send-plane-2 telegram-x",
"share": "share-2 share-network share-variant share-social share-nodes share-alt share-android",
}
S = {k: set(v.split()) for k, v in STRICT_NAMES.items()}
# In these sets the word means something else: (set, name) -> what it really is, "" for none of ours, "?" for look away
X = {}
def x(s, names, to=""):
    for n in names.split(): X[s, n] = to
x("lucide", "share navigation send-horizontal-x"); x("lucide", "save", "save"); x("lucide", "remove delete"); x("lucide", "step-back step-forward", "?")
x("lucide", "volume volume-off", "?"); x("lucide", "undo-dot redo-dot"); x("lucide", "filter", "filter"); x("lucide", "list-filter", "filter"); x("lucide", "home", "home"); x("lucide", "calendar-range", "calendar"); x("lucide", "view"); x("lucide","unlock")
x("tabler", "navigation menu-order sound x-power-y send-2-x"); x("tabler", "share", "share"); x("tabler", "share-2 share-3"); x("tabler", "arrow-back arrow-forward"); x("tabler", "forms"); x("tabler", "link-off"); x("tabler", "menu menu-3 menu-4 menu-deep", "?"); x("tabler", "menu-2", "menu"); x("tabler", "rotate-clockwise reload", "refresh"); x("tabler", "volume-off", "muted"); x("tabler","volume-4","?"); x("tabler", "copy", "copy"); x("tabler","filter-2","filter")
x("bootstrap", "list", "menu"); x("bootstrap", "share", "share"); x("bootstrap", "volume-off", "?"); x("bootstrap", "send", "send"); x("bootstrap", "save save2"); x("bootstrap", "grade navigation"); x("bootstrap","filter","filter"); x("bootstrap", "back forward-x subtract link-45deg-x exclude")
x("material", "share", "share"); x("material", "forward undo-x navigation filter play-disabled next more view-x call-received"); x("material", "attachment", "attach"); x("material", "file-copy", "copy"); x("material", "volume-off", "muted"); x("material", "volume-mute", "?"); x("material", "menu", "menu"); x("material", "mail email", "mail"); x("material", "loop update", "?"); x("material", "person-2 person-3 person-4", "user"); x("material", "north", "up"); x("material", "south", "down"); x("material", "west", "back"); x("material", "east", "forward"); x("material","fiber-new article")
x("material", "home-filled", "home")
x("phosphor", "list", "menu"); x("phosphor", "share share-fat export"); x("phosphor", "speaker-none speaker-simple-none", "?"); x("phosphor", "notification"); x("phosphor", "subtract upload-x")
x("fluent", "alert", "bell"); x("fluent", "arrow-repeat-all", "?"); x("fluent", "share", ""); x("fluent", "volume next-frame"); x("fluent", "speaker-0", "?"); x("fluent","navigation","menu"); x("fluent","arrow-previous","previous"); x("fluent","arrow-next","next"); x("fluent","clear","?"); x("fluent","notepad-edit","?"); x("fluent","compose","edit")
x("mdi", "share send-x navigation more forward alert"); x("mdi", "volume-mute", "?"); x("mdi", "cogs", "?"); x("mdi", "attachment", "attach"); x("mdi", "undo redo", "ok"); x("mdi", "account", "user"); x("mdi","chevron-double-x"); x("mdi", "loop update", "?"); x("mdi","volume-medium volume-low", "volume"); x("mdi","trash-can delete delete-empty delete-variant", "bin"); x("mdi","square-edit-outline square-edit","edit"); x("mdi", "delete-circle", "?"); x("mdi","camera-iris")
x("carbon", "share", "?"); x("carbon", "add dash", "plus"); x("carbon", "dash menu-x next previous"); x("carbon", "next--filled previous--filled", ""); x("carbon", "error--x stop"); x("carbon", "arrow--up arrow--down", "ok"); x("carbon", "caret--left caret--right", "?"); x("carbon", "notification", "bell"); x("carbon", "restart reset", "?"); x("carbon", "delete", "?"); x("carbon", "send", "send"); x("carbon", "pen", "?"); x("carbon", "upload download", "ok"); x("carbon", "stop--filled--alt", "stop"); x("carbon","link","link"); x("carbon","subtract","minus"); x("carbon","audio audio-console")
x("iconoir", "share-android", "share"); x("iconoir", "delete-circle", "?"); x("iconoir", "forward undo-circle"); x("iconoir", "list", ""); x("iconoir", "redo undo", "ok"); x("iconoir","menu-scale","?"); x("iconoir", "settings", "settings"); x("iconoir","reports")
# --- not used to build it ---
x("ionicons", "share"); x("ionicons", "refresh reload sync", "refresh"); x("ionicons", "volume-off", "?"); x("ionicons", "sound add-x"); x("ionicons", "settings", "settings"); x("ionicons", "notifications", "bell"); x("ionicons", "alert menu-x"); x("ionicons", "stop", "stop"); x("ionicons","arrow-undo arrow-redo","?"); x("ionicons","duplicate","?")
x("boxicons", "share", ""); x("boxicons", "share-alt", "share"); x("boxicons", "volume", "?"); x("boxicons", "notification", "?"); x("boxicons", "arrow-back"); x("boxicons", "undo redo reply", "ok"); x("boxicons", "sync refresh", "ok"); x("boxicons", "search-alt search-alt-2", "search"); x("boxicons", "edit", "ok"); x("boxicons","trash-alt","bin"); x("boxicons","duplicate","?"); x("boxicons","link-alt","link"); x("boxicons","filter filter-alt","ok"); x("boxicons", "book pen", "?"); x("boxicons", "left-arrow-alt", "back"); x("boxicons", "right-arrow-alt", "forward"); x("boxicons", "up-arrow-alt", "up"); x("boxicons", "down-arrow-alt", "down"); x("boxicons","link link-external","ok")
x("eva", "share", "share"); x("eva", "navigation navigation-2"); x("eva", "volume-off", "muted"); x("eva", "volume-mute", "?"); x("eva","menu-2","?"); x("eva","settings-2","settings"); x("eva","alert"); x("eva","edit-2","edit"); x("eva","undo","ok"); x("eva","arrow-ios-back","back"); x("eva","attach-2","attach"); x("eva","more-horizontal more-vertical","more"); x("eva","person","user")
x("octicons", "share alert skip stop filter"); x("octicons", "filter", "filter"); x("octicons", "undo redo", "ok"); x("octicons", "video", "?"); x("octicons", "upload download", "ok"); x("octicons", "no-entry"); x("octicons", "duplicate", "?"); x("octicons","kebab-horizontal ellipsis","?"); x("octicons","circle x","ok"); x("octicons","bookmark"); x("octicons","mention"); x("octicons","kebab-horizontal","more")
# --- the ones it is measured on; written before the first measurement ---
x("heroicons", "bars-3-bottom-left bars-3-bottom-right bars-2 bars-4", "?"); x("heroicons", "arrow-down-tray", "download"); x("heroicons", "arrow-up-tray", "upload"); x("heroicons", "share", "share"); x("heroicons", "forward backward"); x("heroicons", "home-modern", "?"); x("heroicons","speaker-wave","volume"); x("heroicons","x-mark","close"); x("heroicons", "arrow-uturn-left", "undo"); x("heroicons", "arrow-uturn-right", "redo"); x("heroicons","document-duplicate square-2-stack","?"); x("heroicons","document-duplicate","copy")
x("remix", "share", "?"); x("remix", "share-2"); x("remix", "delete-back"); x("remix", "menu", "menu"); x("remix", "menu-2 menu-3 menu-4 menu-5", "?"); x("remix", "settings settings-2 settings-4 settings-6", "settings"); x("remix", "settings-3 settings-5", "settings"); x("remix", "loop-left loop-right", "refresh"); x("remix", "mail-send", "?"); x("remix", "stop", "stop"); x("remix", "notification-badge", "?"); x("remix", "links", "?"); x("remix", "account-circle", "?"); x("remix", "alert audio more-x forward"); x("remix","link link-m","link"); x("remix","send-ins","?"); x("remix","more more-2","more"); x("remix", "user-4 user-5", "user"); x("remix","vidicon vidicon-2","camera"); x("remix","home-office","home"); x("remix","subtract","minus"); x("remix","video","?"); x("remix","volume-off-vibrate","?"); x("remix","heart-2","heart"); x("remix","eye-close"); x("remix","edit-circle","?"); x("remix","pen-nib","?"); x("remix","play-reverse"); x("remix","folder-4 folder-7","?")
x("antd", "stop"); x("antd", "forward backward"); x("antd", "alert notification"); x("antd", "step-forward", "next"); x("antd", "step-backward", "previous"); x("antd", "sync reload", "refresh"); x("antd", "redo", "?"); x("antd", "undo", "?"); x("antd", "share-alt", "share"); x("antd", "menu", "menu"); x("antd", "bars", "?"); x("antd", "caret-right", "?"); x("antd", "audio", "microphone"); x("antd", "copy", "copy"); x("antd","down up left right","ok"); x("antd","rotate-left rotate-right"); x("antd","edit form","edit"); x("antd","filter","filter"); x("antd","x")
x("codicons", "share"); x("codicons", "skip next"); x("codicons", "clippy", "?"); x("codicons", "remove", "minus"); x("codicons", "redo", "redo"); x("codicons", "discard", "undo"); x("codicons", "sync refresh", "refresh"); x("codicons", "debug-restart", "?"); x("codicons", "forward"); x("codicons", "account", "?"); x("codicons", "settings", "?"); x("codicons", "mute", "muted"); x("codicons", "desktop-download", "?"); x("codicons", "chrome-close", "close"); x("codicons", "chrome-minimize", "minus"); x("codicons", "list-flat list-selection three-bars", "?"); x("codicons","menu","menu"); x("codicons","debug-continue debug-continue-small run", "?"); x("codicons","kebab-vertical","more"); x("codicons", "gripper"); x("codicons","file-media"); x("codicons","lock-small","lock"); x("codicons","view")
x("fontawesome", "share share-from-square"); x("fontawesome", "x multiply", "close"); x("fontawesome", "minus subtract", "minus"); x("fontawesome", "trash trash-can trash-alt", "bin"); x("fontawesome", "volume-off", "?"); x("fontawesome", "undo undo-alt rotate-left rotate-back rotate-backward arrow-rotate-left arrow-rotate-back arrow-rotate-backward arrow-left-rotate", "?"); x("fontawesome", "redo redo-alt rotate-right rotate-forward", "?"); x("fontawesome", "sync sync-alt refresh rotate arrows-rotate", "refresh"); x("fontawesome", "forward backward save-x"); x("fontawesome", "reply mail-reply mail-forward"); x("fontawesome","sort-up sort-down","?"); x("fontawesome","circle-user user-circle","?"); x("fontawesome","link chain","link"); x("fontawesome","list"); x("fontawesome","ios"); x("fontawesome","magnifying-glass","search"); x("fontawesome","upload download","ok"); x("fontawesome","arrow-up-from-bracket","?"); x("fontawesome","step-forward forward-step","next"); x("fontawesome","step-backward backward-step","previous"); x("fontawesome","video video-camera","camera"); x("fontawesome","gears cogs","?"); x("fontawesome","bars navicon","menu"); x("fontawesome","camera-retro","camera"); x("fontawesome","square-share-nodes share-alt-square","?"); x("fontawesome","sliders"); x("fontawesome","microphone-alt microphone-lines","microphone"); x("fontawesome","clone","copy"); x("fontawesome","calendar-day calendar-week","calendar"); x("fontawesome","circle-play","?")

x("material", "camera arrow-left arrow-right", "?"); x("lucide", "person", "?"); x("phosphor", "person"); x("phosphor","chevron","");
x("fontawesome", "person", "?"); x("remix", "speaker-2"); x("tabler", "notification"); x("mdi", "angle-right"); x("fluent", "arrow-forward"); x("material", "filter-2 filter-3")
x("tabler", "file-download file-upload", "?"); x("mdi", "file-download file-upload", "?"); x("remix", "file-download file-upload", "?"); x("fontawesome", "file-download file-upload", "?")
x("fontawesome", "remove", "close"); x("remix", "settings settings-6 bell refresh home-office arrow-left-s arrow-right-s arrow-up-s arrow-down-s", "?"); x("codicons", "person debug-stop", "?"); x("antd", "muted dash", "?")
x("iconoir", "x design-pencil undo-action redo-action", "?"); x("carbon", "account person folder--open"); x("carbon", "menu", "?"); x("tabler", "lock-key"); x("fluent", "calendar-today", "?")
x("bootstrap", "skip-forward skip-backward", "?"); x("mdi", "skip-forward skip-backward step-forward step-backward arrow-u-up-left arrow-u-up-right delete-variant delete-empty mail volume-low", "?"); x("mdi", "speaker-off"); x("phosphor", "video")
x("eva", "arrow-left arrow-right arrow-up arrow-down", "?"); x("ionicons", "trash-bin", "?")
x("fontawesome", "window-minimize folder-blank", "ok"); x("antd", "line", "?"); x("codicons", "debug-start run-compact", "play")
# --- a second lot that it is measured on, chosen after the first; labels written before measuring ---
for n, to in dict(close="close", add="plus", down="down", up="up", next="forward", previous="back", trash="bin", view="eye", lock="lock", calendar="calendar", edit="edit", filter="filter", refresh="refresh", search="search", upload="upload", folder="folder").items(): x("grommet", "form-" + n, to)
for n, to in {"link-next": "forward", "link-previous": "back", "link-up": "up", "link-down": "down", "form-next-link": "forward", "form-previous-link": "back", "next": "forward", "previous": "back", "home-option": "home", "home-rounded": "home", "mail-option": "mail", "settings-option": "settings", "share-option": "share", "upload-option": "upload", "download-option": "download", "chapter-next": "next", "chapter-previous": "previous"}.items(): x("grommet", n, to)
x("grommet", "clone clear refresh sync x settings linkedin caret-next caret-previous share-rounded link-top link-bottom return", "?"); x("grommet", "share")
x("teeny", "sound-on", "volume"); x("teeny", "anti-clockwise", "?"); x("teeny", "volume-3", "?"); x("teeny","folder-x"); x("teeny","share")
x("majest", "settings-cog", "settings"); x("majest", "edit-pen-2 edit-pen-4", "edit"); x("majest", "more-menu more-menu-vertical", "more"); x("majest", "forward-end-circle backward-start-circle", "?"); x("majest","share")
x("gravity", "arrow-shape-down arrow-shape-left arrow-shape-right arrow-shape-up nut-hex minus-shape plus-shape xmark-shape chevron-down-wide chevron-up-wide arrow-rotate-left arrow-uturn-ccw-left arrow-uturn-cw-right arrow-chevron-down arrow-chevron-left arrow-chevron-right arrow-chevron-up volume-off arrow-down-from-line arrow-shape-down-to-line arrow-shape-up-from-line arrow-shape-up-to-line", "?"); x("gravity", "arrows-rotate-left arrows-rotate-right", "refresh"); x("gravity", "magnifier", "search")
x("siemens", "cogwheel", "settings"); x("siemens", "trashcan", "bin"); x("siemens", "e-mail", "mail"); x("siemens", "disk", "save"); x("siemens", "more-menu", "more"); x("siemens", "app-menu alarm-bell undo-x ink-pen navigation-left navigation-right navigation context-menu", "?"); x("siemens", "lock-key"); x("siemens","skip","next")
x("grommet", "home-option"); x("gravity", "delete"); x("teeny", "pen left right up down attachment", "?"); x("grommet", "save chapter-next chapter-previous download-option upload-option", "?")
x("siemens", "skip sound-mute", "?"); x("siemens", "sound-loud sound-quiet", "volume")
OUTLINED = {("heroicons", "stop", "24/outline")}        # an empty square is a tick box as well
ENC = r"(circle|square|box|sq|rectangle|round|hexagon|octagon|btn|large|small|mini|bold|outline|filled|alt|fill|solid|variant|heavy|light)"
LOOSE_NAMES = {"close": "x close dismiss cancel times xmark delete error", "plus": "plus add new control-point", "minus": "minus dash subtract remove", "back": "arrow-left chevron-left caret-left left arrow-back caret-back chevron-back back triangle-left arrow-drop-left left-arrow", "forward": "arrow-right chevron-right right arrow-forward chevron-forward caret-forward caret-right triangle-right arrow-drop-right right-arrow",
 "up": "arrow-up chevron-up caret-up up upward triangle-up arrow-drop-up menu-up up-arrow sort-up", "down": "arrow-down chevron-down caret-down down downward triangle-down arrow-drop-down menu-down down-arrow expand sort-down",
 "play": "play play-back-x run", "pause": "pause", "stop": "stop record-stop square-x", "next": "skip-forward skip-next skip-end next play-skip-forward step-forward forward-step track-next", "previous": "skip-back skip-previous skip-start previous play-skip-back skip-backward step-back step-backward track-prev",
 "user": "user person account profile user-square account-x user-round user-tie person-standing contact contacts", "star": "star star-four star-x hotel-class", "heart": "heart", "settings": "settings cog gear cogs gears settings-applications", "search": "search magnify pageview zoom find", "download": "download arrow-down-tray cloud-download download-cloud cloud-arrow-down document-arrow-down file-arrow-down file-download folder-download folder-arrow-down inbox-arrow-down tray-arrow-down arrow-down-to-line arrow-down-to-bracket download-for-offline save-alt system-update-alt system-update get-app cloud--download document--download archive-down import arrow-collapse-down inbox-down file-down folder-down circle-down",
 "upload": "upload cloud-upload upload-cloud cloud-arrow-up document-arrow-up file-arrow-up file-upload folder-upload folder-arrow-up tray-arrow-up arrow-up-from-line cloud--upload backup publish-x arrow-up-tray file-up folder-up", "more": "more ellipsis dots-three dots more-horiz more-vert pending three-dots dots-horizontal dots-vertical kebab message-dots ellipsis-horizontal ellipsis-vertical",
 "menu": "menu list hamburger align-justify reorder text-align-justify justify format-align-justify density-medium drag-handle view-headline equal reorder-horizontal menu-app dehaze text--align--justify re-order grip-lines grip-horizontal bars bars-4 list-ul format-list-bulleted-x", "edit": "edit pencil pen edit-note border-color draw mode mode-edit note-edit file-edit drive-file-rename-outline highlight rename pencil-ruler-x edit-content text-edit write signature note-pencil file-pen file-signature", "mail": "mail envelope email markunread mail-unread gmail", "calendar": "calendar event date-range today insert-invitation calendar-x-x event-note schedule-x calendar-ltr calendar-rtl calendar-template calendar-view-month calendar-view-week calendar-view-day calendar-text", "folder": "folder folder-special folders folder-root archive-x folder-multiple", "lock": "lock lock-outline https encryption password-lock lock-person lock-access lock-password lock-key", "bin": "trash delete delete-forever delete-sweep trash-x trash-off-x bin recycle-bin recycling-bin garbage", "copy": "copy duplicate file-multiple document-multiple library content-duplicate document-copy file-copy copies files folder-copy copy-all stack-x layers-intersect-x square-multiple tab-multiple window-multiple box-multiple filter-none checkbox-multiple-blank square-stack square-on-square squares squares-stack cards note-stack restore window-restore chrome-restore",
 "refresh": "refresh sync renew update loop reload cached autorenew restart restart-alt rotate-cw repeat change-circle arrows-clockwise rotate rotate-right rotate-clockwise arrow-clockwise recycle redo reset arrow-repeat-all rotate--clockwise update-now rotate-2 clockwise", "undo": "undo rotate-ccw arrow-counterclockwise restore history-x rotate-left arrow-counter-clockwise replay corner-up-left arrow-turn-back rotate-counter-clockwise restart rotate--counterclockwise rotate-2 rotate step-back reset arrow-hook-up-left arrow-u-down-left arrow-turn-up-left arrow-return-left arrow-hook-down-left u-turn-left", "redo": "redo rotate-cw arrow-turn-forward rotate-right corner-up-right rotate-clockwise reload refresh arrow-clockwise arrow-hook-up-right arrow-u-down-right arrow-turn-up-right arrow-return-right arrow-hook-down-right u-turn-right",
 "volume": "volume speaker sound volume-off volume-mute speaker-none", "muted": "volume-off volume-mute volume-variant-off sound-off no-sound speaker-none volume-cross", "microphone": "mic microphone microphone-stage mic-vocal", "camera": "camera camera-enhance photo-camera camera-plus-x camera-retro linked-camera party-mode video videocam video-camera camera-reels camera-movie video-chat-x movie camera-flip-x camera-rear camera-front", "bell": "bell notification notifications bell-ring bell-ringing notifications-active circle-notifications bell-dot bell-badge alert-badge bell-notification notification-unread add-alert-x bell-electric room-service-x alert-on alert-urgent notification-active notification--new", "eye": "eye visibility view preview remove-red-eye eye-check-x eye-tracking-x", "send": "send paper-plane telegram-plane telegram telegram-logo send-to paper-airplane telegram-app logo-telegram schedule-send brand-telegram send-clock", "share": "share share-2 share-alt share-nodes share-network share-variant share-android graph hub network-x share-knowledge share-social", "attach": "attach paperclip attachment attach-text clip", "link": "link link-variant link-intact insert-link add-link-x link-multiple hyperlink chain", "home": "home house cottage home-filled-x other-houses home-garage-x warehouse-x home-roof home-city home-modern home-variant garage-home gite real-estate-agent-x home-work house-user home-user", "filter": "filter funnel filter-list sort filter-alt filter-x-x list-filter filter-list-circle sort-x sort-descending sort-ascending sort-amount-down sort-amount-up"}
for k, v in {"back": "arrow-big-left arrow-big-left-line arrow-big-left-lines arrow-left-dashed arrow-narrow-left-dashed menu-left ios-arrow ios-arrow-ltr keyboard-backspace ios-chevron-left",
 "forward": "arrow-big-right arrow-big-right-line arrow-big-right-lines arrow-right-dashed arrow-narrow-right-dashed menu-right ios-chevron-right arrow-right-alt",
 "up": "arrow-big-up arrow-big-up-line arrow-big-up-lines arrow-up-dashed arrow-narrow-up-dashed keyboard-control-key control apple-keyboard-control caret-sort-up caret--sort--up chevron--sort--up arrow-sort-up keyboard-shift keyboard-caps-lock",
 "down": "arrow-big-down arrow-big-down-line arrow-big-down-lines arrow-down-dashed arrow-narrow-down-dashed caret--sort--down chevron--sort--down arrow-sort-down",
 "close": "clear misuse", "user": "perm-identity", "plus": "cross medical-cross local-hospital hospital plus-medical cross-plus", "folder": "folder-blank", "minus": "window-minimize line horizontal-rule line-horizontal-1 horizontal-line--solid indeterminate-check-box",
 "download": "arrow-to-bottom move-to-bottom arrow-line-down arrow-bar-down arrow-down-bar vertical-align-bottom arrow-bar-to-down arrow-to-down arrow-down-to-dot", "upload": "arrow-to-top move-to-top arrow-line-up arrow-bar-up arrow-up-bar vertical-align-top arrow-bar-to-up arrow-export-up arrow-up-to-line arrow-collapse-up", "eye": "show show-alt", "edit": "compose note-edit", "mail": "unread mark-email-unread",
 "menu": "line-horizontal-3 list-bullets", "send": "send-horizonal"}.items(): LOOSE_NAMES[k] = LOOSE_NAMES.get(k, "") + " " + v
SYN = {k: set(LOOSE_NAMES.get(k, "").split()) for k in S}
def base(n):
    n = re.sub(r"-(circle|square)-", "-", n.replace("--", "-"))
    while True:
        m = re.sub(rf"(^{ENC}-)|(-{ENC}$)|(-\d+$)", "", n)
        if m == n or not m: return n
        n = m
def label(s, n):
    """(the name, or "" for none), and the names that would be right too."""
    if n.endswith("-rtl"): return None, set()
    got = X.get((s, n))
    b = base(n)
    ok = {k for k in S if n in S[k] or b in S[k] or n in SYN[k] or b in SYN[k]}
    if got == "?": return None, ok | {"*"}
    if got not in (None, "ok"): return got, ({got} | ok if got else ok)
    if (s, n) in X and got == "": return "", ok
    hit = [k for k in S if n in S[k]]
    if len(hit) == 1: return hit[0], ok | {hit[0]}
    if ok: return None, ok            # one of ours in a circle, or so close that either is right
    return "", set()


# ---- pictures to learn from --------------------------------------------------------------
NAMES = [""] + list(S)
cv2.setNumThreads(1)
def load(sets):
    A, T, W = [], [], []            # picture, set of right answers as a mask, kind
    for s in sets:
        z = np.load(f"{WORK}/big_{s}.npz")
        for a, n, st in zip(z["a"], z["n"], z["st"]):
            l, ok = label(s, n); m = np.zeros(len(NAMES), bool)
            if a.max() < 100: continue
            if l == "stop" and a[28:36, 28:36].mean() < 128: l, ok = None, {"stop"}
            if l is None:
                if "*" in ok and len(ok) == 1: continue
                m[0] = 1
                for k in ok - {"*"}: m[NAMES.index(k)] = 1
                k = 2
            elif l == "": m[0] = 1; k = 0
            else: m[NAMES.index(l)] = 1; k = 1
            A.append(a); T.append(m); W.append((k, s, n, st))
    return np.array(A), np.array(T), W
def colours(r):
    while True:
        k = r.random()
        if k < .3: bg = np.full(3, r.integers(225, 256))
        elif k < .6: bg = np.full(3, r.integers(0, 70)) + r.integers(0, 12, 3)
        else: bg = r.integers(0, 256, 3)
        fg = np.full(3, r.integers(0, 256)) if r.random() < .6 else r.integers(0, 256, 3)
        if np.abs(fg.astype(int) - bg).max() > 60: return fg.astype(np.float32), bg.astype(np.float32)
def alpha(a, s, r):
    """The icon s pixels large, not always on whole pixels."""
    f = s / 64; d = r.random(2) if r.random() < .5 else np.zeros(2)
    if f < 1: a = cv2.GaussianBlur(a, (0, 0), max(.01, .42 / f * .75)) if r.random() < .4 else a
    k = int(np.ceil(s)) + 1
    if d.any():
        M = np.float32([[1, 0, d[0] / f], [0, 1, d[1] / f]]); a = cv2.warpAffine(cv2.copyMakeBorder(a, 0, 8, 0, 8, cv2.BORDER_CONSTANT), M, (72, 72)); a = a[:64 + int(np.ceil(1 / f)) if f < 1 else 66, :]; a = a[:, :a.shape[0]]
    n = max(6, round(a.shape[0] * f))
    return cv2.resize(a, (n, n), interpolation=cv2.INTER_AREA if f < 1 else cv2.INTER_LINEAR).astype(np.float32) / 255
def sample(a, r, other=None, frame=.18):
    """-> 32 x 32, or None"""
    s = r.integers(12, 49) if r.random() < .5 else r.choice([12, 14, 16, 16, 16, 18, 20, 20, 24, 24, 32])
    al = alpha(a, s, r); n = al.shape[0]; fg, bg = colours(r)
    if r.random() < .12: al = np.clip(al * r.uniform(1.1, 1.8), 0, 1)
    framed = r.random() < frame
    pad = int(r.integers(4, 9)) if not framed else int(n * r.uniform(.3, .8)) + 5
    pw = pad + (int(n * r.uniform(0, .4)) if framed and r.random() < .3 else 0)
    H, W = n + 2 * pad, n + 2 * pw
    al = cv2.copyMakeBorder(al, pad, pad, pw, pw, cv2.BORDER_CONSTANT)
    img = np.empty((H, W, 3), np.float32); img[:] = bg
    if framed:
        fr, out = colours(r)[0], colours(r)[0]; img[:] = out
        x0, y0, x1, y1 = 4, 4, W - 5, H - 5; line = r.random() < .5; rad = r.choice([0, 3, 6, 99]); rad = int(min(rad, (x1 - x0) // 2, (y1 - y0) // 2))
        m = np.zeros((H, W), np.uint8)
        cv2.rectangle(m, (x0 + rad, y0), (x1 - rad, y1), 255, -1); cv2.rectangle(m, (x0, y0 + rad), (x1, y1 - rad), 255, -1)
        for cx in (x0 + rad, x1 - rad):
            for cy in (y0 + rad, y1 - rad): cv2.circle(m, (cx, cy), rad, 255, -1, cv2.LINE_AA)
        if line:
            e = m - cv2.erode(m, np.ones((3, 3), np.uint8)); img[:] = bg; img += (fr - img) * (e[..., None] / 255)
        else: img += (bg - img) * (m[..., None] / 255)
        box = [x0, y0, x1 + 1, y1 + 1]
    else:
        ys, xs = np.nonzero(al.max(1) > .25)[0], np.nonzero(al.max(0) > .25)[0]
        if not len(ys): return None
        box = [xs[0], ys[0], xs[-1] + 1, ys[-1] + 1]
    img += (fg - img) * al[..., None]
    if r.random() < .15: img += r.normal(0, r.uniform(1, 6), img.shape)
    img = np.clip(img, 0, 255).astype(np.uint8)
    if r.random() < .08: img = cv2.imdecode(cv2.imencode(".jpg", img, [1, int(r.integers(60, 95))])[1], 1)
    e = r.integers(-1, 4, 4) if not framed else r.integers(0, 2, 4)
    return glyphs.drawn(img, (box[0] - e[0], box[1] - e[1], box[2] + e[2], box[3] + e[3]))
FONTS = [f for f in glob.glob("/usr/share/fonts/**/*.ttf", recursive=True) if "moji" not in f]
def junk(A, r):
    """What is no icon: letters, bits of icons, two at once, plain shapes, pieces of pictures."""
    k = r.random(); c = np.zeros((64, 64), np.uint8)
    if k < .3:
        t = "".join(r.choice(list("ABCDEFGHIJKLMNOPQRSTUWYZabcdefghijkmnopqrstuwyz0123456789?!&%$@#"), r.choice([1, 1, 2, 2, 3])))
        from PIL import Image, ImageDraw, ImageFont
        im = Image.new("L", (64, 64)); f = ImageFont.truetype(str(r.choice(FONTS)), int([0, 56, 40, 28][len(t)])); ImageDraw.Draw(im).text((32, 32), t, 255, font=f, anchor="mm"); c = np.array(im)
    elif k < .55:           # a part of an icon
        a = A[r.integers(len(A))]; ys, xs = np.nonzero(a.max(1) > 90)[0], np.nonzero(a.max(0) > 90)[0]
        if len(ys) < 12 or len(xs) < 12: return None
        a = a[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]; h, w = a.shape; f = r.uniform(.35, .7)
        side = r.integers(4); a = [a[:, :int(w * f)], a[:, int(w * (1 - f)):], a[:int(h * f)], a[int(h * (1 - f)):]][side]
        c = cv2.copyMakeBorder(a, 0, 64 - a.shape[0], 0, 64 - a.shape[1], cv2.BORDER_CONSTANT)
    elif k < .75:           # two that touch
        a, b = A[r.integers(len(A))], A[r.integers(len(A))]; a, b = cv2.resize(a, (31, 31), interpolation=cv2.INTER_AREA), cv2.resize(b, (31, 31), interpolation=cv2.INTER_AREA)
        if r.random() < .8: c[16:47, :31], c[16:47, 33:] = a, b
        else: c[:31, 16:47], c[33:, 16:47] = a, b
    elif k < .9:
        v = 255; t = int(r.integers(2, 7)); p = r.integers(2, 30, 2); q = r.integers(34, 62, 2)
        f = -1 if r.random() < .4 else t; z = r.integers(5)
        if z == 0: cv2.rectangle(c, p.tolist(), q.tolist(), v, t)
        elif z == 1: cv2.circle(c, (32, 32), int(r.integers(8, 30)), v, f, cv2.LINE_AA)
        elif z == 2: cv2.ellipse(c, (32, 32), (int(r.integers(10, 30)), int(r.integers(6, 30))), int(r.integers(180)), 0, int(r.integers(90, 361)), v, t, cv2.LINE_AA)
        elif z == 3: cv2.polylines(c, [r.integers(4, 60, (int(r.integers(3, 7)), 2)).astype(np.int32)], bool(r.integers(2)), v, t, cv2.LINE_AA)
        else: cv2.fillPoly(c, [r.integers(4, 60, (int(r.integers(4, 7)), 2)).astype(np.int32)], v, cv2.LINE_AA)
    else:
        n = int(r.integers(3, 12)); g = cv2.resize(r.random((n, n)).astype(np.float32), (64, 64), interpolation=cv2.INTER_CUBIC); c = (np.clip(g, 0, 1) * 255).astype(np.uint8)
    return c


def shard(seed, count, net=None):
    """Pictures and their right answers. net: only what that one still gets wrong or half wrong."""
    r = np.random.default_rng(seed); A, T, W = load(BUILD); kind = np.array([w[0] for w in W]); pos, neg, loose = (np.nonzero(kind == i)[0] for i in (1, 0, 2))
    of = T[pos].argmax(1); p = 1 / np.sqrt(np.bincount(of, minlength=len(NAMES))[of]); p = np.cumsum(p / p.sum()); p[-1] = 1; none = np.eye(len(NAMES), dtype=bool)[0]; X, Y = [], []
    while len(X) < count:
        z = r.random(); i = pos[np.searchsorted(p, r.random())] if z < .36 else neg[r.integers(len(neg))] if z < .84 else loose[r.integers(len(loose))] if z < .91 else -1
        a = junk(A, r) if i < 0 else A[i]; x = None if a is None else sample(a, r)
        if x is None: continue
        y = T[i] if i >= 0 else none
        if net is None or (plain(net, x) * y).sum() < .93: X.append((x * 255).astype(np.uint8)); Y.append(y)
    return np.array(X), np.array(Y)


# ---- learning -----------------------------------------------------------------------------
CHANNELS = [1, 16, 24, 40, 64]; WIDE = 96
def init(k):
    p = {}; r = np.random.default_rng(k)
    for i in range(4): p[f"c{i}"] = r.normal(0, (2 / (9 * CHANNELS[i])) ** .5, (3, 3, CHANNELS[i], CHANNELS[i + 1])).astype(np.float32); p[f"b{i}"] = np.zeros(CHANNELS[i + 1], np.float32)
    p["f0"] = r.normal(0, (2 / (CHANNELS[4] * 16)) ** .5, (CHANNELS[4] * 16, WIDE)).astype(np.float32); p["g0"] = np.zeros(WIDE, np.float32)
    p["f1"] = r.normal(0, .02, (WIDE, 46)).astype(np.float32); p["g1"] = np.zeros(46, np.float32); return p
def plain(p, x):
    e = np.asarray(look(p, x[None]))[0]; e = np.exp(e - e.max()); return e / e.sum()
def look(p, x, key=None):
    import jax
    x = x[..., None]
    for i in range(4):
        s = 1 if i == 0 else 2
        x = jax.nn.relu(jax.lax.conv_general_dilated(x, p[f"c{i}"], (s, s), ((1, 1), (1, 1)), dimension_numbers=("NHWC", "HWIO", "NHWC")) + p[f"b{i}"])
    x = x.reshape(len(x), -1)
    if key is not None: k1, key = jax.random.split(key); x = x * jax.random.bernoulli(k1, .85, x.shape) / .85
    x = jax.nn.relu(x @ p["f0"] + p["g0"])
    if key is not None: x = x * jax.random.bernoulli(key, .8, x.shape) / .8
    return x @ p["f1"] + p["g1"]
def loss(p, x, y, key):
    import jax, jax.numpy as jnp
    lp = jax.nn.log_softmax(look(p, x, key)); l = -jax.nn.logsumexp(jnp.where(y, lp, -1e9), 1)
    return jnp.mean(l)
def step(p, m, v, t, x, y, key, lr):
    import jax, jax.numpy as jnp
    l, g = jax.value_and_grad(loss)(p, x, y, key)
    m = jax.tree.map(lambda a, b: .9 * a + .1 * b, m, g); v = jax.tree.map(lambda a, b: .999 * a + .001 * b * b, v, g)
    p = jax.tree.map(lambda a, b, c: a - lr * (b / (1 - .9 ** t) / (jnp.sqrt(c / (1 - .999 ** t)) + 1e-8) + 1e-2 * a), p, m, v)
    return p, m, v, l


def learn(which):
    import jax
    p = init(which + 1); m = {k: np.zeros_like(a) for k, a in p.items()}; v, t, go = dict(m), 0, jax.jit(step); key = jax.random.key(which); r = np.random.default_rng(which); shards = []
    for turn, rate in enumerate([2e-3] * 11 + [1.5e-3] * 2 + [1e-3] * 3 + [4e-4] * 2 + [2e-4] * 2):
        if turn < 5: shards.append(shard(10 * which + turn, 60000))
        elif turn in (6, 8, 10, 12): shards += [shard(100 + 10 * which + turn, 7000, p)] * 2         # what it finds hard, twice
        X, Y = (np.concatenate([s[k] for s in shards]) for k in (0, 1)); L = []
        for _ in range(280):
            i = r.integers(len(X), size=256); t += 1; p, m, v, l = go(p, m, v, t, X[i].astype(np.float32) / 255, Y[i], jax.random.fold_in(key, t), rate); L.append(l)
        print(turn, "loss", round(float(np.mean(L)), 3), flush=True)
    np.savez(f"{WORK}/net{which}.npz", **p)


def write():
    out = dict(names=np.array(" ".join(NAMES[1:])))
    for i in range(2):
        for k, a in np.load(f"{WORK}/net{i}.npz").items():
            if a.ndim == 1: out[f"{k}_{i}"] = a.astype(np.float16); continue
            s = np.abs(a).reshape(-1, a.shape[-1]).max(0) / (20 if k == "f0" else 63 if k == "c3" else 127) + 1e-9          # the large ones coarser: they pack better and lose nothing that can be measured
            out[f"{k}_{i}"] = np.round(a / s).astype(np.int8).reshape(-1, a.shape[-1]); out[f"s{k}_{i}"] = s.astype(np.float32)
    np.savez_compressed(ROOT / "src/glyphs.npz", **out)


# ---- getting and drawing -----------------------------------------------------------------
def fetch():
    for p in PACKAGES:
        to = Path(SETS, re.sub(r"(?<=.)@.*", "", p).strip("@").replace("/", "_")); to.mkdir(parents=True, exist_ok=True)
        f = subprocess.run(["npm", "pack", "--silent", "--pack-destination", str(to), p], capture_output=True, encoding="utf-8", check=True, shell=os.name == "nt").stdout.strip()
        subprocess.run(["tar", "xzf", f, "package"], cwd=to, check=True)


RESVG = r"""const { Resvg } = require('@resvg/resvg-js'), fs = require('fs')
const [, , list, out, size] = process.argv, S = +size
const files = fs.readFileSync(list, 'utf8').trim().split('\n'), buf = Buffer.alloc(files.length * S * S)
let bad = 0
files.forEach((f, i) => { try {
  let t = fs.readFileSync(f, 'utf8'); if (!/xmlns=/.test(t)) t = t.replace('<svg', '<svg xmlns="http://www.w3.org/2000/svg"'); const vb = /viewBox=["']([^"']+)/.exec(t), v = vb ? vb[1].trim().split(/[\s,]+/).map(Number) : [0, 0, 1, 1]
  const r = new Resvg(t, { fitTo: { mode: v[2] >= v[3] ? 'width' : 'height', value: S }, font: { loadSystemFonts: false } }).render(), p = r.pixels, W = r.width, H = r.height
  const ox = Math.max(0, (S - W) >> 1), oy = Math.max(0, (S - H) >> 1)
  for (let y = 0; y < Math.min(H, S); y++) for (let x = 0; x < Math.min(W, S); x++) buf[i * S * S + (y + oy) * S + x + ox] = p[4 * (y * W + x) + 3]
} catch (e) { bad++ } })
fs.writeFileSync(out, buf); console.log(files.length, 'bad', bad)
"""


def draw():
    by = collections.defaultdict(list); Path(WORK, "r.js").write_text(RESVG, "utf-8")
    subprocess.run(["npm", "i", "--silent", "--prefix", WORK, "@resvg/resvg-js@2"], check=True, shell=os.name == "nt")
    for s, n, st, p in icons(): by[s].append((n, st, p))
    for s, v in by.items():
        Path(WORK, "list.txt").write_text("\n".join(x[2] for x in v), "utf-8"); subprocess.run(["node", f"{WORK}/r.js", f"{WORK}/list.txt", f"{WORK}/out.bin", "64"], check=True)
        np.savez(f"{WORK}/big_{s}.npz", a=np.fromfile(f"{WORK}/out.bin", np.uint8).reshape(-1, 64, 64), n=np.array([x[0] for x in v]), st=np.array([x[1] for x in v]))


# ---- measuring ------------------------------------------------------------------------------
def col(r):
    while True:
        k = r.random(); bg = np.full(3, r.integers(225, 256)) if k < .4 else np.full(3, r.integers(0, 70)) if k < .8 else r.integers(0, 256, 3)
        fg = np.full(3, r.integers(0, 256)) if r.random() < .6 else r.integers(0, 256, 3)
        if np.abs(fg.astype(int) - bg).max() > 80: return fg, bg


def shots(sets, seed):
    """Icons as Chromium draws them, in cells of 72 pixels, 12 to 48 large, any colours."""
    from PIL import Image
    from playwright.sync_api import sync_playwright
    r = np.random.default_rng(seed); jobs, seen, X, M = [], set(), [], []
    for s, n, st, p in icons():
        if s not in sets: continue
        b = open(p, encoding="utf8").read(); h = hashlib.md5(b.encode()).hexdigest()
        if h in seen: continue
        seen.add(h); l, ok = label(s, n)
        if (s, n, st) in OUTLINED: l, ok = None, {"stop"}
        if l is None and ok == {"*"}: continue
        for _ in range(3 if l else 1): jobs.append((s, n, st, l, sorted(ok), b))
    COLS, ROWS, C = 16, 10, 72
    cs = [(int(r.choice([12, 14, 16, 16, 18, 20, 20, 24, 24, 28, 32, 40, 48])), *col(r), r.random(2) * (r.random() < .3)) for _ in jobs]
    with sync_playwright() as pw:
        b = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if "CHROMIUM" in os.environ else {})); page = b.new_page(viewport=dict(width=COLS * C, height=ROWS * C)); i = 0
        while i < len(jobs):
            J = jobs[i:i + COLS * ROWS]; h = ""
            for (s, n, st, l, ok, svg), (size, fg, bg, d) in zip(J, cs[i:]):
                svg = re.sub(r"<\?xml.*?\?>|<!--.*?-->|<!DOCTYPE.*?>", "", svg, flags=re.S)
                svg = re.sub(r'(fill|stroke)(=["\']|:\s*)(#000000|#000|#0D0D0D|black|#222|#2E3A59|rgb\(0,\s*0,\s*0\))(?=["\';])', r"\1\2currentColor", svg, flags=re.I)
                if s == "siemens": svg = svg.replace('fill="none"', 'fill="currentColor"')       # its style sheet does that
                head = re.search(r"<svg[^>]*>", svg)[0]; new = re.sub(r'\s(width|height)="[^"]*"', "", head).replace("<svg", f'<svg width="{size}" height="{size}"', 1)
                if "fill=" not in head: new = new.replace("<svg", '<svg fill="currentColor"', 1)
                h += f'<div style="background:rgb({bg[0]},{bg[1]},{bg[2]});color:rgb({fg[0]},{fg[1]},{fg[2]});padding:{(C-size)//2+d[1]:.2f}px 0 0 {(C-size)//2+d[0]:.2f}px">{svg.replace(head, new)}</div>'
            page.set_content(f"<style>*{{margin:0;box-sizing:border-box}}body{{display:flex;flex-wrap:wrap;align-content:start}}div{{width:{C}px;height:{C}px;overflow:hidden}}svg{{display:block}}</style>{h}")
            a = np.array(Image.open(io.BytesIO(page.screenshot())).convert("RGB"))[..., ::-1]
            X.append(a.reshape(ROWS, C, COLS, C, 3).transpose(0, 2, 1, 3, 4).reshape(-1, C, C, 3)[:len(J)]); M += [(s, n, st, l, ok, c[0]) for (s, n, st, l, ok, _), c in zip(J, cs[i:])]; i += len(J)
    return np.concatenate(X), M


def measure(sets, seed):
    import sight
    c, bad, silent = collections.Counter(), collections.defaultdict(set), glyphs.SILENT
    for x, (s, n, st, want, fits, size) in zip(*shots(sets, seed)):
        if want in silent: continue
        x = np.ascontiguousarray(x); found = sight.things(x, [], 1.0); said = {glyphs.named(x, t[3]) for t in found if t[0] in ("Icon", "Button", "CheckBox")} - {""}
        kind = "ours" if want else "others" if want == "" else "loose"; wrong = said - set(fits) - {want}
        c[kind] += 1; c[kind, "seen"] += bool(found); c[kind, "right"] += bool(said) and not wrong; c[kind, "wrong"] += bool(wrong)
        for w in wrong: bad[w].add(f"{s}:{n}")
    right, wrong = (sum(c[k, x] for k in ("ours", "others", "loose")) for x in ("right", "wrong"))
    print(f"{' '.join(sets)}: {c['ours']} pictures of icons on the list, {c['ours', 'right'] / c['ours']:.1%} named, {c['ours', 'wrong']} wrongly; {c['others', 'seen']} that are not on it, "
          f"{c['others', 'wrong']} got a name ({c['others', 'wrong'] / c['others', 'seen']:.2%}); of all names {right / (right + wrong):.1%} right")
    for k in sorted(bad): print("  ", k, "<-", " ".join(sorted(bad[k])))


if __name__ == "__main__":
    do = sys.argv[2] if len(sys.argv) > 2 else ""
    if do == "measure": measure(DEV, 2); measure(TEST, 1); measure(FRESH, 3)
    elif do == "learn": learn(int(sys.argv[3]))
    elif do in ("fetch", "draw", "write"): dict(fetch=fetch, draw=draw, write=write)[do]()
    else: print(__doc__)
