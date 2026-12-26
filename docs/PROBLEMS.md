# Problems and answers

For [Mac](../mac/README.md#install) or the [Linux preview](https://github.com/OnlyTerp/TerpPilot/blob/next/linux/README.md#install), start with the instructions for that platform.

Run the Windows health check from TerpPilot's folder in PowerShell.

```powershell
.venv\Scripts\python src\doctor.py
```

Read any line marked **FIX**. The check can send a sample request to the configured model, which may count toward your usage. Running `.\install.cmd -Keep` repairs missing components and leaves your settings alone.

## Setting it up

**My antivirus stopped the install line. Is it a virus?**
No, but good that you ask. A line that fetches a script and runs it at once is also what malware uses, so scanners judge the line without looking at the script. On 22 December 2026 Microsoft Defender stopped it on one PC, when another program had started it as `powershell -Command "irm ... | iex"`, and called it `Trojan:Win32/Commando.C!ml`. A day later the same line, pasted, started that way and saved as a file, ran on a clean Windows at GitHub with every protection on, and nothing was reported. So we cannot promise that it stays quiet on yours.

Leave your protection as it is and go the other way: [download the ZIP](https://github.com/OnlyTerp/TerpPilot/archive/refs/heads/main.zip) or clone the repository, extract it, and run `install.cmd`. You can read [get.ps1](../get.ps1), which is what the line runs, and [src/install.ps1](../src/install.ps1), which does the work, before you start anything. If a step is still stopped, [tell us which](https://github.com/OnlyTerp/TerpPilot/issues/new/choose).

**Windows asks whether I trust `install.cmd`.**
It does that with files from the internet. The file is a few lines of text: open it with Notepad and look.

**It closes at once, or says that files are missing.**
You started it inside the ZIP. Right-click the ZIP, choose Extract All, and run `install.cmd` in the new folder.

**Do I need to be an administrator?**
Not for TerpPilot itself: it lives in one folder of yours. Windows may ask when a missing program such as Python or Microsoft's Visual C++ runtime is installed, and before some repairs, such as starting the print service again.

**Does it run on Windows 10? On a Mac or Linux?**
Windows 11 is the tested version. Both the [installer](../src/install.ps1) and [health check](../src/doctor.py) accept Windows 10 version 2004 (build 19041) or newer. We haven't measured reliability on Windows 10. Run `winver` to check your build.

There is a separate [Mac disk image](https://github.com/OnlyTerp/TerpPilot/releases/tag/mac-v0.1.1) for Apple silicon on macOS 26 or later. The [Linux preview](https://github.com/OnlyTerp/TerpPilot/blob/next/linux/README.md#install) is in the [`linux/` folder](https://github.com/OnlyTerp/TerpPilot/tree/next/linux) on `next`. From that folder, use `./install.sh --dry-run` to preview the installation.

### Which model should I use?

If you already have a Claude or ChatGPT plan, start there. Sign in to Claude Code or Codex with that account. The plan option does not require a separate API key. An API key uses the provider's separate billing. For Windows background research agents, see [the example using Claude](FIRST.md).

If keeping requests on this PC matters, choose local speech **and** a model server on this PC. A small command like “scroll down” can run without asking a planner. Speech recognition, planning and reading a reply aloud are separate choices.

- [Compare local models](LOCAL.md#1-pick-a-model) using the available memory on your graphics card. Leave room for speech and the apps you use.
- [Check the task results](MODELS.md) for mistakes as well as speed. Thinking settings that helped one model led to more wrong changes on another.
- There is no fixed hourly model cost. For a representative task with a test document, compare the provider’s usage before and after. Count retries and any voice service separately. A second of local scrolling tells you little about a long form or an hour of live voice.

### My plan cannot use the selected model

Check that Claude Code or Codex is signed in to the intended account. If you reached a usage limit, check when it resets. Changing the model may still use the same allowance.

- **Stay on the same plan.** Quit TerpPilot. In `data/setup.toml`, set `model` to the exact model ID your plan offers, in double quotes. Use `[brain]` for planning or `[thinker]` for hard questions. Edit the existing entry if present. [See the file format](../setup.example.toml). Save and restart TerpPilot.
- **Switch to another provider.** In **Settings → What it runs on**, open **Planning** or **Hard questions**. Press **Try** beside an available alternative. This sends a test request that may count toward usage. If it works, press **Use it** to switch.

### Calculator opens but longer tasks fail

1. Press **Ctrl+Alt+K** and type “Open Calculator”. This checks the command path without using the microphone. It can still work when the planner is unavailable.
2. Open a short, non-private test document with a made-up detail. Ask “Summarize this document in one sentence.” If the longer request fails, run the check at the top of this page. For a plan, check sign-in. For a [local server](LOCAL.md#3-check-it), check the selected model is loaded and the context is large enough.
3. If typing works but speaking fails, check [the microphone and shortcut](#talking-to-it). If it works but seems slow, open **History → Last request** to compare model time with the rest of the job. For a full comparison, time the same task from your last word to the visible result, including any waits for the app.

**It says "Sign in".**
Click it. That opens Claude Code's or Codex's own sign-in in your browser. TerpPilot never sees your password, and goes on by itself afterwards.

### Setting it up by hand

`install.cmd` does this for you:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
# Cua Driver, for the clicks and typing: https://cua.ai/docs/cua-driver
irm https://cua.ai/driver/install.ps1 -OutFile cua-driver.ps1
$env:CUA_DRIVER_RS_VERSION = '0.85.0'
powershell -NoProfile -ExecutionPolicy Bypass -File cua-driver.ps1 -NoAutoStart -NoConnect -NoTest
cd src\shell; npm install; npx install-electron; cd ..\..           # the window, with Node.js. Without it, TerpPilot opens in Edge
.venv\Scripts\python src\configure.py                               # what it runs on
.venv\Scripts\python src\configure.py --ears cpu                    # the speech models; gpu with an NVIDIA card
.venv\Scripts\python src\doctor.py                                  # is everything there?
```

For your plans you also need [Claude Code](https://code.claude.com/docs) and [Codex CLI](https://learn.chatgpt.com/docs/codex/cli), signed in by you. For speech on an NVIDIA card: `.venv\Scripts\python -m pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12>=9,<10"`.

## Talking to it

**Nothing happens when I press Ctrl+Alt+L.**
Give it a moment after the start: the first time, models have to load. If another program owns that key, TerpPilot takes **Ctrl+Alt+J**; Settings shows which one it is. "Talk" on the bar does the same.

**It does not hear me.**
In Windows Settings, Privacy and security, Microphone, allow desktop apps to use it. Then choose the right microphone under System, Sound.

**It mishears me.**
With an NVIDIA card, run `.\install.cmd -Keep -Gpu on`: the larger speech model is the more accurate one. Or write `use = "large"` under `[ears]` in `data/setup.toml`. If it is mostly names, two things help: write them in `data/words.txt`, one to a line, or let [ElevenLabs](PRIVACY.md#elevenlabs-as-the-ears) be the ears, which is told the names in the window in front.

**It starts before I am finished.**
With the local voice, a whole sentence ends after a third to half a second of quiet. When something is missing or more is likely to come it waits longer, and it gets used to somebody who pauses for long. Just go on talking: what you add counts as a change.

**The call ended by itself.**
If the connection drops, it calls back within two minutes when it can. After sleep, press the keys again.

**It gets a name wrong.**
Put it into Settings, "Your words", one to a line.

**It talks too much.**
"Quiet mode." It goes on working and shows its answers on the bar.

## Doing things

**It pressed the wrong thing.**
Say “Stop” or press **Escape twice** before it takes another step. Check the app to see what went through, especially after a timeout. “Undo that” can reverse supported changes. It cannot recall a sent message or guarantee that an outside service reverses an action.

Open **History** from the icon next to the clock to inspect each step. **Last request** shows the model input, output and timing. To [report the problem](https://github.com/OnlyTerp/TerpPilot/issues/new/choose), include the app name, what you expected and what happened. Review **Copy for a report** before sharing. Keep private documents and raw account details out of public issues.

**It does not see what is in my app.**
Apps that paint themselves are read from their picture, so small or unusual text can be missed. In programs made with Tk it cannot choose from menus and drop-down lists. Programs that run as administrator cannot be worked by one that does not. In Firefox it does not read pages the way it does in Chrome or Edge.

**It is slow.**
With a local model, look at [LOCAL.md](LOCAL.md#when-it-does-not-work): usually part of the model is on the processor. With a plan, the connection and the hour of the day matter. Short commands should always be quick; if they are not, run the health check.

**It asks too often.**
What sends, buys, deletes or installs always asks, and that cannot be turned off. If it asked about something harmless, tell us the words on the button.

**A message to Claude, Codex or Antigravity did not arrive.**
The app has to be open. These apps have no official door for this, so an update of theirs can break it. Please report it with the app's version.

**Cutting a clip does not work.**
That needs [ffmpeg](https://ffmpeg.org) on this PC.

## Everything else

**How do I update it?** Close it, using Quit from the icon next to the clock, and run `update.cmd`. Settings and history stay.

**How do I change what it runs on?** On the settings page: it looks for what you have, tries your choice, and switches while it runs. Or run `install.cmd` again, or edit `data/setup.toml`.

**How do I get rid of it?** Run `remove.cmd`. It asks about each thing: the program, your settings and calls, the speech models, the second names in Ollama, and Cua Driver. Python, Claude Code and Codex stay, and Windows Settings, Apps can remove them.

**Where is what I said?** In the `data` folder, as plain text. Call logs go after 30 days, and "forget the last ten minutes" works at once. [Everything about it](PRIVACY.md).

**Can I use it at work, or build on it?** The code is Apache 2.0. For the accounts you run it on, their own terms count: [SAFETY.md](SAFETY.md#your-accounts).
