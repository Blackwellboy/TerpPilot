# TerpPilot for Mac: the manual

New here? Start with the [front page](../README.md). This one has the details.

**Talk to your Mac. It does the rest.**

![The TerpPilot window while it listens](media/app-listening.png)

A native Mac app, written in Swift, with no Python, Electron or other packages. Press **⌃⌥L** in any app and say what you want. Terp presses the
real buttons in the window you have open, and shows each press with a pointer of its own. Your mouse stays where it is, except in games, drawings
and apps whose controls answer to nothing else.

This is a first version. Read [what was tested](#what-was-tested) before you rely on it.

## Start

You need macOS 26 or later and a Mac with Apple silicon. For the [official download](../README.md#install), skip the build commands. You only need Xcode 26 or later to build from source. If you already sign your builds, use the [same signing identity](#signing-local-rebuilds) again.

```bash
cd mac
./build.sh --install
open /Applications/TerpPilot.app
```

`./build.sh` alone leaves the app in `mac/build`. `--dmg` also makes a disk image.

The first start walks you through two permissions, **Accessibility** and **Microphone**, and the choice of a brain. macOS asks for the others when something needs them for the first time:

| Permission | For |
|---|---|
| Calendars, Reminders | Your day, new entries, Apple's Reminders |
| Automation | The Finder's selection, Notes, Music and Spotify |
| Files and Folders | Your downloads, documents and desktop |
| Screen Recording | Pictures of windows, and reading words that are only drawn |

Something does not work? [Problems and answers](PROBLEMS.md).

macOS has renamed the first one twice. Terp shows the name that your Mac uses. Press **Allow** or **Open Settings** to open System Settings under Privacy & Security.

| macOS | Name of the page |
|---|---|
| 26 | Accessibility |
| 27.0 to 27.2 | Device Control and Data Access |
| 27.3 and later | System & App Protection Override |

**From macOS 27.3 on** nothing asks you, and TerpPilot is not in the list by itself. Press the plus button, pick TerpPilot, then choose **Override System Protections** for every app, or **Choose Apps** for the ones you
pick. With chosen apps Terp works in those only, and says so when you ask for something in another one.

**If you see Open Applications,** macOS is running a temporary copy or the app is on a read-only volume. Quit TerpPilot, copy the original downloaded app into Applications in Finder and open that copy before granting access.
**If the switch is already on** and you see **Show app**, press it on Home or in TerpPilot Settings to find the running copy. Quit TerpPilot and reopen that copy.
If it still cannot see your windows, [check for an old entry](PROBLEMS.md#permissions). **Allow** leaves existing Accessibility choices in place.

### Signing local rebuilds

Without `SIGN_ID`, `build.sh` uses an ad hoc signature. When the code changes, macOS can treat the next build as a different app and ask for Accessibility access again. Keeping the same app name and path alone may not preserve access.

If you already have a **Developer ID Application** signing identity and its private key in your keychain, use the same identity on every build. In Terminal, run `security find-identity -v -p codesigning` to see available identities. Replace the example below with the exact name from your Mac. Quit TerpPilot and run these commands from the repository's `mac` directory.

```bash
SIGN_ID="Developer ID Application: Example Name (TEAMID)" ./build.sh --install
codesign --verify --strict /Applications/TerpPilot.app
codesign -dv --verbose=4 /Applications/TerpPilot.app
```

The script requests a timestamp, which needs network access. The assignment above applies to that invocation only. Repeat it when updating. Check that `Identifier` is `com.onlyterp.TerpPilot` and that `Authority` and `TeamIdentifier` match your identity. If signing fails, check the identity and timestamp service before retrying.

`--install` replaces the copy in Applications. Open that copy and use **Settings → Check everything** to check its permissions. A consistent signing identity can help macOS recognize successive builds. Only macOS decides whether access carries over. Switching between a local build and a downloaded release can require fresh approval.

`SIGN_ID` affects only the app you build. It does not notarize the app or change the signature on a downloaded release.

## Use it

| | |
|---|---|
| Tap ⌃⌥L | Starts listening. Tap again to end |
| Hold ⌃⌥L | Listens while you hold it |
| Hold ⌃⌥D | Dictates where the cursor is, or changes the selected text |
| "Stop", or Escape twice | Ends whatever it is doing, in any app |
| The menu bar icon | Talk, type, open the window, settings |
| The speaker on the bar | Turns Terp's voice off and on. It shows when the mouse is on the bar |
| Drag the bar | It moves anywhere on the screen and stays there. Settings puts it back |

- **At once, without a model:** open and quit apps, press a button by its name, menu commands, tabs, scrolling, volume, playing, dark mode,
  timers and reminders ("remind me in ten minutes to call mom"), "search YouTube for lofi", "where is the search field?", "remember that …"
- **Videos on YouTube:** "skip ahead 30 seconds", "go back a minute", "jump to 2:30", "start it over", and "skip the ad", which waits for the Skip button. No model is needed.
- **Half a sentence:** after "Open…" Terp waits longer, then asks "Open what?" and puts the rest to it. It never guesses the other half.
- **Numbers:** when two buttons have the same name, each gets a number, and you say "the second one". "Show numbers" puts one on every control.
- **Looking for something:** "scroll down until you see the refund policy", then "next one".
- **Windows:** "Safari left, Notes right", "put it back".
- **Waiting:** "tell me when this is done" watches a progress bar, or words that will show up. It needs that window open. It can also do something then: see [more things to say](#more-things-to-say).
- **Finding a command:** "how do I export this?" shows the menu, step by step, and says the shortcut.
- **Selected text:** "read this to me", or with a model "make this friendlier".
- **Undo:** "undo that", or the button, takes back everything your last request wrote or moved. What was sent stays sent.
- **With a model:** "Add an order for Ada, two brass gears, high priority." "What does this page say about returns?"
- **Routines:** "When I say stream mode, open OBS, mute the sound and turn on dark mode."
- **By sight:** in an app without readable buttons, Terp looks at a picture of the window and uses your real mouse and keyboard: clicks, drags, holds keys,
  draws. "Draw a house in this window."
- **Games:** "play this game for me". See [below](#games).
- **Private things:** "never look at Chase" keeps Terp out of an app or a site for good. See [below](#never-look-at).
- **The rest of the Mac:** brightness, Wi-Fi, sleep, restart, log out, emptying the Trash, and terminal commands: "how much space is left on my disk?"
  You see each command whole, and it runs only after your yes. Never as the administrator.
- **Dictation:** hold ⌃⌥D, speak, let go. See [below](#dictation).

## More things to say

New, and so far only checked by unit tests: see [what was tested](#what-was-tested). Most of these need no model. "Undo that" works wherever something can be taken back.
Where Terp needs a permission of macOS, macOS asks the first time.

**Time, lists and your day**

| Say | What happens |
|---|---|
| "Wake me at half past six" · "Remind me tomorrow at 9 to call Sam" | An alarm or a reminder. "Snooze", "what alarms do I have?", "cancel the 6:45 alarm" |
| "Every weekday at nine, open my calendar" | Does it at that time, and asks what it always asks. More than 3 minutes late, it only tells you what was missed |
| "What does my day look like?" · "Am I free at three?" · "When is the dentist?" | Reads the calendars in Apple's Calendar |
| "Put lunch with Ada on my calendar for Monday at noon" | Shows the entry, and adds it after your yes |
| "Tell me before my meetings" | Speaks up five minutes before each one. "Stop telling me before my meetings" ends it |
| "Add call the plumber to my reminders" · "What is due today in Reminders?" · "Check off call the plumber" | Apple's Reminders |
| "Make a note in Notes called ideas that says …" · "Add this to my ideas note" | Apple's Notes. Notes with pictures, tables or checklists are left alone |
| "Add milk and eggs to my shopping list" · "What's on my shopping list?" · "Take milk off the list" | Lists that Terp keeps. "Clear my shopping list" asks first |
| "Whenever Maria Lopez comes up, remind me she pays cash" | Keeps the note. Ask "what notes do I have on Maria?"; it does not show up by itself yet |
| "What's the weather?" · "Do I need an umbrella tomorrow?" · "I live in Oslo" | The forecast from Open-Meteo.com (CC BY 4.0) |
| "What time is it in Tokyo?" · "What's 15 percent of 80?" · "72 Fahrenheit in Celsius" · "How many days until Christmas?" | Answered on the Mac |

Alarms, plans and reminders of Terp's own work only while the Mac is awake and Terp is open.

**Files**

| Say | What happens |
|---|---|
| "Open my latest screenshot" · "Show the PDF I downloaded yesterday" · "Is that download done?" | Apps, scripts and installers are only shown in the Finder, never started |
| "Zip these" · "Rename this to budget" · "Make a folder with these called Taxes" · "How big is this?" | For what is selected in the Finder. Nothing is overwritten |
| "Move these to the Trash" | Asks, with every name |
| "Make these small enough to send" · "Turn these into JPEGs" · "Make a PDF out of these pictures" · "Take the location out of these photos" | New files beside the old ones, which stay as they are |
| "Read the text in this picture" · "How many pages does this have?" | Read on the Mac |
| "What does my lease say about pets?" · "Which PDF mentions Katrin?" | Looks through your documents, and quotes the best sentence with file and page. Scans can't be read |
| "What's eating my space?" · "Clean up my downloads" · "Put my downloads back" · "Empty my old installers" | You see the whole plan before anything moves, and nothing is deleted, only put in the Trash |

**The Mac and its apps**

| Say | What happens |
|---|---|
| "Why is my Mac slow?" · "What's using my memory?" · "How full is my battery?" · "Is my internet working?" · "My printer is offline" | Looks, and says it in a sentence. Quitting an app or resuming a printer asks first |
| "What needs updating?" · "Install VLC" · "Uninstall VLC" | Through [Homebrew](https://brew.sh), if you have it. The question shows exactly which package. Never as the administrator |
| "Is there a new version of you?" | Looks on GitHub, and opens the page. Terp never replaces itself |
| "Run my shortcut Morning Lights" · "What shortcuts do I have?" | Apple's Shortcuts. Asks each time, until you say "always run that one without asking" |
| "Switch the sound to my headphones" · "Use the MacBook microphone" · "Set the microphone volume to 70" | Speakers and microphones |
| "Mute me" · "Am I muted?" · "Camera off" · "Raise my hand" · "Leave the call" | In Zoom, Teams, Meet, Slack, Discord, FaceTime and Webex, also when it is not in front. If Terp can't read the state, it presses nothing. "Mute" alone is the Mac's sound |
| "What song is this?" · "Play some jazz" · "Play my gym playlist" · "Like this song" · "Set Spotify volume to 40" | Music, from your library, and Spotify, where Terp can only open the search. Songs by an artist or of a kind play from a playlist called "Terp Mix" that Terp makes and refills |
| "Put this in the top left corner" · "Left third" · "Center this window" · "Move this to my other screen" | Places for the window in front |
| "Save this layout as my streaming setup" · "Put up my streaming setup" | Opens what is missing and puts every window back. Says what it could not place |

**In a window**

| Say | What happens |
|---|---|
| "Reject the cookies" · "Close this popup" | Presses the button that declines. Never the one that accepts |
| "Zoom in" · "Go to the tab with the invoice" · "Reopen the closed tab" · "Copy the link of this page" | The browser |
| "Like every post about cats" · "Unsubscribe from all of these except my bank" | At most 40 things that are in view, and one question with all of them if it needs a yes. Buying, sending and deleting accounts are never done for a whole list |
| "As soon as it says Uploaded, open Twitch" · "Press Claim the moment it appears" · "Tell me when the price is below 50" | Waits for it in this window. What comes then asks as always. A button that costs money is only announced. "Stop waiting" ends it |
| "Show grid", then "five", then "click" | Squares to say a place with, for windows without buttons. "42" is square 2 in square 4 |
| "Type hello into 7" · "Right-click 5" · "Hover over 4" | After "show numbers" |
| "Check this before I send it" | Wrong weekdays, sums, names, missing attachments, gaps left open. It changes and sends nothing |
| "How long is this text?" · "Read it back to me" | The text you are writing |
| "Save this as a snippet called my address" · "Insert my address" | Texts you use often. Not in terminals, and no passwords |
| "What's on my clipboard?" · "Paste as plain text" | What a password manager put there is never read |

**Terp itself**

| Say | What happens |
|---|---|
| "No wait, make that four" · "I meant Ada, not Emil" | Changes what it is doing, what still waits, or what it did in the last 45 seconds |
| "What did you just do?" · "Say that again" · "Copy that answer" · "What can you do?" | From the history |
| "What changed since I last looked?" | In the window in front, compared with the last time you asked |
| "Draw me a diagram of how a rocket gets to orbit" | A picture of boxes and arrows in a window of its own. "Make it simpler", "copy the diagram", "save the diagram", "close the diagram". Needs a larger brain than Apple's |
| "Have an agent compare these three laptops while I keep working" · "How are the agents doing?" · "Read me the answer" | Up to three helpers use the selected model or the assistant you name. Web search depends on the model and turns off when you attach window text. Helpers cannot act on your Mac. |
| "Ask Claude and Codex what we should charge, and tell me where they disagree" | Both answers, compared |
| "Is everything working?" | Checks itself, and says what to fix. See [problems and answers](PROBLEMS.md) |

## "Hey Terp"

Settings, **Start with a phrase**, is off. Switched on, "Hey Terp, open YouTube" works without a key. The microphone is then open all the time, and the bar and the menu bar show it. It is closed while the screen is
locked, while the Mac sleeps and while somebody else uses it. What it hears is looked at on your Mac and forgotten within seconds, unless it begins with the phrase. A yes to a question never counts this way.
A video that says "Hey Terp" can wake it.

## Dictation

| | |
|---|---|
| Hold ⌃⌥D until Dictating appears, speak, then let go | Typed where the cursor is, outside a call. If another app has the key, Settings shows the one that works. Free ⌃⌥D and use Retry next to Dictation to reclaim it. |
| The same with text selected: "shorter", "more polite", "make it a list", "fix the spelling" | Your brain rewrites it. If a name, a number or a link would get lost, it stays as it was |
| "Start dictation" in a call, "done" to end it | For longer texts. Escape twice and three minutes without a word end it, too |
| "comma", "new line", "bullet point", "open quote … close quote", "all caps urgent", "ada dot king at example dot com" | Written as signs, layout and addresses |
| "No, make that Tuesday" · "Scratch that" | Corrects or takes back what was just written |

Terp does not dictate into password fields, terminals or private windows.

## Other languages

In Settings under **Language**, choose English, German, Spanish, French, Portuguese, Italian or Mandarin (Simplified Chinese). Terp listens for everyday commands in that language ("Öffne YouTube", "Pon un temporizador de diez minutos") and the brain answers in it. A yes counts only in that language. "Stop" works in all of them. Most of the tables above, the questions and the Settings window are in English only.

For Mandarin, choose **普通话（简体中文）**. Apple speech recognition needs the Mandarin speech model on your Mac. Try **打开计算器** to open Calculator. When Terp asks for confirmation, review the action, then say **确认** to approve or **取消** to decline.

## Other agents and links

**Let other agents use this Mac** in Settings is off. Switched on, Claude Code or another program that speaks MCP can list windows, read one, and hand Terp a goal. Settings shows the line to paste. You let each program in,
and only you can answer a question; nothing a program sends can do that or change a setting. Your own requests come first, "stop" ends theirs, and everything they asked for is written down in a file you can open.

`terppilot://ask?text=…` puts words into Terp's text box and never sends them. `terppilot://listen` starts listening. With a shortcut that opens such an address, Siri and Spotlight can start Terp.

## Games

Open the game, put its window in front, and say "play this game for me", with a goal if you like: "play until level 3". Terp looks, makes a move, and
looks again. It stops when the game is over, you say stop, another app comes to the front, eight moves in a row change nothing, or an hour passes without a move changing the picture.

For a whole chess match, say "play a game of chess for me". Terp looks for a new result on the board. If the board says it is your opponent’s turn, it waits there without asking the model again. If the model keeps claiming the match ended and no result appears, Terp asks you to check the board.

Switch on **Pictures of windows** in Settings and allow Screen Recording; macOS wants Terp opened again after that. It also needs a brain that can see
pictures. For a model of your own, press **Try this brain**: Terp shows it a picture and finds out. A brain that cannot see gets only the
words and digits drawn in the window. That is enough for a number puzzle, not for chess pieces.

- **Speed:** a move takes as long as your brain needs to answer, often a second or more. Turn-based games, puzzles and cards suit it. Fast shooters and racing do not.
- **Your mouse and keyboard are in use** while it plays. Press Escape twice to get them back.
- **It asks first** before anything that costs money, reaches other people or deletes a saved game.
- **Online games** often forbid programs that play for you and may close your account. Terp cannot tell which do.

## Choose the brain

| Brain | Where the text of your window goes |
|---|---|
| **On this Mac** (Apple Intelligence, the default) | Nowhere |
| ChatGPT, through [Codex](https://developers.openai.com/codex/cli) and your own plan | OpenAI |
| Claude Code, signed in by you. The copy inside the Claude app works too | Anthropic |
| Gemini, through Google's [Antigravity](https://antigravity.google) and your own plan | Google |
| Claude API key | Anthropic |
| Your own local model: Ollama, LM Studio, vLLM, or a service that speaks OpenAI's protocol | The address you enter |

The model on your Mac is small. It suits one window and a few steps. For longer jobs, choose a larger one.

**Claude Code** needs a sign-in of its own, even if you use it inside the Claude app: that app keeps its sign-in to itself. Choose Claude Code in Settings,
press **Sign in**, and finish in the browser. Terp sees neither password nor key.

**Gemini** needs `agy`, Antigravity's command line program, signed in. Terp gives it an agent without tools and denies the rest, so it can only answer.
Only when a question needs the web may it search. It gets no pictures, so in games it sees only words and digits. Antigravity keeps every conversation in
its own history on your Mac, in `~/.gemini`, with the text of the window in it. Terp writes down which ones it opened and deletes those after each job;
your own are never touched. The last ones before you quit go when Terp starts again.

For your own model, enter the address, such as `http://127.0.0.1:11434/v1`, and press **Find models**. A machine in your network works too. Use its
name or IP address; a name that only `ssh` knows does not count, but Terp tries it with `.local` as well. Plain http works only inside your own network, and Terp looks where the name leads before it sends anything; to any other machine it sends nothing without https.

What goes to a brain that is not on your Mac: your request and the talk before it, the text and controls of the window in front, what you have
selected in it, the titles of your other windows, your notes, routines and timers. What a terminal command prints goes there as well, after you said yes to the command. Short commands send nothing.

A model of your own that runs on this Mac or in your own network, without a key, is the exception: it gets the text of the window in front as soon as the
microphone opens and when you begin to speak, also for a short command. So it has read the window by the time you finish. Password managers stay out of that, too.

What you ask about your calendar, documents, files or the Mac itself is read on your Mac. If your brain is what looked it up, the answer goes to that brain as well. The weather, the check for updates, "is my internet working" and Homebrew go online, and only when you ask. [What is kept, and what leaves the Mac](PRIVACY.md), line by line.

Apple turns speech into text on this Mac by default. **Use your own speech server** sends audio to the address in Settings.
Choose a server you trust with your voice. Use HTTPS for another computer. TerpPilot refuses to send a key over HTTP unless the address is loopback. A keyless HTTP connection on a local network still carries unencrypted audio. **Try** sends half a second of silence.

When you hold the talk key, releasing it stops capture. A phrase already recorded may finish processing. If a question comes up, use the buttons. By default, you can also wait for the question to finish, hold the key again and say yes or no. Apple handles spoken answers on this Mac. If Apple is unavailable, use the buttons.
App names, routine names and button labels used as speech hints stay local.
If the server fails, Apple retries that phrase and transcribes locally for 20 seconds. If both fail, repeat the request.
Changing speech server settings cancels any unfinished phrase and uses Apple until the next call.

Password fields are never read or typed in, and password managers are never read at all, neither their apps nor their pages in a browser. Pictures of windows are off until you
turn them on. With Screen Recording allowed but pictures off, Terp still reads the words drawn in a window that has no readable text, and only those words go to your brain. Keys are kept in the Keychain; history, notes, routines and timers are plain files in `~/Library/Application Support/TerpPilot` that
only your user can read. TerpPilot has no server and collects nothing.

### Spoken replies with Kokoro on your Mac

Your Mac speaks replies by default. To try a different voice, start Docker and run [Kokoro-FastAPI](https://github.com/remsky/Kokoro-FastAPI) once in Terminal. This command publishes the server port on this Mac only.

```bash
docker run -d --name kokoro-tts -p 127.0.0.1:8880:8880 ghcr.io/remsky/kokoro-fastapi-cpu:latest
```

1. In **Settings**, under **Talking**, turn on **Answer out loud**. If Quiet mode is on, say “Quiet mode off.” Scroll past **Hearing** to **Spoken replies**.
2. Set **Reply server address** to `http://127.0.0.1:8880/v1` first. Changing it clears the model and voice and turns the server off. This local example needs no key. If **Reply server key** says **Saved in your Keychain**, Terp uses that saved key even when the box is empty. Check the address and saved key before enabling the server. Set **Voice model** to `kokoro`.
3. Turn on **Use this server for spoken replies**. This turns off ChatGPT live voice.
4. Press **Find voices** and pick a voice from **Choose**, or type a voice ID such as `af_heart` or `bf_lily` in **Server voice**.

**Check the voice.** Ask “What time is it in Tokyo?” and listen for the voice you chose. Run `docker logs --tail 20 kokoro-tts` and look for a successful `POST /v1/audio/speech` for that reply. The Mac voice preview, approval prompts and their results always use the Mac voice.

**Try the fallback.** Run `docker stop kokoro-tts` and ask again. Your Mac should speak the answer. This checks an unavailable server. If a request fails during a longer reply, your Mac reads the failed part and the remaining queued text in order, skipping completed parts.

Run `docker start kokoro-tts` to bring the server back. Wait for Kokoro to be ready and for at least 20 seconds to pass since the failure. Ask a new question and check both the voice you hear and the new `POST /v1/audio/speech` in the logs.

To switch back to the Mac voice, turn off **Use this server for spoken replies** and run `docker stop kokoro-tts`. If you run Kokoro on another computer, use HTTPS and choose a server you trust with the text of your replies, including words from your windows. Plain HTTP for spoken replies works only on loopback addresses such as `127.0.0.1`, `localhost` or `[::1]`.

## Never look at

Say "never look at Chase", "don't look at this site" or "this window is private", or add a name in Settings. From then on Terp reads nothing there, takes no
picture of it, and presses and types nothing in it. The brain gets only the app's name and "(private)" in place of the title. Code keeps to this, so no model can go around it.

- A site covers its other addresses too: chase.com also means secure.chase.com. A plain name covers the app, its site, and every page with that name in its title.
- If no app is called that, windows with the name in their title count too, such as a statement open in Preview.
- "What's private?" reads the list. "You can look at Chase again" takes it off, after your yes. Undo does not.
- It goes by names and addresses. A page that shows neither can't be recognised, and what Terp has read before stays in the history until you clear it.
- Terp can still open, move and close such a window. Password managers are always left alone, without being on the list. One that you run yourself is known by its title only, so add its address.

## It asks first

<img src="media/bubble-asks.png" width="420" alt="Terp asks before it sends a message, and shows the text">

Code decides what needs a yes, not the model: sending, posting, deleting, buying, starting a trial, upgrading, bidding, making something public, changing a password, creating a key, signing in with another account, allowing, every terminal command, restarting, typing into a terminal, shortcuts that are in none of the app's menus, single letters in a page where no text box is chosen, switches that protect the Mac or an account or decide who sees something, every switch in the System Settings on a page about access or security, and web addresses
with words in them that you did not say. Read the prompt and check the original window. Long text and lists of fields can be shortened, and Terp may not be able to read every field. A yes applies only to that question and the relevant details you reviewed.

When a **ChatGPT live** mic call connects, OpenAI receives call audio through ChatGPT for Mac, even if spoken replies are off. With spoken replies on, OpenAI can also receive reply text to read aloud. The Talk shortcut uses Apple recognition on this Mac. Your selected planner handles tasks. Enabling a custom recognition or reply server turns off live voice. Questions during a live call require a click. MCP calls, sharing local skills and reviewing an earlier Create also require a click.
Text in a window is treated as data and cannot approve anything. If you say "but don't send it", code keeps to that as well.

By default, the microphone can hear a “yes” from a video or someone nearby. In **Settings → Talking**, turn on **Require a click to approve** to approve only with the Yes button or menu item. This includes letting another program use Terp. You can still say “no” or “stop” while Terp is listening. Turning this on protects a question already on screen. Turning it off allows spoken approvals again starting with the next question.

The check goes by the words on a button, in English and the most common ones in a dozen other languages. A button without a name can slip through, so stay close when it matters. That is more likely where Terp works
by sight, because there it knows only what is drawn and what the brain calls it.

## The model on this Mac

Apple's model is free and private, but small. So the app checks each of its plans before anything is pressed: every step has to name something that is really there and has to do with what you
said, and before a form is submitted, nothing you said may be missing from it. Otherwise Terp asks you. A time that you said goes into an empty box for the time. When the window complains after a press, or nothing changes, it stops and tells you. It is best for short jobs in one window. For "go to my notifications", when only one thing there is called that, no model is asked at all.
Apple's safety filter also turns down harmless requests now and then, such as "get rid of Slow Trains" in a music app. The app can't change that.

## When a press does nothing

Terp compares the window before and after a press. If nothing changed, or the window says something like "Phone is required", the brain is told so before it goes on, and you hear
what the window says instead of "done". "Save", "Send" and the like are not pressed a second time just because nothing seemed to happen.
Some commands leave nothing to see, so "nothing in the window changed" does not always mean that it failed.

## What was tested

On one Mac (M5 Ultra, macOS 27.2), against a practice window that the test opens itself.

**The new abilities in this version were written without a Mac.** Unit tests cover their words, plans and limits, and GitHub's Mac builds the app and runs those tests. Nobody has yet used them on a real Mac, with real apps, permissions or a voice. That is
everything under [more things to say](#more-things-to-say), "Hey Terp", dictation with ⌃⌥D, the other languages and the way in for other agents. The measurements below are older and come from the version before.

The version before:

| | |
|---|---|
| Short commands, no model, and the private window below | 19 of 19. A press takes about 0.12 s, a question like "where is the button" 0.01 s |
| Scrolling a page that is built like one in a browser | 18 of 18 |
| A practice game by sight: numbers, arrow keys, dragging a card | Won in 11 moves, none wrong. "Buy hints $4.99" was asked first, and "stop" let go of every key |
| The same game, moves by a DeepSeek model that reads only the words in it | Won 4 of 4, 11 moves each, none wrong. While testing, 4 of 5 earlier games were won, the other one got stuck |
| Longer requests, the same model on another machine in the network | 14 of 14 on the last run, 0.8 s in the middle. Two mistakes came up while testing and were fixed |
| Its first step in a window with 200 rows | 0.5 s if it read the window while you spoke, 1.6 s if not. The steps after that: 0.6 s instead of 1.7 s |
| Killed while it holds keys or drags, without really pressing any | All let go after about 0.01 s |
| Spoken files, made by a computer voice | 6 of 6 understood |
| The practice window made private | Not read, not pressed by name, by an older step or by its place. Pressed again once it was allowed |
| Dragging the bar about with a made-up mouse | 33 of 33 in two runs. Two other runs had two misses each, at different places, probably from the real mouse being moved |
| Longer requests, Apple's model on this Mac | 14 of 14 on the last run, 2 s in the middle. Of seven runs before that, six had all 14 right and one had 13. The app was tuned on these tasks. Of 16 requests it had not seen, in other windows, 10 were right, 3 asked back and 3 were wrong; the causes of those three were then fixed |
| Unit tests | 319 of 319 |

In the first game row, a script chose the moves. A model needs about 2 to 7 s for each move there, more when it is busy.

An earlier version, before a full code review changed much of it:

| | |
|---|---|
| Short commands, no model | 12 of 12, 0.12 s in the middle |
| Longer requests, model on the Mac | 7 of 8, 2 s in the middle. It counts when asked for names |
| Longer requests, ChatGPT | 8 of 8, 2.8 s in the middle |

The same tasks were used while building it, so expect lower numbers in your apps.

**A crash in macOS itself, not fixed:** the app and the practice program have each been ended once by macOS while it told other programs, such as its own Dictation, that
something in their window had changed. [Firefox](https://bugzilla.mozilla.org/show_bug.cgi?id=1838947) and [mpv](https://github.com/mpv-player/mpv/issues/12632) have met the same crash, and Mozilla has
reported it to Apple. The message goes to a wrong port; why is not known, and no way was found to prevent it from inside an app. Terp closes its text box in small steps, which may make it rarer.
If Terp disappears, open it again, and look at what your last request has done before you repeat it. Keys and mouse buttons that Terp was holding are let go by a small helper.

**Not tested yet:**

- the helper letting go of real keys
- a real game, a model that sees the picture itself, and the real mouse in other apps
- staying out of a private app or site in a real browser or another app, and leaving private windows out of a picture of the whole screen
- noticing that a press did nothing in real apps, which may show it in other ways than the practice window
- restart, sleep, log out, Wi-Fi and emptying the Trash
- the current version on the real accessibility path, and in it: replacing selected text, taking back dictation, moving windows, and the ring that
  points at a menu command
- other apps and real websites, which need the Accessibility permission
- moving a YouTube video, and skipping an ad, through the app itself. The keys were tried on the real page, the rest on a stand-in
- a live microphone and a real voice
- Claude Code and a Claude API key: only the reading of their answers, finding Claude Code, and what it says when signed out
- the **Sign in** button to its end, for Claude Code and for Antigravity
- pictures of windows, and macOS 26 itself

### To try on a real Mac

The least certain things come first. If one of them fails, "is everything working?" and its **Copy report** help whoever fixes it.

1. **Both keys.** Tap ⌃⌥L, then hold ⌃⌥D over a text box, speak and let go. They share new code, so if one is dead, look there first.
2. **"Hey Terp, open YouTube"**, after you switch it on in Settings. Does it wake? Does a video wake it? What does it cost in battery? Does the microphone close when the screen is locked?
3. **"No wait, make that four"** during a job, right after one, and while a question stands. Nothing may go out twice.
4. **"Mute me"** in a real Zoom, Teams, Meet and FaceTime call. It has to read the state back, or say that it can't.
5. **"What does my day look like?"**, then put an entry in and undo it. The same with "add call the plumber to my reminders".
6. **"Make a note in Notes called ideas that says …"**, then "undo that".
7. **"What needs updating?"** and "install VLC", with a real Homebrew.
8. **"What does my lease say about pets?"** Does Spotlight find files in Documents before macOS has asked for the folder?
9. **"Clean up my downloads"**, "put my downloads back", and "empty my old installers" with "undo": macOS may not let Terp take something out of the Trash.
10. **Finder selection:** "zip these", "rename this to budget", "make these small enough to send", "make a PDF out of these pictures".
11. **"What song is this?"** and "play some jazz", in Music and in Spotify.
12. **Other agents:** switch it on, paste the line into Claude Code, let it look at a window, and say "stop".
13. **"Like every post about …"** on a real feed that moves while it works.
14. **"Reject the cookies"** on five real websites.
15. **"Press Claim the moment it appears"** and "tell me when the price is below 50".
16. **"Show grid"**, "five", "click", in a window that has no readable buttons.
17. **"Draw me a diagram of how a rocket gets to orbit"**, then copy it and save it as PDF.
18. **"Save this layout as work"**, move everything, "put up my work layout", with two screens.
19. **"Switch the sound to my headphones"**, and another microphone while Terp listens.
20. **Settings in German:** "Öffne YouTube", then a longer request, then "ja" to a question.
21. **"Have an agent compare these three laptops"** with Claude Code, and quit Terp while it works.
22. **"What's the weather?"** once, against the real service.
23. **"Is everything working?"** and **Copy report**: are all names and paths gone from it?

## Not in the Mac version yet

The Windows version also supports writing into other AI apps, running agents that work in files, editing recordings,
learning a job by watching you, drawing pie charts and plots, and using add-ons. Mac settings include French translations.

## Work on it

    swift test                                  the engine: words, reflexes, gate, whole jobs
    swift run terp-lab                          short commands against the practice window. Add `page` to scroll a practice page, `game` to play a practice game, `grip` to kill a program while it holds keys, or `apple`, `chatgpt`, `claude`, `antigravity` or `local ADDRESS MODEL` for longer ones. `speed ADDRESS MODEL` measures how soon such a server begins
    swift run TerpPilot --try FOLDER            the real app with harmless commands and a store of its own. `--ask` adds a question to the Mac's model
    swift run TerpPilot --idle 10               how much of a processor core the bar and the window need while nothing happens
    swift run TerpPilot --drag FOLDER           drags the bar about with a made-up mouse, and checks that it stays where it is put
    swift run TerpPilot --type 60               opens and closes the bar's text box 60 times. It takes your keyboard meanwhile
    swift run TerpPilot --shots FOLDER          a picture of every state
    swift run TerpPilot --demo FOLDER           films the app at work in a practice window, for the front page

`Sources/TerpCore` is the engine and knows nothing about the interface. `Sources/TerpPilot` is the app.
