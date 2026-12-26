# For coding agents

TerpPilot is a voice assistant for Windows that works in the user's own apps. Python runs it (`src/app.py`), and an Electron window shows a small bar. People: see [README.md](README.md).

## Set it up for someone

1. **Check the PC, then get the files.** On a Mac, stop here and follow [mac/README.md](mac/README.md): it is another program. For this one it has to be Windows, in the user's normal session: not WSL, not a container, not over SSH. `git clone https://github.com/OnlyTerp/TerpPilot` into a folder that can stay, or download and extract [the ZIP](https://github.com/OnlyTerp/TerpPilot/archive/refs/heads/main.zip). Do not start the one-line installer as `powershell -Command "irm ... | iex"`: malware uses that form, and virus scanners stop it whatever the script does.
2. **Ask two things**, unless they already said:
   - *What should do the thinking?* `claude` (their Claude plan, best tested), `chatgpt` (their ChatGPT plan), `local` (a model on their PC) or `api` (a key).
   - *How do they want to talk to it?* `chatgpt` (live voice, sounds best, needs a ChatGPT plan), `local` (Whisper and Windows' own voice: their speech stays on the PC, and it was the quickest one measured) or `none` (typing). A better voice or other ears on a speech server of their own come later, on the settings page: [docs/LOCAL.md](docs/LOCAL.md#4-give-it-a-better-voice-or-other-ears).
3. **For `local`, look first:** `nvidia-smi` for the card, and which server runs (Ollama 11434, LM Studio 1234, llama.cpp 8080, vLLM 8000). Read [docs/LOCAL.md](docs/LOCAL.md) for models by card size. Ask before you download a model: they are many gigabytes.
4. **Say what will be installed and get a yes**, because `-Yes` accepts it all: Python packages in `.venv`, Electron, [Cua Driver](https://cua.ai/docs/cua-driver), speech models, and, if they are missing, Python, Microsoft's Visual C++ runtime, Claude Code or Codex. Node.js is not needed. It takes about 3 GB.
5. **Run it** from the repository's folder. It asks nothing with `-Yes` and takes a few minutes. If it stops halfway, run it again: it goes on where it was.

   ```powershell
   .\install.cmd -Brain claude -Voice chatgpt -Yes
   .\install.cmd -Brain claude -Voice local -Yes
   .\install.cmd -Brain local -Voice local -Model MODEL -Yes
   .\install.cmd -Brain local -Voice local -Address http://127.0.0.1:8080/v1 -Model MODEL -Yes
   .\install.cmd -Brain api -Address https://openrouter.ai/api/v1 -Key OPENROUTER_API_KEY -Model MODEL -Voice local -Yes
   ```

   `-Gpu on|off` decides where speech is recognised, `-Shortcut` puts it on the desktop, `-Keep` leaves the settings alone.
6. **Check it:** `.venv\Scripts\python src\doctor.py --json` gives `{"ok": true, "checks": [...]}`. Each failed check has a `fix`. Do it and check again, until `ok` is true. A check with `"needed": false` is only advice.
7. **Leave these to the user:** signing in, and setting a key. If only `Signed in to ...` fails, start the app: it shows a **Sign in** button that opens Claude Code's or Codex's own sign-in, and goes on by itself afterwards. For a key, they set the environment variable themselves and open a new window.
8. **Start it:** `.\start.cmd`. Tell them: press **Ctrl+Alt+L** and talk, press it again to hang up, say "stop" to stop. With typing only: press **Ctrl+Alt+K** and type. The first time, the bar itself gives them three things to try, and [docs/FIRST.md](docs/FIRST.md) has ten.

**To update it later:** close TerpPilot, then run `.\update.cmd`. Settings and history stay.

**Something is missing or broken:** `.\install.cmd -Keep` puts it back and leaves the settings alone.

**To remove it:** the user runs `remove.cmd`. It asks about each thing, and some of it cannot be brought back, so leave the answers to them.

**If security software stops a step:** tell the user what it said and which step it was, and stop there. Never add an exclusion, never switch protection off, and do not try the same thing in a disguise. [docs/PROBLEMS.md](docs/PROBLEMS.md) has the answer for people.

### Never

- Never ask for, print or store an API key or password. `-Key` and `key =` take the **name** of an environment variable.
- Never turn on "Let other agents use this PC" for them, or edit `data/settings.json` to do it. That switch is theirs.
- Never answer an approval for them, and never weaken the approval rules to make something pass.
- Never commit `data/`. It holds their calls and memory.

## Use the PC through TerpPilot

If the user wants you to look at windows and work in them, see [docs/AGENTS.md](docs/AGENTS.md): MCP or a command line, off until they switch it on.

## Teach it something new

Do not edit `src/` for a new ability. Make an add-on: `python kit/kit.py new NAME`, then follow [kit/GUIDE.md](kit/GUIDE.md) until `python kit/kit.py check NAME` passes.

## Where things are

| | |
|---|---|
| `src/app.py` | the program: calls, window, timers |
| `src/pilot.py` | runs a request: plan, act, check. The approval rules are here |
| `src/alike.py` | several buttons that say the same: which one is meant |
| `src/soundalike.py` | names that only sound like the one he said |
| `src/alike.py` | several buttons that say the same: which one is meant |
| `src/accounts.py`, `src/chatgpt.py` | whether Claude Code and Codex are signed in, and starting their own sign-in |
| `src/brain.py`, `src/parts.py` | the models, and which part is used |
| `src/steps.py` | reads what a model writes, step by step and while it is still writing: short lines from Claude and ChatGPT, JSON from the rest |
| `src/voice.py`, `src/speech.py`, `src/ears.py` | live voice, local voice, speech recognition |
| `src/scribe.py` | ElevenLabs as the ears: what is sent, and when this PC hears by itself |
| `src/deck.py` | pause, play, next, ads, and moving a video: which player is meant |
| `src/nearby.py` | speech servers: hearing and talking with models that run in another program or on another PC |
| `src/reflex.py`, `src/words.py` | short commands that need no model |
| `src/desktop.py`, `src/page.py`, `src/hands.py` | windows, web pages, clicks and typing |
| `src/host.py`, `src/extras.py` | built-in abilities, and add-ons from others |
| `src/configure.py`, `src/doctor.py`, `src/install.ps1`, `get.ps1` | setup, update and health check |
| `src/ui/`, `src/shell/` | what is on the screen |
| `VERSION`, `CHANGELOG.md` | which version this is, and what is new in it. Only the owner publishes one, with `lab/release.py` |
| `lab/`, `kit/`, `docs/`, `results/` | tests, add-on kit, guides, scores |

## Change the code

- `.venv\Scripts\python -m pip install -r lab\requirements.txt` once. Then `.venv\Scripts\python lab\check.py` before every commit: it reads all files and runs every test that needs no model and touches nothing on the screen. `lab\check.py quick` only reads, in seconds.
- Anything that opens windows runs through `lab/aside.py`, on an invisible desktop: `python lab/aside.py lab/quick.py`.
- Never open the microphone in a test, and never test on the user's real windows or accounts.
- A change to what needs a yes needs a test in `lab/voice/rules.py`.
- `mac/` is a program of its own, in Swift, and shares no code with the rest. Everything here is about the Windows version.
- Windows only, Python 3.11 or newer, no new package without a good reason and a line in `NOTICE`.
