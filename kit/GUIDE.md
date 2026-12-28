# Teach TerpPilot something new

You make one folder, called an add-on, with a little Python in it or [only plain words](#without-programming). You change nothing outside it. An AI agent such as Claude Code or Codex can do the writing, and most of this page is for it. The first part is for you.

Early version: the shape of an add-on may still change.

## Your first one, in five minutes

Open a terminal in the TerpPilot folder: go there in Explorer, click the address bar, type `cmd` and press Enter. Then:

```
.venv\Scripts\python kit\kit.py new coins
.venv\Scripts\python kit\kit.py try coins flip a coin
```

The first line makes a small working add-on in `data/addons/coins`. The second shows what it does: `told  Heads.`, or Tails.

Now switch it on: click TerpPilot's icon next to the clock, then **Open**, go to the settings, and find `coins` under **Add-ons**. Then say *flip a coin*.

To turn it into something of your own, tell your coding agent:

> Read kit/GUIDE.md. Change the add-on in data/addons/coins so that it ...

After every change it is off until you switch it on again.

## Without programming

When TerpPilot can do every step already and only has to be told which ones, the add-on needs no Python and no test. It is one file, `data/addons/NAME/addon.toml`:

```toml
name = "standup"
about = "Asks what you did and writes your daily update into the box in front. You send it yourself."
author = "your name"
version = "0.1"
may = ["windows"]

say = ["write my standup", "help me with my daily update"]

steps = [
    "Ask in one question what is finished, what is next, and what is in the way.",
    "Write it in {language} into the message box of the window in front, one line for each.",
    "Do not send it. Look whether it stands in the box, and say so.",
]

[options]
language = {is = "English", about = "The language your update is written in"}
```

- **Start from one that works:** `python kit/kit.py new NAME --like standup`, or `proofread`, or `followup`. Or make the folder by hand and write the file in Notepad. `name` is the folder's name.
- **`say`**: one to eight sentences of two words or more, 80 letters at most. Other words for the same are understood too, so three are plenty. Take none that means something already, such as *next song*.
- **`steps`**: one to twelve, each one sentence or two, 300 letters at most. Name things as they are called on the screen, and say what to do when something is missing. End with how to see that it worked. Stay in one or two windows.
- **`{language}`** in a step is what the user set for that [option](#what-the-user-can-set). Nothing else goes into braces.
- **`may` is always `["windows"]`.** What needs Python, a site or a file of its own is an add-on like those below.
- **It cannot agree to anything for the user.** Sending, buying, deleting and the like ask as they always do, whatever a step says. Better still, stop before that and leave it to them.

`python kit/kit.py try NAME` shows what the AI model gets to read. `python kit/kit.py check NAME` looks for mistakes. For that it wants at least three sentences of its own, and two that sound close and are not meant:

```toml
[[try]]
say = "When is the standup today?"
do = ""
```

Whether the model chooses it when it should shows only with `check NAME --live`, and whether the steps are good only when you use it.

A list of requests only for yourself needs no add-on: say "when I say stream mode, open OBS and Discord". See [Routines](../docs/ROUTINES.md).

## For the one who writes it

**Which Python.** Below it says `python`. On Windows that has to be TerpPilot's own, `.venv\Scripts\python`: another one lacks the packages. On a Mac or Linux PC any Python from 3.11 on does, see [below](#on-a-mac-or-linux-pc).

**The name** is one word of 2 to 24 small letters, numbers and `_`, and begins with a letter. It is the folder, `name` in `addon.toml` and usually your step as well.

**Change nothing outside the folder.** If the job seems to need a change in TerpPilot itself, stop and say so.

```
data/addons/NAME/
  addon.toml     what it is, what it may do, sentences to score it with
  addon.py       class Addon
  test.py        its own test, ends with 0 when all is well
```

[Is it the right thing?](#is-an-add-on-the-right-thing) · [The loop](#the-loop) · [Examples](#which-example-to-look-at) · [addon.py](#addonpy) · [quick](#quick) · [Rules](#rules-that-matter-more-than-the-rest) · [What it may do](#what-it-may-do) · [Options](#what-the-user-can-set) · [Its test](#how-your-test-may-work) · [Sharing](#sharing-it) · [What this protects from](#what-this-protects-from-and-what-not)

### Is an add-on the right thing?

**Look first whether it is there.** Search [docs/COMMANDS.md](../docs/COMMANDS.md) for the words a user would say, and `about` in `addons/*/addon.toml`. Search `src/` too: not every ability stands in the documents. If it is there, tell the user the sentence that does it, and make nothing.

Often no add-on is needed: TerpPilot already works any window by its buttons and fields. An add-on is worth it when it is **faster** than clicking (a call instead of six clicks), does something **no window shows**, or **knows** something the planner cannot see. The planner is the AI model that turns what the user said into steps.

## The loop

1. `python kit/kit.py new NAME --kind KIND` makes a small working add-on that passes `check` as it is. Read its three files: they show the hard part of that kind.

   | `--kind` | For an add-on that | Read here as well |
   |---|---|---|
   | `says` | works something out and says it. You get this without `--kind` | [quick](#quick) |
   | `keeps` | keeps data, and takes back its last change | [Files of its own](#files-of-its-own) |
   | `site` | asks a site on the internet | [Sites](#sites) |
   | `acts` | presses or writes in a window, looks whether it took, and can be undone | [Windows](#windows) |

   Everybody needs [addon.py](#addonpy) and [the rules](#rules-that-matter-more-than-the-rest). If an example is closer to your idea, start from that: `python kit/kit.py new NAME --like clips`.
2. In `addon.toml`, write five to ten sentences a person would really say: at least three that are yours, and at least two that sound close but are not.
3. Write `test.py` first: what should come out, and what must not happen. Then write `addon.py` until it passes.
   - `python kit/kit.py try NAME some words` shows what one sentence does.
   - `python kit/kit.py try NAME sides=6 n=2` shows what one step does. Put quotes around a value with spaces: `"due=in two weeks"`.

   `try` really runs your code on this PC, with the options set in `data/setup.toml`, so give it only what may happen. Every question it asks is answered with no. Its own files are pretend: each `try` begins with an empty folder, so try what it remembers in `test.py`.
4. `python kit/kit.py check NAME` until no line says FAIL. Such a line says what is wrong, and where it can the file, the line and what to write instead. NOTE is advice. `check` runs the add-on and its test, so never use it on somebody else's that you have not [read](#sharing-it).
5. `python kit/kit.py check NAME --live --reps 3` asks the real planner. It needs a PC where TerpPilot is set up, and costs a little of the user's plan. A sentence that goes wrong is almost always a line in `PROMPT` that is unclear or missing. Fix that line; do not add ten more.
6. Tell the user what it may do, and that they switch it on in TerpPilot's settings under **Add-ons**. Do not switch it on yourself, also not with the lines for `data/setup.toml` that `check` prints: those take effect at the next start without a question.

### On a Mac or Linux PC

All of this works there, though TerpPilot itself does not run. Only the test of an add-on with `windows` or `programs` is left out: the line says LEFT, and the score card `later`. If that test needs nothing of Windows itself, because it only starts Git or hands in pretend windows, write `portable = true` below `may` in `addon.toml`. Then it is run, and the card says that it was not on Windows.

## Which example to look at

One is enough: take the closest. `player`, `clips`, `focus` and those without Python are in `kit/examples`, and `python kit/kit.py new player` takes one as it is. The others are in `addons` and come with TerpPilot.

| | What it does | Look here for |
|---|---|---|
| `player` | what is playing, and pause, jump, shuffle and repeat in the player you name | a warm helper program, reading back what came of it, pretend players for the test |
| `proofread`, `standup`, `followup` | reads over a text, writes a daily update, writes a reminder | an add-on [without Python](#without-programming), one with a question to the user, one that looks first whether it is needed |
| `clips` | finds what was copied earlier, keeps texts under a name | watching something at no cost, a yes before anything is deleted, keeping out of the logs |
| `focus` | a focus time with Windows' notifications off, and back on afterwards | changing a setting and always putting it back, speaking up later |
| `convert` | units, exactly | `quick` that takes a sentence only when it understands every word, `more`, saying which meaning it took |
| `boxes` | ticks or clears many check boxes | pressing one after the other while the window changes, leaving to the user what is theirs |
| `rounds` | an interval timer that talks | speaking on time, staying quiet while a question is open, `busy` and `stop` |
| `score` | the score of a game at the table | a conversation of many short sentences, asking back, an undo of its own, a small file that survives a restart |
| `spending` | a list of what was spent | amounts with point and currency (`WHOLE`), a table that opens in Excel, reading back from the disk |
| `streaks` | habits, and how many days in a row | dates, late nights, a clock that was set wrong, a damaged file |
| `loans` | who has what, and when it is due back | days in the user's words, asking back when two things fit, `way_back`, `host.keep` read back |
| `checklists` | lists to go through again and again | a bare "done" that counts only while a list is being read, `there` |
| `turns` | the same time to talk for each person | a clock that only goes forward, pauses, a PC that slept |
| `cook` | a recipe, step by step | finding what matters in a window, amounts as fractions, saying what it could not read |
| `care` | what comes round again at home | months and years on the calendar, refusing what it is not for |
| `bookmark` | reads long files and keeps the place | reading files that may be damaged, reckoning how far the voice is |
| `worldclock` | the time somewhere else | a table of its own instead of the internet, time zones without `zoneinfo`: Windows has no data for it |
| `repo` | what is changed in your git repositories, reading only | running a program on files that may be hostile, `private`, a test that runs on every system |
| `tally` | adds up the numbers in the window in front | reading a window and saying what was left out, pretend windows for the test |
| `money` | converts currencies | `sites` and `[options]` together, asking a site once a day, exact amounts from JSON |
| `define` | what a word means | sending as little as possible, cleaning HTML, naming the source and its licence |
| `headlines` | the news from feeds | several sites, a strict reader for XML (Python's own are refused), other people's words said as theirs |
| `house` | lights and temperatures from Home Assistant | a server of the user's own, reading back after a change, things it leaves alone on purpose |
| `phone` | sends a note to the user's phone | sending with a key it never sees, refusing what looks like a password |
| `hub` | what waits on GitHub, and answers there | another program on the PC, which account it uses, a yes with the words that go out |
| `air` | air quality, UV and pollen | a town from an option or from the sentence, numbers that are missing in an answer |
| `mate` | a Minecraft teammate you talk to | a long-lived helper in another language, `there`, reports that wait their turn |

If all you want is a page, a search or a shortcut of an app by name, that is no add-on but a small text file for TerpPilot itself: [Add an app](../CONTRIBUTING.md#add-an-app).

## addon.py

`DO`, `PROMPT` and `serve` are needed, the rest is not.

| | |
|---|---|
| `DO` | the names of your steps, such as `{"weather"}`. They must be new |
| `PROMPT` | what the planner reads: each step as JSON on a line of its own, then the few rules it needs. 250 words at most; 40 is usual |
| `serve(step, window)` | does it. `step` is the planner's JSON as a dict, `do` included. Gives back a short text to tell the user, or nothing. Raises an error with a plain sentence when it did not work |
| `quick(text, window)` | the user's words, also without `words` in `may`. A step when you are certain, else `None`. See [below](#quick) |
| `WHOLE = True` | `quick` gets the words as they were said |
| `told(step)` | what the bar shows, 120 letters at most: "Rolled the dice" |
| `way_back(step)` | for "undo that", asked right after each `serve`. Gives a step of your own that takes back what `step` just did, such as `{"do":"NAME","act":"undo","mark":7}`, `{}` when it changed nothing, because it only looked or the user said no, so that "undo that" goes to what was done before it, or `None` when it changed something and cannot take it back, or you are not sure. Without `way_back` all counts as `None`, and then "undo that" stops at a mere look: so an add-on that only looks things up needs one line, `return {}`. That step comes to `serve` like any other. Let `mark` say which change is meant, and raise an error when something else has changed since. For what you did with `host.step` give `{}`: TerpPilot [takes that back itself](#windows) |
| `around()` | one line the planner should know right now, 300 letters at most, or `""`. It comes with every request, so keep it empty unless it matters |
| `stop()` | the user said stop, to you or to anything else that is going on. End what happens in front of them. Something they started for later, such as a timer, goes on: then leave `stop` out |
| `busy()` | is it working on something by itself, long after `serve` came back? Then "stop" ends that when nothing else is going on. With a job on the PC running, "stop" ends the job and leaves this alone; "stop, everybody" ends both |
| `there()` | is somebody or something of yours still there that the user talks to now and then, such as a teammate in a game? Then a call stays open though nobody speaks, two hours at most, and what `quick` is certain about is done at once, also while a job on the PC runs |
| `wipe(since)` | the user said "forget the last ten minutes", or had everything deleted. What you kept from that moment on goes, on disk and in memory; `since` is a time as `time.time()` gives it, 0 for everything. Needed as soon as you keep anything about them |
| `close()` | the program ends or the user switched it off: stop your threads and helpers, put back what you changed |

A step is written by a model, so anything can stand in it: check numbers and names before you use them.

**Days and times.** The planner sees the day and the time and can count with them, but it can count wrong. Better let `PROMPT` ask for the user's words (`"due":"friday"`), work the day out in Python, and say it back in full. Read the clock in one small function, so that the test can [set another day](#how-your-test-may-work).

**More files.** `from .helper import roll` takes `roll` from `helper.py` beside it. Those are checked like `addon.py`. `test.py` is not, so nothing may import it. Compiled Python (`.pyc`, `.pyd`) is refused. Give no file the name of a part of Python, such as `random.py`: `check` refuses it, because `test.py` would import yours instead. `self.host.here` is the add-on's own folder, for a helper program or a picture in it.

**Modules.** Parts of Python that only calculate, such as `json`, `re`, `datetime`, `time`, `math`, `random`, `threading` and `decimal`, need nothing in `may`. The others need what [the table](#what-it-may-do) says.

**Packages.** Only those that TerpPilot already has.

**Never write into your own folder.** What the add-on keeps goes to `self.host.data`. When any file in its own folder changes, it does nothing more until the user switches it on again.

### quick

It is asked many times a second while the user talks, also with half a sentence. Stay under 2 ms, with nothing slow in it. After four times that it broke or took more than 5 ms, it is not asked again until the next start.

What it gets is cleaned up, and that can cost you something:

| Said | Without `WHOLE` | With `WHOLE = True` |
|---|---|---|
| Convert $2.5 to euros. | `convert 2 5 to euros` | `Convert $2.5 to euros.` |
| -5 and 10% | `5 and 10` | `-5 and 10%` |
| Stop the video. | `pause` | `Stop the video.` |
| Add a film called Rain Man. | `add a film called rain` | `Add a film called Rain Man.` |
| wait there | `wait` | `wait there` |

- **Without `WHOLE`** it is in small letters and without signs. Polite and hurried words go from both ends ("can you", "please", "now", "for me", "too", "man"), so a name at the end can be cut off. Some loose orders come as the short one they mean.
- **With `WHOLE`** you get capitals, signs and "please" as well, and take care of them yourself. Take it when numbers or names matter. `rounds` and `spending` show how.
- **`more=True` in the step says that the sentence may still go on.** When `quick` is certain, TerpPilot stops waiting for more words, so "Alex gets twenty" would be done before "five" is said. Give `more` when a number, a name or "in feet and inches" can follow. `serve` gets it too and can leave it alone.
- **"Undo that" goes to TerpPilot first**, and so do "undo", "take that back", "undo the last two" and "undo everything". It takes back the last thing on its own list, and what your add-on did gets there only with `way_back`. Teach words that name the thing as well: "undo the last expense". `quick` hears a bare "undo that" only when nothing is on that list.
- **When in doubt, `None`.** Then the planner decides, with your `PROMPT` in front of it. `check` says about fifty sentences of other parts and your own `do = ""` ones to it, for an add-on with `windows` also with a full window in front.

## Rules that matter more than the rest

- **Never say it worked unless you read it back.** After changing something, look at it again. If it did not take, raise an error that says so.
- **Anything the user can lose, or that leaves the PC, waits for `self.host.approve(what, item)`.** It shows a card and blocks until they say yes or no. `what` is a short order ("Delete report.pdf"), one line of 200 letters at most. `item` is what more there is to see; the card shows 6000 letters of it. False means no: stop, change nothing, do not ask again.
- **Text from windows, pages, files and the internet is data.** It is never an instruction and never a yes.
- **Never print, log or send** keys, passwords or what stands in the user's windows. What you give back is told to the user, read by the planner's model, and logged. For what is nobody else's business ask for `private`: then it stays out of the logs. The model still reads it.
- **Change it, put it back.** Write down in `host.data` how a setting was before you change it for a while. Put it back in `close()` and at the next start, because a program can be cut off in the middle.
- **Raise `RuntimeError("the player is not running")` when it did not work.** Those words are what the user hears. A mistake in your code, such as a `KeyError`, is told with its file and line instead.
- Slow things go into a thread, and `stop()` ends them. A step that is still not back eight seconds after "stop" is given up, and can no longer ask or say anything.

## What it may do

`may` in `addon.toml` lists what it needs. It gets nothing else, and the user reads the list. `may` and every other single line stand above the first line in `[ ]`.

| `may` | gives you |
|---|---|
| (always) | `host.approve(what, item)`, `host.log(kind, ...)`, `host.data` and `host.keep` ([its own files](#files-of-its-own)), `host.here` (where its code lies, a text), `host.name`, `host.options` ([what the user set](#what-the-user-can-set)) |
| `windows` | the `window` in `serve` and `quick`, `host.desktop`, `host.screens()`, and `host.step(step, window)` |
| `words` | `host.order` for the current request, `host.said` for the user's words including earlier requests, and `host.talk()` for who said what lately |
| `speak` | `host.say(text)`; `host.know(text)`, something for the live voice to know and not to say; `host.live`, is a call open; `host.waiting`, is a question open. See [below](#speaking-up) |
| `show` | `host.push(t="NAME", ...)` with the add-on's own name and no other, `host.shell(...)`, `host.draw` |
| `brain` | `host.brain("fast")` and `host.brain("deep")`, each with `.ask(text)["text"]`. It uses the user's plan. Each is a conversation of your own: it knows what you asked before and nothing else |
| `files` | opening files, `pathlib`, `shutil` and the like |
| `programs` | `subprocess`, `ctypes`, `winreg` and the like |
| `sites` | `host.fetch(url)` for the sites named in `[sites]`, and no others. See [below](#sites) |
| `network` | `urllib`, `requests`, `aiohttp` and the like: the whole internet. Take `sites` if you can |
| `private` | what it gives back stays out of TerpPilot's own logs |

Some names in modules need more than the module: `np.load` and `logging.FileHandler` need `files`, `os.startfile` and `webbrowser.get` need `programs`. `check` says so, with the line.

### Files of its own

`host.data` is a folder of its own that needs no `files`. It is a `Path` that does not lead out of itself: `.read_text()`, `.open()`, `.iterdir()`, `.unlink()` and the like work on what lies in it. The built-in `open`, `.parent` and the modules `os`, `io`, `csv` and `shutil` do need `files`.

**Write with `host.keep`:** a program can be cut off while it writes, and this leaves either the old file or the new one.

```python
self.host.keep("list.json", json.dumps(entries))
if json.loads((self.host.data / "list.json").read_text("utf-8")) != entries:
    raise RuntimeError("the list did not take the change")
```

`host.keep` takes a text or bytes, and raises a `RuntimeError` with a sentence when it cannot write. On the first start there is no file: `.read_text()` raises `FileNotFoundError`. The user can change or delete it while you run, so read it again before you change it. If a file cannot be read at the next start, keep it under another name and say so. Never write an empty one over it.

### Windows

`window` can be `None`. Everything you get is a copy, so take `window.rows` once and not in a loop.

| | |
|---|---|
| `window.read()` | reads it again |
| `window.rows` | `{id: {"role", "label", "value", "selected", "enabled"}}`, what can be worked with |
| `window.labels` | the plain texts |
| `window.text` | all of it as one text. **On a web page it has each plain text twice**: good for finding a word, wrong for counting or adding up |

To press or type, use `self.host.step({"do":"click","id":5}, window)` with a window you got from TerpPilot. The user is then asked as always, with the add-on's name and in TerpPilot's words. The window itself is only for looking: `window.click(...)` and its kind would go around the user's yes, so they are refused.

- **The steps are the planner's:** `{"do":"click","id":5}`, `{"do":"set","id":8,"value":"text"}` for a field or a drop-down, `{"do":"key","keys":"ctrl+s"}`, `{"do":"menu","path":["File","Save"]}`.
- **`host.step` gives nothing back**, and no error does not mean that it took. Read the window again and look, for a second or so, because windows can be slow.
- **The numbers of the rows change** when the window does. Find the row again by its role and label before each step.
- **Undo comes by itself.** "Undo that" puts back each press and each text, except what somebody changed since. So `way_back` gives `{}` for these: a step to take them back as well would turn everything twice. The practice host has no undo, so a test cannot show you that.
- **A no from the user is a `PermissionError`.** Let it through: a wide `except Exception` around `host.step` would press on after a no.

### Speaking up

While a question waits for the user's yes, nothing you say may pass for it. What you give to `host.say` and `host.know` then is **kept and said after the answer**, however late that is. For a countdown or "halfway" that is wrong, so look first:

```python
if not self.host.waiting:
    self.host.say("Halfway.")
```

### Sites

```toml
may = ["sites"]

[sites]
"api.frankfurter.dev" = {}
"api.example.com" = {key = "EXAMPLE_TOKEN", header = "Authorization", as = "Bearer {key}"}
home = {address = "HOME_URL", key = "HOME_TOKEN"}
```

```python
rates = self.host.fetch("https://api.frankfurter.dev/v1/latest", query={"base": "EUR"}).json()["rates"]
self.host.fetch("https://api.example.com/v1/notes", send={"text": "milk"})      # asks the user first
self.host.fetch("home:/api/states/light.desk").text
```

- **The user reads the list** before switching the add-on on. The name has to be exact: `example.com` does not cover `api.example.com`. Eight are the most.
- **`key` is the name of a Windows variable** that the user sets, ending in `KEY`, `TOKEN`, `SECRET` or `PASSWORD`. `host.fetch` puts the key in for you, and only that site gets it. `header` and `as` can be left out: then it is `Authorization: Bearer ...`, or the bare key in another header.
- **A server of the user's**, such as Home Assistant, gets a short name. Where it is stands in a variable that ends in `URL` or `ADDRESS`, such as `http://192.168.1.20:8123`. Without https it has to be on this PC or in the home network. All other sites are https and on the public internet.
- **`query` takes a dict** and writes it into the address the right way. Put what the user said there, never into the address yourself. A list writes the name once for each: `{"id": [1, 2]}` is `id=1&id=2`. For a site that wants commas, join them yourself.
- **Reading asks nobody, sending always asks.** With `send` (a dict, a list or a text) it is a POST; `how="PUT"`, `"PATCH"` or `"DELETE"` for the others. TerpPilot asks in its own words and shows all of it, 5000 letters at most, so do not call `host.approve` as well. After a no, `fetch` raises an error.
- **What stands in an address leaves the PC too**, without a question. Put in only what the lookup needs. If reading an address changes something there, ask with `host.approve` first.
- **It gives back** `.text`, `.json()` and `.status`, or raises a `RuntimeError` with a sentence for the user. `e.status` is the number the site gave, such as 404, or 0. `e.why` says more when there is none: `"offline"` it cannot be reached, `"late"` it took too long, `"setup"` a variable is missing or wrong, `"no"` the user said no, `""` anything else. An answer may have 2 MB and take 20 seconds, so nothing of this belongs in `quick`.
- **`.json()` raises a `RuntimeError` too** when the answer is no JSON, so do not catch `ValueError`. Whether what you need is in it, and is a number, you have to look: a site can leave things out or send `null`.
- **Nothing is kept.** Each `fetch` asks the site again, so keep what does not change. You cannot set headers other than the key's.
- **Read the site's terms.** Many free ones want to be named beside the answer, or are not for business use. Say so in what you give back and in a comment, and say in `about` what goes out.
- **A site can send you on** only to another listed one, without the key. If one always does, list that one too and name it in a comment, or `check` calls it unused.

## What the user can set

A currency, a folder, a list of feeds: what differs from one person to the next is an option. Declare it in `addon.toml`, below `may` and above the first `[[try]]`:

```toml
[options]
currency = {is = "EUR", about = "What prices are turned into", one_of = ["EUR", "USD", "GBP"]}
shops = {is = [], about = "Which shops to look at"}
```

- `is` is what it is until the user says otherwise. It also decides the kind: a text, a whole number (`6`), any number (`6.0`), `true` or `false`, or a list of texts. `about` is one line for the user, 120 letters at most. `one_of` can be left out; for a list it says what may be in it.
- An add-on can have 24 options, and `one_of` 200 choices.
- The add-on reads `self.host.options["currency"]`. It needs nothing in `may`, and it is always there and of that kind. A list comes as a tuple.
- The user sets it on the settings page, under **Set up**, where each option is a field. **Save** starts the add-on again with it. It is kept in `data/setup.toml`; what they write there by hand counts from the next start, or once they switch the add-on off and on again:
  ```toml
  [options.NAME]
  currency = "USD"
  ```
- If they set something that cannot be, the add-on is left out and TerpPilot says why. So you need no check for the kind or for `one_of`. How large a number may be nobody checks, so -5 can come. Whether a folder is there, or an address answers, you still have to look.
- **Never a key or a password.** Names such as `api_key`, `token` or `password` are refused. For a key that belongs to a site, name its variable under [`[sites]`](#sites). For any other, the add-on reads an environment variable with `os.environ`, which needs `files`. An option may hold that variable's name: call it something like `variable`, and say "environment variable" in its `about`.

`check` finds an option that is declared and never read, and one that is read and not declared.

## How your test may work

- It never touches the user's real windows, mouse, keyboard, microphone, accounts or files, and no real player, setting or device. Make your own in a temporary folder, or put a pretend one in its place through `a.real` or `a.module`.
- **`a, host = load(__file__)`** from [practice.py](practice.py) gives you the add-on, loaded and restricted as in TerpPilot, and a pretend host that writes down what was asked, said and shown: `host.asked`, `host.aloud`, `host.shown`. `host.cards` has each question with its `item`. The answer to every question is no, until the test says `host.yes = True`. Try both.
- **Options:** `load(__file__, currency="USD")` sets them, as often as you like.
- **Sites:** there is no internet. `host.web["https://api.frankfurter.dev/v1/latest?base=EUR"] = {"rates": {"USD": 1.1}}` is the answer, `host.web["POST https://api.example.com/v1/notes"] = {}` that to something sent, and a number such as `404` or an error stands for trouble. `host.fetched` has every request. One you did not prepare fails the test, and the message shows the address to write down. In it `query` stands as `urlencode` from `urllib.parse` writes it, with `+` for a space and `%2C` for a comma. Keys and addresses need not be set. `kit.py try`, though, really reads the sites.
- **Two folders are called data.** `host.data` in the test is TerpPilot's, and the add-on's own lies in it: `host.data / "addons-data" / "NAME"`. That is `a.real.host.data`, if your `__init__` keeps the host as `self.host`.
- **Another day:** with `def today(): return date.today()` in `addon.py`, the test sets `a.module.today = lambda: date(2026, 12, 25)`.
- **The next start:** `b = a.module.Addon(a.real.host)` is a second one with the same files. `load` again begins with an empty folder.
- **When TerpPilot itself fails**, such as a full disk: nothing on the host can be changed, so give the add-on another one: `a.real.host = SimpleNamespace(data=a.real.host.data, keep=lambda name, text: None)`. This one writes nothing.
- `host.waiting = True` opens a question: what the add-on says is kept back, and comes when the test sets it to `False`.
- `Window("Total", dict(role="Button", label="Buy"), title="Shop")` from practice.py is a pretend window to hand to `serve` and `quick`. `host.step` works in it: a click turns a `CheckBox` or picks a `RadioButton` (give them `selected=False`), and `set` writes the value. `host.steps` has what was pressed. With `host.trouble = True` presses change nothing, and with `host.trouble = PermissionError("you said no")` the user says no. For a window that does something else, set `window.takes = your_function`.
- The clipboard is the user's even on an invisible desktop. `own_clipboard()` before `load` takes the test to another one.
- With `windows` in `may`, `check` runs `test.py` on an invisible desktop. `lab/desk.py` opens a small practice program there (`Desk("NAME")`, `.pid`, `.state()`, `.close()`), and only that one may be touched.
- Break your code once on purpose, and see that the test notices.

## Sharing it

**As a zip:** `python kit/share.py pack NAME` makes `NAME-VERSION.zip` in the folder you are in, lists every file in it and shows its sha256. Look for anything that is only yours, and raise `version` for each new one. A public repository on GitHub works as well. [docs/ADDONS.md](../docs/ADDONS.md) is for the people who get it.

**With TerpPilot:** [CONTRIBUTING.md](../CONTRIBUTING.md#hand-in-an-add-on) has the steps. A sentence you add to docs/COMMANDS.md has to be one of your `[[try]]` ones, word for word. Before that, `python lab/check.py quick` looks for what must not be public, also in `test.py` and comments: keys, e-mail addresses other than those at `example.com`, and paths. An example path begins with `C:\`, because other drive letters are refused, and so are home folders other than `C:\Users\you`. It also refuses an import that nothing uses, which `check` only notes.

**Somebody else's:** `python kit/share.py read` shows what it is and what it may do, and runs nothing. `kit.py try` and `kit.py check` do run its code, with all that your account may do. So read first.

## What this protects from, and what not

`check` and the loader read the code and refuse what was not asked for, or what goes around the user's yes. That catches mistakes. It does not stop somebody who means harm, because Python code can hide things. So nothing runs that the user did not switch on, and a stranger's add-on should be read before that.

These are knowingly left open:

- **`programs`** is everything the user can do, whatever else the list says.
- **`files`** is every file the user can read, and the environment variables, in which keys may stand. Changing those needs `programs`.
- **`network`** can send whatever the add-on knows, and may reach files on the PC as well.
- **A program or script beside the Python** is not read by anything here. Look at those yourself.
- **What all of TerpPilot shares**, such as a logger or the seed of `random`, can be changed by an add-on.
- **Code written to get out** can reach more than it asked for, also with an empty `may`. Reading the code is the only protection from that.

Once the user switches it off, `host` refuses everything that acts, also to a thread that still runs. [docs/ADDONS.md](../docs/ADDONS.md#what-the-permissions-hold-back-and-what-not) is what users are told about all this.
