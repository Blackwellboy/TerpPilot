# What the short commands do

For people who work on the code. What to say is in the [manual](MANUAL.md#use-it).

## reflex.match(text, screen=None, desktop=None, context=None) -> list[Step] | None
None: a model has to do it (or it is not clear). A list: do these in order, no model. All of the words were understood, or it is None.
`screen` Screen|None, `desktop` Desktop|None. `context`: dict or None, every key optional:
    rolling: bool     the page scrolls by itself now ("faster", "slower", "that's good")
    choice: int       so many numbers are on the screen: "seven" gives {"do":"pick","n":6}
    last: str         the request before this one, if it was done or is being done: "no wait, make that four"
    sought: bool      something was looked for: "next one" gives {"do":"onward"}
    routines: list    names of routines: saying one gives {"do":"run routine","name":...}
    lang: str         "en", "de", "es", "fr", "pt", "it", or "any" (default: English and all of them, where it is unmistakable)
    look: callable    reads the window and gives its rows (called at most once, only when needed). Without it: screen.rows after one screen.read()
    now: datetime     for tests

Whole requests: call `match(text, ...)` first. If None: `parts(text)`, and match each part, one after the other, on the screen that is in front THEN;
the first part that gives None goes with all the rest to the brain (tell it what is done already). "open Files and maximize it" comes back whole; "open Files and click Downloads" is None as a whole, but its parts match.

### The steps. Same words as prompts.py where there is one
    {"do":"click","id":5}  {"do":"menu","path":["File","New"]}  {"do":"scroll","way":"down"}  {"do":"set","id":8,"value":"..."}
    {"do":"type","text":"..."}        only said word for word ("type hello"), with a text box under the cursor
    {"do":"key","keys":"escape"}      escape, tab, enter, arrows, ctrl+c ... (enter can send something: the gate decides as for a brain's step)
    {"do":"mark","id":5}  {"do":"open","app":"Firefox"}  {"do":"go","url":"https://...","name":"youtube"}  {"do":"window","window":2}  {"do":"undo"} (with "n":3 or "all":true)
    {"do":"pc","act":...}  act: volume (to: 0-100), louder, quieter (by: so much), mute, unmute, mute microphone, unmute microphone, play, pause, next, previous, brightness (to: 0-100), brighter, darker (by: so much),
          dark mode, light mode, screenshot (with "of":"window" only the one in front), lock, sleep, screen off, restart, shut down, log out, empty trash, wifi on, wifi off, bluetooth on, bluetooth off,
          do not disturb on, do not disturb off, night light on, night light off, show desktop, overview, next workspace, previous workspace, workspace (to: 1-20), move to workspace (to: n, "next" or "previous"), airplane mode on, airplane mode off, sound output (to: "headphones"), battery, disk space, what is playing
          on the window in front: minimize, maximize, restore, full screen, leave full screen, close, left half, right half, other screen
          in a browser: back, forward, reload, new tab, close tab, next tab, previous tab (zoom and reopening a tab come as keys)
    {"do":"timer","seconds":600,"for":"pasta"}                       a countdown. "for" can be missing; "to call mom" keeps its "to"
    {"do":"timer","at":"06:30","on":"2026-12-26","seconds":n,"alarm":true,"for":"..."}   once, at a clock time (local). "seconds" is how far away that is now. No "alarm": a reminder
    {"do":"timer","at":"09:00","days":[0,1,2,3,4],"for":"..."}       comes back; 0 is Monday      {"do":"timer","every":30,"for":"..."}  every so many minutes
    {"do":"timer","cancel":"pasta"}   by its name, by when it rings or how long it was set for ("7 am alarm", "morning alarm", "ten minute timer"). "timer", "alarm", "reminder": the only one there is, if it can be called that. "all timers", "all alarms", "all reminders". While that one rings, it only goes quiet
    {"do":"timer","snooze":10}      {"do":"timer","list":true}  how long is left
    {"do":"remember","note":"..."}  {"do":"forget","note":"..."}  {"do":"routine","name":"stream mode","goals":[...]}
    {"do":"private","name":"Chase","sure":true}  {"do":"private","list":true}  {"do":"private","name":..,"off":true,"sure":..}   not sure: only if desktop.has(name), as on the Mac
### Steps that only a reflex makes: the pilot does these itself
    {"do":"quit","app":"Spotify"}                    desktop.quit
    {"do":"arrange","windows":[{"name":"firefox","way":"left half"},{"name":"","way":"right half"}]}   "" is the window in front. way: left/right/top/bottom half, left/right/middle third, left/right two thirds, top left .. bottom right, maximize, minimize, restore, full screen, center, other screen
    {"do":"search","id":8 or missing,"words":"lofi","url":"https://..." or missing}    write it into that box and press enter, or else go to the address
    {"do":"numbers"}  {"do":"choose","ids":[4,9]}    show a number on everything / on these, then ask which. The next words go through context["choice"]
    {"do":"pick","n":6}                              the n-th of those, counted from 0
    {"do":"seek","words":"refund policy","up":false} scroll until it is seen, and mark it      {"do":"onward"}  the next place
    {"do":"roll","way":"down","slow":false}  {"do":"pace","faster":true}  {"do":"halt roll"}   scrolls by itself until told
    {"do":"unmark"}  {"do":"erase"} (take back what was just typed)  {"do":"aloud"} (read the selection to them)
    {"do":"watch","shows":"Build Succeeded"} or {"do":"watch","progress":true}   {"do":"unwatch"}
    {"do":"how","path":["View","Zoom","Zoom In"]}    say and show where that command is
    {"do":"film","by":30} {"do":"film","to":150} {"do":"film","skip":"ad"} {"do":"film","skip":"any"}   YouTube, in seconds
    {"do":"run routine","name":"stream mode"}
OWN = the set of "do" that no brain can do better: if one of these fails, tell the user, do not hand it to the brain.

## Others in reflex.py
    parts(text) -> list[str]         one request after the other
    kept(text) -> Step | None        remember / routine / private; match() asks it as well
    pick(text, n, sure=False) -> int | None      "the second one" of n, from 0        may_pick(text) -> bool   it may be the beginning of a number
    shaped(text) -> bool             looks like a finished short command: worth trying before the longer pause is over
    rolls(text) -> bool    is_later(text) -> bool ("tell me when ...")    lasting(90) -> "1 minute 30 seconds"
    in_order(rows) -> rows as one reads them        says(row, want) -> bool  for seek       number("forty seven") -> 47
    told(step) -> str                a sentence for a timer ("Okay, 10 minutes for the pasta") and other short steps, "" where nothing need be said

## words.py
    clean(text) -> str               small letters, no accents or marks, one space: "Open, Größe!" -> "open grosse"     words(text) -> list[str]
    verdict(text, question="") -> "yes" | "no" | None          with the question, "send it" is no yes to deleting. A question back is None
    is_stop(text)  is_enough(text) (while it scrolls)  is_goodbye(text)  only_answer(text)  -> bool
    mode(text) -> "hush" | "loud" | "dictate" | None    ends_dictation(text) -> bool    dictated(text) -> str | None (None: "scratch that")
    settles(text) -> float seconds of quiet that mean it is over     stump(text) -> str | None  what to ask back after half a request     whole(begun, rest) -> str
    mend(text) -> str                names that listeners get wrong. Call it once on everything that was heard
    wants_words(text) -> bool        is something to be told?      goes_on(text) -> bool   more to do after the window is up
    alike(a, b) -> float 0..1        best_row(name, rows, going=False, any=False) -> Row | None    the one control of that name; None if none or several
    rows_named(name, rows, going=False, any=False) -> list[Row]
