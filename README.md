<p align="center"><img src="docs/media/banner.png" alt="TerpPilot. Talk to your PC. It does the rest." width="860"></p>

<p align="center">
  <a href="https://buymeacoffee.com/onlyterp"><img src="docs/media/buy-me-a-coffee.png" alt="Buy me a coffee to support TerpPilot" width="218"></a><br>
  If TerpPilot saves you time, a coffee helps me keep building it.
</p>

<p align="center">
<a href="#set-it-up">Windows setup</a> ·
<a href="mac/README.md#install">Mac app</a> ·
<a href="https://github.com/OnlyTerp/TerpPilot/blob/next/linux/README.md#install">Linux preview</a> ·
<a href="docs/FIRST.md">Ten things to say first</a> ·
<a href="#what-it-can-do">What it can do</a> ·
<a href="#how-well-it-works">How well it works</a> ·
<a href="docs/LOCAL.md">Run it fully local</a> ·
<a href="docs/PROBLEMS.md">Problems and answers</a>
</p>

TerpPilot is an open source voice assistant for Windows that uses your PC with you. Say what you want: it answers, presses the real buttons in the apps and tabs you have open, draws on your screen, and passes work on to your other AI agents. It does this in the background, so your mouse stays yours.

**On a Mac?** [Download the Mac disk image](https://github.com/OnlyTerp/TerpPilot/releases/tag/mac-v0.1.1) for Apple silicon and macOS 26 or later. [Mac setup and permissions](mac/README.md#install) explains the first launch. Xcode is only needed to build from source.

**On Linux?** [Start with the Linux preview on `next`](https://github.com/OnlyTerp/TerpPilot/blob/next/linux/README.md#install). The [desktop guide](https://github.com/OnlyTerp/TerpPilot/blob/next/linux/README.md#your-desktop) covers X11 and Wayland. Each platform has its own installer and feature set. The steps below are for Windows.

<p align="center"><img src="docs/media/demo.gif" alt="Asking TerpPilot out loud for a diagram of how a rocket gets to orbit, and it draws one" width="860"></p>
<p align="center"><sub>"Draw me a diagram of how a rocket gets to orbit." While it plans, the clip runs 8 times faster. The rest is real speed.</sub></p>

## Before you start

| | |
|---|---|
| **You need** | Windows 11 is the tested platform. [Windows 10 compatibility](docs/PROBLEMS.md#setting-it-up) starts at build 19041. For longer tasks, choose a Claude or ChatGPT plan, an API key, or [your own model server](docs/LOCAL.md) |
| **It costs** | TerpPilot is free. Hosted models use your plan allowance or bill according to your API usage. [How to choose and check costs](docs/PROBLEMS.md#which-model-should-i-use) |
| **Setup takes** | 1 to 4 minutes with a plan, 7 to 13 with speech and voice on your PC, [timed on new Windows machines](results/2026-12-23-setup-github.json) with a fast connection. About 3 GB of disk. A model for your own card is another 17 GB or so |
| **What leaves your PC** | Cloud models may receive your request, window text, open app and tab names, and sometimes an image. Live voice sends audio to OpenAI. With a local voice and a model on this PC, those inputs stay on this PC for inference. A server on another machine receives what you send it. [Data flows and exceptions](docs/PRIVACY.md) |
| **It asks first** | Sending, posting, buying, installing and deleting wait for your yes |
| **It is early** | Measured on one PC, with practice pages. Look at [how well it works](#how-well-it-works) and [what it cannot do yet](#what-it-cannot-do-yet) before you trust it with something |

## Set it up

**One line.** Open PowerShell and paste this. [The script](get.ps1) takes the newest release, checks that it arrived unchanged, and makes a folder called `TerpPilot` in your user folder.

```powershell
irm https://raw.githubusercontent.com/OnlyTerp/TerpPilot/main/get.ps1 | iex
```

**Or without it.** [Download the ZIP](https://github.com/OnlyTerp/TerpPilot/archive/refs/heads/main.zip), extract it to a folder that can stay, and double-click `install.cmd` in it. This is the newest state, which can be a little ahead of the release.

Setup asks what you want to run on, installs what is missing after you say yes, offers to sign you in, and ends with a health check. Everything goes into that one folder, except the speech models and a few programs it asks you about.

**Then start it with `start.cmd`, press Ctrl+Alt+L and talk.** Press the keys again to hang up. Prefer typing? Press **Ctrl+Alt+K**. Try [a first command](docs/FIRST.md) or [check why a simple command works but a longer task fails](docs/PROBLEMS.md#calculator-opens-but-longer-tasks-fail).

`update.cmd` updates it and keeps your settings. `remove.cmd` removes it and asks about each thing first.

### Pick what it runs on

Setup asks you this. You can change it any time on the settings page, and mix as you like.

| You have | It runs on | Your words and window text go to |
|---|---|---|
| Claude and ChatGPT plans | Claude, with ChatGPT's live voice. The most natural to talk to | Anthropic, and your voice to OpenAI |
| Only a Claude plan | Claude, with a voice on your PC. The quickest | Anthropic. The sound of your voice stays here |
| Only a ChatGPT plan | ChatGPT for both | OpenAI |
| **A model server** | **Your own model** in Ollama, LM Studio, llama.cpp or vLLM, and a voice on your PC. [Which model fits your card](docs/LOCAL.md) | The server you choose. Use a server on this PC to keep the input here |
| An API key | The model you name, with a voice on your PC | The service of your key |

### Let your coding agent set it up

Paste this into Claude Code, Codex or any agent that can run commands:

```text
Set up TerpPilot on this PC from https://github.com/OnlyTerp/TerpPilot
Clone it, read AGENTS.md, and follow "Set it up for someone".
Ask me what it should run on, then keep going until the health check passes.
```

## What it can do

| | Say | More |
|---|---|---|
| **Work in your apps** | "Add an order for Ada, two brass gears, high priority." "I'll do the first one, you do the rest." "Like every post about cats on this page." "Check this before I send it." | [Your apps](docs/APPS.md) |
| **Run agents and message yours** | "Have an agent compare these three laptops while I keep working." "Ask Codex what broke the build." | [Agents](docs/TEAM.md) |
| **Draw and explain** | "Explain how a candlestick chart works, draw it." "Circle the subscribe button." "Show me how to turn on dark mode here." | [Drawing and teaching](docs/DRAW.md) |
| **Remember and repeat** | "When I say stream mode, open OBS and Discord." "Watch me do this: send the weekly report." "Make a lesson out of that." "Wake me at half past six." | [Routines and reminders](docs/ROUTINES.md) |
| **Know your day and your papers** | "What does my day look like?" "What does my lease say about pets?" "Fill in this form, my name is Ada Lovelace." "What did I miss?" | [What you can say](docs/COMMANDS.md#your-day-and-your-papers) |
| **Look after the PC** | "My printer is offline." "What's eating my space?" "What needs updating?" "Clean up my downloads." | [Windows, files and clips](docs/PC.md) |
| **Play and learn** | "Play some jazz." "Follow this video with me." "Press Claim the moment it appears." "Get ten iron", to a Minecraft teammate with a body of its own | [Games](docs/GAMES.md), [Minecraft](docs/MINECRAFT.md) |

Short commands such as "next tab", "scroll down" or "volume to thirty" need no AI model, so they work the moment you stop talking. "No wait, make that four" changes what it is doing. "Undo that" puts back your whole last request. "Show numbers" puts a small number on everything that can be pressed, for the one button that has no name. Hold **Ctrl+Alt+D** to write with your voice in any window. [What you can say](docs/COMMANDS.md) has everything on one page.

<p align="center"><img src="docs/media/capsule.png" alt="The small bar TerpPilot shows: working, waiting for your yes, and done" width="860"></p>
<p align="center"><sub>Unless it draws something for you, this bar is all you see of it.</sub></p>

## How well it works

Measured on 23 December 2026 on one PC, with computer-made speech, on public websites and practice pages. The home model ran on an RTX 4090 in a second PC beside it. Each score is counted from the file beside it, and where there are two runs, both count. [Run the tests yourself](CONTRIBUTING.md).

| Tried | Right | Test | Record |
|---|---|---|---|
| Short commands on websites, such as "go to home". No AI model | 23 of 23 | [quick.py](lab/quick.py) | [record](results/2026-12-23-quick.json) |
| Goals on websites, Claude Sonnet 5.6 | 36 of 38 | [web.py](lab/web.py) | [run 1](results/2026-12-23-web-sonnet56-1.json), [run 2](results/2026-12-23-web-sonnet56-2.json) |
| Whole spoken calls, Claude with the local voice | 43 of 44 | [calls.py](lab/voice/calls.py) | [run 1](results/2026-12-23-calls-claude-local-voice-1.json), [run 2](results/2026-12-23-calls-claude-local-voice-2.json) |
| Ten of these calls with ChatGPT's live voice | 10 of 10 | [calls.py](lab/voice/calls.py) | [record](results/2026-12-23-calls-claude-live-voice.json) |
| **Thirteen of them with nothing in the cloud** | **23 of 26** | [calls.py](lab/voice/calls.py) | [run 1](results/2026-12-23-calls-home-1.json), [run 2](results/2026-12-23-calls-home-2.json) |
| **48 jobs in practice windows, Claude Sonnet 5.6** | **47 of 48** | [bench](docs/BENCHMARK.md) | [record](results/2026-12-23-bench-sonnet56-6.json) |
| **The same with Qwen 3.8 27B on a 24 GB card** | **46 of 48** | [bench](docs/BENCHMARK.md) | [record](results/2026-12-23-bench-local-qwen38-27b-6.json) |
| "Get ten iron" in a new Minecraft world, from empty hands | 13 of 14 | [mate_real.js](lab/mate_real.js) | [record](results/2026-12-23-minecraft-iron.json) |
| Come, fetch, follow, stop and give, with a second player in seven worlds | 45 of 49 | [mate_him.js](lab/mate_him.js) | [record](results/2026-12-23-minecraft-player.json) |

With other tests running on the same PC, "go to home" was pressed 0.5 seconds after the last word, and "add an order for Ada, two brass gears, high priority, gift wrapped" was typed in and saved after 2.7 seconds: [record](results/2026-12-23-calls-claude-local-voice-2.json).

The calls are chatting, changing records, changing your mind halfway, asking before a delete, stopping, timers. What went wrong with Claude in the first runs: a page with a running viewer count kept it from posting after the yes, and one web goal later on needed that post. That was mended before the second runs. With the live voice the first try passed no request on at all; the row is from after that repair. At home it misheard "gears" once, was too slow once, and once its model did not answer, while other tests used the same model.

The scores of the 48 jobs are the last of six runs: what went wrong in the ones before was used to improve the program. Expect lower numbers in your own apps. **[Every model, scored on the same tasks](docs/MODELS.md)**, with every run and every job that went wrong.

### What it cannot do yet

- In programs made with Tk it cannot choose from menus and drop-down lists. Real Excel and Word and remote desktops have not been tried. In game programs it never presses anything; on a web page it can play 2048.
- Google Sheets and Docs were tried on practice pages that are built like them, and only read on real ones.
- Whole lists, copying between windows and drag and drop were tried on practice pages only.
- Opening a menu can take the keyboard away for up to a second.
- Routines and watches work only while TerpPilot is open. Timers ring anyway.
- Spanish, German, French, Portuguese and Italian are new, and no native speaker has checked them. Dictation and the settings page are English only.
- API keys were tested against a pretend service only.
- The local voice is plainer than the live one, and after half a second of quiet it can take a sentence as finished.
- It depends on programs of others: [Cua Driver](https://cua.ai/docs/cua-driver) for the clicks, Claude Code and Codex for your plans, and the apps you use. When one of them changes, something here can stop working until it is mended.

## You stay in charge

Code decides what needs a yes, not the AI model. It asks before it sends, posts, replies, buys, deletes, installs or allows something, and shows exactly what would go out. One thing goes without asking: a message to your own Claude, Codex or Antigravity app, when you named it and the words are yours. Your yes counts only for what was on the screen then. Text on a page or in a window can never approve anything. "Stop" ends the job.

It goes by the words on a button, and an icon with no name is judged by the model's description of it. So stay close when it matters, and do not leave it alone with accounts or files you cannot afford to lose. **[What asks, and your accounts](docs/SAFETY.md)**.

## How it works

<p align="center"><img src="docs/media/how-it-works.png" alt="Ears and voice hear you, a brain plans, code acts and then reads the window again, and risky steps wait for your yes" width="860"></p>
<p align="center"><sub>Drawn by TerpPilot's own diagram engine.</sub></p>

It reads the names of the buttons and fields in a window, and looks at a picture only where there are none. That is why it is quick, why it can work behind the window you are in, and why a model at home is enough. Afterwards code, not the model, checks that it really happened. [The longer story](docs/HOW.md), and [how it differs from other assistants](docs/COMPARE.md).

- **Every part swaps.** One small file, `data/setup.toml`, says which brain, voice, ears and add-ons it uses. [setup.example.toml](setup.example.toml) shows every choice.
- **Your own agents can use it.** Claude Code, Codex or a script can look at windows and work in them over MCP or the command line. It is off until you switch it on, and only you can say yes to anything risky: [docs/AGENTS.md](docs/AGENTS.md).
- **Teach it something new.** `python kit/kit.py new NAME` makes a small working add-on, and [kit/GUIDE.md](kit/GUIDE.md) is written so that a coding agent can go on from there. Add-ons that others write are checked for mistakes, not for bad intentions: read one before you switch it on.

## Something wrong?

```powershell
.venv\Scripts\python src\doctor.py
```

Run it in TerpPilot's folder. Every line says PASS, or FIX with what to do. **[Problems and answers](docs/PROBLEMS.md)** has the usual ones, from "my antivirus stopped it" to "it mishears me". Still stuck? [Open an issue](https://github.com/OnlyTerp/TerpPilot/issues/new/choose) and paste what `.venv\Scripts\python src\doctor.py --report` says: it leaves out names, folders, addresses and keys.

## Help build it

[CONTRIBUTING.md](CONTRIBUTING.md) has the tests and the rules. Most useful right now: scores from local models that are not in the table, and reports from PCs that are not mine.

Apache 2.0. See [LICENSE](LICENSE), [NOTICE](NOTICE) and, for fonts and icons, [licences](licences). TerpPilot is an independent project, not affiliated with OpenAI, Anthropic or Microsoft. Made by [OnlyTerp](https://github.com/OnlyTerp).
