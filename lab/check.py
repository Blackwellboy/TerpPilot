"""Everything that can be checked without a model, a sign-in, a microphone, a graphics card or a window. This is also what GitHub runs for every change.

    python lab/check.py               all of it: some minutes on a fast PC, a quarter of an hour on a small one
    python lab/check.py quick         only reads the files: a few seconds
    python lab/check.py parts rules   only the tests with these names
    python lab/check.py share=2/3     the second of three parts of all of it, for three machines at once. The first part reads the files
    python lab/check.py once ...      no second try for one that fails: lab/publicgate.py tries it again itself

Your own settings, history and temp folder are left alone, and nothing is opened, played or sent. A test that needs a Chrome is left out where there is none.
"""
import ast, heapq, importlib.util, json, os, re, shutil, subprocess, sys, tempfile, threading, time, tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LAB = Path(__file__).resolve().parent
TOP = LAB.parent
SRC = TOP / "src" if (TOP / "src").is_dir() else TOP
HIDE, CI = 0x08000000 if os.name == "nt" else 0, bool(os.environ.get("GITHUB_ACTIONS"))
CHROME = any(Path(os.environ.get(v) or "none", "Google/Chrome/Application/chrome.exe").is_file() for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"))

# The slowest first. Several run at once, so each has to keep to files of its own under the temp folder it is given.
TESTS = ["envelope_test.py", "soak_test.py forgets net brain limit without handless barred disk files sleep call lock ears over", "voice/rules.py talk1", "voice/rules.py talk2", "voice/rules.py paint", "injection_test.py", "doors_test.py", "choices_test.py", "asks_test.py", "ends_test.py", "privacy_test.py", "tongue_test.py", "longtalk_test.py", "ownlanguage_test.py", "aloud_test.py", "bench_test.py", "listen_test.py plain", "rest_test.py words", "sheet_test.py startup", "habits_test.py words heard routines schedules files", "meetings_test.py", "agents_test.py sessions", "agents_test.py on_it", "t3_test.py", "omp_test.py", "tern_test.py", "tk_dialog_test.py", "catchup_test.py", "pulls_test.py", "deeds_test.py", "head_test.py", "pauses_test.py", "parts_test.py", "first_test.py",
         "tunes_test.py plain", "diffs_test.py", "download_choice_test.py", "clocklabels_test.py",
         "instant_test.py", "planner_scope_test.py", "narrate_test.py", "prompt_test.py",
         "pulse_test.py plain",
         "interrupt_test.py", "warm_test.py", "told_test.py",
         "system_test.py clip", "fixit_test.py", "obs_test.py", "forget_test.py", "undo_test.py plain", "memory_test.py", "small_test.py", "outside_test.py rules", "waits_test.py", "rightplace_test.py", "workers_test.py gate", "pins_test.py", "tweaks_test.py", "kit_test.py", "agenda_test.py", "servers_test.py", "commands_test.py", "weather_test.py", "lists_test.py", "count_test.py", "alarms_test.py", "latecare_test.py", "space_test.py",
         "going_test.py", "picture_test.py", "marks_test.py", "docs_test.py", "exists_test.py", "browsers_test.py", "chords_test.py words", "papers_test.py", "check_test.py", "release_test.py", "dictate_test.py", "styles_test.py", "rewrite_test.py", "planner_test.py", "likely_test.py", "bell_test.py", "programs_test.py", "redpen_test.py", "skills_test.py", "gaming_test.py", "handover_test.py", "panel_test.py"]
STRICT = {"envelope", "waits", "rules", "asks", "ends", "injection", "doors", "privacy", "outside", "servers", "workers", "tongue", "skills", "omp", "tern"}            # who may do what, and what needs a yes: these get no second try
TESTS.append("wake_test.py")
TESTS.insert(17, "foreignpc_test.py")
TESTS.append("wakeahead_test.py")
TESTS.append("scrub_test.py")
LANGUAGE_GROUPS = ("", " nl pl sv da no fi cs sk hu ro tr ru uk", " el bg hr id vi ca he", " ar hi ja zh ko th")
TESTS += ["wordsdeep_test.py" + codes for codes in LANGUAGE_GROUPS]; STRICT.add("wordsdeep")
TESTS.append("harms_test.py")
STRICT.add("browsers")          # which windows are private
TESTS.insert(9, "terminal_test.py"); STRICT.add("terminal")
TESTS.insert(20, "sentences_test.py")
TESTS.append("phonenote_test.py")          # the add-on phonenote against a pretend server, alone and in the app
TESTS.append("knobs_test.py")
TESTS.append("native_focus_test.py")
TESTS.insert(23, "badpc_test.py")            # whole requests on a PC that is slow, moves its controls and loses a press
TESTS += ["runs_test.py", "once_test.py", "course_test.py", "course_ui_test.py", "amend_test.py", "cues_test.py", "fields_test.py", "split_test.py", "tutor_test.py", "abroad_test.py", "runsafe_test.py", "runstress_test.py", "runsquiet_test.py", "runsfuzz_test.py"]          # routines by voice
STRICT |= {"runs", "runsafe"}
TESTS.insert(9, "account_test.py"); STRICT.add("account")
TESTS.insert(9, "mailweb_test.py words")
TESTS.append("timers_test.py")
TESTS.insert(9, "livetab_test.py"); STRICT.add("livetab")          # with "window" it opens a real Chrome
TESTS.insert(17, "bulkrows_test.py")
TESTS.insert(9, "sent_test.py"); STRICT.add("sent")
TESTS[9:9] = ["driver_test.py", "bin_test.py", "letters_test.py"]; STRICT |= {"driver", "bin", "letters"}          # what the hands are told when the driver under them has changed, and that nothing is deleted past the Recycle Bin
ELSEWHERE = {"diagram": "excalidraw.com in a Chrome", "draw": "Chrome and Cua Driver", "ears": "the speech model and clips from lab/voice/say.ps1", "flow": "Chrome and Cua Driver", "heldkeys": "Chrome and a hidden desktop", "follow": "Chrome and a hidden desktop", "guide": "Claude Code, Chrome and Cua Driver", "guide_words": "Chrome, and a PC that is not busy",
             "media": "ffmpeg", "strokes": "excalidraw.com in a Chrome", "app": "a hidden desktop", "bar": "a hidden desktop", "panel_look": "a hidden desktop", "film": "a hidden desktop", "asks_real": "Chrome and a hidden desktop", "envelope_real": "Chrome and a hidden desktop", "yes": "Chrome and a hidden desktop", "tidy": "a hidden desktop",
             "across": "Chrome and a hidden desktop", "alarm_bar": "a hidden desktop", "latecare_bar": "a hidden desktop", "gdocs": "Chrome and a hidden desktop", "bulk": "Chrome and a hidden desktop", "carry": "Chrome and a hidden desktop", "enter": "Chrome and a hidden desktop", "controls": "a hidden desktop", "electron": "Electron", "fresh": "Chrome and a hidden desktop", "round": "Chrome and a hidden desktop",
             "long": "Chrome and a hidden desktop", "pickers": "Chrome and a hidden desktop", "proof": "Chrome and a hidden desktop", "reader": "Chrome and a hidden desktop", "right": "Chrome and a hidden desktop", "sight": "Chrome and a hidden desktop", "surf": "Chrome and a hidden desktop",
             "teach": "Chrome and a hidden desktop", "type": "a hidden desktop", "mouth": "a hidden desktop, the speech model and clips from lab/voice/say.ps1", "call": "a hidden desktop, the speech model and clips from lab/voice/say.ps1", "office": "a hidden desktop", "names": "the speech model", "turns": "two minutes of its own",
             "undo": "Chrome and a hidden desktop", "day": "Chrome and a hidden desktop",
             "install": "PowerShell and three minutes; the installer has a workflow of its own"}

TESTS.append("planes_test.py")
TESTS.append("deck_test.py plain"); ELSEWHERE["deck"] = "Chrome and a hidden desktop"
TESTS += ["quiz_test.py" + codes for codes in LANGUAGE_GROUPS] + ["hello_test.py" + codes for codes in LANGUAGE_GROUPS]
TESTS.append("fallback_test.py"); STRICT.add("fallback")          # another brain when his plan is used up
TESTS.append("seen_test.py")
TESTS.append("whatchanged_test.py")
TESTS.append("grip_test.py")
TESTS.append("teach_test.py later")          # its other parts need windows
TESTS.append("handed_test.py")
TESTS.append("reasons_test.py")
TESTS.append("stirred_test.py")
TESTS.append("staysin_test.py")
TESTS.append("shell_test.py")
TESTS.append("trail_test.py"); STRICT.add("trail")
TESTS.append("filework_test.py")
TESTS.append("answersdeep_test.py")
TESTS.append("stepback_test.py")
TESTS += ["devaddons_test.py " + x for x in ("code snippets editor", "git", "trace", "review codefind", "build terminal pair", "hub ports together")]; STRICT.add("devaddons")
ELSEWHERE["board"] = "excalidraw.com in a Chrome"
TESTS.append("broken_test.py held_habits held_settings missing_plans half_emoji left_out held_layouts held_calendar full_disk")
ELSEWHERE["dictate"] = "Chrome, Cua Driver and a hidden desktop for the editing tests"
TESTS.append("pointat_test.py")
TESTS.append("longjob_test.py")
TESTS.append("stopping_test.py")
TESTS.append("tablepic_test.py"); STRICT.add("tablepic")
ELSEWHERE["drops"] = "Chrome and a hidden desktop"
ELSEWHERE["yourown"] = "a hidden desktop"
TESTS.insert(8, "speakers_test.py plain"); TESTS.insert(8, "ownwords_test.py plain"); STRICT.add("ownwords")
TESTS.insert(9, "donation_test.py plain"); STRICT.add("donation")
TESTS.insert(8, "captions_test.py")
TESTS.append("cost_test.py")            # how much text a request is: whoever makes it longer hears of it
TESTS.append("spoken_test.py")
TESTS.append("manytabs_test.py"); STRICT.add("manytabs")
TESTS.append("echo_test.py")
TESTS.append("countdeep_test.py")
TESTS.insert(2, "takeover_test.py"); STRICT.add("takeover")
TESTS.append("sitesearch_test.py"); TESTS.append("sift_test.py")
TESTS.insert(7, "inbox_test.py"); STRICT.add("inbox")
TESTS.insert(8, "hearsay_test.py"); STRICT.add("hearsay"); ELSEWHERE["hearsay_real"] = "the speech model, two Windows voices and a hidden desktop"
TESTS.insert(12, "chores_test.py"); STRICT.add("chores")
TESTS.append("offline_test.py")
TESTS.append("spare_voice_test.py"); STRICT.add("spare_voice")          # who may say yes in a call that this PC's own voice took over
TESTS.insert(20, "java_test.py plain"); ELSEWHERE["tk"] = "a hidden desktop"

# One run for all 31 languages takes longer than a test may. The groups are about as long as each other
LANGUAGES = "es de fr pt it", "nl pl sv", "da no fi", "cs sk hu", "ro tr", "ru uk", "el bg hr", "id vi", "ca he", "ar hi", "ja zh", "ko", "th"
for t in ("tongue_test.py", "ends_test.py", "longtalk_test.py"): TESTS[TESTS.index(t):TESTS.index(t) + 1] = [f"{t} {x}" for x in LANGUAGES]
TESTS.append("longtalk_test.py rules en")
TESTS.append("gathered_test.py")
TESTS.append("start_test.py")
TESTS.insert(8, "renew_test.py"); STRICT.add("renew")
TESTS.append("key_test.py"); STRICT.add("key")
TESTS.append("toolrisk_test.py"); STRICT.add("toolrisk")
TESTS.append("geometry_test.py")
TESTS.append("results_test.py")
TESTS.append("gather_test.py")
TESTS.append("users_timers_test.py")
TESTS.append("afresh_test.py")
TESTS.append("ease_test.py")
TESTS.insert(8, "mate_test.py"); TESTS.append("patience_test.py")          # not in the list above: every lane writes there
TESTS.append("filling_test.py")
TESTS.append("winlist_test.py")
TESTS.append("addon_together_test.py")
TESTS.append("react_test.py"); STRICT.add("react")
TESTS.append("fresh_test.py plain")
TESTS.append("doctor_test.py")

TESTS.append("pointer_test.py")
TESTS.append("windowing_test.py"); STRICT.add("windowing")
TESTS.append("held_test.py plain")
TESTS.append("home_addon_test.py")
TESTS.append("onway_test.py")
TESTS.append("jab_test.py")
TESTS.append("pages_test.py")          # the pages of src/ui in a Chrome or Edge without a window
TESTS.append("gecko_test.py"); ELSEWHERE["tour"] = "Chrome or Edge, and a hidden desktop"
ELSEWHERE["firefox"] = "Firefox and a hidden desktop. The other tests that open a Chrome run in it as well, with TERPPILOT_BROWSER=firefox"
TESTS.append("deaf_test.py plain"); STRICT.add("deaf")
TESTS.append("steps_test.py")
TESTS.insert(10, "forgetdeep_test.py"); STRICT.add("forgetdeep")
TESTS.append("realgate_test.py"); STRICT.add("realgate"); ELSEWHERE["real"] = "a Windows that is thrown away afterwards; it has a workflow of its own"
ELSEWHERE["mailweb"] = "Chrome and a hidden desktop"
ELSEWHERE["chat"] = "Chrome and a hidden desktop"
ELSEWHERE["camera"] = "ffmpeg and a hidden desktop"
TESTS.append("backup_test.py")
TESTS.append("hours_test.py"); STRICT.add("hours")
TESTS.append("checkout_test.py"); STRICT.add("checkout")
TESTS.append("users_dictate_test.py")
TESTS.append("privately_test.py")
TESTS.append("redpendeep_test.py")
TESTS.append("configure_test.py")
TESTS += [
    "agenda_store_test.py", "call_startup_test.py", "captions_stop_test.py",
    "decimal_test.py", "effort_test.py", "forget_retry_test.py",
    "habitlocks_test.py", "memory_lock_test.py", "obs_restore_test.py",
    "obs_window_test.py", "skill_forget_test.py",
]
PRIVATE = {"a path on somebody's PC": r"(?<![A-Za-z\\])[ABD-Zabd-z]:[\\/]{1,2}(?=\w)(?!folder)|(?i:[\\/]Users[\\/]+(?!Public\b|you\b|name\b)\w)|(?<![A-Za-z])/home/\w|/mnt/\w",
           "a key": (r"sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|(?:AKIA|ASIA)[0-9A-Z]{16}|AIza[\w-]{30,}|hf_[A-Za-z0-9]{20,}|eyJ[\w-]{15,}\.[\w-]{10,}|-----BEGIN [A-Z ]*PRIVATE"
                     r"|\b(?:sk|rk|pk)_(?:live|test)_[A-Za-z0-9]{10,}\b|\bwhsec_[A-Za-z0-9]{20,}\b"          # Stripe keys and webhook secrets
                     r"|(?<![A-Za-z0-9_])sb_secret_[A-Za-z0-9_-]{31}(?![A-Za-z0-9_-])"                      # Supabase secret keys, and legacy service_role keys (JWTs, eyJ above)
                     r"|\b(?i:service_role(?:_key)?\b[\"']?\s*[:=]\s*[\"']?[A-Za-z0-9+/=_-]{32,}(?![A-Za-z0-9+/=_-]))"  # a service_role value pasted into config
                     r"|(?<![A-Za-z0-9_])sk_[0-9a-f]{48}(?![A-Za-z0-9])"                                    # ElevenLabs
                     r"|\bfw_[A-Za-z0-9]{22,40}\b"                                                           # Fireworks
                     r"|\b(?i:aws_?secret_?access_?key\b[\"']?\s*[:=]\s*[\"']?[A-Za-z0-9/+=]{40}(?![A-Za-z0-9/+=]))"  # AWS secret access key
                     r"|(?<![A-Za-z0-9_])GOCSPX-[A-Za-z0-9_-]{20,}(?![A-Za-z0-9_-])|\bya29\.[A-Za-z0-9_-]{20,}(?![A-Za-z0-9_-])"  # Google OAuth
                     r"|\bxox[abprs]-[A-Za-z0-9-]{24,}\b|\bxapp-[A-Za-z0-9-]{24,}\b|https://hooks\.slack\.com/services/[A-Za-z0-9/]{16,}"),  # Slack
           "somebody's e-mail address": r"[\w.+-]+@(?!example\.|x\.com|users\.noreply|onlyterp\.github\.io\b|[\w.-]+\.(?:example|test|invalid)\b)[\w-]+\.[a-z]{2,}"}
KEY_HINT = re.compile(r"sk[-_]|rk_|pk_|whsec_|sb_secret_|fw_|gh[pousr]_|github_pat_|AKIA|ASIA|AIza|hf_|eyJ|-----BEGIN|xox|xapp-|hooks\.slack\.com/services/|GOCSPX-|ya29\.|(?i:aws|service_role)")
TESTS.insert(8, "callers_test.py"); STRICT.add("callers")
TEXT = {".py", ".md", ".toml", ".json", ".js", ".cjs", ".mjs", ".ts", ".luau", ".html", ".css", ".ps1", ".cmd", ".yml", ".txt", ".svg", ".java", ".cs", ""}
TESTS.append("sums_test.py")
TESTS.append("bykeys_test.py")          # a window made of a list, and a scripted brain
TESTS.append("gamefeed_test.py")
TESTS.append("form_bench.py check")          # no model: are the small jobs fair, and is each kind of mistake noticed
TESTS.append("handsgate_test.py"); STRICT.add("handsgate")          # which built-in parts press past pilot.act, and who asks before they do
TESTS.append("disguise_test.py"); STRICT.add("disguise")
TESTS.insert(6, "everyday_test.py")
TESTS.insert(9, "veil_test.py"); STRICT.add("veil")          # with "window" it opens a real Chrome and a real Edge
TESTS.append("busy_test.py")          # a model server that is busy, restarts or loads its model
TESTS.append("retouch_test.py")
TESTS.append("ordinarytalk_test.py")
TESTS.append("keys_test.py"); STRICT.add("keys")
TESTS.append("formfill_test.py")
TESTS.append("handsfree_guide_test.py")
TESTS.append("readalong_test.py")
TESTS.append("glimpse_test.py")
TESTS.append("openline_test.py")
TESTS.append("provider_cancel_test.py")
TESTS.append("handedon_test.py")
TESTS.append("gaps_test.py")
TESTS.append("opening_test.py")
TESTS.append("pc_net_test.py")
TESTS.insert(12, "oddpcs_test.py")
TESTS.append("spare_test.py")
TESTS.append("verified_test.py"); STRICT.add("verified")          # when a picture may go to TrustedRouter, and when not
TESTS.append("madeup_test.py")
TESTS.insert(12, "addon_escape_test.py"); STRICT.add("addon_escape")
TESTS.insert(12, "breath_test.py"); ELSEWHERE["lastword"] = "the speech model, four of Windows' voices and two minutes of its own"
ELSEWHERE["card"] = ELSEWHERE["ordinary"] = "Chrome and a hidden desktop"
ELSEWHERE["longday"] = "Chrome, Electron and a hidden desktop: `longday.py short` takes five minutes, the whole day an hour"
TESTS.insert(8, "access_test.py"); STRICT.add("access"); ELSEWHERE["screenreader"] = "a hidden desktop"
MISTAKES = "UndefinedName UndefinedLocal UndefinedExport ImportStarUsage DuplicateArgument IfTuple AssertTuple IsLiteral MultiValueRepeatedKeyLiteral RaiseNotImplemented ReturnOutsideFunction".split()
TESTS.append("meter_test.py")
TESTS.append("office_odd_test.py")
TESTS.append("fault_test.py"); STRICT.add("fault")          # where it went wrong, and never a word of what it was about
TESTS.append("gallery_test.py")
TESTS.append("whendeep_test.py")
TESTS.append("users_langs_test.py")       # short commands in the five other languages, and what only looks like one
TESTS.append("formcheck_test.py"); TESTS.append("webstate_test.py")
TESTS.append("webparts_test.py"); STRICT.add("webparts")          # who of them gets which sentence
TESTS.append("saves_test.py")
TESTS.append("refused_test.py")          # the file is busy, read-only or taken, the disk is full, he may not write there
TESTS.append("save_retry_freshness_test.py")
TESTS.append("handsfree_clash_test.py")
TESTS.append("barsize_test.py")
ELSEWHERE["retouch"] = ELSEWHERE["scrolls"] = ELSEWHERE["digits"] = "Chrome and a hidden desktop"; ELSEWHERE["windowing"] = "a hidden desktop"          # their windows: lab/hidden.py says which part of them that is
TESTS.append("scrolls_test.py")
TESTS.append("brisk_test.py")
TESTS.append("keptdeep_test.py")
TESTS.append("tabkeeper_test.py"); STRICT.add("tabkeeper")
ELSEWHERE |= dict.fromkeys(("results", "gather", "trail", "sitesearch", "sift", "tabkeeper", "formcheck", "webstate"), "Chrome and a hidden desktop")          # the part with a browser
TESTS.append("users_yes_test.py"); STRICT.add("users_yes")
TESTS.append("users_route_test.py")       # half a list lost, a second thought typed into a search box
TESTS.append("users_sound_test.py")
TESTS += ["qr_test.py", "phones_test.py", "phonedesk_test.py"]; STRICT |= {"phones", "phonedesk"}         # a phone in the network: who gets in, and that it never says yes
TESTS.append("phonepage_test.py")          # what must never get into the page that a phone opens; without a Chrome only the reading of it

TESTS.insert(3, "attacker_test.py"); STRICT.add("attacker"); ELSEWHERE["attacker_real"] = "Chrome and a hidden desktop"

TESTS.insert(20, "form_test.py")
TESTS.append("pdfdeep_test.py")
TESTS.insert(20, "heed_test.py")
TESTS.append("helper_test.py")
TESTS.insert(20, "pdfform_test.py"); STRICT.add("pdfform")
TESTS.append("local_test.py")
TESTS.append("pressing_test.py")
TESTS.append("pace_test.py")
TESTS.append("ontime_test.py")
TESTS.append("settingsdeep_test.py"); STRICT.add("settingsdeep")
TESTS.append("cookies_test.py"); STRICT.add("cookies")
TESTS.append("leftover_test.py"); STRICT.add("leftover")
ELSEWHERE["paint"] = "Paint itself, which only Windows 11 has; GitHub opens it there when the drawing has changed"
ELSEWHERE["explorer"] = "a File Explorer window; GitHub runs it as a step of its own"
TESTS.append("workers_test.py apart")
TESTS.append("borrow_test.py")          # with "page" it opens excalidraw.com in a Chrome
TESTS.append("grids_test.py")
TESTS.append("scheduledeep_test.py")
TESTS.append("asked_test.py")
TESTS.append("webgate_test.py"); STRICT.add("webgate")
TESTS.append("users_notes_test.py")
TESTS.append("rowbook_test.py")          # rows that went into a form before a crash
TESTS.append("roll_test.py")
TESTS.append("users_stops_test.py"); STRICT.add("users_stops")          # what simulated users say to stop, hold on and be quiet
TESTS.append("said_test.py"); STRICT.add("said")         # every sentence the documents tell people to say
TESTS.append("pc_admin_test.py"); STRICT.add("pc_admin")
TESTS.insert(21, "monitors_test.py")
TESTS.insert(12, "addon_sites_test.py"); STRICT.add("addon_sites")


TESTS.append("typing_sim_test.py")          # whole dictations into an editor with faults of its own
TESTS.append("users_twice_test.py"); STRICT.add("users_twice")          # one name for two rules, and the first is off
TESTS.append("far_test.py")
TESTS.append("reckon_test.py")          # the add-on, and Windows' own clock for other places
TESTS.append("popups_test.py")          # with "window" it opens message boxes of Windows
TESTS.append("openapp_test.py")
TESTS.append("whynot_test.py")
TESTS.append("questions_test.py")       # a yes that comes too soon
TESTS.append("everypc_test.py")
TESTS.insert(1, "nearby_test.py")          # with "window" it clicks through the settings page in a Chrome
TESTS.append("setup_questions_test.py")
TESTS += ["barmic_test.py", "barmic_test.py nl pl sv da no fi cs sk hu", "barmic_test.py ro tr ru uk el bg hr id vi", "barmic_test.py ca he ar hi ja zh ko th"]          # the bar while the microphone is blocked, held or silent, in a Chrome without a window
TESTS.append("oneof_test.py")
TESTS.append("alike_test.py"); ELSEWHERE["cover"] = "a hidden desktop"


def name(test): return re.sub(r"_test$", "", Path(test.split()[0]).stem)


TESTS.insert(20, "onair_test.py words")
TESTS.append("pc_ver_test.py")

TESTS.append("pc_arm_test.py")
TESTS.append("pc_low_test.py")


TESTS.append("pc_dpi_test.py")
TESTS.append("ways_test.py")
TESTS.append("spelling_test.py")
TESTS.append("homemodel_test.py")
TESTS.append("localkey_test.py"); STRICT.add("localkey")
TESTS.append("lease_test.py")          # a model that is alive and says nothing, after "stop"
TESTS.append("recalls_test.py"); STRICT.add("recalls")
TESTS.append("addon_options_test.py")
TESTS.append("addon_settings_test.py")
TESTS.append("gamefeeddeep_test.py")
TESTS.append("player_test.py"); ELSEWHERE["pill"] = ELSEWHERE["front"] = ELSEWHERE["boxes"] = "a hidden desktop"
TESTS.insert(8, "silence_test.py"); STRICT.add("silence")          # with "window" the whole way by keys, on a hidden desktop


def files(top=TOP):
    """What belongs to the project: what Git knows or would take, so nobody's data/ or .venv/ is looked at."""
    git = shutil.which("git") if (top / ".git").exists() else None
    r = git and subprocess.run([git, "-C", str(top), "ls-files", "-coz", "--exclude-standard"], capture_output=True, encoding="utf-8", creationflags=HIDE)
    if r and r.stdout: found = [top / x for x in r.stdout.split("\0") if x and not x.startswith(".check-")]         # the last ones: another check that runs right now
    else:               # no Git, or it refuses, as in a folder that belongs to somebody else: nothing read must not look like nothing wrong
        found = [p for p in top.rglob("*") if not {"data", ".venv", "node_modules", "__pycache__", ".git", "seen"} & set(p.relative_to(top).parts) and not p.name.startswith(".check-")]
    return sorted(p for p in set(found) if p.is_file())


TESTS.append("menuing_test.py")
TESTS.append("winapi_test.py")
TESTS.append("pc_paths_test.py")


TESTS.append("byname_test.py"); STRICT.add("byname")
TESTS.append("consent_test.py"); STRICT.add("consent")          # what is pressed away on a web page, and what never is
TESTS.append("bullets_test.py words"); ELSEWHERE["bullets"] = "Chrome and a hidden desktop"          # without "words" it types lists into a Chrome
TESTS.append("addon_share_test.py")
TESTS.append("addon_words_test.py"); STRICT.add("addon_words")          # those without Python
TESTS.append("lesson_test.py"); STRICT.add("lesson")          # its page, desk and whole parts need Chrome and a hidden desktop
TESTS.append("icsdeep_test.py")
TESTS.append("ours_test.py"); STRICT.add("ours")


# ---- what is found by reading ----------------------------------------------------
def lint(path, text):
    """Only what is certainly wrong. An import that is there for its effect, or for another file, says so in a comment on its line."""
    from pyflakes import checker, messages as m
    try: tree = compile(text, str(path), "exec", ast.PyCF_ONLY_AST); compile(tree, str(path), "exec")          # the second finds more: an argument given twice, a return outside of a function
    except SyntaxError as e: return [(e.lineno or 0, f"does not compile: {e.msg}")]
    lines, out = text.splitlines(), []
    for x in checker.Checker(tree, str(path)).messages:
        said = x.message % x.message_args
        if isinstance(x, m.UnusedImport):
            if "#" in lines[x.lineno - 1] or x.message_args[0].startswith("here.") or "agent_connect" in path.parts: continue         # the last one is taken over whole from a project of its own
        elif isinstance(x, m.RedefinedWhileUnused):         # two functions of one name: the first can never run
            if not re.match(r"\s*(async )?def |\s*class ", lines[x.message_args[1] - 1]): continue
        elif type(x).__name__ not in MISTAKES: continue
        out.append((x.lineno, said))
    had = {}            # two branches that each needed a name: after the merge the second takes the place of the first everywhere, and nothing says so
    for x in tree.body:
        for name in {n.id for t in getattr(x, "targets", []) for n in ast.walk(t) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id.isupper() and len(n.id) > 1}:
            if name in had and not any(isinstance(n, ast.Name) and n.id == name for n in ast.walk(x.value)): out.append((x.lineno, f"'{name}' is already something else since line {had[name]}"))
            had.setdefault(name, x.lineno)
    for c in [x for x in ast.walk(tree) if isinstance(x, ast.ClassDef)]:                 # self.name = ... takes the place of a method of that name, and calling it breaks only when it comes to that
        methods = {x.name for x in c.body if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef)) and not x.decorator_list}
        out += [(x.lineno, f"self.{x.attr} is a method of {c.name}, and this puts something else there") for x in ast.walk(c)
                if isinstance(x, ast.Attribute) and isinstance(x.ctx, ast.Store) and isinstance(x.value, ast.Name) and x.value.id == "self" and x.attr in methods]
    return out

TESTS.append("pc_shell_test.py")


TESTS.append("pc_inst_test.py")          # the pieces of the installer; without PowerShell only a few of them


TESTS.append("pc_av_test.py")


def private(path, text, public=True):
    """What must not be in a public repository. Says where and what kind, never the thing itself: a log is public too."""
    if not public or path.name == "LICENSE" or "licences" in path.parts: return []
    env = path.name == ".env" or (path.name.startswith(".env.") and path.name not in (".env.example", ".env.sample", ".env.template"))
    out = [(0, "a .env file")] * env
    for n, line in enumerate(text.splitlines(), 1):
        for kind, r in PRIVATE.items():
            if (kind != "a key" or KEY_HINT.search(line)) and re.search(r, line): out.append((n, kind))
    return out


TESTS.append("unhurried_test.py")
TESTS.append("pc_lang_test.py")


def scripts(path, text):
    """The JavaScript in a file: (first line, ending, code)."""
    if path.suffix != ".html": return [(1, path.suffix, text)]
    return [(text[:x.start(2)].count("\n") + 1, ".mjs" if "module" in x[1] else ".js", x[2]) for x in re.finditer(r"<script\b([^>]*)>(.*?)</script>", text, re.S | re.I)
            if x[2].strip() and "src=" not in x[1] and not re.search(r"type=[\"']?(?!module|text/javascript)", x[1])]


TESTS.append("connect_test.py")
for _native in ("acp", "hermes", "hermes_tools", "t3_tools", "native_agents", "native_panel", "link_files", "links"):
    TESTS.append(f"{_native}_test.py")
    STRICT.add(_native)
TESTS.append("digits_test.py")
TESTS.append("receipts_test.py"); STRICT.add("receipts")          # what he said yes and no to
TESTS.append("glyphs_test.py")
TESTS.append("odd_windows_test.py")
TESTS.append("given_back_test.py")
TESTS.insert(14, "first_things_test.py")
TESTS.insert(17, "media_left_test.py")
TESTS.append("undone_test.py")
TESTS.append("tastes_test.py"); STRICT.add("tastes")          # whom a name put in for his may not speak for
TESTS.append("notices_test.py"); STRICT.add("notices")
TESTS.append("ramble_test.py")          # no rule may take long, whatever he says
TESTS.append("appbook_test.py")
ELSEWHERE["appbook_real"] = "Chrome and a hidden desktop"
TESTS.append("stepsdeep_test.py")
TESTS.append("order_test.py")
TESTS.append("dwell_test.py")
TESTS.append("parts_early_test.py"); STRICT.add("parts_early")          # what begins while he is still talking


def javascript(job):
    """Node reads it and runs nothing. One slip here is an empty window for everybody."""
    (first, kind, code), at = job
    at = at.with_suffix(kind); at.write_text(code, "utf-8")
    r = subprocess.run(["node", "--check", str(at)], capture_output=True, encoding="utf-8", errors="replace", creationflags=HIDE)
    if not r.returncode: return None
    line = re.search(r":(\d+)\n", r.stderr); why = re.search(r"^\w*Error: .*", r.stderr, re.M)
    return first + int(line[1]) - 1 if line else first, "does not compile: " + (why[0] if why else r.stderr[-200:])


TESTS[8:8] = ["broken_test.py " + x for x in ("raises stumbles", "hangs", "nonsense values dead", "slow empty odd", "safe start files doctor speed")]; STRICT.add("broken")


def loaded(src):
    """The parts (add-ons) that the program loads. Every name that host.py calls on all of them has to be a function there that takes what it is given, or not be there: door.CALLS has the list.
    One kept a lock under the name busy, and that took everything down in the middle of a request."""
    spec = importlib.util.spec_from_file_location("door", src / "door.py"); door = importlib.util.module_from_spec(spec); spec.loader.exec_module(door)
    here, names, bad, read = src / "host.py", {}, [], {}
    def of(p):                                  # the classes of a file, and what its names mean: {name: (file, class)}
        if p not in read and p.is_file():
            tree = ast.parse(p.read_text("utf-8")).body; read[p] = {x.name: (p, x) for x in tree if isinstance(x, ast.ClassDef)}
            for x in tree:
                if isinstance(x, ast.ImportFrom) and not x.level and x.module: read[p].update({n.asname or n.name: hit for n in x.names if (hit := of(src / f"{x.module}.py").get(n.name))})
        return read.get(p, {})
    for x in ast.parse(here.read_text("utf-8")).body:
        to = x.targets[0] if isinstance(x, ast.Assign) else None
        if getattr(getattr(to, "value", to), "id", "") == "ADDONS": exec(compile(ast.Module([x], []), str(here), "exec"), names)
    for name, cls in names["ADDONS"].items():
        at = src / f"{name}.py"
        if not at.is_file(): bad.append((here, 0, f"the part {name} has no file")); continue
        if cls not in of(at): bad.append((at, 0, f"has no class {cls}, and host.py loads that")); continue
        has, line, queue = {}, of(at)[cls][1].lineno, [of(at)[cls]]
        while queue:                            # half of a part can be in a file of its own: class Habits(runs.Runs)
            its, c = queue.pop(0); queue += [hit for b in c.bases if (hit := of(its).get(b.id) if isinstance(b, ast.Name) else of(src / f"{getattr(b.value, 'id', '')}.py").get(b.attr) if isinstance(b, ast.Attribute) else None)]
            for x in c.body:
                for n in [x.name] if isinstance(x, ast.FunctionDef) else [n.id for t in getattr(x, "targets", ()) for n in ast.walk(t) if isinstance(n, ast.Name)]: has.setdefault(n, x if isinstance(x, ast.FunctionDef) else x.value)
            for x in ast.walk(c):
                if isinstance(x, ast.Attribute) and isinstance(x.ctx, ast.Store) and getattr(x.value, "id", "") == "self":
                    if x.attr in door.CALLS: bad.append((its, x.lineno, f"self.{x.attr} is a value, and host.py calls {x.attr}() on every part. Give it another name"))
                    has.setdefault(x.attr, None)
        bad += [(at, line, f"{cls} has no {n}") for n in door.MUST if n not in has]
        for n, takes in door.CALLS.items():
            f = has.get(n); f = has.get(f.id, f) if isinstance(f, ast.Name) else f          # close = stop
            if isinstance(f, (ast.FunctionDef, ast.Lambda)):
                a = f.args; most = len(a.posonlyargs + a.args) - (not any(getattr(d, "id", "") == "staticmethod" for d in getattr(f, "decorator_list", ())))
                if not most - len(a.defaults) <= takes <= (99 if a.vararg else most) or None in a.kw_defaults: bad.append((at, f.lineno, f"{n}() has to take {takes}, because host.py calls it like that on every part"))
            elif isinstance(f, (ast.Constant, ast.Tuple, ast.List, ast.Dict, ast.Set)): bad.append((at, f.lineno, f"{n} is a value, and host.py calls {n}() on every part. Give it another name"))
    return bad


# The names go in without the folder they are under: PowerShell reads them in another alphabet, and somebody's folder may be called Müller.
POWERSHELL = r"""foreach ($f in $input) { $bad = $null; [void][Management.Automation.Language.Parser]::ParseFile($f, [ref]$null, [ref]$bad)
foreach ($b in $bad) { "$f|$($b.Extent.StartLineNumber)|$($b.Message -replace '\s+', ' ')" } }"""

TESTS.append("pc_gpu_test.py")


def read(paths, tmp, top=TOP, public=SRC != TOP):
    """Every mistake in these files: (file, line, what)."""
    bad, js, ps = [], [], []
    for p in paths:
        if p.suffix not in TEXT and not (p.name == ".env" or p.name.startswith(".env.")): continue
        try: text = p.read_text("utf-8-sig")
        except UnicodeDecodeError: bad.append((p, 0, "is not UTF-8")); continue
        got = private(p.relative_to(top), text, public)
        if p.suffix == ".py": got += lint(p, text)
        if p.suffix in (".json", ".toml"):
            try: (json if p.suffix == ".json" else tomllib).loads(text)
            except ValueError as e: got.append((0, f"cannot be read: {e}"))
        if p.suffix in (".js", ".cjs", ".mjs", ".html"): js += [(p, x) for x in scripts(p, text)]
        if p.suffix == ".ps1": ps.append(p.relative_to(top).as_posix())
        bad += [(p, *x) for x in got]
    if js and shutil.which("node"):
        with ThreadPoolExecutor(8) as pool:
            found = pool.map(javascript, [(x, tmp / f"js{n}") for n, (_, x) in enumerate(js)])
            bad += [(p, *x) for (p, _), x in zip(js, found) if x]
    elif js: print("LOOK  no Node.js here, so the windows' JavaScript was not read")
    if ps and not shutil.which("powershell"): print("LOOK  no PowerShell here, so the scripts were not read")
    elif ps:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", POWERSHELL], cwd=top, input="\n".join(ps), capture_output=True, encoding="utf-8", errors="replace", creationflags=HIDE)
        rows = [x.split("|", 2) for x in r.stdout.splitlines() if x.count("|") > 1]
        bad += [(top / f, int(n), "does not compile: " + why) for f, n, why in rows]
        if r.returncode or r.stderr.strip(): bad.append((top / ps[0], 0, "PowerShell could not look at the scripts: " + r.stderr.strip()[:300]))
    return bad


# ---- what two files have to say alike --------------------------------------------------------
# A merge that keeps one half of a change leaves files that read well and do nothing. These look for the other half.
def pages(html):
    """The settings window: every button in the list at its side opens a page, and every page has a button."""
    side = re.search(r"<nav\b.*?</nav>", html, re.S); nav = re.findall(r'data-page="(\w+)"', side[0]) if side else []
    made = re.findall(r"^(\w+)\(\)\{", html, re.M)
    opened = re.search(r"page=\[([^]]*)\]\.includes\(p\)", html); opened = re.findall(r"\w+", opened[1]) if opened else []
    at = lambda what: html[:max(0, html.find(what))].count("\n") + 1
    out = [(1, "has no list of pages at its side, or this check no longer knows how it is written")] if min(len(nav), len(made), len(opened)) < 2 else []
    out += [(at(f'data-page="{x}"'), f"the button {x} at the side has no page: V has no {x}()") for x in nav if x not in made]
    out += [(at(f'data-page="{x}"'), f"the button {x} at the side opens the history: go() does not know it") for x in nav if x not in opened]
    out += [(at(f"\n{x}(){{") + 1, f"no button at the side opens the page {x}") for x in made if x not in nav]
    out += [(at("page=["), f"go() knows a page {x} that is not there") for x in opened if x not in made]
    made, shown = set(re.findall(r"\bout\.(\w+)=group\(", html)), set(re.findall(r"\bP\.(\w+)", html))         # the parts on the page Settings: planning, voice, add-ons, ...
    return out + [(at(f"out.{x}=group("), f"the part {x} of the settings is made and never shown") for x in sorted(made - shown)] + [(at(f"P.{x}"), f"the part {x} of the settings is shown and never made") for x in sorted(shown - made - {"wrong"})]


def switches(html, code):
    """What the settings window sends: somebody in the program takes it, and a switch is one that the program keeps. Anything else is dropped without a word."""
    app = code["app.py"]; line = lambda x: html[:x.start()].count("\n") + 1
    kinds = {k for x in re.findall(r"""(?:kind|d\["t"\]) (?:==|in) (\([^)]*\)|["'][\w ]+["'])""", app) for k in re.findall(r"""["']([\w ]+)["']""", x)} | {k for t in code.values() for x in re.findall(r"^    (?:\w+, )*PAGE\b.*", t, re.M) for k in re.findall(r"""["']([\w ]+)["']""", x)}
    rows = "\n".join(re.findall(r"self\.settings(?:, path)? = dict\(.*|self\.settings\.update\(.*", app)); there = [x for m, name in re.findall(r"\b(\w+)\.(\w+)", rows) for x in re.findall(rf"^{name} = .*", code.get(m + ".py", ""), re.M)]
    kept = set(re.findall(r"\b(\w+)=", "\n".join([rows, *there])))          # named there, or in the list of a part that is named there: gaming.wants
    out = [(line(x), f"sends '{x[1]}', and nothing in the program takes that") for x in re.finditer(r"send\(\{t:'([\w ]+)'", html) if x[1] not in kinds]
    return out + [(line(x), f"has a switch '{x[1] or x[2]}' that the program does not keep") for x in re.finditer(r"send\(\{t:'set',(\w+):|\b(?:sw|some|choice)\((?:'[^']*',)??'(\w+)',", html) if (x[1] or x[2]) not in kept]


def settings(example, code, parts):
    """setup.example.toml shows every setting that parts.py takes, with every choice, and nothing else. And every one that the code reads can be set, and the other way round."""
    out, there, table = [], {}, None
    for n, line in enumerate(example.splitlines(), 1):
        if re.match(r"(?:# )?\[options\.\w+\]", line): table = None; continue         # what stands there is for each add-on to say
        if head := re.match(r"(?:# )?\[(\w+)(?:\.\w+)?\]", line): table = there.setdefault(head[1], [n, {}, ""]); fields = {k: list for k in parts.SERVER} | dict(command=str) if head[1] == "servers" else parts.FIELDS.get(head[1]); continue
        if table is None: continue
        table[2] += line + "\n"; said = re.match(r"#?\s*(\w+) = (.+)", line)
        if not said: continue
        name, at = said[1], next(k for k, v in there.items() if v is table); table[1][name] = n
        try: value = tomllib.loads(said[0].lstrip("# "))[name]
        except tomllib.TOMLDecodeError: out.append((n, f"{name} = ... cannot be read when the # is taken away")); continue
        if fields is None or name not in fields: out.append((n, f"shows {name} in [{at}], and TerpPilot does not take that"))
        elif type(value) is not fields[name] or value not in parts.CHOICES.get((at, name), (value,)): out.append((n, f"shows {name} = {value!r} in [{at}], and TerpPilot refuses it"))
    for at, fields in {**parts.FIELDS, "servers": dict.fromkeys(parts.SERVER)}.items():
        first, shown, words = there.get(at) or (0, {}, "")
        if at in ("thinker", "spare", "helper"): shown, words = {**there.get("brain", (0, {}))[1], **shown}, words + there.get("brain", (0, {}, ""))[2]          # takes the same as the brain
        out += [(first, f"does not show {name}, which can be set in [{at}]") for name in fields if name not in shown]
        out += [(first, f'does not say that {name} in [{at}] can be "{c}"') for name in fields for c in parts.CHOICES.get((at, name), ()) if name in shown and f'"{c}"' not in words]
    every = "\n".join(code.values()); reads = {x for how in (r"\['(\w+)'\]", r"\.get\('(\w+)'(?:, \{\})?\)") for x in re.findall(how + r"(?:\.get\(|\[)'(\w+)'", every.replace('"', "'"))}
    out += [(0, f"the code reads {name} in [{at}], and that can not be set") for at, name in sorted(reads) if at in parts.FIELDS and name not in parts.FIELDS[at]]
    return out + [(0, f"nothing in the code reads {name}, which can be set in [{at}]") for at, fields in parts.FIELDS.items() for name in fields if not re.search(rf"""(?:\[|get\(|default\(|pop\()["']{name}["']""", every)]


def sentences(readme, tests):
    """Every sentence that the front page tells people to say is said in a test, word for word. What stands in quotes under "Something wrong?" is what they complain about."""
    plain = lambda s: " " + " ".join(re.findall(r"[a-z0-9']+", s.lower().replace("\u2019", "'"))) + " "
    said = plain("\n".join(tests)); text = re.sub(r"```.*?```|<[^>]+>|\]\([^)]*\)", lambda x: "\n" * x[0].count("\n"), readme.split("## Something wrong?")[0], flags=re.S)
    return [(n, f"tells people to say \"{s}\", and no test in lab/ says it") for n, line in enumerate(text.splitlines(), 1) for s in dict.fromkeys(re.findall(r'"([^"]+)"', line)) if plain(s) not in said]


def agree(read, code, tests, parts):
    """All of these: (file, line, what). read: gives a file of the project by its name."""
    found = {"ui/panel.html": pages(read("ui/panel.html")) + switches(read("ui/panel.html"), code), "setup.example.toml": settings(read("setup.example.toml"), code, parts), "README.md": sentences(read("README.md"), tests)}
    return [(f, n, what) for f, rows in found.items() for n, what in rows]


def where(name):
    """A file as it is called in the public copy. In the workshop the front page lies in release/public."""
    return next((p for p in (TOP / "release/public" / name, SRC / name, TOP / name) if p.is_file()), TOP / name)


def language_tests(tests):
    """Every language gets a turn, even when one group is run on another machine."""
    source = SRC / "languages.toml"
    try: core = set(tomllib.loads(source.read_text("utf-8")))
    except (OSError, ValueError) as e: return [(source, 0, f"cannot read the list of languages: {e}")]
    languages = core | {p.stem for p in (SRC / "languages").glob("*.toml")}
    bad = []
    for suite in ("tongue", "ends", "longtalk", "wordsdeep", "quiz", "hello", "barmic"):
        groups = [t.split()[1:] for t in tests if t.split()[0] == f"{suite}_test.py"]
        expected = languages | ({"en", "rules"} if suite == "longtalk" else set())
        # Without arguments, these four only take the languages in languages.toml. The others run everything.
        default = core if suite in ("wordsdeep", "quiz", "hello", "barmic") else expected
        codes = [c for group in groups for c in (group or default)]
        wrong = sorted(c for c in expected | set(codes) if codes.count(c) != int(c in expected))
        if wrong: bad.append((Path(__file__).resolve(), 0, f"{suite}_test.py: missing, repeated or unknown languages in the test groups: {', '.join(wrong)}"))
    return bad


def whole():
    """agree() with the project as it lies here."""
    sys.path.insert(0, str(SRC)); import parts
    text = lambda p: p.read_text("utf-8-sig")
    code = {p.name: text(p) for p in SRC.glob("*.py")}; tests = [text(p) for p in LAB.rglob("*.py") if p.name != "check.py"]
    return language_tests(TESTS) + [(where(f), n, what) for f, n, what in agree(lambda name: text(where(name)), code, tests, parts)]


# ---- the tests ---------------------------------------------------------------------
GOING = set()
TESTS.append("oneword_test.py")
TESTS.append("headings_test.py"); STRICT.add("headings"); ELSEWHERE["headings_real"] = "Chrome and a hidden desktop"
ELSEWHERE["dwell_real"] = "Chrome and a hidden desktop"
TESTS.append("signs_test.py")
TESTS.append("figures_test.py")
TESTS.insert(14, "extrasdeep_test.py"); STRICT.add("extrasdeep")
TESTS.insert(14, "undodeep_test.py"); STRICT.add("undodeep")
TESTS += ["mend_test.py", "launch_test.py", "sight_test.py rules", "strokes_test.py rules"]
TESTS += ["idle_test.py", "field_test.py"]
TESTS += ["been_test.py", "scribe_test.py", "truth_test.py"]
TESTS.append("plaintalk_test.py")
TESTS.append("formboxes_test.py")
TESTS.append("joins_test.py")
TESTS += ["horizon_test.py turns", "horizon_test.py others", "queued_typing_test.py", "chess_history_test.py", "chess_consent_test.py"]
ELSEWHERE["horizon_page"] = "Chrome and a hidden desktop"
ELSEWHERE["horizon_schedule"] = "WinForms and a hidden desktop"
TESTS.append("agentlog_test.py"); STRICT.add("agentlog")
TESTS.append("elsewhere_test.py")          # the stand-in for Windows: it is for Linux, and here it only says so
TESTS.append("restart_test.py")
TESTS.append("whole_test.py")
TESTS.append("dictabroad_test.py")
TESTS.append("onward_test.py"); STRICT.add("onward")
TESTS.append("facts_test.py"); STRICT.add("facts")
TESTS.append("outline_test.py")
TESTS.append("mixed_test.py")
TESTS.append("writing_safe_test.py"); STRICT.add("writing_safe")
TESTS.append("marked_test.py")
TESTS.append("shapes_test.py")
TESTS += [p.name for p in LAB.glob("publicgate_*.py")]          # only in the workshop: the public copy has no copy to build
ELSEWHERE["guardrun"] = "up to three minutes of its own, and only who changes lab/guardrun.py needs it"


for practice in "across asks_real attacker_real bulk call controls day drops follow guide guide_words long longday ordinary proof reader real right sight teach undo yourown".split():
    which = {"reader": " for pages and claude", "real": " for level", "yourown": " for popups"}.get(practice, "")
    ELSEWHERE[practice] += ", PowerShell 7 (pwsh on PATH)" + which


# How long the long ones take on GitHub's machines, in seconds. It only decides what starts first and which machine gets it: a test that is not here runs just the same.
SECONDS = {"soak_test.py forgets net brain limit without handless barred disk files sleep call lock ears over": 148, "voice/rules.py talk1": 90, "voice/rules.py talk2": 90,
           "agents_test.py sessions": 62, "agents_test.py on_it": 78,
           "horizon_test.py turns": 85, "horizon_test.py others": 80,
           "tongue_test.py ko": 132, "gecko_test.py": 113, "hearsay_test.py": 112, "tongue_test.py id vi": 96, "renew_test.py": 95, "mate_test.py": 92,
           "broken_test.py hangs": 85, "tongue_test.py ca he": 82, "longtalk_test.py es de fr pt it": 80, "far_test.py": 74, "tongue_test.py ru uk": 73, "been_test.py": 71, "pauses_test.py": 70, "sheet_test.py startup": 69,
           "tongue_test.py ja zh": 69, "tongue_test.py cs sk hu": 64, "longtalk_test.py ko": 63, "tongue_test.py nl pl sv": 63, "tongue_test.py el bg hr": 61, "narrate_test.py": 60, "tongue_test.py ar hi": 60,
           "voice/rules.py paint": 59, "broken_test.py slow empty odd": 58, "tongue_test.py ro tr": 58, "choices_test.py": 57, "longtalk_test.py ja zh": 55, "broken_test.py nonsense values dead": 50, "tongue_test.py da no fi": 50,
           "doors_test.py": 48, "latecare_test.py": 48, "listen_test.py plain": 48, "scribe_test.py": 48, "speakers_test.py plain": 48, "longtalk_test.py ca he": 47, "tongue_test.py th": 45, "interrupt_test.py": 42,
           "oneword_test.py": 42, "habits_test.py words heard routines schedules files": 41, "strokes_test.py rules": 41, "byname_test.py": 40, "attacker_test.py": 38, "asked_test.py": 36, "broken_test.py raises stumbles": 35,
           "captions_test.py": 35, "envelope_test.py": 34, "redpendeep_test.py": 34, "longtalk_test.py rules en": 33, "warm_test.py": 33, "handover_test.py": 32, "longtalk_test.py ar hi": 32, "tongue_test.py es de fr pt it": 32,
           "kit_test.py": 31, "programs_test.py": 31, "rightplace_test.py": 31, "deeds_test.py": 30, "forget_test.py": 30, "nearby_test.py": 30, "ownlanguage_test.py": 30, "questions_test.py": 30,
           "broken_test.py safe start files doctor speed": 29, "head_test.py": 29, "longtalk_test.py cs sk hu": 29, "runs_test.py": 29, "gaps_test.py": 28,
           "ownwords_test.py plain": 28, "phones_test.py": 27, "borrow_test.py": 26, "breath_test.py": 26, "longtalk_test.py id vi": 26, "said_test.py": 25, "mailweb_test.py words": 24, "meter_test.py": 24, "pdfform_test.py": 24,
           "chores_test.py": 23, "ends_test.py ja zh": 23, "ends_test.py nl pl sv": 23, "parts_test.py": 23, "space_test.py": 23, "configure_test.py": 22, "ends_test.py ca he": 22, "ends_test.py cs sk hu": 22,
           "ends_test.py el bg hr": 22, "everyday_test.py": 60, "lease_test.py": 22, "longtalk_test.py el bg hr": 22, "longtalk_test.py ru uk": 22, "pulse_test.py plain": 22, "ends_test.py ro tr": 21, "longtalk_test.py nl pl sv": 21,
           "release_test.py": 21, "small_test.py": 21, "agenda_test.py": 20, "ends_test.py da no fi": 20, "ends_test.py id vi": 20, "ends_test.py ru uk": 20, "servers_test.py": 20, "start_test.py": 20, "ends_test.py ar hi": 19,
           "papers_test.py": 19, "scrub_test.py": 19, "agentlog_test.py": 18, "ends_test.py ko": 18, "ends_test.py th": 18, "first_test.py": 18, "longtalk_test.py da no fi": 18, "pointat_test.py": 18, "recalls_test.py": 18,
           "settingsdeep_test.py": 20, "undodeep_test.py": 30, "addon_together_test.py": 60}


for test, times in [("wordsdeep_test.py", (40, 70, 45, 50)), ("quiz_test.py", (9, 65, 45, 40)), ("hello_test.py", (20, 40, 45, 30))]:
    SECONDS.update({test + codes: seconds for codes, seconds in zip(LANGUAGE_GROUPS, times)})


def longest(some): return sorted(some, key=lambda t: (-SECONDS.get(t, 9), t))          # one that starts last and takes two minutes keeps everybody waiting


def share(some, which, of, lanes=4, reading=30):
    """What machine `which` of `of` runs. The longest go first, each to whoever is free first, as if all of them stood side by side. The first machine reads the files before that.
    Each test goes to exactly one, and all machines work out the same, in whatever order the list is."""
    free, mine = [(reading if m == 1 else 0, m, lane) for m in range(1, of + 1) for lane in range(lanes)], []
    heapq.heapify(free)
    for t in longest(some):
        at, m, lane = heapq.heappop(free); heapq.heappush(free, (at + SECONDS.get(t, 9), m, lane))
        if m == which: mine.append(t)
    return mine


def gone(folder):
    """Takes a folder of ours away. Git writes its files read-only, and a program that is just ending may still hold one."""
    def loose(do, path, _):
        try: os.chmod(path, 0o666); do(path)
        except OSError: pass
    for _ in range(20):
        shutil.rmtree(folder, onerror=loose)
        if not folder.exists(): break
        time.sleep(.25)


def end(p): subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, creationflags=HIDE); p.wait()


def run(test, tmp, limit=170):
    """One test in a temp folder of its own: (exit code, seconds, what it printed)."""
    own = Path(tempfile.mkdtemp(prefix=name(test) + "-", dir=tmp)); env = {k: v for k, v in os.environ.items() if not k.startswith(("TERPPILOT_", "TERPPILOT_"))}
    env.update(TEMP=str(own), TMP=str(own), TERPPILOT_SETUP=str(own / "none.toml"), TERPPILOT_DATA=str(own / "data"), PYTHONUTF8="1", PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1",
               TERPPILOT_LAB=f"check-{name(test)}-{own.name[-6:]}")        # what somebody plays on this PC meanwhile is not the test's business: with a voice in it, a spoken yes would not count
    # One that hangs says where: Python loads this file by itself, and shortly before the time is up it prints the line every thread stands on
    (own / "late").mkdir(); (own / "late/sitecustomize.py").write_text(f"import contextlib, faulthandler\nwith contextlib.suppress(Exception): faulthandler.dump_traceback_later({max(limit - 5, 1)})\n", "utf-8")
    env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(own / "late"), env.get("PYTHONPATH"))))
    start = time.perf_counter()
    with open(own / "said.txt", "w+b") as said:
        p = subprocess.Popen([sys.executable, str(LAB / test.split()[0]), *test.split()[1:]], cwd=TOP, env=env, stdin=subprocess.DEVNULL, stdout=said, stderr=subprocess.STDOUT, creationflags=HIDE); GOING.add(p)
        try: code = p.wait(limit)
        except subprocess.TimeoutExpired: end(p); code = f"not done after {limit} s"
        except KeyboardInterrupt: end(p); raise
        finally: GOING.discard(p)
        said.seek(0); return code, time.perf_counter() - start, said.read().decode("utf-8", "replace")


TESTS.append("speechguards_test.py")
STRICT.add("speechguards")
TESTS.append("codex_planner_test.py")
STRICT.add("codex_planner")
TESTS.append("pc_kbd_test.py")
TESTS.append("pc_mic_test.py")
TESTS.append("delivery_test.py")
STRICT.add("delivery")


def failures(text):
    """The lines that say what went wrong, or the end of it when it broke off."""
    rows = [x for x in text.splitlines() if re.match(r"\s*(FAIL|BAD|WRONG)\b", x)]
    return "\n".join("      " + x[:500] for x in rows or (text[text.index("Timeout ("):].splitlines()[:160] if "Timeout (" in text else text.splitlines()[-25:]))


def say(good, test, seconds, more=""):
    print(f"{'PASS' if good else 'FAIL'}  {test:58}{seconds:6.1f} s{more}", flush=True)


def tests(picked, tmp, once=False):
    """Runs them side by side. One that fails because the PC was busy passes when it is alone; one that found a mistake does not. Both are told."""
    lock, stopped, again, bad = threading.Lock(), threading.Event(), [], []
    def one(test):
        code, seconds, text = run(test, tmp)
        if stopped.is_set(): return
        with lock:
            if code == 0: return say(True, test, seconds)
            if code != 75 and (once or name(test) in STRICT): bad.append(test); say(False, test, seconds, f"   exit {code}"); print(failures(text), flush=True)
            else: again.append((test, code, text)); print(f"      {test} did not pass and gets a second try, alone", flush=True)
    with ThreadPoolExecutor(int(os.environ.get("CHECK_AT_ONCE") or min(4, os.cpu_count() or 2))) as pool:
        try:
            # The add-on kit times a real cold load against 400 ms. Paint
            # times Stop plus a complete second drawing against two seconds.
            # The start with every add-on is timed too. Measure each on its own.
            def timed(test):
                return name(test) in ("devaddons", "addon_together") or test == "voice/rules.py paint"
            for test in picked:
                if timed(test):
                    pool.submit(one, test).result()
            jobs = [pool.submit(one, t) for t in picked if not timed(t)]
            while not all(j.done() for j in jobs): time.sleep(.05)         # Ctrl+C gets through here, and not while Windows waits for a thread
        except KeyboardInterrupt:
            stopped.set(); pool.shutdown(wait=False, cancel_futures=True)
            for p in list(GOING): end(p)
            raise
        for j in jobs: j.result()
    for test, code, text in again:
        second, seconds, more = run(test, tmp)
        if second == 75:
            if code == 75:
                print(f"LOOK  {test}: other tests had the spare clipboard both times, so it was not tried", flush=True)
            else:
                bad.append(test)
                say(False, test, seconds, f"   exit {code} on the first try, clipboard busy on retry")
                print(failures(text), flush=True)
            continue
        say(second == 0, test, seconds, "   at the second try. The first said:" if second == 0 else f"   exit {second}, twice"); print(failures(text if second == 0 else more), flush=True)
        if second: bad.append(test)
        elif CI: print(f"::warning title=Not steady::{test} passed only at the second try")
    return bad


def main(words):
    once, words = "once" in words, [w for w in words if w != "once"]; start, quick, part = time.perf_counter(), words == ["quick"], None
    if any(w.startswith("share=") for w in words):
        part = re.fullmatch(r"share=([1-9]\d?)/([1-9]\d?)", words[0]) if len(words) == 1 else None; part = part and (int(part[1]), int(part[2]))
        if not part or part[0] > part[1]: print("A share is said like share=2/3, the second of three, and with no names of tests beside it"); return 2
        words = []
    unknown = set(words) - {"quick"} - {name(t) for t in TESTS}
    if unknown or quick != ("quick" in words): print(f"There is no test called {', '.join(sorted(unknown)) or 'quick beside others'}. These run here: {', '.join(map(name, TESTS))}"); return 2
    if missing := [m for m in ("pyflakes", "aiohttp", "playwright") if not importlib.util.find_spec(m)]:
        print(f"{', '.join(missing)} is missing. Once: {sys.executable} -m pip install -r lab/requirements.txt"); return 2
    tmp = Path(tempfile.mkdtemp(prefix=".check-", dir=TOP)); (tmp / ".gitignore").write_text("*\n", "utf-8"); bad, failed = [], []      # next to the project: workers.py keeps out of AppData, where the usual one is
    try:
        if quick or not words and (not part or part[0] == 1):
            paths = files(); bad = read(paths, tmp) + whole() + loaded(SRC); say(not bad, f"{len(paths)} files read", time.perf_counter() - start)
            for p, line, what in bad:
                at = p.relative_to(TOP).as_posix(); print(f"      {at}:{line}  {what}")
                if CI: print(f"::error file={at},line={max(line, 1)}::{what}")
            for n in sorted({p.name[:-8] for p in LAB.glob("*_test.py")} - set(map(name, TESTS)) - set(ELSEWHERE)): print(f"LOOK  nothing runs lab/{n}_test.py. Put it on one of the two lists in lab/check.py")
        if not quick:
            subprocess.run([sys.executable, "-c", "import comtypes.client as c; c.GetModule('UIAutomationCore.dll')"], capture_output=True, creationflags=HIDE)      # written once per PC; two tests that write it at once spoil it
            picked = share(TESTS, *part) if part else longest(t for t in TESTS if not words or name(t) in words)          # shared out before anything is left out: every machine has to come to the same
            if part: print(f"Share {part[0]} of {part[1]}: {len(picked)} of {len(TESTS)} tests", flush=True)
            if not CHROME and "sheet_test.py startup" in picked: picked.remove("sheet_test.py startup"); print("LOOK  no Chrome here, so lab/sheet_test.py was left out")
            if not CHROME and not os.environ.get("TERPPILOT_CHROMIUM") and "barmic_test.py" in {x.split()[0] for x in picked}: picked = [x for x in picked if x.split()[0] != "barmic_test.py"]; print("LOOK  no Chrome here, so lab/barmic_test.py was left out")
            if not shutil.which("node") and "mate_test.py" in picked: picked.remove("mate_test.py"); print("LOOK  no Node.js here, so lab/mate_test.py was left out")
            if CI and "bell_test.py" in picked: picked.remove("bell_test.py"); print("LOOK  nobody has tried yet whether Windows keeps timers for programs on GitHub's machines, so lab/bell_test.py was left out")
            failed = tests(picked, tmp, once)
    except KeyboardInterrupt: print("stopped"); return 130
    finally:
        gone(tmp)
    print(f"{'all good' if not bad and not failed else f'{len(bad)} mistakes in the files, {len(failed)} tests failed: ' + ', '.join(map(name, failed))}, after {time.perf_counter() - start:.0f} s", flush=True)
    return int(bool(bad or failed))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
