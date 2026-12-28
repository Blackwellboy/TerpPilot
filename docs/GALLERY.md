<!-- Made by `python kit/gallery.py` from the addon.toml files. Do not change it by hand. -->
# Add-ons you can switch on

What each one does, two things to say to it, and what it may do on your PC. All of this is what the add-on says about itself.

They are all off until you switch them on. [ADDONS.md](ADDONS.md) shows how, how to get one from somebody else, and what protects you. To make one, see [kit/GUIDE.md](../kit/GUIDE.md); to hand it in, [CONTRIBUTING.md](../CONTRIBUTING.md#hand-in-an-add-on).

## Come with TerpPilot

Switch them on in TerpPilot's settings, under **Add-ons**.

### air

Air quality, UV index and pollen, now, today or tomorrow. A forecast by CAMS, through Open-Meteo, which gets the name of the town and roughly where it is.

- **Say:** *How is the air quality in Lisbon?* *Will I need sunscreen tomorrow?*
- **It may:** use the internet, only geocoding-api.open-meteo.com and air-quality-api.open-meteo.com
- **By:** TerpPilot, version 1\.0

### bookmark

Reads you a long file from your folders, part by part, and keeps your place in each one, also after a restart: text, Markdown, saved web pages, Word, LibreOffice and EPUB. No PDF.

- **Say:** *Read me the file lighthouse.epub from my downloads.* *Go on with the lighthouse book where we stopped yesterday.*
- **It may:** read, change and delete files; say things out loud; keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### boxes

Ticks or clears all the check boxes in the window in front at once, or those you name. It leaves boxes that agree to something to you.

- **Say:** *Tick all the boxes.* *Uncheck everything on this page except the necessary cookies.*
- **It may:** read your open windows and work in them
- **By:** TerpPilot, version 0\.1

### build

Runs a project's own tests, build, lint and type check in the background, after a yes to the exact command, and tells you what came of it: how many failed, which ones, and the first error with its file and line. One run at a time, 30 minutes at most unless you say more.

- **Say:** *Run the tests for the parser.* *Build this project and tell me when it's done.*
- **It may:** read your open windows and work in them; read, change and delete files; start programs and use Windows directly; say things out loud; keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### care

Knows when you last did the things that come round again at home: water the plants, change a filter, have the car serviced. It counts from the day you did it, and says what is due when you ask. It does not ring: for that there are TerpPilot's own reminders. Not for medicine. All of it lies in a plain file on this PC, data/addons-data/care/care.json.

- **Say:** *The furnace filter has to be changed every three months, I did it last on the first of December. Keep track of that.* *Keep track of when I water the plants, it should be about every ten days.*
- **It may:** keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 1\.0

### checklists

Checklists to use again and again, such as packing or closing the shop: it reads out one thing after the other, you say done, and next time it starts with nothing ticked. While you go through one, an open call, with its microphone, stays open for up to 10 minutes between two words.

- **Say:** *Make a checklist called packing: passport, charger, socks and toothbrush.* *I close the shop every evening. Make me a checklist for that: lights, till, back door, alarm, and go through it with me.*
- **It may:** nothing but keep things in a folder of its own
- **By:** TerpPilot, version 1\.0

### code

Types names, symbols and single lines of code that you say, where the cursor is: "camel case user name", "if x equals five colon". By fixed rules, without a model. In a terminal, and whenever there is a new line in it, you are asked first. More than one line is pasted, and what you had copied comes back. It cannot tell when the cursor is in the terminal inside a JetBrains editor or Visual Studio, so there it does not ask.

- **Say:** *Camel case user name.* *Type x equals open bracket one comma two close bracket.*
- **It may:** read your open windows and work in them; start programs and use Windows directly
- **By:** TerpPilot, version 0\.1

### codefind

Finds code in your project by how its name sounds: where something is defined, which files use it, what is in a folder, and opens it at the line in VS Code, Cursor or another editor made from VS Code. It only reads. The names it finds stay in memory; only the folders you name are written down.

- **Say:** *Where is parse config defined?* *Find the function that is called load all settings.*
- **It may:** read your open windows and work in them; read, change and delete files; start programs and use Windows directly; keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### convert

Converts units exactly: lengths, weights, temperatures, cooking measures, speed, area, fuel use, data sizes, pressure, energy, power and time. It says which gallon, cup, ton or ounce it took. No currencies.

- **Say:** *How many ounces is 250 grams?* *The oven wants 350 Fahrenheit, what do I set on my Celsius one?*
- **It may:** nothing but keep things in a folder of its own
- **By:** TerpPilot, version 1\.0

### cook

Goes through a recipe with you, one step at a time, and works out the amounts for more or fewer people. The recipe is one that is open in front of you, that you type in, or that you saved. It looks up nothing on the internet. Saved recipes lie in a plain file on this PC, data/addons-data/cook/recipes.json.

- **Say:** *Walk me through the recipe on this page, one step at a time.* *I'm cooking the recipe that's open here, but for six people instead of four.*
- **It may:** read your open windows and work in them
- **By:** TerpPilot, version 1\.0

### define

Says what a word means, gives words that mean the same, and spells it, from Wiktionary (en.wiktionary.org). That site gets only the word itself, four words at most: never a sentence. It says up to three of the meanings that Wiktionary lists, shortened, and they are not always the commonest. The texts are by Wiktionary's authors, under CC BY-SA 4.0 (creativecommons.org/licenses/by-sa/4.0).

- **Say:** *What does ephemeral mean?* *I need a better word than happy, what else could I say?*
- **It may:** use the internet, only en.wiktionary.org
- **By:** TerpPilot, version 0\.1

### editor

Works the code editor in front by voice: go to a line, a file or a definition, search, comment, breakpoints, step through a program. For VS Code, Cursor, Windsurf, VSCodium, JetBrains IDEs, Visual Studio, Sublime Text and Notepad++, with the shortcuts they come with. If you changed those, it presses the wrong ones. In Rider it can only go to a line, search and duplicate a line.

- **Say:** *Go to line forty two in the editor.* *In VS Code, jump to where this function is defined.*
- **It may:** read your open windows and work in them
- **By:** TerpPilot, version 0\.1

### git

Works Git by voice in a project on this PC: what changed, which branch, the last commits, and committing, branches, stash, fetch, pull, push and merge, each after your yes. Fetch, pull and push go over the internet to the project's own server. It never forces a push, never resets hard and never rebases. It can undo the last commit while that is not pushed, and what was in it stays. After your yes, the project's own hooks run as they would in your terminal. Passwords and keys are never read out, and files that look like them are left out of a commit unless you name them.

- **Say:** *What did I change in this project since the last commit?* *Commit everything with the message fix the login page.*
- **It may:** read your open windows and work in them; read, change and delete files; start programs and use Windows directly; keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### headlines

Reads you the headlines of the publishers you chose, from the feeds they put out, and says who wrote each one and how old the newest is. Tells you more about one of them in the publisher's own words.

- **Say:** *What is in the news?* *Give me the tech headlines.*
- **It may:** use the internet, only feeds.bbci.co.uk, www\.theguardian.com, rss.dw.com, www\.france24.com, feeds.npr.org, www\.aljazeera.com, feeds.arstechnica.com and www\.tagesschau.de
- **By:** TerpPilot, version 0\.1

### home

Lights, heating, blinds, doors and locks through your own Home Assistant. It says how something is, changes it, and reads it back. Opening, unlocking, disarming, scenes and whatever it does not know wait for your yes. You give it the address and the name of the environment variable with the token.

- **Say:** *Turn off the office lights.* *Is the garage door open?*
- **It may:** use the internet; read, change and delete files; know what you and TerpPilot said; keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### hours

Counts how long each program was in front, so that you can ask where your time went. It begins only after you say "count my hours" and then yes. It keeps the program's name and the time per day, for 30 days at most, and no titles, addresses or pictures. It counts nothing while you are away or the PC is locked, and nothing in private windows or programs you told TerpPilot never to look at.

- **Say:** *How long was I in Excel today?* *Where did my time go today?*
- **It may:** read your open windows and work in them; start programs and use Windows directly; keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 1\.0

### house

Early version, not tried with a real Home Assistant yet. Tells you what your home says (lights, temperatures, doors, windows) and, after your yes, switches lights, plugs and fans or dims lights. It only reads locks, doors, garages, blinds and alarms: it never opens, closes, locks or arms them. People, their places and cameras are told only when you say the exact name.

- **Say:** *Are any lights on?* *What is the temperature in the bedroom?*
- **It may:** use the internet, only your own server in HOME\_ASSISTANT\_URL (which gets your key from HOME\_ASSISTANT\_TOKEN); keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### hub

GitHub by voice, over the internet, through GitHub's own program gh on this PC and the account it uses, which every question names: pull requests that wait for you, whether the checks are green and why they failed, review comments. Comments, new issues, new pull requests, approving, merging and running checks again only after your yes. Only github.com. It never asks for a token and deletes nothing.

- **Say:** *Are there any pull requests waiting for me?* *Why did the checks fail on pull request forty two?*
- **It may:** start programs and use Windows directly; read, change and delete files; read your open windows and work in them; know what you and TerpPilot said; keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### loans

Remembers who has what: things you lent, things you borrowed and parcels on their way, with the day they are due.

- **Say:** *I lent Sam my drill until Friday.* *Who still has something of mine?*
- **It may:** keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### mate

A Minecraft teammate you talk to: it gets wood, stone and iron, follows, smelts, cooks, guards you, builds walls, bridges and houses where you look, and gets the two of you ready for the night. Early version: it lives in a small made-up practice world, or in a private Minecraft server on this PC that you set up yourself. It joins no other server. Needs Node.js.

- **Say:** *Start the practice world with my Minecraft teammate and have it get ten iron.* *Send my teammate in the practice world to get some wood.*
- **It may:** start programs and use Windows directly; say things out loud; know what you and TerpPilot said; read, change and delete files
- **By:** TerpPilot, version 0\.1

### money

Converts between 30 currencies with the reference rates of the European Central Bank, and says which day's rate it took. It asks api.frankfurter.dev for all rates at once, so that site never gets the amount. A bank or card has a rate of its own. No rates of the past, no crypto, no advice.

- **Say:** *How much is 40 dollars in euros?* *Convert 1,200 yen to pounds.*
- **It may:** use the internet, only api.frankfurter.dev
- **By:** TerpPilot, version 0\.1

### pair

For coding agents that run in a terminal: Claude Code, Codex, Gemini, Copilot, opencode and aider. Says what one is doing, what it said and what it wants to know, types a message into it after your yes (not into opencode), and tells you when it is finished. It never answers a question of theirs for you. It reads console windows and the tab in front of Windows Terminal, not a terminal inside an editor.

- **Say:** *What is Claude Code doing in the terminal?* *Tell Claude Code in the terminal to also add a test.*
- **It may:** read your open windows and work in them; say things out loud; keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### phone

Sends a note or a link to your own phone through ntfy, at ntfy.sh or on a server of yours. You see all of it and say yes each time. Before the first one: install the ntfy app, and close your topic so that only your account may read it.

- **Say:** *Text myself buy milk.* *Send https:\//example.com/recipes/bread to my phone.*
- **It may:** use the internet, only ntfy.sh (which gets your key from NTFY\_TOKEN) and your own server in NTFY\_URL (which gets your key from NTFY\_OWN\_TOKEN); keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### phonenote

Sends a short text to your phone through ntfy, a push service. You choose the server and the topic; the last part of docs/PHONE.md says how. You see every text and say yes before it leaves this PC. On a public server anyone who knows the topic's name can read it. One way only: it reads nothing from your phone, and nobody can say yes from there.

- **Say:** *Send this to my phone: buy milk.* *Tell my phone that the meeting moved to three.*
- **It may:** use the internet; read, change and delete files; keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### ports

Knows the servers that run on this PC: which program is on which port, for which project folder, for how long, and whether others on your network can reach it. Opens the local site in your browser, and frees a port after your yes. It only sees that something listens and does not test whether it answers. It cannot start or restart a server.

- **Say:** *What's running on port three thousand?* *Which dev servers do I have running?*
- **It may:** start programs and use Windows directly; keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### reckon

Sums, percentages, units and the time in other places, answered at once and without a model. In English. It sends nothing and keeps nothing.

- **Say:** *What's 18 percent of 240?* *72 Fahrenheit in Celsius.*
- **It may:** start programs and use Windows directly
- **By:** TerpPilot, version 0\.1

### repo

Tells you about your git repositories: what is changed and not committed, which branch you are on, what is not pushed, and what you committed on a day. It only reads, never talks to a server, and looks only in the folders you name. Needs Git.

- **Say:** *What did I change in terppilot?* *Which branch am I on?*
- **It may:** start programs and use Windows directly; read, change and delete files; keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### review

Walks you through changes in code by ear, one after the other in plain words: what is not committed, what is staged, a branch, a commit. Says what is worth a look, with file and line. It only looks: it changes nothing in your repository and starts nothing but Git.

- **Say:** *Walk me through my changes.* *Review this branch against main.*
- **It may:** read your open windows and work in them; start programs and use Windows directly; read, change and delete files; keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### rounds

An interval timer that talks: rounds of work and rest, or paced breathing. It says each start, in longer parts also halfway and a short countdown, and ends when you say stop. An open call, with its microphone, stays open while it runs.

- **Say:** *Eight rounds of forty seconds work and twenty rest.* *Start a tabata.*
- **It may:** say things out loud
- **By:** TerpPilot, version 1\.0

### score

Keeps the score of a game at the table or on the sofa: you say who gets how many, it adds up, says it back, knows whose turn it is and when somebody has won. During a game an open call, with its microphone, stays open for up to 20 minutes between points.

- **Say:** *Keep score for Sam and Alex.* *Can you count our points? It's me, Kim and Lee, first to eleven wins, by two.*
- **It may:** nothing but keep things in a folder of its own
- **By:** TerpPilot, version 1\.0

### seen

Finds a web page you were on before by its title and address, in the history that Chrome, Edge, Brave and Firefox keep on this PC anyway. It records nothing. The titles it finds are read by your AI model. It reads your private list, and leaves out what is on it.

- **Say:** *Where did I see that article about heat pumps?* *Which page did I read on Tuesday about sourdough?*
- **It may:** read, change and delete files; keep what it finds out of TerpPilot's own logs; know what you and TerpPilot said
- **By:** TerpPilot, version 1\.0

### snippets

Writes whole pieces of code by voice in the language of the open file: functions, classes, loops, imports, tests and more, in 14 languages. It pastes them at the cursor of your editor and puts back what you had copied. It asks before it replaces marked text. It never writes into a terminal. In an editor with Vim keys, be in insert mode. Your own snippets lie in a plain file on this PC.

- **Say:** *New function parse config with path and strict default true, returning a dict.* *In this Python file, make a class user with name and email.*
- **It may:** read your open windows and work in them; start programs and use Windows directly
- **By:** TerpPilot, version 0\.1

### spending

Keeps a list of what you spend: say what it cost and what for, ask for totals or the biggest one. It is one plain table on this PC, spending.csv in data/addons-data/spending, that opens in Excel. It connects to no bank and gives no advice about money.

- **Say:** *I spent 12.50 on lunch.* *Forty dollars for gas yesterday.*
- **It may:** keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 1\.0

### steps

For when it is hard to start: it makes a few small steps out of one thing and gives them to you one at a time. It never reminds you, and the list is only in memory.

- **Say:** *Break this down, I can't start: tidy the kitchen.* *I need to do my taxes and I just can't get going. Give me one tiny step at a time.*
- **It may:** ask your AI models, which counts towards your plan; say things out loud; keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### streaks

Counts the habits you ask it to track, such as running or glasses of water: how often, and how many days in a row. They lie in a plain file on this PC that you can read, data/addons-data/streaks/habits.json. A new day begins at four in the morning.

- **Say:** *Track running for me as a habit.* *I'm tracking running, and I went for a run with Sam this morning, so count it.*
- **It may:** keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 1\.0

### tally

Adds up, averages and compares the prices, ratings and other numbers that show in the window in front. It only reads.

- **Say:** *Add up the prices on this page.* *What do these come to together?*
- **It may:** read your open windows and work in them
- **By:** TerpPilot, version 0\.1

### terminal

Writes the commands you say into the terminal in front, such as "git checkout dash b feature slash login", after your yes, and runs them only when you say run. Windows Terminal and the ordinary console window, not a terminal inside an editor. It says in plain words what a dangerous command would do before it asks you, and leaves the worst ones out. It knows many commands but not all: read the line before you say yes.

- **Say:** *Type git checkout dash b feature slash login into the terminal.* *In the terminal, run npm run dev.*
- **It may:** read your open windows and work in them; keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### trace

Says in plain words what went wrong when a program prints an error or a stack trace in your terminal or editor: what it means, in which file and line of your own code, and it takes you there in VS Code, Cursor or another editor made from VS Code. It goes by English error messages. No model and no internet. What it takes to be the cause is a likely guess, and it never runs what an error tells you to run.

- **Say:** *Explain this stack trace.* *What went wrong when I ran that script?*
- **It may:** read your open windows and work in them; read, change and delete files; start programs and use Windows directly; keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### turns

Gives each person in a standup, an interview panel or a debate the same time to talk: it says who is on, when little time is left, and who comes next, and at the end how long each one took. An open call, with its microphone, stays open while it runs, so TerpPilot also hears what the others in the room say.

- **Say:** *Give Anna, Ben and Cleo two minutes each.* *Our standup starts, we are six people and have twelve minutes. Make sure everybody gets the same time.*
- **It may:** say things out loud
- **By:** TerpPilot, version 1\.0

### worldclock

Tells the time in about 220 cities, turns a time there into yours, says whether it is too late to call somebody, and finds hours that suit several places. People and their cities lie in a plain file on this PC. It uses no internet: the times come from a table from November 2026. Governments change their clocks, sometimes with a few weeks' notice, so a later change is not in it. A city it does not have, it says so.

- **Say:** *What time is it in Tokyo?* *When it's 3 pm in New York, what time is it here?*
- **It may:** nothing but keep things in a folder of its own
- **By:** TerpPilot, version 1\.0

## Examples to learn from

They work, and each shows how something is done. In a terminal in the TerpPilot folder, `.venv\Scripts\python kit\kit.py new NAME` puts a copy of the one with that name into `data/addons`. Then it is in the settings with the others.

### clips

Finds what you copied earlier today by what it was, and keeps texts under a name for good. The history is only in memory; kept texts lie in a plain file on this PC. What a password manager marks as private is never read.

- **Say:** *Get me back the link I copied this morning.* *What have I copied today?*
- **It may:** start programs and use Windows directly; keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 1\.0

### focus

A focus timer that switches Windows' notifications off while it runs, puts them back afterwards, and says when the time is up.

- **Say:** *Let me focus on the report for twenty five minutes.* *Start a pomodoro.*
- **It may:** start programs and use Windows directly; say things out loud
- **By:** TerpPilot, version 1\.0

### followup

Writes a short, polite reminder as a reply to the mail or chat in front, when somebody has not answered you. You send it yourself.

- **Say:** *write a follow up to this* *nudge them about this*
- **It may:** read your open windows and work in them
- **By:** your name, version 0\.1

### player

Tells you what is playing, and jumps, shuffles, repeats or pauses in the player you name: Spotify, a video in the browser, anything that shows up in Windows' media controls.

- **Say:** *What song is this?* *Pause Spotify but leave the video running.*
- **It may:** start programs and use Windows directly
- **By:** TerpPilot, version 1\.0

### proofread

Reads what you have written in the window in front and says what to put right before it goes out. It changes nothing.

- **Say:** *check this before I send it* *proofread what I wrote*
- **It may:** read your open windows and work in them
- **By:** your name, version 0\.1

### standup

Asks you three short questions and writes your daily update from the answers into the box in front. You send it yourself.

- **Say:** *write my standup* *help me with my daily update*
- **It may:** read your open windows and work in them
- **By:** your name, version 0\.1
