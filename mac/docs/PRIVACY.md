# Privacy

TerpPilot for Mac has no account and no statistics. Its makers get nothing. You choose whether to use a speech server, a model on another computer or other services.

Ask it any time: **"What leaves this Mac?"** and **"What do you have on me?"**

## What leaves the Mac, and to whom

| What | When | To |
|---|---|---|
| Your voice | Apple transcribes it on your Mac by default. If you turn on a speech server, it receives speech during calls. Listening for “Hey Terp” and for answers to approval prompts always runs on this Mac. | the speech server you chose, if enabled |
| Text of spoken replies, reminders and anything you ask Terp to read aloud, including text from windows | when you enable a reply server, even if you use Apple for transcription and planning. Reading a helper's answer aloud can send its text even with **Answer out loud** off. Your Mac speaks approval prompts, their results, private readings omitted from history and Mac voice previews locally. | the reply server you chose under Spoken replies |
| What you ask, the last eight lines of the talk, the text of the window in front, the titles of your other windows, what you had it remember, timers, alarms, and the names of your routines, lists, snippets and layouts | with every request that is more than a short command | the brain you chose |
| What a step found: the clipboard, a passage of a document, your calendar, words in a picture, what a command printed | only when that brain asked for the step, to answer you | the brain you chose |
| Pictures of windows | when a request needs one, and only if you switched them on | the brain you chose, if it can see |
| The task of a helper, and the window if you say "this" | when you give a helper a task | the brain you chose, or the assistant you named. With Claude, ChatGPT and Gemini it can search the web |
| The name of a town, then its place on the map | when you ask for the weather | Open-Meteo.com |
| Names of programs | when you ask to install, update or look for updates | Homebrew, by its own program. It may also reach the makers' download pages |
| Nothing about you, only the question | when you ask for a new version of TerpPilot | api.github.com |
| Nothing about you, only the question | when you ask whether macOS has updates | Apple |
| Nothing about you, only the question | when you ask whether the internet works | captive.apple.com, and 1.1.1.1 if that does not answer |
| What you search for | when you ask for a search | the site, in your browser |

**The brain you chose** is: nobody with Apple's model, OpenAI with ChatGPT, Anthropic with Claude Code or a Claude key, Google with Gemini, or the server whose address you typed. What they keep is up to them and to your settings there.

- A model of your own without a key gets the window's text as soon as the microphone opens, so that it can answer sooner.
- Antigravity (Gemini) writes its conversations to your disk. TerpPilot deletes the ones it opened when they are over.
- The speech recognition may download a language from Apple once.
- While the switch for other programs is on, a program you let in can read your windows through TerpPilot. What it does with that is its own business.

## What is not written down

When it reads you the clipboard, a snippet, a document, a picture, a list, a note, Reminders, your calendar or your own draft, you see and hear the answer. The history and the talk that goes along with your next request keep only a line such as "Looked at the clipboard". The words you said are kept as you said them.

An answer about the window in front does go into the history. So do the first words of what it typed for you.

## What is kept on the Mac

Plain files in `~/Library/Application Support/TerpPilot`. Only your user can open that folder. They are not encrypted by TerpPilot; FileVault does that.

| File | What is in it | "Delete everything you have on me" |
|---|---|---|
| `history.json` | the last 500 requests, the answers, the steps, the app in front | deletes it |
| `helpers.json` | the last 40 tasks of helpers and their answers. Never the window | deletes it |
| `memory.json` | what you had it remember | deletes it |
| `lists.json`, `pins.json` | your lists, and notes that wait for a name | deletes it |
| `snippets.json` | your snippets, as plain text | deletes it |
| `timers.json`, `agenda.json` | timers, alarms, reminders, planned requests | deletes it |
| `routines.json`, `layouts.json` | routines, window layouts | deletes it |
| `weather.json` | your town | deletes it |
| `calendar.json` | whether it warns you before meetings, and which ones it told you about | deletes it |
| `shortcuts.json` | which shortcuts run without a question, and the last one | deletes it |
| `music.json`, `download.json`, `space-open.json`, `space-moves.json` | a playlist it made, the download it waits for, folders it may look in, where sorted downloads were | deletes it |
| `agents.txt` | what other programs asked for. Not what was on the screen | deletes it |
| `NAME.unreadable.json` | a damaged copy of one of these | deletes it |
| `settings.json`, `private.json` | the settings, and the apps and sites to stay out of | stays |
| `antigravity/` | rules for Gemini, and the numbers of conversations still to be deleted | stays |
| the Keychain | your keys | stays |

What was selected in Finder, your calendar, Notes and Reminders are Apple's, and are not touched.

## Making it forget

| Say | What happens |
|---|---|
| "What do you have on me?" | It counts what it keeps |
| "Forget what I just said" | The last request goes out of the history |
| "Forget the last ten minutes", "forget everything from today" | The requests from then go, and helpers begun since then |
| "Delete everything you have on me" | It names what goes and what stays, and asks. There is no way back, and nothing goes to the Trash |

After each of these the brain also starts with an empty talk. Notes, lists and timers have no part in the first three: say "delete my shopping list" for those. The request to forget is itself written into the history.
What already went to a brain cannot be called back from here.
