# For coding agents

TerpPilot is a voice assistant for Windows that works in the user's own apps. Python runs it (`src/app.py`), and an Electron window shows a small bar. People: see [README.md](README.md).

## Set it up for someone

1. **Check the PC, then get the files.** On a Mac, stop here and follow [mac/README.md](mac/README.md): it is another program. On Linux, stop here too and follow [linux/README.md](linux/README.md): that one is a first version, not tried on a real PC yet. For this one it has to be Windows, in the user's normal session: not WSL, not a container, not over SSH. `git clone https://github.com/OnlyTerp/TerpPilot` into a folder that can stay, or download and extract the TerpPilot ZIP of the [newest release](https://github.com/OnlyTerp/TerpPilot/releases/latest). Do not start the one-line installer as `powershell -Command "irm ... | iex"`: malware uses that form, and virus scanners stop it whatever the script does.
2. **Ask two things**, unless they already said:
   - *What should do the thinking?* `claude` (their Claude plan, best tested), `chatgpt` (their ChatGPT plan), `local` (a model on their PC) or `api` (a key).
   - *How do they want to talk to it?* `chatgpt` (live voice, sounds best, needs a ChatGPT plan), `local` (Whisper and Windows' own voice: their speech stays on the PC, and it was the quickest one measured) or `none` (typing). A better voice or other ears on a speech server of their own come later, on the settings page: [docs/LOCAL.md](docs/LOCAL.md#4-give-it-a-better-voice-or-other-ears).
3. **For `local`, look first:** `nvidia-smi` for the card, and which server runs (Ollama 11434, LM Studio 1234, llama.cpp 8080, vLLM 8000). Read [docs/LOCAL.md](docs/LOCAL.md) for models by card size. Ask before you download a model: they are many gigabytes.
4. **Say what will be installed and get a yes**, because `-Yes` accepts it all: Python packages in `.venv`, Electron, [Cua Driver](https://cua.ai/docs/cua-driver), speech models, and, if they are missing, Python, Microsoft's Visual C++ runtime, Claude Code or Codex. Node.js is not needed. It takes about 3 GB. With an NVIDIA card of 6 GB or more (14 GB if a local model shares it), another 2.8 GB for hearing with it, about 1.3 GB of it to download: `-Gpu off` leaves that out.
5. **Run it** from the repository's folder. It asks nothing with `-Yes`. Give the command 30 minutes, or run it in the background: most of it is downloads. If it was cut off, run it again: it goes on where it was. If Windows asks for permission, for the Visual C++ runtime, the user answers.

   ```powershell
   .\install.cmd -Brain claude -Voice chatgpt -Yes
   .\install.cmd -Brain claude -Voice local -Yes
   .\install.cmd -Brain local -Voice local -Model MODEL -Yes
   .\install.cmd -Brain local -Voice local -Address http://127.0.0.1:8080/v1 -Model MODEL -Yes
   .\install.cmd -Brain api -Address https://openrouter.ai/api/v1 -Key OPENROUTER_API_KEY -Model MODEL -Voice local -Yes
   ```

   `-Gpu on|off` decides whether the card or the processor does the hearing, `-Shortcut` puts it on the desktop too (it is always in the Start menu), `-Keep` leaves the settings alone. `-Key ANTHROPIC_API_KEY` needs no `-Address` and no `-Model`, `-Key OPENAI_API_KEY` no `-Address`. With `-Yes` it stops, and says what to do, where a person would have to decide: no model server runs or it has no model (it neither starts one nor downloads a model), it has several models and there is no `-Model`, or the only one runs in Ollama's cloud. It does not start TerpPilot either.

   It ends with 0 when all is there or only a sign-in is missing, and with 1 when it stopped or something else is missing: its last lines say what. With `-Brain api` and a key that is not set yet, 1 is normal: go on with step 6.
6. **Check it:** `.venv\Scripts\python src\doctor.py --json` gives `{"ok": true, "checks": [...], "next": null}`. It ends with 0 when `ok` is true, 2 when only a sign-in is missing, 1 otherwise. Each failed check has a `fix`, and `next` is the one to start with. Do it and check again, until only step 7 is left. Where a `fix` names `install.cmd`, add `-Yes`, or it asks. A check with `"needed": false` is only advice. For `api`, once the key is there, add `--ask`: one small question to the model, which costs a little. Only that shows that it answers.
7. **Leave these to the user:** signing in, and setting a key. If only `Signed in to ...` or `Key in ...` fails, start the app (step 8). For a sign-in it shows a **Sign in** button that opens Claude Code's or Codex's own sign-in, and goes on by itself afterwards. If Claude Code or Codex is not there, the same button offers to install it first, when winget or npm is on the PC. For a missing key the bar has a **Set key** button, which opens Windows' own window for environment variables: they click New, take the name that the bar shows, and put the key under Value. It goes on by itself then. A key that replaces a wrong one counts after a new start.
8. **Start it:** `.\start.cmd`. Tell them: press **Ctrl+Alt+L** and talk, press it again to hang up, say "stop" to stop. With typing only: press **Ctrl+Alt+K** and type. The first time, the bar itself gives them three things to try, and [docs/FIRST.md](docs/FIRST.md) has ten.

**To update it later:** the user says "update yourself" to it. You cannot start that for them. What you can do: ask them to close it (its icon next to the clock, Quit), then run `cmd /c ".\update.cmd < nul"`, which asks nothing and does not start it. Settings and history stay.

**Something is missing or broken:** with TerpPilot closed, `.\install.cmd -Keep -Yes` puts it back and leaves the settings alone. It installs missing programs too, so step 4 counts here as well.

**To remove it:** the user runs `remove.cmd`. It asks about each thing, and some of it cannot be brought back, so leave the answers to them.

**If security software stops a step:** tell the user what it said and which step it was, and stop there. Never add an exclusion, never switch protection off, and do not try the same thing in a disguise. [docs/PROBLEMS.md](docs/PROBLEMS.md) has the answer for people.

### Never

- Never ask for, print or store an API key or password. `-Key` and `key =` take the **name** of an environment variable.
- Never turn on "Let other agents use this PC" for them, or edit `data/settings.json` to do it. That switch is theirs.
- Never turn on "Use it from your phone" for them, and never pair a phone or press Allow for one. That is theirs too: [docs/PHONE.md](docs/PHONE.md).
- Never answer an approval for them, and never weaken the approval rules to make something pass.
- Never commit `data/`. It holds their calls and memory.

## Use the PC through TerpPilot

If the user wants you to look at windows and work in them, see [docs/AGENTS.md](docs/AGENTS.md): MCP or a command line, off until they switch it on.

## Teach it something new

Search [docs/COMMANDS.md](docs/COMMANDS.md) and `src/` first: TerpPilot may do it already. If not, do not edit `src/` for a new ability. Make an add-on: `.venv\Scripts\python kit\kit.py new NAME --kind KIND` (`says`, `keeps`, `site` or `acts`), then follow [kit/GUIDE.md](kit/GUIDE.md) until `.venv\Scripts\python kit\kit.py check NAME` passes. Never run `check` or `try` on somebody else's add-on that nobody has read, and leave switching one on to the user.

## Where things are

| | |
|---|---|
| `src/app.py` | the program: calls, window, timers |
| `src/start.py`, `src/stage.py` | starting the program, and starting its Electron windows |
| `src/pilot.py` | runs a request: plan, act, check. The approval rules are here |
| `src/oneof.py` | several controls that say the same: which one his words are about, and when to ask |
| `src/accounts.py`, `src/chatgpt.py` | whether Claude Code and Codex are signed in, and starting their own sign-in |
| `src/brain.py`, `src/parts.py` | the models, and which part is used |
| `src/busy.py` | a model server that is busy, loading or set up a little wrong: whether to ask once more, and what to say. Keeps a model in Ollama loaded while it is used |
| `src/offline.py` | started without its model: short commands work, and the brain joins when it is back |
| `src/spare.py` | the second model that takes over while the first cannot be reached or its limit is used up |
| `src/fallback.py` | another brain for a while, after a yes, when a plan is used up |
| `src/receipts.py` | what the user said yes and no to, read back from the call logs |
| `src/manytabs.py`, `src/bykeys.py` | closing several tabs at once, and "show me how" with the keyboard alone |
| `src/steps.py` | reads what a model writes, step by step and while it is still writing: short lines from Claude and ChatGPT, JSON from the rest |
| `src/small.py`, `src/line.py` | help for small local models, and noticing that the internet or a model server went away |
| `src/effects.py`, `src/envelope.py`, `src/disguise.py`, `src/toolrisk.py` | what the approval rules ask: what a press does, what the user never named, hidden tricks, tools of MCP servers |
| `src/proof.py`, `src/saves.py`, `src/truth.py`, `src/heed.py` | whether a press worked, whether something is really saved, whether all that was asked is done and no more, and whether what was filled in is what the user said |
| `src/plain.py`, `src/undo.py` | what the user is told when something did not work, and taking things back |
| `src/handover.py`, `src/overlay.py` | waiting for what only the user can do, such as a password, and recognising cookie notices and popups |
| `src/privacy.py`, `src/sent.py`, `src/meter.py`, `src/memory.py` | what is kept and forgotten, what the models were sent, what it cost, what it knows about the user |
| `src/silent.py`, `src/veil.py` | no microphone and no sound, and keeping private things off a screen that others can see |
| `src/choices.py` | the settings page: tries a new part before it replaces the old one |
| `src/voice.py`, `src/speech.py`, `src/ears.py` | live voice, local voice, speech recognition |
| `src/scribe.py` | ElevenLabs as the ears: what is sent, and when this PC hears by itself |
| `src/phones.py`, `src/phonedesk.py`, `src/qr.py`, `src/ui/phone.html` | the phone as a remote control: the door and who gets in, what a phone may do here, the code it scans, and its page |
| `src/nearby.py` | speech servers: hearing and talking with models that run in another program or on another PC |
| `src/alike.py` | which one of several controls with the same name: the words the brain is told beside them |
| `src/spots.py` | "the button at the bottom left": which controls lie there, told to a brain that sees no picture |
| `src/placed.py` | rewriting: what kind of place the marked text stands in |
| `src/deck.py` | pause, play, next, ads, and moving a video: which player is meant, the one in front first |
| `src/fault.py` | where something went wrong, as a code for the report: kinds and places, never a message |
| `src/rowbook.py` | which rows went into a form, so that a list that was cut off is not entered twice without a word |
| `src/reflex.py`, `src/words.py` | short commands that need no model |
| `src/sums.py` | sums, units, dates and the time, answered without a model |
| `src/begun.py` | which first parts of a longer request are done while the user still says the rest, and what becomes of them |
| `src/tastes.py` | the user's own names for things and the apps they prefer, read out of their notes |
| `src/notices.py` | what they ask for again and again, counted and offered, never set up by itself |
| `src/recalls.py` | what it knows about one topic, and forgetting that or what it learned |
| `src/tongue.py`, `src/languages.toml`, `src/languages/`, `src/offer.py` | languages other than English: what is understood and said, and the offer to somebody new. The words are in the second and in the folder, one file for each newer language: [how to add one](src/languages/README.md) |
| `src/likely.py`, `src/speakers.py`, `src/whose.py`, `src/wake.py`, `src/aloud.py` | names on the screen as a help for hearing, telling the PC's own sound from the user, whether a yes came from another voice, the start phrase, how text is read out |
| `src/desktop.py`, `src/page.py`, `src/hands.py` | windows, web pages, clicks and typing |
| `src/dictate.py` | writing by voice: from what was heard to what stands in the box. The files below down to `src/lastsaid.py` each do one part of it, by rules and without a model |
| `src/meant.py` | is a word a command here, or only itself: "comma", and "the the" |
| `src/restart.py` | sentences begun twice, and slips put right |
| `src/figures.py` | numbers, dates, money and addresses in digits |
| `src/signs.py` | symbols and emoji by their names |
| `src/outline.py` | lists, check boxes and headings |
| `src/formboxes.py` | boxes of a form, and comments in code |
| `src/joins.py` | how new words join the text on both sides of the cursor |
| `src/shapes.py` | ages, blood pressure and times of day, written the usual way |
| `src/lastsaid.py` | what was dictated last, for "paste what I said" |
| `src/asks.py` | rewriting marked text (`src/rewrite.py`): the orders that people say |
| `src/plainly.py` | orders about marked text that need no model |
| `src/facts.py` | does the new text still have the numbers, names and dates of the old one |
| `src/placed.py` | what kind of place the marked text stands in, for the model |
| `src/onward.py` | "even shorter", "the first version": going on without marking again |
| `src/lazy.py` | patterns that are only built when they are first used, so that the program starts sooner |
| `src/appbook.py`, `src/book/` | pages, searches and shortcuts of certain apps, one small file each. `python lab/appbook_test.py NAME` checks one, on any system |
| `src/native.py`, `src/fresh.py`, `src/byname.py` | small Windows calls, whether a window changed since it was read, and controls that are not there yet |
| `src/pointat.py`, `src/went.py` | what the mouse was on when the user said "this", and whether they went to a window themselves or it just came up |
| `src/borrow.py` | using the clipboard for a moment and giving it back as it was |
| `src/sight.py`, `src/eyes.py` | windows that paint themselves: text recognition, and boxes and icons in the picture |
| `src/knobs.py`, `src/chords.py`, `src/strokes.py`, `src/carry.py`, `src/held.py` | menus, dates and sliders, shortcuts, dragging and drawing, real drag and drop, keys held down |
| `src/terminal.py`, `src/java.py`, `src/jab.py`, `src/tk.py`, `src/gecko.py`, `src/deaf.py` | what needs a way of its own: terminals, Java programs, Tk programs, Firefox and its relatives, and programs that ignore keys or clicks in the background |
| `src/host.py`, `src/extras.py` | built-in abilities, and add-ons from others. `ADDONS` in the first lists the built-in ones: `draw` is `src/draw.py`. The rows below are mostly these |
| `src/recipe.py` | an add-on without Python: sentences and steps in words, in its `addon.toml` |
| `src/fence.py`, `src/sites.py`, `src/options.py` | what an add-on's Python can reach, the sites it named, and what the user can set in it |
| `src/door.py` | calls to the abilities go through here, so that one that breaks or hangs costs only its own answer |
| `src/reader.py`, `src/papers.py`, `src/quiz.py`, `src/redpen.py`, `src/slips.py` | questions about a window or the user's documents, a test on the text in front, and mistakes in a text before it goes out |
| `src/office.py`, `src/gdocs.py`, `src/pdfform.py`, `src/pdfpage.py`, `src/mailweb.py`, `src/agenda.py`, `src/ics.py` | Excel, Word and LibreOffice, Google Sheets and Docs, PDF forms, web mail, the calendar |
| `src/across.py`, `src/bulk.py`, `src/rest.py`, `src/count.py`, `src/surf.py`, `src/pickers.py` | work across windows, whole lists, repeating a row the user did, counting aloud, finding things on pages, file windows |
| `src/system.py`, `src/tidy.py`, `src/space.py`, `src/chores.py`, `src/fixit.py`, `src/pulse.py`, `src/programs.py`, `src/tweaks.py` | files, clipboard and power, disk space, small jobs, repairs, what the PC is doing, installing programs, Windows settings |
| `src/pc.py`, `src/when.py`, `src/bell.py`, `src/lists.py`, `src/weather.py`, `src/inbox.py` | sound and timers, clock times, ringing while closed, lists and notes, weather, notifications |
| `src/habits.py`, `src/teach.py`, `src/lesson.py`, `src/pins.py`, `src/react.py`, `src/skills.py` | routines, watchers and schedules, learning by watching, lessons to share, notes that wait, pressing at the right moment, SKILL.md folders |
| `src/late.py` | requests whose time went by, and what waits behind the one that is running |
| `src/backup.py`, `src/copies.py`, `src/scheduler.py` | backups that go on while TerpPilot is closed: arranging them, the small program that copies, and Windows' own scheduler |
| `src/draw.py`, `src/diagram.py`, `src/script.py`, `src/scene.py`, `src/guide.py`, `src/follow.py` | marks and diagrams on the screen, pointing the way step by step, following a video |
| `src/agents.py`, `src/agent_connect/`, `src/workers.py`, `src/waits.py`, `src/deeds.py`, `src/agentlog.py` | messages to the user's Claude, Codex, Antigravity, OMP, T3 Code and Tern apps, background agents, agents that wait for an answer, what an agent really did, and what each was told and answered |
| `src/outside.py`, `src/callers.py`, `src/terppilot.py`, `src/servers.py` | other programs using this PC through TerpPilot, and TerpPilot using MCP servers |
| `src/rewrite.py`, `src/styles.py`, `src/digits.py`, `src/access.py`, `src/narrate.py` | changing marked text, saved texts, numbers on controls, screen readers, saying again what happened |
| `src/media.py`, `src/tunes.py`, `src/listen.py`, `src/captions.py`, `src/hearsay.py`, `src/meetings.py`, `src/obs.py`, `src/onair.py`, `src/gaming.py`, `src/gamefeed.py` | editing recordings, music, what the PC plays, live captions, listening for a name, calls, OBS and streams, games |
| `src/planes.py` | `doctor.py --offline`: what works without the internet |
| `src/configure.py`, `src/doctor.py`, `src/install.ps1`, `get.ps1` | setup, update and health check |
| `src/renew.py`, `src/swap.py` | "update yourself": it fetches and checks a release, and puts it in place or back |
| `src/ui/`, `src/shell/` | what is on the screen |
| `VERSION`, `CHANGELOG.md` | which version this is, and what is new in it. Only the owner publishes one, with `lab/release.py` |
| `lab/`, `kit/`, `docs/`, `results/` | tests, add-on kit, guides, scores |

## Change the code

- `.venv\Scripts\python -m pip install -r lab\requirements.txt` once. Then `.venv\Scripts\python lab\check.py` before every commit: it reads all files and runs every test that needs no model and touches nothing on the screen. `lab\check.py quick` only reads, in seconds.
- On Linux, `python lab/elsewhere.py lab/lists_test.py` runs one test with a stand-in for Windows, and `python lab/elsewhere.py all` the whole list (`all part 1/6` for a sixth of it). It says passed, failed, needs Windows or timed out, and only the first is a pass. To see what a change broke: `all --keep before.json` without it, then `all against before.json` with it. It is a first look; `lab/check.py` on Windows is what counts.
- No Windows at hand? `bash lab/wine/setup.sh`, as root in a Debian or Ubuntu container that you can throw away, installs Wine and a Windows Python. Then `wintest "$PWD" "digits_test.py"` runs a test. It has no Chrome, Electron, UI Automation or sound, so GitHub's Windows machines stay the real check.
- Anything that opens windows runs through `lab/aside.py`, on an invisible desktop: `python lab/aside.py lab/quick.py`.
- Never open the microphone in a test, and never test on the user's real windows or accounts.
- A change to what needs a yes needs a test in `lab/voice/rules.py`.
- `mac/` is a program of its own, in Swift, and shares no code with the rest. Everything here is about the Windows version.
- `linux/` is a program of its own too, in Python, and shares no code with `src/`. Start with `linux/terp/core.py`, and run `python3 lab/check.py` in `linux/` before every commit there.
- `android/` is the start of a program of its own too, in Kotlin, and shares no code with `src/`. There is no app to install yet. Start with `android/README.md`, and run `python lab/check.py` in `android/` before every commit there.
- Windows only, Python 3.11 or newer, no new package without a good reason and a line in `NOTICE`.
