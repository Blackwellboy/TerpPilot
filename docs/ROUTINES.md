# Routines and reminders

Everything here is set up by saying it once. To see, run or remove what you have, click TerpPilot's icon next to the clock and open **Routines**.

## Routines: a name for several things

- "When I say stream mode, open OBS, open Discord and turn the volume to 30."
- "Add mute Discord to stream mode." "Take OBS out of it."
- "Remember what I just did as morning check."

From then on, "stream mode" does all of it, one step after the other. Each step asks as it would if you had said it yourself.

### When one stops midway

If a step does not work, a routine does the others and tells you at the end. "Try again" then does only what failed. It stops at that step if it was one that [waits, asks or decides](#steps-that-wait-ask-or-decide), if it took too long, or if you showed it by hand. It also stops when you say "stop" or close TerpPilot.

It remembers how far it got. For the first ten minutes short words are enough. After that, or once you asked for something else, say its name, for up to twelve hours. Only the last run is kept.

- "Where did you stop?" "Try again." "Skip it." "Start over."
- "Go on from step three." "Redo only step three." "Go on with stream mode."
- "Pause the routine." The step it is at ends first, and one more may still run. "Stop" ends it at once.

The panel shows the last run under **Routines**, step by step, with buttons to go on, skip, start over or pause. If a step may have been done halfway, have a look before you say "try again".

### Change it by voice

- "What are the steps of stream mode?"
- "In stream mode, move step 4 to the start." "Rename stream mode to show time."
- "Add mute Slack to stream mode after the OBS step." "Swap step two and three in stream mode." "Copy stream mode as game night."

If two steps fit your words, it asks which one. It changes the routine without asking for a yes, reads it back, and "undo that" takes the change back.

### Leave something out, once

"Stream mode without Discord", "stream mode, but skip step two". The routine itself stays as it is, and you hear what is left out.

### Teach it step by step

"Let me teach you a routine called podcast setup." Then say one request after the other. Each is really done, and noted if it worked. "Ignore that" takes the last one off the list, but what it did stays, "just note it, don't do it: open Twitch" adds one without doing it, and "done" saves the routine. "Forget the routine" ends it without saving, and so do 15 minutes without a step.

It does not note a step with a password, a code or a card number, nor "click 14", because next time that number can be on something else. A routine has room for 25 steps.

### Steps that wait, ask or decide

A step can also be one of these: "wait 10 seconds", "wait until it says Ready", "if it says Offline, press Connect, otherwise open Twitch", "ask me before you go on", "repeat 3 times: press Refresh", "say: we are live", or the name of another routine. Put them in when you save the routine, or later: "add wait until it says Ready to stream mode".

- **Wait until** gives up after ten minutes and stops the routine there. "Wait until it says Ready, at most 2 minutes" changes that.
- **If** can also ask for a program: "if OBS is open, mute Discord". Without "otherwise", nothing is done when it is not so.
- **Ask me** pauses the routine if you say no.

It looks at the window in front, on your PC and without a model, and never at a private one. The text there only decides which of your own steps is next. What is done is always in your words, and still asks for a yes where it would otherwise.

A routine can have several blanks: with the steps "open the chat with {who}" and "write {topic} is ready", say "send update to Sam about the launch".

### A long request, without saving anything

"First open OBS, then start the recording, after that open Twitch and finally mute Discord." With at least three parts it is done step by step, and it stops where one fails, so you can say "try again". Afterwards you can ask it to remember what it just did as a routine, with a name.

All of this, from going on with a run to here, is also understood in German, Spanish, French, Italian and Portuguese, but nobody who grew up with those has checked it. It was tested in code with a made-up PC, not yet by voice on a real one.

## Show it once

"Watch me do this: send the weekly report to Sam." Do it yourself, then say "done". Later, "send the weekly report to Priya" does the same with the other name, and still asks before it sends.

It notes clicks, typing and choices. It does not note right-clicks, drags, double-clicks, terminals, password managers, or what you write in a document, as in Word or the Notepad of Windows 11. A password or a card number is never kept: when it gets there later, it waits for you to fill it in. It stops watching by itself after three minutes without a step, or fifteen in all.

**For somebody else:** say "make a lesson out of that" afterwards. You see every step before you say yes to the file, which goes into `TerpPilot lessons` in your documents. What you typed is not in it. "Copy the lesson", said within ten minutes, lets you paste the file into a mail or a chat. The other person saves it in their downloads and says "open the lesson" to their own TerpPilot. It shows them all the steps and asks, then points at one after the other, and they press.

## Tell me when

- "Tell me when the render is done." "Tell me when the download finishes."
- "Let me know when Bitcoin is above 150 thousand." With the page open.
- "As soon as it says Uploaded, open Twitch."
- "When Sam writes, read it to me." "What are you watching?"

Your words are turned into one exact condition: a text appears or goes away, a number passes a mark, a program ends, a file stops growing. From then on code watches for it, not a model, so waiting costs you nothing. The window has to stay open, and a page has to stay the one its browser window shows. If you ask for something that is so already, it tells you.

## Timers and times

- "Set a timer for ten minutes for the pasta." "How long is left?" With several running, you can name the one to cancel by the time you set: the 10 minute one.
- "Five more minutes on the pasta." "Take two minutes off." "Pause the timer." "Carry on with the timer." When several run it names them and changes nothing until you say which, and "pause all timers" is for all of them. A paused timer does not ring, also after a restart, until you carry on with it. "Pause" alone is for the music or the video. Alarms and reminders at a time cannot be changed this way. Only in English so far. If Windows' own list does not show the change, it tells you. This was tried with a stand-in for that list.
- In another time zone, an alarm for seven rings at seven there, once Windows has changed its clock. A timer for an hour still takes an hour.
- "Remind me at six to take the pizza out." "Remind me every day at nine to take my pills."
- "Wake me at half past six." "What alarms do I have?" "Cancel my 7 am alarm."
- "Remind me every thirty minutes to stretch." "Remind me on March 3 at noon to call the bank."
- "When will my stretch reminder go off the next three times?" You hear the days and the time, and just one day for a one-off.
- "Every weekday at nine, open my calendar."

They ring for up to ten minutes and stay on the bar until you say "okay", "snooze" or "stop", type it, or press one of the two buttons. "Snooze" alone is ten minutes; for another time, say the number of minutes behind it. Without a call the microphone is closed, so then type or press. A time without am or pm is a guess, so listen to what it says back.

While you are in a call with other people, live, recording or presenting, timers and reminders ring without a sound, on the bar only. An alarm still sounds.

Timers and reminders ring even when TerpPilot is closed: Windows shows them. A paused timer does not ring, also after a restart, until you say "carry on with the timer". Changing a timer changes Windows' list as well, and if that cannot be read back it tells you. "Pause" alone is always for the music or the video. These short commands are in English. (The tests use a stand-in for Windows' list.) One that comes back is on Windows' list for the next 14 times. For an alarm to wake the PC from sleep, leave TerpPilot open and allow wake timers in Windows' power settings. Things to **do** at a time, such as opening your calendar, happen only while TerpPilot is open, unless you add "even when you are closed". That works for a time of day: after your yes, Windows starts TerpPilot two minutes before, if the PC is on and you are signed in. If its time went by while the PC slept, TerpPilot was closed or a question stood open, it asks you once about everything that is late ("Should I still do it?"). Only what just shows or reads something is done by itself, up to half an hour late. "What's waiting?", "skip that one" and "do the last one first" work for what stands in line.

## Lists and notes

- "Add milk to my shopping list." Several things at once work too. "What's on my shopping list?" "Take the milk off my shopping list."
- "Add call the plumber to my to-do list." "Add sunscreen to my packing list" starts a new one.
- Tell it to take a note, and what the note is. "Read my notes."
- "Copy my shopping list." Then paste it where you want it. "Clear my shopping list" shows you what is on it and asks.

Each list is a text file in `data/lists` that you can open and change yourself. They are not the lists in your phone or in another app.

## Notes that wait for a name

- "Whenever Maria Lopez comes up, remind me she pays cash."
- For a page: have it in front, and say what to remind you of when this page comes up.
- A note on an error: mark the error or put the mouse on it, and say what to tell you the next time it comes up.

When it comes up in a window in front of you, a small note appears beside it. It stays away from private windows and games, and does not take a password or a code. "What sticky notes do I have?" "Hide my sticky notes." "Forget the note on Maria Lopez" takes it off without asking, and "undo that" brings it back.

While you are live in OBS or share your screen, a reminder still rings, but the bar and the voice only say that there is one. What it is about appears when nobody else sees your screen any more. Your sticky notes are hidden as long, and TerpPilot asks before it shows or reads out your lists, your day or your notifications.

## What it noticed

If you ask TerpPilot to open the same thing, or for the weather, within the same half hour on at least four days, or ask it for the same three things right after each other on four days (two things on five), TerpPilot can offer to do it for you. It never does it by itself and never brings it up. Ask "what have you noticed?", and then tell it to set up the first one, or say no to it. Or look in the panel under **Memory**: **Set it up** makes a routine or a schedule out of it, **No** ends that offer for good. A schedule runs while TerpPilot is open.

It counts from the start, but only what you ask it for, not what you do with the mouse, and only plain requests in English: opening an app, a site or a folder it knows, the sound, dark mode, a window's place, the weather. The counts stay on your PC for 30 days at most. [What it never counts](PRIVACY.md#what-it-learns-from-you). It was tried on made-up days so far, not on months of real use. "Stop noticing" switches it off and deletes what it counted, also which offers you settled. "Start noticing" switches it back on.

## Memory

"Remember that my dog is called Biscuit." It keeps what you tell it to remember, as plain text on your PC. Ask "what do you remember about me?" or "what do you know about my dog?", and take things back with "forget that my dog is called Biscuit" or "forget everything about my dog". [What else it learns, and how to forget all of it](PRIVACY.md#what-it-learns-from-you).

### Your names, and your apps

- "Remember that when I say the studio I mean OBS." "Remember that I call Discord the den."
- "Remember that my browser is Brave." "Remember that I use Spotify for music." "Remember that I prefer Proton Mail for email."

From then on "open the studio", "switch to my music app", "close the den" and "put my editor on the left screen" work at once, without an AI model. The kinds it knows are browser, music, mail, notes, editor, calendar, chat, terminal, video player and files. The app has to be installed, and to move or close it, it has to be open. If it opens the wrong app for a name you never explained, say "no, I meant OBS", and it knows from then on. If you had told it something else before, tell it the new one the same way: that takes the place of the old note.

These are ordinary notes. When you name another browser as yours, that takes the place of the old one, and what you change or delete in the panel under Memory changes this too. If something on the screen or an app is really called that, it goes first. If two notes give one name to different apps, or one is only about work, TerpPilot does not guess, and the AI model decides. This works at once in English; in other languages the AI model takes it. Such a name only opens, shows, moves or closes an app. Anything that sends, buys or deletes asks you as always.
