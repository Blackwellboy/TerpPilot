# Working in your apps

Say what you want done, not where to click. TerpPilot reads the window in front, plans the steps, does them one after the other and then looks whether it worked.

- "Add an order for Ada, two brass gears, high priority, gift wrapped."
- "Duplicate Maya's order, then change the copy to a floor lamp."
- "Write a post that says good morning, but don't send it."
- "Open Hacker News and tell me the top story."
- "What does this error mean?"

## What makes it feel quick

- **It starts before you finish.** While you talk, it reads the window and plans. With ChatGPT's live voice, the first parts of a longer request are done while you say the rest, if they only open an app or a site, go to a tab or scroll. Everything else waits until you are done.
- **It does the first step while the next one is being written.** A long text appears in the box as it is being written.
- **Short commands skip the AI.** "Next tab" or "open my notifications" is matched against what is on your screen. Exactly one match, and it is pressed. Two buttons with the same name, and the brain decides, or asks you, unless your words say which one, such as the second, or the one next to a name.
- **Your mouse stays yours.** It works through the window itself, in the background. Go on reading, scrolling or typing in another one. Some programs hear a key or a click only while they are in front. Those come up for a moment, and then your window and your mouse are back where they were. It drags with your real mouse only after you say so.

## What it works in

| | |
|---|---|
| Websites | In Chrome, Edge, Brave, Vivaldi, Opera and Arc, in the tabs you have open and signed in, and in Firefox 143 and newer. [Which browser is tried how](#which-browser-is-tried-how) |
| Modern apps, such as Discord, Claude and ChatGPT | The same way as websites |
| Ordinary Windows programs | By the names of their buttons, fields and menus |
| Spreadsheets and documents | LibreOffice Calc and Writer: cells, totals, sorting, bold, headings. The same is built for Excel and Word, but nobody has tried it in the real programs yet |
| Certain apps and sites, such as GitHub, Gmail and Discord | It also knows their pages, searches and shortcuts by name: [which ones, and what to say](KNOWN.md). Not tried in the real apps yet |
| Windows and pages that paint themselves | It reads their picture: words, buttons and icons. It presses in the background and looks whether the picture changed |

**Windows or a browser in another language.** Players, tabs, zoom, search boxes, menus and popups are also known by their German, French, Spanish, Portuguese and Italian names, whatever language you speak to it. This was only tested with stand-ins, not on such a PC.

### Pages, searches and shortcuts by name

For certain apps and sites it knows the way already, so it goes there at once, without an AI model: [the whole list](KNOWN.md).

| | Say |
|---|---|
| Pages, from any window | "Open my GitHub pull requests." "Show me my YouTube watch history." |
| Searches, from any window | "Search GitHub issues for memory leak." "Search Netflix for Dark." "Directions to the airport." |
| Shortcuts, only while that app is in front | "Jump to a channel" in Slack. "Show the word count" in Google Docs. |

- **What it asks.** Nothing before it opens a page or a search. No shortcut in the list is meant to send, delete, call or close something, and each goes through [the same rules](SAFETY.md) as every other key.
- **Where it opens.** In your own browser, with your sign-in there: in the same tab if that site is in front, else in a new one.
- **If nothing happens.** A shortcut you changed in the app does not work here. If nothing in the window changes, it says so. A request with more in it goes to your brain, as before.
- **Hints for the brain.** While one of these apps is in front, your brain also gets a few lines about it, such as what Enter does there.

To switch all of this off: Settings, **Add-ons**, "Knowing your apps".

The addresses and shortcuts come from help pages and from the code of other programs; each file in `src/book` names its sources. Nobody has tried any of them in the real apps yet. If one is wrong or your app is missing, [you can add it](../CONTRIBUTING.md#add-an-app) without programming.

### Which browser is tried how

| | |
|---|---|
| Chrome, Edge | On practice pages, many times, and with everything in the next row |
| Brave, Vivaldi, Opera, Firefox 162 | On practice pages in the real browsers, each with a new profile on a fresh Windows: tabs, reading, pressing, typing, drop-downs, scrolling, going back, choosing a file, two windows, a private one, and with the developer tools open. Firefox also with its tabs on the side, and on the same practice pages as Chrome |
| Arc | Not tried |
| Firefox before 143 | Works as an ordinary Windows program: it knows neither the tabs nor the address |
| Zen, LibreWolf, Waterfox, Floorp | Made from Firefox and treated the same. Not tried |

Firefox gives every key to the page that had the cursor last, in whichever of its windows and tabs that is. So before TerpPilot types into a Firefox window that lies behind another program, it tells Firefox that this window is the one in use, and a moment later that it no longer is. What you have in front stays in front and keeps your own keys. Firefox also puts a window to sleep that others cover completely. TerpPilot keeps it awake for as long as it works there. While you work in another window of the same Firefox it leaves that alone: it still reads, presses, scrolls and gives a box its whole text, but it does not type. A box with links, pictures or bold words in it, a spreadsheet or a single key then has to wait, and you are told why. An address opens in a new tab. For the title of your stream or a whole Google sheet or document it has to type an address there, so then that window comes to the front for a moment, but not while others see your screen. A site you want left alone is known by its address in Firefox too, but in an older one only by its title.

It opens right-click menus and drop-downs, picks dates, moves sliders, marks text and moves around on a canvas or a map. It also drags cards, sortable lists, links and files onto a page.

**What it cannot do**

- In Firefox, a PDF on a website is read only as far as Firefox has drawn it, which is the pages around the one that shows, and you are told how many that were. A PDF that lies on your PC is read whole. YouTube's live chat cannot be read there, because Firefox does not say who wrote a line.
- Programs made with Java Swing are read and worked in the background through Java's own bridge for screen readers. Where it is off, TerpPilot asks you first, and after a yes it writes one line into `.accessibility.properties` in your user folder; then the program has to be opened again. That line counts for every Java program, and one with a cut-down Java may refuse to start with it. Say "switch Java's bridge off" to take it out. Newer Java programs made with JavaFX do not use this bridge. In Swing programs, right-click menus, double clicks, dragging and what is only painted do not work.
- In programs made with Tk, as many small Python tools are, it presses and types in the background, but it cannot choose from their menus and drop-down lists.
- Programs that run as administrator, unless TerpPilot does too.
- What a rule on a managed PC has switched off, such as the Task Manager or a page of the settings. It says so.
- Remote desktops and Figma have not been tried, and [in game programs](GAMES.md) it presses nothing, unless you switch that protection off; on a web page it can play 2048. Google Sheets and Docs were tried on practice pages that are built like them, and only read on real ones. Dragging in the real Trello has not been tried, only on practice boards.
- An icon without words is known only by what the model calls it.

## Files, lists and two windows

- **Upload and save windows.** "Attach the newest screenshot." "Save this as budget on my desktop." Replacing a file always asks. Careful: some pages upload a file the moment it is chosen.
- **A whole list.** "Like every post about cats on this page." At most 200 at a time. If it is something that needs a yes, you see every item, and your yes counts for those only.
- **Rows into a form.** "Put the rows I copied into this form." From what you copied or marked, or from a CSV file, not from an Excel file.
- **From one window to another.** "Copy the order numbers and totals from this page into the spreadsheet." It writes into empty cells only.
- **You do one, it does the rest.** "I'll do the first one, you do the rest." Put one row into the form by hand and save it. You see every row that is left before it goes on. A form with several pages is too much for it.
- **Count out loud.** "Let me count into this table." Say a name and its number, and it lands in that row. What is not certain is not written, and you are asked about it at the end. It needs a call you speak in, and does not work in Excel on the web.

Lists, forms and copying between windows have been tried on practice pages, not on big real sites. Tell it to do three first, and look.

## Long pages, mail and papers

- **Ask the whole document.** "How much is the deposit in this PDF?" "Sum this page up." It reads all of a page, a PDF in Chrome or Edge, a log or an error, not only what shows. Of a PDF made of pictures it reads only the page that is showing. The text goes to your brain, and of a very long one only a part.
- **Your calendar.** "Put dentist on my calendar Thursday at 3." It asks with the exact day and time, then saves the entry in Google Calendar or Outlook in your browser. "Undo that" cannot take it out again.
- **Clear out your mail.** Ask it to delete the mails of one sender, with Gmail or Outlook in front, in your browser. You see the list first, and they go to the trash of your mail. It takes the mails that its search shows, so there may be more.
- **Put in your signature.** Ask it to sign a PDF form with a picture of your signature. Only a picture that you name, only in a PDF form with a place to sign, and only after your yes. It is a picture, not a digital signature. The original stays as it is.

## Dictation

Hold **Ctrl+Alt+D**, speak, let go. Your words are typed where the cursor is. No call is needed, and your voice stays on this PC, unless you chose ears on another one. In a call, "type everything I say" does the same until you say "done". The live voice gets silence meanwhile. Only words in the same breath as that sentence go to OpenAI.

You can start the message in the same breath as the request. Try "Type what I say: Hi Ada." Even if the first words sound like a command, they go into the box. To finish, say "done" on its own.

In English, a pause matters. "All done" on its own ends dictation. To write it and keep going, say "type the words all done" in one breath. This also works for "scratch that", "stop dictating" and "new line". Say "new line" by itself to make the actual line break.

Dictation stays out of password boxes and terminals. If you move the cursor or select other words during a correction, check the message on the bar.

**Say it as you would to a person.** "Tuesday, no, make that Thursday", "to the marketing team, no, to the sales team" and "scratch that" put it right. False starts and words said twice are left out. Spell a name right behind it: "Catherine, that's K-A-T-H-R-Y-N". If something could be meant as you said it, it usually stays.

**Numbers, signs and lists** are written the way you would type them, and [the table below](#dictating-numbers-signs-and-lists) shows how. In a sentence about them they stay words.

**It fits the place.** A chat, a mail, a search box, a sheet and a code editor are each written in their way, and so are boxes for an e-mail address, a number, a date or a subject. New words get the right space, capital and full stop on both sides of the cursor. Say "use the casual style here" when you are not dictating, and it writes small letters in that app; "use the plain style here" writes as you say it. Settings, "Dictation fits the program", has the other choices. Numbers as digits, signs, lists and mended slips each have a switch there too, or say "write numbers as words when I dictate" in a call.

**Nothing is lost.** If there is no box to type in, or it took only part, the text waits on the clipboard. "Paste what I said" brings back the last one, for ten minutes.

**Change what is written.** Mark it, hold the key and say how: [Changing text you marked](#changing-text-you-marked).

Names it always gets wrong go into Settings, "Your words". Or say "add Katrin to my words" on its own while you dictate, or spell it: "add Y-A-V-U-Z to my words". To try a spelling, enter `cloud code = Claude Code` there and type `I use cloud code` in **Try a sentence**. Only the spelling is checked, on this PC, without a speech model. Leaving both boxes saves the words and never the sentence.

Dictation is made for English: with another language chosen in Settings it writes in that one, but types corrections, signs and numbers as you say them. It never goes into a terminal, because there every line can run.

**Mend it afterwards.** "Tidy that up", said on its own while you dictate, mends grammar and slips. To have it every time, switch on "Tidy up after dictating" in Settings; it is off at first. Either way that text goes to your brain.

## Changing your mind

| Say | What happens |
|---|---|
| "No wait, make that four." | What is running takes the change along |
| "Stop." or Escape twice | It ends right there |
| "Undo that." | Your whole last request is put back |

## Dictating numbers, signs and lists

While you [dictate](#dictation) in English, these are written the way you would type them:

| You say | It types |
|---|---|
| "We meet at three thirty pm." | `We meet at 3:30 PM.` |
| "It costs twenty five dollars and fifty cents." | `It costs $25.50.` |
| "I need twenty five chairs and two tables." | `I need 25 chairs and two tables.` |
| "Write to sam dot lee at example dot com." | `Write to sam.lee@example.com.` |
| "Smith ampersand Sons" | `Smith & Sons` |
| "Bring milk and slash or eggs." | `Bring milk and/or eggs.` |
| "The plan, open parenthesis, see page 4, close parenthesis, is good." | `The plan (see page 4) is good.` |
| "Snake case user name", at the start or after a pause | `user_name` |
| "Number one, buy milk. Number two, call the bank." | `1. Buy milk`<br>`2. Call the bank` |
| "Bullet point fruit, sub bullet apples, next bullet bread." | `- Fruit`<br>`  - Apples`<br>`- Bread` |
| "Send it to the marketing team, no, to the sales team." | `Send it to the sales team.` |

- **Numbers.** Counts up to twelve and a number that begins a sentence stay words, and so does what can be read in two ways, like "nineteen ninety nine". To have words everywhere, switch off "Numbers as digits" in Settings.
- **Signs.** Many more go by their names, also "thumbs up emoji". To get the word and not the sign, say "literal comma".
- **Lists.** "Numbered list" begins one, "next item" goes on and "end list" ends it. "To-do item" makes a check box and "heading" a heading, but only where Markdown is read, as in Obsidian, GitHub and Discord, and in code editors. Elsewhere they are a plain point and a plain line. Word, Slack, Notion and Gmail get the marks `1)` and `•`, so that they do not start a list of their own on top. In a box of one line the whole list goes on one line.
- **In the middle of a text.** Put the cursor there and dictate: the spaces, the first capital and the last full stop fit what stands around it. This needs a box that tells TerpPilot what stands in it.
- **Boxes of a form and sheets.** In a box called Email or Phone an address or a number is written in one piece, and in a cell of a sheet a number is in digits. You can switch that off in Settings, under Dictation fits the program.
- **Lost it?** Say "paste what I said" in a call, or on its own while you dictate. The last text is kept for ten minutes, only in memory. What you say into a password box is not kept.

## Changing text you marked

Mark some text, hold **Ctrl+Alt+D**, say what should be different, and let go.

- **For your brain:** "shorter", "more polite", "in Spanish", "make the last sentence friendlier". The marked text and your words go to it. If a number, a link or a name would get lost, it tries once more, then leaves your text as it is and says why. A summary may leave such things out, and so may a change where it is not sure that a word is a name: then the bar says what is gone. Read it before you send it.
- **Done on this PC, without a model:** "all caps", "title case", "sort them alphabetically", "number these lines", "remove the emojis". "How many words is this?" is answered in the bar.
- **In steps.** For two minutes you can go on without marking it again: hold the key and say "even shorter", "no, warmer", "try again" or "back to the original". Leave the cursor behind the new text. If TerpPilot cannot find that text there any more, it changes nothing and says so.
- "Undo that", said the same way, brings your old text back.

Anything that is not such an order is typed over the marked text. The steps and the changes without a model are for English only.

The rules behind both parts were tested with written sentences and test boxes, not yet with a real voice in the programs named here.

## Undo

"Undo that", "undo the last three", "undo everything", "undo the rename", "put the volume back". Right after a request that can go back, a small **Undo** stands beside the bar for a few seconds. It does the same as saying "undo that".

Open **History** first to see what Undo can try to put back, what stays and what is uncertain. The preview changes nothing. An edit you made since can still prevent Undo.

It puts back text, files, windows, settings, sound and drawings, also files it put in the Recycle Bin. What you changed yourself since then stays as you left it. What was sent, posted or deleted for good cannot be taken back, and it says so. If another program still has a file open, close it there and say "undo that" again. More than ten minutes later, "undo that" means your own last step in the app.

If you changed a draft again after TerpPilot rewrote it, Undo can put your old words on the clipboard so you can paste them yourself. If the site has turned the same box into a password field, Undo leaves it alone and copies nothing.

What it asks before it does it: [You stay in charge](SAFETY.md).
