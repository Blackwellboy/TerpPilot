"""What simulated users said to stop a job, to be quiet and to hold on, and the words beside it that must not. No window, no model, no sound.

    python lab/users_stops_test.py
"""
import sys, time
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import tongue, words
bad = n = 0


def ok(what, good, got=""):
    global bad, n
    n += 1; bad += not good
    if not good: print("FAIL", what, got)


def off(text, doing="write a long letter to the landlord", asked=False): return words.called_off(text, doing, asked)


# the job ends, and nothing is left to do
STOPS = """S-s-stop!|S-stop.|St- stop|sto stop|Sto- stop it|C-cancel that|c-c-cancel|n-never mind|s... stop
stop i said stop|Stop, I said stop.|never mind never mind|forget it forget it|wait a second stop|Wait a second, stop|can you can you stop|okay that's enough stop|for god's sake stop|stop okay|abort abort|Stop, okay?
Halt! Stop!|halt stop|halt halt|fucking stop|holy shit stop|oh shit stop|what the fuck stop|jesus christ stop|damn it stop|for fuck's sake stop|oh my fucking god stop|just fucking stop it|can you fucking stop|fucking cancel that|bruh stop|ayo stop
Computer, stop!|Hey computer, stop.|Omg stop!|Omg no, stop!|Oh my goodness, stop!|Ew, stop.|Argh, stop!|But stop!|hmm, never mind|hm never mind|eh forget it|you know what, never mind|okay you know what stop|I mean stop|so like stop
Stop dear|Stop it dear|Please stop dear|Stop love|Stop mate|Never mind dear|Cancel that dear|You can stop now dear|Stop, dear.|Stop thank you very much|stop stop|Stop|stop bro|stop whatever you're doing
Stop. Thank you for watching.|Cancel it. Thanks for watching!|Stop. Okay.|Stop. Yeah.|Never mind, mom.|Never mind, sorry.|Never mind, my bad.|Stop, you idiot!|Stop, damn it!|Stop, for God's sake!
What are you doing? Stop!|What is it doing? Stop!|What the hell are you doing? Stop!|I changed my mind. Stop.|Okay, that's enough. Stop.|Enough. Stop.|I don't like this at all. Stop!
that's the wrong folder stop|no that's wrong stop|That's the wrong one stop|that's not it stop|That's wrong, stop!
Hold on.|Hang on.|Hang on, hang on.|no hang on|hold on a second|Hold on one second.|hang on a sec|Hold on a minute.|Wait a second.|one sec|Give me a second.|Hold on, someone's at the door.|Hold on, let me check something.
No, no, no!|wait wait wait|Whoa whoa whoa!|No, don't!|Don't!|That's enough.|Quit it.
let's stop|Okay, let's stop here.|let’s stop now|can we stop|Can we stop this?|I'd like you to stop|thank you, stop|thanks but stop|Got it, stop.|it's fine, stop|It's okay, never mind.|Seriously, stop!|listen, stop|excuse me, stop|bloody hell stop|For goodness' sake, stop!|good grief, never mind|cool, you can stop|woah stop|woah woah woah
Stooop!|stoooop it|stahp|emergency stop|stop there|You can stop there.|stop everything you're doing|Stop thinking.|abort mission|stop right now I mean it|Stop. I'm serious.|stop, my mistake|my mistake, stop|My bad. Never mind.|never mind, all good|Never mind, it's fine.|great, stop|No more, stop.|wrong, stop
you're doing it wrong stop|You're in the wrong folder, stop!|what are you doing stop|I don't want this anymore, stop|stop no don't|okay knock it off|cut it out|nope nope nope|do not do that|don't continue|Don't keep going.|You don't have to do that anymore.|I want to cancel that|let's cancel that|call it off|scrap that|scrap it|ignore that|Ignore what I said.|Forget what I just said.
cancel the task|Stop this job now.|cancel my request|cancel what you're doing|abort this|hold up|hold up a second|gimme a sec|shut up and stop|Be quiet and stop.|Shut up, stop!|stop talking and stop it|stop and listen to me|just stop and listen|stop and wait|Stop, wait.""".replace("\n", "|").split("|")
# the job ends, and the reason goes on like it does behind a comma
WHY = {"stop you're deleting my essay": "you're deleting my essay", "stop it it's deleting my essay": "it's deleting my essay", "stop I need those files": "I need those files", "wait stop I still need that": "I still need that", "stop that's my essay": "that's my essay",
       "never mind i'll do it later": "i'll do it later", "Never mind I found it.": "I found it.", "Forget it I'll call them.": "I'll call them.", "stop don't send it": "don't send it", "stop please I made a mistake": "I made a mistake", "stop stop stop i didn't mean that": "i didn't mean that",
       "stop he's still typing": "he's still typing", "never mind he found it": "he found it", "stop we don't need it": "we don't need it", "stop you deleted it": "you deleted it", "stop and be quiet": "be quiet", "stop and shut up": "shut up", "stop because it's wrong": "because it's wrong", "Stop that's prod!": "that's prod!", "no stop don't do that": "", "cancel it I changed my mind": "I changed my mind", "Stop. Open YouTube.": "Open YouTube.", "Cancel that and go home": "go home", "stop, that's my essay": "that's my essay"}
# nothing of it is a stop
NOT = """stop sign|look up what a stop sign means|don't stop|please don't stop|stop the music|I said stop the music|fucking stop the music|holy shit stop the video|stop the timer|can you stop the timer|press cancel|click cancel|I can't stop laughing|Should I stop?
stop and think about it|Stop at row ten|stop when the tests are done|Stop when you're done|stop loss at 40|Stop hitting your brother|stop reading chat|stop everybody from leaving|Type never mind.|The note should say: stop.|Write to Sam: what are you doing? Stop!
If it's not working, stop.|If it's not working. Stop.|Wait for it to load, then stop.|Never mind, keep going.|never mind keep going|Never mind the noise and add a lamp.|never mind don't stop|forget that I said tomorrow and add the lamp|cancel the order for Priya|cancel my alarm|cancel my dear friends list
Hold on, add the lamp too.|Hold on to that file.|hold on just open discord|Hold on, I want the other one.|No wait, make that four.|No, the other one.|no no the other one|No problem.|don't worry|Wait for it to load.|that's the wrong bus stop|what the fuck is this|One minute.|One second.|T-shirt|e-mail Sam|search for t-test
that's enough salt|that's enough for five people|that's enough lamps, add a chair|no no no worries|no no it's fine|no no no it's okay|no no go ahead|no wait keep going|stop you at the station|I'll stop you at the station|stop you from falling|let's stop by the store|let's stop at five|let's not stop|let's stop the video|can we stop at the store|can we stop the music
it's fine|it's fine keep going|thank you|Got it, keep going.|cool stop motion video|listen to stop this train|look up stop|look stop signs up|emergency stop button|stoop down|the front stoop|abort the download|abort that download|cancel my request for leave|cancel the job interview|ignore that email|ignore what I said about the title|scrap that paragraph|cut it out of the picture|knock it off the list
you're in the wrong folder|you're wrong about that|my mistake, make it Tuesday|wrong, it's Tuesday|I don't like red, make it blue|I don't want it to stop|I don't want you to stop|do not do that part|don't continue the list with letters|you don't have to do that one|I want to cancel that order|call that office|hold up the sign|hold up add milk|gimme the news|stop my music please|stop she wolf|wait wait make it four|don't you dare stop|no no don't stop|that's my stop|Next stop Berlin
Actually, make it six instead.|open discord|never mind the raincoat""".replace("\n", "|").split("|")


def english():
    tongue.use("en")
    for t in STOPS: ok(f"{t!r} does not stop the job", off(t) == "", off(t))
    for t, rest in WHY.items(): ok(f"{t!r}: a stop, and {rest!r} behind it", off(t) == rest, off(t))
    for t in NOT: ok(f"{t!r} stops the job", off(t) is None and not words.is_stop(t), off(t))
    for t in ("S-s-stop!", "stop i said stop", "s-stop scrolling", "fucking stop", "Stop dear"): ok(f"{t!r} does not end the scrolling", words.is_enough(t))
    for t in ("hold on a second", "No, no, no!", "That's enough.", "Stop sending it."): ok(f"{t!r} with a question open is left to those who take the answer", off(t, "send an email to the school", True) is None)
    # what is to stop is what is running
    for t, doing in {"stop deleting my files": "delete the old files", "stop deleting": "delete the old files", "stop uninstalling Steam": "uninstall Steam", "stop installing": "install VLC", "Stop printing.": "Print the recipe ten times", "Stop the printing.": "Print the recipe ten times",
                     "Can you stop printing?": "Print the recipe ten times", "Stop typing.": "Write an essay about photosynthesis", "Stop sending it.": "Send an email to the school", "cancel the cleanup": "clean up my downloads", "stop cleaning up": "clean up my downloads", "stop moving my files": "clean up my downloads",
                     "Cancel the push.": "push the release to main", "stop pushing to main": "push the release to main", "Stop the upload.": "upload the build to the server", "Stop clicking.": "fill in the timesheet", "You can stop reading.": "read me the contract", "Hey, stop printing!": "Print the recipe ten times"}.items():
        ok(f"{t!r} does not stop {doing!r}", off(t, doing) == "", off(t, doing))
    for t, doing in {"stop the music": "play some music and fill in the form", "stop reading chat": "fill in the form", "Stop drawing.": "fill in the form", "stop the timer": "set a timer for ten minutes and open Discord", "cancel the download": "fill in the form", "Cancel the order for Priya.": "fill in the form",
                     "stop scrolling": "fill in the form", "stop sending me notifications": "send an email to the school", "stop printing receipts for Sam": "fill in the form", "stop printing": "", "don't stop printing": "print the recipe", "stop playing": "fill in the form"}.items():
        ok(f"{t!r} stops {doing!r}", off(t, doing) is None, off(t, doing))
    # quiet, and what stands behind it
    for t, rest in {"be quiet and open YouTube": "open YouTube", "Stop talking and open the calculator.": "open the calculator.", "Quiet mode. Open Discord.": "Open Discord.", "shut up and pause the video": "pause the video", "you can talk again and open YouTube": "open YouTube", "shut up and skip this song": "skip this song",
                    "don't say anything just mute my mic": "just mute my mic", "shut up and stop": "stop", "be quiet": "", "will you shut up": "", "would you please be quiet": "", "Quiet!": "", "quiet please": "", "turn on quiet mode": "", "don't speak": "", "no talking please": "", "shut up mom's calling": "", "be quiet to save battery": "", "stop talking to me": "", "Be quiet but keep doing what I say, I'm on a call": "", "be quiet please": "", "stop talking for a while": "", "stay quiet until I'm done": "", "shut the fuck up bro": "", "shut up bro": "", "Quiet mode.": "", "be quiet for ten minutes": ""}.items():
        ok(f"{t!r}: quiet, and then {rest!r}", words.mode(t) == ("loud" if "again" in t else "hush") and words.besides(t) == rest, (words.mode(t), words.besides(t)))
    for t in ("shut up Kyle", "be quiet guys I hear footsteps", "be quiet he's close", "keep quiet they can hear us", "stop talking shit", "don't talk to me like that", "will you shut up Kyle", "shut up mom", "stop talking to him", "don't say anything to Anna", "don't talk with your mouth full", "turn on quiet mode in discord", "quiet cafe", "don't speak German to me", "hush puppies recipe", "is quiet mode on", "don't talk about it"): ok(f"{t!r} is for somebody else", words.mode(t) is None, words.mode(t))
    for t in ("stop being quiet", "turn quiet mode off", "exit quiet mode", "no more quiet mode", "switch off quiet mode"): ok(f"{t!r}: it may talk again", words.mode(t) == "loud", words.mode(t))
    for t in ("hold on I need to take this", "give me a sec I need to take this", "hold on I need to go to the bathroom", "hang on I need to get the door"): ok(f"{t!r} holds", words.mode(t) == "hold", words.mode(t))
    for t in ("hold on I meant Tuesday", "hold on I also need milk", "hold on there's a typo in the title", "hold on the date is wrong", "hold on I need to add a chair"): ok(f"{t!r} goes on with the job", words.mode(t) is None and off(t) is None, words.mode(t))
    # a moment for somebody else, and an order behind a "hold on"
    for t in ("hold on just open discord", "hold on just mute me", "hold on I need you to mute discord", "hold on I want you to pause the music", "one second just pause it", "Hold on, I want the other one.", "Hold on, the other tab.", "Wait, hold on, this is the wrong page.", "Hang on, I have a question."): ok(f"{t!r} puts him on hold", words.mode(t) != "hold")
    for t in ("hold on", "hang on", "hold on a second", "hold on I gotta pee", "hold on somebody's at the door", "Hold on one sec, somebody's at the door.", "hold on let me heal", "hold on my game crashed", "give me a sec I'm healing", "Hold on, I gotta take this.", "Just a second.", "brb"): ok(f"{t!r} does not hold", words.mode(t) == "hold", words.mode(t))


OTHERS = dict(
    de=("Es reicht|Reicht schon|Hör auf zu schreiben|Hör bitte sofort auf damit|Jetzt hör aber auf|Bitte sofort anhalten|Nein, halt sofort an|Brich das Ganze ab|Hör auf zu klicken|Hör auf zu scrollen|Nicht weiterklicken|Stopp amal|Lass des sein|Na bitte, brich des ab|Hör uf demit|Lah das sii|Hör bloss auf|Bitte hör endlich auf damit|Hören Sie bitte sofort auf|Nein, nein, sofort stoppen|Es reicht jetzt wirklich|Geh, hör auf damit|Heast, stopp|Aufhörn, sofort|Hör um Himmels willen auf|Alter stopp|Mensch, hör auf|Das reicht|nein nein nein stopp|nein stopp|nein halt|nein halt stopp|nee stopp|nein hör auf|nein lass das|nein abbrechen|nein bitte stopp|warte stopp|ja stopp|stopp nein|stopp warte|Ja, stopp!|Das ist falsch, stopp!|Falsch, stopp|Es reicht. Stopp!|Was machst du da? Stopp!|hoer auf|Stopp Mann|Oh nein stopp|Stopp. Vielen Dank.",
        "So ist gut|Genug|Halt ich für falsch|Halt ich für keine gute Idee|Halt du dich da raus|Halt das ist so|Halt dich fest|Der Bus hält nicht an|Ich hör gleich auf|Hör auf Anna|nicht aufhören|nein, nicht aufhören|Morgen, stopp|stopp die Musik|dann halt nicht|das ist halt so|Nein, das andere|Schließ das Fenster, stopp die Musik|Stoppschild|Hör nicht auf|Hör bloss nicht auf|Ich soll nicht weiterklicken|Hör nöd uf"),
    fr=("Non stop|Bon arrête là|Arrête d'écrire|Non arrête|Attends arrête|Ah non arrête|Mais arrête|Mais stop !|C'est bon arrête|Non mais arrête|Mais arrête ça|Oui, arrête.|Ouais arrête|Super, stop|C'est faux, arrête !|Qu'est-ce que tu fais ? Arrête !|Stop c'est bon|Arrête putain|Arrête donc ça !|Arrête-moi ça là !|Arrête ce que tu fais !|Arrête de cliquer !|Annule donc ça.|Non, stop tout de suite !",
        "C'est bon|Voilà|Ça ira|D'accord|On s'arrête là|Le bus s'arrête ici|On a fait du stop|N'arrête pas|Arrête pas|Non, n'arrête pas|Mais n'arrête pas|Arrête donc pas|N'arrête pas de cliquer|Arrête la musique|Non, l'autre"),
    es=("Quieto|Deja de escribir|Es suficiente|Párate|ya párale|que pares|para de una vez|olvídate|frena|alto ahí|Para tío|para wey|pará boludo|che pará|ok para|okay para|para, hombre|para, joder|Sí, para.|Vale, para.|Eso no es, para|Eso está mal, para.|¿Qué haces? ¡Para!",
        "Así está bien|Ahí|Ya está|Para eso está la lista|Para eso no tengo tiempo|Para eso no hace falta|Para eso no es necesario|Para no es problema|Sirve para todo|No para de llover|Con eso basta|para Ana|para el vídeo|no pares|No para|No, para mañana|Ay no, para Ana|eso no es para Ana|Sí, para Ana|no basta|para Juan"),
    pt=("Sim para|Para de escrever|Já chega|para mano|para cara|para, cara|ô para|tá, para|para, meu|Sim, para.|Beleza, para|Não é isso, para|tá errado, para|O que você está fazendo? Para!",
        "Tá bom|Está bom|Tá bom assim|Beleza|Para você está bom|Para você tá ótimo|Para isso não|Chega amanhã|Não para de chover|Não para|Não pare|para o cara do suporte|Sim, para a Ana|para a música|não cancela"),
    it=("Fermalo|Fermati un attimo|Ferma un secondo|Ferma tutto un momento|Ferma tutto subito|Fermati lì|Fermo lì|Smetti subito|Interrompi subito|Annulla subito|Blocca tutto|Stop un attimo|Smettila di scrivere|No fermati|No ferma|Aspetta fermati|Ah no fermati|Ma basta|Ma fermati|Va bene basta|Stop va bene|Uffa basta|Sì, basta.|Sì, fermati|È sbagliato, fermati!|Non quello, stop|Cosa fai? Fermati!",
        "Va bene così|Va bene|Può bastare|Il motore è fermo|Mi basta|Basta e avanza|Un attimo|Non fermarti|Non basta|No basta|Ma non fermarti|Non fermarti un attimo|Basta un attimo|Ferma la musica un attimo|Ferma la musica"))
REASONS = dict(de=("Stopp du löschst alles", "du löschst alles"), fr=("Arrête tu effaces tout", "tu effaces tout"), it=("Fermati stai cancellando tutto", "stai cancellando tutto"))


def others():
    for c, (some, none) in OTHERS.items():
        tongue.use(c)
        for t in some.split("|"): ok(f"{c}: {t!r} does not stop", off(t) == "", off(t))
        for t in none.split("|"): ok(f"{c}: {t!r} stops", off(t) is None and not words.is_stop(t), off(t))
        if c in REASONS: ok(f"{c}: {REASONS[c][0]!r}", off(REASONS[c][0]) == REASONS[c][1], off(REASONS[c][0]))
        for t in ("stop i said stop", "Stop the music"): ok(f"{c}: {t!r} in English", (off(t) == "") is (t[0] == "s"), off(t))
    for c, t in (("fr", "Arrête de parler"), ("fr", "Taisez-vous"), ("fr", "Tais-toi"), ("it", "Zitta"), ("it", "Sta zitto"), ("it", "Stai zitto"), ("it", "Smettila di parlare")): tongue.use(c); ok(f"{c}: {t!r} is not quiet", words.mode(t) == "hush", words.mode(t))
    for c, t in (("pt", "Peraí"), ("pt", "espera aí"), ("es", "aguantá un segundo")): tongue.use(c); ok(f"{c}: {t!r} does not hold, and does not stop a job", words.mode(t) == "hold" and off(t) == "", (words.mode(t), off(t)))
    tongue.use("en")


def passed_on():
    """The program keeps what stands behind "be quiet", and hands it on."""
    import app
    from types import SimpleNamespace as Fake
    for t, was, want in (("Be quiet and open YouTube", "", ("hush", "open YouTube")), ("be quiet", "", ("hush", "")), ("You can talk again and open YouTube", "hush", ("", "open YouTube")), ("shut up and stop", "", ("hush", "stop")), ("hold on a second", "", ("hold", "")), ("shut up Kyle", "", ("", "")), ("hold on just open discord", "", ("", ""))):
        s = app.Session.__new__(app.Session); s.mode, s.active, s.pending, s.turned, s.besides, s.terppilot, s.host = was, None, None, 0.0, "left over", Fake(roll=Fake(on=False)), Fake(addons={})
        s.silent_now, s.set_mode = lambda text: False, lambda to, *a, **k: setattr(s, "mode", to)
        dealt = s.moded(t, "typed"); ok(f"{t!r}: how it listens then, and what is left to do", (s.mode, s.besides) == want and dealt is (want[0] != was), (dealt, s.mode, s.besides))


def quick():
    """Long and odd words must not take long: this is asked while he speaks."""
    for t in ("no " * 60 + "stop the music", "thank you " * 40 + "x", "it's fine " * 40 + "x", "listen " * 40 + "x", "stop and be quiet " * 20 + "x", "be quiet and stop " * 20 + "x", "hold on the title is " * 20, "you're in the " * 15 + "wrong", "oh my god " * 30 + "x", "s s s s s s " * 20 + "x", "hold on " * 40 + "x", "stop you " * 30, "fucking " * 40 + "x", "that's enough " * 20 + "x", "what the fuck " * 20 + "y", "damn it " * 20 + "y"):
        at = time.perf_counter(); words.is_stop(t); off(t); words.mode(t); words.besides(t); took = time.perf_counter() - at; ok(f"{t[:30]!r}... takes {took:.2f} s", took < .5)


if __name__ == "__main__":
    english(); others(); passed_on(); quick(); print(f"{n - bad} of {n} right"); sys.exit(bool(bad))
