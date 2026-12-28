# You stay in charge

What it asks before it does it, what goes where, and what it does with your accounts.

## What needs your yes

TerpPilot checks actions in code. You can choose how to answer, but you can't switch off those checks. It asks before it

- sends, posts, replies, buys, deletes, installs or allows something, or signs you out
- sends a [note to your phone](PHONE.md#a-note-to-your-phone), with the add-on for it
- presses a button on a web page that books, rents, starts a trial, cancels an order or a booking, applies for something, signs, or goes on with an account such as Google
- types into a terminal, because there every line can run
- types several lines into an app where a new line may send them, such as WhatsApp
- opens a web address with a code, a long text or several words from your screen in it that you did not say, because an address can carry things out
- restarts or shuts down the PC, starts a program file, or ends an app by force
- turns off Wi-Fi or Bluetooth, or changes which programs start with Windows
- repairs something on the PC, such as the printer or the Wi-Fi. Where that takes an administrator, Windows asks you as well, or for the password of one, and only you can answer that
- replaces a file, puts one in the Recycle Bin, or copies, moves or renames many
- closes several browser tabs at once, or unlocks, opens or closes a door through [your Home Assistant](HOME.md#what-it-does-and-does-not)
- drops a file on a page, or uploads one you did not name
- empties cells, deletes rows or columns, or replaces more than ten filled cells of a spreadsheet, or puts in a formula that reaches outside the file
- uses a tool of a [server you connected](PRIVACY.md#only-when-you-ask-for-it): every time if the tool may change or send something or would be given something private you did not say, and now and then if it only looks something up. It has to believe what a server says about its own tools, so connect only servers you trust

It knows the words on such buttons in English and in the 31 other languages of its settings, whichever you chose. No native speaker has checked them. Of a plain OK or Yes it goes by the question above it: [more about that](LANGUAGES.md#risky-buttons).

**When your plan runs out.** If TerpPilot offers another model after you reach a Claude or ChatGPT limit, it asks once. A yes lets that model handle this request and later ones until your plan is back or you restart TerpPilot.

**An automatic spare is optional.** If you set up `[spare]` in `data/setup.toml`, it can take over on a limit or outage without another question. The bar tells you when it takes over. A remote spare can receive your request and information from your windows. To turn off automatic switching, remove the `[spare]` section and restart TerpPilot.

**A whole list, one yes.** For "unsubscribe from all of these", check the list on the card. If it presses a button for each item, it shows up to 30 at a time and asks for each part. What a single press would do without asking, a list does without asking too, up to 200 times, if the button says something harmless such as "Like" or "Save". Before it presses many buttons whose words it does not know, it asks.

**A message to your own AI app can go out without asking** when you named the app or the chat and the words are yours. That goes for Claude, Codex, Antigravity, OMP, T3 Code and agents in Tern. A link, an address, a long number or more than a few words that you did not say, and you see it first. In T3 Code only the name of the thread counts, or that it is this one, right where you say whom it is for.

For [OMP](TEAM.md#omp), give the exact title and message together. If you have just one session, naming OMP is enough. A new OMP chat needs your OK. For [Tern](TEAM.md#tern), name the agent or pane in Tern. An agent's request for permission is yours to answer there.

If TerpPilot keeps a message for a closed chat, it waits up to 12 hours. It can send it without asking again only within ten minutes and before a restart. It does not keep messages for closed Tern panes.

Spoken requests to Hermes, including Hermes in T3 Code, need a yes. A message you type and send to a chat in Agents goes straight to that chat. Hermes and the agent in a T3 Code thread use their own tools and permissions. Check the working folder before starting. Connecting [desktop tools](AGENTS.md) does not switch on access to this PC.

Three more things to know. A file you name yourself is attached without another question, and some pages upload it at once. An ordinary link that only leads to another page, such as a help page on how to delete an account, is mostly opened without a question. And a routine or something you showed it still asks at each step that needs a yes.

**If a video or another person might say yes**, open **Settings → Privacy → Always asks first** and set **Your yes** to **Buttons or keys**. Click the approval button or bring the keyboard to the bar and press **Alt + Y**. You can still say **No** or **Stop**. Switching back to **Usual** allows a spoken yes starting with the next question. This changes how you approve a card. Commands that need no confirmation still work by voice.

**How it asks.** The bar turns amber and shows the proposed action. Check the details. A long preview can be cut short. If you can't see everything you need to check, say no and ask for a smaller step.

**Usual** is the default. In a call you can normally say yes or no. You can also click a button or focus the bar and press **Alt + Y** for yes or **Alt + N** for no. An unfinished answer or one that doesn't fit the question leaves it open or prompts another question. Agreeing to one item doesn't approve a whole list. A change to the selected row or the text under review can invalidate your yes.

**When a spoken yes doesn't count.** If TerpPilot hears speech playing on the PC, use a click or a key. If Windows doesn't let it monitor playback, a yes from the speakers can count. Use headphones or choose **Buttons or keys**. While OBS is live, actions that can't be undone also require a click or key by default. You can change that last rule under **Settings → Games and streams → A click for yes while you stream**.

If a yes comes too soon to have read an irreversible action, TerpPilot asks you to check again. This applies to clicks and, in quiet mode, to a spoken yes. If your voice is much softer than usual it can ask you to repeat yourself. If it sounds like another voice in the room, it can require a click. It can't prove who spoke.

**No answer means no.** A question usually waits about a minute in a call or five minutes without one. A list can take longer. Outside a call, a locked screen can extend the wait to about 30 minutes. With a screen reader, **One key**, **Resting mouse** or extra time to speak, it normally waits at least ten minutes.

**Who can say yes.** Only you. Text on a page, in a window or in a file is data, and so is what another agent writes. None of it can approve anything or give it orders. A yes you speak is what your ears or the live voice wrote down. So if you choose a [speech server](LOCAL.md#4-give-it-a-better-voice-or-other-ears) on another PC as your ears, that PC could write down a yes, or an order, that you never said. The same goes for somebody in your network who can change what it sends, unless its address begins with https. It only gets its turn when somebody seems to talk near your microphone, but then any word will do. Choose one you trust as much as this PC. [ElevenLabs as the ears](PRIVACY.md#elevenlabs-as-the-ears) writes down your yes as well; its address does begin with https.

**From your phone.** [A phone that you paired](PHONE.md) can ask for things and say no. It can never say yes: a question is answered on this PC. What it wants done later, and a message to another AI app, are asked about here as well. Letting a phone in takes a click or the key for yes, never a spoken word. After that, whoever holds the phone can have TerpPilot do and read whatever needs no yes.

**When the call drops.** It calls back by itself if the connection returns within two minutes. A question that was open is asked again, and only then does a spoken yes count.

**"Stop" ends the job.** Escape twice does the same from anywhere.

**A yes without aiming.** In Settings, under Privacy, "Your yes" can be **One key**: No and Yes are marked in turn, and F9, or a key you pick, takes the marked one. Or **Resting mouse**: rest it on a button to press it. With either, a spoken yes does not count.

**Without looking at the screen.** Switch on "Say every step out loud" in Settings, or say it. In a call you then hear each step when it is done, or how many there were and the last two if they are quicker than the voice. "Stop saying every step" ends it. If NVDA, Narrator or JAWS runs, that one reads the answers and TerpPilot stays silent. You can change that in Settings, under Voice. This has not been tried with a real screen reader yet.

**Your yes covers the whole batch.** TerpPilot normally reads out up to three items. With "Say every step out loud" on, it reads at most the first 20 items. It can shorten each item, and a screen reader can also get only the beginning of a long question. If you cannot check the rest, say no and ask for fewer at a time.

## When others see your screen or hear you

**They see it.** While you are live in OBS, or share your screen or a window in a call, TerpPilot takes your sticky notes off the screen. In its own window it covers the pages History, Last request, Memory, Lists, Routines and Agents. A reminder still rings, but it only says that there is one until nobody else sees your screen any more. It asks before it reads out your day, your notifications or your lists, and before it tells all it remembers about you. Afterwards the notes and pages come back by themselves. "Show my sticky notes" brings the notes back sooner, after your yes, and a covered page has a button "Show it anyway". The switch is "Private while others watch" in Settings, on at first.

Do not rely on it alone. What it leaves open:

- **It starts late.** It takes a few seconds to notice, and until then all of it can be seen. Put away what matters before you share.
- **It can miss that you share.** It knows Zoom, Teams, Discord, Slack, Webex and the usual browsers, by a small window they show or by Windows' own list. This was tried for real in Chrome only. In another language Firefox and Teams may go unnoticed. Hiding the small bar with which Chrome or Firefox says that you share should change nothing (not tried on a real PC yet). With the one of Zoom or Teams, TerpPilot may think that the sharing is over and show your notes again. So look for "Your screen is shared in ..." on the bar, or "You are live" for a stream in OBS. If neither came up, nothing is hidden.
- **It does not look for** other streaming programs, a recording, OBS as a camera in a call, a program for remote control, a projector, or somebody beside you.
- **The bar stays visible,** with what you ask, what it answers and what it asks you. News from your agents stands there in full.
- **An answer can still use something it remembers about you.** Only the question for all of it is held back.
- **Everything else stays as it is:** your mail, your files and every other window.

To keep TerpPilot out of the picture, switch off "Show in recordings and streams" in Settings, under Privacy. Its bar, window, notes and drawings are then left out of OBS and screen shares, and you still see them. [How it knows that others watch](PRIVACY.md#while-others-see-your-screen).

**They hear you.** While you are in a video call, live, recording in OBS or presenting, news that you did not just ask for, such as an agent that is done, is written on the bar and not said. An alarm still rings, and what you ask for is still said out loud. It notices a recording only while the window of OBS is open, and a presentation only in PowerPoint and Google Slides. Afterwards it tells you, or says how much there was: "What came in?" "Talk anyway" lets it speak while you use that program, until you tell it not to talk during calls.

### What this does not protect from

It goes by the words on a button. For "OK", "Yes" and "Next" it also reads the question that stands above. An icon with no name is judged by what the program calls it and by the model's description, and it asks about a "Next" when the part of the page that shows has card boxes, a total with a chosen way to pay, or words such as "by clicking you agree to pay". Any other "Next" that sends or orders something without a word about it is not recognised. A button with an unusual name can be missed as well. So stay close when it matters. Do not leave it alone with accounts or files you cannot afford to lose.

**Add-ons** run inside TerpPilot with your rights. The questions above guard what TerpPilot does, and what an add-on has it do. They do not guard what an add-on does by itself with your files, programs or the internet. Read [what its permissions hold back and what not](ADDONS.md#what-the-permissions-hold-back-and-what-not) before you switch on one that somebody else wrote.

## Privacy: what goes where

What it reads goes to the services you chose, and to nobody else. With a brain, a voice and ears on your own PC, nothing goes anywhere by itself. Something goes out only when you ask for what is outside this PC, such as the weather or a message to another AI app, or let another program look: [the list](PRIVACY.md#everything-local). TerpPilot has no server and collects nothing. Password boxes and password managers are not read, and "never look at Chase" adds an app or a site of yours.

**[PRIVACY.md](PRIVACY.md)** has the whole table, every file it keeps, and how to make it forget. Or ask it: "What leaves this PC?"

## Your accounts

TerpPilot has no sign-in of its own. It starts the Codex and Claude Code programs you installed, as they are. What they use counts against your own plan or API key.

It never asks for the password of an account, and never copies or sends a sign-in. (OBS's remote control has a password of its own. If you put that into Settings, it stays on your PC, in `data/obs.key`.) Two things it does read on your PC: the account number in Codex's sign-in file, to notice when you switch accounts, and the key that Claude and Antigravity write for local programs, only to deliver a message you asked for. Messaging uses parts of those apps that are not documented, so an update can break it.

- **Claude:** Anthropic asks products built on Claude to use an API key: choose `use = "api"` in the settings file. If you signed in to Claude Code with your own plan, it uses that, under your agreement with Anthropic. A key in the Windows variable `ANTHROPIC_API_KEY` comes first, though: Claude Code then bills every call to it. TerpPilot tells you so when it starts, and in Settings.
- **ChatGPT:** OpenAI allows this kind of sign-in for local and open-source apps, and not for commercial or hosted services. If you build a product on TerpPilot, use an API key or [Sign in with ChatGPT](https://developers.openai.com/siwc).
- **Voice:** the live voice uses a part of Codex that OpenAI marks as experimental. It can change or stop working at any time. The local voice does not depend on it.
- **API keys:** the settings file holds the name of an environment variable, never the key itself. Setup does not take what looks like a key itself, and does not keep it. One that was written there by mistake is refused, and not shown again. The key stands in Windows' own variables, where every program that runs as you can read it.

Found a hole in any of this? [SECURITY.md](../SECURITY.md) says how to report it privately.
