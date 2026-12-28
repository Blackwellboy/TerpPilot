"""Orders that take something back, come in a list, or are not for now, and searches with a second thought in them. The phrases are from played users, not from real ones. No window, no model, no sound.

    python lab/users_route_test.py
"""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import reflex


def row(i, role, label, value=None): return dict(id=i, role=role, label=label, value=value, web=True, enabled=True, selected=None)
def tab(i, label, on=False): return dict(id=i, label=label, selected=on, role="TabItem")


class Page:
    """A video on YouTube, with three tabs open."""
    at, url = dict(window_id=1), "https://www.youtube.com/watch?v=abcdefg"
    tabs = [tab(20, "Home / X"), tab(21, "A song - YouTube", True), tab(22, "Hacker News")]
    body = [row(1, "Hyperlink", "Home"), row(2, "Hyperlink", "Explore"), row(3, "Edit", "Search"), row(4, "Button", "Share"), row(5, "Button", "Christian"), row(6, "Button", "Contracts"), row(7, "Button", "Direct Messages"), row(8, "Button", "Stationery")]
    def tap(self): pass


class Desktop:
    seen = {}
    def has(self, name): return name in ("discord", "calculator", "spotify", "notepad", "word", "excel", "steam")
    def running(self, name): return dict(window_id=77, id=77) if name == "calculator" else None
    def elsewhere(self, pick, here=None): return None


def does(text):
    """What is done at once, one after the other, up to the first thing that is for the model."""
    out = []
    for p in reflex.parts(reflex.gist(text)):
        r = reflex.find(p, Page(), desktop=Desktop())
        if not r:
            return out + ["model"]
        out.append(f"{r.kind} {r.name}")
    return out


MODEL = [
    # the second verb is no new start: it is the opposite, or a condition, or one more thing
    "close Notepad, don't close the calculator", "Close Discord. Don't close the calculator.", "Close Notepad. Do not close the calculator.", "close Steam, please don't close the calculator", "Close Discord, never close the calculator.",
    "open Spotify don't open Discord", "turn it down, don't turn it up", "go back don't go home", "click Explore instead of click Home", "open Discord before you open Spotify", "open Word when I open Excel", "open Discord or open Spotify",
    "Open Word, open Excel, open Spotify", "open Discord open Spotify", "Close Discord, close Spotify, close the calculator.", "Open Word, open Excel and open Spotify", "click Home click Explore",
    "can you open Discord, can you close the calculator", "Can you save this, can you close the calculator", "could you mute it, could you open Spotify",
    # taken back further on
    "close the calculator and open Discord, wait no, don't close the calculator", "Close this tab and go to Hacker News, no wait, don't close the tab", "mute it and open Discord, actually don't mute it",
    "turn the volume to eighty and open Spotify, no make that twenty", "open Discord and open Spotify, scratch that, just Spotify", "close this tab and open Spotify actually no don't do any of that",
    "close the tab and open Discord, never mind, keep the tab", "search for cats, no, dogs, and open the first one",
    # all of it is for later
    "Set a timer for twenty minutes for the pasta, not now", "Set a timer for ten minutes for tea not now please", "Remind me in an hour to call Sam, not now.",
    "open Netflix and turn the volume to 40 when I say movie night", "mute it and close this tab every night at eleven", "open Discord and turn the volume to 30 whenever I say stream mode", "open Netflix and turn the volume to 40, call that movie night",
    # what stands in front is no chatter
    "Don't do it yet. Close the calculator.", "Don't do anything yet. Close this tab.", "Wait until I say go. Close the calculator.", "Hold off for a second. Close this tab.", "Not yet. Close the calculator.", "Under no circumstances. Close the calculator.",
    "Only if I say go. Close this tab.", "If you see the warning. Close the calculator.", "If you can see the button. Click Share.", "Hey TerpPilot, in five minutes. Close this tab.", "Well, unless I say otherwise. Close the calculator.", "A bit later. Close this tab.",
    "If my mom calls. Close the calculator.", "In ten minutes. Turn the volume to fifty.", "When I'm done eating. Close the calculator.", "At six o'clock. Turn the volume to fifty.", "Until I come back. Mute it.",
    'Here is an example. "Close this tab."', 'The exact words were. "Open Discord."', 'Not a command. "Close the calculator."',
    '"Close this tab."', 'Open Discord. "Close this tab."', "Open Discord. “Close this tab.”", "Open Discord. 'Close this tab.'",
    'Open Disc. "Open Discord."', 'Close this tab. "Close this tab."', 'Search for cats. "Close this tab."',
    "And then my boss goes. Close the calculator.", "He was like. Open Discord.", "For example. Close the calculator.", "I didn't say. Close the calculator.",
    "no full screen", "no full screen please", "okay no full screen", "no scrolling", "no mute", "no alarm tomorrow at 7", "no timer for ten minutes",
    # names of his own things, even with a change of language halfway through
    "search mis correos for the dentist invoice", "search for invoice en mi correo", "search my correo for dentist", "search in mis files for contrato", "search for contrato en mis archivos",
    "search in my mensajes for recibo", "search for payslip en mis emails", "search en mi carpeta de trabajo for nómina", "search correo en Gmail for the rent",
    "search mis fotos for dentist", "search en mi computadora for the receipt", "search mi Gmail for bills", "search my Gmail for bills",
    # searches
    "search the files on my laptop for payroll", "search the documents in my downloads for invoices",
    "search for lunch spots on Maps", "search Maps for a pharmacy",
    "Search for bread recipes later", "Google train times later please", "Close the calculator and open Spotify later.",
    "Search for payroll in my files later today", "Search for a timeout in the logs later tonight", "Search for bread recipes later this afternoon, please.",
    "Close the calculator and open Spotify later today.", "Close the calculator and open Spotify later this evening, thanks.",
    'Search for "payroll" in my files later this morning.',
    "Search for cats. Please don't.", "Google the concert, please do not do that.", "Search YouTube for cats only if I say go", "Search for cats unless I say stop", "Google train times when I say go",
    "Search for cats only if you see the warning.", "Google train times only when the tab opens.",
    "search for cats, I mean dogs", "Search for Bitcoin, no, Ethereum.", "Search for Bitcoin. No wait, Ethereum.", "search for cats, scratch that, dogs", "search for cats, never mind", "google best pizza in Miami no wait Tampa", "Search YouTube for dinosaurs. No, sharks.",
    "Search for a used thinkpad on eBay.", "search eBay for a used thinkpad", "search Wikipedia for Alan Turing", "Search my downloads for the invoice.", "search the logs for timeout", "search online for tailwind templates",
    "Google the error on my screen.", "google this error message", "google the error I just got", "google the selected text", "google my clipboard", "Search for Bitcoin in a new tab.", "google sol price in another tab", "search in a new tab for figma plugins",
    "Search for the field trip form and print it", "search youtube for lofi and turn down the volume", "search for solana and close this tab", "search for sol, then close the youtube tab",
    # second wave: taken back with other words, at the end of two orders. Closing it first would be too late to listen
    *(f"close the calculator and open Discord{x}" for x in (", just kidding", " just kidding", ", cancel that", ", stop", " on second thought don't", ", on second thought leave it", ", keep the calculator", ", hang on, leave it open", ", hold on", " oh wait leave it open", ", ah leave it open", ". Oops, not that.")),
    "no full screen, thanks", "Search for Rome or rather Milan", "search for cats, okay", "search for cats, that's it", "Search for cats. Stop.", "search bing for cats", "search mail for invoice",
    # and more that is no chatter in front
    "In a bit. Close the calculator.", "Soon. Close the calculator.", "On Friday. Open Discord.", "On weekdays. Open Discord.", "Next week. Open Discord.", "Each evening. Open Discord.", "In case it rains. Open Discord.", "At the end of the video. Close this tab.",
    "Repeat after me. Close the calculator.", "Say I say party. Open Discord.", "Let's say he calls. Close the calculator.", "I don't want you to do this. Close the calculator.", "You should never do this. Close the calculator.", "As he said. Close the calculator.",
    "go to to-do", "start recording", "start YouTube",
    # taken back at the very end
    "Search receta de arroz, mejor no", "search for tickets, olvídalo", "search for train fares, déjalo", "close the calculator and open Discord, mejor no",
    "pause the video, never mind", "turn the volume to fifty. No. Stop.", "mute it, no, don't", "open Discord, actually no", "close the calculator... forget it",
    "open my downloads folder in Chrome", "open my downloads folder on OneDrive", "open the Documents folder on this page", "show me my pictures from Friday", "open my music", "click the Videos folder",
    # another name, not another spelling
    "Click Christina", "Open Contacts"]
AT_ONCE = {
    "Open my Downloads folder": ["app downloads folder"], "Can you open the Documents folder?": ["app documents folder"], "show me my music folder please": ["app music folder"], "go to the Pictures folder": ["app pictures folder"],
    # he stops and begins again with the same words
    "google error, uh google error 0x80070005": ["site google results for error 0x80070005"], "search for Drop the, um, search for Drop the Mic": ["search results for drop the mic"], "volume to... volume to forty": ["pc volume 40"], "open Word... open Excel": ["app word", "app excel"],
    "set a timer for ten minutes, um, set a timer for ten minutes and mute it": ["timer 10 minutes", "pc mute"],
    "go to the, um, go to the Hacker News tab": ["tab Hacker News"], "open Spotify, no, open Discord": ["app discord"], "open Spotify, I mean open Discord": ["app discord"], "click Home, sorry, click Explore": ["click Explore"], "open Disc, open Discord": ["app discord"],
    "like, uh, um, scroll, scroll down a bit": ["scroll scrolled down"], "scroll down scroll down": ["scroll scrolled down"], "search for the, um, search for rainy piano": ["search results for rainy piano"], "can you open the, can you open Discord": ["app discord"], "can you, uh, can you scroll down": ["scroll scrolled down"],
    "Could you open Discord? Could you open Spotify?": ["app discord", "app spotify"], "Open Word. Open Excel. Open Spotify.": ["app word", "app excel", "app spotify"], "Close the calculator and open Discord": ["close calculator", "app discord"],
    "open notepad and type \"no wait\"": ["app notepad", "model"], "Open Hacker News and tell me the top story": ["tab Hacker News", "model"], "open Discord and tell me when Sam writes": ["app discord", "model"], "open Discord and tell me if I have messages": ["app discord", "model"],
    "mute the video and unmute it in five minutes": ["pc mute", "model"], "open Discord and turn it down a bit": ["app discord", "pc quieter"],
    "Don't worry. Close the calculator.": ["close calculator"], "My ears hurt. Turn it down.": ["pc quieter"], "Before I forget. Set a timer for ten minutes.": ["timer 10 minutes"], "When you get a chance. Open Discord.": ["app discord"], "If you don't mind. Turn it down.": ["pc quieter"],
    "When you have a moment. Open Discord.": ["app discord"],
    "By the way. Open Discord.": ["app discord"], "While we're at it. Open Discord.": ["app discord"], "Okay he's asleep. Turn the volume to ten.": ["pc volume 10"], "My kid keeps yelling at it. Open Discord.": ["app discord"],
    "launch Discord": ["app discord"], "Open You Tube": ["tab A song - YouTube"], "Open Discord please dear": ["app discord"], "Set a timer for ten minutes for the tea please dear": ["timer 10 minutes, for tea"], "No, full screen.": ["full full screen"], "no, pause it": ["pc pause"], "no louder": ["pc louder"], "no, the home button": ["click Home"], "exit full screen": ["unfull normal size"],
    "Close this tab. Close this tab.": ["pc close tab"], "Next song. Next song.": ["pc next"] * 2, "Louder. Louder.": ["pc louder"] * 2,
    "Open Discord. Close this tab.": ["app discord", "pc close tab"],
    'Search for "Close this tab."': ["search results for Close this tab."], 'Search for "Cats Only If You See the Warning"': ["search results for Cats Only If You See the Warning"],
    "Search for lofi hip hop. Thank you for watching.": ["search results for lofi hip hop"], "Search for lofi hip hop. Bye.": ["search results for lofi hip hop"], "Pause. Thank you for watching.": ["pc pause"], "Search for thank you for watching.": ["search results for thank you for watching"],
    "Search for the um the dinosaur song": ["search results for the dinosaur song"], "Direct massages.": ["click Direct Messages"], "Stationary": ["click Stationery"], "Christian": ["click Christian"]}
AT_ONCE |= {
    # chatter in front that only looks like a condition
    "Like I said. Open Discord.": ["app discord"], "That's not what I said. Open Discord.": ["app discord"], "This Friday is my birthday. Open Discord.": ["app discord"], "Everybody is asleep. Turn it down.": ["pc quieter"], "I don't want this. Close the calculator.": ["close calculator"],
    "hey can you hear me, can you open Discord": ["app discord"], "close the calculator and open Discord, thanks": ["close calculator", "app discord"],
    "start Word": ["app word"], "start up the calculator": ["app calculator"], "fire up Discord please": ["app discord"], "open Discord and start Spotify": ["app discord", "app spotify"],
    'Search for "Please Don\'t"': ["search results for Please Don't"], 'Search for "If I Say Go"': ["search results for If I Say Go"],
    'Search for "See You Later"': ["search results for See You Later"],
    'Search for "Later Today"': ["search results for Later Today"], 'Search for "See You Later Tonight"': ["search results for See You Later Tonight"],
    "Search for 28 Weeks Later": ["search results for 28 weeks later"], "Search for later life insurance": ["search results for later life insurance"],
    "search here for refund": ["search results for refund"], "google search cats": ["site google results for cats"], "google search for cats": ["site google results for cats"], "google for cats": ["site google results for cats"], "google search console": ["site google results for search console"], "No. Full screen.": ["full full screen"]}
for x in ("hold on by wilson phillips", "leave the door open", "keep the faith", "just kidding rowling", "oops I did it again", "that's it I'm done", "Yeah Yeah Yeahs", "stop",
          "mejor no", "olvídalo", "show and tell", "plug and play drivers", "pause and play icons", "pause and play buttons", "point and click games", "no country for old men", "No Doubt", "love actually trailer", "sorry by justin bieber", "never mind by nirvana", "wait wait don't tell me podcast", "Actually Romantic", "i mean it lyrics", "salt and pepper",
          "If Only", "Please Don't Go", "If I Say Go", "Don't Look Up", "28 Days Later", "copy and paste in vim", "the web summit", "cats or dogs", "new tab page extension", "this is america", "the error function", "mi gente", "receta de chilaquiles"):
    AT_ONCE["Search for " + x] = ["search results for " + x.lower()]
AT_ONCE |= {"Search the web for free icon packs.": ["site google results for free icon packs"], "search Amazon for a used thinkpad": ["site amazon results for a used thinkpad"], "search for lofi and play the first one": ["search results for lofi", "model"]}

bad = [(t, got, "should be for the model") for t in MODEL if (got := does(t)) != ["model"]] + [(t, got, "should be", want) for t, want in AT_ONCE.items() if (got := does(t)) != want]
# what add-ons are asked with, and that nobody asks them when all of it is taken back
for said, want in {"install, uh install VLC": "install VLC", "uninstall, um, uninstall Spotify": "uninstall Spotify", "add an event... add an event called dinner on Monday at 8": "add an event called dinner on Monday at 8", "did I install, uh, install VLC": "did I install install VLC"}.items():
    if reflex.smooth(said) != want: bad.append((said, reflex.smooth(said), "should be", want))
for said in ("watch me do this, never mind", "switch the sound to my headphones, no, don't", "Install VLC. No, wait.", "add an event Friday titled budget review, scratch that"):
    if not reflex.TAKES_BACK.search(said): bad.append((said, "is not taken back"))
for said in ("play Never Mind", "never mind", "No. Stop.", "tell Sam I said no", "stop, please", "note to self: say never mind", 'type "yes, never mind"'):
    if reflex.TAKES_BACK.search(said): bad.append((said, "takes nothing back"))
# a page can have a folder of that name too, such as Google Drive: "my" is his own on this PC, else somebody has to look which one he means
drive = Page()
drive.body = [row(1, "Hyperlink", "Downloads")]
for said, want in {"Open my Downloads folder": "app", "Open the Downloads folder": None, "Go to the Pictures folder": "app"}.items():
    got = reflex.find(said, drive, desktop=Desktop())
    if (got and got.kind) != want: bad.append((said, "on a page with Downloads", got, "should be", want))
for alias in ("has", "titled"):
    desk = Desktop()
    setattr(desk, alias, lambda name: name == "downloads folder")
    for label, said, want in (("Downloads", "My bad, open the Downloads folder", None),
                              ("Downloads (Google Drive)", "Open the Downloads folder", None),
                              ("Downloads", "Open my Downloads folder in Chrome", None),
                              ("Downloads", "Open the Downloads folder on this page", None),
                              ("Downloads", "Open my Downloads folder", "app"),
                              ("Downloads folder", "Open the Downloads folder", "click")):
        drive.body = [row(1, "Hyperlink", label)]
        got = reflex.find(said, drive, desktop=desk)
        if (got and got.kind) != want: bad.append((said, alias, label, got, "should be", want))
for b in bad:
    print("WRONG", *b)
print(f"{len(MODEL) + len(AT_ONCE) - len(bad)} of {len(MODEL) + len(AT_ONCE)}")
sys.exit(bool(bad))
