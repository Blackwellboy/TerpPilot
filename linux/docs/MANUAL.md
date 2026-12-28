# TerpPilot for Linux: the manual

New here? Start with the [front page](../README.md). This one has the details.

This is a first version. Read [what was tested](#what-was-tested) before you rely on it.

## Start

```bash
cd TerpPilot/linux
./install.sh
```

What it does, in this order. Each thing is said before it happens, and most of it is asked:

1. **What to run on:** the brain, and talking or typing.
2. **System packages** that are missing, from your distribution. You see the list, what each is for, and the command. This is the only thing sudo is used for, unless you ask for `--uinput`.
3. **A Python environment** in `~/.local/share/terppilot/venv`. It sees your distribution's packages. The only things that come from pypi.org are `sherpa-onnx` and its core, for speech, checked against sums that stand in `requirements.txt`.
4. **Claude Code or Codex**, if you chose one and it is not there, by its maker's own installer. That is saved first, so you can read it.
5. **Speech models**, from the releases of sherpa-onnx on GitHub, also checked against their sums.
6. **Accessibility.** Terp reads your windows as a screen reader does. On GNOME and its relatives there is a switch for it. Chrome, Firefox, Electron and Qt apps look at three variables when they start, and the installer offers to put them into `~/.config/environment.d/60-terppilot-accessibility.conf`.
7. **On GNOME with Wayland, an extension.** GNOME tells nobody else which windows there are.
8. **An icon in the menu**, and the command `terppilot`.
9. **A check** of all of it.

Nothing outside your own home folder is changed, except for the system packages and, only if you ask for it, the rule for [uinput](#wayland-x11-and-what-terp-is-allowed).

`./install.sh --help` lists all words it knows. Run it again whenever something is missing: what is there already stays. After a big upgrade of your system the Python environment may no longer fit, and
`./install.sh --keep` makes it anew.

**Immutable systems** (Silverblue, Kinoite, Bazzite, MicroOS): the packages are layered with `rpm-ostree` or `transactional-update`. Restart, then run `./install.sh` again.

**SteamOS** throws extra packages away with every update, so the installer adds none there and says so.

**NixOS:** `nix-shell linux/shell.nix --run linux/terppilot`, with `services.gnome.at-spi2-core.enable = true;` in your configuration. Not tried yet.

**Another Linux:** it lists what it needs, and you find the names.

## Use it

| | |
|---|---|
| Tap Ctrl+Alt+L | Starts listening. Tap again to end |
| Hold Ctrl+Alt+L | Listens while you hold it, on desktops that tell when a key is let go |
| "Stop", or the Stop button | Ends whatever it is doing |
| The icon next to the clock | Talk, type, open the window, settings, quit |
| `terppilot` | Starts it, or shows its window |

- **At once, without a model:** open and quit apps, press a button by its name, menu commands, tabs, scrolling, volume, playing, dark mode, timers and reminders
  ("remind me in ten minutes to call mom"), free disk space, "search YouTube for lofi", "remember that …"
- **Videos on YouTube:** "skip ahead 30 seconds", "go back a minute", "jump to 2:30", "skip the ad".
- **Numbers:** "show numbers" puts a number on every control. Say the one you mean.
- **Windows that tell nothing about themselves**, as some games and small programs do: Terp reads the words in their picture, on this PC, and clicks with the real mouse. "Click save" works there, too. It asks sooner, because it can read a word wrong, and it types nothing where the window speaks of a password.
- **Looking for something:** "scroll down until you see the refund policy", then "next one".
- **Windows:** "Firefox left, Files right", "put it back". Not on every desktop: see the [table](../README.md#your-desktop).
- **Waiting:** "tell me when this is done" watches a progress bar, or words that will show up.
- **Selected text:** with a model, "make this friendlier".
- **Undo:** "undo that" takes back what your last request wrote or moved. What was sent stays sent.
- **Routines:** "When I say stream mode, open OBS, mute the sound and turn on dark mode."
- **Dictation:** tap the key, say "start dictation", and "done" to end it. "Scratch that" takes back what you dictated last. It does not write into terminals or password boxes.
- **Timers** ring while Terp is closed as well, where your session has systemd. Elsewhere it has to be running.
- **Terminal commands:** you see each one whole, and it runs only after your yes. Never as root, and some never run at all. That list is a net below the question and not a wall: it knows many harmful commands, but nobody can list them all. So read a command before you say yes.

[REFLEX.md](REFLEX.md) is for people who work on the code: the steps that the short commands turn into.

### Chinese speech and screen text

Choose **Settings → Voice → The language you speak → 中文**. For local recognition, use a multilingual Whisper model already on your PC. An English-only model cannot transcribe Mandarin. If you choose a speech recognition server, it receives your audio and needs to support Chinese. You can still type when the speech model is unavailable.

Screen text uses your desktop language and the Tesseract data on this PC. Run `tesseract --list-langs` to check for `chi_sim` (Simplified), `chi_tra` (Traditional) and `eng` for English labels. If both Chinese packs are available, the desktop locale selects the script. Changing the microphone language alone leaves that choice unchanged.

### From a terminal, or a key of your own

| | |
|---|---|
| `terppilot talk` | Starts or ends listening. Bind it to a key where Terp cannot do that itself |
| `terppilot hold`, `terppilot release` | Push to talk, for desktops that can bind both |
| `terppilot do "open Files"` | A request. `--wait` waits until it is done, `--json` gives the whole answer |
| `terppilot stop` | Ends what it is doing |
| `terppilot yes`, `terppilot no` | Answers an open question. `yes` shows the question first and asks once more. Only typed by hand, in a terminal that Terp knows and not inside tmux or screen, so that no script or agent can agree for you |
| `terppilot look`, `act`, `check`, `mcp` | For other agents, such as Claude Code. Off until you allow it: [AGENTS.md](AGENTS.md) |
| `terppilot bind` | The line for your desktop's settings |
| `terppilot type`, `terppilot settings` | The box to type in, the settings |
| `terppilot status` | Whether it is ready, listening, working or waiting for your yes. Add `--json` for a snapshot or [subscribe from a widget](#live-status-for-widgets) |
| `terppilot undo`, `terppilot mute`, `terppilot quit` | What they say |
| `terppilot doctor` | What is missing, and how to mend it |

`terppilot --help` has the rest.

### Live status for widgets

Use `terppilot status --json` for a single snapshot. For live updates, connect as the same user to
`$XDG_RUNTIME_DIR/terppilot/terppilot.sock` (Unix stream). If `TERPPILOT_HOME` is set, it takes
the place of `XDG_RUNTIME_DIR`. With neither set, use `${XDG_CACHE_HOME:-$HOME/.cache}/terppilot/run/terppilot.sock`.

Send this socket request once, followed by a newline. Keep the connection open.

```json
{"cmd":"subscribe"}
```

Read one UTF-8 JSON object per line. A read may contain part of a line or several lines.
The first reply matches `status` for the same caller. An ordinary widget gets a blank `question`.
Here a test desktop starts idle and then begins listening. The examples wrap for readability.

```json
{"ok":true,"version":"0.1.0",
  "state":{"phase":"asleep","question":"","asked":0.0,
    "source":"you","open":false,"muted":false,"quiet":false,"speaking":false,
    "dictating":false,"failed":false,"busy":false,
    "mood":"off","since":1700000000.0,
    "shortcut":"ctrl+alt+l","shortcut_note":"","voice":false,"voice_note":"",
    "ready":true,"locked":false},
  "pid":4242,"parts":{"desktop":"fixture","window":"no"},"took":{"voice":0.25},"problems":[]}
```

```json
{"event":"state",
  "state":{"phase":"listening","question":"","asked":0.0,
    "source":"you","open":true,"muted":false,"quiet":false,"speaking":false,
    "dictating":false,"failed":false,"busy":false,
    "mood":"on","since":1700000001.0,
    "shortcut":"ctrl+alt+l","shortcut_note":"","voice":false,"voice_note":"",
    "ready":true,"locked":false}}
```

- Replace `state` on each `state` event. Keep `parts`, `took` and `problems` when absent. Replace each field when present, even with `{}` or `[]`.
- This stream is read-only. It grants no control or approval rights. Use another connection for commands.
- On `"ok":false`, check `error`. If the stream closes, wait briefly and subscribe again. Start from the new snapshot. Slow readers can be disconnected.

### The key to talk

Terp looks first whether your desktop uses Ctrl+Alt+L already, as some do to lock the screen. If so, it takes another key and tells you. You can choose one in the settings.

- **Sway and Hyprland:** the key is bound while Terp runs. Your config file is not changed.
- **GNOME:** through the extension, or, from GNOME 48 on, GNOME asks you once.
- **Others on Wayland:** through the desktop's portal if it has that, or by hand with `terppilot bind`.

## Choose the brain

| Brain | Where the text of your window goes |
|---|---|
| Your own local model: Ollama, LM Studio, llama.cpp, vLLM, or a service that speaks OpenAI's protocol | The address you enter. Ollama's `cloud` models run on its servers |
| Claude Code, signed in by you | Anthropic |
| ChatGPT, through [Codex](https://developers.openai.com/codex/cli) and your own plan | OpenAI |
| An API key, paid per use | The service you choose |

**Your own model:** `./install.sh --brain local` finds Ollama, LM Studio, llama.cpp and vLLM on their usual ports. For another address: `--address http://127.0.0.1:8080/v1 --model NAME`.
Plain http works only on your PC and in your own network.

**Keys:** Terp knows only the name of a key, such as `OPENROUTER_API_KEY`. The key itself is in the environment of your session or in your desktop's keyring. Do not write it into a file here or into a chat.

**What the brain receives.** When Terp asks the brain to plan a job, it can send your request, recent talk, the text and controls of the window in front, the titles of other windows, your notes, routines and timers, and the output of a terminal command you approved. Recognized shortcuts run without asking the brain. A later request can include those commands and their results in the last eight lines of conversation, up to 400 characters per line.

**Speech.** Recognition, voice and brain are three independent choices. A speech recognition server receives microphone audio. A voice server receives the text Terp reads aloud, including spoken approval questions before you answer. Choose local recognition and a local voice to keep both on this PC.

**History.** Terp keeps up to 500 requests. The default age limit is 30 days. Set it to 0 to keep entries regardless of age, still up to 500. Older entries disappear from view when they expire and leave the history file the next time Terp writes it. Clear history to remove them now.

## Never look at

Say "never look at Chase", "don't look at this site" or "this window is private", or add a name in the settings. From then on Terp reads nothing there, takes no picture of it, and presses and types nothing in it.
The brain gets only the app's name and "(private)" in place of the title. Code keeps to this, so no model can go around it.

- "What's private?" reads the list. "You can look at Chase again" takes it off, after your yes.
- It goes by names and addresses. A page that shows neither can't be recognised. Adding a window to the private list leaves earlier history entries in place. Clear history to remove them.
- Terp can still open, move and close such a window. Password managers, and the windows in which your system asks for a password, are always left alone, without being on the list.

## It asks first

Terp's code asks for your yes before sending, posting, deleting, buying, starting a trial, making something public, changing a password, creating a key, granting access, running a terminal command, restarting, changing switches that protect the PC or an account, or opening a web address with words you did not say.

**Review the app before approving a long message.** A Send preview can show up to 2,000 characters for a single field. With several fields it shows up to eight, with up to 1,200 characters each. Watch for notices about omitted characters, extra fields or an incomplete window. The spoken question can be shorter still.

Your yes counts only after Terp asks and only for that action. Terp checks details such as the window, target control, field values and selections again. Other parts of the window can change. Text in a window is treated as data and cannot approve anything.

By default the microphone can pick up a “yes” from a video or someone nearby.
Turn on **Settings → Voice → Require manual approval** to use the **Yes, do it** button
or `terppilot yes` in your own terminal. Talking or typing a command cannot approve
the action. You can still say “no” or “stop”. Turning this on protects an open
question immediately. Turning it off takes effect on the next question.

The check goes by the words on a button. A button without a name can slip through, so stay close when it matters.

## Wayland, X11 and what Terp is allowed

**On X11** every program may read the screen and press keys in every window. Terp needs no permission there, and nor does anything else that you run.

**On GNOME with Wayland** the extension does it. It answers only programs that can read a private file of yours, and does nothing while the screen is locked. To switch it off: `gnome-extensions disable terppilot@onlyterp.github.io`.
Without it, or before GNOME 42, Terp sees only what accessibility tells. "GNOME on Xorg" on the sign-in page has none of these limits, on versions that still offer it.

**On KDE with Wayland** the entry in the menu holds two lines that allow Terp pictures of windows and real keys. KWin recognises a program by its file. So on KDE Terp gets its own copy of Python, and other Python
programs do not get the same rights through it.

**On Sway, Hyprland and their relatives** every program may do this already.

**uinput:** where none of these ways exists, `./install.sh --uinput` lets your user make a keyboard and mouse of its own. It is never done by itself. With that rule every program that you run can type and click in every window, also at
a password prompt, which Wayland was made to prevent. The installer says so and asks, also with `--yes`. `./remove.sh` takes the rule away again.

## When something does not work

`terppilot doctor` looks at everything and says how to mend it. `terppilot doctor --report` gives a text that you can paste into an [issue](https://github.com/OnlyTerp/TerpPilot/issues).

| | |
|---|---|
| "It sees no buttons" in Chrome, VS Code, Slack | The app was open before accessibility was on. Close all of its windows and open it again, or sign out and in once |
| The key does nothing | Another program has it. `terppilot bind` gives you the line for a key of your own |
| GNOME: the extension is there, but off | Sign out and in again. GNOME reads new extensions only then |
| `terppilot` is not found | `~/.local/bin` is not on your path. A new sign-in often puts it there |
| It does not start after a system upgrade | `./install.sh --keep` |
| Nothing is heard | `terppilot doctor` names the microphone that it would use. It may be muted, or another one than you think |
| It hears its own voice, or begins an answer again and again | **Settings → Voice → Sound check**. It says a few sentences and turns the microphone down until it is no longer too loud. That level counts in every app. If it is not enough, Terp also speaks softer. **Put it back** undoes both, until you quit Terp. Later, or if Terp was ended in the middle of a check, use **How loud Terp speaks** on the same page, and your sound settings for the microphone. If nothing helps, turn the loudspeaker down or use a headset |

## What was tested

<!-- RESULTS START: only what was measured or tried on the version in VERSION, with the machine and the date. Leave out what was not -->

Measured on 25 December 2026, on the version before its first release, on virtual desktops only. "GitHub" is a clean Ubuntu 24.04 there. "The server" has 4 cores, and many other tests ran on it at the same time, so its times are rather too long.

| | |
|---|---|
| Unit tests | About 3,200, without a desktop. GitHub also installs all system packages and runs the installer and remove.sh on Ubuntu 22.04 and 24.04, Debian 12 and 13, Fedora, Arch and openSUSE Tumbleweed |
| X11 (GitHub), Openbox and Xfwm4 | Listing all windows 2 ms, switching 6 ms at most, a picture of the whole screen 30 ms, a click 64 ms, Ctrl+S 14 ms. 136 letters of many scripts in 59 to 206 ms on the keyboards of 7 countries, 3,150 letters in 1.4 s. GTK 3, GTK 4 and Qt. In Chrome with Openbox; with Xfwm4 the letters did not arrive in GitHub's Chrome, while they do in the server's Chromium, and the reason is not known for sure |
| Sway (GitHub), without a screen | Keys, mouse, windows and pictures: every check passed |
| KDE Plasma (GitHub), KWin 5.27 | Listing, moving and closing windows, keys, mouse, pictures and the key to talk, with KCalc, Kate and a GTK window, also with two screens at 150 % |
| GNOME (the server), Shell 46 without a screen | Listing 2 ms, switching 39 ms, moving 30 to 820 ms, typing in Calculator, Text Editor and gedit in several languages and keyboards, and the key to talk. All through the extension |
| Practice jobs (the server) | 48 of 48 right, with ready answers in place of a brain: forms, tables, pages in Chromium, and questions before sending and deleting. It shows that hands and checks work, not how good a model is |
| Hearing (the server) | Parakeet: 5 of 113 words wrong, spoken by a computer voice. The three short sentences with a mistake were "Stop" as "Jump", "Undo that" as "And do that", "tomorrow" as "to morrow" |
| Speaking (the server) | The first sound after 0.1 s with espeak-ng and 1 s with a Piper voice. Silent 11 ms after it is told to stop, at worst |
| Talking over it (the server) | With the loudspeaker right in the microphone, "stop" ended its voice after 0.3 s. In one run on the busy server it also took its own voice for words and stopped by itself. Headphones avoid that |

How to repeat it:

- `lab/check.py` runs the unit tests, without a desktop.
- `lab/check.py live` starts desktops of its own that nobody sees, opens practice windows and real programs in them, and works them with real keys and the mouse: Xvfb with Openbox and Xfwm4, Sway, KWin and GNOME Shell, as far as they are installed.
- `lab/bench.py key` does the practice jobs with ready answers. `lab/bench.py claude`, `chatgpt`, `local` or `api` asks a real brain.

<!-- RESULTS END -->

**Not measured yet:** any real brain in real jobs, and so how often it gets a longer request right.

**Not tried yet:**

- a real PC: a screen, a graphics card, a keyboard, a mouse, a microphone, headphones
- the whole session of any desktop, with its own panel, lock screen and sign-in
- a real voice
- Plasma 6, Hyprland, niri, COSMIC and Wayfire themselves
- NixOS, SteamOS, the immutable systems and Alpine
- signing in to Claude Code and to Codex, to the end
- restarting, sleeping and signing out by voice

## Not in the Linux version yet

The Windows version can also draw diagrams, message your other AI apps, run background agents, edit recordings and use ChatGPT's live voice. The Linux version does none of these.

## Take it off again

`./remove.sh` asks about each thing: the program, the variables for accessibility, the extension, and at last your settings, notes, history and speech models. Those stay unless you say otherwise. System packages stay as well,
because other programs may use them by now, and it tells you which ones came with Terp.

## Work on it

    python3 lab/check.py             reads all files and runs the tests
    python3 lab/check.py NAME        one of them, such as steps or gate
    python3 lab/check.py live        on virtual desktops, those that are installed
    python3 lab/speed.py             how quick it is and what it costs: start, idle, memory, presses, on x11, sway and kwin
    python3 lab/speed.py soak x11    five minutes of windows, jobs, stops and corrections at random: does anything hang or stay behind?
    ./install.sh --list              every system package that it may ask for here

The tests need pytest and the system packages. Read `terp/core.py` first: it is what the parts agree on. Say what you change to `packages.txt` in all five columns. Never test on your own windows or accounts, and never open the microphone in a test.
