# Add-ons

An add-on teaches TerpPilot something new, such as converting units or keeping score. Some come with TerpPilot. Others are written by people you may not know, and those are worth a look before you use them.

[Try one now](#try-one-now) · [Get one from somebody else](#get-one-from-somebody-else) · [Those without Python](#those-without-python) · [Set it up, update it, remove it](#set-it-up-update-it-remove-it) · [What protects you](#what-the-permissions-hold-back-and-what-not) · [Those that come with TerpPilot](#those-that-come-with-terppilot) · [Hand out your own](#hand-out-your-own)

## Try one now

1. Click TerpPilot's icon next to the clock, then **Open**, and go to the settings. Or say *open your settings*.
2. Under **Add-ons**, find `convert` and flip its switch. It says what the add-on may do. This one needs access to nothing. Like every add-on, it can look at what you say to TerpPilot, to see whether it is meant.
3. Click **Switch on**.
4. Say *How many ounces is 250 grams?* You hear 8.82 ounces.

The same switch turns it off again. [Here are the others](#those-that-come-with-terppilot).

Only you should press that switch, never an AI agent for you.

## Get one from somebody else

There is no shop, and nobody has checked these for you. An add-on is a folder with a little Python in it, or [only words](#those-without-python): a link to GitHub, a zip, or a folder somebody gave you. It runs on your PC with your rights. So the question is always: **do you trust who wrote it?**

**1. Open a terminal in the TerpPilot folder.** Go to that folder in Explorer, click the address bar at the top, type `cmd` and press Enter.

**2. Look at it.** Take the line that fits, put in your own link or file, and keep the quotes:

```
.venv\Scripts\python kit\share.py read "https://github.com/OWNER/REPO"
.venv\Scripts\python kit\share.py read "https://github.com/OWNER/REPO/tree/main/addons/NAME"
.venv\Scripts\python kit\share.py read "https://example.com/NAME-1.0.zip"
.venv\Scripts\python kit\share.py read "C:\Users\YOU\Downloads\NAME-1.0.zip"
```

This runs nothing of it and changes nothing. Look for these:

- **WRONG** means that TerpPilot does not take it, and you can stop here. The reason stands there, such as code that does more than its list says.
- **When it is on, it may** lists what it asks for, the most powerful first. Some of it reaches further than it sounds: [see below](#what-the-permissions-hold-back-and-what-not).
- **PROGRAMS OR SCRIPTS** and **Not read either** are files that nobody checked. Look at them yourself, or leave the add-on alone.
- The author's name is only what the add-on says. Anybody can write any name there.
- For GitHub there is a link to exactly the version you are getting. For a zip there is a long number, its sha256: if the author told you that number somewhere else, compare the two.

*Nothing wrong was found* means that a simple reader saw nothing, and no more. Read the files, or ask somebody you trust to. If you cannot, leave it.

**3. Get it**, with the same link or file:

```
.venv\Scripts\python kit\share.py get "LINK"
```

It shows the same once more. Type `yes`, and it is in `data/addons/NAME`. **It is still off.**

**4. Switch it on** in the settings, as above. It says once more what the add-on may do.

## Those without Python

Some add-ons are only a list of steps in plain words, such as *read the text in front, look for mistakes, change nothing*. There is no program in them. `read` shows you every step before you get one, and so do the settings before you switch it on. When you say one of its sentences, your AI model carries out those steps in your windows.

A step that says you agreed already changes nothing: *Send* still asks. But the steps do steer what is opened, read and typed, and much of that needs no yes. Leave one alone that wants something you would not ask for yourself.

You can write one in Notepad: [Without programming](../kit/GUIDE.md#without-programming).

## Set it up, update it, remove it

**What do I have?** This lists all of them, and which are on:

```
.venv\Scripts\python kit\share.py list
```

**Options.** Some add-ons let you choose something, such as a currency. In the settings, press **Set up** beside the add-on, change them and press **Save**. You can do that before you switch it on. If it is on, it starts again with them at once. If it cannot, or is in the middle of something, it goes on as it was and the settings say why.

They are kept in `data/setup.toml`, and you can change them there as well:

```toml
[options.NAME]
currency = "USD"
```

That counts once you switch the add-on off and on, or start TerpPilot again. If what you wrote cannot be, the add-on stays out and TerpPilot says why.

**Keys and passwords** never go there. An add-on that needs a key for a site names a Windows variable, and you put the key into that. The settings show its name, whether something is in it and how to fill it. They never show the key or ask for it. TerpPilot sends it to that site only and does not hand it to the add-on. One that may also use `files` or `programs` can read your Windows variables by itself.

**Update:** `get` the new version the same way. It says which files changed, whether it wants to do or reach more than before, and whether another author is named. The old one goes to `data/addons-removed`. The new one is off until you switch it on. That holds after every change to its files, whoever made it.

**Remove:** switch it off in the settings, then

```
.venv\Scripts\python kit\share.py remove NAME
```

The folder goes to `data/addons-removed`, and it says how to get it back. Delete it there when you are sure. What the add-on kept for itself stays in `data/addons-data/NAME`, and one of the same name that you get later finds it. Files it wrote elsewhere stay as well.

**No longer trust one?** Switch it off and close TerpPilot. That ends the add-on, but not what it may have started or changed elsewhere.

## What the permissions hold back, and what not

**They stop carelessness, not bad intentions.** TerpPilot reads an add-on's Python before it loads it, refuses what is plainly not on its list, and hands it only what it asked for. That catches mistakes and simple tricks. It is not a cage. Somebody who means harm can write code that does more than its list says, even with an empty list. The list is the author's promise, not a lock.

**What does hold:**

- Nothing runs because you downloaded it or read it with the lines above.
- TerpPilot starts only what is switched on, and only while its files are the ones you switched on. That notices a change. It does not stop another program on your PC that wants to get around it.
- When an add-on asks you something through TerpPilot, the question names it and says that somebody else wrote it.

**If the author is honest,** this is what each permission means:

| It asks for | What it can do then | What TerpPilot still asks you |
|---|---|---|
| nothing | Look at each sentence you say to TerpPilot, answer you, ask you things, keep files in a folder of its own | |
| `windows`: read your open windows and work in them | Read every window you have open, at any time | Its clicks and typing ask where TerpPilot's own would, and many need no yes. Reading never asks |
| `words`: know what you and TerpPilot said | Read what you and TerpPilot said lately | Nothing |
| `speak`, `show` | Say things out loud, draw on the screen. That is then not TerpPilot speaking | Nothing |
| `brain`: ask your AI models | Send them any text, on your plan | Nothing |
| `sites`: only the sites it names | Look things up there. What it looks up is in the address, so that leaves your PC | Before it sends something: you see all of it. Looking up never asks |
| `network`: use the internet | Reach any site, and send there whatever it knows | Nothing |
| `files`: read, change and delete files | Read, change and delete every file you can, and read your Windows variables, where keys may stand | Nothing |
| `programs`: start programs and use Windows directly | Everything you can do on this PC, **also what the other rows say** | Nothing |
| `private` | Not a power: what it finds stays out of TerpPilot's logs. What it keeps or sends itself is not covered | |

Where it says *nothing*, a good add-on still asks before it deletes or sends something. Only its author's care makes it do so. One by a stranger that wants `programs`, `files` or `network` deserves the most doubt.

**Whatever its list says,** an add-on's instructions and its answers go to your AI model while it is on, and so to the service you chose: see [PRIVACY.md](PRIVACY.md).

**Two things to be careful with:**

- `extra` in `data/setup.toml` switches an add-on on at the next start, without a question. Look at that file if somebody else, or an agent, worked on it.
- `kit\kit.py check` and `kit\kit.py try` are for authors. They run the add-on, so do not use them on one you have not read.

[SAFETY.md](SAFETY.md) says what TerpPilot itself asks before it does it.

## Those that come with TerpPilot

They are off until you switch them on. [GALLERY.md](GALLERY.md) has all of them, with what each may do. The Minecraft teammate `mate` has [a page of its own](MINECRAFT.md).

| | Say | Good to know |
|---|---|---|
| `convert` | *How many ounces is 250 grams?* | Exact, and it says which cup, gallon or ton it took. No currencies |
| `worldclock` | *What time is it in Tokyo?* *Is it too late to call Sam in Sydney?* | About 220 cities, from a table of November 2026: a later change of the clocks is not in it. *Sam lives in Sydney* keeps that, and the names you keep go to your AI model with each request |
| `score` | *Keep score for Sam and Alex.* *Two points for Sam.* *Undo that.* | Up to 12 players. An open call, and so the microphone, stays open for up to 20 minutes between points |
| `rounds` | *Start a tabata.* *Do box breathing with me for three minutes.* | Open a call first, or you see the starts and ends and may not hear them. *Stop the rounds* ends it |
| `spending` | *I spent 12.50 on lunch.* *How much did I spend on food this month?* | A plain table, `spending.csv`, that Excel opens. Close it there before you add something. Asks before it changes or removes a line. Never adds different currencies together |
| `streaks` | *Track running for me as a habit.* *How is my running streak going?* | A new day begins at four in the morning. Asks before it takes a day off or deletes a habit |
| `tally` | *Add up the prices on this page.* *Which one here is the cheapest?* | Counts only what shows in the window now, and says what it left out. Not for spreadsheets. It never clicks, though its permission would allow that |
| `repo` | *My projects are in C:\code.* *What did I commit yesterday?* | Needs Git 2.35.2 or newer. Looks only in the folders you name, on this PC. Never commits, pushes or fetches, so *not pushed* means as far as this PC knows |
| `boxes` | *Tick all the boxes.* *Uncheck everything on this page except the necessary cookies.* | Only in the window in front, 60 at most in one go. It leaves boxes that agree to something to you. *Undo that* turns them back |
| `loans` | *I lent Sam my drill until Friday.* *Who still has something of mine?* | Also what you borrowed, and parcels you wait for. It says the date it understood. It does not remind you by itself, and does not look up a parcel. Asks before it deletes |
| `checklists` | *Make a checklist called packing: passport, charger, socks and toothbrush.* | For lists you use again: it reads out one thing after the other, and you say *done*. An open call, and so the microphone, stays open for up to 10 minutes between two words |
| `turns` | *Give Anna, Ben and Cleo two minutes each.* | Says who is on and when time is up. An open call stays open while it runs, so TerpPilot also hears the others in the room |
| `cook` | *Walk me through the recipe on this page, one step at a time.* | Works out the amounts for more or fewer people. Looks up nothing on the internet. An open call, and so the microphone, stays open for up to 20 minutes between two steps |
| `care` | *Keep track of when I water the plants, it should be about every ten days.* | Counts from the day you did it, and says what is due when you ask. It does not ring. Not for medicine |
| `bookmark` | *Read me the file lighthouse.epub from my downloads.* | Reads long files out loud and keeps your place. Looks in Documents, Downloads and Desktop, or where you say in its options. No PDF. With a voice service, what it reads goes there |
| `money` | *How much is 40 dollars in euros?* | The European Central Bank's rate of the day, for 30 currencies. A bank or card takes another one. That site gets no amount |
| `define` | *What does ephemeral mean?* | Meanings from Wiktionary. That site gets only the word |
| `headlines` | *What is in the news?* | Reads the feeds of the publishers you chose, and says who wrote what |
| `house` | *Are any lights on?* *Turn off the kitchen light.* | Your own Home Assistant. Asks before each change, and only reads locks, garages and alarms |
| `phone` | *Send this address to my phone.* | Through ntfy. You see all of it first. Needs a topic that only your account may read |
| `hub` | *Are there any pull requests waiting for me?* | GitHub through its own program gh, with the account that is signed in there. It writes only after your yes |
| `air` | *How is the air quality in Lisbon?* | Also UV and pollen, pollen only in Europe and in the season. A forecast by CAMS from Open-Meteo.com, free for private use. It gets the town and roughly where it is. Set yours in the options, or name one |

What they keep is in `data/addons-data/NAME`, not encrypted. *Delete everything you have on me* removes it too.

Their own tests pass, with stand-ins for the windows, the clock and the voice. The last seven had made-up answers instead of the real sites. Nobody has reported on any of them from a real call yet, so check what matters.

## Hand out your own

[kit/GUIDE.md](../kit/GUIDE.md) starts with your first add-on in five minutes. When yours is ready:

```
.venv\Scripts\python kit\share.py pack NAME
```

This makes `NAME-VERSION.zip` in the folder you are in and lists every file in it. Look for anything that is only yours. The same files always give the same zip, so tell people the sha256 it shows, somewhere else than beside the zip.

A public repository on GitHub works as well, with `addon.toml` at the top or in a folder of its own. To have yours come with TerpPilot, see [CONTRIBUTING.md](../CONTRIBUTING.md#hand-in-an-add-on).
