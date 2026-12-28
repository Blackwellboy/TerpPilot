# Privacy

TerpPilot for Mac has no account and no statistics. Its makers get nothing. You choose whether to use a speech server, a model on another computer or other services.

Ask **“What leaves this Mac?”** for a summary of your planner and speech settings. Check the table below for live voice, helpers and connected tools. **“What do you have on me?”** counts selected kinds of saved data.

## What leaves the Mac, and to whom

| What | When | To |
|---|---|---|
| Your voice | Apple transcribes on this Mac by default. A custom recognition server can receive call audio. Listening for “Hey Terp” and spoken approval answers stays on this Mac. | the recognition server you chose, if enabled |
| Live call audio and, when spoken replies are on, reply text that can include words from your windows | When a **ChatGPT live** mic call connects, even with spoken replies off. The Talk shortcut uses Apple recognition. Approving an action during a live call requires a click. Testing the connection opens a brief session with the mic off. | OpenAI through ChatGPT for Mac |
| Text of spoken replies, reminders and anything you ask Terp to read aloud, including text from windows | when you enable a reply server, even if you use Apple for transcription and planning. Reading a helper's answer aloud can send its text even with **Answer out loud** off. Your Mac speaks approval prompts, their results, private readings omitted from history and Mac voice previews locally. | the reply server you choose, including Grok if you select **Grok replies** and supply its separate key |
| What you ask, the last eight lines of the talk, the text of the window in front, the titles of your other windows, what you had it remember, timers, alarms, and the names of your routines, lists, snippets and layouts | with every request that is more than a short command | the brain you chose |
| What a step found: the clipboard, a passage of a document, your calendar, words in a picture, what a command printed | only when that brain asked for the step, to answer you | the brain you chose |
| Pictures of windows | when a request needs one, and only if you switched them on | the brain you chose, if it can see |
| Your task and any attached window text | When you ask a helper. Attaching window text disables web search. Comparing replies shares excerpts from other answers with the first named helper that answered. | the selected planner or the assistants you named |
| MCP tool and parameter names, the arguments you approve and the tool result | Enabling tools can expose their names and parameter names to the planner before a call. Each call requires a click. | the selected server receives the displayed arguments and the planner can receive the result |
| Local skills | After a separate click to share up to three matching names or one guide and its instructions | the displayed planner |
| The name of a town, then its place on the map | when you ask for the weather | Open-Meteo.com |
| Names of programs | when you ask to install, update or look for updates | Homebrew, by its own program. It may also reach the makers' download pages |
| Nothing about you, only the question | when you ask for a new version of TerpPilot | api.github.com |
| Nothing about you, only the question | when you ask whether macOS has updates | Apple |
| Nothing about you, only the question | when you ask whether the internet works | captive.apple.com, and 1.1.1.1 if that does not answer |
| What you search for | when you ask for a search | the site, in your browser |

**The brain you chose** is: nobody with Apple's model, OpenAI with ChatGPT, Anthropic with Claude Code or a Claude key, Google with Gemini, or the server whose address you typed. What they keep is up to them and to your settings there.

- A server on this Mac or your local network without a key can receive the front window's text and selection as soon as listening starts, even before you finish a request.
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
| `helpers.json` | the last 40 tasks and answers. Tasks, follow-up notes and answers can quote the window. The separate window snapshot stays in memory | deletes it |
| `mcp.json` | local tool server configuration | deletes it |
| `pending-creates.json` | local tags for the site and page, resource type, an ID and a key to compute the tags. No form text or approval | deletes it, including the warning against trying an unconfirmed Create again |
| `Skills/` | local skill guides | stays |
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
| `settings.json`, `private.json` | settings including custom dictation words and replacements, and apps and sites to stay out of | stays |
| `antigravity/` | rules for Gemini, and the numbers of conversations still to be deleted | stays |
| the Keychain | your keys | stays |

What was selected in Finder, your calendar, Notes and Reminders are Apple's, and are not touched.

## Making it forget

| Say | What happens |
|---|---|
| "What do you have on me?" | Counts selected kinds of saved data. This leaves the conversation intact. |
| "Forget what I just said" | Removes the last request and any helper task it started or restarted, including earlier answers to that task. Older history without a task link still uses a time window that starts two seconds before the request and can include unrelated helpers. |
| "Forget the last ten minutes", "forget everything from today" | Removes requests and helper tasks from that time period. |
| "Delete everything you have on me" | Asks before deleting the files marked above. Nothing goes to the Trash. Before trying an earlier Create again, check the site for its result. Deleting the warning does not cancel the original request. |

If you say a **Forget** command directly, Terp acts immediately. If the planner proposes it, Terp asks first. Forgetting part of your history leaves saved notes, lists and timers alone.

When Terp removes helper tasks, it stops any that are still running. Forgetting or deleting clears the previous conversation. The deletion request itself appears in history. Terp can recreate files such as an empty helper list.

What already went to a brain cannot be called back from here.
