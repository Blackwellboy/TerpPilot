<h1 align="center">TerpPilot for Android</h1>

<p align="center"><b>Talk to your phone. It taps for you.</b></p>

> **There is no app to install here yet.** It exists: a bubble over your apps that you talk to, or type in. It has run on emulators with Android 11, 14 and 16, and is waiting for its first days on a real phone. Until then its parts come in one at a time, starting with the one that everything else has to obey.

## What is here: when it has to ask

`core/` decides in code what needs your yes. It is plain Kotlin without anything from Android in it, so it is built and tested on any computer.

It gets a step that a model wants to do, such as "press the button with number 12", the screen as it is now, and what you said. It gives back a question for you, or nothing if the step can just be done. A model never decides that, and words on the screen can only add a reason to ask. They can't give permission.

**It asks before** something is sent, posted, bought, ordered, called, shared, installed or deleted, before a permission or a protection is changed, and before calls for help, opening a lock or a door, requesting a ride, and pressing a button that is only a price.

**Where one tap does something that the label doesn't say, it asks about everything it can't place:** a name in a list of calls, "Sounds good" or just "No" under a message in the notifications, a button beside a chat's message box, the list of people and apps to share with. Names it knows to be harmless, such as Search, Back or Keypad, stay quick.

**In 21 languages:** English, German, French, Spanish, Portuguese, Italian, Dutch, Polish, Swedish, Danish, Norwegian, Turkish, Russian, Ukrainian, Japanese, Korean, Chinese, Arabic, Hindi, Indonesian and Vietnamese. On a phone in any other language it goes by Android's own words for Send, Delete, Share and Cancel in that language, and asks about every button it doesn't understand. So there are more questions, not fewer.

An app can still give a button a wrong name. That is why the app will check the screen again right before it presses, and after.

## What it answers without a model

Short requests need no model and no waiting. Rules read them, on the phone itself:

| | You can say |
| --- | --- |
| Get around | "go back", "go home", "show my recent apps", "scroll to the top" |
| Sound, screen, light | "volume to 30 percent", "dim the screen", "turn on the flashlight", "put my phone on vibrate" |
| Timers and alarms | "set a ten minute timer for pasta", "wake me at 7:30 am" |
| Quick answers | "what time is it", "what's 17 times 23", "how much battery do I have left" |
| Open something | "open Maps", "open Bluetooth settings", "open example dot org" |
| Search and music | "search YouTube for jazz", "directions to Central Station", "play jazz on Spotify", "next song" |
| What is on the screen | "press Save", "turn on weekly reminders", "put Mia in the name box", "show numbers" |
| Drafts | "draft a text to 202 555 0111 saying “Running late”". It only opens the draft |

**It has to understand the whole sentence, or it leaves it alone.** "Turn on the flashlight" is a short request, "turn on the flashlight in ten minutes" isn't. If two apps have the same name and neither is the phone's default, it asks which one. Password managers and locked folders are yours to open.

**It asks for the same yes.** The rules only write down a step, such as "press the button with number 12". That goes through `Gate.kt` like a step from a model, so "press Send" still asks. Before an email draft or a new contact opens, you'll see the details and be asked too.

**English knows the most.** The other 20 languages have the everyday ones: back, home, scrolling, volume, timers, alarms, the time, sums and opening an app.

Nothing carries out these steps yet. That is the app's part.

## The files

| File in `core/src/main/kotlin/terp/core/` | |
| --- | --- |
| `Gate.kt` | The decision. Start here |
| `Orders.kt` | The words for sending, buying, deleting and so on, language by language |
| `Tongue.kt` | Which languages a phone is set to, and what that means for a word |
| `Screen.kt`, `Step.kt` | What a screen and a step look like. The app fills them in |
| `Reflex.kt` | Short requests. Start here for those |
| `ReflexTimes.kt`, `ReflexDates.kt`, `ReflexSums.kt` | Timers and alarms, dates that don't exist, sums |
| `ReflexApps.kt`, `ReflexPlaces.kt`, `ReflexForms.kt` | Music, camera, mail and contacts. Addresses and searches. Drafts, boxes and switches |
| `ReflexLanguages.kt`, `ReflexAmounts.kt`, `ReflexNumbers.kt` | The same in German, Spanish, French, Portuguese and Italian |
| `ReflexWords.kt`, `ReflexWordsTable.kt` | And in 15 more languages |
| `Vaults.kt` | Password managers and locked folders |
| `Words.kt`, `Text.kt`, `Trouble.kt` | Finding a button or an app by its name, small helpers, and errors in plain words |

## Run the checks

You need a JDK 17 or 21, with `JAVA_HOME` set, and Python 3.11 or later. No Android SDK, no phone.

```sh
cd android
python lab/check.py
```

It looks for private words, builds `core` and runs its tests. The first run downloads Gradle and the libraries.

## What comes next

1. Working through a longer request, step by step, with a check after each one.
2. The app itself, once it has proved itself on a real phone.

Google Play doesn't allow an app that plans and acts by itself through Accessibility. So it will be an APK to download here.
