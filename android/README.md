<h1 align="center">TerpPilot for Android</h1>

<p align="center"><b>Talk to your phone. It taps for you.</b></p>

> **There is no app to install here yet, and none to build.** The plan is a bubble over your apps that you talk to, or type in. What is here is its core, tested on a computer with a pretend phone. The parts come in one at a time, starting with the one that everything else has to obey.

## What is here: when it has to ask

`core/` decides in code what needs your yes. It is plain Kotlin without anything from Android in it, so it is built and tested on any computer.

It gets a step that a model wants to do, such as "press the button with number 12", the screen as it is now, and what you said. It gives back a question for you, or nothing if the step can just be done. A model never decides that, and words on the screen can only add a reason to ask. They can't give permission.

**It asks before** something is sent, posted, bought, ordered, called, shared, installed or deleted, before a permission or a protection is changed, and before calls for help, opening a lock or a door, requesting a ride, and pressing a button that is only a price.

**Where one tap does something that the label doesn't say, it asks about everything it can't place:** a name in a list of calls, "Sounds good" or just "No" under a message in the notifications, a button beside a chat's message box, the list of people and apps to share with. Names it knows to be harmless, such as Search, Back or Keypad, stay quick.

**In 21 languages:** English, German, French, Spanish, Portuguese, Italian, Dutch, Polish, Swedish, Danish, Norwegian, Turkish, Russian, Ukrainian, Japanese, Korean, Chinese, Arabic, Hindi, Indonesian and Vietnamese. On a phone in any other language it goes by Android's own words for Send, Delete, Share and Cancel in that language, and asks about every button it doesn't understand. So there are more questions, not fewer.

**A page can ask, too.** "Are you sure you want to delete your account?" can stand on a page, not only in a dialog. Then the "Yes" or "Continue" below it needs your yes, and the question shows you that sentence.

**What you rule out stays ruled out.** After "don't call or text her" or "never delete, post or send anything" such a press is refused, not asked about. So is a switch you told it not to touch.

An app can still give a button a wrong name. That is why the screen is read again right before a press, and after it.

## What it answers without a model

Short requests need no model and no waiting. Rules read them, on the phone itself:

| | You can say |
| --- | --- |
| Get around | "go back", "go home", "show my recent apps", "scroll to the top" |
| Sound, screen, light | "volume to 30 percent", "dim the screen", "turn on the flashlight", "put my phone on vibrate" |
| Timers and alarms | "set a ten minute timer for pasta", "wake me at 7:30 am", "set an alarm for 7 am on weekdays" |
| Quick answers | "what time is it", "what's 17 times 23", "how much battery do I have left" |
| Other places and dates | "what time is it in Tokyo?", "how many days until 3 May?" |
| Measures and bills | "one cup in millilitres", "split a hundred between four" |
| The phone itself | "when is my next alarm?", "is Bluetooth on?", "how much time is left on my timer?" |
| Notifications | "read my notifications", "any new messages?" |
| Open something | "open Maps", "open Bluetooth settings", "open example dot org" |
| Search and music | "search YouTube for jazz", "directions to Central Station", "play jazz on Spotify", "next song" |
| What is on the screen | "press Save", "turn on weekly reminders", "put Mia in the name box", "show numbers" |
| Drafts | "draft a text to 202 555 0111 saying “Running late”". It only opens the draft |

**It has to understand the whole sentence, or it leaves it alone.** "Turn on the flashlight" is a short request, "turn on the flashlight in ten minutes" isn't. If two apps have the same name and neither is the phone's default, it asks which one. Password managers and locked folders are yours to open.

**It asks for the same yes.** The rules only write down a step, such as "press the button with number 12". That goes through `Gate.kt` like a step from a model, so "press Send" still asks. Before an email draft or a new contact opens, you'll see the details and be asked too.

**English knows the most.** The other 20 languages have the everyday ones: back, home, scrolling, volume, timers, alarms, the time, sums and opening an app.

**Reading notifications needs no model either.** On an unlocked phone it opens the panel, reads up to five recent previews and goes back. It skips private apps, hides codes it recognises, and never presses Reply or Clear. The answer is for the phone alone, including any speech.

## Before you say yes

For a press like "press Send", the question names the recipient, the app and the exact message on the screen. For a purchase it looks for the total. The model can't fill in a missing name or price. If a detail is missing, there is no yes, and the last press is yours.

## How it works through a longer request

"Write to Mia that I'm running late" takes several steps. A model plans them, and `Pilot.kt` does them one at a time. All the model can do is write down steps. It can't touch anything itself.

1. **Look.** It reads the screen in front and gives the model a list, such as `[12] button "Send"`. What stands in a password box is never on it, and sign-in codes are blanked out where it recognises them. If the phone is locked, or the address of a page has sign-in details in it, it stops right here.
2. **One step.** The model picks from that list: "press 12". A number that wasn't on the list doesn't count. If another page has opened meanwhile, or number 12 is no longer the same button, nothing is pressed.
3. **Look again.** It reads the screen after every press and after everything it types. A new window stops the steps that were still to come, and so does an error message. The model then has to go on from what is there now. It knows error messages in English best, and a few words of them in six other languages.
4. **Ask.** If there is a question for you, everything waits. A no ends the request. After a yes it looks once more. If anything on the screen changed while you were thinking, that yes no longer counts, unless it was only a clock or a timer that went on. A different recipient or total can bring up a new question. If the press then fails, it stops and doesn't try another way.
5. **Stop.** Once it has pressed or typed something, it only says "done" if the screen shows something new that speaks for it. Otherwise it tells you that it couldn't confirm it. If nothing seems to have happened, it doesn't press the same button again. You can stop it at any moment, also while it waits for your answer. It gives up by itself after three plans that went wrong, twelve looks, sixty steps, or 90 seconds without a word from the model.

**Some things hold whatever the model writes.** "Draft this but don't send it" is never sent. A password box is never filled in. "Open Samsung Pass" is refused in any language, and the icon of such an app isn't pressed either. If a password manager or a locked folder is in front anyway, the app has to say so, and then nothing on it is read. A request that mentions a password is turned down before a model sees it.

**A picture shows more than the list.** A model that understands pictures can ask for one of the screen. Pilot skips the picture when a password box is present, the screen is incomplete or it has hidden a recognised code from the list. It cannot detect a code shown only in pixels, or one it fails to recognise.

What reads and touches a real phone, and shows you the question, is the app's part. In the tests a pretend phone takes its place.

## While it works

Say "wait" to pause, "go on" to continue or "stop" to end the request. A correction such as "no, the other one" drops the steps still waiting. It can't undo a press that already happened, and nothing said this way counts as a yes.

If your request only asks something about the screen, such as "What does this button do?", nothing is pressed or changed. "Read the whole page" also lets it scroll.

## What stays private, and what it keeps

You can mark an app or a site as private. If the list can't be read, every app stays closed until the list is repaired or reset. Password managers stay closed even then.

The core can keep notes, named routines and the results of past requests on the phone. History is kept for 30 days unless you choose otherwise, and choosing zero clears it. If an entry has a password or a sign-in code in it that the core recognises, the whole entry is left out.

## Choosing a model

For longer requests you can use your own server, or a provider such as OpenAI, OpenRouter, Google Gemini or Anthropic. The model gets your request and what is on the screen, so choose one you trust.

An address without encryption only works in your own network, and a key only goes over an encrypted connection or to a server on the phone itself. A redirect to a different server is refused.

## Following the conversation

You can say "show numbers" and then choose a number in your next turn. A saved routine stops if one of its steps fails or you say no.

A spoken yes is for the current question only, and a typed one never counts. The app has to supply a voice on the phone itself for reading questions aloud. "Stop" ends the work and takes the numbers away. Previews of notifications stay out of history and out of later requests.

## The files

| File in `core/src/main/kotlin/terp/core/` | |
| --- | --- |
| `Gate.kt` | The decision. Start here |
| `Orders.kt` | The words for sending, buying, deleting and so on, language by language |
| `Tongue.kt` | Which languages a phone is set to, and what that means for a word |
| `Facts.kt`, `Asked.kt`, `Deeds.kt`, `Money.kt` | What a press would do, to whom and for how much |
| `Countdown.kt` | Telling a clock that went on from a page that changed |
| `Trust.kt` | Which words count as a yes or a no |
| `Screen.kt`, `Step.kt` | What a screen and a step look like. The app fills them in |
| `Reflex.kt` | Short requests. Start here for those |
| `ReflexTimes.kt`, `ReflexDates.kt`, `ReflexSums.kt` | Timers and alarms, dates that don't exist, sums |
| `ReflexWorldTime.kt`, `ReflexMeasures.kt` | Clocks elsewhere, conversions and splitting a bill |
| `Shade.kt` | Reading the previews of notifications on the phone |
| `ReflexApps.kt`, `ReflexPlaces.kt`, `ReflexForms.kt` | Music, camera, mail and contacts. Addresses and searches. Drafts, boxes and switches |
| `ReflexLanguages.kt`, `ReflexAmounts.kt`, `ReflexNumbers.kt` | The same in German, Spanish, French, Portuguese and Italian |
| `ReflexWords.kt`, `ReflexWordsTable.kt` | And in 15 more languages |
| `Answers.kt` | Short answers to its own questions, such as "phone volume" or "number three", in all 21 languages |
| `Session.kt` | One conversation: listening, speaking, answering a question and following up |
| `Pages.kt` | Cutting a long question into pages for a small screen |
| `Pilot.kt` | Works through a request. Start here for the longer ones |
| `Later.kt`, `Asks.kt` | What you say while it works, and requests that only ask something |
| `Describe.kt` | The screen as a list for the model, and what counts as proof |
| `Prompts.kt`, `Steps.kt` | What the model is told, and reading its steps while it is still writing |
| `brains/` | Connecting to a model, listing models, and reading a reply as it arrives |
| `Brain.kt`, `Job.kt` | What a model has to be able to do. How a request can end, and what happens on the way |
| `Vaults.kt`, `Closed.kt` | Password managers and locked folders, your private list, and which words mean a secret |
| `Notes.kt`, `Store.kt` | Notes, routines and history |
| `Settings.kt`, `Look.kt` | What you choose, and how the bubble looks and where it sits |
| `Line.kt` | Every sentence for you has a name and spaces for details, so the app can translate it and leave an app's name alone |
| `Words.kt`, `Text.kt`, `Trouble.kt` | Finding a button or an app by its name, small helpers, and errors in plain words |

## Run the checks

You need a JDK 17 or 21, with `JAVA_HOME` set, and Python 3.11 or later. No Android SDK, no phone.

```sh
cd android
python lab/check.py
```

It looks for private words, builds `core` and runs its tests. The first run downloads Gradle and the libraries.

## What comes next

The app itself. It then has to prove itself on a real phone before it is offered to anybody.

Google Play doesn't allow an app that plans and acts by itself through Accessibility. So it will be an APK to download here.
