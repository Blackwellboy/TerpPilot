# Games and streams

A second player in Minecraft that you talk to is something else: see [MINECRAFT.md](MINECRAFT.md).

## In a game

TerpPilot leaves a game alone, unless you switch that off in the settings. What it never does there:

- It never presses, clicks, scrolls or types in the window of a game, whoever asks: you, a model, a routine or another program.
- It never reads or changes the memory of a game, and it never loads anything into it.
- It does not read the controls of its window.

So it cannot play for you, and that is meant to stay so: an anti-cheat takes a program that presses keys for a cheat, whatever it was for.

**Servers you connected** (MCP, such as the one of a Stream Deck) can press keys too. While a game is in front, TerpPilot uses none of their tools that could: it looks at the moment of the call, also after your yes, and says that it left it. What only looks something up works, and so does plain work on notes, mails, issues and the like: try "make an issue of this error in GitHub". It goes by what a tool says about itself, so one that hides what it does is not found out. This was tried with stand-ins, not with a real Stream Deck.

A web page is not the window of a game: there it can play 2048, or press something the moment it appears, when you ask for it. If the page says that other people are playing, it does not.

Every other window works as usual, and so do timers, music, notes and questions. "What does this item do?" is answered from a picture of the game, taken only when you ask.

How it knows a game: from the file its window belongs to. That is on the list Windows keeps for Game Mode, or lies in a folder of Steam, Epic, Riot, Xbox, GOG, EA, Ubisoft or Roblox, or comes with an anti-cheat. **"This is a game"** and **"This is not a game"** put it right, and your word counts more. It is kept in `data/games.txt`.

While you play it says one sentence and has the rest if you ask for more; all of it is on the bar. While it talks the game goes down to 40 percent, and then back to where it was. If you move the slider yourself meanwhile, that stays.

## Your numbers, from the game itself

In Counter-Strike 2 and Dota 2 it can answer at once, without a picture and without an AI model, because both games tell it themselves:

- "How much health do I have?" "How much money and ammo do I have?" "What's my KDA?" "What's the score?"
- "When do I respawn?" "Is the bomb planted?" "When is my ult ready?" "Can I buy back?" (the last two in Dota)
- "Tell me when I respawn." "Tell me when the next round starts." "Tell me when I have 4,000 gold." "Tell me when the match starts." This works from another window too, so you can read something while you are dead or waiting. "Stop waiting" ends it.

**Counter-Strike 2 and Dota 2** need to be connected once. Say **"Connect Counter-Strike"** or **"Connect Dota"**. After your yes it puts one small text file, `gamestate_integration_terppilot.cfg`, into the game's `cfg` folder (for Dota into `gamestate_integration` inside it), which is the way Valve made for this, and the game sends your numbers to TerpPilot on this PC. Start the game again afterwards. Dota also wants `-gamestateintegration` in its launch options in Steam; you put that there yourself. "Disconnect Counter-Strike" takes the file out again. Do that before you remove TerpPilot, or delete the file yourself; without TerpPilot it does nothing.

It tells only what your own screen shows you as well: your numbers and the score. Never where somebody is, and nothing about what the others have. While you are dead, Counter-Strike sends the numbers of whoever you watch; TerpPilot knows the difference and says what you had. The numbers stay in memory, and only the last ones. Ask something else in such a game, and they go along with your question to the model that answers it. It has no such connection to League of Legends, VALORANT or any other game, so there the picture has to do.

## On a stream

When OBS goes live, Windows' pop-ups go off, and when the stream ends they come back. If your mail, your bank or an app on your private list is open just then, the bar says so once, without its name. If Do Not Disturb was on already, it is left as it was. If you close TerpPilot in the middle of a stream, they stay off until you start it again.

It knows from the log OBS writes for itself (`%APPDATA%\obs-studio\logs`). It looks there for two lines, "Streaming Start" and "Streaming Stop", and keeps nothing of it. Other streaming programs are not known to it.

A few seconds after you go live your sticky notes go too, and TerpPilot's window covers your lists, memory and history. The bar stays visible: [what is hidden and what is not](SAFETY.md#when-others-see-your-screen-or-hear-you).

**Say it to OBS.** It needs OBS 28 or newer, and to be let in once. In OBS: Tools, WebSocket Server Settings, tick Enable WebSocket server; Show Connect Info has the password. Paste it into the settings, under OBS. The port there is 4455, unless you changed it in OBS. Then these work, also while OBS is minimised:

- "Switch to the BRB scene." "Go back to the previous scene." "What scenes do I have in OBS?"
- "Hide my webcam on stream." "Show the chat overlay in OBS." "Mute my mic in OBS." "Mute the music on stream."
- "Start the replay buffer." From then on "clip that" saves what just happened, and "clip that and make it vertical with subtitles" makes a short of it too, which needs [ffmpeg](https://ffmpeg.org).
- "Go live." "End the stream." Both always ask first. "Am I live, and how many dropped frames?"
- "Start recording." "Pause the recording." "Stop recording."
- "Mark that: great fight." While OBS records, that puts a chapter with this name into the recording; "mark that" one without. OBS can do it since version 30.2 and only in its Hybrid MP4 format, and TerpPilot says so if yours cannot.

**When something goes wrong while you are live,** the bar shows one line, and one more when it is over: OBS drops frames, it lost the connection, or you talk while your microphone is muted in OBS. It is never said out loud, because your viewers would hear it. For the last one OBS tells how loud your microphone is, only while it is muted; no sound reaches TerpPilot and nothing is kept. It needs the same connection. You can switch the lines off in the settings. Chapters and these lines were tried with a stand-in for OBS.

**Title and category.** "Set my Twitch title to Ranked grind, category Valorant." It opens your own stream form in a new tab of your browser, fills it in, and asks you with exactly what viewers will see. Only your yes saves it. Then it loads the form again to see whether the site kept it, and closes the tab. YouTube (title only) and Kick work the same way. You have to be signed in there yourself; it needs no key and never signs in for you. While you are in another window of the same Firefox, the one it needs comes to the front for a moment, but not while others see your screen. It leaves the notification to your followers and the tags alone.

**The chat.** Keep it open in a browser window of its own, it may lie behind the game but not be minimised. "Read me chat", "what's chat saying", "tell me when chat asks a question", "stop reading chat". "Tell chat I'll be right back" asks with the exact words before anything is sent, every time. Until it has once opened your stream form, for the title or the category, say which chat you mean: "Read me my Twitch chat".

**When you go live** in OBS, the bar shows the title and category viewers see, once it knows where you stream, and says if another game is running. For that it opens your stream form in a tab behind the game for a few seconds, but not while you are in another window of the same Firefox. "Don't check my title when I go live" ends that.

**In the settings**, under Games and streams, are six switches, all on at first: leave games alone, short answers in a game, turn the game down while it talks, no pop-ups while you stream, a line when something goes wrong while you are live, and a click for yes while you stream. The click for yes is for what cannot be taken back: while OBS is live, your yes to it takes the mouse or a key, because a paid message that is read out can say yes as well. With the first one off, a game is a window like any other, and TerpPilot can press and type in it.
