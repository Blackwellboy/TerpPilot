# What you can say

You don't have to learn these. Say it your way, and say more than one thing at once if you like: "open Hacker News and tell me the top story". This page is here to show what is possible. New here? Start with [ten things to say first](FIRST.md).

## The keys

| | |
|---|---|
| **Ctrl+Alt+L** | Starts a call and ends it |
| **Ctrl+Alt+K** | Type instead of talking. Enter sends, Escape closes, arrow up brings back what you asked before |
| Hold **Ctrl+Alt+D** | Speak, let go, and it is typed where your cursor is. No call needed. Tap it to keep going, tap again to end |
| **Ctrl+Alt+K**, then **Alt+Y** or **Alt+N** | Goes to a question that is waiting, and answers yes or no |
| Hold **Ctrl+Alt+L** | Off until you switch on "Hold to talk" in Settings: you are heard only while it is down |
| **Escape twice** | Stops what it is doing for you, from any window. Agents in the background go on until you say "stop the agents" |

Choose shortcuts under **Settings → Keys**. TerpPilot checks the keyboard layouts loaded when it starts or when you change a key. It avoids combinations used for AltGr characters such as Polish ł (AltGr+L). If another program or keyboard layout needs your shortcut, TerpPilot tries Ctrl+Alt+J for a call, Ctrl+Alt+H to type or Ctrl+Alt+G to dictate. If none is available, use the bar or choose another key.

Settings keeps your saved choice and tells you which shortcut works right now. To keep a temporary shortcut, select its letter for calls or typing, or press it when changing the dictation key. During a call, changes to the call and typing keys take effect when you hang up.

You can also start without a key: switch on "Start with a phrase" in Settings and say **"Hey Terp, open YouTube"**. The microphone is then open all the time, except while the PC is locked or somebody else is signed in on its screen, and the bar shows that. What is heard before the phrase stays in memory on your PC for a few seconds. Anybody near your PC can say it.

**What the short sounds mean**, for when you look at a game and not at the bar: one short blip, it took your request. Two equal knocks, it needs you. Three notes up, it is done, after more than four seconds of work. Two notes down, it did not work or it cannot tell, so have a look. You only hear the last three when nobody says it aloud anyway, and not while your mouse is on the bar or a screen reader is running. None of the four comes before the first call, dictation or alarm since TerpPilot started, and none with **Silent** on.

### Without a microphone, without a sound

Switch on **Silent** at the top of Settings, or tell it **"Be silent from now on"**. No part opens the microphone and none makes a sound, and the voice needs no sign-in. Press **Ctrl+Alt+K** and type; everything it says is on the bar, and its hints say "type". What rings shows there with a bright edge until you press **Ctrl+Alt+K**, then **Alt+O** (okay) or **Alt+S** (ten more minutes). So an alarm cannot wake you. It stays that way after a restart, until **"Talk to me again"**.

### What the bar shows

The five dots on the left say what is going on. They grow into moving bars while somebody talks or it works.

| The dots | |
|---|---|
| Lime | It listens, talks or works. During a call without words the bar shrinks to the dots. Lime beside "Say Hey Terp": it waits for that phrase |
| Amber | It needs you. With an amber edge: a yes or no. Without one: something only you can do, such as typing a password |
| Grey | It is starting, no call is open, you put it on hold, or it waits for the internet |
| Red | It is not running yet. The words beside them say why |
| A crossed-out microphone | You are muted |

When a request ends, a sign takes their place. In a call it goes after a few seconds.

| The sign | |
|---|---|
| Check | Done |
| Question mark | It cannot tell whether it worked, so have a look |
| Cross | It did not work |
| Square | It stopped before the end, for example because you said stop or no |

An answer or a question back to you has no sign.

**While it works** you see the step, the seconds and **Stop**. A thin line under the words fills up when it knows how many there are: a list, a routine, a lesson. Rest the mouse on the bar to see what you asked and the last steps, with "failed" at those that did not work. The mouse also brings the keyboard for typing, the three lines for history, agents and settings, and in a call the microphone, which mutes you, and **End**, which hangs up.

**Undo** stands beside the bar for about eight seconds, longer while your mouse is near, and goes when something new comes up. Over a full screen program, and for what another program did through TerpPilot, it shows only with the mouse on the bar. In quiet mode and after a routine there is no button; "undo that" still works. **Clear drawing** stands there instead while something is drawn on your screen.

**When something goes wrong**, the button is the one that helps: **Sign in**, **Try again**, **Type** when it cannot hear you, or **Settings**, which opens the right page. For a blocked microphone that is Windows' own page: allow it there, then press **Talk**.

**The small dot on its corner** is about your [agents](TEAM.md): lime, one has something for you; a ring, one is still working; amber, one needs you; red, one failed. Click it to read.

The signs, Undo, the line and the sounds are new. They were checked in automatic tests; how they do in daily use is not known yet.

## At once, without an AI model

These are matched against what is really on your screen, so they work the moment you stop talking.

| | Say |
|---|---|
| Tabs and sites | "Go to the Twitter tab." "Open YouTube." "Next tab." "Close this tab." "Go back." "Refresh the page." |
| Press something | Any button, link or tab by its name: "Click the For You tab." "Open my notifications." |
| Search | "Search for lofi hip hop." "Google best pizza in Miami." "Play the second video." |
| Scroll | "Scroll down." "Scroll to the top." "Keep scrolling until I say stop." "Doom scroll for me." Then "faster", "slower" or "that's good" |
| Apps and windows | "Open Discord." "Put Discord on the left screen." "Move this to my other monitor." "Full screen it." "Close the calculator." |
| Sound | "Volume to thirty." "Volume up ten" makes it ten louder than it is now. "Turn it down a bit." "Pause." "Next song." |
| Videos on YouTube | "Skip ahead 30 seconds." "Rewind." "Jump to 2:30." "Start it over." "Skip the ad." "Mute it." |
| Timers | "Set a timer for ten minutes for the pasta." "Remind me in half an hour to call Sam." |
| Alarms | "Wake me at half past six." "Set an alarm for every weekday at 6:45." |

A site that is already open is shown, not opened a second time. A few things are different in Firefox. [Which ones](APPS.md#which-browser-is-tried-how). Two buttons with the same name? Ask it to click the second one, or the one next to a name in the same row. If that is not clear, the brain decides, or asks. You can put its name in front of anything, and an uh in the middle does no harm: "Hey TerpPilot, uh, next song."

In Counter-Strike 2 and Dota 2 it knows your numbers the same way: "How much health do I have?" "What's the score?" "Tell me when I respawn." [How that works](GAMES.md#your-numbers-from-the-game-itself).

## Also without a model

- "Show numbers." Everything that can be pressed gets a small number: "click 14", "type hello into 7". Where a window shows no buttons, say "grid". "Hide numbers" takes them away.
- "Show the desktop." "Lock the PC." "Turn Spotify down." "What is using my memory?" "What's on my screen?"
- "Mute me." "Camera off." "Leave the call." In Zoom, Teams, Meet, Discord or Slack, whatever window is in front.
- "Say that again." "Go on." "What did you just do?" "What time is it?"
- "What's waiting?" "Skip that one." "Do the last one first." About what stands behind the request it is working on.
- **Sums, units and dates**, also without the internet: "What's 17 times 23?" "What's 15 percent of 80?" "What's a 20 percent tip on $45?"
- "How many ounces in a pound?" "Convert 5 miles to km." "72 Fahrenheit in Celsius." A gallon or a cup is not the same everywhere, so it says which one it took.
- "How many days until Easter?" "What day is March 3rd?" "What's the date in three weeks?" "How long until 5:30?" In English only. The time in other cities, exchange rates and anything about your window go to the model.
- "What did I say yes to today?" Also "no", "yesterday" and "this week". It says how many, and the last three: the question, and what came of it. In the panel, **History** shows the exact question beside every request, and **What you said yes and no to** lists those of the last seven days, up to 300. What it asked about a private window is not written down, so there it only says that there was a question.

## Without hands, or without the screen

For somebody who cannot use a mouse or keyboard, or does not see the screen well. [The whole guide](HANDSFREE.md) has the setup, everything to say, and what does not work yet.

- "Show numbers." "Mouse left." "Click when I rest the mouse."
- "Press tab three times." "Hold shift." "Spell T E R P."
- "What is on the screen?" "Read the headings." "What windows are open?"
- "Go through this form with me." "Turn on the magnifier." "Give me more time to speak."

## Pages and searches by name

For some apps and sites it knows the pages, the searches and the shortcuts, so these need no model either. [All it knows by name](KNOWN.md).

- "Open my GitHub pull requests." "Show me my eBay watchlist."
- "Search GitHub issues for memory leak." "Search Google Drive for budget."
- "Walking directions to the airport."
- "Next unread channel." While Discord is in front.

These files have not been tried in the real apps yet.

## It plans the steps

There’s no fixed number of turns for a job you give TerpPilot here. It keeps going as long as it sees progress. It can wait for a slow app or another player. If nothing changes after several attempts, it stops and tells you what it could check. A move alone won’t count as finishing a chess game.

More about this: [Working in your apps](APPS.md).

- "Add an order for Ada, two brass gears, high priority, gift wrapped."
- "Write a post that says good morning, but don't send it."
- "Duplicate Maya's order, then change the copy to a floor lamp."
- "What is this page about?" "What does this error mean?"

Sending, posting, buying and deleting wait for your yes. Say it, or click it. [What else asks](SAFETY.md).

**To your phone.** "Send this to my phone: buy milk." "Tell my phone when the render is done." You see the text and say yes first. It needs the add-on **phonenote** and [a few minutes to set up](PHONE.md#a-note-to-your-phone). That page also says who can read along.

**Point while you talk.** "Copy this." "Delete these three." "Put this there." Each word means what your mouse was on when you said it. TerpPilot outlines what it understood first, and asks when two things are equally near.

**Change your mind any time.** "No wait, make that four." "Stop." If you correct yourself in the same breath, what you took back is not done first.

**Take it back.** "Undo that" puts back all of your last request: text, files, windows, sound, drawings. Also "undo the last three", "undo everything" and "undo the rename". [What it cannot take back](APPS.md#undo).

**A whole list at once.** If it is something that needs your yes, you see every item first, and the yes counts for those only.

- "Like every post about cats on this page."
- "Unsubscribe from all of these except my bank."
- "Put the rows I copied into this form."
- "I'll do the first one, you do the rest." Put one row into the form by hand and save it. It finds out what went where, shows you every row that is left, and fills them in after your yes.
- "Let me count into this table." Then "blue mugs, fourteen, tea towels, six, no, sixteen". Each number lands in its row and is said back. "Done" ends it. It works in a table of a page or a program, in LibreOffice and Google Sheets, and in Excel on your PC, which nobody has tried in the real one yet. It does not work in Excel on the web.
- "Do this for everybody in that sheet." Fill in the form for the first person by hand. What you leave in the form is saved with the others. If you saved it and the form is empty again, it asks about that person first: say no, and that row is left out. The others come from the Google sheet that is open, and you see them before anything is saved.

**Across two windows.**

- "Copy the order numbers and totals from this page into the spreadsheet."
- "Compare these two tabs."
- "Reply to this mail with the March figures from the ledger."

**Spreadsheets and documents.** "Put a total under column C." "Sort by date." "Make this row bold." "Write a heading and two paragraphs about our move to Utrecht in May."

**Files in other apps.** "Attach the newest screenshot." "Save this as budget on my desktop." "Open the download when it is there."

**Drag and drop.** "Put the film card under Doing." "Move row 102 after row 125." "Find my latest screenshot and drop it on this page."

## It gets around on the web

Most of these need no AI model. Where a page is not clear, the brain looks at it instead. They were tried on practice pages, so a real shop can still surprise it.

- "Use web search to explain how to reset the Windows print queue." For a standalone question like this, TerpPilot checks the model you chose and tells you when the lookup starts. It can send the question and your configured town without opening a browser or including your recent conversation. If the service doesn't confirm a search, TerpPilot tells you it couldn't verify the answer. You can still ask for general guidance without a search.

- "No cookies." It turns the cookie notice down, also when the no is hidden in its settings. If you can only accept, it leaves the notice alone.
- "Search this site for red shoes." It uses the site's own search box.
- "Cheapest first." "Only show size 42." "Under 50 dollars." "Clear all filters." It uses the shop's own sorting and filters.
- "What's the cheapest one with free delivery?" "Compare the first three." "Open the best rated under 100." On a page of results. It says how many it looked at.
- "Go through all the pages and find the cheapest." "Is there a cheaper one on the other pages?" At most ten pages unless you say how many, and for about a minute. It says how many it saw, and leaves you on the one with the best.
- "Next page." "Load more." "Next result." "Back to the results." "Open the first three in new tabs." Up to ten at a time. The way back to a list works for half an hour.
- "Check this order before I buy." It reads the items, fees and total, and says what to look at twice, such as an extra that is ticked or a trial that costs money later. A question before you buy lists the same. This check presses nothing.
- "What's still missing in this form?" It names the empty and wrong fields and shows the first. It fills in nothing.
- "Why won't this page load?" "Is this site down?"
- "How many tabs do I have open?" "Close the YouTube tabs." "Close everything except my mail and this one." You see the list before more than one is closed. Pinned tabs, a tab in a call and pages you keep private stay open.
- "Find refund policy on this page." "Zoom in." "Close the popup." "Go to the tab with the invoice." "Which tab is making noise?"
- "Close the duplicate tabs." "Close all the YouTube tabs." One card lists them, 30 at most, one yes closes them, "undo that" opens them again. It works in the browser window in front. The tab you are in stays open, and so does one that is pinned, plays sound or has text typed in it, as far as the browser shows that. To compare addresses it shows tabs with the same name for a moment. So far tried only with a stand-in for the browser.
- "Sum this page up." "Explain the part I marked." "What changed since I last looked?"
- "What is this error and how do I fix it?"
- "Where did I see that article about heat pumps?" "Which page did I read on Tuesday about sourdough?" With the add-on **seen**, off until you switch it on in the settings. It looks only when you ask for a page you were on, in the history that Chrome, Edge, Brave and Firefox keep anyway, by title and address and not by what stood on the page, and offers to open the best match. [What it reads](PRIVACY.md#apps-and-sites-it-leaves-alone).
- "Press Claim the moment it appears." "Play this 2048." It watches the page and presses by itself until you say stop, for ten minutes at most.
- "Hit the target every time it shows up." "Press the green ones, not the red ones." "Press the odd numbers." One after another, without an AI model. In a normal window it works for what has a name there.

## It draws and shows

More: [Drawing and teaching](DRAW.md).

- "Draw me a diagram of how a rocket gets to orbit."
- "Circle the subscribe button."
- "Explain how a candlestick chart works, draw it."
- "Show me how to turn on dark mode here." It points at one step at a time and waits for you.
- "Show me how to change the theme with the keyboard." One key at a time, in words: where the focus is, what to press, and nothing more until the window says that it moved. [How](DRAW.md#with-the-keyboard-alone)
- "Where is the export button?"
- "Erase that."

## It gets others to work

Try “Watch my sessions until I tell you to stop.” On Windows, this simple watch counts new requests for your attention and reports when a session you saw working finishes. It uses the status lists from your connected apps. It can keep reporting changes if the planner goes offline. It doesn’t ask the planner to read or answer a conversation.

To watch just one project, say “Watch my Codex sessions for project Atlas until I say stop.” Use the exact folder name for Codex or Claude Code, or the project name for T3 Code. You can leave out the app when the name identifies one project. If two accessible projects share a name, specify the app. For a local watch you can also type `Watch my Codex sessions for project "C:\work\Atlas" until I say stop`. Specify the app and put the full folder in quotes. This watches that exact folder, excluding subfolders. A chat title alone never identifies its project.

A watch checks up to 500 sessions per app. If it could only check some, it says so. With a large Codex history it can take several checks to reach older sessions. A new request can still be announced during a partial scan. A partial list cannot establish a unique project name or authorize a reply.

For active work, try “Handle my sessions while I’m gone.” This uses the planner when something changes. A request to watch for a specific event also uses the planner. Your normal approvals still apply.

“Manage my sessions for project Atlas until I say stop” gives the planner access to sessions in that project. It checks status first and can read a session by its exact title. You approve each proposed message to a waiting session. If the project, session or question changes during approval, ask for a fresh check. A submitted message may still be waiting in the other app. Handle permission requests in that app.

Between changes, TerpPilot checks locally. If an app stops answering, it waits up to a minute between checks until it comes back. You can give another command meanwhile. To watch a single window, try “Watch this window until I say stop.” If the page changes to another address, TerpPilot stops watching.

You can have one watch at a time. The bar shows when it’s watching. Say or type **Stop**, press **Stop** on the bar, or hang up to end it. If the call goes quiet and ends by itself, the watch stays with the running app. Quitting TerpPilot clears it. An approval still needs your answer.

More: [Agents: yours, and its own](TEAM.md).

- "Have an agent compare these three laptops while I keep working."
- "How are the agents doing?" "Tell the laptop one to leave out anything over two thousand."
- "Ask Codex what broke the build." For chats in Claude, Codex, Antigravity or T3 Code.
- "Ask the login one in OMP whether the tests pass." "Go to the login one in Tern." On Windows, [connect OMP](TEAM.md#omp) or [connect Tern](TEAM.md#tern) first. Going to a pane sends nothing.
- "Go to the login thread." "Back to the other one." "Open the thread that is waiting for me." In [T3 Code](TEAM.md#t3-code), without a model.
- "How are my PRs doing?" "Tell me when PR 133 is merged." "Go to the thread for PR 133." For the pull requests of your [threads in T3 Code](TEAM.md#t3-code), without a model.
- "Ask Claude and Codex what we should charge, and tell me where they disagree."
- "Give Codex what Claude just said." "Who is waiting for me?" "Read me the rest."
- "Read the last hour of my agents' chats and give me a summary." "Catch me up on Codex." Two or three sentences out loud, and a line for each chat on the screen.
- "Write Codex a proper prompt to make the login page quicker." You say it in a few words, it writes the whole message, and you see it before it goes out.
- "What did you tell Codex?" "What did the agents do today?" In the panel, under Agents, every agent has a History: what you asked, exactly what was sent to it, what came back, and what it asked you.

## Writing code

"Run the tests." "What did I change?" "Where is parse config defined?" Twelve add-ons, off until you switch them on: [Coding by voice](CODING.md).

## It remembers

More: [Routines and reminders](ROUTINES.md).

- "Five more minutes on the pasta." "Pause the timer." "Carry on with the timer."
- "How long is left on the timer?" "Cancel the timer." "What alarms do I have?" "Remind me at six to take the pizza out."
- "Tell me when the render is done." "Let me know when Bitcoin is above 150 thousand."
- "As soon as it says Uploaded, open Twitch." It watches the window and acts within a second.
- "When I say stream mode, open OBS, open Discord and turn the volume to 30."
- "Where did you stop?" "Try again." "Skip it." When a routine stopped midway. "Let me teach you a routine called podcast setup" makes one step by step.
- "When Sam writes, read it to me." "What are you watching?"
- "Every weekday at nine, open my calendar." Only while TerpPilot is running. "Every weekday at nine, open my calendar, even when you're closed" also works while it is closed: Windows starts it first, after your yes. "Back up my documents to the external drive every Sunday at 8 pm" needs no such words.
- "Make a lesson out of that." After you showed it something: a small file for somebody else, whose TerpPilot then points at each step. What you typed is not in it.
- "Watch me do this: send the weekly report to Sam." Do it once, say "done". Later: "Send the weekly report to Priya."
- "Make a skill out of what we just did, and call it weekly report." You see it before it is saved. Claude Code and Codex can use it too. TerpPilot uses the skills they have, also those of your plugins and of the project you have open, after a yes for each new one.
- "Count my hours." Then "How long was I in Excel today?" or "Where did my time go today?" With the add-on **hours**, off until you switch it on in the settings, and it counts only after your yes. It knows programs, not websites: a page counts for its browser. [What it keeps](PRIVACY.md#what-is-on-your-disk). "Forget my hours" deletes it.
- "Remember that my dog is called Biscuit." "What do you know about me?"
- "Remember that when I say the den I mean Discord." "Remember that my browser is Brave." Then "open the den" and "bring up my browser" are understood. [More](ROUTINES.md#your-names-and-your-apps)
- "What did you learn from me?" "Forget what you learned." [What it learns, and how to forget it](PRIVACY.md#what-it-learns-from-you).
- "What have you noticed?" What you ask for again and again, as an offer. It counts from the start; "forget what you noticed" deletes the counts, and "stop noticing" ends it as well.

## Your day and your papers

- "What does my day look like?" "When is my next meeting?" Paste your calendar's private address in the panel first. It only reads.
- "Find 45 minutes tomorrow from nine to noon, leaving ten minutes around each meeting." It tells you which gaps are long enough. Leave off the last part if you need no extra time.
- "What does my lease say about pets?" It looks in the documents on your PC and names the file and the page.
- "Fill in this form, my name is Ada Lovelace and I live in Oslo." It fills in a copy of the PDF, tells you what is still empty, and never signs by itself.
- "Find the email from Katrin about the deposit." "Write her that Friday works." In Gmail or Outlook in your browser. The answer is written and not sent.
- "What did I miss?" "Tell me when Sam writes." Switch on "Read my notifications" first.
- "Check this before I send it." It underlines a wrong weekday, a total that does not add up, a missing attachment. It changes and sends nothing.
- "Add milk to my shopping list." "What's on my shopping list?" You can take things off by name or by their place: the second and the fourth.
- "Break this down, I can't start: tidy the kitchen." Your brain makes a few small steps out of it, and you get them one at a time: "done", "smaller", "skip the step", "what was I doing?", "stop the steps". It never reminds you, and the list is gone two hours after you last spoke of it. An add-on, off until you switch **steps** on in the settings.
- "Whenever Maria Lopez comes up, remind me she pays cash." A small note appears beside her name.
- "Do I need an umbrella tomorrow?" "When is sunset?" It asks for your town once and keeps it on your PC. The weather service, Open-Meteo, gets the town, and [so does a web search](PRIVACY.md#only-when-you-ask-for-it).
- Mark your address and say "save this as a snippet called my address". From then on "insert my address" types it.
- "Put 45 in C7." In the Google sheet that is open in your browser.
- Mark some text, hold **Ctrl+Alt+D** and say "shorter", "more polite" or "make it a list". Then go on with "even shorter" or "back to the original". [How that works](APPS.md#changing-text-you-marked), and [numbers, signs and lists](APPS.md#dictating-numbers-signs-and-lists) while you dictate.

## With an add-on

These come with TerpPilot and are off until you switch them on, in Settings under Add-ons. [All of them, and what each may do](GALLERY.md).

- *How many ounces is 250 grams?* (`convert`)
- *Is it too late to call Sam in Sydney?* (`worldclock`)
- *Keep score for Sam and Alex.* (`score`)
- *I spent 12.50 on lunch.* *How much did I spend on food this month?* (`spending`)
- *Eight rounds of forty seconds work and twenty rest.* (`rounds`)
- *Track running for me as a habit.* (`streaks`)
- *Add up the prices on this page.* (`tally`)
- *Do I have anything not pushed?* (`repo`, needs Git)
- *Tick all the boxes.* (`boxes`)
- *I lent Sam my drill until Friday.* (`loans`)
- *Make a checklist called packing: passport, charger, socks and toothbrush.* (`checklists`)
- *Give Anna, Ben and Cleo two minutes each.* (`turns`)
- *Walk me through the recipe on this page, one step at a time.* (`cook`)
- *Keep track of when I water the plants, it should be about every ten days.* (`care`)
- *Read me the file lighthouse.epub from my downloads.* (`bookmark`)
- *How is the air quality in Lisbon?* (`air`, asks Open-Meteo.com)

[How to switch one on](ADDONS.md#try-one-now). Those that [somebody else wrote](ADDONS.md#get-one-from-somebody-else) are worth reading first.

## When something is wrong with the PC

- "My printer is offline." "Why is my PC slow?" It looks for the cause, says it, and repairs what it can after your yes.
- "Is that download done?" "What did that error say?" "What makes that noise?" One sentence, at once.
- "What's eating my space?" It only looks. "Free up space." One list, one yes, and files only go into the Recycle Bin.
- "Install VLC." "What needs updating?" It shows the exact program and asks first.

With the add-on **home** and [your own Home Assistant](HOME.md): "Turn off the office lights." "Is the garage door open?" Unlocking, and opening or closing a door, asks first.

## Files, windows and clips

More: [Windows, files and clips](PC.md).

- "Find the PDF I downloaded yesterday." "Find the document about the lease."
- "Search my Work vault for Roadmap 42." This looks for a Markdown filename in one local folder. It works with a local Obsidian vault. It leaves the notes closed. If two folders have the same name, say "Find the Markdown note Roadmap 42 in Documents/Work." Hidden folders and files are skipped. A large or partly offline vault may need a smaller, fully local folder.
- "Clean up my downloads." You see the plan first. "Put my downloads back."
- "Save this layout as my streaming setup." "Put up my streaming setup."
- "Take a screenshot of this window."
- "Make these small enough to send." "Make a PDF out of these pictures." For the pictures you marked. The originals stay.
- "Switch the sound to my headphones."
- "Play some jazz." "Play Taylor Swift on Spotify." It starts behind the window you work in. "Something else" goes to the next one.
- "Put this on the left half of my second screen." "Move the diagram to my other screen."
- "Cut the first ten seconds off my last recording and add subtitles." Needs [ffmpeg](https://ffmpeg.org).
- "Make three short vertical clips of the best parts with small white subtitles."
- With [OBS connected](GAMES.md#on-a-stream): "Switch to the BRB scene." "Mute my mic in OBS." "Clip that." "Am I live?" While it records: "Mark that: great fight."
- "Read this page to me."
- "Tell me when they say my name." It follows what your PC plays, a meeting for example, and shows on the bar that it does. "Play that again" repeats the last seconds.
- "Put captions on this video." "Translate this Spanish stream into English." Small white lines at the bottom of the screen, made on your PC. "Make the captions bigger", "Save these captions" and "Stop the captions" work too. Switch on "Hear what the PC plays" in Settings first. This was tried with computer-made speech only. Name the language, because it often guesses wrong. It translates into English only.
- "Follow this video with me." It plays one step, points at the place in your own window, and goes on when you did it.
- "Hold down the space bar for five seconds." "Double-click the first row." "Hold space until I say stop."
- "Run git status in this window and tell me what it says." "Paste that into the terminal." In a console window, in the tab of Windows Terminal that you see, and in Git Bash, while you work somewhere else. It shows you the text first. It types nothing into vim, less or a question for a password.
- "How much of my plan have I used?" "How long have we been talking?" The Usage page shows it too. Limits are in the settings. "Open your settings" opens TerpPilot's own settings.
- "Update yourself." "Is there a new version?" "What's new?" It gets a release only after your yes. [More about updating](PROBLEMS.md#everything-else)
- Your Claude or ChatGPT plan is used up in the middle of a request? If another brain is set up and answers (a model on your PC, the other plan, a key), it asks once: "Go on with your own model?" Say "yes" and the same request goes on there, until your plan is back. It says first if your words would go to another company or if it costs money. A request of another program never does this. Tried with stand-ins for the services.

## How it listens

| Say | It |
|---|---|
| "Quiet mode." | keeps working and stops talking. "You can talk again" ends it |
| "Hold on a second." | ignores everything until "I'm back". While it is doing something for you, it stops that instead and goes on listening, so say it once more. While a test waits for your answer it only gives you more time, so say "be right back" there |
| "Type everything I say." | writes down your words where the cursor is, until "done" |
| "What can you do?" | names a few things that fit the window in front. "Skip the tips" ends the first hints, "show me around again" brings them back |
| "Goodbye." | hangs up |

In a voice call with TerpPilot, when a job takes long and nobody has spoken for about 15 seconds, it says which step is finished, and what it has begun if it knows: "Still on it. Last finished: clicked Add." At most three times for one job, each time later, and never into your words, a question, quiet mode, Silent, or while you are live or in a call. A name from a page, a mail or a window title is only said if you said it yourself: otherwise it is "clicked a link". Of a private window, and in a language other than English, it only says how many steps are done. Try it with something that takes a while, and say nothing.

**Other languages.** Settings, Language: English, 31 others from Arabic to Vietnamese, or Detect. Then "Abre YouTube y baja un poco", "Weck mich morgen um halb acht" and "Mets du lait sur la liste de courses" work at once too. On a new PC whose Windows speaks one of them the bar offers it once. What it asks you a yes for is in your language, and so is what the bar says in the first minutes. Some PCs need another speech model for it, and Settings says so. No native speaker has checked any of it. The settings page and some words on the bar stay English. Dictation writes in the language you chose, but corrections such as "no, make that Thursday" work only in English. **[What works in which language, and what counts as a yes](LANGUAGES.md)**.

## What it may know

More: [Privacy](PRIVACY.md).

- "Never look at Chase." "What's private?"
- "What leaves this PC?" "What do you have on me?"
- "Forget the last ten minutes." "Delete everything you have on me."

Something went wrong? Say so: "That was wrong, you should have clicked home." It writes that down with what it had just done, in `data/feedback.md` on your PC.
