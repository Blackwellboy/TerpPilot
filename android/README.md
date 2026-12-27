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

| File in `core/src/main/kotlin/terp/core/` | |
| --- | --- |
| `Gate.kt` | The decision. Start here |
| `Orders.kt` | The words for sending, buying, deleting and so on, language by language |
| `Tongue.kt` | Which languages a phone is set to, and what that means for a word |
| `Screen.kt`, `Step.kt` | What a screen and a step look like. The app fills them in |
| `Words.kt`, `Text.kt`, `Trouble.kt` | Small helpers, and errors in plain words |

## Run the checks

You need a JDK 17 or 21, with `JAVA_HOME` set, and Python 3.11 or later. No Android SDK, no phone.

```sh
cd android
python lab/check.py
```

It looks for private words, builds `core` and runs its tests. The first run downloads Gradle and the libraries.

## What comes next

1. Short requests without a model: timers, volume, sums, opening an app.
2. Working through a longer request, step by step, with a check after each one.
3. The app itself, once it has proved itself on a real phone.

Google Play doesn't allow an app that plans and acts by itself through Accessibility. So it will be an APK to download here.
