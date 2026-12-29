# Problems and answers

For [Mac](../mac/README.md#install) or the [Linux preview](../linux/README.md#install), start with the instructions for that platform. The checks below are for Windows.

**While TerpPilot runs:** open Settings, go to **Health check** and press **Check**. It lists what is wrong, mostly with a button that brings you to the right place. **Copy the report** gives you a text for asking, without names, folders, addresses or keys.

In a terminal, also when it does not run, in TerpPilot's folder:

```powershell
.venv\Scripts\python src\doctor.py
```

The check can send a sample request to the configured model, which may count toward your usage. Every line says PASS, or FIX with what to do. NEXT is a sign-in that is still yours to make, and NOTE is only advice. Running `.\install.cmd -Keep` puts back what is missing and leaves your settings alone. Still stuck? Add `--report` to the line above for a short text without names, folders or keys, which you can paste when you [ask](https://github.com/OnlyTerp/TerpPilot/issues/new/choose).

## Setting it up

**My antivirus stopped the install line. Is it a virus?**
No, but good that you ask. A line that fetches a script and runs it at once is also what malware uses, so scanners judge the line without looking at the script. On 22 December 2026 Microsoft Defender stopped it on one PC, when another program had started it as `powershell -Command "irm ... | iex"`, and called it `Trojan:Win32/Commando.C!ml`. A day later the same line, pasted, started that way and saved as a file, ran on a clean Windows at GitHub with every protection on, and nothing was reported. So we cannot promise that it stays quiet on yours.

Leave your protection as it is and go the other way: get the TerpPilot ZIP of the [newest release](https://github.com/OnlyTerp/TerpPilot/releases/latest) and extract it, or clone the repository, and run `install.cmd`. You can read [get.ps1](../get.ps1), which is what the line runs, and [src/install.ps1](../src/install.ps1), which does the work, before you start anything. If a step is still stopped, [tell us which](https://github.com/OnlyTerp/TerpPilot/issues/new/choose).

**Windows asks whether I trust `install.cmd`.**
It does that with files from the internet. The file is a few lines of text: open it with Notepad and look.

**It closes at once, or says that files are missing.**
You started it inside the ZIP. Right-click the ZIP, choose Extract All, and run `install.cmd` in the new folder.

**Do I need to be an administrator?**
Not for TerpPilot itself: it lives in one folder of yours. A missing Python goes in for you alone and needs none either. Windows may ask when Microsoft's Visual C++ runtime is installed, and before some repairs, such as starting the print service again.

**It says that a rule on this PC allows only programs it knows.**
Windows can be set to run only programs that somebody has approved. At work or school that is AppLocker or App Control, and only whoever manages the PC can allow TerpPilot. On your own PC it is Windows' Smart App Control. TerpPilot does not work around either, and installing it again changes nothing.

**Can two people who share this PC both use it?**
Yes, also when both are signed in at the same time. Give each their own copy, in a folder of their own: settings, memory and calls are kept in that folder. Two at once from one folder are refused. What an agent or Claude Code asks goes only to the one of whoever it runs for, never to the other.

**Does it run on Windows 10? On a Mac or Linux?**
Windows 11 is the tested version. Setup accepts 64-bit Windows 10 from version 2004 (build 19041). Windows 10 differences were tested with stand-ins only. Run `winver` to check your build. On ARM you need Windows 11.

The [Mac app](../mac/README.md#install) requires Apple silicon and macOS 26 or later. The [Linux preview](../linux/README.md#install) is in the [`linux/` folder](../linux/). From that folder, use `./install.sh --dry-run` to preview the installation.

**Does it run on Windows in S mode, LTSC or Server?**
Not in S mode: that only runs apps from the Microsoft Store. You can [leave S mode](https://support.microsoft.com/help/4023898) without charge, but there is no way back into it. LTSC and Server come without the Store and mostly without winget, so "install VLC" does not work there until you add winget as [Microsoft describes](https://learn.microsoft.com/windows/iot/iot-enterprise/deployment/install-winget-windows-iot). Our automatic tests at GitHub run on Windows Server, but we know of nobody who works with TerpPilot on it, or on LTSC.

**Does it run on my kind of PC?**
It was made on one PC: Windows 11, an NVIDIA card, a screen at 150%. For the PCs below, the code was tested with stand-ins, which pretend to be such a PC. Unless a line says more, we know of nobody who has used it on a real one. [Tell us](https://github.com/OnlyTerp/TerpPilot/issues/new/choose) how it goes on yours.

| Your PC | What to expect |
|---|---|
| ARM processor (Snapdragon) | Needs Windows 11, which translates programs made for Intel and AMD; Windows 10 on ARM cannot do that for 64-bit ones. Setup gets the Python for Intel and AMD on purpose. Setup for typing, the health check, Windows' voices and a first try without a model run on such a machine at GitHub. Nobody signs in or speaks to it there |
| AMD or Intel graphics, or none | With a plan or a key you need no card. This PC then hears on the processor, with a smaller speech model, as on GitHub's machines, where setup is tested. For a model of your own, see [LOCAL.md](LOCAL.md#1-pick-a-model) |
| Small screen, large text, or scaling up to 300% | The bar and the settings shrink to fit, and long answers scroll |
| Several monitors | Windows and marks go to the one you name. If one is unplugged, the settings window comes back to one that is there. Monitors with different scaling were only tried with stand-ins |
| Another keyboard layout | Calls, typing and dictation avoid AltGr characters on loaded keyboards. [Settings shows any fallback](COMMANDS.md#the-keys). |
| No administrator password | Setup needs none for TerpPilot itself. Microsoft's Visual C++ runtime does, if it is missing, and hearing on this PC does not load without it: ask whoever manages the PC |
| A company's PC | A proxy in Windows' settings is used, also one that a script names. Where PowerShell scripts are not allowed, setup says so and stops |
| A virtual PC, or yours over Remote Desktop | Windows gives no picture while the Remote Desktop window is minimized, so keep it open. For the microphone, see [It does not hear me](#talking-to-it) |

### Which model should I use?

If you already have a Claude or ChatGPT plan, start there. Sign in to Claude Code or Codex with that account. The plan option does not require a separate API key. An API key uses the provider's separate billing. TerpPilot uses Claude Code to start its own background workers. It can also follow sessions you already have open in [other AI apps](TEAM.md).

Short commands can run without a planner. For longer tasks you can also use [your own model server](LOCAL.md). To keep requests on this PC, run the model and speech here. A server on another machine receives the request.

There is no fixed hourly model cost. Compare the provider's usage before and after a typical task with a test document. Count retries and any voice service separately.

### My plan cannot use the selected model

Check that Claude Code or Codex is signed in to the intended account. If you reached a usage limit, check when it resets. Changing the model may still use the same allowance.

- **Stay on the same plan.** Quit TerpPilot. In `data/setup.toml`, set `model` to the exact model ID your plan offers, in double quotes. Use `[brain]` for planning or `[thinker]` for hard questions. Edit the existing entry if present. [See the file format](../setup.example.toml). Save and restart TerpPilot.
- **Switch to another provider.** In **Settings → What it runs on**, open **Planning** or **Hard questions**. Press **Try** beside an available alternative. This sends a test request that may count toward usage. If it works, press **Use it** to switch.

### Calculator opens but longer tasks fail

1. Press **Ctrl+Alt+K** and type “Open Calculator”. This checks the command path without using the microphone. It can still work when the planner is unavailable.
2. Open a short, non-private test document with a made-up detail. Ask “Summarize this document in one sentence.” If the longer request fails, run the check at the top of this page. For a plan, check sign-in. For a [local server](LOCAL.md#3-check-it), check the selected model is loaded and the context is large enough.
3. If typing works but speaking fails, check [the microphone and shortcut](#talking-to-it). If it works but seems slow, open **History → Last request** to compare model time with the rest of the job. For a full comparison, time the same task from your last word to the visible result, including any waits for the app.

**It says "Sign in".**
Click it. That opens Claude Code's or Codex's own sign-in in your browser. If Claude Code or Codex is missing, it offers to install it first. You closed the window, or none came? Click again. TerpPilot never sees your password, and goes on by itself afterwards. If only the live voice is missing its ChatGPT sign-in, everything else runs already: type meanwhile, or choose another voice in Settings.

**It says "No connection to Claude".**
It started without the internet, or that service does not answer. [Short commands](COMMANDS.md) work all the same, typed, or spoken if there is a speech model on your PC: "scroll down", "open Discord", "set a timer for ten minutes". What needs the model works again by itself once it is back.

**It says "Claude Code cannot run here".**
Claude Code needs a processor with AVX. Most PCs from before about 2012 lack it, and so do cheap ones until about 2020 (Celeron, Pentium) and some virtual machines. Choose something else to think with, such as an API key. In a virtual machine, switch AVX on in its settings.

**It says "Could not start", or a box says "TerpPilot could not start".**
Run the health check above and do what stands behind FIX. Without Cua Driver, which does the clicking, TerpPilot starts and talks, but presses and types nothing in your apps. If it was there before, your security software may have taken it away.

**It says "Claude is billed to your API key, not to your plan".**
Windows has a key in the variable `ANTHROPIC_API_KEY`, and Claude Code takes that before your plan. To use your plan, search Windows for "environment variables", delete that variable and start TerpPilot again.
### Setting it up by hand

`install.cmd` does this for you:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
# Cua Driver, for the clicks and typing: https://cua.ai/docs/cua-driver
irm https://cua.ai/driver/install.ps1 -OutFile cua-driver.ps1
$env:CUA_DRIVER_RS_VERSION = '0.85.0'
powershell -NoProfile -ExecutionPolicy Bypass -File cua-driver.ps1 -NoAutoStart -NoConnect -NoTest
# Electron, for the window, from its own releases. Without it, TerpPilot opens in Edge
cd src\shell
$v = (Get-Content package.json -Raw | ConvertFrom-Json).devDependencies.electron
$from = "https://github.com/electron/electron/releases/download/v$v"
irm "$from/electron-v$v-win32-x64.zip" -OutFile electron.zip
irm "$from/SHASUMS256.txt" -OutFile sums.txt
if (Select-String -Path sums.txt -SimpleMatch "$((Get-FileHash electron.zip).Hash) *electron-v$v-win32-x64.zip" -Quiet) { Expand-Archive electron.zip node_modules\electron\dist } else { 'This is not what Electron published. Get it again.' }
Remove-Item electron.zip, sums.txt
cd ..\..
.venv\Scripts\python src\configure.py                               # what it runs on
.venv\Scripts\python src\configure.py --ears cpu                    # the speech models; gpu with an NVIDIA card
.venv\Scripts\python src\doctor.py                                  # is everything there?
```

For your plans you also need [Claude Code](https://code.claude.com/docs) and [Codex CLI](https://learn.chatgpt.com/docs/codex/cli), signed in by you. If your PC does not allow PowerShell scripts at all, the Cua Driver line above is stopped too: ask whoever manages the PC, or look on [Cua's page](https://cua.ai/docs/cua-driver) for another way. For speech on an NVIDIA card: `.venv\Scripts\python -m pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12>=9,<10"`.

**The bar went away and came back, or it says that its window crashed.**
Most often the driver of the graphics card did that. TerpPilot then starts the bar once more without the graphics card, until you close TerpPilot; the next start tries the card again. If it happens at every start, install the newest driver from the maker of the card or the PC. What went wrong is in `data/trouble.txt`.

## Talking to it

**Nothing happens when I press Ctrl+Alt+L.**
Give it a moment on the first start while the models load. If another program needs the shortcut or AltGr+L types a character such as Polish ł, TerpPilot tries **Ctrl+Alt+J**. Check **Settings → Keys** for the active shortcut. If neither key is available, choose another letter or use **Talk** on the bar.

**It does not hear me.**
In Windows Settings, Privacy and security, Microphone, allow desktop apps to use it. Then choose the right microphone under System, Sound. Over Remote Desktop, the microphone stays on the PC you sit at until you allow it: close the connection, and in Remote Desktop Connection choose Show Options, Local Resources, Remote audio, Settings, Record from this computer. If the bar says "The microphone did not open", close other programs that may be using it. If it says "Your microphone is silent", look for a mute switch on the microphone or headset.

**My Bluetooth headphones sound like a telephone.**
Most Bluetooth headsets cannot play music in full quality while their own microphone is open: Windows switches them over while you are in a call or dictate, and with "Start with a phrase" for as long as the bar shows the phrase. Choose another microphone, such as the one in your laptop, under Windows Settings, System, Sound, Input. The headphones then stay as they are.

**It mishears me.**
With an NVIDIA card (GTX 10 series or newer), run `.\install.cmd -Keep -Gpu on`: the larger speech model is the more accurate one. Without one, you can write `use = "large"` under `[ears]` in `data/setup.toml` and then run `.\install.cmd -Keep`, which downloads that model (1.5 GB). It is slower on the processor. If it is mostly names, two things help: write them into Settings, "Your words", one to a line (`data/words.txt` works as well, both count in calls and when you dictate), or let [ElevenLabs](PRIVACY.md#elevenlabs-as-the-ears) be the ears, which is told the names in the window in front.

**It starts before I am finished.**
With the local voice, a whole sentence ends after a third to half a second of quiet. When something is missing or more is likely to come it waits longer, and it gets used to somebody who pauses for long. Just go on talking: what you add counts as a change.

**The call ended by itself.**
After three minutes in which nobody asks for anything, it hangs up. You can choose up to 30 minutes in Settings, under Limits. A call that you began with the start phrase or by holding the key ends after 45 seconds of quiet. If the connection drops, it calls back within two minutes when it can. After sleep, press the keys again.

**It suddenly sounds different.**
When you start a call and ChatGPT cannot be reached, or your plan's live voice is used up, that call runs on this PC's own voice and ears, and it says so. The next call tries the live voice again. A call that is already open does not change over: when it drops, press the keys. Without internet, short commands work; what needs a brain in the cloud waits for it. It needs the speech model on this PC. If that is missing, it tells you and downloads nothing: `.\install.cmd -Keep` gets it. To switch this off, write `spare = false` under `[voice]` in `data/setup.toml`.

**It says that something else answers in place of Claude, or that the secure connection fails.**
In a hotel, a train or a café, open any page in your browser and sign in to the Wi-Fi first. If the date or time is wrong, put it right in Windows Settings, Time and language. On a company PC, ask whoever manages it whether the filter's certificate is in Windows. With a virus scanner that looks into encrypted connections, its own help can tell you why its certificate is not there. TerpPilot goes by the certificates that Windows trusts, never skips that check, and tries again by itself.

**It gets a name wrong.**
Put it into Settings, "Your words", one to a line. If it always hears something else, write that first: `cloud code = Claude Code`.

**It talks too much.**
"Quiet mode." It goes on working and shows its answers on the bar.

## When it says why it cannot answer

It says what happened and what to do. Here is a little more, by the words you see or hear. Claude and ChatGPT stand for whichever one you use.

| What it says | What to do |
|---|---|
| "is signed out on this PC" | Click **Sign in** on the bar. If it is not there: Settings, **What it runs on**, open the part that uses that plan, and click it there. Or run `claude auth login`, `codex login` or `ollama signin` yourself. Then ask again |
| "plan is used up for now" | It is your plan's own limit, shared with everything else you use it for. Wait for the time it names, or choose another brain in the settings |
| "has no credit left", "There is no credit left for this key" | Add credit where the account or the key is from. A spending limit that you set there counts as well |
| "did not accept the key" | The key is wrong, old or was deleted. Put a new one into the variable it names (search Windows for "environment variables"), then quit TerpPilot and start it again. If it says to delete `ANTHROPIC_API_KEY`: Claude Code takes that key before your plan |
| "Your key is missing" | Click **Set key** on the bar. In Windows' window click New, take the name that the bar shows, and put your key under Value. TerpPilot goes on by itself |
| "does not have the model I use", "has no model called" | For Claude or ChatGPT, [check your plan and change the model](#my-plan-cannot-use-the-selected-model). For Ollama, `ollama list` shows what you have |
| "that is too much right now", "is overloaded right now", "has a problem of its own right now" | Nothing is wrong on your PC. Wait a few minutes |
| "That was too much at once" | Ask for a smaller part. With a local model, load it with a longer context: [LOCAL.md](LOCAL.md#when-it-does-not-work) |
| "cannot be reached" | The internet is gone, or something blocks it. If it is your own model server on another PC, see whether that one is on. Your request waits up to ten minutes and goes on by itself |
| "Nothing answers at", "does not answer. Is it running?" | Start Ollama, LM Studio or your own server. The request goes on by itself when it was waiting |
| "is still loading" | A model on your own PC can take a minute the first time |
| "Windows blocked the microphone", "Your microphone is silent" | Click **Settings** on the bar: it opens the page of Windows where you can change that. Look for a mute switch on the headset too. Typing works meanwhile |
| "Another program holds the microphone" | Close that program, often one for calls or recording |
| "TerpPilot could not start" | Say yes to the repair in that box. It puts back what is missing and keeps your settings. If the box says that another program uses a port, close that program or restart the PC |
| "There is not enough memory" | Close games and other programs that use the graphics card, or choose a smaller model |
| "cannot use the chat template" | That model file does not fit your server. Update the server, or choose another model |
| "does not trust the connection" | Set the date and time in Windows. If they are right, a virus scanner or your company's network looks into the traffic: ask whoever runs it. Do not switch protection off for this |
| "Your network wants you to sign in first" | In a hotel: open any page in your browser and sign in there. At work a proxy wants a name and password, and the browser cannot do that for TerpPilot. Ask IT to let this PC reach these without them: for Claude `api.anthropic.com`, `claude.ai` and `platform.claude.com`, for ChatGPT `chatgpt.com` and `auth.openai.com`, for a key the address of that service |
| "is missing on this PC", "is too old" | For a missing one, quit TerpPilot, run `install.cmd` again and start it. To update: `claude update`, or Codex the way you installed it |
| "stopped by itself", "took too long to answer", "broke off in the middle" | Ask once more. If it keeps happening, run the health check at the top of this page |
| "does not take what I send it" | That model or service does not fit. Choose another one on the settings page |
| "Your plan's voice is used up" | Live voice has a limit of its own. Type meanwhile, or choose the voice on this PC in the settings |
| "The voice did not start" | Press Talk again. If it stays like that, quit TerpPilot and start it again |
| "My brain stopped working on that" | Nobody knows why yet. Ask once more, and if it happens again, please [report it](https://github.com/OnlyTerp/TerpPilot/issues/new/choose) |

## Doing things

**It pressed the wrong thing.**
Say "undo that", which puts back your whole last request. Then say "that was wrong, you should have ...". For a second look, open **History** from the icon next to the clock: it lists each step. **Last request**, below it, shows what the model was sent, what it answered and how long each part took. If it happens again, please [report it](https://github.com/OnlyTerp/TerpPilot/issues/new/choose) with the app's name, and paste what **Copy for a report** gives you: the version, times, sizes and kinds of steps, and in which function of TerpPilot it failed, without names, addresses or typed text.

**It does not see what is in my app.**
Apps that paint themselves are read from their picture, so small or unusual text can be missed. In programs made with Tk it cannot choose from menus and drop-down lists. Programs that run as administrator cannot be worked by one that does not. Firefox is read like Chrome from version 143 on; in an older one it does not know the tabs or the address. It was tried in the real Firefox 162, but only on practice pages, so [tell us](https://github.com/OnlyTerp/TerpPilot/issues/new/choose) how it goes on yours. [What is different there](APPS.md#which-browser-is-tried-how).

**It is slow.**
With a local model, look at [LOCAL.md](LOCAL.md#when-it-does-not-work): usually part of the model is on the processor. With a plan, the connection and the hour of the day matter. Short commands should always be quick; if they are not, run the health check. It says how long this PC needs to write down a sentence, and what helps when that is too long.

**It was quick, and after days it is slow.**
Choose Quit from the icon next to the clock and open it again. Settings, notes and timers stay. An agent that is still at work stops, and goes on when you say so. If it is as slow after that, how long it was open is not the reason: see "It is slow" above. While nobody speaks it should take 1 to 2 % of one processor core, with a voice and a brain in the cloud or local ones that rest. If the fan stays loud long after your last word, please report that.

**What does it leave on the disk?**
About 0.6 MB of logs for a thousand requests, and they go after 30 days. If you keep them for good (`"keep": 0` in `data/settings.json`), a year of a thousand requests a day is about 200 MB. The bar's own browser profile, and once 250 MB of tools for agents in `TerpPilot/.tools`, stay the same size. What agents made for you is yours: it stays in the folder `TerpPilot` in your user folder until you delete it.

**It asks too often.**
What sends, buys, deletes or installs asks, and that cannot be turned off. The one exception is [a message in your own words to your other AI apps](SAFETY.md#what-needs-your-yes). If it asked about something harmless, tell us the words on the button.

**It says that Claude or ChatGPT is signed out.**
Open Settings from the icon next to the clock. Under "What it runs on", open the part that uses that plan and click **Sign in**. Then ask again.

**It says that a limit is reached, or that the voice is used up.**
That is the limit of your own plan. The page **Usage** shows how much is used and when it starts again, if the service says so. Until then, choose something else in Settings under "What it runs on". For the voice, the one on this PC needs no plan.

**Hermes Agent is missing or a chat will not resume.**
Install Hermes with ACP support. TerpPilot checks the Windows installation for `hermes-acp.exe` or `hermes.exe acp`. For a custom installation, put the folder with `hermes-acp.exe` on your PATH. Open Hermes once and select its model. TerpPilot uses `HERMES_HOME` if you set it, otherwise the active profile under `%LOCALAPPDATA%\hermes`. To resume an older chat, select its original profile. Check the last message in Hermes before repeating a request.

**T3 Code asks for a model or the thread did not start.**
Open the project in T3 Code and select its default provider and model. If that model is disabled or hidden, choose one you can use. When both model options and an automatic fallback are configured, start the thread in T3 Code and use **Message** on its row in TerpPilot. This keeps your options private and avoids sending a new request to a different provider. If delivery is unclear, check the thread before trying again.

**Hermes or T3 Code cannot find the desktop tools.**
Open **Agents → Manage tools** in TerpPilot and check the profile or project. Choose **Test tools** and open a fresh agent session. For T3 Code use 0.1.18 or later with a provider that accepts MCP. Check that `T3CODE_HOME` points to your running installation if you use a custom folder. [Setup and permissions](AGENTS.md#hermes-agent-and-t3-code-on-windows) are separate. If a server or skill was edited, review it in the host. TerpPilot leaves your edits in place.

**A message to Claude, Codex, Antigravity, OMP, T3 Code or Tern did not arrive.**
Check the chat before trying again. The app has to be open, and a message may have reached it even if TerpPilot could not tell. If an update broke the connection, please report the app's version.

- **OMP.** [Connect OMP](TEAM.md#omp) and reopen the session. If TerpPilot says the extension is different, it leaves it alone. Check for changes of your own before removing it. For an older TerpPilot extension, use `disconnect omp` with the version that installed it, then `connect omp` with the new one and reopen the session.
- **Tern.** If the plugin needs updating, run the [Tern connection command](TEAM.md#tern) again. Reload any open Tern windows after you connect, update or disconnect. An older copy can keep running in an open window. If TerpPilot cannot verify the plugin, check for a local edit or another plugin with the same name. TerpPilot leaves those files alone. If a pane is waiting for your OK, answer there first. If Tern accepted or queued your message, check that pane for the reply.

**Cutting a clip does not work.**
That needs [ffmpeg](https://ffmpeg.org) on this PC. Say "install ffmpeg", or install it yourself, then quit TerpPilot and start it again so that it finds it.

**It says that Controlled folder access keeps it from writing.**
That is a part of Microsoft Defender that lets only programs it knows write into Documents, Pictures, the desktop and other folders on its list. It is off unless somebody switched it on. TerpPilot leaves it alone: say another folder, one that is not on the list, or save that one yourself. The list is in Windows Security, Virus and threat protection, Ransomware protection. If the TerpPilot folder itself lies in a guarded one, settings cannot be saved: move all of it, for example to `C:\Users\YOU\TerpPilot`, and run `install.cmd` there.

## Everything else

**How do I update it?** Say "update yourself" (from 0.5.0 on). It shows one card, gets the release, checks it, tries it beside the old one and starts again. If the new one does not come up within a few minutes, the old one comes back by itself. If you changed a file of TerpPilot that the new version changes too, yours is kept in `data/changed`. Or run `update.cmd`, which waits until you have closed TerpPilot with Quit from the icon next to the clock and then goes on by itself: that is also the way when a version needs new parts from other makers, or when your copy is a git clone with changes of your own. Settings and history stay either way.

**How do I change what it runs on?** On the settings page: it looks for what you have, tries your choice, and switches while it runs. Or run `install.cmd` again, or edit `data/setup.toml`.

**How do I get rid of it?** Run `remove.cmd`. It asks about each thing: the program, your settings and calls, the speech models, the second names in Ollama, Cua Driver, and the copies of Python and Node that background agents worked with. Python, Claude Code and Codex stay, because other programs may need them. Windows Settings, Apps lists what can be uninstalled there.

**It says that Claude cannot be reached, or that my limit is reached.** When it cannot be reached, your request waits up to ten minutes and goes on by itself. At a limit it stops and says until when, if the service told it. With a second model, for example one on your own PC, it goes on with that one instead: [how to name it](LOCAL.md#a-second-model-that-takes-over).

**Where is what I said?** In the `data` folder, as plain text. Call logs go after 30 days, and "forget the last ten minutes" works at once. [Everything about it](PRIVACY.md).

**Can I use it at work, or build on it?** The code is Apache 2.0. For the accounts you run it on, their own terms count: [SAFETY.md](SAFETY.md#your-accounts).
