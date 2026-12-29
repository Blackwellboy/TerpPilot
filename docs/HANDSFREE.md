# Without a mouse, a keyboard or the screen

For somebody who cannot use a mouse or keyboard, cannot see the screen well, or speaks slowly. And for whoever sets it up for them.

Everything in the tables below works at once, without an AI model. Nobody has to learn it all: pick a way in, and come back for the rest. You can also say it your own way. Then the model works it out, which takes seconds and can go wrong.

**Read this first.** Nobody who depends on it has tried this part yet. Keep the help you have now within reach, and [tell us](https://github.com/OnlyTerp/TerpPilot/issues/new/choose) what fails. [What does not work yet](#what-does-not-work-yet) is at the end.

## Three ways in

**No hands.** Say your start phrase, for example "Hey Terp", and then what you want. "Show numbers" puts a small number on everything that can be pressed, and "click 14" presses one. "What can I say here?" names a few things for the window in front.

**Low vision, or blind.** Ask "What is on the screen?", "Read the headings" or "What windows are open?". TerpPilot runs beside NVDA, JAWS or Narrator, and only one of the two talks: as soon as one of them runs, it reads what TerpPilot has to say and TerpPilot is silent. Wear headphones. On loudspeakers the microphone rests while the screen reader can be heard. With low vision, start with "Make your text bigger" and "Turn on the magnifier".

**Slow speech, a stutter, or long pauses.** Say "Give me more time to speak". It then waits over a second longer before it acts, and said once more almost three seconds longer. "Stop" still works at once. A question then stays open for ten minutes.

## Setting it up, with a helper

These steps need somebody who can use the mouse and keyboard, once.

1. **Install it and sign in.** [The front page](../README.md) says how. Signing in to Claude or ChatGPT happens on their own pages. For somebody who does not see the screen well, choose the local voice, or try both.
2. **Let it start with Windows.** TerpPilot has no switch for that. Put it on the desktop with `.\install.cmd -Keep -Shortcut`. Then press Windows + R, type `shell:startup`, press Enter, and copy the TerpPilot shortcut into the folder that opens. If Windows asks for a password or PIN at the start, somebody still has to type it.
3. **Switch on Start with a phrase.** Settings, Keys. "Hey Terp" is the usual phrase. If it is not heard well, write another one of two or three words in the box below it. The microphone is then open all the time, except while the PC is locked or somebody else is signed in on its screen, and the bar shows the phrase. What is heard before the phrase stays on the PC for a few seconds. Anybody in the room can say it.
4. **Choose how to say yes.** Usually a spoken yes is enough, but TerpPilot does not take one while it hears somebody else from the PC. Then it wants a click or a key. For whoever can press one key or switch, or rest the mouse on a button, choose **One key** or **Resting mouse** in Settings, under Always asks first. With one key, No and Yes light up in turn and the key takes the one that is lit. It is F9 and can be changed. In both cases a spoken yes no longer counts, so do not choose them for somebody who can do neither.
5. **Choose how long it waits.** Settings, in the part about the voice, Time to speak: Usual, Longer or Longest.
6. **Choose the size.** Settings, Size of Terp itself: up to 200 %, and a strong contrast.
7. **For somebody who does not see the screen,** switch on **Say every step out loud**. Each step is then told, and what needs a yes is read out in full.
8. **Keep the PC from locking itself** while they are alone, if that is safe where it stands. Behind the lock screen the phrase is not heard.
9. **Try it together:** the phrase, "Show numbers", "Stop", and one question answered with no.

A call that began with the phrase ends by itself after 45 seconds of silence, later with more time to speak. Then say the phrase again.

## Always

| Say | It |
|---|---|
| "Stop" | ends what it is doing. Also in the middle of a scroll or a moving mouse |
| "Undo that" | takes back your last request, as far as that can be done |
| "What can I say here?" | names a few things that fit the window in front |
| "What did you just do?" "Say that again." | tells you |
| "Quiet mode." "You can talk again." | works without talking, and talks again |
| "Hold on a second." "I'm back." | ignores what is said in between |
| "Goodbye." | ends the call |

## Press anything by its number

| Say | It |
|---|---|
| "Show numbers." | puts a number on everything that can be pressed or filled in |
| "Click 14." "14." "Right click 14." "Double click 14." | presses it. These and the next two lines need the numbers on the screen |
| "Type hello into 7." "Hover over 14." "Drag 5 to 12." | fills in, points, drags |
| "Bigger numbers." "Numbers on the links only." | makes them easier to read, or fewer |
| "Keep the numbers on." "Hide the numbers." | brings them back in every window, or ends that |
| "Grid." | for a window that shows no buttons: nine squares over it |
| "Four." "Click here." | with the grid up: goes into a square, and clicks in its middle |

## The mouse

| Say | It |
|---|---|
| "Mouse left." | moves on until "stop" |
| "Faster." "Slower." "Other way." "Down." | while it moves |
| "Move the mouse up a little." "Move the mouse to the middle of the screen." "Move the mouse to the other screen." | one move |
| "A little more." "Right 200." "Click." "Double click." "Right click." | soon after the mouse was moved this way |
| "Click here." "Where is the mouse?" | at any time |
| "Drag from here." | picks up what is under the mouse |
| "Drop it here." "Let go." | after "Drag from here" and a move: drops it where the mouse is now |

If you can move the mouse but not press, let it click by resting:

| Say | It |
|---|---|
| "Click when I rest the mouse." | a ring fills around the pointer, then it clicks |
| "Rest for two seconds." | sets how long |
| "Next one is a right click." "Next one is a double click." "Next one is a drag." | for one time, while it is on |
| "Stop clicking by itself." | ends it. So do "stop", the end of the call and a restart |

**It asks before a button whose words say that it sends, buys or deletes something,** before a button that only says yes or OK under a question about that, before a double click that starts a program, and before it drops something on the Recycle Bin or a place that sends. Say no to a drop, and it goes back. Everything else is pressed without a question, also a button that has only a picture on it.

## The keyboard

| Say | It |
|---|---|
| "Press enter." "Press tab three times." "Press control shift T." "Hit the down arrow five times." | presses the keys |
| "Copy that." "Cut that." "Paste." "Select all." "Undo." "Redo." | what the keys for it do |
| "Save." | in a program. A web page has its own button |

## Write and correct

| Say | It |
|---|---|
| "Type everything I say." | writes your words where the cursor is, until "done" |
| "Select the last sentence." "Select the word red." | marks it |
| "Delete the last word." "Replace Tuesday with Thursday." | changes it |
| "Capitalize that." "All caps that." "Bold that." | for what is marked |
| "Go to the end of the line." "Put the cursor after Sam." "Move left three words." "New line." | moves the cursor |
| "Spell T E R P." "Spell alpha bravo seven." "Spell capital J O H N at sign example dot com." | types letters, digits and signs exactly |
| "Spell mode." | everything letter by letter, until "done" |
| "Spell that." | says a word letter by letter |

This works in boxes that let other programs read their text. Where one does not, it says so.

## Read and get around

| Say | It |
|---|---|
| "What is on the screen?" "Where is the cursor?" | tells you |
| "Read this page to me." "Read from here." "Read the next paragraph." "Read what is selected." | reads out loud |
| "Read that again." "How much is left?" "Go on." | while it reads, or after "stop reading" |
| "Speak slower." "Speak louder." "Speak normally." | TerpPilot's own voice. A screen reader has its own settings |
| "Read the headings." "Next heading." "Go to the heading Pricing." "Read this section." | moves by the structure of a page |
| "List the links." "What buttons are there?" | a few at a time |
| "More." "Open the third one." | after such a list |
| "What does the table say?" "Read column Price." "Where am I?" | on a web page |
| "Next row." | after the table was read |
| "Scroll down three pages." "Scroll half a page." "Scroll left a bit." "Scroll the sidebar down." | scrolls by that much |
| "Too far." "A little more." | after a scroll |
| "Next tab." "Go back." "Zoom in." | in the browser |

## Forms

| Say | It |
|---|---|
| "Go through this form with me." | says one field after the other, and what you say is the answer. "Skip", "back" and "stop" work there. It never sends the form |
| "Next field." "Previous field." "Go to the full name field." | moves the cursor |
| "What's in this field?" "Clear this field." "Tick it." "Untick it." | for the field with the cursor |
| "What are the choices?" | reads the choices of a drop-down list |
| "Choose the third one." | after the choices were read |
| "What is still empty?" "What's wrong with the form?" | tells you what is missing |

Boxes for passwords, cards and codes are named, and that is all. Nothing is read from them or typed into them, so somebody else has to fill those in, or a password manager.

## Menus and lists

| Say | It |
|---|---|
| "Open the File menu." | reads out what is in it |
| "The third one." "Choose save as." "Close the menu." | while the menu is open |
| "Right click on Budget." | opens the menu of that file or line |
| "Read the list." "Next item." "Select the first three." | in a list or folder |
| "Add the fifth to the selection." | the same |
| "Expand Documents." "Collapse Documents." | in a tree |

## Windows

| Say | It |
|---|---|
| "What windows are open?" | tells you |
| "Go to the second one." | after that |
| "Next window." "Go back to the last window." "Open Discord." | changes the window |
| "Make the window wider." "Move the window left a bit." "Maximize the window." "Minimize this window." "Restore the window." | its size and place |
| "Show desktop." "Bring them back." | hides all windows, and shows them again |
| "Open the start menu." "What's on the taskbar?" | |
| "Close this window." "Close all the browser windows." | the program can still ask whether to save |

## Easier to see, hear and type

| Say | It |
|---|---|
| "Make your text bigger." "Make the bar 150 percent." "Stronger contrast on the bar." | TerpPilot itself |
| "Turn on the magnifier." "Magnifier zoom in." "Turn on narrator." "Turn on high contrast." "Turn on color filters." | Windows' own help for seeing |
| "Turn on Windows live captions." "Flash the screen on every sound." | for hearing. Live captions need Windows 11, version 22H2 or newer |
| "On-screen keyboard." "Turn on sticky keys." "Turn on filter keys." "Turn on mouse keys." | for typing |
| "Make the mouse slower." "Make the text cursor thicker." "Slower double click." | |
| "Make everything bigger." "Make text bigger everywhere." "Bigger mouse pointer." "Turn on mono audio." | only opens Windows' own page for it, because no program may change these |
| "Which accessibility settings are on?" | tells you |

Say "turn off" in front of the same name to end one, as in "Turn off the magnifier."

## More time to speak

| Say | It |
|---|---|
| "Give me more time to speak." "Don't cut me off." | waits longer, and longer still the second time |
| "How long do you wait before you answer?" | tells you |
| "You can answer faster again." | back to the usual |

## What it asks before it does it

All of this goes by the same rules as everything else in TerpPilot. Before it sends, buys, deletes or installs something, it asks, whether you said a name, a number, "click here" or a place in a menu. Also:

- "Press enter", delete, backspace and Alt + F4 can send, delete or close something. They ask where that is possible. Several presses are one question.
- "Close all the browser windows" asks first. Closing one window does not.
- A form is never sent by going through it. Sending it is a request of its own, with its own question.
- In a game the numbers, the keys and the mouse on this page press nothing.
- A click by resting the mouse asks only where the words there say what it does, see above.

Say yes or no. Words said together with the start phrase never count as a yes. If there is no answer, it is a no. [All of it](SAFETY.md).

## What does not work yet

- **Nobody who depends on it has tried it.** The parts on this page were tested by programs, on practice windows. How it is to live with, nobody knows yet.
- **English only.** Many phrases on this page are not known in the other languages, and reading a page by its headings and tables is off there.
- **The lock screen and signing in to Windows.** It hears nothing there. If you say "lock the PC", somebody has to unlock it by hand.
- **Windows that run as administrator,** and the question whether a program may make changes to the PC. It cannot press anything in them, and resting the mouse does not help either.
- **Passwords and card numbers.** It does not type them, not even spelled.
- **A yes without hands is not always possible.** While another voice can be heard from the PC, or beside a screen reader on loudspeakers, a spoken yes may not count. Headphones help. Otherwise it needs a click or a key.
- **It does not start with Windows by itself,** and has no start phrase before somebody switches that on.
- **If it crashes** or is closed, somebody has to start it again. The startup folder only helps when Windows starts. So keep a second way to call for help, and do not rely on TerpPilot in an emergency.
- **"Say that again"** is not answered at once while the numbers or the grid are up. Hide them first.
- **Programs that paint themselves,** such as games and some drawing programs, have no names for numbers, menus or fields. The grid and the mouse are left.
- **Google Docs** hides its text from other programs. Marking and correcting by the phrases above goes to the AI model there, if it works at all.
- **The settings page and the bar's own buttons** have not been tried with a real screen reader by somebody who uses one.

Something is missing? Say it in an [issue](https://github.com/OnlyTerp/TerpPilot/issues/new/choose), with the words you used and what happened.

[Everything else you can say](COMMANDS.md) · [Problems and answers](PROBLEMS.md) · [Privacy](PRIVACY.md)
