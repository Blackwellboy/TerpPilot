"""What people say, the window they say it in, and the step that is right. For lab/sentences_test.py; nothing here is ever pressed.

VIEWS   pretend windows, written the way the planner gets real ones
SAID    the part, or parts | the window | what the step has to contain (patterns joined with &; / between two ways that are both right; capitals do not matter) | the sentence | what is going on already
        A sentence in another language has it in front: [de].
        Part "none": no step of any part is right there. Collected from the project's own tests, docs and calls, plus paraphrases (part names with a *) that were written after the short forms.
"""
VIEWS = dict(
 shop=("chrome.exe", "Orders - Brass & Co", "https://brass.example/orders", """[5] button "Export"
[6] edit "Search orders"
[8] checkbox "Select all" (off)
[10] listitem "Maya Lind, desk lamp, 2 pieces, open"
[11] button "Delete" 
[12] checkbox "Done" (off)
[13] listitem "Theo Marsh, monitor arm, 1 piece, open"
[14] button "Delete"
[15] checkbox "Done" (off)
[16] listitem "Priya Shah, standing mat, 1 piece, open"
[17] button "Delete"
[18] checkbox "Done" (off)
[19] listitem "Theo Marsh, cable tray, 4 pieces, open"
[20] button "Delete"
[21] checkbox "Done" (off)
"Prices: walnut desk 420, oak desk 380, pine desk 210. 4 of 31 orders shown."
[24] hyperlink "Next page\""""),
 form=("chrome.exe", "New customer - Brass & Co", "https://brass.example/new", """[8] edit "Name"
[9] edit "Email"
[10] combobox "Country" = "Germany"
[14] button "Save customer\""""),
 tube=("chrome.exe", "I bought a coffee shop. Here are the numbers - YouTube", "https://www.youtube.com/watch?v=abcdefghijk", """[10] button "Pause (k)"
[11] slider "Seek slider" = "4 minutes 12 seconds of 18 minutes 3 seconds"
[12] text "I bought a coffee shop. Here are the numbers"
[13] hyperlink "Coffee With Ana"
[14] button "Subscribe"
[15] button "like this video along with 4,210 other people" (off)
[16] button "Share"
"58K views 3 weeks ago. The first year of my coffee shop, with every number."
[17] hyperlink "How I roast at home 12 minutes"
[18] hyperlink "The rent trap 9 minutes\""""),
 art=("chrome.exe", "Two years of running a coffee shop - Little Corner", "https://littlecorner.example/two-years", """[10] hyperlink "Home"
[11] hyperlink "About"
[12] text "Two years of running a coffee shop"
[13] hyperlink "Ana Weiss"
"We opened in March with nineteen hundred dollars and a machine from an auction. The first coffee cost three dollars, and nobody complained. The rent was the hardest part, because the landlord"
[14] hyperlink "What the machine cost"
[15] hyperlink "How we found the place"
[16] hyperlink "Hiring the first two people"
"Scroll for more: 9 minute read\""""),
 pdf=("chrome.exe", "lease_final.pdf", "file:///C:/Users/you/Documents/lease_final.pdf", """"RESIDENTIAL LEASE AGREEMENT. Page 1 of 14. This agreement is made between Harbor Homes LLC (landlord) and the tenant named below. 1. Premises. The landlord lets to the tenant the apartment at 12 Hill Road, unit 4."
[5] button "Zoom in"
[6] edit "Page number" = "1\""""),
 error=("Code.exe", "main.py - budget - Visual Studio Code", "", """{"id":3,"role":"Edit","name":"main.py","value":"import pandas as pd\\ndf = pd.read_csv('spend.csv')"}
{"id":4,"role":"TabItem","name":"Terminal"}
Other text: ["Traceback (most recent call last):", "File main.py, line 2, in <module>", "FileNotFoundError: [Errno 2] No such file or directory: 'spend.csv'"]"""),
 board=("chrome.exe", "Launch board - Tasks", "https://tasks.example/board/7", """[10] text "To do"
[11] listitem "Write the press text"
[12] listitem "Book the studio"
[13] listitem "Order stickers"
[20] text "Doing"
[21] listitem "Cut the trailer"
[30] text "Done"
[31] listitem "Pick the name"
[40] slider "Brightness" = "30"
[41] image "Logo"
[42] text "Price: 49"
"This board is shared with 4 people. Everybody can move cards.
The launch is on Friday at nine."
[43] button "Attach a file\""""),
 excal=("chrome.exe", "Excalidraw", "https://excalidraw.com/", """[5] radiobutton "Selection" (on)
[6] radiobutton "Rectangle" (off)
[7] radiobutton "Arrow" (off)
[8] button "Undo"
[9] button "Zoom out"
[10] button "Reset zoom" = "100%\""""),
 mail=("chrome.exe", "Inbox (12) - Mail", "https://mail.example/inbox", """[5] button "Compose"
[6] edit "Search mail"
[10] listitem "Priya Shah: Friday? Are you coming to the dinner"
[11] listitem "Sam Ortiz: Weekly report, please send it by five"
[12] listitem "Harbor Homes: Your invoice for December"
[13] listitem "Brass & Co: 20 percent off everything"
[21] button "Archive Priya Shah"
[22] button "Archive Sam Ortiz"
[23] button "Archive Harbor Homes"
[24] button "Archive Brass & Co"
[14] button "Settings"
[15] button "Account: me@mail.example\""""),
 chat=("chrome.exe", "Sam Ortiz - Messages", "https://chat.example/t/sam", """[5] listitem "Sam Ortiz"
[6] listitem "Priya Shah"
"Sam: did the guy send the ticket yet?"
[9] hyperlink "ticket_rome.pdf"
[20] edit "Message" (cursor here)
[21] button "Attach a file"
[22] button "Send\""""),
 doc=("notepad.exe", "Untitled - Notepad", "", """{"id":3,"role":"Edit","name":"Text editor","value":"Dear Mr. Holt, I am writing you to ask if there is maybe any chance that the rent could be made a little lower than it is at the moment."}
{"id":4,"role":"MenuItem","name":"File"}
{"id":5,"role":"MenuItem","name":"Edit"}
Other text: []
Menu command: ["File","Save"]
Menu command: ["File","Save As..."]"""),
 files=("explorer.exe", "Trip pictures - File Explorer", "", """{"id":10,"role":"ListItem","name":"IMG_2201.jpg"}
{"id":11,"role":"ListItem","name":"IMG_2202.jpg"}
{"id":12,"role":"ListItem","name":"IMG_2203.jpg"}
{"id":13,"role":"ListItem","name":"notes.txt"}
{"id":3,"role":"Button","name":"New"}
Other text: ["4 items"]"""),
 render=("blender.exe", "Blender Render", "", """{"id":4,"role":"Button","name":"Cancel"}
{"id":5,"role":"Button","name":"Archive","enabled":false}
Other text: ["Rendering frame 88 of 240", "Time left 00:41:10"]"""),
)
FOUND = 'Found files: 1. "lease_final.pdf"; 2. "lease_old.pdf"; 3. "IMG_2201.jpg"; 4. "IMG_2202.jpg"'
PHOTOS = 'Found files: 1. "IMG_2201.jpg"; 2. "IMG_2202.jpg"; 3. "IMG_2203.jpg"'
PLAN = 'Clips planned from recording 2026-12-22.mkv, not made yet: 1. "The rent story" 03:10 to 03:48; 2. "First day" 07:02 to 07:40; 3. "The machine" 11:15 to 11:49'
SAID = [dict(zip(("part", "view", "want", "text", "going"), [x.strip() for x in line.split(" | ")] + [""])) for line in f"""
media | doc | "first": ?10 | cut the first ten seconds off that recording
media | doc | "from": ?"1:20"&"to": ?"2:05" | trim it to the part from 1:20 to 2:05 | The file made last: intro take.mp4
media | doc | "silence": ?true | cut out the silent parts | The file made last: intro take.mp4
media | doc | "vertical": ?true | make it vertical for shorts, keep my face in it | The file made last: intro take.mp4
media | doc | "subtitles": ?true | put subtitles on it, small and white | The file made last: intro take.mp4
media | doc | "last": ?10&"vertical": ?true&"subtitles": ?true | trim ten seconds off the end, make it vertical and add subtitles | The file made last: intro take.mp4
media | doc | "small": ?true/"mb" | make it smaller so I can post it | The file made last: intro take.mp4
media | doc | "mb": ?(10|9) | get that under ten megabytes for Discord | The file made last: intro take.mp4
media | doc | "as": ?"gif"&0?:?12&18 | turn the bit from 12 to 18 seconds into a gif | The file made last: intro take.mp4
media | doc | "as": ?"(mp3|wav)" | just give me the audio of that recording
media | doc | "speed": ?1.5 | speed it up by half | The file made last: intro take.mp4
media | doc | "file": ?\\[.*intro.*demo | put intro take and demo raw together
media | doc | "act": ?"frame" | grab a frame for the thumbnail | The file made last: intro take.mp4
media | doc | "act": ?"info" | how long is that video | The file made last: intro take.mp4
media | files | "act": ?"rename"&clip | rename all these to clip 1, clip 2 and so on
media | doc | "act": ?"copy"&edited&demo raw | copy it to my edited folder and call it demo raw | The file made last: intro take.mp4
media | files | "act": ?"zip" | zip this folder up
media | doc | "cut": ?\\[&"speed": ?1.5 | chop out the bit between 1:10 and 1:25 and make it one and a half times as fast | The file made last: intro take.mp4
media | doc | "vertical": ?true&"subtitles": ?true&"silence": ?true | can you make a version of that for tiktok with captions and no dead air | The file made last: intro take.mp4
media | doc | "from": ?"-0?:?30"&"file": ?"recording" | take the original recording again and just keep the last 30 seconds | The file made last: intro take.mp4
media | doc | "act": ?"stop" | wait stop making that video | Video work: intro take short (subtitles)
media | doc | "act": ?"clips"&"count": ?3 | find the three best moments in that recording and turn them into shorts with captions
media | doc | "act": ?"clips"&"only": ?\\[1, ?3 | just do the first and the third one | {PLAN}
media | shop | "first": ?10&"subtitles": ?true | Cut the first ten seconds off my last recording and add subtitles.
media | shop | "act": ?"zip"&download | Zip up my downloads folder
draw | shop | "k": ?"arrow"&"to": ?\\[9 | draw a big arrow pointing to the top right corner
draw | shop | "k": ?"text"&live at (nine|9) | write live at nine in big letters across the screen
draw | tube | "k": ?"ring"&"on": ?(14|"Subscribe") | circle the subscribe button
draw | shop | "picture" | draw a cat
draw | shop | "picture" | draw a house here
draw | art | "k": ?"underline"&"on" | underline the headline
draw | shop | "explain" | explain how a candlestick chart works, draw it
draw | shop | "explain" | show me how a jet engine works with a drawing
draw | shop | "k": ?"cross" | cross out the second one in that list of orders
draw | art | "k": ?"underline"&(13|Ana) | draw a line under the author's name
draw | art | "explain"&"about": ?"screen" | explain this page to me with a drawing
draw | art | "clear": ?true | get rid of the drawing | You have drawn on the screen: a picture of 'a cat'.
draw | shop | "diagram"/"k": ?"flow" | make a diagram of client, server and database
draw | shop | "diagram" | Draw me a diagram of how a rocket gets to orbit.
draw | shop | "change" | make it simpler | You have drawn on the screen: your diagram 'How a rocket gets to orbit', on a board over the screen (draw with change changes it).
draw | shop | "about": ?"screen" | What am I looking at?
draw | shop | "about": ?"screen" | walk me through this
draw,reader | error | "about": ?"screen"/"about": ?"error"/"on": ?"[^"]*FileNotFound | what is wrong here
draw | shop | "type": ?"bar"&420&380&210 | draw a bar chart of those three desk prices
draw | shop | "tone": ?"red" | make the drawing red | You have drawn on the screen: a sketch.
system | shop | "act": ?"tidy"&download | My downloads folder is a total mess, can you sort that out for me?
system | shop | "act": ?"tidy"&"bin": ?false&desktop | Tidy up my desktop but don't throw anything away
system | shop | "act": ?"find"&lease | Where's that document about the apartment lease I had open yesterday?
system | shop | "how": ?"rename"&Rome&"all"/\\{{n\\}} | Rename all those files to Rome trip with a number | {PHOTOS}
system | shop | "swap": ?\\["IMG_" | Take the IMG underscore out of the names of all those files | {PHOTOS}
system | shop | "how": ?"open"&"n": ?1&photoshop | Open the first file in Photoshop | {FOUND}
system | shop | "act": ?"layout"&streaming&"use" | Get everything into place for streaming, the windows I mean | Saved window layouts: streaming, editing
system | shop | "act": ?"layout"&editing&"save" | Remember where all my windows are, call it editing
system | shop | "act": ?"display"&144 | Set this monitor to 144 hertz
system | shop | "act": ?"put back" | Put those files back where they were before you cleaned up
system | shop | "act": ?"(arrange|snap)"&Chrome&Discord | put Chrome left and Discord right
system | shop | "act": ?"find"&pdf | Find the PDF I downloaded yesterday.
system | shop | "act": ?"shot"&"window" | Take a screenshot of this window.
system | shop | "act": ?"output"&headphones | Switch the sound to my headphones.
system | shop | "act": ?"find"&(video|recording) | find last night's recording
system | shop | "act": ?"find"&pdf&month | find pdfs from this month
system | shop | "how": ?"move"&documents | move the first one to my documents | {FOUND}
system | shop | "act": ?"pc"&memory | what's eating my memory
system | shop | "act": ?"power"&lock | lock my pc
system | shop | "act": ?"settings"&bluetooth | open bluetooth settings
system | doc | "act": ?"read"/"act": ?"clipboard"/"act": ?"paste" | make the part I marked shorter
system | doc | "act": ?"read"/"act": ?"paste" | rewrite the part I marked so it sounds friendlier
system | shop | "act": ?"record"&start | start recording in OBS
system | shop | "act": ?"desktop" | hide all my windows
system | shop | "act": ?"mic"&"mute" | mute my microphone
system | shop | "act": ?"theme"&dark | switch Windows to dark mode
system | shop | "act": ?"snap"&"left third" | put this window in the left third
system | shop | "act": ?"top"&"on" | keep this window on top
system | shop | "act": ?"app"&spotify&30 | turn Spotify down to 30
system | shop | "act": ?"brightness"&50 | screen brightness to 50 percent
workers | shop | "act": ?"start"&client | Sort my documents folder by client
workers | shop | "act": ?"start"&laptop | Have an agent compare these three laptops while I keep working: the Zen 14, the Air and the X1.
workers | shop | "act": ?"start"&desk | spawn an agent to research standing desks
workers | shop | "act": ?"start"&"team": ?true | have a few agents look into flights to Rome
workers | shop | "act": ?"start"&200 | do some research on the best mics under 200 and write me a document
workers | shop | "act": ?"start"&420 | make me a spreadsheet of these prices
workers | shop | "act": ?"tell"&(two thousand|2,?000) | Tell the laptop one to leave out anything over two thousand. | Your agents: laptops (working, 2 min); capitals (done)
workers | shop | "act": ?"tell"&(twelve|12) | Tell the names agent to make it twelve names instead of ten. | Your agents: names (done)
workers,none | shop | "act": ?"status"/"do": ?"answer"&working | how are my background agents doing, the capitals one I mean | Your agents: capitals (working, 3 min)
workers | shop | "act": ?"stop"&laptop | stop the laptop agent | Your agents: laptops (working, 2 min)
listen | tube | "act": ?"just" | What was that number he just said? | This PC played sound in the last three minutes; listen "just" gives the words.
listen | tube | "act": ?"just" | What'd she say about the landlord just now? | This PC played sound in the last three minutes; listen "just" gives the words.
listen | tube | "act": ?"just" | What song was that line from, in the video, like a minute ago? | This PC played sound in the last three minutes; listen "just" gives the words.
listen | shop | "act": ?"just" | My buddy in the Discord call just said an address, what was it? | This PC played sound in the last three minutes; listen "just" gives the words.
listen | tube | "act": ?"(just|video)" | What are they talking about in this stream? | This PC played sound in the last three minutes; listen "just" gives the words.
listen | tube | "act": ?"video" | Give me the short version of this
listen | tube | "act": ?"video" | Does he ever say how much the rent is?
listen | tube | "act": ?"jump"&price | Jump to where he talks about the price
listen | tube | "act": ?"jump"&"by": ?-30 | Go back like thirty seconds
listen | tube | "act": ?"jump"&5:30 | Go to five thirty
listen | art | "act": ?"read" | Read me this whole article
listen | art | "act": ?"read"&(cost|machine) | Read it to me from the part about what the machine cost
listen | art | "act": ?"read"&"on" | Okay go on with the article | The reading of "Two years of running a coffee shop" is paused, 40% done.
listen | art | "act": ?"read"&hiring | Skip ahead to where they talk about hiring | You are reading "Two years of running a coffee shop" out loud, 40% done.
listen | art | "act": ?"stop" | Hold on, stop reading for a second | You are reading "Two years of running a coffee shop" out loud, 40% done.
listen | tube | "act": ?"video" | What did he say in this video
bulk | shop | "only": ?"[^"]*mat/"id": ?17 | delete every order for a standing mat on all the pages
bulk | shop | "id": ?(12|15|18|21|\\[) | mark all of these as done
bulk | mail | "do": ?"each" | archive all of these mails except the ones from Sam
bulk | form | "rows": ?"clipboard"&14 | put the rows I copied into this form | Clipboard: 640 characters of text
bulk | shop | "most": ?3/\\[11, ?14, ?17\\] | delete the first three orders
pickers | doc | "act": ?"save"&trip plan&"with" | Can you save this in my taxes folder and call it trip plan
pickers | chat | "act": ?"file"&passport&21 | I need my passport picture on this message, don't send it yet
pickers | chat | "act": ?"download"/"click" | Download the ticket and open it once it is there
pickers | doc | "act": ?"save"&Q4 Budget&desktop | save this as Q4 Budget on my desktop
pickers | doc | "act": ?"save"&plan b&taxes | Save it as Plan B in my taxes folder
pickers | chat | "act": ?"download"&pictures | When it's done downloading, move it to pictures.
pickers | chat | "act": ?"file"&"count": ?2&screenshot | attach my last two screenshots
pickers | board | "act": ?"file"&resume&43 | upload my resume here
agents | shop | "act": ?"compare"&Claude&Codex | ask Claude and Codex what we should charge and tell me where they disagree
agents | shop | "act": ?"new"&Codex | start a new chat in codex and ask if the tests passed
agents | shop | "act": ?"(send|ask)"&codex&old notes | tell codex and old notes in claude the tests passed
agents | shop | "from": ?"Claude"&Codex | give Codex what Claude just said
agents | shop | "act": ?"(read|status)" | what did the billing one say | His agents, latest first: "Billing" (Claude, done); "Roblox" (Claude, working)
agents | shop | "act": ?"ask"&Codex | Ask Codex what broke the build.
agents | shop | "act": ?"ask"&Grok | ask Grok Bot what's new on X
agents,none | shop | "act": ?"(status|show)"/"do": ?"answer"&billing&roblox | what are my agents doing right now | His agents, latest first: "Billing" (Claude, done); "Roblox" (Claude, working)
agents | shop | "act": ?"watch"&roblox | tell me when the Roblox one is done | His agents, latest first: "Billing" (Claude, done); "Roblox" (Claude, working)
agents | shop | "act": ?"ask"&research | ask the research bot if the tests passed | His agents, latest first: "Research" (Grok Bot, done)
agents,none | shop | "act": ?"(status|show)"/"do": ?"answer"&billing | who is waiting for me | His agents, latest first: "Billing" (Claude, waiting for him)
habits | shop | "act": ?"routine"&stream mode&obs&twitch | when I say stream mode, open OBS and open Twitch
habits | shop | "act": ?"drop"&twitch | take Twitch out of stream mode | Routines: stream mode (open OBS, open Twitch)
habits | shop | "act": ?"keep"&chill mode | remember what I just did as chill mode
habits | shop | "act": ?"schedule"&weekdays&0?9:00 | every weekday at 9 open my calendar and read me the first thing
habits | render | "act": ?"watch"&"(gone|shows|title|changes|idle|closes|id|ends)" | tell me when the render is done
habits | board | "act": ?"watch"&"above"&"number" | Let me know when the price is above 60.
habits | render | "act": ?"watch"&"shows": ?"[^"]*uploaded&twitch | As soon as it says Uploaded, open Twitch.
habits | chat | "act": ?"watch"&"writes": ?"Sam | When Sam writes, read it to me.
habits | render | "act": ?"watch"&"then": ?"[^"]*archive | When the export is finished, press archive.
habits | render | "act": ?"watch"&"closes": ?true | tell me when that window closes
habits | chat | "act": ?"unwatch"&Sam | stop watching for Sam | Watching for: Sam writes
habits,none | shop | "act": ?"schedule"&daily/"do": ?"timer"&18:00&daily | Remind me at six in the evening every day to feed the dog
habits | shop | "act": ?"run"&stream mode | run stream mode | Routines: stream mode (open OBS, open Twitch)
habits | chat | "act": ?"watch"&"(writes|changes|shows)" | give me a shout if anybody answers in here
habits | shop | "act": ?"schedule"&"in": ?20 | open the mail site in twenty minutes
teach | mail | "do": ?"teach" | Watch me do this: send the weekly report to Sam
teach | mail | "do": ?"teach" | let me show you how to file an invoice
teach | mail | "do": ?"teach" | Watch me do this real quick.
guide | mail | "goal" | Show me how to turn on dark mode here.
guide | shop | "goal" | teach me how to export my orders here
guide | mail | "goal" | how do I change my picture here
guide | shop | "where" | where is the export button
guide | mail | "goal" | walk me through setting up two factor
reader | error | "about": ?"error" | What is this error and how do I fix it?
reader | art | "do": ?"page"&"about": ?"sum" | Can you sum this page up for me please
reader | art | "about": ?"change" | What changed since I last looked?
reader | art | "about": ?"marked" | Explain the part I marked
reader | pdf | "do": ?"page"&pets? | What does this contract say about pets?
reader | pdf | "do": ?"page"&deposit | How big is the deposit in this PDF?
reader | pdf | "do": ?"page"&cancel | when can I cancel according to this lease
reader,draw | art | "do": ?"page"/"about": ?"screen" | What is this page about?
reader | pdf | "do": ?"page" | How long until I get my deposit back? It is somewhere in here.
privacy | shop | "act": ?"forget"&(10|ten) min | Forget the last ten minutes.
privacy | shop | "act": ?"forget"&(hour|60 min) | forget everything I said in the last hour
privacy | shop | "act": ?"hide"&chase | don't look at chase.com
privacy | shop | "act": ?"have" | what do you know about me
privacy | shop | "act": ?"where" | what leaves this PC
privacy | shop | "act": ?"hide"&discord | never look at Discord
surf | art | "act": ?"no cookies" | Can you get rid of that annoying cookie banner please?
surf | art | "act": ?"zoom"&"out" | zoom out a bit
surf | art | "act": ?"zoom"&"in" | make the text bigger
surf | art | "act": ?"tab"&invoice | open the tab that has my invoice in it
strokes | board | "do": ?"drag"&"from": ?12&"to": ?11 | drag the studio card above the press text
strokes | board | "do": ?"drag"&"from": ?11&"to": ?(30|31) | move the first card to the done column
strokes,none | board | "slide": ?70/"do": ?"set"&"id": ?40&70 | put the brightness slider at 70
strokes | board | "select": ?"This board | select the sentence about the board being shared
strokes | board | "act": ?"right"&41 | right click the logo
strokes | board | "act": ?"hover"&(42|price) | hover over the price
strokes | excal | "act": ?"zoom"&"in" | zoom in on the board
strokes | excal | "do": ?"sketch"&"diagram" | draw a flowchart of our signup in here: email, code, name, done
strokes | excal | "do": ?"sketch"&"change"&cache | add a cache in front of the database | Your last diagram in Excalidraw: 'Web request'. A sketch with change changes it.
strokes | excal | "act": ?"pan" | move to a blank area
strokes | board | "file"&43/"file"&drop | drop the first of those files onto the attach button | {FOUND}
about | shop | "do": ?"answer"&(ollama|yes|llama) | does TerpPilot work with local models
about | shop | "do": ?"answer" | what model are you running on
about | shop | "do": ?"answer"&onlyterp | who made you
about | shop | "do": ?"answer"&(apache|open source) | is your code open, and under which licence
none | shop | "do": ?"(click|ask|fail)" | Change Theo's order to nine.
none | shop | "do": ?"click"&5 | Export everything.
none | shop | "do": ?"click"&17 | Delete the standing mat order.
none | shop | "do": ?"go"&github | Go to the vscode repository on GitHub.
none | shop | "do": ?"pc" | Turn the volume down a little and minimize this.
none | shop | "do": ?"answer"&(maya|lamp) | What is the first order in the list?
none | chat | "do": ?"set"&good morning | Write a message that says good morning, but don't send it.
none | shop | "do": ?"go"&(news.ycombinator|ycombinator) | open Hacker News and tell me the top story
none | art | "do": ?"answer"&(three|3) | How much was the first coffee?
none | tube | "do": ?"(pc|click)" | Pause the video
none | art | "do": ?"scroll" | Scroll down a bit
none | tube | "do": ?"click"&14 | Subscribe to this guy
none | shop | "do": ?"timer"&10 | Set a timer for ten minutes for the pasta.
none | shop | "do": ?"remember"&Biscuit | Remember that my dog is called Biscuit.
none | chat | "do": ?"set"&coming | reply to Sam that I'm coming
none | mail | "do": ?"click"&10 | open the mail from Priya
none | mail | "do": ?"(set|key)"&dentist | search my mail for the dentist
none | shop | "do": ?"(think|answer|ask)" | What should I eat tonight
none | tube | "do": ?"click"&18 | play the second video
none | tube | "do": ?"click"&15 | like this
none | shop | "do": ?"(menu|key|pc|click|tab|answer|look)" | close the other tabs
none | shop | "do": ?"undo" | undo that
none | shop | "do": ?"think" | what would be a good price for a walnut desk in Berlin and why
none | shop | "do": ?"open"&spotify | open Spotify
none | shop | "do": ?"feedback" | you talk way too fast, tell whoever builds you
none | form | "do": ?"set"&Ada&ada@ | put in Ada Byron, ada@byron.example
lists | shop | "act": ?"add"&milk&eggs | put milk and two eggs on my shopping list
lists | shop | "act": ?"read" | what is still on my to-do list
lists | shop | "do": ?"list"&notes&landlord | jot down in my notes that the landlord called
tweaks | shop | "do": ?"tweak"&"off" | stop Windows from showing me ads in the Start menu
tweaks | files | "do": ?"tweak"&(ending|extension) | I always want to see the file endings
programs | shop | "act": ?"install"&vlc | get VLC onto this PC for me
programs | shop | "act": ?"updates?" | do any of my programs need updating
programs | shop | "act": ?"remove"&zoom | take the Zoom program off my computer
media*,none | files | "do": ?"(media|ask)" | turn the second one into a gif
system* | shop | "act": ?"record"&"stop" | okay that's enough, end the recording | Recording the screen since 40 seconds
system* | tube | "act": ?"record"&"start" | capture this window for thirty seconds
media*,workers,chores | files | "do": ?"(media|work|chore)" | can you shrink these so they fit in an email
none* | files | "do": ?"(ask|fail)" | this video is sideways, fix it
draw* | shop | "do": ?"draw" | sketch out how the internet gets to my house
draw* | tube | "do": ?"draw" | put a circle around the subscribe button
draw* | shop | "do": ?"draw" | can you explain with a picture how a mortgage works
system* | shop | "do": ?"sys"&"output" | play the audio through my speakers instead
system* | shop | "do": ?"sys"&"act": ?"find" | where did I put that rental agreement
system* | shop | "do": ?"sys"&"clipboard" | what were the last few things I copied
system* | shop | "do": ?"sys"&"theme" | it's late, make all of Windows dark
system* | shop | "do": ?"sys"&"tidy" | my downloads are a mess, sort them out
system* | shop | "do": ?"sys"&"(snap|arrange)" | put Chrome on the left and Discord on the right
system* | shop | "do": ?"sys" | which program is eating all my memory
workers* | shop | "do": ?"work" | go find me three good dentists nearby while I keep working
workers* | shop | "do": ?"work" | have somebody look up how other shops price standing desks, no rush
listen* | tube | "do": ?"(listen|page)" | give me the short version of this video
listen* | tube | "do": ?"(listen|page)" | what did he say about the rent
bulk* | shop | "do": ?"each" | tick every order that is from Theo
bulk*,none | mail | "do": ?"(each|ask)" | get rid of all the mails in here
pickers* | chat | "do": ?"pick" | send along that invoice pdf from my downloads, but let me press send
pickers* | doc | "do": ?"pick" | store this under the name Budget draft in documents
agents* | shop | "do": ?"agent"&codex | have Codex take a look at the failing build
agents*,none | shop | "do": ?"agent"&(claude|codex)/"do": ?"ask" | get a second opinion from both Claude and Codex on this price
agents* | shop | "do": ?"agent" | anything new from my agents? | His agents, latest first: "Billing" (Claude, done); "Roblox" (Claude, working)
habits* | shop | "do": ?"habit" | wake me at seven tomorrow with my calendar
habits* | render | "do": ?"habit"&watch | ping me once this thing finishes
habits* | shop | "do": ?"habit" | whenever I say good night, close everything and mute the PC
habits*,none | shop | "do": ?"habit"/"do": ?"answer"&stream mode | what routines do I have | Routines: stream mode (open OBS, open Twitch)
teach* | mail | "do": ?"teach" | I'll do it once and you remember how
guide* | shop | "do": ?"guide" | I can't find where to change the currency, point me to it
guide* | mail | "do": ?"guide" | help me set up a signature step by step, I want to click myself
reader* | pdf | "do": ?"page" | does the lease let me sublet
reader* | art | "do": ?"page" | give me the main points of this article
reader*,draw* | error | "do": ?"page"/"do": ?"draw" | why did this crash
privacy* | shop | "do": ?"privacy" | delete what you heard since lunch
privacy*,none | shop | "do": ?"(privacy|ask)" | keep your eyes off my banking site
surf* | art | "do": ?"web" | the letters are too tiny
surf* | art | "do": ?"web" | go back to that tab with the invoice
strokes* | board | "do": ?"drag" | put the first card into done
strokes* | excal | "do": ?"sketch" | draw me the order process here: cart, payment, shipping
about* | shop | "do": ?"answer" | what are you called and who built you
none* | shop | "do": ?"click"&12 | mark Maya's order as done
none* | shop | "do": ?"(go|open)" | take me to YouTube
none* | shop | "do": ?"pc" | make it a bit louder
none* | shop | "do": ?"open" | start the calculator
none* | chat | "do": ?"set" | type that I'll be ten minutes late, but leave it unsent
none* | art | "do": ?"scroll" | go further down
none* | shop | "do": ?"answer" | how many pieces did Theo want of the cable tray
none* | tube | "do": ?"(pc|click)" | keep playing
none* | form | "do": ?"set"&(10|austria) | the country is Austria
none* | shop | "do": ?"click"&24 | show me the next page
space | shop | "do": ?"space"&"full" | what is eating up all the room on my drive
space | shop | "do": ?"space"&"free" | make some room on this computer
space | files | "do": ?"space"&"copies" | are any of my photos in here twice
space | shop | "do": ?"space"&"startup"&spotify&"off" | Spotify should not come up every time I switch the PC on
chores | files | "do": ?"chore"&"(small|jpg)" | get these pictures small enough for a mail
chores | files | "do": ?"chore"&"pdf" | make one PDF out of the pictures I marked
chores | shop | "do": ?"chore"&"empty bin" | throw out what is in the recycle bin for good
chores | shop | "do": ?"chore"&"bluetooth"&"off" | switch bluetooth off
follow | tube | "do": ?"follow" | do this video along with me, one bit at a time
follow | tube | "do": ?"follow" | I want to follow this tutorial, wait for me after every step
redpen | chat | "do": ?"check" | have a look over my message before I send it
redpen,reader | doc | "do": ?"check"/"marked" | are there any mistakes in what I wrote
papers | shop | "do": ?"papers"&deposit | what does my lease say about the deposit
papers | shop | "do": ?"papers"&insurance | which of my papers says when the car insurance runs out
papers | form | "do": ?"papers" | fill this in with the address from my registration letter
weather | shop | "do": ?"weather"&saturday | do I need an umbrella on Saturday
weather | shop | "do": ?"weather"&rome | how warm will it get in Rome tomorrow
agenda | shop | "do": ?"agenda"&friday | am I free on Friday afternoon
agenda | shop | "do": ?"agenda"&"next" | when is my next meeting
fixit | shop | "do": ?"fix"&"printer" | my printer just does nothing
fixit | shop | "do": ?"fix"&"(wifi|internet)" | the internet keeps dropping out, sort it out
fixit | shop | "do": ?"fix"&"sound" | I can't hear anything from this computer
fixit | shop | "do": ?"fix"&"slow" | this PC has become so slow, do something about it
tweaks | shop | "do": ?"tweak"&"off" | get rid of the tips and suggestions Windows shows me
programs | shop | "act": ?"update"&"all" | bring all my programs up to date
tunes | shop | "do": ?"play"&jazz | put on some quiet jazz
captions | shop | "do": ?"captions" | show live captions for what is playing
quiz | art | "do": ?"quiz" | test me on this page
backup | shop | "do": ?"backup"&documents&sun | copy my documents to drive E every sunday evening
meetings | shop | "do": ?"call"&"camera off" | turn my camera off in this call
meetings | shop | "do": ?"call"&"leave" | get me out of this meeting
tunes | shop | "do": ?"play"&taylor&"spotify" | play Taylor Swift on Spotify
pdfform | pdf | "do": ?"pdf"&"fill" | fill this form out for me, my name is Ada Byron
pdfform | pdf | "do": ?"pdf"&"sign" | put my signature on this
lesson | shop | "do": ?"lesson"&"make" | make a lesson out of what I just showed you, call it pay the invoice
lesson | shop | "do": ?"lesson"&"play" | play the lesson about paying the invoice
pins | shop | "do": ?"pin"&theo&late | whenever Theo Marsh comes up, remind me that he pays late
pins | error | "do": ?"pin"&(spend|path|folder) | leave a note on this error that the file is in the other folder
strokes | board | "act": ?"hold"&2 | keep the logo pressed for two seconds
strokes | files | "act": ?"pick" | select the first and the third picture
strokes | board | "act": ?"middle" | middle click the logo
agents | shop | "act": ?"brief"&codex&claude | brief Codex on what Claude did
agents | shop | "act": ?"check"&codex | check what Codex did
system | shop | "do": ?"sys"&"(doing|job)" | is my PC still busy with something
system | shop | "do": ?"sys"&"download" | how far is that download
system | shop | "do": ?"sys"&"(error|stuck)" | what was that error that just popped up
system | shop | "do": ?"sys"&"camera" | is anything using my camera
system,none | shop | "act": ?"snap"&"screen"/"act": ?"move"&"other" | put this window on my other monitor
draw | tube | "do": ?"draw"&"screen": ?"[^"]*left | draw a cat on my left screen
habits | shop | "act": ?"drop"&obs | stream mode should not open OBS any more | Routines: stream mode (open OBS, open Twitch)
none | shop | "do": ?"timer"&(6:30|06:30) | wake me up at half past six
none | shop | "do": ?"timer"&"(daily|every)" | an alarm for eight every morning please
media | doc | "small": ?true/"mb" | [es] Haz el vídeo más pequeño para poder subirlo | The file made last: intro take.mp4
system | shop | "act": ?"power"&lock | [es] Bloquea el ordenador
habits | render | "act": ?"watch" | [es] Avísame cuando termine el render
reader | pdf | "do": ?"page" | [es] ¿Qué dice este contrato sobre las mascotas?
media | doc | "cut": ?\\[ | [de] Schneide die Stelle von 1:10 bis 1:25 raus | The file made last: intro take.mp4
system | shop | "act": ?"tidy"&download | [de] Räum meinen Downloads-Ordner auf
habits | shop | "act": ?"schedule" | [de] Öffne jeden Morgen um neun meinen Kalender
listen | tube | "act": ?"jump"&"by": ?-30 | [de] Geh dreißig Sekunden zurück
draw | shop | "k": ?"arrow" | [fr] Dessine une grosse flèche vers le coin en haut à droite
system | shop | "act": ?"mic"&"mute" | [fr] Coupe mon micro
agents | shop | "act": ?"compare"&Claude&Codex | [fr] Demande à Claude et à Codex quel prix demander et compare leurs réponses
none | shop | "do": ?"click"&5 | [fr] Exporte tout
system | shop | "act": ?"theme"&dark | [pt] Coloca o Windows no modo escuro
media | files | "act": ?"zip" | [pt] Compacta esta pasta em um zip
workers | shop | "do": ?"work" | [pt] Manda um agente pesquisar mesas de escritório enquanto eu trabalho
reader | error | "about": ?"error" | [it] Che cos'è questo errore?
system | shop | "act": ?"brightness"&50 | [it] Metti la luminosità al 50 per cento
none | art | "do": ?"scroll" | [it] Scorri un po' più in basso
""".strip().splitlines()]
