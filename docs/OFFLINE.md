# On a plane, or anywhere without internet

TerpPilot can work with no connection at all, if its parts are on your PC. Find out while you still have internet, because what is missing has to be downloaded:

```powershell
.venv\Scripts\python src\doctor.py --offline
```

It looks at your setup and at what is really on the disk, and says for each part whether it works, does not, or works once you do something, with the command for it. It downloads nothing, and it asks nobody outside your PC. A model server on this PC is only asked which models it has.

## Which setup works

| | Everything on this PC | Claude or ChatGPT plans, with a local voice | With ChatGPT's live voice |
|---|---|---|---|
| Starting TerpPilot | yes | yes | yes |
| Short commands, such as "scroll down" or "volume to thirty" | yes | yes | yes |
| Anything it has to plan, questions, pages, your documents | yes | no | no |
| A call | yes | yes, for the short commands | yes, for the short commands, on this PC's own voice and ears |
| Dictation with **Ctrl+Alt+D** | yes | yes | yes |

**Everything on this PC** means a local brain at an address on this PC, no other `[thinker]`, and the local voice or none. [Run it on your own models](LOCAL.md) shows how to get there. A model on another PC at home stays at home. So does one of Ollama's `cloud` models: it stands in the same list, and runs on Ollama's servers.

TerpPilot starts without its models too, and each one joins by itself once it answers. With a local brain and Claude for hard questions, only the hard questions have to wait.

[Short commands](COMMANDS.md#at-once-without-an-ai-model) need no model. If the internet goes while TerpPilot runs, something that needs a model waits up to ten minutes for it, and is then given up. If TerpPilot was started without internet, it says at once that only short commands work: ask again once it is back. Speaking to it takes a speech model on this PC.

## Before you go

1. Set it up for this PC, with your model server running: `.\install.cmd -Brain local -Voice local`. This also downloads the speech model.
2. Do you want [a better voice](LOCAL.md#4-give-it-a-better-voice-or-other-ears) than Windows' own? Get it now. Windows' own needs nothing.
3. Files of yours that lie only in OneDrive's cloud: right-click them and choose **Always keep on this device**.
4. Run the check above until it says "Ready for the plane".
5. Try it once for real: switch Wi-Fi off, close TerpPilot, start your model server, start TerpPilot, and ask it something.

On the plane, it is quickest to start your model server first and TerpPilot after it.

You want to stay with Claude or ChatGPT? The short commands and dictation go on without internet. For the rest, name a model on this PC as your [spare](LOCAL.md#a-second-model-that-takes-over). It is surest to start TerpPilot while you still have internet, and to leave it running.

## What does not work

- **The weather.** It comes from Open-Meteo, each time you ask.
- **Websites**, and what TerpPilot does on them: web mail, Google Docs, music from Spotify or YouTube in the browser, captions of videos.
- **Looking things up.** A local model knows what it learned, and cannot search the web by itself.
- **Your other AI apps**, and background agents. They answer from their makers' servers.
- **Installing and updating programs**, and `update.cmd`. TerpPilot never looks for a new version by itself, so nothing hangs because of that.
- **Your calendar** as it is now. It knows what it read since TerpPilot was started, and says from when that is.
- **Add-ons with "web"** and servers you connected, as far as they reach out.
- **Microsoft's web voices**, if a program of yours has put them among Windows' own. They have "Online" in their name. TerpPilot does not take one by itself. If you chose one by name, choose another.

ElevenLabs or a speech server that cannot be reached is no problem: this PC hears and talks by itself meanwhile, as long as a speech model is on it.

## What the check cannot see

- **How good or quick your model is.** `src\doctor.py` without `--offline` asks it a real question.
- **What your model server does by itself.** If it only passes questions on to a service, it answers here and not on the plane. Step 5 shows that.
