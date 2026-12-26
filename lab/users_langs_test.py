"""Short commands in German, French, Spanish, Italian and Portuguese, as simulated users said them: which English command each one is, and what only looks like one. No window, no model, no sound.

    python lab/users_langs_test.py

An empty list means that the planner gets every word as it was said. The words are in languages.toml, how they are compared is in tongue.py.
"""
import re, sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import reflex, tongue, words

SAID = {
    "de": {"stell einen Timer auf 10 Minuten und mach YouTube auf": ["set a timer for 10 minutes", "open YouTube"],
       # what a search took too much of, and its near twins,
          # what a search took too much of, and its near twins
        "such bitte auf YouTube nach Zwiebelrostbraten Rezept": ["search youtube for Zwiebelrostbraten Rezept"], "suche bitte nach Zwiebelrostbraten auf YouTube": ["search youtube for Zwiebelrostbraten"], "such mal Lofi auf YouTube": ["search youtube for Lofi"],
        "stell den Timer auf 10 Minuten für die Nudeln, 5 für die Soße": [], "erinner mich in 10 Minuten an den Anruf, erinner mich in 20 Minuten an den Tee": [], "stell den Timer auf 10 Minuten für die Nudeln, bitte": ["set a timer for 10 minutes for die Nudeln"],
        "such nach Mal sehen auf YouTube": ["search youtube for Mal sehen"], "such Bitter Sweet Symphony auf YouTube": ["search youtube for Bitter Sweet Symphony"], "such mal auf YouTube": ["go to youtube"],
        "such nach einem Termin": [], "such nach einer Mail von Sam": [], "such nach ihm": [], "such nach meiner Rechnung": [], "such nach diesem Absender": [], "such nach Mails von Sam": ["search for Mails von Sam"], "such nach Lofi": ["search for Lofi"], "such mal nach Lofi": ["search for Lofi"],
        "such nach Mach mal Pause": ["search for Mach mal Pause"], "google das": [], "google es": [], "google diesen Fehler": [], "google was das ist": [], "google mal": [],
        "Google bitte nicht nach dem Befund": [], "Google das bitte nicht": [], "Googel bloss nicht den Firmennamen": [], "Google ja nicht die Telefonnummer": [], "Google das auf gar keinen Fall": [],
        "Such bitte nicht nach der Rechnung auf Google": [], "Such nach Teilzeitjobs, nicht auf Google": [], "Such nach Krankheiten, nein, lass es": [], "Google jetzt nicht das Passwort": [], "Google mal Nichtschwimmerkurse": ["search google for Nichtschwimmerkurse"],
        "google mal Wetter Wien": ["search google for Wetter Wien"], "google mir mal das Wetter in Wien": ["search google for das Wetter in Wien"], "google nach Zugverbindungen Bern Zürich": ["search google for Zugverbindungen Bern Zürich"], "google Wetter Wien": ["search google for Wetter Wien"], "google Pizza in Zürich": ["search google for Pizza in Zürich"],
        "Google ist heute langsam": [], "Google geht nicht": [], "Google hat schon wieder alles geändert": [], "Google sagt, es regnet morgen": [], "Google Maps": [], "mach Google auf": ["open Google"], "Google öffnen": [],
        # a second timer, a correction, a condition
        "stell einen Timer auf 10 Minuten für die Nudeln und 5 Minuten für die Soße": [], "stell einen Timer auf 10 Minuten für die Nudeln und einen auf 20 für den Braten": [], "stell einen Timer auf 10 Minuten für die Pizza, und noch einen für 20 Minuten": [], "stell einen Timer auf 10 Minuten für Pizza, nein 12 Minuten": [],
        "erinner mich in 10 Minuten an den Tee und in 20 an die Wäsche": [], "stell einen Timer auf 10 Minuten für Nudeln und Soße": ["set a timer for 10 minutes for Nudeln und Soße"], "stell einen Timer auf 10 Minuten für die Nudeln und ein Ei": ["set a timer for 10 minutes for die Nudeln und ein Ei"],
        "stell einen Timer auf 10 Minuten für die Nudeln und mach Musik an": ["set a timer for 10 minutes for die Nudeln", "play some music"],
        # what only English had
        "stell einen Timer auf fünfunddreißig Minuten": ["set a timer for 35 minutes"], "Lautstärke auf einundzwanzig": ["volume to 21"], "Lautstärke auf dreissig": ["volume to 30"], "stell einen Timer auf eine halbe Stunde": ["set a timer for half an hour"], "erinner mich in einer Stunde an die Tabletten": ["remind me in 1 hours to die Tabletten"],
        "weck mich um halb sieben": ["wake me at 6:30"], "weck mich um dreiviertel sieben": ["wake me at 6:45"], "weck mich um 6:30 Uhr": ["wake me at 6:30"], "weck mich um 18 Uhr": ["wake me at 18"],
        "mach mal lauter": ["volume up"], "stell den Ton leiser": ["volume down"], "mach die Musik aus": ["pause"], "mach die Musik nicht aus": [], "stopp das Video": ["pause"], "mach den Tab zu": ["close this tab"], "überspring die Werbung": ["skip the ad"], "spul 10 Sekunden zurück": ["rewind 10 seconds"],
        "lösch den Timer": ["cancel the timer"], "wie lange läuft der Timer noch": ["how long is left on the timer"], "Kamera aus": ["turn off my camera"], "geh auf den nächsten Tab": ["next tab"],
        "öffnen Sie bitte Excel": ["open Excel"], "könnten Sie bitte Excel öffnen": ["open Excel"], "würdest du bitte Excel öffnen": ["open Excel"], "mach mir YouTube auf": ["open YouTube"], "Excel bitte öffnen": ["open Excel"], "ähm öffne Excel": ["open Excel"], "schliess Excel": ["close Excel"], "sie schließen den Tab": []},
    "es": {"recuérdame en una hora y media llamar a Paco": [], "pon un temporizador de una hora y pon música": ["set a timer for 1 hours", "play some music"], "Me cierra Discord": [], "Me pausa la música": [], "Me baja el volumen": [], "Me abre el apetito": [], "Me pones de los nervios": [], "Me cierras Word": ["close Word"], "Me subes el volumen": ["volume up"], "Me despiertas a las siete": ["wake me at 7"], "Me haces una captura de pantalla": ["take a screenshot"],
        "pon un temporizador de 10 minutos para la pasta, 5 para los huevos": [], "recuérdame en 10 minutos comprar pan, leche y huevos": ["remind me in 10 minutes to comprar pan, leche y huevos"], "busca por favor en YouTube gatos": ["search youtube for gatos"], "busca en YouTube por favor gatos": ["search youtube for gatos"], "busca Por favor en YouTube": ["search youtube for Por favor"], "busca Por favor de Pitbull en YouTube": ["search youtube for Por favor de Pitbull"],
           "Busca en Gmail la nómina de julio": [], "Busca en el correo la cita del médico": [], "Busca en WhatsApp el código del banco": [], "Busca en Descargas la declaración": [], "Busca hipoteca en el historial": [], "Busca facturas en Outlook": [], "Busca en el mail la hipoteca": [], "Busca en los chats la nómina": [],
           "busca Never Let Me Go si te lo pido": [], "busca en YouTube tango si te lo pido": [], "busca Si te lo pido": ["search for Si te lo pido"],
           "Busca en Google Maps una farmacia": [], "Busca en YouTube Music Rosalía": [], "busca en Google una farmacia": ["search google for una farmacia"], "busca algo de jazz en YouTube": ["search youtube for algo de jazz"], "busca algo en YouTube": [], "busca en YouTube tango": ["search youtube for tango"], "busca en YouTube música de Rosalía": ["search youtube for música de Rosalía"], "google va lento hoy": [],
           "Pon un temporizador de 10 minutos para la pasta y otro de 5 para los huevos": [], "pon un temporizador de 25 minutos para estudiar y 5 para descansar": [], "pon un temporizador de 10 minutos para la pasta y si no contesto apaga la música": [], "Recuérdame en 10 minutos y en 20 otra vez": [], "avísame en 5 minutos si llegó el mail de Ana": [],
           "recuérdame en 10 minutos sacar la ropa y mándale a Ana un mensaje": [], "recuérdame en 10 minutos comprar pan y leche": ["remind me in 10 minutes to comprar pan y leche"], "pon un temporizador de 8 minutos para arroz y verduras": ["set a timer for 8 minutes for arroz y verduras"],
           "Cierra esta pestaña. No, espera": [], "Abre Discord. No, mejor Spotify.": [], "pon un temporizador de 10 minutos. No, 15.": [], "Vuelve atrás. Abre Discord.": ["go back", "open Discord"],
           "Buenas noches": [], "Gracias, buenas noches": ["hang up"], "adiós": ["hang up"], "chau": ["hang up"], "hasta mañana": ["hang up"],
           "Abrí Spotify": ["open Spotify"], "poné el volumen a 30": ["volume to 30"], "cerrá esta pestaña": ["close this tab"], "recordame en 20 minutos sacar la basura": ["remind me in 20 minutes to sacar la basura"], "podés abrir Discord": ["open Discord"], "Ayer abrí Chrome y se cerró solo": [], "subí la foto ayer": [],
           "Para la música": ["pause"], "para Ana": [], "no pares la música": [], "dale play": ["resume"], "dale a Suscribirse": ["click Suscribirse"], "Toca algo de jazz": [], "Despiértame a las siete y media": ["wake me at 7:30"], "pon el volumen a cuarenta y cinco": ["volume to 45"], "sube el volumen al máximo": ["volume to 100"], "pon un temporizador de media hora": ["set a timer for half an hour"],
           "Bájale": ["volume down"], "baja": ["scroll down"], "Salta el anuncio": ["skip the ad"], "adelanta 30 segundos": ["skip ahead 30 seconds"], "¿me puedes subir el volumen?": ["volume up"], "abre YouTube porfa": ["open YouTube"], "cierra la pestaña de YouTube": ["close the YouTube tab"], "sal de la llamada": ["leave the call"]},
    "fr": {"mets-en un de cinq minutes": [],
        "Mets un minuteur de 10 minutes pour les pâtes, 5 pour la sauce": [], "cherche s'il te plaît sur YouTube des chats": ["search youtube for des chats"], "cherche stp un tuto sur YouTube": ["search youtube for un tuto"],
           "Cherche pas": [], "Cherche pas sur Google": [], "Cherche rien": [], "Cherche à comprendre": [], "Cherche ça sur Google": [], "Cherche cette chanson": [], "Cherche celui-là": [], "Cherche dans la page le mot prix": [], "Cherche prix sur cette page": ["find prix on this page"], "Cherche sur Google Maps un restaurant": [], "Cherche sur YouTube Music Stromae": [],
           "Cherche ordonnance dans les mails": [], "Cherche Desjardins dans les courriels": [], "Cherche dentiste dans les contacts": [], "Cherche assurance dans les courriels envoyés": [], "Cherche renouvellement dans la boîte de réception": [], "Cherche les courriels sur Google": ["search google for les courriels"],
           "Cherche lofi hip hop": ["search for lofi hip hop"], "Cherche des chaussures pas chères": ["search for des chaussures pas chères"], "Cherche sur YouTube": ["go to youtube"], "Cherche Stromae sur YouTube": ["search youtube for Stromae"], "Cherche sur YouTube pour Stromae": ["search youtube for Stromae"],
           "Cherche-moi un tuto Photoshop sur YouTube": ["search youtube for un tuto Photoshop"], "Google est lent aujourd'hui": [], "google recette crêpes": ["search google for recette crêpes"],
           "Mets un minuteur de 10 minutes pour les pâtes et un autre de 5 pour la sauce": [], "Mets un minuteur de dix minutes pour les pâtes, non, douze": [], "Rappelle-moi dans dix minutes d'appeler maman, non, quinze": [], "Rappelle-moi dans dix minutes de ne pas oublier les clés": ["remind me in 10 minutes to ne pas oublier les clés"],
           "Rappelle-moi dans 10 minutes d'appeler maman et de sortir le chien": ["remind me in 10 minutes to appeler maman et de sortir le chien"], "Mets un minuteur de 10 minutes pour les pâtes et ouvre YouTube": ["set a timer for 10 minutes for les pâtes", "open YouTube"],
           "Vous pouvez ouvrir Word s'il vous plaît ?": ["open Word"], "Pourriez-vous ouvrir Excel ?": ["open Excel"], "Tu peux m'ouvrir Spotify ?": ["open Spotify"], "Ouvrez-moi Discord": ["open Discord"], "Euh ouvre Discord": ["open Discord"], "Ouvre Discord stp": ["open Discord"], "N'ouvre pas YouTube": [],
           "Mets le volume à trente-cinq": ["volume to 35"], "Mets le son à vingt et un": ["volume to 21"], "Mets le son à vingt et mets pause": ["volume to 20", "pause"], "Mets le volume à quatre-vingt-cinq": ["volume to 85"], "Mets le son à septante": ["volume to 70"], "Mets le son à soixante-quinze": ["volume to 75"], "Réveille-moi à 7h30": ["wake me at 7:30"],
           "Arrête la musique": ["pause"], "Arrête pas la musique": [], "Baisse un peu": ["volume down"], "Baisse la tête": [], "Annule le minuteur": ["cancel the timer"], "Passe la pub": ["skip the ad"], "Va sur l'onglet Gmail": ["go to Gmail"], "Coupe la caméra": ["turn off my camera"], "Rappelle-moi dans une heure de sortir le chien": ["remind me in 1 hours to sortir le chien"]},
    "it": {"Mi abbassa il volume": [], "Mi ferma la musica": [], "Mi metti paura": [], "Mi chiudi Word": ["close Word"], "Mi abbassi il volume": ["volume down"], "Mi svegli alle sette": ["wake me at 7"], "Mi fai uno screenshot": ["take a screenshot"],
           "Cerca preventivo nelle mail": [], "Cerca preventivo su Gmail": [], "Cerca preventivo su Outlook": [], "Cerca preventivo tra le e-mail": [], "Cerca preventivo fra le e-mail": [], "Cerca cedolino nella posta": [], "Cerca contratto nei documenti": [], "Cerca bolletta su WhatsApp": [], "Cerca ricevuta tra i messaggi": [], "Cerca riunione nel calendario": [], "Cerca ricette su YouTube": ["search youtube for ricette"],
           "cerca su YouTube per favore gatti": ["search youtube for gatti"], "cerca per favore su YouTube gatti": ["search youtube for gatti"],
"Cerca di aprire Discord": [], "Cerca di non fare rumore": [], "Cerca questo su Google": [], "Cerca quella canzone": [], "Cerca nella pagina prezzo": [], "Cerca su Google Maps un ristorante": [], "Cerca Pino Daniele": ["search for Pino Daniele"], "Cerca un ristorante di pesce su Google": ["search google for un ristorante di pesce"], "Cerca su YouTube": ["go to youtube"],
           "Metti un timer di 10 minuti per la pasta e uno di 5 per il sugo": [], "Metti un timer di dieci minuti per la pasta, anzi dodici": [], "Avvisami tra dieci minuti se piove": [], "Metti un timer di dieci minuti per la pasta": ["set a timer for 10 minutes for la pasta"], "Ricordami tra 10 minuti che ho la torta in forno": ["remind me in 10 minutes to ho la torta in forno"],
           "Può aprire Discord": ["open Discord"], "Mi apri Discord?": ["open Discord"], "Puoi aprirmi Discord": ["open Discord"], "mi ricordi tra dieci minuti di uscire": ["remind me in 10 minutes to uscire"], "Mi alzi il volume": ["volume up"], "Metti il volume a ventuno": ["volume to 21"], "Svegliami alle sette e mezza": ["wake me at 7:30"], "Metti un timer di un'ora": ["set a timer for 1 hours"], "Metti un timer di mezz'ora": ["set a timer for half an hour"],
           "Ferma la musica": ["pause"], "Non fermare la musica": [], "Salta la pubblicità": ["skip the ad"], "Vai giù": ["scroll down"], "Vai su": [], "Vai su YouTube": ["go to YouTube"], "Annulla il timer": ["cancel the timer"], "Ricordami tra un'ora di buttare la pasta": ["remind me in 1 hours to buttare la pasta"]},
    "pt": {"Me acorda às vinte e cinco": ["wake me at 20:05"], "Me lembra em uma hora e meia de ligar pra mãe": [], "Me lembra em uma hora de ligar pra mãe": ["remind me in 1 hours to ligar pra mãe"],
           "Aumenta o volume em 10": [], "abaixa o volume em 10": [], "aumenta o volume em 20 por cento": [], "aumenta o volume para 40": ["volume to 40"], "coloca o volume em 30": ["volume to 30"], "põe o volume a trinta": ["volume to 30"], "volume em 30": ["volume to 30"],
           "Busca resultados no Gmail": [], "Procura no Gmail os exames": [], "Pesquisa exames no email": [], "Busca no e-mail o boleto": [], "Procura recibos no correio": [], "Busca aluguel nas mensagens": [], "Procura no calendário a consulta": [], "Pesquisa no histórico por receitas": [], "Pesquisa recibos na caixa de entrada": [], "Procura na agenda a reunião": [], "Pesquisa no Google calendário lunar": ["search google for calendário lunar"],
           "procura no Google Maps uma farmácia": [], "coloca um timer de 10 minutos para o arroz e outro de 20 para o frango": [], "me avisa em 5 minutos se chegou o email": [], "me lembra em 10 minutos e de novo em 20": [], "me lembra em 10 minutos de ligar pra Ana": ["remind me in 10 minutes to ligar pra Ana"], "coloca um timer de 5 minutos para o café e abre o YouTube": ["set a timer for 5 minutes for o café", "open YouTube"],
           "Pesquisa gatos, não, espera": [], "Procura no Google farmácia, deixa pra lá": [], "Busca no YouTube forró, não, cancela": [], "Pesquisa voos, não, deixa estar": [], "Procura no Google bilhetes, afinal não": [], "Pesquisa futsal se eu te pedir": [], "Pesquisa pastel de feira quando eu pedir": [], "Pesquisa Se Eu Te Pedir": ["search for Se Eu Te Pedir"],
           "Fecha essa aba. Não, espera.": [], "abre o Discord... não, o Spotify": [], "Boa noite!": [], "tchau": ["hang up"], "Tchau, boa noite": ["hang up"], "tá, tchau": ["hang up"],
           "me acorda às sete e meia": ["wake me at 7:30"], "coloca um timer de vinte e cinco minutos": ["set a timer for 25 minutes"], "para a música": ["pause"], "não para a música": [], "dá um play": ["resume"], "pula o anúncio": ["skip the ad"], "volta 10 segundos": ["rewind 10 seconds"], "Abre o Discord pra mim": ["open Discord"], "dá pra abrir o Discord?": ["open Discord"],
           "abre-me o Spotify": ["open Spotify"], "Fecha a aba do YouTube": ["close the YouTube tab"], "vai para a aba do Gmail": ["go to Gmail"]}}
ENDED = {"de": ("mach den Tab zu|halt das Video an|mach den Ton wieder an|mach Spotify auf und mach den Tab zu", "geh zu|such nach|öffne die|schreib an|ja und|mach das Fenster nicht zu"), "es": ("sube el volumen|Baja un poco. 🙂|Abre YouTube. 🙂 🔥", "ve a la|pon una alarma a la una|busca una"),
         "it": ("scorri in su", "vai su|torna su|apri il"), "fr": ("plus fort", "va sur|cherche des"), "pt": ("para a música", "vai para a|abre o")}
SPOKEN = ("Okay, 1 hour 30 minutes.", "Okay, 1 minute 30 seconds.", "Okay, in 1 hour 15 minutes I'll remind you to die Wäsche.", "Time to die Wäsche.")

bad, n = [], 0
def ok(what, true):
    global n
    n += 1
    if not true: bad.append(what)
for w in tongue.WRONG: ok(w, False)
for c, said in SAID.items():
    tongue.use(c)
    for text, want in said.items():
        got = tongue.parts(text)
        ok(f"{c}: {text!r} gives {got}, not {want or 'the words as they are'}", got == want if want else not any(ok_ for _, ok_ in tongue.turned(c, text)) or len(got) == 1 and got[0] == text)
        ok(f"{c}: {text!r} counts as a yes or a stop", not tongue.stops(text) and tongue.verdict(text) is not True)
    done, on = ENDED[c]
    for text in done.split("|"): ok(f"{c}: {text!r} is waited on", not words.trails(text))
    for text in on.split("|"): ok(f"{c}: {text!r} is taken as finished", words.trails(text))
    for x in tongue.ALL[c]["openers"] + tongue.ALL[c]["closers"]: ok(f"{c}: a yes with {x!r} behind it counts", tongue.plain(x) in map(tongue.plain, tongue.ALL[c]["please"]) or words.verdict(f"{tongue.ALL[c]['yes'][0]} {x}") is not True)          # "ja, könnten Sie" is the start of something else
    for line in SPOKEN: ok(f"{c}: {tongue.say(line)!r} is half English", not re.search(r"\b(?:hours?|Time to|remind)\b", tongue.say(line)))
    for seconds, want in ((3630, "3630 seconds"), (4230, "4230 seconds"), (90, "90 seconds"), (5400, "90 minutes")):
        got = tongue.say(f"Okay, {reflex.lasting(seconds)}.")
        ok(f"{c}: {seconds} seconds became {got!r}", got == tongue.say(f"Okay, {want}."))
    for seconds in (1, 60, 90, 3600, 7200, 3630):
        for line in (f"Okay, {reflex.lasting(seconds)}, for Zebra.", f"Okay, in {reflex.lasting(seconds)} I'll remind you to Zebra."):
            got = tongue.say(line)
            ok(f"{c}: {got!r} is half English", "Zebra" in got and not re.search(r"\b(?:hours?|seconds?|for|remind)\b", got))
    if c in ("de", "it", "pt"):
        days = dict(de="Montag bis Freitag", it="dal lunedì al venerdì", pt="de segunda a sexta")[c]
        for got in (tongue.say("Okay, the alarm rings every weekday at 7:00."), tongue.card("Take this off the schedule, every weekday at 7:00"), tongue.card("Back up Zebra to Kiwi, on weekdays at 7:00")):
            ok(f"{c}: not clear which days in {got!r}", days in got and "7:00" in got)
class Page:
    at, url, tabs, body = dict(window_id=1), "https://news.ycombinator.com/", [dict(id=1, label="Hacker News", selected=True, role="TabItem")], []
    def tap(self): pass
tongue.use("de")
for text in ("Google ist heute langsam", "Google geht nicht", "google das", "Google öffnen"): ok(f"de: {text!r} opens a page of results", not reflex.find(tongue.en(text), Page()))
r = reflex.find(tongue.en("google mal Wetter Wien"), Page()); ok(f"de: 'google mal Wetter Wien' is {r}", r and r.value[1].endswith("q=wetter+wien"))
tongue.use("en")
r = reflex.find("google weather Vienna", Page()); ok(f"en: 'google weather Vienna' is {r}", r and r.value[1].endswith("q=weather+vienna"))
for x in bad: print("WRONG", x)
print(f"{n - len(bad)}/{n}")
sys.exit(bool(bad))
